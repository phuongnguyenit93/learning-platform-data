# Isolating Connection Details, History, and Errors per Target

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When a system deploys across multiple databases, each target may differ in host, database name, schema, DBMS version, account, privileges, migration history, and data state. If a pipeline shares an ambiguous connection configuration or merges logs across targets, teams risk hitting the wrong database, reading the wrong history, or mishandling an error isolated to a single target.

This lesson in the **Multiple Databases** chapter teaches how to isolate **connection details, history, and errors per target**. The focus is on explicit target identification; separating connection profiles and secrets; pinning schemas, `DATABASECHANGELOG`, and `DATABASECHANGELOGLOCK`; recording per-database results; classifying errors; and orchestrating retries/resumes without disrupting already-completed targets.

The scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module teaches managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Isolate Each Target?

Suppose a release updates four databases:

- `customer_db` on PostgreSQL for Customer Service.
- `order_db` on PostgreSQL for Order Service.
- `billing_db` on MySQL for Billing Service.
- `analytics_db` on a dedicated reporting cluster.

Each target has different endpoints, credentials, schemas, history tables, DBMS versions, and readiness states. A job may connect cleanly to `customer_db` while failing on `billing_db` due to expired credentials. A changeset may already be executed on `order_db` yet remain pending on `analytics_db`.

Per-target isolation helps:

1. Identify exactly which database is being modified.
2. Prevent accidentally using another service's credentials or schema.
3. Know which changesets ran on each specific database.
4. Scope errors and clear ownership.
5. Retry a failed database without blindly re-running already-succeeded databases.
6. Maintain dedicated audit evidence per target.
7. Contain blast radius when one database is slow, unreachable, or locked.

**A single release can span multiple databases, yet every Liquibase run must still target one explicit connection.** Never treat a list of pipeline URLs as one unified connection sharing one history state.

## 2. Target Identification Independent of Connection Strings

Every database should carry a stable, human-readable **target ID** free of secrets. Example:

| Target ID | Environment | DBMS | Database | Owner |
|---|---|---|---|---|
| `customer-prod-a` | production | PostgreSQL | `customer_db` | customer-team |
| `order-prod-a` | production | PostgreSQL | `order_db` | order-team |
| `billing-prod-a` | production | MySQL | `billing_db` | billing-team |
| `analytics-prod-a` | production | PostgreSQL | `analytics_db` | data-platform |

The target ID is a label in orchestration and logs. It does not need to equal the database name or JDBC URL. Maintain the mapping between target ID and connection profile in one controlled place.

Never place passwords, tokens, credentialed connection strings, or sensitive details inside target IDs, job names, changelogs, or logs.

Before running `update`, the pipeline should print the target ID, environment, DBMS, database/schema alias, and changelog revision for operator confirmation. Displayed metadata must be sanitized so passwords or secret connection parameters never leak.

## 3. Separating Four Concepts: Target, Connection, Schema, and History

These concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| **Target** | Logical destination managed by the release | `order-prod-a` |
| **Connection profile** | Connectivity details to open a session to the target | JDBC URL, user, secret, TLS |
| **Schema** | Namespace holding application objects and/or history tables | `orders` |
| **History location** | Location of Liquibase history and lock tables | Schema storing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` |

A target can connect to a database and manage a specific schema inside it. In some DBMSs, database and schema are distinct scopes; in others, terminology and namespaces differ.

If the connection is right yet the default schema is wrong, Liquibase may create history tables or objects in an unintended location. If the application schema is right yet the history table resides in the wrong place, teams may read stale state or initialize a split history unintentionally.

Therefore, each target must explicitly declare its database, application schema, default schema, and history schema according to DBMS/Liquibase capabilities.

## 4. One Connection Profile per Target

A connection profile should define at minimum:

- Target ID and environment.
- Matching JDBC URL or endpoint.
- Default database/catalog and schema.
- Username/service account.
- Secret reference (never plaintext secret values in the repository).
- TLS/SSL mode, certificates, or truststore if required.
- Expected DBMS/driver version.
- Master Liquibase changelog.
- History table/schema and lock table/schema.
- Appropriate timeouts and connection policies.

**Conceptual** manifest example:

~~~yaml
targets:
  customer-prod-a:
    dbms: postgresql
    connectionProfile: secret://prod/customer-db-migrator
    database: customer_db
    defaultSchema: customer
    changelog: db/changelog/customer/master.yaml
    historySchema: customer
    owner: customer-team

  billing-prod-a:
    dbms: mysql
    connectionProfile: secret://prod/billing-db-migrator
    database: billing_db
    defaultSchema: billing
    changelog: db/changelog/billing/master.yaml
    historySchema: billing
    owner: billing-team
~~~

This manifest is interpreted by a pipeline or deployment controller; it is **not a built-in configuration file natively read by Liquibase**. The `connectionProfile` field is strictly a secret manager reference. Never write real passwords or tokens into YAML, Git, or artifacts.

## 5. Never Share One Default URL Across Targets

A dangerous mistake is passing a target ID to a pipeline while falling back to a shared default URL. For instance, a job named `liquibase-order-prod` runs while `DB_URL` still points to `customer_db`.

To prevent this:

1. Map each target ID to exactly one connection profile.
2. Require target ID as a mandatory job parameter with zero implicit production fallbacks.
3. Prior to execution, verify actual host/database/schema via read-only queries.
4. Compare returned database metadata against the approved target manifest.
5. Abort if target alias, DBMS, or schema disagrees.
6. Log target ID and non-sensitive fingerprints in the release record.

Do not verify hostname alone. One cluster can host many databases or schemas. Verify database/catalog, schema, and service account identity using DBMS-appropriate checks.

## 6. Isolating Credentials and Access Privileges

Each target should have a dedicated migration service account or at minimum a strictly scoped privilege set. A migration account typically needs rights to:

- Connect to the target database.
- Read required metadata/schemas.
- Create and update `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Execute DDL/DML within the managed schema scope.
- Create indexes, constraints, sequences, or routines when changesets require them.
- Access explicitly designed supporting objects.

Never grant DBA or superuser privileges to every job unnecessarily. Migrations creating extensions, users, roles, or grants may need elevated rights; separate those steps into governed DBA tasks rather than expanding permanent pipeline permissions.

Credentials for `customer_db` must never be injected into the `billing_db` job. If a pipeline can access multiple secrets, scope secret access per job/target so one misconfiguration cannot expose all connection credentials.

## 7. Managing Secrets Securely

Practical rules:

- Store passwords, tokens, and certificate private keys in a secret manager or CI/CD secret store.
- Inject secrets only into jobs needing that specific target.
- Prefer short-lived or rotated credentials where the platform supports them.
- Never commit properties files containing real passwords.
- Never dump all environment variables when debugging.
- Never enable JDBC/HTTP logging at levels that print credentials or sensitive payloads.
- Never put passwords into process names, artifacts, command logs, or tickets.
- Revoke legacy tool credentials once cutover is verified.
- Separate migration accounts from runtime application accounts where appropriate.

If using `liquibase.properties`, store non-secret templates in the repository and supply sensitive values at runtime. Environment-variable/property interpolation syntax depends on execution mode and version; verify your exact Liquibase/CLI/plugin mechanism first rather than assuming an arbitrary placeholder expands automatically.

## 8. Verifying the Target Before Opening Migrations

Before calling `update`, run read-only verification checks:

1. Open a connection using the selected profile.
2. Query DBMS type and server version.
3. Query active database/catalog.
4. Query active schema and session user.
5. Verify read permissions on metadata and history tables.
6. Confirm target alias matches the manifest.
7. Confirm the master changelog exists in the artifact.
8. Confirm no other job currently owns the same database migration.

Illustrative queries (syntax varies by DBMS):

