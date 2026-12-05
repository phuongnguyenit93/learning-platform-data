# JobRepository Authorization

## 1. The Scenario: One Wrong Database Permission Can Break an Entire Batch

An enterprise runs Spring Batch to process 50 million transactions nightly using **remote partitioning**. The manager creates a `JobExecution` and splits work into 80 partitions; multiple worker Pods connect to the same **JDBC JobRepository** to update statuses, checkpoints, and errors. An operations team needs to monitor progress, so they are granted a PostgreSQL account with `SELECT, INSERT, UPDATE, DELETE` on the entire database. Later, a support tool accidentally updates `BATCH_STEP_EXECUTION.STATUS` from `STARTED` to `COMPLETED` to "unstick" a partition.

The dashboard turns green, yet the worker never finished writing all business records. A subsequent restart reads the altered metadata and may skip required work. The problem is no longer purely security: **overly broad metadata modification rights broke restartability and data correctness**.

Another scenario: granting only `SELECT` to remote partitioning workers under the assumption that "workers only compute." The worker reads the source and commits the business sink, yet fails to `UPDATE BATCH_STEP_EXECUTION` or persist `ExecutionContext`. JobRepository rejects writes; the manager cannot determine the outcome, and replays can occur.

**JobRepository authorization** means controlling **who can connect to, read, create, update, operate, export, or delete Spring Batch metadata** at both the database layer and the API layer. These permissions directly govern:

- `JobInstance` and `JobExecution` being created cleanly without duplicate runs;
- `StepExecution`/`ExecutionContext` accurately reflecting checkpoints and restarts;
- distributed manager/workers updating metadata consistently;
- operators only viewing/controlling authorized jobs;
- sensitive data in `JobParameters`/error contexts not leaking;
- schema migrations, cleanup, backups, and incident recovery happening under control.

This lesson belongs to the **Security** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating jobs within real resource constraints. Proper authorization is the foundation for both **scaling safely** and preserving **recoverability**.

> **Core principle:** distinguish **service account SQL permissions** from **API caller business permissions**. By default, JDBC `JobRepository` is not a per-user/per-tenant RBAC system; it trusts the configured DataSource. Never use a DB account with DDL/superuser privileges at runtime, and never expose `JobOperator` or `BATCH_*` tables directly to every operator.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the data stored in and sensitivity levels of `JobRepository`, `JobExplorer`, and `JobOperator`.
2. Design database roles for **schema owner/migration**, **batch runtime**, **read-only observer**, **cleanup**, and **break-glass**.
3. Configure **PostgreSQL GRANT/REVOKE on schemas, tables, and sequences**, without confusing schema `USAGE` with sequence `USAGE`.
4. Configure Spring Batch 5.x JDBC repositories to use a dedicated DataSource/permissions and `tablePrefix` targeting the right schema.
5. Know when **remote partitioning workers** need metadata write permissions, while **remote chunking workers** may not need direct repository access depending on topology.
6. Use Spring Security to protect `start`, `stop`, `restart`, and metadata query APIs by job scope.
7. Prevent leaks through `JobParameters`, `ExecutionContext`, `EXIT_MESSAGE`, logs, backups, and dashboards.
8. Test positive/negative permissions, restarts, failovers, rolling updates, connection pools, and incident recovery.

## 2. What Does JobRepository Actually Store?

In **Spring Batch JDBC JobRepository**, the framework stores metadata for jobs/steps, execution instances, parameters, and state required for restarts. Base tables typically carry the `BATCH_` prefix; custom prefixes/schemas can be configured.

| Table / Object | Contents | Why Protect It? |
| --- | --- | --- |
| `BATCH_JOB_INSTANCE` | `JOB_NAME`, `JOB_KEY`, logical job identity | Altering/deleting breaks identification and restarts |
| `BATCH_JOB_EXECUTION` | Status, timestamps, `EXIT_MESSAGE`, version | Can mask failures or forge success |
| `BATCH_JOB_EXECUTION_PARAMS` | Parameter names, types, **JobParameters values** | Easily holds IDs, paths, or even secrets if misdesigned |
| `BATCH_STEP_EXECUTION` | `STEP_NAME`, counters, checkpoint status, optimistic-lock `VERSION` | Determines which steps/partitions must rerun |
| `BATCH_JOB_EXECUTION_CONTEXT` | Serialized job-level `ExecutionContext` | May hold snapshot IDs, cursors, sensitive data |
| `BATCH_STEP_EXECUTION_CONTEXT` | Serialized step-level `ExecutionContext` | Directly affects reader restarts |
| Sequence/ID generators | Issue keys for JobInstance, JobExecution, StepExecution | Missing permissions fail execution creation |

### 2.1. Metadata Is Not "Public Data"

Even without storing full business records, `BATCH_JOB_EXECUTION_PARAMS.PARAMETER_VALUE` can hold:

```text
manifestId      = internal-finance-snapshot-2026-11
customerId      = ACCT-0042                 # avoid raw IDs if sensitive
sourceFile      = /private/customer-X/payments.csv
apiToken        = ...                       # NEVER store
```

`BATCH_STEP_EXECUTION.EXIT_MESSAGE` may contain partial stack traces, SQL errors, file paths, or validation payloads. Serialized `ExecutionContext` may contain custom checkpoint keys added by developers. Hence, **`SELECT` on all `BATCH_*` tables is not merely "view status."**

### 2.2. JobRepository Uses Optimistic Locking, Not Authorization

Rows such as `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION` have a `VERSION` column; Spring Batch updates them using **optimistic locking** to detect incompatible concurrent modifications. This partially protects consistency when multiple workers/managers update metadata, yet **it has no idea which employee or tenant owns a SQL connection**.

```text
Optimistic locking:
  "Do two updates against the same version conflict?"

Authorization:
  "Is this principal allowed to read/modify this job?"

Two completely different questions.
```

Never treat `VERSION` or database constraints as a defense against someone holding direct `UPDATE` rights across all metadata rows.

### 2.3. Sources of Truth Have Multiple Layers

```mermaid
flowchart LR
    APP["Manager / worker JVM"]
    DS["DataSource account"]
    JR[("JDBC JobRepository")]
    SINK[("Business DB / output")]
    MON["JobExplorer / dashboard"]
    OP["JobOperator / Control API"]

    APP --> DS
    DS --> JR
    APP --> SINK
    MON -->|"read via service"| JR
    OP -->|"authorized actions"| APP
    APP -->|"checkpoint / status"| JR
```

JobRepository is the **source of truth for the Spring Batch lifecycle**, while the business database is the source of truth for **committed side effects**. A forged `COMPLETED` status written to metadata does not make the business sink complete. A successful DB COMMIT whose metadata checkpoint fails also does not mean the job is restart-safe.

## 3. Threat Model: Missing Permissions, Excessive Permissions, and Insiders

| Scenario | Consequence | Core Control |
| --- | --- | --- |
| Worker service uses DB superuser | A bug can drop schemas or delete tables | Runtime role lacks `CREATE`/`DROP`/ownership |
| Analyst granted `UPDATE BATCH_STEP_EXECUTION` | Fakes completion, breaks restarts | Read-only sanitized view/API only |
| `restart` API lacks authorization | Others rerun data, waste resources/duplicate | AuthN + AuthZ by job/tenant/scope |
| Worker lacks sequence `USAGE` | `permission denied for sequence` on ID creation | Grant sequence permissions matching version |
| Missing `SELECT` on context tables | `JobExplorer`/restart fails to load state | Grant exact needed rights, test full lifecycle |
| `JobParameters` contains password | Exfiltration via SQL backups/dashboards | Data minimization + secrets manager |
| Shared DB login across multiple services | Hard to audit/rotate and scope | Unique login identities, role groups |
| `DELETE/TRUNCATE` open to runtime | Deletes audit/restart history | Separate cleanup role with approval |
| DDL auto-init enabled at production boot | Runtime alters/creates tables uncontrollably | Separate migrations and schema-init disabled |
| Manager/worker point to different repos | Worker completes yet manager never sees it | Shared metadata store/namespace per topology |
| Dashboard queries raw context/params directly | PII, tenant IDs, error payloads exposed | Sanitized DTOs/views + RBAC |
| Network/DB credentials leaked | Metadata accessed/altered from untrusted origin | TLS, NetworkPolicy, rotation, least privilege |
| Two managers launch same logical snapshot | Race conditions, execution conflicts/replays | Job identity, scheduler ownership, audit |
| Backups/replicas grant overly broad access | Metadata exposed outside production | Encryption, RBAC, retention on copies |

**The threat model must cover both direct SQL access and indirect API access.** A `@PreAuthorize` on a REST controller cannot stop someone holding DB credentials from running `UPDATE` directly on the repository; conversely, DB GRANTs only identify the service account and cannot distinguish two employees calling the same API.

## 4. Two Authorization Layers Must Be Enforced Simultaneously

### 4.1. Database Layer: "What May the Process Do with Metadata?"

Database grants govern which JDBC connection may `SELECT`, `INSERT`, `UPDATE`, draw from sequences, and who holds DDL or cleanup rights.

Example:

```text
batch_schema_owner / migration:
  CREATE/ALTER/DROP per change process, never used by routine JVMs

batch_runtime:
  USAGE on schema
  SELECT/INSERT/UPDATE on metadata tables
  USAGE on required sequences
  NO DELETE/TRUNCATE/CREATE/ALTER/DROP

batch_observer:
  SELECT (only for people/services authorized to see raw metadata)
  NO UPDATE/INSERT/DELETE

batch_dashboard:
  SELECT only sanitized views, or zero direct SQL access
  accesses via authorized API

batch_cleanup:
  controlled DELETE rights, runs during maintenance only
```

Permissions **must be tailored to the database vendor, Spring Batch version, DAOs, and actual configuration**. This is a PostgreSQL/JDBC baseline, not a uniform mandatory list across all JobRepository implementations.

### 4.2. Application Layer: "Which Jobs May the User Operate?"

| Business Permission | Example Operations | Should NOT Include by Default |
| --- | --- | --- |
| `BATCH_VIEW` | View filtered statuses/counters | View serialized ExecutionContext |
| `BATCH_LAUNCH` | Launch authorized jobs | Launch any job with arbitrary parameters |
| `BATCH_STOP` | Request stop on in-scope executions | Kill DB sessions or corrupt metadata |
| `BATCH_RESTART` | Restart authorized failed executions | Create new JobInstances outside scope |
| `BATCH_RECOVER` | Handle stale state per runbook | Arbitrarily edit `BATCH_*` tables |
| `BATCH_ADMIN` | Manage operational config per policy | DB superuser or unrestricted PII access |
| `BATCH_AUDIT` | View audit trail per authorization | View all secrets/raw payloads |
| `BATCH_SCHEMA_MIGRATE` | Run approved migrations | Long-lived runtime privileges |

Someone holding `BATCH_RESTART` for **job A** is not automatically allowed to restart job B of another tenant. **An execution ID is not an authorization token**; verify trusted job/tenant ownership before executing any command.

## 5. Separated-Role Architecture

```mermaid
flowchart TB
    CICD["Migration CI/CD identity"]
    OWNER["DB schema owner"]
    M["Manager service login"]
    W["Worker service login"]
    OBS["Operations UI / JobExplorer API"]
    DB[("batch_meta schema")]
    AUD["Audit / sanitized reporting API"]
    BIZ[("Business sink")]

    CICD -->|"approved DDL"| OWNER
    OWNER --> DB
    M -->|"runtime role"| DB
    W -->|"runtime role when needed"| DB
    OBS --> AUD
    AUD -->|"read-only / view"| DB
    W -->|"business permissions"| BIZ
```

### 5.1. Roles and Identities Are Not the Same

In PostgreSQL, you can define **NOLOGIN group roles**:

```text
batch_runtime   (NOLOGIN) = required DML permission set
batch_observer  (NOLOGIN) = controlled read-only set

manager_svc_login  -> member of batch_runtime
worker_svc_login   -> member of batch_runtime (if worker uses JobRepository)
ops_api_login      -> member of batch_observer (if raw JobExplorer is needed)
```

**Each process gets its own login** for cleaner auditing and rotation, even when inheriting a common runtime permission set. Never share a single DBA credential across CI/CD, managers, workers, and dashboards.

### 5.2. Scoping by Environment

- Development: dedicated schema/test database, synthetic data.
- Staging: dedicated schema, production-like roles, denial/recovery testing.
- Production: least privilege, separated provisioning/migration, auditing.
- Multi-tenant: consider **separating repositories by trust boundary** when strict metadata isolation is required; putting `tenantId` in JobParameters alone does not create DB isolation.
- Disaster recovery: read replicas/backups with clear permissions and consistency; **JobRepository writers** require a writable endpoint matching framework consistency guarantees.

## 6. PostgreSQL: Isolating the JobRepository Schema

A practical approach is placing all metadata inside a dedicated `batch_meta` schema within database `batchdb`.

```text
database: batchdb
schema:   batch_meta

batch_meta.batch_job_instance
batch_meta.batch_job_execution
batch_meta.batch_job_execution_params
batch_meta.batch_step_execution
batch_meta.batch_job_execution_context
batch_meta.batch_step_execution_context
batch_meta.batch_job_seq                    # Spring Batch 5.2 example
batch_meta.batch_job_execution_seq
batch_meta.batch_step_execution_seq
```

PostgreSQL folds **unquoted** identifiers to lowercase; hence `CREATE TABLE BATCH_JOB_EXECUTION` typically creates catalog name `batch_job_execution`. Never mix **double-quoted uppercase** object names with unquoted objects without verifying the actual schema.

### 6.1. Why Does a Separate Schema Reduce Privileges?

- Allows `GRANT ON ALL TABLES IN SCHEMA batch_meta` when the schema contains only Batch metadata.
- Runtime needs zero DDL rights in `public` or business schemas.
- Easy to set `tablePrefix="batch_meta.BATCH_"` so the application targets the exact tables.
- Simplifies permissioning for backups/monitoring and schema migrations.
- Reduces risk from `search_path` resolving to schemas where another role can `CREATE` objects.

**Do not treat a separate schema as an absolute tenant security boundary if everyone shares the same SQL role with SELECT across all tables.** Access must still be restricted by login and API authorization.

### 6.2. Initializing the Schema with a Migration Identity

Suppose the DBA pre-created `batch_schema_owner` with `NOLOGIN` and the migration pipeline operates under its own controlled process:

```sql
-- Run by a principal authorized to create schemas and assign owners.
-- ILLUSTRATIVE ONLY; never use a runtime service account.
CREATE SCHEMA batch_meta AUTHORIZATION batch_schema_owner;

-- Migration service deploys schema-postgresql.sql matching the exact
-- Spring Batch version inside schema batch_meta, e.g. via:
--   SET ROLE batch_schema_owner;
--   SET search_path TO batch_meta;
--   [execute reviewed schema-postgresql.sql using migration tool]
--   RESET ROLE;
--
-- Do not copy [execute ...] as a literal SQL statement.
```

**Important:** the commands above **do not generate Spring Batch tables automatically**. You must run the **official DDL for your exact Spring Batch version/vendor**, with controlled migrations, check constraints, and indexes. Never let production JVMs decide on their own when to drop/create metadata.

### 6.3. Versions 5.2 and 6.1: Sequence Names May Differ

| Reference Source | JobInstance ID Sequence | Others |
| --- | --- | --- |
| Spring Batch 5.2 schema appendix | `BATCH_JOB_SEQ` | `BATCH_JOB_EXECUTION_SEQ`, `BATCH_STEP_EXECUTION_SEQ` |
| Spring Batch 6.1 schema appendix | `BATCH_JOB_INSTANCE_SEQ` | `BATCH_JOB_EXECUTION_SEQ`, `BATCH_STEP_EXECUTION_SEQ` |

**Never guess sequence names from habit.** Inspect the schema/migration DDL **in your actual Spring Batch artifact** and check the DB catalog. When migrating 5→6, schema/DAO/sequence mappings must stay aligned; granting privileges on a nonexistent sequence will not fix a missing migration.

## 7. PostgreSQL: Runtime and Observer Permissions

**Example assumptions:** schema `batch_meta` **contains only Spring Batch metadata**, and tables/sequences already exist from migrations. Roles `batch_runtime` and `batch_observer` are pre-created group roles. Execute GRANT/REVOKE as an authorized owner/DBA; **never** run these as a service account. This is a template to review, not a script to run blindly on a shared database.

### 7.1. Schema, Table, and Sequence Permissions Are Three Distinct Layers

```sql
-- 1. Revoke excess access via PUBLIC on the dedicated schema:
REVOKE ALL ON SCHEMA batch_meta FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA batch_meta FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA batch_meta FROM PUBLIC;

-- 2. Allow runtime/observer to see object names in the schema:
GRANT USAGE ON SCHEMA batch_meta
    TO batch_runtime, batch_observer;

-- 3. Runtime DML: read, insert, and update metadata;
--    do not grant DELETE, TRUNCATE, TRIGGER, CREATE, or ownership.
GRANT SELECT, INSERT, UPDATE
    ON ALL TABLES IN SCHEMA batch_meta
    TO batch_runtime;

-- 4. Grant nextval() to runtime on already-created sequences.
GRANT USAGE
    ON ALL SEQUENCES IN SCHEMA batch_meta
    TO batch_runtime;

-- 5. Technical observer reading raw metadata.
--    Only for principals authorized to view JobParameters/Context!
GRANT SELECT
    ON ALL TABLES IN SCHEMA batch_meta
    TO batch_observer;
```

**Breakdown of each group:**

- `USAGE ON SCHEMA` allows referencing objects inside the schema; **it does not grant SELECT on tables**.
- `SELECT, INSERT, UPDATE ON TABLE` allows metadata operations without permitting table structure changes.
- `USAGE ON SEQUENCE` in PostgreSQL permits calling `nextval()` (and `currval()`) for ID generation; it is **distinct from** `USAGE ON SCHEMA`.
- `USAGE ON SEQUENCES` is **omitted for observer**, since dashboards normally never allocate new IDs.
- `REVOKE ... FROM PUBLIC` does not strip owner/superuser rights or privileges inherited via other roles. True least privilege requires **auditing every inheritance path**.
- `ON ALL TABLES/SEQUENCES IN SCHEMA` applies only to **existing objects**; new objects added by DDL need grants after migration or managed default privileges.
- If the schema also holds business/audit tables, **do not** use `ALL TABLES`; explicitly list only the six metadata tables.

