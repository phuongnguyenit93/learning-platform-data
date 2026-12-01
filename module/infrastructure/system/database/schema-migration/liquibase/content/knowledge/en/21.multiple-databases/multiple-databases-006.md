# Per-Tenant Migrations and Independent Status Tracking

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Multiple Databases** chapter focuses on executing migrations for multi-tenant systems, where each tenant may have its own database, its own schema, or share common business tables. The core priority is ensuring **every tenant has independent migration history and deployment state**, even when all tenants share one versioned changelog set.

Liquibase manages changesets against one database connection per execution. It has no built-in knowledge of tenant rosters, rollout policies, which tenants are active, or which tenants upgraded cleanly. Those decisions belong to the platform's or pipeline's **migration orchestrator**. Liquibase provides execution and database-level history; the orchestrator manages rollout lifecycles across tenants.

The goal of this lesson is to select the right multi-tenant architecture, configure independent Liquibase metadata, orchestrate wave-based rollouts, track state outside the database, handle retries and mid-run failures, onboard new tenants, and verify that every tenant reaches the intended schema version.

## 1. How Multi-Tenancy Affects Migrations

A multi-tenant application serves multiple customers or organizations on one platform. Data can be isolated at different tiers:

1. **Database-per-tenant:** each tenant owns a separate database, on the same server or separate servers.
2. **Schema-per-tenant:** one database hosts multiple schemas, with one schema per tenant.
3. **Shared schema/shared tables:** multiple tenants share tables, with rows distinguished by `tenant_id`.
4. **Hybrid model:** large tenants receive dedicated databases while smaller tenants share databases or schemas; certain modules use shared tables.

Storage layout dictates how Liquibase records history:

| Architecture | Migration Unit | Appropriate History Storage |
|---|---|---|
| Database-per-tenant | Per database | `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` inside each database |
| Schema-per-tenant | Per tenant schema | Separate Liquibase metadata per tenant/schema or an isolated metadata region never improperly shared |
| Shared schema/shared tables | One shared schema | One Liquibase history for the shared schema; never run identical DDL once per tenant |
| Hybrid | Per tenant tier and storage type | Separate metadata per independently managed database/schema, plus an orchestration registry |

**Core rule:** if two tenants can ever hold different schema states, they must have independent Liquibase histories. Never let two tenant schemas share one `DATABASECHANGELOG` table if the same changeset must be applied separately to each schema.

For example, tenant A already has column `invoice.status` while tenant B does not. If both share one `DATABASECHANGELOG`, Liquibase sees the add-column changeset already recorded by tenant A and skips it when processing tenant B. As a result, shared history claims the migration ran while schema B is still missing the column.

Conversely, if all tenants share one schema and one `invoice` table with `tenant_id`, DDL adding a column to that table runs **once**. Do not fabricate separate migration histories per tenant for a single physical schema.

## 2. Choosing Isolation Models and Migration Scope

### Database-per-tenant

Each tenant has its own URL, database, and potentially dedicated credentials. When running Liquibase, the orchestrator resolves the matching database and invokes the same reviewed changelog.

Advantages:

- `DATABASECHANGELOG` history is naturally isolated per database.
- Individual tenants can be upgraded, restored, or maintained independently.
- Resource limits and security policies are easier to enforce per tenant.

Challenges:

- Connection count and execution volume scale linearly with tenant count.
- Requires managing credentials, backups, DBMS versions, and database lifecycles.
- A release may succeed on some tenants and fail on others.

### Schema-per-tenant

One database holds multiple schemas such as `tenant_001`, `tenant_002`, and `tenant_003`, each with similar business tables.

The advantage is sharing server/connection infrastructure while isolating privileges and namespaces. However, you must configure both **default schema** and **Liquibase metadata schema** per tenant. If tenants share `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`, history and locking are no longer independent.

### Shared schema/shared tables

One shared schema holds all tenants' data, e.g., `invoice(id, tenant_id, amount)`. Changesets creating or altering `invoice` run once for the shared database.

Tenant-scoped data backfills are a separate concern: they must filter by `tenant_id`, remain idempotent, and be tracked appropriately. Never duplicate identical DDL changesets per tenant when all tenants share one physical table.

### Hybrid model

If the platform serves both enterprise and smaller tenants, maintain a registry classifying each tenant's topology: which database, which schema, which DBMS/version, and which changelog scope. The orchestrator uses that topology to choose connections and Liquibase configurations.

Never infer topology from tenant names or arbitrary URLs. The `tenant → database/schema` mapping must be controlled governance data with access controls and audit history.