~~~sql
SELECT CURRENT_USER;
~~~

On PostgreSQL, check:

~~~sql
SELECT current_database(), current_schema(), current_user;
~~~

On MySQL, check:

~~~sql
SELECT DATABASE(), CURRENT_USER();
~~~

Never use one generic SQL query across all DBMSs. Pipelines can use adapters or dialect-specific verification steps. If the target cannot be verified, halt before `update`.

## 9. DATABASECHANGELOG Is Isolated per Target Database

Liquibase uses **DATABASECHANGELOG** to record processed changesets. In standard configurations, this table lives inside the target database/schema of each run.

This means:

- `customer_db` maintains its own history.
- `order_db` maintains its own history.
- `billing_db` maintains its own history.
- A changeset may be `EXECUTED` in `customer_db` while absent from `order_db`'s history.
- Checksums and history for each target must be inspected on that exact target.

Reference query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Table names, schemas, and column sets may vary by configuration and version. Always query the exact target history schema/database; never inspect history in one database and infer another database updated.

**`DATABASECHANGELOG` is a target's local history**, not a centralized registry automatically synchronizing state across all databases.

## 10. DATABASECHANGELOGLOCK Also Belongs to Target Scope

Liquibase uses **DATABASECHANGELOGLOCK** to coordinate Liquibase processes sharing that lock table. Normally, each target has a lock table paired with its history table.

This table prevents two Liquibase processes from executing uncoordinated migrations against the same history. However:

- Locking `customer_db` does not lock `order_db`.
- Liquibase locks do not block Flyway or DBAs running manual SQL.
- Locks do not replace DBMS row/table/metadata locks.
- If two independent changelogs use two separate lock tables yet modify the same object, they do not coordinate with each other.

When multiple applications/changelogs share one database, choosing shared vs. separate history/lock tables must be an intentional design decision. Sharing yields unified history and mutual serialization; separating isolates histories while shifting object-conflict coordination to the orchestrator.

## 11. Configuring History Table Names and Schemas

Liquibase allows customizing history and lock table names—and the schemas/catalogs holding them—according to your version and DBMS properties.

Common properties include:

- `databaseChangeLogTableName`
- `databaseChangeLogLockTableName`
- `liquibaseSchemaName`
- `defaultSchemaName`
- `liquibaseCatalogName` or matching catalog properties per DBMS/version.

Exact property names, config locations, and parameter syntax vary across CLI, Maven/Gradle plugins, and Spring Boot. Verify against your exact version.

Example target with a dedicated history schema:

~~~text
Application objects: customer.*
Liquibase history:   migration_meta.DATABASECHANGELOG
Liquibase lock:      migration_meta.DATABASECHANGELOGLOCK
~~~

Across separate databases, identical `DATABASECHANGELOG` table names never conflict because they reside in separate databases. If multiple logical targets actually share one physical database/schema, consider dedicated history schemas or table names and understand coordination implications.

Never rename history/lock tables arbitrarily after deployment. Moving them causes Liquibase to miss prior history and create a fresh history table, making old changesets appear pending.

## 12. One Physical Database, Multiple Schemas or Logical Targets

Sometimes one PostgreSQL database holds multiple application schemas: `customer`, `orders`, and `billing`. They may be treated as logical targets while still sharing resources and the transaction engine of one database.

Decide:

- Does each schema have its own master changelog or one shared master?
- Do schemas share one `DATABASECHANGELOG` or maintain separate histories?
- If histories are separate, are lock tables also separate or serialized database-wide?
- Which changesets touch cross-schema objects?
- Who owns migrations for shared schemas?
- Does the pipeline prevent two jobs from modifying dependent objects concurrently?

Two logical targets inside one physical database are not as isolated as two database instances. They contend on locks and resources, and cross-schema DDL introduces dependencies. Splitting history tables alone does not isolate transactions or object locks.

