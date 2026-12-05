# Managing Schema Changes Separately for Production Environments

In **Spring Data Cassandra**, annotations such as `@Table`, `@PrimaryKey`, and `@Column` map Java entities to Apache Cassandra tables. Once a system is running in **production**, however, editing an entity or adding a repository method **does not mean** altering a Cassandra table safely. The schema lives on a distributed cluster, is accessed concurrently by multiple application versions, and may hold large volumes of data; a seemingly minor change can cause query failures, increase load, or break older running application instances.

Therefore, you need a schema change management process **dedicated to production**: recording change history, evaluating compatibility, deploying CQL under control, waiting for nodes to agree on metadata, coordinating with application releases, and planning error recovery. This is the focus of the **Schema Management** chapter in the `SPRING_DATA_CASSANDRA` module, and connects directly to repositories, `CassandraTemplate`, CQL queries, partition keys, consistency, and distributed data performance.

## 1. Why Does Production Need Its Own Process?

In a development environment, you can drop a keyspace or recreate tables for quick experiments. In production, the same action can wipe real data, block write paths, or prevent part of the application from reading existing records. Furthermore, Cassandra schema changes propagate across the cluster, so you must never assume every node sees new metadata at the exact same instant.

Key differences to note:

| Aspect | Development / Test | Production |
| --- | --- | --- |
| Data | Can regenerate synthetic data | Must preserve data, retention policies, and recoverability |
| Application versions | Usually one version running at a time | Old and new versions may coexist during rolling deployments |
| Schema privileges | Developers may manipulate directly | Separate DDL privileges from regular read/write privileges |
| Workflow | Rapid experimentation and fixes | Versioned migrations, reviews, load testing, phased rollouts, and observability |
| Scale | Small data, few partitions | Large partitions, replicas across nodes/datacenters, long backfill windows |
| Failures | Environment can be rebuilt | Must avoid downtime and provide roll-forward/recovery plans |

A change is considered "safe to release" when **the schema, legacy data, new data, and all running application versions** can work together throughout the rollout. Valid `ALTER TABLE` syntax alone is not enough.

## 2. Separation of Responsibilities: Entity Mapping, Repositories, and DDL

Three layers of responsibility should not be conflated into one:

1. **Schema migrations** create or alter keyspaces, tables, and schema components using versioned CQL. These are cluster-level changes, typically executed by a job or deployment pipeline controlled by the data operations team.
2. **Entity mapping** describes how Spring Data Cassandra maps existing tables/columns to Java objects. `@Table` and `@Column` only supply metadata; they do not guarantee the production schema has been upgraded properly.
3. **Repositories/templates** execute data queries and writes. `CassandraRepository`, `CassandraTemplate`, and `CqlTemplate` all depend on the physical schema, partition keys, and CQL rules.

```mermaid
flowchart TD
    A["Business requirement change"] --> Q["Evaluate query contract / access pattern"]
    Q --> M["Versioned CQL migration"]
    Q --> E["New Entity + Repository / Template"]
    M --> CI["Testing and review"]
    E --> CI
    CI --> PR["Production migration job"]
    PR --> AG["Verify schema agreement + table structure"]
    AG --> DEP["Rolling deploy compatible application"]
    DEP --> MON["Monitor, backfill, verify data"]
    MON --> CL["Clean up old schema in a separate release (if needed)"]
```

The crux is **deploying schemas with application versions in mind**. For instance, if a new application executes `SELECT source_system` before `source_system` exists, CQL will reject it. Conversely, adding the new column before deploying code that uses it is usually compatible, because the older application continues reading the columns it already uses.

## 3. Safe Change Rule: Expand → Migrate → Contract

For products that must minimize downtime, the pragmatic model splits changes into phases:

- **Expand:** add new schema elements while the old schema continues serving the current application version, such as adding a column or creating a new read table.
- **Migrate:** deploy compatible code, write new data, backfill historical data if needed, verify results, and gradually shift reads to the new structure.
- **Contract:** stop writing to and drop old structures only after no readers or writers depend on them and verification plus archival/recovery procedures are complete.

This **separates the moment of addition from the moment of removal**. Never bundle potentially breaking changes into a single deployment assuming all services restart simultaneously.

| Type of Change | Example | Typically Appropriate Strategy |
| --- | --- | --- |
| Add optional column | `ALTER TABLE ... ADD source_system text` | Expand schema first, deploy read/write code later; handle legacy null values |
| Add table for a new query | `audit_events_by_actor_day` | Create table, enable new writes, run controlled backfill, verify, then switch reads |
| Change partition key or clustering key | From `(tenant_id, day)` to `(tenant_id, actor_id, day)` | Create a **new table** with the right key; migrate/copy data and switch read paths |
| Change column type or data semantics | `text` to another structure | Prefer a new column/table and gradual conversion rather than expecting safe in-place type alters |
| Rename or drop a column | Remove `legacy_status` | Stop using and verify data first; remove in a separate release |
| Change replication/compaction/TTL | Change data operational policies | Analyze impact per Cassandra version, data, and load; apply via operational procedures |

Cassandra does not support arbitrarily altering primary key components of an existing table in place. **Changing an access pattern usually means creating a new table**, because partition keys and clustering columns are fundamental to how data is stored, routed, and ordered.

## 4. Example A: Adding a Column to a Live Table

Suppose production already has an event table queried by tenant and day:

```sql
CREATE TABLE IF NOT EXISTS audit_events_by_tenant_day (
    tenant_id   text,
    event_day   date,
    event_time  timeuuid,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

The application needs to record the **originating system** `source_system`. This is a regular column, not part of the primary key. An expand migration can use:

```sql
-- Migration V002: add nullable column.
ALTER TABLE audit_events_by_tenant_day
ADD source_system text;
```

Once the migration succeeds and the schema is recognized across nodes, the new entity adds the mapping:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("audit_events_by_tenant_day")
public class AuditEvent {
    @PrimaryKey
    private AuditEventKey key;

    @Column("event_id")
    private UUID eventId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    @Column("source_system")
    private String sourceSystem;

    public AuditEvent() {}
    // Constructors, getters/setters, and AuditEventKey are defined in the project.
}
```

Here `AuditEventKey` is the composite key class for `tenant_id`, `event_day`, and `event_time` mapped with `@PrimaryKeyClass` and `@PrimaryKeyColumn`; the example focuses solely on changing a regular column. No key change on the entity is needed to add `source_system`.

### 4.1. Why Must Historical Data Be Handled?

Rows written before the migration **do not automatically carry a `source_system` value**; when reading the new column, the application must accept `null` or apply an appropriate display fallback such as "unknown." Cassandra does not automatically run an update across all existing rows after `ADD`.

If business rules require `source_system` on all records, write a **dedicated backfill** with a clear scope, load budget, and value-derivation rules. Avoid full-table scans via `SELECT *` without partition keys during peak hours. For partition-keyed tables, scanning can be very expensive and requires a known partition enumeration source or dedicated data pipeline.

### 4.2. Recommended Rollout Sequence

1. Inspect the existing schema, author the `ADD` migration, and test in staging alongside the currently running application version.
2. Run the migration in production through the authorized DDL deployment path.
3. Verify schema agreement and confirm the `source_system` column is present.
4. Deploy the new application with updated mappings and logic writing `source_system`.
5. Monitor read/write errors, latency, and null values on legacy records; backfill if required by the business contract.

During a rolling deployment, older instances may continue writing rows without `source_system`. New logic must tolerate this until all writers are upgraded and data conversion finishes.

## 5. Example B: Changing a Partition Key Requires Creating a New Table