## 3. Liquibase Metadata Must Be Independent per Tenant

Liquibase typically relies on two metadata tables:

- **DATABASECHANGELOG**: records applied changesets, checksums, and execution metadata.
- **DATABASECHANGELOGLOCK**: coordinates concurrent Liquibase processes so two runs do not mutate one history simultaneously.

With database-per-tenant, each database naturally owns separate metadata, unless explicitly misconfigured to point at an external shared metadata store.

With schema-per-tenant, metadata can reside inside each tenant's own schema. Example:

~~~text
appdb
  |
  +-- tenant_001
  |     +-- invoice
  |     +-- customer
  |     +-- databasechangelog
  |     +-- databasechangeloglock
  |
  +-- tenant_002
  |     +-- invoice
  |     +-- customer
  |     +-- databasechangelog
  |     +-- databasechangeloglock
  |
  +-- tenant_003
        +-- invoice
        +-- customer
        +-- databasechangelog
        +-- databasechangeloglock
~~~

In Liquibase configuration, **defaultSchemaName** sets the default schema for business objects without an explicit schema; **liquibaseSchemaName** sets the schema storing Liquibase metadata tables. When running for `tenant_001`, set both to `tenant_001`; `tenant_002` uses `tenant_002`.

PostgreSQL example:

~~~shell
liquibase \
  --url="jdbc:postgresql://db-host:5432/appdb" \
  --username="migration_user" \
  --changelog-file="db/changelog/db.changelog-master.yaml" \
  --default-schema-name="tenant_001" \
  --liquibase-schema-name="tenant_001" \
  update
~~~

Credentials should be injected via a secret store or secure runtime environment; never hardcode passwords in scripts or repositories. The tenant schema must be provisioned and granted permissions before Liquibase needs to create metadata inside it. Tenant schema bootstrapping should be an explicitly managed provisioning step in the platform.

When switching to `tenant_002`, the orchestrator updates the target schema and re-verifies the database/schema identity before invoking `update`.

**Never share a single `liquibaseSchemaName` across all tenant schemas** when independent histories are needed. A shared metadata table causes Liquibase to treat changesets executed for one tenant as already executed for others.

Metadata table names can also be customized, though renaming tables per tenant does not automatically solve everything if they remain in the same namespace without clear separation. Prefer isolated metadata schemas with simple, inspectable configuration.

## 4. Shared Changelog, Separate Per-Tenant State

A maintainable strategy is **one standard changelog set per tenant class**, while Liquibase runs that changelog against each tenant database/schema with independent metadata.

Master changelog example:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-invoice.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-invoice-status.yaml
      relativeToChangelogFile: true
~~~

The changeset creating `invoice` does not need to know which tenant is upgrading:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-create-invoice
      author: platform-team
      changes:
        - createTable:
            tableName: invoice
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: amount
                  type: decimal(18,2)
                  constraints:
                    nullable: false
~~~

When Liquibase runs for `tenant_001` with `defaultSchemaName` set to `tenant_001`, the table is created in that schema. Running the same changeset for `tenant_002` with isolated metadata creates the table in `tenant_002` and records history in `tenant_002`'s metadata.

Do not hardcode `tenant_001` inside changesets that must run across multiple tenants. Avoid scattering tenant-specific conditionals across migration files in ways that unintentionally diverge tenant histories or structures. If a subset of tenants truly requires distinct schema features, define **topology/feature variants** managed via reviewed changelog branches or contexts/labels—never create hundreds of one-off changesets simply because you have many tenants.

**Keep deployed changesets immutable.** When structure must change, append new changesets; never edit old changesets per tenant, as checksums will diverge and cross-tenant history reconciliation becomes painful.

## 5. Per-Tenant Migration Orchestrator

With dozens or thousands of tenants, operators should never run commands manually per database. You need a **migration orchestrator** capable of:

1. Fetching eligible tenants for upgrade from a registry.
2. Resolving topology, database/schema targets, and matching secrets.
3. Selecting the approved, immutable release/changelog artifact.
4. Creating an execution record for the tenant and release.
5. Running preflight checks on the exact tenant.
6. Invoking Liquibase `update` with tenant-specific configuration.
7. Running postflight verification of history, schema, and data.
8. Recording success/failure status in the orchestration registry.
9. Raising alerts and supporting retries/reconciliation on error.

High-level diagram:

~~~text
Tenant Registry
      |
      v