With shared history, changesets across domains need non-conflicting identities and reviewed include ordering. With separate histories, orchestration must prevent inter-job conflicts.

## 13. Shared Changelog Across Targets vs. Separate Changelogs

Both models can fit depending on context:

| Criterion | Shared Changelog | Per-Target Changelog |
|---|---|---|
| Identical schemas | Well-suited | Can cause duplication |
| Differing schemas | Needs explicit DBMS filters/branches | Expresses differences cleanly |
| Changeset identity | Same id/author/filename recorded separately in each history | Separates scope and ownership |
| History | Each target still owns its own `DATABASECHANGELOG` | Each target owns its own history |
| Risk | Unsuitable changesets hit a target if filters are wrong | Changelogs drift if copied manually |
| Review | One change reviewed once | Each target's scope reviewed separately |

A shared changelog does not mean running `update` once updates every target. Each target still runs separately with its own connection profile and history.

Separate changelogs do not permit copying old changesets and arbitrarily altering identities. Preserve clear ownership and stable history, using includes/shared changelogs or conventions wherever structure is reusable.

## 14. Configuring Liquibase CLI per Target

Each CLI invocation requires URL, credentials, changelog, and matching schema settings. Illustrative command:

~~~text
liquibase
  --url=jdbc:postgresql://db-host:5432/customer_db
  --username=customer_migrator
  --changelog-file=db/changelog/customer/master.yaml
  update
~~~

Passwords are never written in examples or repositories; inject them through the platform's secret mechanism. Exact CLI flags and properties loading depend on Liquibase version.

A second job must receive `order_db`'s connection profile and matching master changelog. Never reuse `customer_db`'s URL while merely renaming the job.

Before `update`, run `validate`/`status`/`updateSQL` as supported by your version. After `update`, inspect `DATABASECHANGELOG` and schema/data outcomes at that exact target. Record target ID and revision in the release record.

## 15. Spring Boot Configuration: Single vs. Multiple DataSources

With one datasource, Spring Boot configures Liquibase via:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

Placeholders illustrate reading configuration from the environment; binding and secret sources must follow your actual Spring Boot/deployment configuration.

When an application defines multiple `DataSource`s, never assume Spring Boot automatically runs independent Liquibase migrations across all datasources in the intended order. Explicitly wire which datasource Liquibase binds to, or configure dedicated Liquibase beans/jobs according to your Spring Boot version.

An operationally cleaner choice is often **a dedicated migration job per target**, keeping the runtime application from running migrations across all databases itself. If multiple Liquibase beans run inside one application, explicitly declare URL/DataSource, changelog, history schema, and initialization order—never rely on implicit bean order.

## 16. Isolating Configuration Does Not Mean Duplicating Every Changelog File

Do not clone changelogs simply because databases have different URLs. When schemas and changes match, run the exact same artifact/changelog across targets. What must be isolated are **connections, target metadata, histories, and execution records**.

Split changelogs only when:

- Schemas belong to distinct domains.
- DBMSs or change syntax differ.
- Release cadences and owners differ.
- One target must never receive a specific change.
- Context/label/dbms filters are insufficient to guarantee clear scope.

Avoid copy-pasting identical changes into multiple directories and letting them drift apart. When sharing changelogs, use includes and test every target with its real DBMS/configuration.

## 17. Separating Execution State and Logs per Run

Every job should emit an execution record containing:

| Field | Purpose |
|---|---|
| `release_id` | Links jobs belonging to one release |
| `target_id` | Logical target database |
| `environment` | Dev/test/staging/production |
| `database_alias` | Non-sensitive database/schema label |
| `dbms/version` | Dialect and engine version |
| `changelog_revision` | Commit SHA/artifact digest |
| `changelog_file` | Master changelog path |
| `started_at` / `finished_at` | Execution timestamps |
| `status` | Pending/running/success/failed/blocked |
| `failed_changeset` | `id`/`author`/`filename` if applicable |
| `error_class` | Classified error category |
| `retryable` | Whether safe to retry after verification |
| `operator/job_id` | Triggering user or pipeline run |