### 7.2. Runtime Does Not Necessarily Need DELETE

Standard Spring Batch JDBC repositories insert and update metadata to drive lifecycle state. **History deletion / retention pruning** should be a separate job with approval, backups, and verification that affected JobInstances no longer require restarting.

Therefore, start testing the runtime role with:

```text
SELECT + INSERT + UPDATE on metadata
USAGE on schema and ID sequences
NO DELETE / TRUNCATE / CREATE / DROP
```

If custom DAOs or vendor schemas require additional rights, gather evidence from integration tests and grant **the exact object/operation**, never fixing errors with `GRANT ALL PRIVILEGES ON DATABASE`.

### 7.3. Never Grant Everything Because a Worker Hit `permission denied`

A common error:

```text
ERROR: permission denied for sequence batch_job_seq
```

Correct fix: verify the runtime role, schema, and exact ID generator for your version, then grant `USAGE` on **the required sequence**. Wrong fix: switching the JDBC user to `postgres`/superuser or running `GRANT ALL ON DATABASE`.

Similarly, if a remote partitioning worker lacks `UPDATE` on `BATCH_STEP_EXECUTION`, fix the minimal metadata privileges and topology—**never** add `ALTER TABLE`/`DROP TABLE`.

### 7.4. Granting to the Right Login Groups

```sql
-- Login roles must already be provisioned with secure credentials/identities
-- by the platform. Never put literal passwords in scripts.
GRANT batch_runtime TO batch_manager_login;
GRANT batch_runtime TO batch_worker_login;
GRANT batch_observer TO batch_ops_api_login;
```

PostgreSQL role membership/inheritance details vary slightly across versions; verify that runtime logins actually **inherit permissions** or switch roles properly. Never grant `batch_schema_owner` to runtime.

**Separating logins helps auditing:** you can tell whether an operation came from the manager, worker, or Ops API. While logins inside `batch_runtime` share **the same SQL privileges**, preventing a worker from launching jobs purely at the SQL level requires an architecture separating capabilities and application authorization or a custom database API.

## 8. Auditing Grants: Never Rely on Guesswork

An operations team should maintain a **permission inventory** at deployment time and after every schema migration.

### 8.1. Privilege Verification Query

```sql
-- Run with a role permitted to query pg_catalog.
SELECT
    has_schema_privilege(
        'batch_manager_login', 'batch_meta', 'USAGE')
        AS manager_schema_usage,
    has_table_privilege(
        'batch_manager_login',
        'batch_meta.batch_job_execution',
        'SELECT')
        AS manager_can_read_execution,
    has_table_privilege(
        'batch_manager_login',
        'batch_meta.batch_job_execution',
        'INSERT')
        AS manager_can_insert_execution,
    has_table_privilege(
        'batch_manager_login',
        'batch_meta.batch_job_execution',
        'UPDATE')
        AS manager_can_update_execution,
    has_table_privilege(
        'batch_manager_login',
        'batch_meta.batch_job_execution',
        'DELETE')
        AS manager_can_delete_execution,
    has_table_privilege(
        'batch_ops_api_login',
        'batch_meta.batch_step_execution_context',
        'UPDATE')
        AS observer_can_change_context;
```

Baseline expectation: runtime has schema/SELECT/INSERT/UPDATE; no DELETE; observer cannot UPDATE context. This is a **privilege metadata check**, not a real job integration test.

### 8.2. Verifying Version-Accurate Sequences

```sql
SELECT
    schemaname,
    sequencename
FROM pg_catalog.pg_sequences
WHERE schemaname = 'batch_meta'
ORDER BY sequencename;
```

After confirming the real name (e.g., `batch_job_seq` in Spring Batch 5.2):

```sql
SELECT has_sequence_privilege(
    'batch_manager_login',
    'batch_meta.batch_job_seq',
    'USAGE'
) AS manager_can_nextval;
```

**If sequence names differ across versions**, update this query with the exact name; never rename Spring Batch sequences arbitrarily and ignore migration/compatibility. `pg_sequences` may not display current sequence values without privileges; names alone suffice for checking grants.

### 8.3. Negative Tests in a Temporary Database

Execute as **the actual runtime principal** in a staging/test DB:

```text
Allowed:
  SELECT execution metadata
  INSERT/UPDATE via JobRepository API
  nextval() via ID generation when launching a job

Denied:
  DELETE FROM batch_meta.batch_job_execution ...
  TRUNCATE batch_meta.batch_step_execution
  ALTER TABLE batch_meta.batch_step_execution ...
  DROP TABLE batch_meta.batch_job_instance
  CREATE TABLE batch_meta.arbitrary_table ...
```

**Never execute destructive SQL statements like these in production** just to test permissions. Test in an isolated database using the actual role; wrap any `DELETE` tests in rollbacks on safe fixtures. PostgreSQL object owners/superusers bypass normal grants, so testing as a DBA account does not prove runtime permissions work.

## 9. DDL/Migration and Runtime Must Be Separate Lifecycles

### 9.1. Do Not Let the JVM Self-Elevate to "Create Missing Tables"

A common deployment setting:

```yaml
spring:
  batch:
    jdbc:
      initialize-schema: never
```

This is a **Spring Boot property example** to prevent automatic schema initialization in production apps (depending on Boot auto-configuration/version). Migration tools (Flyway/Liquibase/DBA pipelines) create/upgrade `BATCH_*` according to the artifact version.

**Note:** if you use `@EnableBatchProcessing` or manually define DataSource/JobRepository beans, Spring Boot auto-configuration may back off; verify which beans/configs are actually active. `initialize-schema: never` **does not** automatically disable custom init scripts enabled elsewhere in the application.

### 9.2. Safe Migration Cycle

1. Record Spring Batch/Boot/JDBC driver versions, metadata schema version, and prefix.
2. Prepare DDL from the exact artifact or reviewed migration scripts.
3. Back up metadata per runbook; check running jobs and downtime/compatibility.
4. Quiesce/pause new job launches if the migration is not online-safe.
5. Execute migrations using a **dedicated migration identity**, never the manager runtime account.
6. Verify tables/sequences/indexes/constraints and apply grants to new objects.
7. Run a smoke test `start → step update → fail/restart → complete` using the runtime identity.
8. Verify `JobExplorer` reads context properly and `JobOperator` enforces authorization.
9. Measure `JobRepository` lock contention, SQL latency, and connection pools under distributed load.
10. Roll out workers only once metadata/message DTO versions are compatible.

**Never revoke runtime privileges while a job is actively checkpointing** without a maintenance plan. A `permission denied` mid-chunk can leave the business sink and metadata out of sync, causing replays on restart.

### 9.3. Post-Migration Objects Do Not Inherit Old GRANTs Automatically

PostgreSQL `GRANT ON ALL TABLES IN SCHEMA` applies to **tables existing at the time of the grant**. Subsequent DDL creating new tables/sequences may require `ALTER DEFAULT PRIVILEGES` **for the exact object-creating role**, or controlled reapplication of grants.

Do not write a single generic `ALTER DEFAULT PRIVILEGES` statement assuming every migration identity is covered: default privileges are scoped to the creator role, schema, and effective rights. CI should **verify grants after every migration**.

### 9.4. Clean Up Only After Understanding Retention and Restarts

Deleting `BATCH_*` rows can destroy:

- checkpoints needed to restart a failed JobInstance;
- evidence of prior executions preventing duplicate launches;
- incident/operational audit history;
- reconciliation traceability against the business sink.

Cleanup requires a **retention policy, backups, foreign-key ordering, and approval**, executed under a dedicated role only once jobs meet archival criteria. Never grant `DELETE` to all workers to "clean up after themselves."

## 10. Spring Batch 5.x: Configuring a Dedicated JobRepository DataSource

In Spring Batch **5.2.x**, `@EnableBatchProcessing` can specify the repository's DataSource/transaction manager and table prefix.

### 10.1. Illustrative Java Configuration

```java
import javax.sql.DataSource;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchProcessing(
    dataSourceRef = "batchDataSource",
    transactionManagerRef = "batchTransactionManager",
    tablePrefix = "batch_meta.BATCH_"
)
public class BatchRepositoryConfiguration {

    @Bean(name = "batchDataSource")
    @ConfigurationProperties(prefix = "app.batch.datasource")
    HikariDataSource batchDataSource() {
        return new HikariDataSource();
    }

    @Bean(name = "batchTransactionManager")
    PlatformTransactionManager batchTransactionManager(
            @Qualifier("batchDataSource") DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

This configuration targets **Spring Batch 5.2 + Spring Boot/Hikari with the appropriate dependencies**. In Spring Batch 6.x, `@EnableJdbcJobRepository` is the dedicated JDBC configuration mechanism; do not copy 5.2 APIs straight into 6.x without checking. If already extending `DefaultBatchConfiguration`, do not combine it with `@EnableBatchProcessing`; pick one configuration approach.

### 10.2. Property Layout Keeping Secrets Out of Source

```yaml
app:
  batch:
    datasource:
      jdbc-url: jdbc:postgresql://jobrepo-db.batch-platform.svc.cluster.local:5432/batchdb?sslmode=verify-full
      username: batch_manager_login
      maximum-pool-size: 8