Migration Orchestrator
      |
      +--> Resolve tenant_001 -> DB/schema + secret
      |         |
      |         v
      |      Preflight
      |         |
      |         v
      |      Liquibase update
      |         |
      |         v
      |      Postflight
      |         |
      |         v
      |      Record status for tenant_001
      |
      +--> Resolve tenant_002 -> DB/schema + secret
      |         |
      |         v
      |      Preflight -> Update -> Postflight
      |         |
      |         v
      |      Record status for tenant_002
      |
      +--> Resolve tenant_003 ...
~~~

Liquibase still executes changesets per connection. The orchestrator does not replace `DATABASECHANGELOG`; it manages **which tenants run, when they run, their current state, and whether rollout waves may proceed**.

Use a dedicated migration worker/job instead of letting every application request or every Spring Boot replica discover tenants and trigger migrations. That centralizes control over concurrency, credentials, timeouts, logging, and rollout circuit breakers.

## 6. Independent Status Tracking: Two Layers of History

A multi-tenant platform normally requires two distinct layers of state:

**Per-tenant Liquibase history** is the source of truth for changesets recorded by Liquibase inside that database/schema. It answers: which changesets ran, which checksums were stored, when they executed, and their execution status.

**Central orchestration registry** tracks rollout progress across the entire platform. It answers: which tenants were targeted, what the target release is, whether a job is running or failed, attempt counts, who triggered it, when to retry, and whether the rollout can advance to the next wave.

Never replace one layer with the other. `DATABASECHANGELOG` is not a platform-wide rollout control plane; likewise, the central registry does not prove DDL executed cleanly.

Illustrative logical schema for the registry:

| Field | Meaning |
|---|---|
| `tenant_id` | Tenant identifier in the platform |
| `topology` | `database-per-tenant`, `schema-per-tenant`, or `shared` |
| `target_release` | Target release/changelog version |
| `current_release` | Latest verified schema version |
| `execution_id` | ID of the specific orchestration run |
| `status` | Tenant job status |
| `attempt` | Attempt counter |
| `started_at` / `finished_at` | Start/finish timestamps |
| `last_success_at` | Most recent successful migration timestamp |
| `error_code` / `error_summary` | Error code and summary stripped of secrets |
| `changelog_commit` | Commit/artifact used |
| `operator_or_job` | Triggering user or job |

States such as **QUEUED**, **RUNNING**, **SUCCEEDED**, **FAILED**, **RECONCILIATION_REQUIRED**, and **SKIPPED** are platform-defined states, not Liquibase `EXECTYPE` values. Document their exact semantics and state transitions.

Sample state machine:

~~~text
QUEUED
  |
  v
PREFLIGHT
  | PASS
  v
RUNNING
  | update + postflight PASS
  v
SUCCEEDED

PREFLIGHT FAIL ---------> FAILED
RUNNING error ----------> RECONCILIATION_REQUIRED
RECONCILIATION_REQUIRED -> verify DBCL/schema -> RETRY or SUCCEEDED
FAILED -----------------> conditional retry or BLOCKED
~~~

The registry should enforce a unique constraint on `tenant_id` + release/execution scope so two workers never start duplicate migrations for one tenant.

## 7. Designing States and Updating the Registry Safely

A migration run should never be tracked by a simple boolean `done` column. Distinct states are required to handle interrupted jobs:

- **QUEUED**: selected for rollout, not yet started.
- **PREFLIGHT**: verifying connectivity, permissions, version, and current state.
- **RUNNING**: Liquibase `update` actively executing.
- **SUCCEEDED**: `update` and all mandatory postflight checks passed.
- **FAILED**: failed cleanly before leaving changes needing reconciliation, or classified as safe to retry.
- **RECONCILIATION_REQUIRED**: process interrupted or failed in a state that may have left partial changes; must inspect the real database before retrying.
- **BLOCKED**: tenant requires intervention or fails upgrade prerequisites.
- **SKIPPED**: tenant intentionally exempted/deferred with documented reason and expiration.

Never mark status `SUCCEEDED` immediately when Liquibase exits 0 if postflight checks have not run yet. Follow this sequence:

1. Create the execution record with release and tenant identity.
2. Mark `RUNNING` before starting `update`.
3. Run Liquibase with logs tagged by `execution_id`.
4. Verify recorded changesets and postconditions.
5. Only after all checks PASS, record `SUCCEEDED` and update `current_release`.
6. If the job disconnects or the worker is killed during an indeterminate phase, mark `RECONCILIATION_REQUIRED` rather than guessing `FAILED` or `SUCCEEDED`.