Never collapse status into a single `release_success=true` flag when one target succeeded and another failed. Track both overall release status and per-target statuses.

## 18. Log Correlation and Redacting Sensitive Information

Good logs answer: which job, which target, which revision, which changeset, and at which phase a failure occurred.

Log:

- Release ID, target ID, environment.
- DBMS/version and database/schema alias.
- Changelog revision and changeset identity.
- Execution phase: config resolution, connect, validate, lock acquisition, execution, history recording.
- Connection time, lock wait time, and statement duration if available.
- `SQLState`/vendor error code returned by the driver.
- Readiness and post-migration check outcomes.
- Job ID, correlation ID, and operator.

Never log:

- Passwords, tokens, private keys, or full secret URIs.
- JDBC URLs if they embed sensitive parameters.
- Row payloads containing PII or payment data.
- Complete environment variable dumps.
- Sensitive SQL parameters in plaintext.

When diagnosing SQL issues, log sanitized statements or safe templates; avoid enabling verbose JDBC debug logging in production and enforce access controls on logs.

## 19. Classifying Errors per Target

Classify errors before deciding to retry:

| Error Class | Examples | First Troubleshooting Step |
|---|---|---|
| Connection | Unreachable host, DNS failure, connection refused | Check network, endpoint, and DB health |
| Authentication | Expired password, locked account | Verify secret/rotation and account status |
| Authorization | Missing CREATE/ALTER/INSERT privilege | Verify least-privilege grants and object ownership |
| Target mismatch | `order_db` job pointing at `customer_db` | Halt immediately, verify target fingerprint |
| Changelog/resource | Missing master/include/sqlFile | Inspect artifact and resource paths |
| Validation/checksum | Invalid changelog or checksum mismatch | Halt, compare revision and changeset identity |
| Liquibase lock | `DATABASECHANGELOGLOCK` currently held | Identify lock-holding job before acting |
| DBMS lock/deadlock | Blocked DDL/DML or deadlock | Inspect active sessions, blockers, transactions |
| SQL/dialect | Syntax unsupported on DBMS/version | Review SQL and DBMS filters |
| Data/precondition | Data invariants not satisfied | Inspect invariants and input data state |
| Resource exhaustion | Timeouts, pool exhaustion, disk/log full | Assess resources and blast radius before retrying |

Never apply one retry policy across all classes. Transient connection timeouts may retry with caps; checksum mismatches or target mismatches must halt for investigation. Deadlocks may be retried in certain scenarios if transactions and changesets are designed for it, after checking for partial side effects.

## 20. Never Let One Target's Error Corrupt Another Target's History

Suppose a release covers three databases:

| Target | Outcome | History |
|---|---|---|
| `customer-prod-a` | Succeeded | New changesets recorded |
| `order-prod-a` | Succeeded | New changesets recorded |
| `billing-prod-a` | Failed on permissions | Changesets pending or needing inspection |

Histories in `customer_db` and `order_db` are never wiped simply because `billing_db` failed. Once permissions are fixed, the job can resume specifically for `billing_db`, provided verification confirms no partial changes require recovery.

Never run a cleanup script wiping history from succeeded targets just to reset the release to “all un-run”. Doing so destroys audit proof and risks re-executing DDL/DML.

The overall release state in orchestration may show **PARTIAL_SUCCESS** or **NEEDS_RECOVERY**, while each database preserves its own accurate Liquibase history.

## 21. Per-Target Retries and Resumes

A safe retry follows this order:

1. Select only the failed target ID.
2. Verify current connection profile and target fingerprint.
3. Confirm the previous job exited and no active migration session remains.
4. Inspect that target's `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
5. Inspect actual schema/data to detect partial execution.
6. Determine whether changesets are `EXECUTED`, `MARK_RAN`, `RERAN`, or unrecorded.
7. If no partial state exists and transient issues cleared, re-run the exact same revision.
8. If drift or autocommitted DDL occurred, create a recovery/forward-fix plan before retrying.
9. Run `validate`/`status`/`updateSQL` as appropriate.
10. Execute and post-verify that target, then update the release record.