spring:
  batch:
    jdbc:
      initialize-schema: never
```

The runtime secret `app.batch.datasource.password` is injected via **Secret Manager/Kubernetes Secret/Workload Identity** per infrastructure standards; never write real passwords in YAML or `JobParameters`. The URL above is an **illustrative address** lacking full CA/truststore/hostname setup for every environment.

**Why `tablePrefix = "batch_meta.BATCH_"`?** The framework builds table names from prefix + logical name, e.g., `batch_meta.BATCH_STEP_EXECUTION`. Schema `batch_meta` must actually contain tables with exact names, version-matched sequences, and runtime login `USAGE` + DML grants.

### 10.3. Common Configuration Pitfalls

- Configuring a `DataSource` for the business DB while `JobRepository` silently uses another default `dataSource`.
- Spring Boot/JDBC connection in one environment using a different role than the test environment.
- `JobExplorer` pointing to a different schema/prefix than `JobRepository`, breaking monitoring/restarts.
- Remote workers using a different primary metadata DB than the manager or hitting a read replica.
- DBA running DDL in schema `public` while code expects `batch_meta.BATCH_`.
- `BATCH_JOB_SEQ`/`BATCH_JOB_INSTANCE_SEQ` mismatched against the current version.
- Hikari pool connections across all workers multiplying past `max_connections`.
- Replacing `sslmode=verify-full` with `disable` to "fix" truststore errors.
- Confusing Hikari's `jdbc-url` property with `url` in custom DataSources.
- Leaving temporary DDL privileges on the runtime identity after initial DB migration setup.

## 11. Separating the Business DataSource from the Metadata DataSource

In an ETL job, you may need:

```text
metadataDb:
  account = batch_manager_login / batch_worker_login
  schema  = batch_meta
  purpose = JobRepository lifecycle/checkpoint

sourceDb:
  account = batch_source_reader
  rights  = SELECT snapshot/read-only

sinkDb:
  account = batch_sink_writer
  rights  = exact tables/procedures needing writes
  purpose = idempotent business effect
```

A `batch_runtime` account allowed to `INSERT/UPDATE BATCH_*` **should not** automatically hold `UPDATE payment_transactions`. Conversely, a business writer needs no permission to modify `BATCH_STEP_EXECUTION` when the framework uses a dedicated metadata connection.

### 11.1. Transaction Boundaries Do Not Merge Automatically

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Business sink DB
    participant R as JobRepository
    W->>S: INSERT/UPSERT business rows
    S-->>W: COMMIT success
    Note over W,R: Network interruption / worker crash
    W--xR: update StepExecution / ExecutionContext fails
    Note over W: Retry of same logical chunk may occur
```

Separating DataSources enforces least privilege, yet **does not automatically create a distributed atomic transaction**. When the business sink commits before metadata updates, restarts may replay. You need **idempotent writers/ledgers**, stable IDs, and reconciliation.

### 11.2. Never Rely on DB Permissions to "Guarantee Exactly-Once"

A role holding only `INSERT/UPDATE` on metadata will not prevent a worker from writing duplicate business rows if the sink lacks unique keys/versioning logic. DB security and idempotency serve two independent goals.

## 12. Remote Partitioning: Workers Usually Must Write to JobRepository

In Spring Batch Integration remote partitioning, the manager creates partition `StepExecution`s; workers execute their corresponding steps and update status and `ExecutionContext` in JobRepository depending on topology.

```mermaid
flowchart LR
    M["Manager"]
    B[("Request broker")]
    W1["Remote partition worker A"]
    W2["Remote partition worker B"]
    JR[("Shared JDBC JobRepository")]
    S[("Business sink")]

    M -->|"create & dispatch"| JR
    M --> B
    B --> W1
    B --> W2
    W1 -->|"checkpoint / status"| JR
    W2 -->|"checkpoint / status"| JR
    W1 --> S
    W2 --> S
```

If workers update `StepExecution`, allocate IDs/contexts depending on flow, they generally require **metadata runtime rights**, not just `SELECT`. Exact requirements depend on the worker execution implementation and database vendor.

### 12.1. Can Workers Be Given Only SELECT on Repository Without UPDATE?

**Not by default for workers directly running a Step against JDBC JobRepository.** Standard protection typically involves:

1. Using a **distinct worker login** bound to a runtime group role with minimal DML.
2. Network policies allowing workers to reach the repository only from authorized namespaces/workload identities.
3. Never exposing SQL credentials to end users.
4. Keeping **JobOperator control actions** restricted to the manager/control service API.
5. Auditing/alerting if a worker identity performs unexpected SQL operations.
6. If DB-level enforcement restricting updates to **only that worker's StepExecution** is needed, you must design stored procedures/RLS/custom DAOs and **integration-test all restart/concurrency semantics**; stock JDBC JobRepository does not generate per-worker row-level ACLs.

**Never naively enable RLS by `tenantId` on framework tables** when framework DAOs do not pass tenant scope; metadata SELECT/UPDATE queries can silently hide rows and break lifecycle state.

### 12.2. A Shared JobRepository Must Be Consistent

- Manager and remote partition workers must see the same logical metadata DB/schema.
- Metadata writes must never route to a read-only replica.
- Manager's `JobExplorer` must not read a lagging replica and mistake status as missing.
- `StepExecution.VERSION` provides optimistic locking but does not replace external ownership/fencing.
- If an old worker stays alive after a lease timeout while a new worker runs the same partition, you need quiescence/fencing/business sink guards.

### 12.3. SQL Permissions Do Not Govern Work Scheduling

A worker's ability to write `BATCH_STEP_EXECUTION` does not mean it should be allowed to process every partition. Manager/transport handlers must validate requests, verify `JobInstanceId + StepExecutionId + workerStepName` mappings, and prevent arbitrary modification of another job's StepExecutions. **Broker credentials/ACLs** and **message validation** form an additional defense layer.

## 13. Remote Chunking: Worker Repository Permissions Depend on Topology

In remote chunking, the manager's `ItemReader` packages `ChunkRequest` messages over the broker; workers run `ItemProcessor/ItemWriter` and return `ChunkResponse`. In the typical setup, the **manager** owns `StepExecution`/checkpoints, while workers **do not need to modify JobRepository directly** solely to process chunks.

| Component | Typical Metadata Access | What to Verify |
| --- | --- | --- |
| Remote chunking manager | Read/write JobRepository, StepExecution/JobExecution | DML and sequence grants |
| Remote chunking worker | May have **no** JobRepository connection | Worker writer transaction/transport protocol |
| Remote partitioning manager | Read/write metadata & create partitions | Primary repository, JobExplorer |
| Remote partitioning worker | Read/write StepExecution/ExecutionContext per model | DML, prefix, connection pool |
| Read-only dashboard | JobExplorer/sanitized API | No raw edits |
| Control plane | JobOperator operations per RBAC | Scoped strictly to granted jobs |

**Do not grant `batch_runtime` to a remote chunking worker just because it is named "worker."** Inspect the actual architecture. If the worker also runs its own Job/Step, injects a used `JobRepository` bean, or persists custom ack state in the repository, grant corresponding permissions after testing.

### 13.1. Broker ACLs Are Also a Permission Boundary

With remote chunking over RabbitMQ/Kafka/JMS, workers need broker rights to **consume the right requests**, **publish the right replies**, and access DLQs/retries where applicable. Never give workers broker admin credentials. However, broker ACLs **do not protect** the metadata DB if a worker still holds overly broad JDBC credentials.

## 14. JobExplorer: Read-Only Does Not Mean Exposing Every Field

Spring Batch `JobExplorer` is designed to read metadata such as JobInstances, JobExecutions, and StepExecutions. It offers no lifecycle mutation methods like `JobRepository`; however, it can **read full JobParameters, ExecutionContext, and exit descriptions**.

### 14.1. Three Approaches to Serving Monitoring Data

| Approach | Pros | Risks / Limitations |
| --- | --- | --- |
| Raw SQL account `SELECT BATCH_*` | Deep debugging, minimal code | Exposes contexts/params/stack traces |
| `JobExplorer` in Operations service | More stable framework API than raw SQL | Returning raw domain objects easily leaks data |
| **Sanitized reporting API/view** | Exact field allowlist, easy RBAC | Requires dedicated code and security tests |

**Recommendation for broad dashboards:** never allow unrestricted `BATCH_*` queries and never serialize `JobExecution`/`ExecutionContext` directly into JSON responses. Create **DTOs exposing only safe fields**.

### 14.2. Example Safe Status DTO

```java
record JobExecutionSummary(
        long executionId,
        String jobType,
        String status,
        Instant startedAt,
        Instant endedAt,
        long processedCount) {}
```

This DTO is illustrative. `jobType` should come from an allowlisted name; if `jobName` embeds tenant/customer IDs, do not return it verbatim. `processedCount` is a technical counter, not necessarily equal to unique business records after retries.