**Updating the registry and mutating the tenant database do not share a distributed transaction.** One side can commit while the other fails to record. For instance, Liquibase finishes completely, then the orchestrator crashes before updating the registry. When a new worker picks up the job, it must query the tenant's `DATABASECHANGELOG`, inspect schema/data, and correlate execution logs before updating state.

Never look at a stale `RUNNING` entry in the registry and flip it to `SUCCEEDED` manually. Demand concrete evidence from the tenant database.

## 8. Single-Tenant Execution Workflow

A worker executes a tenant migration in sequence:

### Step 1 — Resolve Tenant

Read `tenant_id` from the registry and fetch approved topology: DB host, database, schema, DBMS/version, credential reference, and target release. Confirm the tenant is active and eligible for upgrade.

### Step 2 — Confirm Target

Open a connection using the tenant's secret and query database/schema/role identity. If the URL or schema disagrees with the registry, abort before invoking Liquibase.

### Step 3 — Preflight

- Confirm DBMS and version fall inside the support matrix.
- Verify Liquibase/JDBC versions.
- Inspect the tenant's `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Check pending changesets, unexpected checksums, and contexts/labels.
- Verify backup/restore policies and data preconditions.
- Assess whether the migration locks tables or requires a maintenance window.

### Step 4 — Run Update

Use the exact reviewed changelog artifact while injecting tenant-specific URL, schema, and metadata settings. Do not fetch different changelogs per tenant unless a governed topology/DBMS variant explicitly requires it.

### Step 5 — Postflight

Confirm expected changesets are recorded, schema/data meet postconditions, runtime permissions work, and tenant-scoped smoke tests pass. If `update` created a column yet the application cannot read it due to missing grants or mapping mismatches, the tenant is not yet successful.

### Step 6 — Record Status

Update the registry with `current_release`, completion timestamp, `execution_id`, and outcome. Store logs/metrics tagged with internal tenant IDs while avoiding logging sensitive tenant data.

## 9. Database-per-Tenant Configuration Example

Suppose two tenants have independent PostgreSQL databases:

~~~text
tenant_001 -> jdbc:postgresql://db-a:5432/customer_001
tenant_002 -> jdbc:postgresql://db-b:5432/customer_002
~~~

Both share the same master changelog:

~~~text
db/changelog/
  db.changelog-master.yaml
  changes/
    001-create-customer.yaml
    002-create-invoice.yaml
    003-add-invoice-status.yaml
~~~

The orchestrator invokes Liquibase sequentially or in bounded batches with each tenant's URL. Because each database owns its own `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`, the same changesets execute and record independently in both databases.

Sample command for `tenant_001`:

~~~shell
liquibase \
  --url="jdbc:postgresql://db-a:5432/customer_001" \
  --username="tenant_001_migrator" \
  --changelog-file="db/changelog/db.changelog-master.yaml" \
  update
~~~

`tenant_002` uses its own URL and secret with the exact same changelog artifact. There is no need to alter `id`/`author` or fork files per tenant.

If databases run different DBMS engines, one changelog can only be shared if changesets are portable or cleanly scoped using the **dbms** attribute, contexts/labels, and reviewed include structures. Never assume PostgreSQL SQL runs on Oracle or MySQL.

## 10. Schema-per-Tenant Configuration Example

Suppose PostgreSQL database `appdb` contains three schemas:

~~~text
appdb
  tenant_001
  tenant_002
  tenant_003
~~~

All three schemas share the same table layout. Running for `tenant_001`:

~~~shell
liquibase \
  --url="jdbc:postgresql://db-host:5432/appdb" \
  --username="migration_user" \
  --changelog-file="db/changelog/db.changelog-master.yaml" \
  --default-schema-name="tenant_001" \
  --liquibase-schema-name="tenant_001" \
  update
~~~

When running `tenant_002`, set both schemas to `tenant_002`. Expected outcomes:

- Business tables are created/altered inside the active tenant's schema.
- `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` live in that tenant's dedicated metadata schema.
- Other tenants are not marked as having run the changesets merely because the current tenant ran.
- Postflight verification queries also scope strictly to the tenant schema.

If metadata must live in a separate administrative schema, design an isolated metadata schema **per tenant** or use verified independent metadata table naming. Never let all tenants share one metadata table set if changesets must be tracked individually.

### Notes on Explicit Schema Names in Changelogs