Liquibase normally skips changesets already recorded by identity in `DATABASECHANGELOG`. Yet that does not guarantee a mid-changeset failure left zero objects/data behind if the DBMS lacks transactional DDL or the changeset used `runInTransaction=false`.

**Never delete history rows to force re-execution.** Always establish actual state before retrying.

## 22. Partial Failures and Release State Modeling

When multiple databases update independently, define a clear state model:

~~~text
PENDING
   |
   v
RUNNING
   |
   +------> SUCCESS
   |
   +------> FAILED
   |
   +------> BLOCKED
                |
                v
          NEEDS_RECOVERY
                |
         +------+------+
         |             |
      RESUMABLE     FORWARD_FIX
         |             |
         v             v
      RUNNING        VERIFIED
~~~

This is a conceptual orchestrator state model, not Liquibase `EXECTYPE` or built-in status values.

- **SUCCESS:** target update and postflight checks passed.
- **FAILED:** job errored; partial changes not yet ruled out.
- **BLOCKED:** skipped/held because prerequisites or upstream targets are not ready.
- **NEEDS_RECOVERY:** requires reconciling schema/history before proceeding.
- **RESUMABLE:** verified safe to re-run the same revision.

Keep per-target status separate from aggregate release status. If a provider fails, dependent consumers must transition to `BLOCKED` instead of running and producing inconsistent schemas.

## 23. Shared vs. Separate History Tables When Multiple Apps Share One Database

When two applications share one physical database, decide history boundaries explicitly:

**Shared `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK`:**

- Single coordinated history.
- Changeset identities must never collide.
- Teams must coordinate ordering and privileges.
- One migration waits on another due to sharing the lock table.

**Separated history/lock per logical owner:**

- Each owner's history and state are cleanly separated.
- Teams can manage independent changelogs.
- Jobs can run concurrently unless serialized externally.
- Requires orchestration to prevent concurrent edits to shared objects or cross-dependencies.

There is no universal default for every system. If two owners modify independent schemas, separate histories may work well. If they touch dependent objects inside the same schema, separate histories alone do not guarantee safety; use a release coordinator or higher-level lock.

## 24. Separating Connection Errors from Migration Errors

A generic “Liquibase update failed” message is too vague for operations. Distinguish:

- **Failed to open connection:** no changeset SQL was sent.
- **Connected, failed to acquire Liquibase lock:** another job holds the history lock or the lock table is inaccessible.
- **Acquired Liquibase lock, SQL blocked on DBMS:** session waiting on row/table/metadata locks.
- **SQL rejected:** invalid syntax, missing privileges, constraint violation, or bad data.
- **SQL succeeded, history write failed:** inspect transaction and actual history; never assume changesets had no effect.
- **Disconnected mid-run:** outcome uncertain, especially with DDL/autocommit.

Error records should capture execution phase and `SQLState`/vendor codes, not just text messages. When connections drop mid-flight, inspect DBMS sessions and `DATABASECHANGELOG` before retrying.

## 25. Per-Target Timeouts and Retry Policies

Each DBMS/target has distinct latency, network, and workload profiles. Every target does not need identical timeouts.

Distinguish:

| Timeout | Meaning |
|---|---|
| Connection timeout | Time allowed to establish connection |
| Socket/read timeout | Time waiting for network response |
| Liquibase lock wait | Time waiting for migration lock per config |
| DBMS lock timeout | Time waiting on database object locks |
| Statement/query timeout | Maximum execution time for an SQL statement |
| Job timeout | Overall pipeline job execution limit |

