
# Choosing Deployment Order with Cross-Database Dependencies

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When a system uses multiple databases, a change in one database may require another database to prepare first: the order service can write a customer reference only after the customer database provides stable identifiers; the analytics warehouse can read a new column only after the source database publishes it; or a sync stream works cleanly only once both source and target schemas are ready.

This lesson in the **Multiple Databases** chapter guides you on choosing **deployment order when cross-database dependencies exist**. The focus is on building a dependency graph, identifying data providers and consumers, computing execution order via topological sort, deploying in waves, breaking cyclic dependencies, orchestrating independent Liquibase jobs, and recovering when only a subset of databases updated.

The objective is organizing predictable, safely resumable migrations: prerequisite databases prepare first, consumers switch to new structures only once providers are ready, and independent databases still deploy in parallel to shorten release windows.

The scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module focuses on managing schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Does Deployment Order Matter?

An application may use multiple databases due to domain partitioning, separating transactional and reporting workloads, tenant isolation, or coexisting legacy and modern systems.

For example:

- `customer_db` stores customer profiles and issues `customer_id`.
- `order_db` stores orders and needs a customer reference.
- `billing_db` receives order data to generate invoices.
- `analytics_db` aggregates data from customer, order, and billing.

If `order_db`'s migration adds a new column pointing to customer data before `customer_db` supplies the identifier or reference data, the application may write invalid references. If analytics deploys new queries before the producer creates the source column, ETL jobs can fail.

**Migration order is an order that satisfies dependency constraints**, not merely sorting database names alphabetically or launching every changelog simultaneously.

## 2. Distinguishing Databases, Services, and Migration Jobs

Keep three concepts distinct:

| Component | Role | Example |
|---|---|---|
| Database | Stores schema, data, and its own Liquibase history | `customer_db` |
| Service | Application owning or consuming data | Customer Service, Order Service |
| Migration job | Process executing Liquibase against one target database | `liquibase-update-customer` |

One service can use multiple databases; one database can be read by multiple services; one migration job can deploy one changelog to one database. Ownership relationships must be agreed upon before ordering deployments.

Avoid letting multiple services mutate the same table in the same database without a clear owner. For shared databases, define which team owns the changelog, DDL privileges, review process, and release coordination rules.

## 3. Classifying Cross-Database Dependencies

Not every data link creates the same ordering requirement. Classify them:

| Dependency Type | Example | Condition Before Deploying Consumer |
|---|---|---|
| Schema/data API | Consumer needs a new column in provider database | New column/contract exists and is compatible |
| Reference data | Order needs an existing customer tier code | Reference codes seeded and verified |
| Data pipeline | Analytics needs a new field from CDC/ETL | Producer emits data; pipeline understands new schema |
| Business workflow | Billing requires normalized order records | Business migration and backfill completed |
| Keys/identifiers | Target DB stores keys originating from source DB | Stable identifier rules and complete mappings |
| Application compatibility | New service requires new schema | Schema expanded and running app versions are compatible |

A dependency is **strictly ordered** only when the consumer cannot operate properly without the prerequisite being met. If two migrations are independent and share no contract, they can deploy in parallel.

## 4. Identifying Producers and Consumers

For every data flow, identify:

- **Producer:** database/service creating the data or contract.
- **Consumer:** database/service reading, replicating, or referencing that data.
- **Contract:** field names, data types, semantics, keys, nullability rules, and when data becomes available.
- **Readiness condition:** measurable check allowing the consumer to proceed.

Example: Customer Service is the producer of customer IDs; Order Service is the consumer. The contract states not merely that `customer_id` is BIGINT; it specifies whether IDs are unique, immutable, globally scoped across regions, and which records are valid to reference.

If the consumer stores a local replica of customer data, specify whether the replica updates synchronously or asynchronously. Inserting a row in the provider does not mean the consumer's copy has already arrived through the CDC/event pipeline.

## 5. Modeling Dependencies as a Directed Graph

