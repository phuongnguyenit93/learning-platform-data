# Database Worker Credentials in Spring Batch: Least-Privilege Provisioning, Distribution, and Secure Rotation

## 1. Why Do Worker Credentials Become a Problem When Scaling Batch?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to increase high-volume data processing capacity using multi-threaded steps, parallel steps, partitioning, remote partitioning, and remote chunking. When only a single process runs a job, database connection details are usually configured in one place. When moving to **multiple worker JVMs or containers**, the same credential can be replicated across dozens of pods, used for hundreds of connections, and exist across multiple execution environments.

Suppose a system reconciles 30 million orders every night. The manager splits the data into 24 partitions and distributes them to 6 worker pods. Each worker opens connections to the business database, and some models also need to connect to the database containing Spring Batch metadata. If all workers receive a database administrator account, a single compromised pod can affect all data and job execution history.

**Database worker credentials** are the information used to prove identity when a worker opens a connection to a database: username/password, time-limited access tokens, or client certificates depending on the authentication mechanism. The topic of this lesson is not just "where to put the password," but designing **who can access which DB, what they are allowed to do, how they receive credentials, how long they use them, and how to handle expired or leaked credentials**.

After this lesson, you should be able to:

- Diagram the database connection flow for a multi-worker Spring Batch architecture.
- Distinguish access permissions between the **business database** and the **JobRepository metadata database**.
- Grant least-privilege permissions according to the actual operations of the reader, processor, writer, and job orchestration.
- Inject secrets at runtime without recording them in source code, job parameters, `ExecutionContext`, messages, or logs.
- Design TLS, connection pooling, credential rotation, and recovery while workers are processing partitions.
- Test access permissions, credential leaks, and authentication failures without losing or duplicating business data.

## 2. Identifying Exactly Which Databases Workers Need to Access

Not every scaling model has the same topology. Before creating users/passwords, identify the **execution unit** and where connections are actually opened.

| Model | Where Reader and Writer Run | Where DB Credentials Are Used | Risks to Watch For |
|---|---|---|---|
| **Multi-threaded Step** | Multiple threads in the same process | Usually the same `DataSource`/connection pool, many concurrent connections | Reader/writer thread safety, pool exhaustion; shared credential used across multiple threads |
| **Parallel Steps** | Multiple steps running concurrently, possibly in the same JVM | Each step connects to its source/target according to function | Do not grant write permissions to a read-only step |
| **Local partitioning** | Multiple partitions running in one process | Worker steps use separate connections, usually from one pool | Do not confuse separate reader instances with separate credentials |
| **Remote partitioning** | Worker process executes a complete **worker Step** | Workers typically need the business DB and may need a **shared JobRepository** depending on the deployment | Credentials spread across multiple hosts; separate business and metadata permissions |
| **Remote chunking** | Manager typically reads, workers receive chunks to process/write | Manager needs source credentials; worker needs target credentials if it writes to DB | Avoid granting full source read access to workers that only receive chunks; which side owns the metadata database depends on design |

In a **typical remote partitioning** setup in Spring Batch, the manager and workers coordinate through `JobExecution`/`StepExecution` metadata. Workers may need to connect to the same persistent `JobRepository` to update progress and checkpoints. Do not assume that workers only need a business DB account; nor should you assume every worker in every model needs full write permissions on all metadata.

In **remote chunking**, reading usually lives on the manager, while processing/writing lives on the worker. If a worker only operates on messages and an HTTP service, it may **not need any database credentials at all**. Provision secrets based on the actual needs of the component, not by the name "worker."

### Four Identity Groups That Should Not Be Mixed

1. **Business DB identity:** an account for reading/writing business tables appropriate to its function, e.g., `orders_worker_rw`.
2. **Batch metadata DB identity:** an account serving `JobRepository`; having the necessary permissions on Spring Batch metadata tables and sequences.
3. **Broker identity:** authentication with Kafka, RabbitMQ, or another messaging system; not a database password.
4. **Workload identity:** a pod/service account identity or IAM principal to obtain secrets/tokens; not synonymous with a database user unless proper authentication mapping is configured.

If the business DB and metadata DB reside on the same server, that does **not require** them to share a username/password. Separating accounts reduces the blast radius if one credential is leaked and makes the audit trail clearer.

## 3. Threat Model: Where Do Credentials Easily Leak?