Suppose a new screen needs to display events for **a single user on a single day**, newest first. Table `audit_events_by_tenant_day` has partition key `(tenant_id, event_day)`, so filtering on `actor_id` cannot become an efficient read path on its own. Renaming a repository method from `findRecentByTenant` to `findByActorId` does not fix the schema.

A new table is more appropriate:

```sql
-- Migration V003: create new read-model table.
CREATE TABLE IF NOT EXISTS audit_events_by_actor_day (
    tenant_id   text,
    actor_id    text,
    event_day   date,
    event_time  timeuuid,
    event_id    uuid,
    event_type  text,
    PRIMARY KEY ((tenant_id, actor_id, event_day), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

Query serving the screen:

```sql
SELECT event_id, event_time, event_type
FROM audit_events_by_actor_day
WHERE tenant_id = ?
  AND actor_id = ?
  AND event_day = ?
LIMIT 50;
```

The new table is an **intentional data copy serving an access pattern**, not an "automatic replacement" for the old table. A single event may be stored across multiple tables to serve different read directions.

### 5.1. Rollout Roadmap for a New Table

```mermaid
flowchart TB
    A["V003: CREATE new TABLE"] --> B["Verify schema + access permissions"]
    B --> C["Writer writes to both old and new read models"]
    C --> D["Backfill history by partition / data source"]
    D --> E["Reconcile counts, keys, and sample data"]
    E --> F["Shadow read / canary from new table"]
    F --> G["Switch readers to new table"]
    G --> H["Monitor errors, latency, lag, and completeness"]
    H --> I["Remove old dependencies in a separate release"]
```

Execution details:

- **Schema first:** create the table while no production reader uses it yet to avoid missing-table errors during rolling deploys.
- **Writers before readers:** updated writers also write to `audit_events_by_actor_day` so events occurring during backfill are not missed. If a cutover watermark is needed, record an auditable processing boundary.
- **Backfill from an enumerable source:** iterate over known tenants/days or an event log source, using paging and bounded concurrency; avoid arbitrary cluster-wide scans.
- **Idempotency:** the same event must be written with the same keys and canonical values on retries. If TTLs or write timestamps apply, account for how backfill affects data lifetime and write ordering.
- **Reconciliation:** verify completeness per bucket/tenant, boundary keys, duplicate events, and time ranges. Sample counts via partition-scoped pipelines/reconciliation rather than running a `COUNT(*)` query over an entire huge table.
- **Canary:** route a small fraction of queries to the new table; compare equivalent results once both tables hold matching data and confirm acceptable differences.
- **Reversible read cutover:** retain the old table during the observation period so readers can fall back to the old read path if needed.

**Do not assume writing to two tables is a relational transaction.** Cassandra offers batches and atomicity within specific scopes, yet multi-partition batches must not be used indiscriminately as an "all-powerful transaction" or a bulk-write accelerator. Prepare retry, reconciliation, and partial-failure strategies when only one table write succeeds. If strict consistency is mandatory, re-evaluate the business design and event emission at the system level.

### 5.2. Data Being Updated Concurrently

Backfill and new writers may run in parallel. Clarify upfront:

- Which records belong to backfill versus which belong to new writers?
- Can a record appearing in both streams cause key collisions, overwrite newer data with older state, or reset TTLs?
- If events can be updated or deleted, which source defines the latest version and which task must replay?
- During reconciliation, is "data completeness" measured by count, IDs, payload hashes, or stream watermarks?

Cassandra resolves write conflicts using cell timestamps and internal rules; **retrying old data is not inherently harmless** when timestamps, TTLs, or attributes change. A backfill migration must define update semantics, not just "read table A and insert into table B."

## 6. Versioned and Verifiable Migration Conventions

In production, store CQL changes alongside source code as migrations **with version numbers, strict ordering, and execution history**. The names below are just an organizational example; they do not prescribe a specific tool:

```text
migrations/cassandra/
  V001__create_audit_events_by_tenant_day.cql
  V002__add_source_system.cql
  V003__create_audit_events_by_actor_day.cql
  V004__review_retirement_of_old_columns.cql