Use a Directed Acyclic Graph (DAG) to model prerequisites:

- Each node is a migration unit or a database deployment phase.
- An edge A → B means A must satisfy its completion condition before B starts.
- Nodes with no dependency path between them can share a wave and deploy in parallel.
- The graph must be acyclic before applying topological ordering.

Example:

~~~text
customer_db: expand customer contract
             |
             +-------------------+
             |                   |
             v                   v
order_db: add customer_ref   analytics_db: accept customer field
             |                   |
             v                   |
billing_db: add customer link    |
             |                   |
             +---------+---------+
                       |
                       v
             analytics_db: consume order/billing fields
~~~

The diagram shows analytics can run in two phases: prepare to accept customer fields early, then consume order/billing fields once those respective producers are ready.

An edge should never carry a vague label like “must run first”. State the exact **completion condition**: specific changeset recorded in `DATABASECHANGELOG`, column present with the right type, backfill satisfying invariants, or CDC emitting the required schema version.

## 6. Topological Sort: Turning a DAG into Deployment Order

**Topological sort** orders nodes so every prerequisite appears before its dependents.

Procedure:

1. List all migration nodes.
2. Record directed dependency edges.
3. Count prerequisites per node (in-degree).
4. Pick nodes with in-degree equal to 0.
5. Place them in Wave 1; once complete, remove their outgoing edges.
6. Newly unlocked nodes with in-degree 0 enter the next wave.
7. Repeat until all nodes are scheduled.
8. If nodes remain yet none have in-degree 0, the graph contains a cycle or unmodeled conditions.

Example:

| Node | Prerequisites | Wave |
|---|---|---|
| A: customer schema expand | None | 1 |
| B: customer reference seed | A | 2 |
| C: order schema expand | A | 2 |
| D: billing schema expand | C | 3 |
| E: analytics consumer | B, D | 4 |

B and C are independent after A and can run in parallel. E must wait for both B and D. Topological sorting shortens release duration by parallelizing independent work.

## 7. Database Order Differs from Changeset Order Within One Changelog

Liquibase processes changesets according to the master changelog and runtime config. Yet across multiple databases, each database normally has:

- Dedicated connection and credentials.
- Dedicated `DATABASECHANGELOG` table.
- Dedicated `DATABASECHANGELOGLOCK` table.
- Independent pending state and execution history.
- Potentially different schema and data versions.

A master changelog does not automatically turn multiple databases into a distributed transaction. Running `update` on `customer_db` followed by `update` on `order_db` constitutes **two independent operations**, where one can succeed while the other fails.

Therefore, an orchestration layer outside Liquibase must coordinate job sequencing, verify readiness, and track per-database state. Never infer from include ordering in a single file that multiple databases updated in one atomic transaction.

## 8. Write a Dependency Manifest Before Writing the Pipeline

Maintain a release-level manifest (e.g., in CI/CD or deployment documentation) capturing:

| Field | Meaning |
|---|---|
| `database_id` | Stable identifier of target database |
| `owner` | Owning team |
| `changelog` | Master changelog to execute |
| `revision` | Commit/artifact containing changelog |
| `prerequisites` | Databases or conditions required beforehand |
| `readiness_check` | Query/API/metric verifying prerequisites |
| `migration_job` | Name of job executing Liquibase |
| `rollback_plan` | Recovery plan if a job or wave fails |
| `compatibility_window` | App/schema versions that can coexist |

Condensed example:

~~~yaml
deployment:
  release: orders-2026-11
  databases:
    customer_db:
      changelog: db/changelog/customer-master.yaml
      prerequisites: []
      readiness: customer-schema-v2-ready
    order_db:
      changelog: db/changelog/order-master.yaml
      prerequisites:
        - customer_db
      readiness: order-customer-ref-ready
    billing_db:
      changelog: db/changelog/billing-master.yaml
      prerequisites:
        - order_db
      readiness: billing-order-contract-ready