Property names and configuration depend on JDBC driver, Liquibase version, DBMS, and CI platform. Tune each layer thoughtfully rather than cranking every timeout to huge numbers when an error appears.

Retries must define caps, backoff, and error classification. Never retry infinitely on checksum mismatches, target mismatches, missing permissions, or SQL syntax errors. For lock timeouts, identify the blocker and transaction state before retrying.

## 26. Connection Pools and Connection Lifecycle

Migration jobs have different connection requirements than application request traffic:

- A job may need one stable connection throughout the migration.
- Multiple concurrent targets rapidly multiply open connections.
- Sharing pools with live application traffic can exhaust app connections.
- Proxy or firewall idle timeouts can kill long-running migrations.
- Multi-DataSource setups must clarify which pool/connection Liquibase uses.

For standalone jobs, use small pools, bounded concurrency, and clear lifecycles. Never enlarge pool sizes merely to run more databases in parallel without checking DBMS capacity, I/O, locking, and connection limits first.

When Liquibase runs at Spring Boot startup, tune pools and readiness/liveness probes so long migrations do not trigger restart loops. Standalone migration jobs are usually easier to isolate and observe.

## 27. Per-Environment Configuration with One Changelog Revision

Promote the exact same changelog revision through dev, test, staging, and production. Connection profiles, credentials, and environment parameters change; migration content must not be hand-edited between environments.

Configuration matrix example:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| Target ID | `customer-dev` | `customer-stg` | `customer-prod-a` |
| Connection profile | dev secret | staging secret | prod secret |
| Changelog revision | commit X | commit X | commit X |
| History schema | `migration_meta` | `migration_meta` | `migration_meta` |
| Migration user | dev migrator | staging migrator | prod migrator |
| Approval | automated per policy | review | release approval |
| Logging | more verbose | standard | secret/PII redacted |

Never build three artifacts with differing changelog contents for the same release. If DBMSs or schemas genuinely differ, use intentional changeset filters or separate changelogs and test every compatible branch.

## 28. Detecting Drift and Wrong-Target Connections

A target might connect cleanly yet hold a schema that diverged from history due to DBA hotfixes or external tools.

Before running major migrations:

1. Verify target fingerprint.
2. Check changeset history and checksums.
3. Verify prerequisite objects.
4. Diff schema against baseline/reference when needed.
5. Confirm data satisfies preconditions/invariants.
6. Identify objects owned by external tools.
7. Halt if unexplained drift is detected.

Never use `changelog-sync` or `MARK_RAN` to scrub statuses without investigation. If pointed at the wrong target, abort immediately even when credentials succeed and SQL preview looks clean.

## 29. Pre- and Post-Migration Verification and Observability

Every target requires independent verification evidence:

**Pre-migration:**

- Target/database/schema match expectations.
- DBMS/version is supported.
- Changelog and artifact match exact revision.
- History/lock tables are accessible.
- Pending changesets match expectations.
- Preconditions and input data pass.
- No competing job is active.

**Post-migration:**

- Job exits cleanly.
- `DATABASECHANGELOG` recorded expected changesets and `EXECTYPE`.
- Schema objects exist with expected types, constraints, and indexes.
- Data invariants/row counts hold.
- Applications or consumers can use the contract.
- No lingering abnormal locks or hung migration sessions remain.
- Release record updated for that target.

Never rely solely on “Liquibase update succeeded”. A changeset can evaluate `MARK_RAN` or affect zero rows while the job still exits 0. Business postcondition checks prove the desired outcome.

## 30. Hands-On Exercise: Isolating Two Targets and Handling a Single-Target Failure

Practice in disposable databases, never in production.

### Context

Two independent databases:

- `customer_lab` on PostgreSQL.
- `billing_lab` on a second test DBMS or a separate database of the same engine.

Each database has its own connection profile, migration user, and master changelog.

### Step 1 — Declare Target Manifest