Let us trace the path of a credential from the secret store to the JDBC driver:

```mermaid
flowchart LR
    A["Secret Manager / Kubernetes Secret"] -->|"least-privilege access"| B["Worker pod / JVM"]
    B -->|"TLS + DB identity"| C["Business database"]
    B -->|"TLS + metadata identity if needed"| D["Batch JobRepository DB"]
    M["Manager"] -->|"appropriate credential"| D
    M -->|"partition ID, minId, maxId"| Q["Broker / partition request"]
    Q --> B
```

The path from the manager to the worker should only carry **job parameters**, such as partition ID, key range, filename, or correlation ID. Do not send passwords along with messages.

| Surface | Example Leak | Mitigation |
|---|---|---|
| Git repository / image | Hardcoded password in `application.yml`, Dockerfile, scripts | Store non-secret config in Git; retrieve secrets at runtime |
| Environment variables / process | Debug dumps, process inspection commands, diagnostic bundles | Restrict host/container access; consider secret file mounts or identity-based auth |
| Job parameters | `dbPassword` passed as a parameter and saved to metadata tables | Never use `JobParameters` to transport secrets |
| `ExecutionContext` | Writing passwords into context so each partition "receives its own" | Context should only hold data keys and non-sensitive restart state |
| Message broker | Partition/chunk request containing JDBC URL with embedded password | Messages only carry IDs and job descriptions; workers fetch secrets from a trusted source |
| Application logs / tracing | Logging datasource config, connection URLs with credentials, SQL parameters | Redact secrets, avoid logging raw payloads and sensitive configurations |
| Spring Actuator / diagnostic endpoints | Uncontrolled access to `/env`, `/configprops`, heap dumps | Restrict endpoints, require authentication, authorization, and debug access controls |
| Database | A single role with superuser or unnecessary DDL privileges | Least privilege, separate application roles from migration roles |
| Network | Plaintext DB connections or skipping server certificate verification | Enable TLS and verify server identity |

**A Kubernetes Secret is not automatically "completely secure."** The `data` field is **base64-encoded for representation**, not cryptographic encryption. Protecting secrets requires combining RBAC, Secret read-permission management, encryption at rest per cluster capabilities, a secret manager/KMS, restricting node access, and log/backup policies.

## 4. Least-Privilege Principle for Database Workers

A worker should only possess the permissions needed to complete its **assigned step**, within the appropriate schema, tables, and operations.

Example order reconciliation system:

- The reader reads `id`, `status`, `amount` from table `business.orders`.
- The processor computes the new status in memory.
- The writer only updates the `processing_status` column by `id`.
- The worker does **not** create tables, alter schemas, delete order history, or read the `customer_payment_card` table.

With PostgreSQL, a DBA can grant permissions to a role **that has already been created and managed through a separate identity provisioning process**:

```sql
-- Run under an appropriate privilege management role, not
-- from a job or production worker account.

GRANT CONNECT ON DATABASE commerce TO orders_batch_worker;
GRANT USAGE ON SCHEMA business TO orders_batch_worker;

GRANT SELECT (id, status, amount, processing_status)
ON TABLE business.orders TO orders_batch_worker;

GRANT UPDATE (processing_status)
ON TABLE business.orders TO orders_batch_worker;
```

These permissions match a reader querying the columns above and a writer executing a statement such as:

```sql
UPDATE business.orders
SET processing_status = ?
WHERE id = ?;
```

This is an **example of column-level permissions** in PostgreSQL, not a universal `GRANT` set for all drivers and SQL dialects. If in practice the writer uses `INSERT`, `DELETE`, sequences, stored procedures, or an outbox table, you must inventory and grant **only the exact permissions required**. If row-level security, views, functions, or other schemas are involved, check the corresponding execution permissions and data policies.

### Separating Job Execution Permissions and Migration Permissions

Do not grant `CREATE TABLE`, `ALTER`, `DROP`, or DB admin privileges to the worker account merely for convenience during initial deployment. Creating Spring Batch schemas/tables and running Flyway/Liquibase migrations should use a **separate migration identity**, executed during a controlled deployment phase.

The account running `JobRepository` requires a different set of permissions to read/write metadata and manage sequences according to the DB vendor, Spring Batch version, and repository configuration. A read-only metadata account is insufficient for workers that must update `StepExecution`. Inspect the actual repository SQL statements and restrict permissions within the metadata schema rather than using a superuser account or reusing the migration account.