~~~

This is an **illustrative orchestration manifest**, not built-in YAML configuration that Liquibase reads natively. The CI/CD system or deployment controller must interpret prerequisites, launch matching jobs, and verify readiness.

Never store passwords in manifests; reference runtime-injected secrets or connection profiles only.

## 9. Building Separate Changelogs per Database

When each database owns an independent schema and lifecycle, using separate master changelogs keeps ownership clean:

~~~text
db/changelog/
  customer/
    db.changelog-customer.yaml
    changes/
  order/
    db.changelog-order.yaml
    changes/
  billing/
    db.changelog-billing.yaml
    changes/
  analytics/
    db.changelog-analytics.yaml
    changes/
~~~

Customer master:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-expand-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-seed-customer-tier.yaml
      relativeToChangelogFile: true
~~~

Order master:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-add-customer-ref.yaml
      relativeToChangelogFile: true
~~~

Separating masters clarifies which database owns each changeset. Not every project needs one folder per database; shared changelogs work when structures are genuinely identical. Still, every run must explicitly identify target database, DBMS, schema, and filters.

Never include the same changeset across multiple databases and assume histories and checksums stay synchronized automatically. Each database holds independent history; the same revision executed at different times can still yield differing states.

## 10. One Changelog for Multiple DBMSs or Multiple Databases?

Distinguish two axes:

1. **Multiple database instances on the same DBMS:** can share one changelog if schemas and migrations are identical.
2. **Multiple different DBMSs:** can share common change types, or split changesets by `dbms`/SQL dialect where needed.

Example shared change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-customer-status
      author: customer-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
~~~

If one DBMS needs custom SQL, use changesets filtered with the `dbms` attribute or dedicated changelogs. Ensure every target database has a valid migration path.

Never use `context` or `label` as an automatic substitute for DBMS compatibility. Filters apply based on runtime arguments and Liquibase version semantics; if expected filters are omitted, changesets may still be evaluated.

## 11. Schema Dependencies: Expand Provider Before Consumer

Suppose `customer_db` will expose a new `external_ref` column, and `order_db` needs to store the matching reference.

A safe sequence is typically:

1. **Provider expand:** add the optional column or mapping table in `customer_db`.
2. Deploy provider code able to read/write both old and new shapes.
3. **Consumer expand:** add nullable `customer_ref` in `order_db`.
4. Deploy consumer code supporting both old and new data.
5. Backfill/mirror data if needed.
6. Verify contracts and data.
7. Only then enforce constraints or drop old paths.

Never enforce `NOT NULL` or strict constraints on the provider before all producers/consumers are compatible. A multi-service release often has overlapping execution windows of mixed application versions.

## 12. Data Dependencies: Schema Ready Does Not Mean Data Ready

Suppose `customer_db` already has the `customer_tier` table, yet the `PREMIUM` code has not been seeded. Order Service needs that code to classify orders.

`order_db`'s prerequisite is not simply “`customer_tier` exists”; it is:

- The `PREMIUM` code exists.
- The code has the appropriate active status.
- Business key rules are stable.
- Data has replicated to wherever consumers query it.
- No duplicate records or inconsistent mappings exist.

A reference readiness query on the provider database:

~~~sql
SELECT COUNT(*)
FROM customer_tier
WHERE code = 'PREMIUM'
  AND active = TRUE;
~~~

The consumer may proceed only when the result matches expectations. If data propagates via CDC/event bus, verify pipeline checkpoints/offsets too; querying the provider directly does not prove the consumer has received the data.

## 13. Cross-Database Dependencies Are Not Necessarily Foreign Keys

When two tables reside in the same database, foreign keys enforce referential integrity at the DBMS layer. When data spans two separate databases/instances, direct foreign keys may be unsupported or architecturally inappropriate.

For example, `order_db.order.customer_id` references `customer_db.customer.id`. Across separate databases, the application or sync pipeline must uphold validity. Define:

- Are business keys/IDs globally unique across the system?
- What happens when a customer is deleted or merged?
- Are soft deletes or tombstones used?
- How do consumers handle late or duplicate events?
- Is there a periodic reconciliation job for orphaned references?

Never write a precondition on `order_db` assuming it can query `customer_db` directly without an explicitly architected link/extension. Normally, the orchestrator or application verifies provider prerequisites before permitting consumer migrations.

## 14. Dependencies Across Producers, CDC, and Analytics

An analytics pipeline may ingest schemas from multiple sources. Divide deployment order into phases:

1. Provider database expands schema in a backward-compatible way.
2. Producer application begins writing new fields or emitting new event versions.
3. CDC connectors/schema registries/pipelines update to understand the new schema.
4. Consumer database expands target schema and accepts both old and new payloads.
5. Backfill historical data if needed.
6. Verify lag, row counts, and consistency.
7. Switch queries/reports to the new field.
8. After a stability window, contract legacy structures.

For asynchronous streams, readiness may mean “consumer processed up to watermark X” or “schema version Y registered and pipeline healthy”, not merely Liquibase exiting 0.

Do not build the dependency DAG solely around databases; include nodes for connectors, topics/schema registries, batch jobs, and applications. The graph represents the **entire release contract**, not just DDL.

## 15. Cyclic Dependencies: Detecting and Breaking Cycles

Example:

- `customer_db` needs the first order code to finalize onboarding.
- `order_db` needs the customer activated before creating an order.
- Both databases wait on each other's data.

Graph contains a cycle:

~~~text
customer_db --needs--> order_db
     ^                    |
     |                    v
     +--------------------+
~~~

This cannot be solved by arbitrarily picking one database to run first. Redesign or split the workflow into phases:

- Create nullable/optional structures on both sides first.
- Seed reference codes independently of live business transactions.
- Allow transitional states such as `PENDING`/`PROVISIONING`.
- Deploy compatible code so neither side requires simultaneous completion.
- Use events/outbox or workflow orchestration to finalize links afterward.
- Enforce final constraints/contracts once both sides meet conditions.

A cycle in the DAG usually signals an **unphased business dependency**, not an issue solvable by adding retries or longer timeouts.

## 16. Expand–Migrate–Contract Across Multiple Databases

When multiple databases and application versions coexist, execute three phases:

**Expand**

- Add new columns/tables/indexes in a compatible manner.
- Do not drop or redefine legacy fields yet.
- Providers can emit both old and new contracts.
- Consumers can accept both old and new data.

**Migrate**

- Deploy new application code in dependency order.
- Backfill or synchronize data.
- Run invariant checks on both sources and targets.
- Gradually shift traffic/queries to the new contract.

**Contract**

- Confirm no legacy producers/consumers remain.
- Stop reading/writing legacy fields.
- Drop legacy constraints, columns, or tables in dependency order.
- Verify rollback and data recovery options before destructive operations.

Never collapse all three phases into one release when applications use rolling deployments or databases cannot update atomically.

## 17. Orchestrating Multiple Liquibase Jobs in Waves

A release can be divided into waves:

| Wave | Database/Job | Start Condition | Execution Mode |
|---|---|---|---|
| 1 | `customer_db` expand | No prerequisites | Single job |
| 2 | `customer_db` reference data and `order_db` expand | Wave 1 complete; two independent jobs | Can run in parallel |
| 3 | `billing_db` expand | `order_db` contract ready | After readiness check |
| 4 | `analytics_db` consumer | Producer and pipeline reached watermark | After data verification |
| 5 | Contract all databases | Old apps no longer use legacy schema | In reverse dependency order |

Jobs in the same wave can run in parallel, yet bound concurrency by database cluster resources—not just job count. Multiple heavy migrations on the same cluster compete for I/O, CPU, locks, and replication bandwidth.

Within a single database, maintain **one migration owner** at a time. Across independent databases, multiple jobs may run concurrently if dependencies and operational capacity allow.