```

A migration record should track:

| Attribute | Purpose |
| --- | --- |
| Version and name | Identify ordering, scope, and goal of the change |
| Content checksum | Detect whether a migration file was edited after release |
| Execution status | Know which migrations succeeded, remain pending, or failed |
| Environment and keyspace | Prevent accidentally running staging scripts on production or the wrong keyspace |
| Deployer/pipeline and timestamp | Support auditing and incident traceability |
| Post-check criteria | Schema agreement, expected metadata, smoke tests, and performance |
| Response plan | Roll-forward, feature disable, revert readers to old path, data recovery if needed |

When adopting a migration tool, verify **its Cassandra support** and multi-instance coordination mechanism. Do not assume every tool offering SQL-like `up/down` workflows handles Cassandra DDL identically.

Example of verifying metadata via CQL:

```sql
SELECT keyspace_name, table_name, column_name, type, kind
FROM system_schema.columns
WHERE keyspace_name = 'audit'
  AND table_name = 'audit_events_by_tenant_day';
```

This query verifies details of a specific table after a migration; **it does not replace** cluster-wide schema agreement checks, data compatibility checks, or application read/write tests.

### Be Careful with `IF NOT EXISTS`

`CREATE TABLE IF NOT EXISTS` helps avoid errors when a table already exists, yet **does not verify that the existing schema matches the new definition**. If an existing table shares the name with a different partition key or column set, this statement does nothing while the application continues failing. Migrations need structural verification rather than trusting a successful DDL status.

Similarly, a migration recorded as "succeeded" in a tracking table while the physical schema differs from expectations must be treated as **schema drift** and investigated before continuing.

## 7. Schema Agreement and DDL Execution Order

Cassandra is distributed: schema metadata propagates across nodes via cluster mechanisms. After a `CREATE TABLE` or `ALTER TABLE`, do not immediately roll out all readers requiring the new schema without checking cluster schema consensus.

A sound operational workflow:

1. **Designate a single migration execution path** per keyspace/cluster. Avoid multiple app instances running DDL concurrently at startup.
2. **Execute migrations sequentially** with history tracking and preconditions.
3. **Wait for schema agreement confirmation** using tools/drivers suited to your Cassandra version and cluster state.
4. **Verify actual metadata**: table names, column types, partition keys, clustering columns, and table options match requirements.
5. **Smoke-test queries** using a test partition and the application's actual privileges before enabling new readers.
6. **Halt the rollout on failure** or when nodes are unavailable; investigate rather than piling unverified DDL on top.

Schema agreement proves only that nodes share the same metadata view under the checked conditions. It **does not prove data is backfilled**, the new query contract is valid, or performance meets SLA.

In multi-datacenter clusters, examine the state of nodes/datacenters serving the application. Propagation times and network reachability can vary; never rely on an arbitrary fixed wait such as "sleep 5 seconds" to declare a migration successful.

## 8. Spring Data Cassandra: Decoupling Schema Management from Application Startup

Spring Data Cassandra provides `schema-action` options to assist with creating/adjusting schemas depending on configuration and framework version. Actions meaning **recreate** or schema removal may fit test environments, yet are dangerous if accidentally enabled in production.

In **Spring Boot 3.x** applications using the `spring.cassandra` namespace, production policy is typically to prevent the application from running DDL itself:

```yaml
# application-prod.yml — illustrative
spring:
  cassandra:
    contact-points: cassandra.internal.example
    local-datacenter: dc1
    keyspace-name: audit
    schema-action: none