### Choosing an Appropriate Identity Scope

| Credential Scope | When It Fits | Trade-offs |
|---|---|---|
| One role for the entire application | Simple model, uniform business permissions | A leak in one place can affect all workers |
| Separate roles for manager and worker | Reader on manager, writer on worker; different permissions | More identities to manage, but reduces excessive privileges |
| Separate roles per worker group / service | Multiple pipelines with different table sets | Better audit and containment; increases the number of roles to manage |
| Identity per tenant or sensitive workload | Strong data/customer isolation requirements | Requires clear mapping and connection pool design |
| Short-lived tokens/certs per workload identity | Infrastructure supports DB IAM/mTLS | Requires token refresh integration, pool lifecycle, and expiration handling |

Do not create a separate password for **each partition** just because each partition has a `StepExecution`. `@StepScope` is meant to isolate reader/writer state and late-bind parameters like `minId` and `maxId`; it is **not a security boundary** for credentials. You can use a single thread-safe `DataSource` with a shared connection pool within a worker process, while `@StepScope` readers still have separate instances per partition.

## 5. Providing Secrets to Spring Boot Workers at Runtime

A practical option with Spring Boot 3.x, Java 17, and Spring Batch 5.x is using Spring Boot **config tree** to read secrets from files mounted into the container. The example assumes the application uses a default business datasource; if there is a separate metadata datasource, additional configuration is needed to wire `JobRepository` to the corresponding datasource.

### 5.1. Repository Configuration Contains Only Non-Sensitive Values

```yaml
# application.yml: stored in Git
spring:
  config:
    import: "configtree:/run/secrets/worker-db/"
  datasource:
    url: "jdbc:postgresql://db.internal:5432/commerce?sslmode=verify-full&sslrootcert=/run/trust/pg-ca.pem"
    driver-class-name: org.postgresql.Driver
    hikari:
      maximum-pool-size: 8
      connection-timeout: 30000
      validation-timeout: 5000
```

The `/run/secrets/worker-db/` directory contains two files with exact names:

```text
/run/secrets/worker-db/
├── spring.datasource.username
└── spring.datasource.password
```

Spring Boot config tree maps filenames to properties. The contents of these two files are supplied by the secret management system at runtime; **do not create files with real passwords in the source repository**. With a required `import` as above, the application fails configuration validation if the directory does not exist, catching missing-secret deployments early. In a dev environment without mounts, you can use a different configuration profile with a local-only test account.

The JDBC URL above illustrates the PostgreSQL driver: `sslmode=verify-full` requires a TLS connection and certificate hostname verification; `sslrootcert` points to the trusted CA provided to the container. Parameters and truststore management **vary by database vendor/driver**, so verify the actual driver behavior rather than assuming `ssl=true` is enough.

### 5.2. Mounting Secrets into a Worker Pod

An example Deployment manifest illustrating secret provisioning:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-batch-worker
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-batch-worker
  template:
    metadata:
      labels:
        app: orders-batch-worker
    spec:
      serviceAccountName: orders-batch-worker
      containers:
        - name: worker
          image: registry.example.com/orders-batch-worker:1.0.0
          volumeMounts:
            - name: worker-db-credential
              mountPath: /run/secrets/worker-db
              readOnly: true
            - name: postgres-ca
              mountPath: /run/trust
              readOnly: true
      volumes:
        - name: worker-db-credential
          secret:
            secretName: orders-batch-worker-db
        - name: postgres-ca
          configMap:
            name: orders-postgres-ca