Avoid returning:

- `JobParameters.toString()` or raw identifying/non-identifying parameter values;
- serialized `ExecutionContext` maps;
- unsanitized `EXIT_MESSAGE`;
- raw file paths/tenant IDs/credential references;
- full `StepExecution` domain graphs or arbitrary user-supplied attributes.

### 14.3. Reporting Views When Dedicated SQL Access Is Needed

Suppose a DBA creates a **separate reporting schema** `batch_reporting` with a view owned by a principal holding `SELECT` on the underlying metadata:

```sql
-- Run via migration/DBA per policy, never as the dashboard role.
CREATE SCHEMA batch_reporting AUTHORIZATION batch_schema_owner;

CREATE VIEW batch_reporting.job_execution_summary AS
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME
FROM batch_meta.BATCH_JOB_EXECUTION je
JOIN batch_meta.BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID;

-- Dashboard can only reference the reporting view and schema:
GRANT USAGE ON SCHEMA batch_reporting TO batch_dashboard;
GRANT SELECT
    ON batch_reporting.job_execution_summary TO batch_dashboard;
```

**Conditions of this example:** `batch_schema_owner` owns the view and holds read rights on both underlying tables. `batch_dashboard` **has no** grants on `batch_meta`. Standard PostgreSQL views execute using the view owner's privileges against underlying tables; `security_invoker` views and RLS carry different semantics depending on version/config.

**This view does not filter by tenant** and still displays potentially sensitive job names! For multi-tenant systems, add trusted ownership mapping and row filtering, or provide an **API enforcing per-principal authorization** instead of a single shared summary view.

## 15. JobOperator: Who Can Start, Stop, or Restart?

`JobOperator` coordinates with `JobRepository`, `JobExplorer`, `JobLauncher`, and the job registry to support operational actions such as `start`, `stop`, `restart`, and queries. **The framework does not decide which user can invoke which operation on which job.** You must build that security boundary in the control-plane application.

### 15.1. API Security Principles

- Authentication: verify a valid user/service caller.
- Authorization: check **action + job type + tenant/owner scope + environment**.
- Validation: accept only allowlisted job names and parameter keys; never accept arbitrary classes/scripts/SQL.
- Rate limiting/admission: prevent a user from launching hundreds of jobs concurrently.
- Idempotency: guard against double-clicking launch/restart buttons.
- Audit: record who acted, on which execution, the outcome, and reason.
- Response: never return `JobParameters`/serialized contexts/raw errors unless authorized.
- Network: never expose the control API publicly by default; require TLS.
- Async propagation: never assume worker threads automatically inherit the HTTP caller's Spring Security context.

### 15.2. Spring Security Method Security

Spring Security supports `@EnableMethodSecurity` and `@PreAuthorize`. Spring Batch **5.x** example (requires corresponding dependencies and imports):

```java
@Configuration
@EnableMethodSecurity
class BatchControlSecurityConfiguration {
    // Authentication/HTTP SecurityFilterChain configured separately.
}

@Service
public class SafeBatchOperations {

    private final JobExplorer jobExplorer;
    private final JobOperator jobOperator;
    private final BatchAccessPolicy accessPolicy;

    public SafeBatchOperations(
            JobExplorer jobExplorer,
            JobOperator jobOperator,
            BatchAccessPolicy accessPolicy) {
        this.jobExplorer = jobExplorer;
        this.jobOperator = jobOperator;
        this.accessPolicy = accessPolicy;
    }

    @PreAuthorize("hasAuthority('BATCH_RESTART')")
    public Long restart(long executionId) throws Exception {

        JobExecution existing = jobExplorer.getJobExecution(executionId);
        if (existing == null) {
            throw new IllegalArgumentException("Execution unavailable");
        }

        String jobName = existing.getJobInstance().getJobName();

        // Scope authorization is needed beyond the BATCH_RESTART authority.
        Authentication caller = SecurityContextHolder
                .getContext().getAuthentication();
        accessPolicy.requireRestartAccess(caller, jobName, executionId);

        // JobOperator checks the framework's restart preconditions.
        return jobOperator.restart(executionId);
    }
}
```

In this example, `BatchAccessPolicy` is an **application-implemented interface/bean**, not a Spring Batch class. It must resolve user → job/tenant/scope mappings from a **trusted policy store**, never trusting a client-supplied `tenantId`. Unauthorized responses should avoid leaking the existence of out-of-scope jobs per policy.

**Security limitation:** `@PreAuthorize` applies only when the method is invoked through a proper Spring proxy. **Self-invocation** within the same object or direct calls outside the Spring container bypass the interceptor. Protect both the API ingress and service boundaries; never rely solely on annotations placed on a bypassable method.

### 15.3. Never Expose Raw JobOperator Directly

```text
Anti-pattern:
GET  /jobs/{executionId} -> serialize JobExecution verbatim
POST /jobs/{executionId}/restart -> jobOperator.restart(id)
                               (no authentication/authorization)
POST /jobs/start?jobName=...&params=... -> freely pick any job
```

Better pattern:

```text
Authenticated caller
  -> verify role and resource scope
  -> validate jobName/allowed parameters
  -> pass through audited, idempotent command service
  -> JobOperator/JobLauncher
  -> return sanitized response
```

**Never treat a secret URL or hard-to-guess execution ID as an authorization mechanism.** Execution IDs are typically sequential or discoverable; authorization must be enforced server-side.

### 15.4. Stop Does Not Kill a Database Transaction

`JobOperator.stop` generally requests a cooperative stop; a worker mid-commit or not polling stop signals may not halt immediately. Granting `BATCH_STOP` is a sensitive operational privilege requiring a runbook to avoid leaving metadata and sinks out of sync.

For a `JobExecution` stuck `STARTED` after `kill -9`, verify the old process is no longer writing, inspect what the business sink committed, and follow the Spring Batch recovery procedure for your version. Never treat `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'` as a routine "quick fix."

## 16. Authorization by Job, Team, and Tenant

### 16.1. One Shared JobRepository Does Not Isolate Tenants Automatically

If the manager runs two jobs:

```text
job = invoice-import, tenant=A
job = invoice-import, tenant=B
```

`JobRepository` has no built-in row-level policy stating "A cannot see B's JobExecutions." If both teams hold SQL accounts with schema-wide `SELECT`, each can inspect the other's params and contexts.

**Architecture choices based on trust boundaries:**

1. **Separate repositories per environment/tenant** when strict isolation is required and operational cost permits.
2. **Authorized Control API + sanitized responses** over a shared repository, granting zero raw DB access to tenant users.
3. Trusted mapping from execution ID / manifest ID to owner/tenant; never trust arbitrary caller strings.
4. If forced to use RLS/views for DB-level filtering, design compatible DAO/query paths and test **full start/restart/recovery**—never attach RLS straight onto framework tables without context.
5. Business DataSources/credentials must enforce their own tenant isolation; JobRepository ACLs do not protect business sinks.

### 16.2. Operations Admins Do Not Need to Be Superusers

Support staff only need to inspect `jobName`, `status`, duration, and counters within their authorized scope. Holding `BATCH_ADMIN` in the application **never implies** permission to `ALTER TABLE` or `DROP SCHEMA` in PostgreSQL.

**Enforce two-person/approval controls** for high-risk actions: modifying metadata, cleanup, large data backfills, or reprocessing outside approved snapshots.

## 17. JobParameters and ExecutionContext Must Be Minimized

### 17.1. Common Anti-Pattern

```java
// UNSAFE: these values can be persisted into JobRepository.
JobParameters params = new JobParametersBuilder()
        .addString("customerEmail", customerEmail)
        .addString("apiToken", apiToken)
        .addString("sourceFile", rawPrivateFilePath)
        .toJobParameters();
```

`identifying=false` **does not** make a parameter secret or skip persistence; it only affects `JobInstance` identity calculation. `ExecutionContext` is also serialized into the DB and backups; never store credentials or full DTOs in context for "restart convenience."

### 17.2. Replace with Opaque References

```java
JobParameters params = new JobParametersBuilder()
        .addString("manifestId", immutableManifestRef, true)
        .addString("schemaVersion", "v2", false)
        .toJobParameters();
```

`manifestId` should be an identifier free of raw PII/tenant names per data classification, pointing to a manifest in a store with its own authentication/authorization. Knowing a `manifestId` alone does not entitle someone to read the underlying business data.

### 17.3. Partition Names and Error Descriptions

```text
Avoid:
paymentWorker:customerEmail=somebody@example.invalid
paymentWorker:/secure/acme/account-123.csv

Prefer:
paymentWorker:partition-000021
```

Partition names appear in `BATCH_STEP_EXECUTION.STEP_NAME` and may end up in Micrometer metric tags. `EXIT_MESSAGE` may capture stack traces along with input values from exceptions. Use safe error categories, log opaque IDs, and enforce separate audit access controls.

**Authorization is only the second line of defense**: if sensitive data is never persisted in the first place, exposure from a compromised observer or backup stays minimal.

## 18. TLS, Secrets, and Network Boundaries