If a changeset hardcodes `schemaName: public`, passing `defaultSchemaName=tenant_001` will not necessarily redirect the object into `tenant_001`. For multi-schema changelogs, standardize how schema names resolve from connection config or use controlled placeholders/properties. Review generated SQL to ensure objects never land in the wrong schema.

Tenant schemas must exist and the migration account must hold permissions to create metadata/objects there. Never allow a missing configuration to dump metadata into `public` on one run and into `tenant_001` on the next.

## 11. Shared Schema/Shared Tables: Run DDL Once

In the shared-tables model, one physical database/schema serves all tenants. Example:

~~~sql
CREATE TABLE invoice (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    amount NUMERIC(18,2) NOT NULL
);
~~~

Adding a column or index to `invoice` is a schema change executed **once for all tenants**, not once per tenant. A single shared `DATABASECHANGELOG` for that schema is accurate because it tracks that one physical schema.

However, tenant-specific data backfills must scope operations with `tenant_id` and track data progress separately. Example:

~~~sql
UPDATE invoice
SET status = 'OPEN'
WHERE tenant_id = 'tenant_001'
  AND status IS NULL;
~~~

Do not create identical changesets for `tenant_001`, `tenant_002`, and `tenant_003` inside the same `DATABASECHANGELOG` if each run targets the same physical table; the first may execute and subsequent ones may collide or be mismanaged.

For multi-million-row per-tenant backfills, consider dedicated data jobs with batching, checkpointing, and idempotent retries rather than stuffing everything into a one-shot changeset. If Liquibase manages data steps, explicitly design scope, ordering, re-runnability, and per-tenant completion tracking.

## 12. Wave Rollouts and Canary Tenants

You do not need to upgrade every tenant simultaneously. A safe rollout strategy divides tenants into waves:

~~~text
Release approved
       |
       v
Canary: 1-2 representative tenants
       |
       +-- FAIL --> Halt waves, investigate/forward-fix
       |
       v PASS
Wave 1: small group
       |
       v PASS + observe
Wave 2: medium group
       |
       v PASS + observe
Wave 3: remaining tenants
       |
       v
Reconcile full registry and publish release report
~~~

Canary tenants should represent real production diversity: high-volume tenants, high-traffic workloads, tenants on alternate DBMS versions in the matrix, or special configurations. Never pick only the tiniest test-like tenant and treat it as representative of everyone.

Common ways to partition waves:

- By internal/test tier, region, or time zone to hit low-traffic windows.
- By data volume and projected migration duration.
- By DBMS/version or database/schema topology.
- By customer criticality and maintenance windows.
- By connection limits, IOPS, locking budgets, and operations capacity.

After each wave, evaluate success rate, duration, application errors, replication lag, lock waits, and registry state. If predefined stop thresholds are breached, pause subsequent waves.

## 13. Controlling Concurrency and Locks

Migrating multiple tenants concurrently reduces total wall-clock time, yet can overload database servers, connection pools, or storage.

Enforce explicit caps:

- **Global concurrency:** total tenants migrating simultaneously across the platform.
- **Per-database/server concurrency:** jobs touching a single DB instance simultaneously.
- **Per-tenant concurrency:** at most one active migration owner per tenant/release at any instant.
- **Wave size:** maximum tenants unlocked per rollout wave.
- **Rate limit:** stagger start intervals when DB background load is high.

Liquibase uses `DATABASECHANGELOGLOCK` to serialize processes updating a single metadata table. With per-tenant metadata, Liquibase locks are also per-tenant. However, that lock does not prevent two orchestrator workers from picking up the same tenant in the central registry; the orchestrator still needs a distributed lock/lease or atomic job claiming.

Never confuse Liquibase's lock with application traffic locks. DDL still acquires table locks affecting readers and writers depending on the DBMS. When multiple tenant schemas share one physical database, parallel migrations compete for server resources and shared catalog locks; bound concurrency per server, not merely per tenant.

If a job waits on a lock too long, verify the lock-holding process and database sessions before releasing it. Never clear `DATABASECHANGELOGLOCK` blindly; doing so can allow two concurrent updates.

## 14. Retries, Idempotency, and Post-Incident Reconciliation

In distributed systems, workers can terminate due to network drops, restarts, or timeouts. Never assume the registry and tenant database always commit in lockstep.

Example:

1. Worker marks `tenant_001` as `RUNNING`.
2. Liquibase finishes all changesets and writes `DATABASECHANGELOG`.
3. Worker is killed before writing `SUCCEEDED` to the registry.
4. Registry remains stuck in `RUNNING` or times out.
5. A new worker picks up the job.

Proper handling:

- Verify database/schema/tenant identity.
- Read the tenant's `DATABASECHANGELOG`.
- Confirm recorded changesets and verify checksums match the artifact.
- Evaluate schema/data postconditions.
- Inspect non-transactional changesets that may have left partial changes.
- Only with verified evidence, update the registry to `SUCCEEDED` or initiate retry/forward-fix.

Liquibase normally skips changesets already recorded as successfully executed by history identity. This provides changeset-level repeatability, yet does not guarantee non-transactional DDL or arbitrary raw SQL is safe to retry after partial failure.

**Never retry blindly** solely because the registry says `FAILED`. If a changeset had `runInTransaction=false`, DBMS implicit commits, or external side effects, inspect actual database state first.

A sound retry policy includes:

- Separating transient errors (connection drops, deadlocks, timeouts) from structural errors (checksums, invalid SQL, missing permissions, constraint violations).
- Exponential backoff and retry caps.
- A reconciliation gate before retrying whenever the prior outcome is uncertain.
- A dead-letter/`BLOCKED` state for tenants requiring manual intervention.
- Recording attempt numbers, error codes, and approvers if a tenant is skipped.

## 15. Onboarding New Tenants

New tenants must reach the **current schema version** before serving live traffic. Provisioning typically includes:

1. Creating the database or schema per the tenant's topology.
2. Provisioning migration and runtime roles/credentials with least privilege.
3. Confirming DBMS/version compliance.
4. Initializing isolated Liquibase metadata for the tenant.
5. Running the same master changelog up to the current release.
6. Running postflight schema/data/permission checks.
7. Recording `current_release` and `SUCCEEDED` in the registry.
8. Only then enabling the tenant or routing application traffic.

Never create a separate changelog set simply because a tenant is new. Running the same standard migration history prevents schema drift.

If onboarding an already-populated/imported database, verify its baseline before running `changelog-sync`. Never sync all changesets merely to bypass table creation if the underlying schema is not truly equivalent.

New tenants must also verify seed data, extensions, reference tables, and grants. Reaching the schema version without mandatory reference rows still leaves the tenant unready.

## 16. Offboarding Tenants and Preserving History

When a tenant churns or is decommissioned, never drop its database/schema and Liquibase metadata immediately without governance.

An offboarding workflow typically covers:

- Draining traffic and stopping tenant background jobs.
- Confirming no active migrations or writers remain.
- Taking backups/exports per retention and privacy policies.
- Recording final release/schema versions.
- Revoking runtime/migration credentials.
- Marking the tenant inactive/archived in the registry.
- Deleting physical resources only after retention windows and required approvals.

`DATABASECHANGELOG` is audit evidence of schema history and may be needed for compliance or investigation. Never drop only the metadata tables while leaving the schema behind as if Liquibase had never managed it; doing so destroys traceability and breaks future takeovers.

## 17. Tenants on Different Schema Versions During Rollouts

During multi-wave rollouts, tenant A will temporarily run on the new release while tenant B remains on the old release. The application must tolerate this mixed state.

A standard strategy is **expand–migrate–contract**:

1. **Expand:** add columns/tables/constraints in a backward-compatible way without dropping structures used by old code.
2. **Deploy application:** roll out code able to read/write both old and new shapes or gated by feature flags.
3. **Migrate:** backfill data per tenant or per wave, tracking progress independently.
4. **Verify:** confirm all eligible tenants completed and satisfy data postconditions.
5. **Contract:** drop legacy columns/paths only after no tenant or running app version depends on them.

Never deploy a single application release assuming all tenants share one schema version mid-rollout. Enforce version compatibility, route tenants to matching pools/versions, or gate features for un-upgraded tenants.

The registry can track `current_release` so application routing or feature flags know which version each tenant reached. However, update `current_release` only after postflight passes—never when the job starts.

## 18. Tenant-Specific Customizations and Schema Drift Risk

Some customers request custom columns, indexes, or database objects. Maintaining permanent per-tenant schema forks drives up operational cost:

- Changelogs accumulate complex conditional branches.
- Test matrices multiply across variants.
- Rollbacks and support become unpredictable.
- Some tenants cannot upgrade cleanly with standard releases.
- Cross-tenant diffs expose intentional divergences.

Prefer **configuration/data customization** over schema customization whenever business requirements allow. When schema customization is unavoidable, classify it clearly:

- **Feature flags/data configuration:** no schema changes; far easier to manage.
- **Optional feature objects:** governed via explicit changelogs/labels/contexts and policy.
- **DBMS-specific objects:** split by DBMS/version, never by individual tenant IDs.
- **Customer-specific schema forks:** managed exceptions with an owner, version matrix, dedicated tests, and a convergence/deprecation plan.

Never hardcode a tenant ID inside shared changesets when configuration or application-layer data works. If a tenant truly needs a custom migration, document why, who owns it, and how other tenants are prevented from running it accidentally.

## 19. Per-Tenant Post-Migration Verification

Every tenant needs its own postflight verification. Never use `tenant_001`'s success to assume `tenant_002` succeeded.

Minimum checks:

| Check | Required Evidence |
|---|---|
| Target identity | Tenant ID, database, schema, and DBMS/version confirmed |
| Liquibase history | Expected changesets recorded in the tenant's `DATABASECHANGELOG` |
| Checksums | No unexpected checksum conflicts outside policy |
| Schema | Required tables/columns/constraints/indexes/views match definitions |
| Data | Postcondition queries return expected results |
| Permissions | Runtime role holds required read/write/sequence/function grants |
| Application | Tenant-scoped smoke test passes |
| Registry | `current_release`/`status` updated only after all mandatory gates PASS |

Example metadata query for a tenant schema in PostgreSQL (adjust schema and metadata table names per actual config):

~~~sql
SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM tenant_001.databasechangelog
ORDER BY orderexecuted;
~~~

Example verifying a business table exists in the target schema:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'tenant_001'
  AND table_name = 'invoice';
~~~

Data checks must also scope properly to the tenant/schema. With shared tables, include `tenant_id` filters and never treat an unfiltered query as tenant-specific verification.

## 20. Platform-Wide Observability and Status Reporting

A rollout dashboard should display:

- Total tenants in scope.
- Counts of tenants `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `BLOCKED`, and `RECONCILIATION_REQUIRED`.
- Completion percentages by release/wave/topology/DBMS.
- Migration duration p50/p95 and longest-running tenants.
- Latest successful changeset per tenant.
- Error breakdowns: connection, permission, checksum, precondition, SQL, lock, timeout, postflight.
- Count of tenants still on older schema versions and age in that state.
- Skipped tenants with documented reasons and expiration dates.

Keep sensitive tenant data out of centralized logs. Log internal tenant IDs or normalized codes; never log row data, passwords, tokens, or full connection strings with credentials. Restrict dashboard access appropriately since it reveals customer topology and database health.

A release report should link the changelog commit, Liquibase version, DBMS matrix, in-scope tenant list, execution IDs, postflight outcomes, and rollout proceed/halt decisions.

## 21. Spring Boot and CI/CD Integration

Spring Boot can run Liquibase at startup, yet with hundreds of tenants, letting every replica or request trigger migrations becomes hard to control. A **dedicated migration job** is generally better suited:

~~~text
CI builds changelog artifact
        |
        v
Validate + integration tests
        |
        v
Approve release
        |
        v
Migration orchestrator
        |
        +--> canary tenant
        +--> wave 1
        +--> wave 2
        +--> wave N
        |
        v
Per-tenant postflight + registry
        |
        v
Deploy/enable application capability
~~~

If Spring Boot runs Liquibase itself, clearly define which tenants migrate at startup and which metadata is used. Never wire a single shared Liquibase bean pointing to one shared metadata table for all tenant schemas when schemas need independent histories.

When CI/CD executes migrations separately, runtime profiles can disable Liquibase auto-run so the application and pipeline do not fight over updates. The application must check which tenants reached the required schema version before enabling migration-dependent features.

The pipeline should:

- Pin the changelog artifact and Liquibase/JDBC versions.
- Resolve tenant topology from a governed registry.
- Issue short-lived, tenant-scoped credentials where feasible.
- Run canary and wave rollouts with bounded concurrency.
- Collect per-tenant logs, metrics, and statuses.
- Halt new waves when error thresholds trip.
- Reconcile state after crashes before retrying.
- Mark the release complete only after mandatory tenants pass postconditions or approved exceptions are logged.

## 22. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Tenant A ran, tenant B was skipped | Shared `DATABASECHANGELOG` | Isolate metadata per tenant database/schema |
| Tables created in `public` instead of tenant schema | Wrong `defaultSchemaName` or hardcoded schema in changelog | Review SQL, schema mapping, and connection settings |
| Registry shows `SUCCEEDED` while tenant failed | Status written before postflight or missing crash reconciliation | Update registry only after DBCL + schema/data checks |
| Two workers migrate the same tenant | No claim/lease lock in orchestrator | Add atomic locking per tenant/release |
| A wave overloads the DB | Unbounded per-server concurrency | Cap global/per-server concurrency and split waves |
| Retry creates duplicate objects | Non-transactional changeset or partial failure | Inspect actual metadata/objects before retrying |
| Some tenants remain permanently on old versions | Tenant customizations or blocked rollouts | Track version matrix, owner, and convergence plan |
| New tenant has history but missing objects | Misused `changelog-sync`/baseline | Reconcile actual schema rather than trusting `DATABASECHANGELOG` alone |
| Spring Boot startup stalls waiting on migrations | Every replica triggers migrations concurrently | Use a dedicated migration job or coordinated startup migration |
| Wrong tenant migrated | Wrong registry mapping or credentials | Verify target identity before every update |

Never edit `DATABASECHANGELOG` directly to make a tenant appear "caught up" with the rest. When history and schema diverge, inspect and reconcile per tenant.

## 23. End-to-End Hands-On Walkthrough

Suppose the platform has `tenant_001`, `tenant_002`, and `tenant_003` using schema-per-tenant in PostgreSQL. Each schema contains `invoice` and its own Liquibase metadata tables.

**Step 1 — Inventory:** read the tenant registry, confirming schema existence, DBMS/version, credentials, and `current_release` per tenant.

**Step 2 — Verify Metadata:** connect separately for `tenant_001`/`002`/`003`; verify `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` reside inside each tenant's schema with no accidental shared history.

**Step 3 — Prepare Artifact:** pin master changelog, commit, and Liquibase version; run `validate` and test `update` on a clean test database/schema.

**Step 4 — Canary:** pick one representative tenant, run preflight, `update`, and postflight. Verify tables, constraints, data, grants, and smoke tests.

**Step 5 — Waves:** upgrade `tenant_002`, then `tenant_003` respecting concurrency caps. Update the registry for each tenant only after postflight PASSES.

**Step 6 — Simulate Crash in Test:** terminate the worker right after Liquibase finishes but before updating the registry. On restart, inspect `DATABASECHANGELOG` and schema to reconcile rather than retrying blindly.

**Step 7 — Handle Failed Tenant:** if one tenant fails due to missing permissions, mark it `BLOCKED`/`FAILED` with an error code without halting independent tenants if policy permits. If the failure stems from a bug in the shared changelog, pause remaining waves immediately to prevent cascading failures.

**Step 8 — Release Report:** summarize succeeded, failed, pending, skipped, and reconciliation-needed tenants; declare the rollout complete only when all mandatory tenants reach the required state.

## 24. Design and Operations Checklist

- [ ] Topology defined per tenant: database, schema, or shared tables.
- [ ] Migration unit and version tracking unit clearly established.
- [ ] Each database/schema has independent `DATABASECHANGELOG` history whenever states can diverge.
- [ ] `DATABASECHANGELOGLOCK` is properly partitioned; orchestrator enforces per-tenant job leases.
- [ ] Changelog is shared, immutable, and pinned per release artifact.
- [ ] Tenant IDs are not hardcoded inside shared changesets unless strictly justified.
- [ ] `defaultSchemaName`/`liquibaseSchemaName` resolve per tenant and are verified via target identity checks.
- [ ] Registry tracks orchestration state without replacing Liquibase history.
- [ ] `SUCCEEDED` is recorded only after `update` and postflight pass.
- [ ] `RECONCILIATION_REQUIRED` handles crashed jobs and partial failures.
- [ ] Retries classify errors, use backoff, and inspect database state first.
- [ ] Rollouts use canary/waves with per-tenant and per-server concurrency caps.
- [ ] Onboarding, offboarding, and baseline procedures exist.
- [ ] Application tolerates tenants running different schema versions during rollouts.
- [ ] Dashboards, logs, metrics, and reports track per-tenant/release progress.
- [ ] Backup/restore/forward-fix plans fit each migration type.
- [ ] No cross-tenant schema or database updates occur.
- [ ] `DATABASECHANGELOG` is never manually altered to force status.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, reliable multi-tenant migrations combine one standardized changelog with **independent metadata and execution tracking for every independently upgradable unit**. Liquibase records changesets at each database/schema; the orchestrator manages tenant rosters, rollouts, concurrency, job states, and reconciliation; postflight checks verify schema, data, and application readiness before marking a tenant successful. Maintaining these clear boundaries enables a platform to upgrade hundreds of tenants in controlled waves, isolate failures per tenant, and accurately trace schema versions system-wide.