~~~yaml
targets:
  customer-lab:
    connectionProfile: secret://lab/customer
    changelog: db/changelog/customer/master.yaml
    historySchema: migration_meta
  billing-lab:
    connectionProfile: secret://lab/billing
    changelog: db/changelog/billing/master.yaml
    historySchema: migration_meta
~~~

Secret URIs are illustrative placeholders. Supply credentials via the lab environment's secret manager.

### Step 2 — Verify Connections

Connect to each target separately. Record target ID, DBMS, database/schema, user, and version. Intentionally point one profile at the wrong lab database to test the target fingerprint guard; the pipeline must halt before `update`.

### Step 3 — Run Migrations

Run `validate`/`status`/`updateSQL` per target. After review, run `update` separately. Query `DATABASECHANGELOG` on each database and verify histories are not mixed.

### Step 4 — Inject an Error Only in billing_lab

In the lab environment, use a billing account lacking privileges to create an object required by a changeset. Run the billing job and observe the authorization failure. Confirm the customer job is unaffected and customer history remains intact.

### Step 5 — Classify and Recover

Inspect `billing_lab` to check for partial execution. Grant proper privileges to the lab account, keep the changelog revision unchanged, verify history/schema/data, then retry `billing_lab` alone. Do not re-run `customer_lab` if it already completed and passed postflight.

### Step 6 — Compare Execution Records

| Field | `customer-lab` | `billing-lab` First Run | `billing-lab` Retry |
|---|---|---|---|
| Target | `customer-lab` | `billing-lab` | `billing-lab` |
| Connection | Valid | Valid | Valid |
| Result | Success | Failed | Success |
| History | Changesets recorded | Pending/investigate | Recorded upon success |
| Recovery | None needed | Fix grants, inspect | Postflight verified |

The expected outcome is isolating a single target's failure so it can be investigated and retried independently after confirming true state.

## 31. Pre-Deployment Checklist for Multiple Databases

- [ ] Every database has a stable target ID free of secrets.
- [ ] Connection profiles accurately map target IDs to endpoints/databases/schemas.
- [ ] Jobs have no implicit default production URL fallback.
- [ ] Target fingerprint verification runs prior to `update`.
- [ ] Credentials live in a secret manager and follow least privilege.
- [ ] Logs never contain passwords, tokens, PII, or full secret URLs.
- [ ] DBMS/version, application schema, and history schema are explicitly defined.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` are queried on the exact target.
- [ ] History table/schema names are never changed unexpectedly.
- [ ] Shared vs. isolated history is intentionally chosen when multiple logical owners share one physical DB.
- [ ] Every target has its matching changelog/master and the exact approved release revision.
- [ ] Liquibase CLI/plugins/Spring Boot use the right connection profile.
- [ ] Every target records its own execution record and status.
- [ ] Logs capture release ID, target ID, changeset identity, phase, and error codes.
- [ ] Retry policies separate transient errors from configuration, checksum, SQL, and target-mismatch errors.
- [ ] Prior to retry, verified previous job stopped and schema/data are not in a partial state.
- [ ] One target's failure never wipes another target's history.
- [ ] Orchestrator models partial success, blocked, needs-recovery, and resumable states.
- [ ] Separate timeouts exist for connection, lock, statement, and job layers.
- [ ] Concurrency respects connection limits and DBMS resources.
- [ ] Multi-DataSource Spring Boot apps define clear Liquibase owners/configurations.
- [ ] Tested on database clones with simulated single-target failures.
- [ ] Postflight checks verify schema, data invariants, and `DATABASECHANGELOG` per target.

**Key takeaway:** Isolate multiple databases by explicitly separating **target IDs, connection profiles, schema/history locations, and execution records**. `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` belong to each database or configured history scope; one target's status never proves another target ran. When a job fails, classify the error, inspect actual schema/history at that exact target, and only then retry that target individually. Provision secrets under least privilege, keep logs correlated yet sanitized, and record per-target results in the pipeline so migrations advance safely across environments with Spring Boot or CI/CD.