```

Prerequisites for this example to work:

- Secret `orders-batch-worker-db` must **already exist** in the right namespace and contain the two keys `spring.datasource.username` and `spring.datasource.password`. Secret creation must go through a controlled secret management/deployment system; do not commit manifests containing password values.
- ConfigMap `orders-postgres-ca` must contain the `pg-ca.pem` file as the trusted CA of the target database, managed/approved by infrastructure.
- Kubernetes service account `orders-batch-worker` is created with the needed permissions; it does **not automatically** become a DB user.
- The pod also needs networking, resource, policy, and image pull configurations matching the real environment.

**Do not confuse secret mounting with hot reload.** Kubernetes can update the contents of a Secret volume via its sync mechanism, but a typical Spring Boot application and connection pool **do not automatically re-read the new password and swap credentials for all connections**. Rotation requires an active procedure described in a later section.

### When Using Environment Variables

Spring Boot also supports `SPRING_DATASOURCE_USERNAME` and `SPRING_DATASOURCE_PASSWORD`, which can be provided via `secretKeyRef`. This approach is simple, but environment variables are typically snapshotted at container creation; updating the Secret **does not automatically update env vars of a running process**. They can also appear in debug or diagnostic environments depending on access permissions. Consider file mounts or workload identity if tighter control is required, while still restricting file read permissions and controlling process dumps.

### When Using a Secret Manager or Database IAM

Platforms such as Vault or cloud secret management services can support **dynamic DB credentials** or short-lived access tokens. In that case, the worker needs a workload identity to request credentials, and the driver/DataSource must know how to obtain or refresh tokens **when creating new connections**.

A DB token with a 15-minute TTL loaded once into a property while the pool keeps creating connections for 10 hours **is not a valid rotation design**. Check token refresh mechanisms, connection lifetimes, old connection eviction, lease/revocation, and authentication error handling for each provider.

## 6. Do Not Pass Secrets via JobParameters, ExecutionContext, or Messages

In Spring Batch, `JobParameters` and `ExecutionContext` serve identification, restarting, and storing execution state. This data may be persisted into metadata tables, displayed through admin tools, queried during troubleshooting, or written to logs.

**Wrong: passing passwords as job or partition parameters**

```java
// Do not do this:
new JobParametersBuilder()
        .addString("dbPassword", password)
        .toJobParameters();

ExecutionContext context = new ExecutionContext();
context.putString("minId", "1000");
context.putString("dbPassword", password); // Do not store secrets!
```

**Right: pass only partition data parameters; DataSource reads secrets from runtime configuration**

```java
ExecutionContext context = new ExecutionContext();
context.putLong("minId", 1000L);
context.putLong("maxId", 1999L);
context.putString("partitionKey", "range-001");

// Partition reader receives minId/maxId via Step Scope;
// JDBC DataSource is injected via application configuration.
```

An illustrative reader (Spring Batch 5.x) using an application-managed connection pool:

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<Long> partitionReader(
        DataSource businessDataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId) {

    return new JdbcCursorItemReaderBuilder<Long>()
            .name("partitionReader")
            .dataSource(businessDataSource)
            .sql("""
                SELECT id
                  FROM business.orders
                 WHERE id BETWEEN ? AND ?
                 ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxId);
            })
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .saveState(true)
            .build();
}
```

The `@Bean` method above is a **snippet placed inside a `@Configuration` class**; a complete application must declare the `businessDataSource` bean and ensure Spring injects the right datasource, especially when the metadata DB uses a separate datasource. The `@StepScope` reader has its own instance per `StepExecution`; secrets do not live in `ExecutionContext`, and the datasource pool does not have to be recreated for each partition.

For remote partitioning, coordination messages should contain **the partition identifier / step execution identifier and job parameters**, not JDBC URLs with embedded passwords or secret connection configs. Each worker fetches valid credentials from the configured secret provider.

## 7. Protecting DB Connections with TLS and Network Segmentation

Even when passwords are stored in the right place, the system remains at risk of eavesdropping or connecting to a spoofed server if JDBC does not verify the server's identity.

A sound design requires layers:

1. **TLS on JDBC connections:** enable driver encryption, verifying the CA and server hostname. Avoid modes that only "encrypt" while skipping identity verification if policy requires MITM protection.
2. **Managed Trusted CA:** CAs/certs mounted or supplied from a controlled truststore, with a plan to rotate certificates before expiration.
3. **Network policy/firewall:** only required worker services can reach the DB port; never expose the DB directly to the Internet to "reduce scaling complexity."
4. **Workload identity:** pod/service accounts only have access to the secret store of their respective pipeline.
5. **Data-layer encryption and authorization:** for multi-tenant or sensitive data, row-level security, views, data masking, or column encryption may be needed as required.

TLS **does not replace** DB permissions. A worker using a superuser over TLS still holds excessive privileges. Conversely, a least-privilege role sending its password over an untrusted network still risks credential compromise.

## 8. Connection Pools, Concurrency, and Blast Radius

In partitioning, increasing `gridSize`, increasing replica count, and increasing pool size are **three different parameters**. For example:

- 6 worker pods.
- Each pod has `HikariCP.maximumPoolSize = 8`.
- The business datasource alone has a **configured ceiling of 48 connections** from workers, not counting the manager, metadata datasource, other applications, and administrative connections.

A rough budgeting formula:

```text
connection_budget ≈ worker_replicas × max_pool_size_per_worker
                  + manager_connections
                  + metadata_connections
                  + other_clients
                  + operational_headroom
```

This is an **expected ceiling**, not a claim that 48 connections are always open simultaneously. A pod with multiple datasources creates multiple pools and must account for them separately. A pool that is too small causes connection waits and lengthens chunks; one that is too large overwhelms the DB or triggers widespread authentication/timeout errors.

From a security standpoint, one shared password across 50 pods increases the **blast radius** if the secret leaks. Scaling up also increases the number of sessions that need auditing/revoking during an incident. Consider separating identities by pipeline, service, or environment, while setting appropriate session quotas and permissions on the DB side.

**A thread-safe DataSource pool can be shared across partitions**, whereas stateful/cursor readers should be created per `StepExecution` where appropriate. `@StepScope` does not "automatically isolate" passwords per thread, and creating a new pool per chunk/partition wastes connections and lowers throughput.

### Avoiding Credentials in SQL Statements or Exceptions

Use prepared statements/JDBC parameter binding to handle data, avoiding concatenating `minId`/`maxId` or payloads directly into SQL strings. Preventing SQL injection is independent of where passwords are stored, yet especially critical if a job runs under a role with broad write permissions.

Avoid logging `SQLException` in a way that drags along full connection properties, raw secret values, or entire sensitive payloads. You can log error codes, SQLState, error class, `jobExecutionId`, `stepExecutionId`, `partitionName`, and correlation ID without logging passwords.

## 9. Credential Rotation During Multi-Hour Jobs

Changing a password/token while a job is running can cause **new connections** to be rejected. Some databases still allow already-authenticated sessions to remain alive after a password change; the connection pool may thus simultaneously have old active sessions and fail when opening new sessions. Exact behavior depends on the DB vendor and authentication method.

Rotation should not be treated as "update the Secret and done." A batch worker workflow must coordinate **the DB, secret provider, pool, orchestrator, and Spring Batch restart**.

### Controlled Rotation Workflow

1. **Prepare the new credential:** provision a new role/secret version with the exact required permissions. If the system permits, use **two identities in parallel** during the transition period to avoid breaking connections of running workers.
2. **Verify the new credential:** open a test connection, verify TLS, required read/write permissions, and confirm there are no unnecessary DDL/admin privileges.
3. **Update the secret provider:** manage versions and distribution permissions; never copy the new password into CI logs or messages.
4. **Switch workers to the new credential:** rolling restart or a proven DataSource refresh mechanism. For long batches, prefer draining/completing partitions at a safe point before replacing processes if possible.
5. **Monitor the transition:** watch for auth failures, pool acquisitions, transaction rollbacks, interrupted `StepExecution`s, in-flight messages, and reassigned partitions.
6. **Revoke the old credential:** only after verifying old workers no longer need it; check live sessions, old pools, and DB revocation rules.
7. **Reconcile work:** restart/replay failed parts based on metadata, checkpoints, and idempotency; confirm no missing or duplicate results.

If maintaining two simultaneous credentials is not feasible, choose a **maintenance window** or an explicit drain mechanism. Changing the password of the same role in-place does not guarantee every connection in the pool updates synchronously. If using short-lived tokens, design a way to **generate a fresh token on each new connection attempt**, not just overwrite a file on disk.

### Worker Killed Mid-Rotation

A pod can die mid-chunk after the old credential is revoked. Spring Batch may leave `StepExecution` in `STARTED` state if the process fails to update the repository in time. Having the orchestrator launch a new pod with the new password **does not automatically fix Batch state or decide which partition must be rerun**.

A consistent failover process is needed:

- Identify the exact affected worker/partition/chunk.
- Verify the old worker is no longer processing or has been **fenced** before reassigning the partition.
- Inspect `JobRepository` state, checkpoints, and committed business data.
- Restart/requeue using the mechanism appropriate for local/remote partitioning or remote chunking.
- Writers must have business keys, unique constraints, upserts, outboxes, or appropriate idempotency keys to tolerate replay.