## 18. Liquibase Locks Are Per-Database, Not System-Wide Distributed Locks

Each database normally owns its own `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` tables (unless specially configured). Locking `customer_db` does not lock `order_db` or `billing_db`.

This means:

- Two Liquibase jobs targeting the same database and lock table serialize cleanly.
- Two jobs targeting two different databases can run concurrently.
- A job on `customer_db` does not automatically block an `order_db` job from starting too early.
- Liquibase locks do not coordinate ordering with Flyway, manual scripts, ETL jobs, or applications.
- Locks do not replace DAGs, readiness checks, or release orchestration.

Therefore, **dependency enforcement must live in the pipeline/controller or release workflow**, never in an assumption that Liquibase tracks other databases' states.

## 19. Running Update with Multiple Connections/Configurations

Each Liquibase run must clearly specify target URL, credentials, changelog, and schema. Illustrative CLI example:

~~~text
liquibase
  --url=jdbc:postgresql://db-host/customer_db
  --username=customer_migrator
  --changelog-file=db/changelog/customer/db.changelog-customer.yaml
  update
~~~

Then another job connects to `order_db` with its own master changelog. Exact option syntax varies by CLI version, Maven/Gradle plugin, or properties setup.

Never let a pipeline share a single URL variable and accidentally point every job at the same database. Before running `update`, safely log target identifiers such as database/schema/host alias; **never log passwords or secrets**.

If a Spring Boot application has multiple `DataSource`s, running Liquibase against each datasource requires explicit bean/connection configuration and dependency ordering. Default auto-configuration typically binds to one datasource; multiple datasources usually require dedicated Liquibase beans or separate migration jobs. Verify exact behavior for your Spring Boot version and project setup.

## 20. Multiple Changelogs per Database or One Changelog Across Multiple Databases?

Two common patterns exist:

**Pattern A — Dedicated master per database:** fits when schemas, owners, and histories are independent. Each master includes changesets specific to its database.

**Pattern B — Shared changelog:** fits when multiple databases share identical structure and require identical changes. The same artifact executes separately per database, with DBMS filters/contexts/labels as needed.

| Criterion | Dedicated Masters | Shared Changelog |
|---|---|---|
| Differing schemas | Easy scope separation | Needs explicit filters/branches |
| Independent history | Explicit | Still maintains separate history per DB |
| Reusability | Lower | Higher if schemas match |
| Risk of misdirected execution | Lower with explicit connections | Requires guards/filters and target verification |
| Dependency management | Easy to express per database | Orchestrator must still coordinate |

Never build one giant master containing every database and expect one `update` command to update them all. Liquibase `update` operates on a single connection/database; the orchestrator must loop or fan out across targets.

## 21. Preconditions for Local Prerequisites vs. Cross-Database Conditions

Preconditions fit well for checking state on the **database Liquibase is currently connected to**, for example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-order-customer-ref
      author: order-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: order
      changes:
        - addColumn:
            tableName: order
            columns:
              - column:
                  name: customer_ref
                  type: varchar(64)
                  constraints:
                    nullable: true
~~~

This precondition checks only the `order` table on the target database. It does not prove `customer_db` already provides the required contract.

Cross-database conditions should be verified by the orchestrator or a readiness service holding properly scoped connections. For instance, before the `order_db` job, the pipeline verifies `customer_db` recorded the provider changeset and a contract query returns ready.

Never embed credentials for another database inside SQL preconditions to improvise cross-database checks. That increases coupling, complicates auditing, and may not even be supported by the DBMS.

## 22. Readiness Gates: Conditions to Unlock the Next Wave

A readiness gate is a measurable check deciding whether the next wave may begin.

Example gate for `order_db`:

- `customer_db` recorded the schema expansion changeset.
- Required columns/objects have expected types and constraints.
- Required reference codes exist.
- CDC/event pipeline synced up to the required watermark (if applicable).
- No provider migration job is still running.
- Provider application is healthy and serving a compatible contract.