```

Exact property names and `schema-action` values must be checked against **the specific Spring Boot / Spring Data Cassandra version** in use; older versions may use another namespace such as `spring.data.cassandra.*`. Addresses and keyspaces here are illustrative only.

The key takeaway: **production applications only map and query schemas already deployed by controlled migrations**. Never let pod restarts or service scale-outs trigger table creation or deletion.

If your project configures Spring Data Cassandra manually via `AbstractCassandraConfiguration`, check the schema-action method for your version and ensure production policy disables automatic schema creation/destruction as well. Do not assume Boot properties remain active if custom configuration overrides auto-configuration.

### Why Shouldn't Every Instance Run Migrations on Startup?

When a system runs multiple application replicas:

- Multiple instances may attempt the same DDL concurrently, racing on order and causing hard-to-diagnose startup failures.
- A new instance could deploy a schema incompatible with older running instances.
- Health-check restarts or autoscaling become unplanned triggers for production schema changes.
- The application account must hold DDL privileges, expanding the blast radius of misconfigurations or bugs.

Separate the **migration job** from **application runtime**, granting required DDL privileges only to the migration job and appropriate read/write privileges to runtime. Adjust privilege separation according to your cluster's authentication/authorization setup.

## 9. Compatibility Matrix Between Schema and Application

For the migration adding `source_system`, examine coexistence states:

| Schema | Old Application | New App Using New Column | Assessment |
| --- | --- | --- | --- |
| V1: column absent | Normally works | Can fail when CQL references missing column | Do not release new reader yet |
| V2: column added | Continues working normally | Works if mapping and queries are valid | Desired rolling-deploy window |
| V2, legacy data unbackfilled | Reads old data normally | Must handle `source_system = null` | Data compatibility required |
| V2, data backfilled | Works if still using old columns | Can utilize fuller new data | Confirm only after reconciliation |

When creating a new table, the matrix must also consider **writers and readers** independently: new readers must not expect full historical data before backfill finishes, unless the API tolerates temporarily incomplete data and communicates it clearly.

### Feature Flags and Reversibility

A feature flag can decouple three operations: enabling writers for the new table, running backfill/reconciliation, and enabling new readers. On errors, you can **revert readers to the old table** without immediately dropping the new table. Maintain compatibility for both old and new code long enough to support application-level rollouts and rollbacks.

Rolling back a **schema** is rarely as simple as rolling back code. In particular, `DROP TABLE`, `DROP COLUMN`, or data-losing changes are not trivially reversible; recovery requires pre-tested snapshots/backups and restore procedures.

## 10. Data, TTLs, and Performance During Migrations

Schema migrations themselves are usually metadata changes, yet **backfills, dual-writes, and reconciliation reads** generate far more load than the DDL statement. In Cassandra, budget by partition rather than solely by total table row count.

### 10.1. Backfill Load Budgeting

Suppose 40 million events must be copied to a new table; each event averages 1 KiB, and backfill is throttled to 500 rows/second:

\[
\text{Theoretical duration} = \frac{40{,}000{,}000}{500}
= 80{,}000 \text{ seconds} \approx 22.2 \text{ hours}
\]

This is only a theoretical estimate excluding network overhead, replica count, retries, compaction, tombstones, source scan time, and throttling windows to protect production traffic. Lowering the budget to 100 rows/second to protect production raises duration to roughly 111 hours. Therefore, backfills need checkpoints, resumability, and rate limits—never design them as a single unresumable one-off command.

Metrics to monitor: processed partitions, succeeded/failed row writes, backlog, production p95/p99 query latency, timeouts, node CPU/IO, compaction, tombstones, and actual throughput.

### 10.2. Preserving Data Semantics

When copying data from an old table to a new table:

- **TTL:** if legacy data has 10 days remaining before expiration, rewriting it with a fresh 90-day TTL inadvertently extends its lifetime. Decide whether to preserve remaining TTL or apply a new policy compliant with retention rules.
- **Timestamps and write conflicts:** data may change during copying. Where necessary, intentionally preserve versions/timestamps so stale backfill data does not overwrite newer updates.
- **Deletes/tombstones:** deleted or expired records must not "resurrect" due to delayed backfill; handle deletions and synchronization rules explicitly.
- **Partition keys:** the new table has a different key, so source partition enumeration and reading must be practical and avoid uncontrolled fan-out.
- **Consistency:** choose backfill and reader consistency levels for accuracy targets, fault tolerance, and topology; neither `LOCAL_QUORUM` nor `LOCAL_ONE` creates a cross-table transaction.

Bounded error tolerance, finite retries, checkpoints, and final reconciliation are essential. A migration that merely "finishes the loop" while ignoring write failures or corrupting TTLs is not complete.

## 11. Risks of Destructive Changes and How to Retire Safely

A change like `DROP TABLE audit_events_by_tenant_day` can destroy read paths and data still used by multiple application versions. `ALTER TABLE ... DROP legacy_column` can likewise break older readers and erase column data. These are **destructive** changes and must never be combined into the same rollout as new read-path changes.

Before removing a table or column:

1. Confirm **zero** remaining dependencies across readers, writers, reporting jobs, backfill jobs, legacy services, or operational scripts.
2. Observe real traffic over a sufficiently long window, including daily, weekly, and monthly batch cycles.
3. Migrate and reconcile all data that must be retained, adhering to retention policies and audit requirements.
4. Hold backups/snapshots and recovery runbooks matching cluster capabilities, verified on an equivalent environment.
5. Execute in a dedicated release or migration with proper review/approval and notice to consuming teams.

Once a schema object is dropped, **never equate recreating a table of the same name with data recovery**. `CREATE TABLE` builds only an empty structure; deleted data must be restored from a trusted source if still possible.

## 12. Applicable Production Deployment Workflow

The following workflow illustrates a schema change for a new feature:

| Step | Action | Gate to Proceed |
| --- | --- | --- |
| 1. Analyze | Finalize queries, keys, old/new schema, compatibility, and risks | Review approved; data plan ready |
| 2. Author migration | Versioned CQL, metadata post-checks, checksum, and history | CI validates format and version order |
| 3. Staging | Run migration on representative data; test old/new apps and app rollback | Valid CQL, compatible apps, acceptable load |
| 4. Prepare production | Schedule change window, take required backup/snapshot, scope DDL rights | Permissions and recovery capability ready |
| 5. Expand | Run CQL creating new tables/columns, wait for schema agreement, smoke test | Metadata valid and relevant nodes agree |
| 6. Migrate | Deploy new writers, run rate-limited, checkpointed backfill, reconcile | Data meets completeness/accuracy criteria |
| 7. Cutover | Canary and gradually ramp new readers under feature flags | No error/latency spikes; results match contract |
| 8. Monitor | Observe multiple traffic cycles; roll back readers if needed | Operational criteria met |
| 9. Contract | Remove dependency and drop old structure in a separate release if approved | Zero consumers left; retention/audit satisfied |

When any step fails its gate, **halt subsequent steps**. For example, if backfill has not reached 100% within the required scope, do not switch all readers expecting complete data, even if the new table exists and the new repository starts up cleanly.

## 13. Auditing, Detecting Schema Drift, and Incident Response

**Schema drift** occurs when the production schema diverges from what migration history expects: manual edits, partially failed migrations, environment config differences, or unrecorded changes.

To detect drift early:

- Store and compare actual schema metadata against reviewed definitions, including partition keys, clustering order, columns, and relevant table options.
- Verify migration ordering, checksums, and target environment/keyspace.
- Monitor schema-change logs, statement preparation errors, `Undefined column` / `unconfigured table` errors, and application mapping failures.
- After every schema change, run smoke tests matching real query contracts, not just `CqlSession` connectivity checks.
- Upon detecting drift, pause subsequent migrations and determine exact cluster state before taking corrective action.

If a new rollout triggers errors, a sound incident response order is:

1. Disable the feature flag or revert readers to the still-working old read path.
2. Throttle or pause backfills or dual-writes exceeding load budgets.
3. Inspect schema agreement, metadata, permissions, app versions, and exact CQL errors.
4. Apply a **roll-forward** migration or redeploy a compatible application version; avoid hastily `DROP`ping new structures.
5. Re-enable only once data, load, and queries satisfy readiness criteria.

Well-designed application-level rollback is usually far more reliable than trying to "undo" a data-destroying DDL change.

## 14. Common Mistakes

| Mistake | Why It Is Dangerous | Better Practice |
| --- | --- | --- |
| Letting every pod auto-create/recreate schema on startup | DDL contention, table-drop risk, version skew | Separate migration job; safe production schema action |
| Editing `@Table` and deploying as if the table auto-updates | Java mappings and actual schema can mismatch | Review CQL migrations before using new entities/repositories |
| Running `CREATE TABLE IF NOT EXISTS` and assuming schema is valid | An existing table with the same name may have different keys/columns | Reconcile against expected metadata |
| Changing partition key in place on a live table | Read paths and data distribution change fundamentally | Create a new table, sync, and migrate gradually |
| Enabling new readers before backfill | Missing historical data or missing-table errors | Expand → write/backfill → verify → read cutover |
| Running unthrottled backfills | Spikes production timeouts and latency | Rate-limit, checkpoint, and support pause/resume |
| Using full-table `COUNT(*)` to reconcile every large migration | Triggers expensive full-data scans | Reconcile by partition/bucket, analytics pipelines, or targeted sampling |
| Dropping columns/tables right after deployment | Older instances and periodic jobs still depend on them | Stop usage first, observe, and contract separately |
| Treating schema agreement as migration completion | Synchronized schema does not guarantee data or performance | Verify data, readers/writers, and SLAs too |

## 15. Scenario Exercises

**Scenario 1 — Adding a new required field.** A screen requires `source_system` on every event, while the production table holds 2 years of data serving thousands of requests/second. Should you add the column and immediately update the API to reject any row with null?

**Hint:** No. Expand the schema first, update writers, define historical data rules, and run a controlled backfill; enforce mandatory validation only after verifying data and compatibility across rolling deployments.

**Scenario 2 — Querying by actor.** A new repository adds `findByActorId`, while the existing table is partitioned by `(tenant_id, event_day)`. Should you enable `ALLOW FILTERING` to ship immediately?

**Hint:** First build a read table keyed by `(tenant_id, actor_id, event_day)`, create the migration, set up writers/backfill, and load-test. `ALLOW FILTERING` does not turn a query missing an appropriate partition key into a path with predictable cost.

**Scenario 3 — Multi-instance deployment.** Each instance is configured to create tables at startup. A new instance deploys while older instances still serve requests. How would you change this workflow?

**Hint:** Move DDL into a controlled migration job instead of letting each instance run schema changes; wait for schema agreement and verify compatibility before rolling out the application. Keep older versions fully functional during the transition.

**Scenario 4 — Rollback.** Ran `DROP TABLE` during a release, then discovered an end-of-month batch job still needed that data. Will redeploying old code solve this?

**Hint:** It will not restore lost data. You need a recovery plan from appropriate sources/backups if available and must handle it as an operational incident; next time, inventory consumers periodically, run a separate contract phase, and test restores beforehand.

## Conclusion

Managing Cassandra schema changes in **production** combines data modeling, application version coordination, and cluster operations. `@Table` and repositories describe how Spring Data Cassandra uses tables; CQL migrations determine how tables exist and evolve. Prioritize **backward-compatible** changes, run DDL separately from application startup, verify schema agreement, run rate-limited backfills, reconcile data, and preserve the ability to revert readers to older paths.

Practical rule: **design the query contract first → author versioned migrations → expand schema → deploy compatible code → migrate and verify data → remove old schemas only once all consumers have stopped using them**. This keeps Spring Data Cassandra querying the right partition keys while meeting availability, consistency, and performance requirements in distributed environments.