Test rotation with a long multi-chunk sample job **before** enforcing short credential TTL policies in production.

## 10. Retrying Authentication Errors: Avoiding Cascading Overload

Not all connection-opening errors should be retried the same way. Classifying errors helps the system recover without overloading the DB itself.

| Error | Likely Cause | How to Handle |
|---|---|---|
| Invalid username/password | Wrong secret version, revoked role, expired token | Check credential source and rotation; **do not retry infinitely** with the same value |
| Permission denied on table/column | Missing DB grant or schema change | Fix `GRANT` policy/migration; do not treat as a transient network error |
| TLS handshake / hostname verification failed | Wrong CA, expired cert, hostname mismatch | Inspect certificates and trust chain; never disable validation to "keep running" |
| Connection refused / network timeout | Network policy, DB down, DNS, connection limit | Bounded retry with backoff/jitter; monitor DB health |
| Connection pool timeout | Too many partitions, long locks/transactions, pool too small | Measure active connections, wait time, and throughput; tune concurrency |
| Session closed mid-chunk | DB failover, credential/token lifecycle, network drop | Transaction may roll back; handle chunk via retry policy/restart and idempotency |
| JobRepository connection failure | Metadata cannot be written, step state may be stale | Prioritize metadata integrity; investigate execution state before continuing |

Spring Batch provides retry/skip for appropriate errors, but **process crashes, permanently invalid credentials, or missing permissions are not fixed by increasing `retryLimit`**. Retrying continuously with a wrong password can trigger account lockouts, connection storms, and prolong recovery time.

Use retry with backoff, circuit breaking, or stop the job according to error classification; retry counts and timeouts must align with partition scale and SLAs. When a new credential is provisioned after a failure, verify **whether the connection pool has picked up the new version**, rather than just seeing that the secret file on the pod changed.

## 11. Preventing Credential Exposure in Observability and Job Operations

A batch environment may include dashboards, log collectors, APM, Spring Actuator, heap dumps, and job orchestration tools. These tools help diagnose bottlenecks and recover from errors, but they are also paths to secrets if left uncontrolled.

**Should log** operational context:

```text
jobExecutionId=1742
stepExecutionId=8821
partitionName=orders-range-07
workerId=worker-3
datasourceAlias=orders-business-db
dbErrorClass=AUTHENTICATION_FAILURE
sqlState=28P01
retryAttempt=0
```

The example above uses an illustrative PostgreSQL error code and **omits** sensitive hostnames, passwords, connection URLs with userinfo, or tokens. To keep logs useful, the system can record datasource aliases and error codes, but must scrub logs before exporting them to shared environments.

**Should NOT log**:

- `spring.datasource.password`, raw Spring `Environment`, secret file contents.
- JDBC URLs containing `user`/`password`/token in query parameters.
- Raw job parameters when they might carry sensitive data; better yet, prevent secrets from entering in the first place.
- Authorization headers, cloud access tokens, client private keys.
- Heap dumps or diagnostic bundles without authorization and sensitive-data handling procedures.

Endpoints like `/actuator/env` and `/actuator/configprops` may have masking mechanisms depending on version/configuration, but **do not rely solely on these defaults**. Limit exposure, verify sanitizers, secure management endpoints, and authenticate with dedicated accounts. Policies must govern who can download heap dumps or capture process snapshots.

## 12. If a Credential Leaks: Incident Response Playbook

Suppose a log collector accidentally ingests the JDBC password of 12 workers. Changing the password is necessary but insufficient, because unauthorized connections may already exist or a job may be mid-chunk.

### Step 1: Scope the Exposure

Identify which role leaked, what permissions it holds, which deployments/namespaces use it, and how long it was exposed. Restrict access to wherever the leaked secret resides; purge leaked logs/bundles following applicable retention and evidence preservation procedures.

### Step 2: Contain the Threat

Per incident response policy, disable or revoke the credential, block suspicious access sources, and issue a least-privilege replacement credential. **Note**: changing a password or disabling a login does not necessarily terminate active authenticated sessions. DBAs may need to terminate sessions via DB mechanisms after assessing job impact.

### Step 3: Recover Workers Safely

Deliver the new credential via the secret manager and update workers through the rotation procedure. Coordinate stopping/draining old workers or applying fencing before reassigning work. Verify `JobRepository` metadata has no orphaned executions marked as running and reconcile committed chunks.