Gates can use read-only SQL, health/contract APIs, metrics, event offsets, or automated checks. Define explicit timeouts and clear failure states.

**An exit code of 0 from the previous job is not always sufficient.** If a changeset used `MARK_RAN`, no SQL may have executed; if data migration is asynchronous, records may not have reached the consumer yet. Gates should verify end-state outcomes rather than merely checking job completion.

## 23. Partial Failures: When the First Database Succeeds and a Later One Fails

Suppose `customer_db` and `order_db` updated cleanly, while `billing_db` fails due to missing index creation privileges.

Post-release state:

| Database | Status | Action Needed |
|---|---|---|
| `customer_db` | Succeeded | Leave intact; verify provider contract |
| `order_db` | Succeeded | Confirm consumer compatibility and data |
| `billing_db` | Failed | Investigate permissions/index, inspect for partial execution |
| `analytics_db` | Not started | Keep blocked because prerequisites are unmet |

You cannot assume the entire release rolls back as a single transaction. Each database owns its own `DATABASECHANGELOG` and transactions; DDL commits independently. When a wave fails:

1. Halt downstream waves.
2. Preserve logs, revision metadata, and per-database state.
3. Determine exactly what the failed database executed.
4. Inspect schema/data/history—not just exit codes.
5. Decide whether to fix and resume, forward-fix, or roll back select databases.
6. Verify inter-service compatibility in the intermediate state.
7. Record release state so subsequent runs resume cleanly.

## 24. Retries and Resumes: Never Re-Run Everything Blindly

Liquibase uses `DATABASECHANGELOG` to identify previously recorded changesets. If one database already finished, a subsequent normal `update` skips applied changesets and runs only remaining pending changesets.

However, retrying is safe only when:

- `id`/`author`/`filename` identities and changelog checksums did not change unintentionally.
- Prior changesets did not leave partially executed state.
- DDL transaction/implicit commit behavior was checked.
- Out-of-band changes outside Liquibase did not cause schema drift.
- Preconditions and input data still pass.
- The pipeline pins the exact same release revision.

Never change `id`/`author`/path on deployed changesets just to “re-run” them. If a partial migration needs repair, write a new corrective changeset or reviewed recovery script. Never delete `DATABASECHANGELOG` rows to force `update` to re-execute.

## 25. Multi-Database Rollbacks Are Not Atomic

When a release modifies three databases, rolling back each database is also an independent operation. There is no automatic distributed transaction just because every job uses Liquibase.

If dependencies run A → B → C, full rollback may consider reverse order C → B → A, yet **reverse-order rollback is not always safe**. C may have generated data A cannot restore, or live traffic may have written new records while the release was active.

Before rolling back:

- Identify which databases updated and which did not.
- Identify which versions each service is currently running.
- Inspect data created since the migration completed.
- Preview rollback SQL for each database.
- Assess locks, transactions, backups/PITR, and dependencies.
- Choose between rollback, forward fix, or retaining the expanded schema.

Sometimes a **business-level compensating action** is better than forcing DDL rollbacks—for example, disabling new features or pausing consumers first, then adjusting schemas once writes stop.

## 26. Avoiding Incompatible Application Versions

A database may already be expanded while the consumer application has not yet deployed. That is normally a safe intermediate state if the new schema is backward-compatible.

Conversely, if a contract migration drops an old column while an older service instance is still running, the release breaks live queries.

Build a compatibility matrix:

| Schema | Old App | New App | State |
|---|---|---|---|
| Old schema | Supported | May not be supported | Pre-release baseline |
| Expanded schema | Supported if backward-compatible | Supported | Usually safe rollout phase |
| Migrated schema | Needs data/dual-read-write checks | Supported | Transitional phase |
| Contracted schema | Likely unsupported | Supported | Only after zero old apps remain |