### 18.1. JobRepository Connections Must Not Use Plaintext

Example PostgreSQL JDBC URL (illustrative address):

```text
jdbc:postgresql://jobrepo-db.batch-platform.svc.cluster.local:5432/batchdb?sslmode=verify-full
```

`verify-full` requires TLS and verifies both certificate trust and hostname per the PostgreSQL JDBC driver. You **must** configure the trust chain/CA and certificate SAN matching the endpoint. Never switch to `sslmode=disable` to bypass certificate errors in production.

### 18.2. Workload-Scoped Credential Management

- Manager, remote partition workers, and Ops API have **distinct DB login identities**.
- Credentials come from a secret manager/managed DB identity, never committed to Git.
- Kubernetes `Secret`s are merely Base64-encoded in manifests, not complete secret management on their own; combine RBAC, encryption at rest, and restricted `get/list secrets` permissions.
- Plan credential rotation carefully since JDBC pools retain existing connections.
- Never place passwords/tokens in `JobParameters`, `ExecutionContext`, logs, or Actuator `/env`.
- Scope credentials to the database/schema and enforce connection pool quotas.
- If a worker Pod is compromised, rotate/revoke **that exact login** without disrupting the entire cluster.

### 18.3. NetworkPolicy and DB Firewalls

In Kubernetes:

```text
Manager Pod -> JobRepository DB: TCP 5432
Worker Pod  -> JobRepository DB: TCP 5432 if remote partitioning requires
Ops API     -> reporting view/API backend per policy
User browser: NEVER allowed direct connection to DB port
```

Configure egress NetworkPolicies strictly for intended destinations (plus DNS if needed), DB firewalls/security groups, and TLS auth. Core Kubernetes NetworkPolicies filter by Pod/IP/namespace labels and **do not natively understand FQDNs**; if FQDN policies are needed, verify your CNI's capabilities.

**Network isolation alone does not replace database authorization.** A compromised worker can still abuse its granted credentials, so DB grants must bound blast radius.

## 19. Protecting JobRepository from Load Abuse and Lock Contention

Least privilege not only blocks unauthorized edits but also shrinks the **blast radius** of a misbehaving worker.

### 19.1. JobRepository Is a Shared Resource

Scaling to 100 workers, each with a 10-connection pool:

```text
100 workers × 10 connections/worker = 1,000 connections
+ manager/control-plane connections
```

If PostgreSQL only has roughly 200 connections available for the service, the system saturates before throughput scales. This is a capacity illustration, **not** a hard limit. Size pools by **total Pods × DataSources × concurrency**, not a single Pod's config.

### 19.2. Behaviors Requiring Rate Limits

- Creating endless new JobInstances because an identifying `run.id` changes continuously.
- Repeatedly launching/restarting the same batch snapshot.
- Polling `JobExplorer.findRunningJobExecutions` too aggressively across many dashboards.
- Full-table scans on `BATCH_*` every second once the repository grows large.
- Persisting huge `ExecutionContext` payloads on every chunk.
- Setting massive partition counts causing `StepExecution` insert/update storms.
- Allowing a user to `stop`/`restart` thousands of jobs beyond capacity.

Here, **application RBAC + rate limits/admission + quotas** directly reinforce throughput and restartability.

### 19.3. Backups and Restores Are More Than Copying Data

JobRepository backups must stay reasonably aligned with the business sink and source manifests to avoid rolling metadata back to an older point while newer business effects are already committed. After a restore, replays may occur; idempotent writers and reconciliation are mandatory.

Backup accounts/read replicas can read sensitive `JobParameters`/contexts. Backup files require encryption, access controls, retention limits, and access audits matching production metadata.

## 20. Auditing: Who Started, Stopped, Restarted, or Altered Permissions?

### 20.1. Separating Application Audit and DB Audit

| Layer | Must Record | Should NOT Record |
| --- | --- | --- |
| Control API audit | Caller ID/role, action, job type, execution ref, outcome, timestamp | Raw JobParameters, credentials |
| DB audit | DB login, connection source, unusual DDL/DML, correlation | Sensitive bind parameter values if captured |
| Security audit | GRANT/REVOKE, secret rotation, denied accesses | Secret values |
| Batch lifecycle | JobInstance/JobExecution/StepExecution statuses, checkpoint metadata | Raw business items in logs |
| Incident tracking | Recovery/cleanup rationale, approval ID, and evidence | Screenshots containing unmasked PII |

**DB audits cannot identify end users** if every request flows through the same `ops_api_login`. The application must log caller/permission decisions to a separate trusted audit store; correlate via non-sensitive request/correlation IDs.

### 20.2. Do Not Log SQL Bind Values When Troubleshooting Permissions

When debugging `permission denied`, you may log:

```text
db_role=batch_worker_login
operation=update_step_execution
relation=batch_meta.batch_step_execution
sqlstate=42501
job_type=invoice_import
outcome=denied
```

Avoid printing full SQL statements with `JobParameters`, `ExecutionContext`, or full exception messages carrying payloads. Legacy JobRepository rows might even contain secrets from earlier misdesigns; troubleshoot using object/permission names and sanitized logs.

## 21. End-to-End Authorization Testing

### 21.1. Core Test Matrix

| Test ID | Principal | Scenario | Expected Result |
| --- | --- | --- | --- |
| P01 | Migration | Create new tables/sequences in test schema | Permitted per pipeline |
| P02 | Runtime manager | `start` new job | Creates JobInstance/JobExecution cleanly |
| P03 | Runtime manager | Update step status/counters | `UPDATE` and optimistic locking succeed |
| P04 | Runtime manager | Save/load ExecutionContext | Checkpoint restart works |
| P05 | Runtime partition worker | Update partition StepExecution | Permitted when topology requires |
| P06 | Repo-less remote chunking worker | Run chunk without JDBC credentials | Requires no excess DB permissions |
| P07 | Runtime | Attempt `DROP TABLE` | Blocked |
| P08 | Runtime | Attempt `DELETE` metadata | Blocked |
| P09 | Runtime | Attempt `TRUNCATE` metadata | Blocked |
| P10 | Runtime | Allocate ID via sequence | No `permission denied for sequence` |
| P11 | Observer | Read allowed summary | Permitted |
| P12 | Observer | `UPDATE` status/context | Blocked |
| P13 | Dashboard user | Request raw `ExecutionContext` | 403/filtered per policy |
| P14 | Viewer | Call `restart` | 403, no new execution created |
| P15 | In-scope operator | Restart failed execution | Targets right JobInstance and audited |
| P16 | Tenant A operator | Restart tenant B job | Generic 403/404 per policy |
| P17 | Unknown execution ID | Restart/stop | Leaks no out-of-scope metadata |
| P18 | Worker service | Lose DB connection | Clear retry/failure, no fake success |
| P19 | Staging DBA | Reapply grants post-migration | Runtime keeps working, observer stays read-only |
| P20 | Compromised worker identity | Attempt DDL and cross-schema writes | Permission denied |
| P21 | 20 concurrent workers | Update StepExecutions | No grant errors, optimistic locking holds |
| P22 | Rotated credential | Pool reconnects and continues | No raw credentials leaked in logs |
| P23 | Wrong schema prefix | Launch test | Fails clearly; creates no tables in `public` |
| P24 | JobRepository failover | Worker continues/recovers per policy | Metadata/restartability intact |
| P25 | Backup/reporting user | Query raw params table | Denied if restricted to views |
| P26 | Read-only replica | Status query | Never routes JobRepository writes to replica |
| P27 | Stop during chunk commit | Operator action per policy | Transaction correctness preserved |
| P28 | Metadata DB restore drill | Reconcile source/sink | No missing/duplicate side effects |

### 21.2. Tests Must Run Under the Exact DB Login

A test running as PostgreSQL user `postgres` to verify JobRepository start/restart **does not prove** `batch_worker_login` grants work. Integration tests must launch manager/workers using **the same identity/role pattern and property bindings** as production (in an isolated test database).

### 21.3. Full Restart Test Contract

```text
Given:
  immutable manifest M
  job parameters identifying manifestId=M
  8 logical partitions, stable names
  manager login=batch_manager_login
  worker login=batch_worker_login
  sink idempotent by (manifestId, businessKey)

When:
  start job
  force worker partition-0003 to fail after some committed chunks
  verify StepExecution FAILED/appropriate state
  restart SAME JobInstance with same identifying parameters

Then:
  completed logical partitions do not rerun unexpectedly
  partition-0003 resumes/replays safely per ItemStream contract
  metadata SQL ops all permitted
  no runtime principal has DELETE/TRUNCATE/DDL privileges
  sink unique keys and totals equal immutable manifest
  audit records restart caller and result
```

**This is a test contract**, not an assertion that it was already executed. If source/sink/JobRepository use different transaction managers, tests must include crashes **after sink COMMIT but before metadata update** to prove idempotency.

### 21.4. Harmless Negative SQL Assertions

In CI, query `has_table_privilege`/`has_sequence_privilege` and execute denied statements **inside an isolated DB**. Never test `DROP/DELETE/TRUNCATE` against a repository holding production JobInstances. Afterward, verify the schema remains intact and no metadata changed.