### Step 4: Audit for Unauthorized Access

Cross-check DB audit logs, connection counts, source IPs/identities, unusual DDL/DML operations, role privileges, and sensitive data changes. If the credential had overly broad privileges, review all tables/schemas the role could access.

### Step 5: Prevent Recurrence

Fix the root cause (raw config logging, debug permissions, secrets in Git, overly broad RBAC), enable secret detection in appropriate pipelines, and re-audit access permissions. Do not merely "delete the password from logs" after a credential has been exposed; assume the old value is permanently untrusted.

## 13. Integration Testing and Mandatory Scenarios

Do not just verify that Spring Boot starts up cleanly. A worker might connect successfully yet lack chunk write permissions, or connect over TLS without verifying server identity. You must test **provisioning, load scaling, rotation, and recovery**.

| Scenario | How to Test | Expected Result |
|---|---|---|
| Secret not mounted | Start pod missing the configured volume | Startup fails clearly; does not fall back to a high-privilege default account |
| Invalid credential | Use an invalid test secret | Reports auth failure, bounded retries, logs do not leak password |
| Insufficient permissions | Use a SELECT-only test role while writer needs UPDATE | Clear `permission denied` error; does not self-elevate |
| TLS wrong CA/hostname | Point staging worker to a test endpoint with mismatched cert | Connection rejected; does not silently skip TLS verification |
| Many parallel partitions | Increase `gridSize`/replicas with a test dataset | Does not exceed connection budget; no connection leaks when chunks finish |
| Mid-job rotation | Change secret while worker is processing multiple chunks | Worker picks up new credential via designed mechanism; no data loss or duplicate results |
| DB failover | Cut a connection or switch DB primary in staging | Connection pool recovers cleanly, chunks roll back/retry, and checkpoints stay consistent |
| Worker crash | Force-kill worker after commit but before reply | Recovery inspects metadata and produces no duplicate side effects |
| Secret in job parameters | Run automated checks on job payloads/configs | No credentials present in `JobRepository`, queues, or logs |
| Compromised pod (privilege test) | Attempt to access DB resources/schemas outside function | Role holds no permissions outside the approved list |

For rotation and worker crash tests, use a **staging DB and broker**, with a countable dataset having stable business keys. Final reconciliation must check valid record counts, unique keys, unpublished outbox entries, message redeliveries, and the status of each partition.

## 14. Pre-Production Deployment Checklist

- [ ] Mapped which managers/workers/steps need the business DB, metadata DB, and broker?
- [ ] Separated business, metadata, migration, and administrative identities according to actual needs?
- [ ] Worker roles only have permissions on the required schemas, tables, columns, and operations?
- [ ] Runtime secret management mechanism in place, with nothing hardcoded in Git, images, or scripts?
- [ ] `JobParameters`, `ExecutionContext`, partition requests, and chunk messages free of secrets?
- [ ] JDBC TLS verifies CA and hostname; CA distributed securely?
- [ ] Kubernetes RBAC, service accounts, pod/file permissions, and network policies restrict access scope?
- [ ] Connection budget calculated across replicas, pools, manager, and other datasources fits DB capacity?
- [ ] Plan exists for credential rotation without spawning duplicate workers or corrupting checkpoints?
- [ ] Auth/permission/TLS errors classified, with backoff and alerting, avoiding infinite retries?
- [ ] Logs, Actuator, tracing, heap dumps, and diagnostic bundles audited for secret leak risks?
- [ ] Tested invalid credentials, insufficient permissions, mid-job rotation, DB failover, and worker crashes?
- [ ] Procedures ready for session revocation, partition recovery, and data reconciliation if a secret leaks?

## 15. Summary

Database worker credentials are **live access permissions tied to your Spring Batch scaling architecture**. When increasing thread counts, partitions, or worker pods, you must accurately decide **which components truly need connections**, grant **least privilege**, inject credentials from a **trusted secret source at runtime**, protect connections with TLS, and control connection pool lifecycles.

`@StepScope` isolates per-partition state but does not replace secret management; `JobRepository` stores checkpoints but is not a place to store passwords; the broker transports work messages but should never transport credentials. Rotating or revoking secrets while preserving the correctness of large jobs requires combining credential rotation with **failover, restart, idempotency, concurrency control, and data reconciliation**. This is the foundation for scaling throughput without sacrificing data protection or worker failure recovery.