The dependency DAG should include application deployments, backfills, and consumer cutovers—not just Liquibase updates. A safe order might be: database expand → provider app → consumer schema expand → consumer app → backfill/verify → contract.

## 27. Designing a DAG-Based CI/CD Pipeline

A pipeline can run independent nodes in parallel while waiting on prerequisites:

~~~yaml
stages:
  - customer_expand
  - consumer_expand
  - billing_expand
  - analytics_enable

customer_migration:
  stage: customer_expand
  script:
    - run-liquibase-customer-update

order_migration:
  stage: consumer_expand
  needs:
    - customer_migration
  script:
    - check-customer-contract-ready
    - run-liquibase-order-update

billing_migration:
  stage: billing_expand
  needs:
    - order_migration
  script:
    - check-order-contract-ready
    - run-liquibase-billing-update

analytics_migration:
  stage: analytics_enable
  needs:
    - customer_migration
    - billing_migration
  script:
    - check-source-watermarks
    - run-liquibase-analytics-update
~~~

This is a conceptual pipeline sketch modeled on CI syntax; `needs`, `stages`, and scripts must be adapted to your actual CI platform. It is not direct Liquibase configuration.

The pipeline also needs:

- Distinct target database aliases and secrets.
- One pinned changelog artifact revision across all jobs in the release.
- Per-database serialization/locking to avoid competing migration owners.
- Bounded timeouts and retries.
- Readiness gates after each wave.
- Per-database state and log archiving.
- Manual approval gates for destructive or production steps.
- Downstream halt when prerequisites fail.

## 28. Spring Boot with Multiple DataSources

Spring Boot typically auto-configures Liquibase for a single selected datasource. If an application defines multiple `DataSource`s, never assume Liquibase automatically knows to migrate all databases in the right dependency order.

Architectural options:

1. **Dedicated migration jobs:** each database has an independent Liquibase job; CI/CD orchestrates the DAG. This is usually easiest for controlling order and privileges.
2. **Multiple Liquibase beans:** the application configures separate beans/connections per datasource, explicitly specifying changelog, schema, and dependency order. Carefully manage lifecycle, transaction managers, and auto-configuration for your Spring Boot version.
3. **Split service/database ownership:** each service manages its own database, while release orchestration ensures providers precede consumers.

When using multiple Liquibase beans inside one process, bean initialization order should not serve as an implicit dependency mechanism. Declare dependencies explicitly with readiness checks; for long-running or destructive migrations, standalone jobs are generally easier to observe and control.

Never let both a pipeline migration job and every Spring Boot replica auto-run simultaneously against the same database without a single-writer policy. `DATABASECHANGELOGLOCK` coordinates Liquibase on the same lock table, yet does not coordinate across different databases or non-Liquibase tools.

## 29. Observing Deployment State Across Each Database

A release dashboard should show status per database and per DAG node:

| Database | Liquibase Job | Readiness | Schema/Data Check | Release State |
|---|---|---|---|---|
| `customer_db` | Success | Pass | Pass | Ready |
| `order_db` | Success | Pass | Pass | Ready |
| `billing_db` | Failed | Blocked | Unknown/partial | Needs recovery |
| `analytics_db` | Not started | Blocked | Not checked | Waiting |

Useful telemetry includes:

- Release ID, commit SHA, and changelog revision.
- DBMS/version and database/schema alias.
- Start/finish timestamps and owning user/job.
- Pending/applied changesets and `EXECTYPE`.
- Liquibase lock wait and DBMS lock wait if any.
- Readiness query results, row counts, and watermarks.
- Health of applications/CDC/consumers.
- Errors, retries, resume/rollback decisions, and approvers.

Never expose passwords, tokens, or sensitive business data on dashboards. Logs must contain enough context for diagnosis while respecting access controls.

## 30. Hands-On Exercise: Ordering Three Dependent Databases

Practice in test databases or disposable environments.

### Context

- `customer_db` owns `customer` and `customer_tier`.
- `order_db` owns `order` and stores `customer_ref`.
- `analytics_db` aggregates customer and order data.