### 21.5. Do Not Test Only "Authorized Users"

An API might return 200 for the right role while **skipping per-job authorization**. Mandatory checks:

- User A cannot view/stop/restart job B.
- Modifying `executionId` in a URL cannot escape scope.
- A user whose permissions are revoked mid-session/mid-token is handled per policy.
- Background schedulers/service accounts use their own permissions, never inheriting the launching user's admin rights.
- Tampering with broker request messages to target another StepExecution is rejected by protocol.
- Queries/exceptions/traces expose no parameters/contexts when denied.

## 22. Runbook: `permission denied` While a Job Is Running

### Step 1 — Gather Minimal Context

Record safe `jobName`, JobInstanceId, JobExecutionId, StepExecutionId, process role, actual DataSource, SQLSTATE (PostgreSQL missing privilege is typically `42501`), and schema/table/sequence name; avoid logging raw payloads or credentials.

### Step 2 — Distinguish Auth Failures from Permission Failures

- `password authentication failed`: wrong credential/rotation/trust.
- `permission denied for schema`: missing schema `USAGE`.
- `permission denied for relation`: missing table privilege.
- `permission denied for sequence`: missing `USAGE` on ID sequence.
- `relation does not exist`: wrong prefix/search path, missing migration, or different object name; **never assume it means missing SELECT**.
- `read-only transaction`: connection routed to replica or read-only session.
- Optimistic lock exception: `VERSION` conflict, **not** a simple permission denied.

### Step 3 — Identify the Actual Principal

In an authorized investigation/test database:

```sql
SELECT current_user, session_user, current_database(), current_schema();
```

With connection pooling and `SET ROLE`, `current_user` can differ from `session_user`. Inspect group role inheritance, secret injection, and worker/manager URLs; never rely solely on environment variable names.

### Step 4 — Match Schema Against Version

Check `BATCH_` prefix, `batch_meta` schema, and table/sequence lists. Spring Batch 5.2 may use `BATCH_JOB_SEQ`; 6.1 docs specify `BATCH_JOB_INSTANCE_SEQ`. Verify the deployed artifact version before granting on the wrong object.

### Step 5 — Assess Transaction Outcomes

If a worker committed to the business DB yet failed checkpointing, **do not blindly retry**. Reconcile the sink ledger and whether job metadata remains `STARTED`/`FAILED` before rerunning.

### Step 6 — Apply Controlled Permission Fixes

Grant only the exact missing privilege on the exact object/schema/role via an approved migration/DBA path; never grant superuser or `ALL PRIVILEGES`. Log the audit change and rollback plan.

### Step 7 — Recover Under the Right JobInstance

Quiesce/fence old workers if necessary; use the Spring Batch recovery/restart procedure supported for your version while keeping input snapshots/partition mappings intact. Never directly edit `BATCH_*` status as a default fix.

### Step 8 — Reconcile Before Declaring Success

Verify expected partitions, read/write counts, unique business sink records, totals/checksums, and external side effects. Fixing permissions does not mean the job automatically finished cleanly.

### Step 9 — Add a Regression Test

Save the `permission denied` test case and update schema grants/migration reviews so the failure never recurs on a future worker generation.

## 23. Runbook: Suspected Unauthorized JobRepository Access

1. **Scope:** identify principal, network origin, tables/sequences, SQL operations, timeframe, and incident blast radius.
2. **Contain:** revoke/disable compromised credentials per IR policy; weigh job availability and replace identities cleanly.
3. **Preserve evidence:** DB audits, WAL/backup snapshots, application audits; never paste full contexts into chat.
4. **Inspect metadata changes:** statuses, VERSION, ExitStatus, execution parameters, contexts, sequence usage, unexpected cleanups.
5. **Reconcile business state:** expected manifest/source vs. actual sink; check for double processing, skipped partitions, external effects.
6. **Quiesce/fence active workers** before repairing metadata so two generations do not overwrite each other.
7. **Controlled restore:** never overwrite `BATCH_*` tables from an old backup into a live DB without accounting for sink consistency.
8. **Rotate secrets, tighten grants**, audit replicas/backups and dashboards that had read access.
9. **Verify end-to-end:** safe start/stop/restart tests, negative grant assertions, business reconciliation.
10. **Postmortem:** add detection for DDL/DELETE, unauthorized JobOperator actions, abnormal launches, and RBAC changes.

**Important:** restoring metadata from backup can make the framework "forget" business commits made after the backup timestamp. Idempotency/reconciliation is a mandatory part of DR; never treat DB restore alone as complete recovery.

## 24. Case Study: Three Roles, 16 Workers, and a Shared JobRepository

### 24.1. Initial Design

An order-processing team ran:

- One Spring Batch manager running remote partitioning.
- 16 worker JVMs on Kubernetes.
- PostgreSQL storing JobRepository + business tables in the same database/schema.
- Control API calling `JobOperator` without per-tenant authorization.
- Dashboard running `SELECT * FROM BATCH_JOB_EXECUTION_PARAMS`.
- Every Pod using a PostgreSQL admin login "to simplify migrations."

During a support ticket, staff holding `BATCH_VIEW` saw source file paths containing customer IDs; one recovery action manually set `STATUS='COMPLETED'` without checking the sink. After a rolling deploy, some workers had mismatched schema grants and failed saving checkpoints.

### 24.2. Remediation Plan

1. Create schema `batch_meta` holding strictly the six metadata tables and sequences for the Spring Batch version.
2. Separate the migration identity/schema owner; remove DDL credentials from runtime.
3. Give the manager and remote partition workers **separate logins** inheriting group role `batch_runtime` with minimal DML.
4. Give the read-only operations service `batch_observer` or restrict it to sanitized reporting views—**never** grant direct SQL to end users.
5. Add Spring Security to the Control API, guarding `start`/`stop`/`restart` by job/tenant scope and auditing callers.
6. Keep only opaque `manifestId` in JobParameters; store logical offsets/ranges/keys needed for restarts in ExecutionContext.
7. Remove DB superusers from pods; inject secrets via platform; enforce TLS and NetworkPolicies.
8. Configure `@EnableBatchProcessing` pointing to `batch_meta.BATCH_` with the metadata DataSource/TransactionManager.
9. Test remote partition workers writing checkpoints, manager reading summaries, observer blocked from updates, and runtime blocked from DDL/DELETE.
10. When a worker fails after business COMMIT, idempotent writers ensure replays do not duplicate data.
11. During schema migrations or Spring Batch upgrades, CI checks tables/sequences/GRANTs and rolling compatibility.
12. Measure total DB connections, metadata update latency, and partition makespan before and after scaling.

### 24.3. Success Indicators

| Indicator | Illustrative Target |
| --- | --- |
| Runtime DB DDL permission | None |
| Runtime metadata DML | Only required operations |
| Observer write permission | None |
| Unauthorized API restart | Rejected, creates no JobExecution |
| Cross-tenant metadata visibility | None via public dashboard |
| Worker restart after failure | Resumes exact logical partition |
| Source/sink reconciliation | Expected IDs/totals = actual |
| Shared credential between worker and DBA | None |
| Migration grants regression | Caught by CI |
| JobRepository DB connection budget | Within benchmarked capacity |

**This is an illustrative case study**, not a report of a deployed benchmark.

## 25. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "JobRepository only holds metadata so anyone can read it." | Params, contexts, and exit messages can contain sensitive data. |
| "Spring Batch JobRepository enforces per-user RBAC by default." | JDBC repositories use the DB account; the app must enforce separate authorization. |
| "`@PreAuthorize` alone keeps the DB safe." | SQL credentials can still be used directly if leaked. |
| "DB GRANTs control which user can restart a job." | The DB sees a service login; app RBAC is needed per caller/job. |
| "Runtime needs CREATE/ALTER rights to boot." | DDL belongs to the migration role; runtime needs minimal DML. |
| "`GRANT ALL ON DATABASE` is the fastest fix for missing permissions." | Overly broad and doesn't fix schema/sequence mapping bugs. |
| "`USAGE ON SCHEMA` also grants sequence nextval." | Sequences require their own privilege. |
| "`SELECT ON TABLE` includes sequence nextval." | No. |
| "`GRANT ON ALL TABLES` applies to future tables." | Applies only to existing objects; use default privileges or re-granting policies. |
| "Remote partitioning workers only need SELECT." | Workers typically write StepExecution/checkpoints to the JDBC repository. |
| "Every remote chunking worker needs JDBC repository credentials." | No; depending on topology, many workers only process chunks from the broker. |
| "JobExplorer is read-only so dashboards can expose all outputs." | JobExplorer reads raw params/contexts; sanitize and authorize outputs. |
| "An Execution ID is secret enough to authorize restarts." | IDs are not authorization tokens. |
| "Role BATCH_ADMIN means DB superuser." | App roles and DB roles are two separate layers. |
| "Tenant RLS can be enabled straight on BATCH_* without testing." | Can break framework DAOs and restart semantics. |
| "`identifying=false` protects a JobParameter." | No; the parameter is still persisted. |
| "ExecutionContext stays only in memory." | It is persisted for restarts and can appear in backups. |
| "Optimistic locking VERSION enforces user permissions." | VERSION detects concurrency conflicts, not authorization. |
| "Proper DB grants prevent duplicates on lost replies." | You still need business idempotency and reconciliation. |
| "Worker IP is a good ID for partition authorization." | Pod IPs change and are unstable across retries/restarts. |
| "A DB read replica can serve primary repository writes." | Replicas are typically read-only and lag in consistency. |
| "A Stop request must kill workers immediately." | Stop follows lifecycle/transaction semantics, unlike kill. |
| "Having backups makes metadata restores always safe." | Metadata and business sink timestamps can diverge. |
| "Adding 100 workers has no effect on the repository." | Pools, locks, sequences, and checkpoint writes create shared bottlenecks. |
| "Operators need full JobParameters to investigate." | Allowlisted summaries and restricted audits usually suffice. |
| "If it works as user postgres, runtime has enough rights." | Superusers bypass grants; always test with the actual login. |

## 26. Self-Check Questions

**Question 1.** A remote partitioning worker has `SELECT` on all `BATCH_*` tables but lacks `UPDATE`. What happens?

*Hint:* The worker can read metadata yet fails to persist StepExecution/ExecutionContext; manager coordination and restarts break. Test using the runtime login and grant only needed privileges, never superuser.

**Question 2.** A user holds `BATCH_RESTART` authority but belongs only to tenant A. The user changes `executionId` to target job B. Is that enough to allow the restart?

*Hint:* No. The API must verify **resource scope/ownership** after authentication, not just a generic role.

**Question 3.** `GRANT USAGE ON SCHEMA batch_meta` is present, yet job launch fails with `permission denied for sequence batch_job_seq`. What should you check?

*Hint:* `USAGE ON SEQUENCE`, exact object name/role/version, and role inheritance; schema usage alone is insufficient.

**Question 4.** Should `DELETE` be granted to `batch_runtime` so jobs can delete their own old history?

*Hint:* Not by default. Cleanup is a separate maintenance task governed by retention policies, because metadata is needed for restarts and audits.

**Question 5.** Why can `JobExplorer` leak sensitive data despite being read-only?

*Hint:* Params, contexts, and exit descriptions may contain IDs, PII, or secrets if the application was poorly designed.

**Question 6.** Spring Batch 5.2 and 6.1 can use different JobInstance sequence names. What must be done before running GRANTs/migrations?

*Hint:* Verify the DDL/metadata in the exact artifact version and DB catalog instead of guessing names.

**Question 7.** A worker committed to the sink yet failed to save StepExecution because its role was REVOKED mid-job. Can it be restarted unconditionally?

*Hint:* Not yet. Reconcile the sink, preserve snapshot/partition mappings, and verify idempotency before re-driving.

**Question 8.** Does setting `JobParameters.identifying=false` on a password prevent storing it in JobRepository?

*Hint:* No. Never put credentials in JobParameters; use secrets management.

**Question 9.** Why should dashboards return sanitized DTOs instead of raw `JobExecution` objects?

*Hint:* Domain objects contain metadata, params, contexts, and potentially sensitive details; enforce field allowlists and auth scoping.

**Question 10.** There are 20 workers, each with two 10-connection pools, plus a manager with 15 connections. The repository DB has under 200 connections available. What is the risk?

*Hint:* Workers alone could demand 20 × 2 × 10 = 400 connections if both pools point to the repository; budget per DataSource and cluster-wide rather than guessing from Pod count.

## 27. Production Checklist

- [ ] Identified JobRepository type (JDBC or other implementation), database vendor, and Spring Batch version.
- [ ] Threat model covers params tables, contexts, exit messages, user APIs, backups, and raw SQL access.
- [ ] Metadata schema separated from business schemas where appropriate.
- [ ] Metadata schema/migrations match the exact artifact version; sequence names verified.
- [ ] Runtime role has only required schema `USAGE`, table DML, and sequence privileges.
- [ ] Runtime lacks DDL/owner/superuser, `DELETE`, and `TRUNCATE` by default.
- [ ] Migration/owner role separated from runtime logins and restricted to approved pipelines.
- [ ] Cleanup/retention uses a dedicated role and runbook with backups and approvals.
- [ ] Observers/read-only dashboards have no `UPDATE` on metadata.
- [ ] Raw observer access granted only with explicit acceptance of params/context risks; broad dashboards use sanitized APIs/views.
- [ ] Role membership/inheritance and PUBLIC grants audited in PostgreSQL.
- [ ] Schema, table, and sequence grants verified separately without confusing `USAGE`.
- [ ] Post-migration processes review/reapply grants on new objects.
- [ ] Spring Batch `tablePrefix`, DataSource/TransactionManager, and DB schema align.
- [ ] Production Spring Boot schema auto-init disabled or strictly controlled.
- [ ] Manager and workers use separate login identities for auditing and rotation.
- [ ] Remote partitioning workers hold sufficient privileges to checkpoint/update metadata.
- [ ] Remote chunking workers hold no repository credentials when topology does not need them.
- [ ] JobRepository writers connect to a primary/consistent metadata store, never a stale replica.
- [ ] Business source/sink DataSources use separate permissions, never merged with schema owner.
- [ ] DB GRANTs are never treated as end-user/tenant authorization.
- [ ] Control API enforces authentication, per-job/tenant/action authorization, and auditing.
- [ ] `@EnableMethodSecurity` operates on Spring-managed entry points; not bypassed via self-invocation.
- [ ] `start`/`stop`/`restart` validated, rate-limited, and verified against the exact JobInstance.
- [ ] Execution IDs, manifest IDs, and trace IDs are never treated as credentials.
- [ ] `JobParameters` contain no raw PII, passwords, API keys, or sensitive paths.
- [ ] `ExecutionContext` stores only needed checkpoints/references, never serialized DTOs/secrets.
- [ ] Partition/step names are safe; never embed raw tenant/customer IDs.
- [ ] Exit descriptions/logs/traces sanitized, printing no SQL bind values.
- [ ] Database TLS verifies hostname/trust chain; secrets absent from Git and `JobParameters`.
- [ ] Kubernetes NetworkPolicy/DB firewall blocks unneeded traffic.
- [ ] Actuator `/env`/`/heapdump`/`/logfile` and DB backups protected.
- [ ] Budgeted total DB connections, locks, and metadata updates when scaling remote workers.
- [ ] Negative tests verify runtime `DELETE/TRUNCATE/DDL` denied and observer `UPDATE` denied.
- [ ] Positive tests verify launch/ID generation, StepExecution updates, context save/load, and restarts.
- [ ] Tested unauthorized restarts and cross-tenant execution ID tampering.
- [ ] Tested worker failure after sink COMMIT before metadata update; writers are idempotent.
- [ ] Runbook ready for stale `STARTED`, quiescing/fencing old workers, and supported recovery.
- [ ] Never directly edit `BATCH_*` tables to fake completion.
- [ ] Source vs. sink data reconciliation completed before publishing business outputs.
- [ ] DB audits capture grants, DDL/DELETE, abnormal metadata modifications, and access.
- [ ] Procedures ready for credential rotation/revocation and restoring metadata alongside business state.
- [ ] Staging/production privilege parity checked after migrations and rolling updates.

## References

- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): JDBC repository, table prefix, transaction/isolation settings.
- [Spring Batch 5.2 — Java Configuration](https://docs.spring.io/spring-batch/reference/5.2/job/java-config.html): `@EnableBatchProcessing`, `dataSourceRef`, and `transactionManagerRef`.
- [Spring Batch 6.1 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): `@EnableJdbcJobRepository` and prefix/schema options.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html): tables/columns and `BATCH_JOB_SEQ`.
- [Spring Batch 6.1 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `ExecutionContext`, optimistic locking, and `BATCH_JOB_INSTANCE_SEQ`.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, `start`/`stop`/`restart`.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote partitioning/remote chunking and metadata concerns.
- [Spring Batch Integration — Externalizing Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote worker access and request/reply.
- [Spring Batch — Restarting Jobs](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ExecutionContext`, checkpoints, and restart behavior.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and authorization.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): HTTP route authorization.
- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html): schema/table/sequence privileges.
- [PostgreSQL — REVOKE](https://www.postgresql.org/docs/current/sql-revoke.html): revoking privileges and PUBLIC.
- [PostgreSQL — Role Membership](https://www.postgresql.org/docs/current/role-membership.html): inheritance/group roles.
- [PostgreSQL — Default Privileges](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html): post-migration new objects.
- [PostgreSQL — Information Functions](https://www.postgresql.org/docs/current/functions-info.html): `has_table_privilege` and `has_sequence_privilege`.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure/authorization, avoiding metadata/config leaks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, and checks.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle/rotation.

**Key takeaway:** **JobRepository is part of Spring Batch's control and recovery system, not a harmless log table.** Separate **migration ownership, runtime DML, read-only reporting, and application RBAC**, grant exact **schema/table/sequence permissions**, protect `JobParameters`/`ExecutionContext`, inspect worker topology before granting rights, and test **start–fail–restart** using the actual service identities. For distributed workloads, final results are trustworthy only when **metadata is updated legitimately, access permissions are properly scoped, and the business sink is reconciled with zero missing or duplicate data**.