### Step 1 — Draw the Dependency Graph

~~~text
customer_db expand
       |
       v
customer_db seed/reference data
       |
       +------------------+
       |                  |
       v                  v
order_db expand       analytics_db expand
       |
       v
order_db backfill/verify
       |
       v
analytics_db consume order data
~~~

### Step 2 — Partition into Waves

| Wave | Work | Completion Condition |
|---|---|---|
| 1 | Customer schema expand | New columns/tables exist; old apps remain compatible |
| 2 | Seed customer reference; order schema expand; analytics schema expand | Provider data ready; independent expansions complete |
| 3 | Order backfill and verify | `customer_ref` valid with no invalid values |
| 4 | Analytics consume order data | CDC/ETL reached watermark; data reconciled |
| 5 | Contract legacy structures | No apps/consumers still use legacy contract |

### Step 3 — Prepare Changelogs

Create separate master changelogs per database, each with its own `DATABASECHANGELOG`. Never reuse one URL across all jobs. Pin the same release revision and provide isolated credentials.

### Step 4 — Execute on Clones

Run Wave 1 and verify schema and application health. Proceed to Wave 2 only after the gate passes. Intentionally fail the order migration due to missing privileges; observe downstream analytics remaining blocked.

### Step 5 — Resume

Fix privileges on the test database, keep the changelog revision unchanged, and inspect `order_db` state before retrying. Never wipe `customer_db` history or re-run already succeeded migrations.

### Step 6 — Test Partial Failure and Rollback

Simulate `analytics` migration failing after `customer` and `order` succeeded. Decide between keeping the expanded schema and forward-fixing analytics vs. executing a planned rollback. Document why no single transaction spans all three databases.

## 31. Pre-Ordering Checklist

- [ ] All databases, schemas, owners, producer services, and consumer services listed.
- [ ] Dependencies classified across schema, reference data, CDC/ETL, keys, and applications.
- [ ] Every dependency edge defines a measurable readiness condition.
- [ ] Dependency graph has no unresolved cycles.
- [ ] Topological sort applied and waves formed; independent nodes evaluated for parallelism.
- [ ] Decided which databases require separate master changelogs vs. shared changelogs.
- [ ] Each Liquibase job has explicit target URL/schema/credentials.
- [ ] Changelog revision/artifact pinned consistently across the release.
- [ ] Each database has a single migration owner at any given time.
- [ ] No assumption that `DATABASECHANGELOGLOCK` locks other databases or non-Liquibase tools.
- [ ] Providers expand before consumers switch; contracts drop only after legacy consumers retire.
- [ ] Data readiness verified separately from schema readiness.
- [ ] CDC/ETL defines watermarks/offsets and acceptable lag criteria.
- [ ] Preconditions check only the connected database; cross-database gates are handled by the orchestrator.
- [ ] Pipeline halts downstream jobs when prerequisites fail.
- [ ] Clear partial-failure, resume, and recovery states defined per database.
- [ ] Rollbacks evaluated by reverse dependencies and generated data rather than assuming atomicity.
- [ ] Tested on clones with representative schemas and data.
- [ ] Multi-DataSource Spring Boot setups have explicit Liquibase beans and ordering.
- [ ] Dashboard records per-database status, readiness, changesets, and release revision.
- [ ] Secrets managed separately; logs expose no sensitive data.
- [ ] Owners, approvals, runbooks, and post-release checks in place.

**Key takeaway:** When dependencies span multiple databases, model providers, consumers, and readiness conditions as a **DAG**, then apply topological ordering to form deployment waves. Liquibase manages changesets and history per database; it does not create distributed transactions or coordinate ordering across databases. A reliable pipeline requires a single writer per database, readiness gates between waves, compatible schema/data migrations during transitions, and resume or forward-fix plans when a release fails partway. This is how verified migrations coordinate across environments and integrate with Spring Boot or CI/CD.
