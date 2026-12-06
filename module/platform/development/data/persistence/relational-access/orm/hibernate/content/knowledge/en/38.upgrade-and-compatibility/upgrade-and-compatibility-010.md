# Phased Upgrades with Safe Rollback to a Verified Version

A Hibernate release may run cleanly in staging yet fail immediately during production rollout: the new application version emits different SQL, a new column is missing on some databases, an old batch job still writes data under the previous schema, or a migration dropped a column that the old binary needs during a rollback.

An upgrade plan must answer two questions:

1. How do we introduce the new version into production step by step, observe its impact, and limit the blast radius?
2. If an error occurs, how do we revert to a verified artifact without corrupting modified data or schemas?

**A phased upgrade** is a controlled rollout through compatible steps. Each step ensures that every application version able to coexist during the rollout window works against the active schema. **Rollback** is a pre-designed and rehearsed capability, not a last-minute guess about whether an old binary can still run.

In a Hibernate system, you must evaluate the application artifact, Hibernate/provider version, database schema, and existing data together. Rolling back a binary does not automatically roll back the schema or data. If a migration dropped an old column, the previous application version may fail to run even though the old JAR file is intact.

This lesson belongs to the **Upgrade and Compatibility** chapter of the Data Persistence Relational Access ORM Hibernate module. It covers N/N+1 compatibility, expand-contract migrations, rolling/canary/blue-green deployments, Hibernate upgrades, rollback testing, production observability, and recovery runbooks.

> **Scope:** Examples focus on Java, Hibernate ORM 6.x, Jakarta Persistence, and migration tools such as Flyway/Liquibase. Exact setting names, migration APIs, dialect behaviors, and Hibernate/Spring Boot/JDK compatibility must be verified for the specific versions in use.

---

## 1. Four Components That Must Be Mutually Compatible

A Hibernate application is more than one binary. At least four components evolve over time:

| Component | Example change | Rollback risk |
| --- | --- | --- |
| Application artifact | JAR/container image v42 replacing v41 | New code writes data old code does not understand |
| Hibernate/provider | Hibernate 5.x to 6.x | SQL, type mappings, query behavior, or APIs change |
| Database schema | Add/alter/drop columns, indexes, constraints | Old binary cannot read/write the new schema |
| Persisted data | Backfill, normalization, enum/state change | Old code cannot understand new format/meaning |

A release may change only code yet still depend on a schema migration. A Hibernate upgrade may leave the entity model untouched yet alter SQL or mapping behavior. A data backfill may render records unreadable by an old binary even without a schema change.

The release plan must specify which versions are compatible with pre-/post-migration schemas, pre-/post-backfill data, and coexisting application versions during a rolling deployment.

## 2. The N and N+1 Concept

Let:

- **N:** the current, verified production version.
- **N+1:** the candidate release.
- **S:** the current schema.
- **S+1:** the schema after an additive/expand migration.

During a rolling deployment, there can be a window where:

```text
Instance A: application N
Instance B: application N+1
Database:   schema S+1
```

Both N and N+1 can read/write the database simultaneously. If N is incompatible with S+1, the rollout can fail even if N+1 works well.

| Application | Schema S | Schema S+1 |
| --- | --- | --- |
| N | Verified | Must verify compatibility before rollout |
| N+1 | Only if designed to support it | Primary target |

Do not assume an old binary is compatible with a new schema. Prove it through migration design and integration tests.

## 3. Distinguishing Application, Schema, and Data Rollback

Three operations are often lumped under "rollback", yet they carry different consequences.

**Application rollback**

- Routes traffic back to a verified artifact.
- Can reuse the previous container image/JAR.
- Safe only if the old artifact is compatible with the current schema and data.

**Schema rollback**

- Reverts database structure to the old state.
- May require dropping columns/tables/indexes or changing types.
- Can lose data written after the migration.
- May be impossible once the new binary has written data in a new format.

**Data rollback**

- Reverses changes on backfilled or newly written rows.
- Requires exact old/new mappings and recoverability.
- May be irreversible if the transformation discarded information.

A rollback plan must state which layer is being rolled back. In many releases, the safe path is rolling back the application while keeping the expanded compatible schema in place, rather than immediately running a down migration.

## 4. Designing Releases Compatibility-First

Before deploying N+1, determine:

1. Which schema does N+1 require?
2. Can N run on that schema?
3. Can N+1 read un-backfilled legacy data?
4. Does N+1 write data that N understands?
5. Which background workers, schedulers, consumers, and admin tools still run N?
6. Can we revert to N after N+1 has written data?
7. When is it safe to drop the legacy schema?
8. Is any data unrecoverable after the transformation?

Compatibility must cover every writer, not only the HTTP application. An old consumer, cron job, batch import, or sibling service might continue writing to the same tables.

---

## 5. Expand-Contract: Safe Migration Pattern for Rolling Deploys

A common pattern for changing schemas with rollback capability is **expand-contract**.

- **Expand:** add new structures while old code keeps working.
- **Migrate:** backfill/transform data in a repeatable manner.
- **Switch:** shift the application to read/write the new structures.
- **Contract:** remove old structures only after no binary or consumer needs them and the rollback window has closed.

```mermaid
flowchart TD
    A["S: Current schema<br/>App N running"] --> B["Expand<br/>Add new column/table/index"]
    B --> C["Compatible deploy<br/>N and N+1 coexist"]
    C --> D["Backfill<br/>Migrate data in batches"]
    D --> E["Switch reads/writes<br/>Enable feature flag"]
    E --> F["Observe + rollback window<br/>Keep old structures"]
    F --> G["Contract<br/>Retire old column and drop later"]
```

Key point: do not combine expand and contract in a single deployment if you need the ability to revert to the old binary.

## 6. Example: Renaming a Column with Expand-Contract

Suppose the old schema has:

```sql
create table customer (
    id bigint primary key,
    full_name varchar(200) not null
);
```

The application wants to rename the field to `display_name`.

A compatibility-breaking migration:

```sql
alter table customer
    rename column full_name to display_name;
```

Immediately after the migration, binary N still emits SQL referencing `full_name` and can fail.

### Phase 1: Expand

Add the new column while keeping the old column:

```sql
alter table customer
    add column display_name varchar(200);
```

This is an additive migration. Binary N continues reading/writing `full_name`.

### Phase 2: Deploy Code Compatible with Both Columns

An intermediate version can:

- Read `display_name` if populated, falling back to `full_name`.
- On write, update both columns within the same transaction.
- Avoid dropping the old column.
- Avoid assuming every row is already backfilled.

A transitional mapping can map both fields:

```java
@Column(name = "full_name")
private String legacyFullName;

@Column(name = "display_name")
private String displayName;
```

This illustrates dual-column mapping; in a real application, avoid two writable properties causing inconsistent updates. You can use one read-only property, a lifecycle/service method, or a suitable custom mapping, while clearly defining which column is the source of truth.

### Phase 3: Backfill Legacy Data

```sql
update customer
set display_name = full_name
where display_name is null;
```

For large tables, run in bounded batches with checkpoints. Never run a massive single `UPDATE` without measuring locks, WAL/redo, replication lag, and transaction duration.

Backfills must be idempotent: re-running them must not corrupt validly updated data. Filtering only rows missing the new value is one example; add version/checkpoint guards if rows can change concurrently.

### Phase 4: Switch Reads

After verifying rows are populated and all writers are synchronized:

- Switch reads to `display_name`.
- Keep dual-writes during the rollback window.
- Monitor nulls, mismatches, and application errors.
- Gate the read path with a feature flag if gradual rollout is needed.

### Phase 5: Contract

Only after no app N/old workers remain, no scripts/reports/consumers reference the old column, the rollback window has closed, backups/PITR are verified, and fallback code is gone, drop the old column:

```sql
alter table customer
    alter column display_name set not null;

alter table customer
    drop column full_name;
```

The contract step is a separate release. Once the old column is dropped, rolling back to binary N may no longer be possible.

## 7. Data Consistency During Dual-Write

Dual-write looks simple yet creates two data sources that can drift apart.

```text
full_name    = "An Nguyen"
display_name = "An Nguyen"
```

If one writer updates only `full_name`, the columns diverge. If one writer updates only `display_name`, the old binary reads stale data.

Define:

- Which writers have write authority?
- Do both fields share the same validation/normalization?
- Do updates occur in the same DB transaction?
- Do any triggers or generated columns interfere?
- How does backfill handle rows updated concurrently?
- Are there metrics detecting mismatches?
- On rollback, which column serves as the recovery source of truth?

Do not treat dual-writing across two independent databases as atomic without a distributed transaction or dedicated consistency protocol.

## 8. Batched and Resumable Data Backfill

A production backfill requires:

- **Idempotency:** safe to re-run.
- **Checkpointing:** knowing progress position.
- **Batch size:** bounding rows/transaction.
- **Rate limiting:** avoiding database overload.
- **Progress metrics:** rows processed, failed, remaining.
- **Retries:** handling transient errors.
- **Consistency:** never overwriting newer updates.
- **Auditing:** knowing which migration job modified data.

Pseudo-code:

```java
while (true) {
    List<Long> ids = repository.findNextBatch(
        lastProcessedId,
        batchSize
    );

    if (ids.isEmpty()) {
        break;
    }

    transactionTemplate.executeWithoutResult(status -> {
        for (Long id : ids) {
            repository.backfillDisplayNameIfMissing(id);
        }
    });

    lastProcessedId = ids.get(ids.size() - 1);
}
```

This is an illustrative skeleton; batch queries need deterministic ordering and must handle rows deleted/updated mid-run. Never hold a single transaction open across millions of rows.

### Keyset Pagination Instead of OFFSET for Large Backfills

```sql
select id
from customer
where id > :last_id
order by id
limit :batch_size;
```

Keyset pagination by ID avoids increasing `OFFSET` costs. If IDs do not reflect update order, choose a checkpoint matching the target row set and backfill predicate.

### Do Not Concurrently Backfill Over Newer Data

If a user updated `display_name` after the job read the old value, the job must not overwrite with stale data. Use predicates like `display_name is null`, optimistic versions, or conditional updates checking affected row counts.

## 9. Transactional Migrations and Migration History

Some DDL statements are transactional in a DBMS; others have restrictions or auto-commit. Rollback capability depends on the engine, statement, and migration tool.

Determine:

- Is DDL transactional on this DBMS/version?
- Does index creation require concurrent mode?
- Does constraint validation lock the table?
- Does the migration tool wrap migrations in a transaction?
- Can statements be re-run after a mid-way failure?
- Do migrations have external side effects?

Do not assume a Flyway/Liquibase file is atomic across every DBMS. Check exact engine semantics.

With Flyway, versioned migrations apply in order and store checksums. Once applied in shared environments, editing an old migration file causes checksum mismatches or divergent environment histories.

Principles:

- Migrations already executed in shared environments should be treated as immutable.
- Add a new migration to fix schemas.
- Do not edit production history just to make staging look "cleaner".
- Check migration status before deployment.
- Use consistent naming/versioning conventions.
- Review DDL and execution impact before running heavy migrations.

With Liquibase, `changeSet`s also have identities/checksums and tracking history. Follow immutable or controlled changeset policies appropriate for your tool/version.

Flyway example:

```text
V042__add_customer_display_name.sql
V043__backfill_customer_display_name.sql
V044__make_display_name_not_null.sql
V045__drop_legacy_full_name.sql
```

These illustrate separate steps; V045 should run well after V042 and only after the rollback window ends.

## 10. Do Not Use Hibernate Schema Auto-Update as Release Migration

In production, avoid relying on:

```properties
spring.jpa.hibernate.ddl-auto=update
```

to change schemas without reviewed migrations.

Reasons:

- Does not express full migration intent.
- Poorly handles data backfills/transformations.
- Hard to review locking/impact.
- Can vary across environments.
- Produces no explicit release sequence.
- Lacks sufficient information for rollback planning.

Prefer Flyway/Liquibase or a managed migration mechanism. Hibernate can validate mappings against the schema:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

`validate` checks mapping/schema compatibility within Hibernate's scope; it does not prove every index, trigger, RLS policy, or query behavior is accurate.

---

## 11. Rolling Deployment: Multiple Versions Coexisting

A rolling deployment replaces instances gradually while serving traffic.

```mermaid
flowchart LR
    LB["Load balancer"] --> A["Instance N"]
    LB --> B["Instance N+1"]
    A --> DB[("Schema S+1")]
    B --> DB
```

For a window, both N and N+1 connect to the DB simultaneously. This requires schema S+1 to be compatible with both.

Common risks:

- Binary N does not know about a new `NOT NULL` column lacking a default.
- N+1 writes a new enum/string that N cannot parse.
- Old worker N writes data in the previous format.
- N+1 changes query semantics or index assumptions.
- Migration locks delay startup of new instances.
- N and N+1 run the same scheduled job concurrently.
- Cache keys/serialized payloads are incompatible across versions.

Rolling deployment checklist:

1. Apply additive schema changes first.
2. Confirm app N still works on the new schema.
3. Deploy N+1 incrementally by batch/instance.
4. Monitor health, DB errors, pool, latency, and domain errors.
5. Do not run destructive contract migrations inside the rolling window.
6. Once all instances are N+1, verify workers/consumers also upgraded.
7. Retain binary rollback capability for the defined window.
8. Contract the schema in a later release.

## 12. Canary Deployment: Testing on a Subset of Traffic

Canary routes N+1 to a small subset of instances/traffic before scaling out.

```mermaid
flowchart TD
    R["Incoming traffic"] --> P{"Canary routing"}
    P -->|95%| N["Stable N"]
    P -->|5%| C["Canary N+1"]
    N --> DB[("Shared database")]
    C --> DB
    C --> M["Canary metrics"]
    M --> D{"SLO and error budget OK?"}
    D -->|Yes| G["Increase traffic gradually"]
    D -->|No| X["Stop canary / rollback N+1"]
```

The 95/5 split is illustrative only, not a default.

Canary helps observe error rates, p95/p99 latency, SQL errors/slow queries, connection pools, CPU/heap/GC, lock waits, domain validation failures, message consumer lag, and dead-letter queues.

### Canaries Can Cause Database Side Effects

Even with 5% traffic, N+1 still writes to the shared database. If N cannot understand data written by N+1, routing traffic back to N is insufficient for recovery.

Before canary, prove write compatibility or restrict canary to read-only paths/appropriate feature flags.

## 13. Blue-Green Deployment: Switching Traffic Between Two Environments

Blue-green maintains two deployment environments:

- Blue: stable N.
- Green: candidate N+1.

```mermaid
flowchart TD
    U["Users"] --> SW{"Traffic switch"}
    SW --> B["Blue: N"]
    SW --> G["Green: N+1"]
    B --> DB[("Shared database")]
    G --> DB
```

Advantages: fast traffic switching, warm-up and smoke testing the candidate before switchover, and retaining the old environment for traffic recovery.

However, if Blue and Green share a database, schema/data remain a shared compatibility point. Blue-green does not magically create safe rollback if Green wrote data Blue cannot understand.

If each environment has its own database, switching traffic requires replication/cutover/data synchronization. That is a separate migration challenge, not just flipping a load balancer.

| Strategy | Strengths | Conditions/risks |
| --- | --- | --- |
| Rolling | Fewer resources, continuous deploy | N/N+1 must be compatible while coexisting |
| Canary | Limits blast radius, gradual traffic ramp | Needs observability; writes still have side effects |
| Blue-green | Fast traffic switch, candidate warm-up | Shared DB still requires schema/data compatibility |
| Read-only shadow | Compares outputs without writing | Must ensure shadow avoids side effects/excess DB load |
| Dark launch | Exercises code paths without exposing feature | Background jobs/listeners may still trigger side effects |

None of these strategies replaces expand-contract. They control traffic rollout; expand-contract controls schema/data compatibility.

## 14. Feature Flags Support Logic Rollback

Feature flags allow deploying new code without activating new behavior yet:

```java
if (featureFlags.useNewCustomerName()) {
    return customer.getDisplayName();
}

return customer.getFullName();
```

Flags can enable new reads for canaries, ramp percentages of tenants/requests, quickly disable buggy code paths, compare old/new outputs, and decouple deployment from feature release.

### Feature Flags Cannot Fix Schema Incompatibility

If new code dropped an old column or wrote formats old code cannot read, disabling a flag may not restore rollback capability.

Flags must be designed before irreversible data transformations occur. Inspect all paths, including async consumers, caches, and batch jobs.

Flag management rules:

- Have an owner and purpose.
- Have a safe default.
- Expose metrics showing where the flag is active.
- Enforce controlled permissions for toggling.
- Set a flag cleanup deadline.
- Do not use flags to maintain legacy code indefinitely.
- Document dependencies between flags and schema migrations.

## 15. Read Compatibility and Write Compatibility

Two concepts to separate:

**Read compatibility:** a binary can read data written by another version.

**Write compatibility:** data written by a binary remains understandable by versions that must coexist/be rolled back to.

Enum example:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    PAID,
    CANCELLED,
    REFUNDED
}
```

If N lacks `REFUNDED`, Hibernate/app N can throw an error when reading that row. An N+1 rollout writing `REFUNDED` followed by rolling back to N can break N.

Options:

- Deploy the ability to read the new value across all compatible versions before writing it.
- Store status as stable codes with an intentional fallback.
- Enable the new status only after rollback to N is no longer required.
- Hold new workflow state in a separate table/event until all readers upgrade.

Do not catch every exception and default unknown statuses to `DRAFT`; that can corrupt business logic.

## 16. Phased Data Type and Association Changes

Suppose changing an `amount` column from integer cents to decimal. The breaking way is altering the type in one migration while the old binary expects integer semantics.

Safer plan:

1. Add nullable `amount_decimal`.
2. Deploy code reading with fallback and dual-writing both representations.
3. Backfill from cents to decimal via a defined transformation.
4. Compare old/new values, checking rounding and overflow.
5. Switch reads to decimal.
6. Keep the old field during the rollback window.
7. Stop old writes and drop the old column in a later release.

Define scale, rounding mode, currency minor units, and numeric bounds before backfilling. Do not assume every currency uses two decimal places.

When moving a direct foreign key to an association table, create the table/FKs/indexes first; deploy code reading old and new data; backfill association rows; dual-write; check for orphans/missing links; switch reads; drop old columns only after the rollback window.

Changing a primary key also affects foreign keys, external APIs, event payloads, cache keys, URLs, ETL, Hibernate's identity map, and `equals` semantics. Usually you must add the new key, maintain old/new mappings, migrate readers/writers incrementally, and retire the old key only after all consumers have upgraded.

---

## 17. Phased Hibernate Upgrades

Upgrading Hibernate can involve multiple layers of change:

- Hibernate API/SPI.
- Jakarta Persistence version.
- Java/JDK baseline.
- Spring Boot integration.
- Dialect behavior.
- Type mappings.
- SQL generation.
- HQL/JPQL interpretation.
- Identifier generation.
- Caching and event listeners.
- JDBC driver compatibility.

A major upgrade needs a compatibility matrix before changing dependencies.

| Component | Current | Target | Confirmed? |
| --- | --- | --- | --- |
| Java runtime | Current JDK | JDK supporting target | Yes/No |
| Spring Boot | Current Boot | Boot compatible with Hibernate | Yes/No |
| Hibernate ORM | Current ORM | Target ORM | Yes/No |
| Jakarta Persistence | Current API | Target API | Yes/No |
| JDBC driver | Current driver | Driver supporting DB/server | Yes/No |
| Database | Current DB | Supported DB version | Yes/No |
| Cache provider | Current provider | Compatible provider | Yes/No |
| Envers | Current module | Same version line | Yes/No |

Do not upgrade Hibernate independently beyond Spring Boot's dependency management without verifying the support matrix.

## 18. Hibernate 5 to 6: Areas to Inspect

Projects upgrading from Hibernate 5.x to 6.x must handle the namespace shift from Java Persistence to Jakarta Persistence:

```java
// Previously
import javax.persistence.Entity;

// Jakarta Persistence
import jakarta.persistence.Entity;
```

Not every `javax.*` package changes; only APIs belonging to Jakarta EE/Jakarta Persistence. Avoid mechanical project-wide search-and-replace.

Areas to review:

- Jakarta imports and dependencies.
- Hibernate configuration properties whose names/semantics changed.
- Custom dialects and type contributions.
- `UserType`/`BasicType` and SPI integrations.
- HQL/JPQL query semantics.
- Native query result mappings.
- SQL aliases and generated SQL assumptions.
- Identifier/sequence behavior.
- JDBC type mappings.
- Custom interceptors/listeners.
- Second-level cache providers.
- Envers.
- Query hints and lock hints.
- Spring Boot integration compatibility.

This is an inspection checklist, not a claim that every application must edit every item. Follow the migration guide for your exact minor/major version and test the extension points your app uses.

## 19. Do Not Rely on Legacy SQL Text After Upgrading Hibernate

Hibernate may change SQL formatting, aliases, join order, parameter typing, or query strategies while keeping results accurate. Tests comparing raw SQL strings can fail even when behavior is equivalent.

Conversely, queries may still run while semantics changed for null handling, pagination, grouping, or result types.

After upgrading, prioritize testing result sets, null/empty behavior, sorting/pagination, locking, generated IDs, flush order when business logic depends on constraints, query count/performance budgets, and DB execution plans for critical queries.

Assert exact SQL only when it is an intentional contract, such as native SQL or specific performance requirements.

## 20. Upgrading Dependencies in a Controlled Branch

Recommended process:

1. Create a dedicated branch/release candidate.
2. Pin versions of Java, Spring Boot, Hibernate, JDBC driver, and cache provider.
3. Read migration guides/release notes across all intermediate versions if crossing multiple majors.
4. Compile production/test sources.
5. Address API deprecations/SPI changes.
6. Run unit tests.
7. Run ORM integration tests on the target DB.
8. Run migrations from old schemas.
9. Compare query outputs and performance baselines.
10. Package an immutable artifact/container image.
11. Record commit, dependency lock/SBOM, and image digest.
12. Promote the artifact through staging and canary.

Do not rebuild the same version tag per environment if you want certainty about which binary is running. Promote the exact verified artifact.

### Schema Validation When Upgrading Hibernate

In test/staging, you can use:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

to catch certain mapping/schema mismatches. Ensure migrations run before Hibernate startup validation.

Do not use `ddl-auto=update` to automatically patch differences after upgrading. Write explicit migrations, review DDL, and inspect DB catalogs.

## 21. Separate Hibernate Upgrades from Domain Schema Changes When Possible

If a single release upgrades Hibernate major, alters entity mappings, swaps primary keys, changes enum values, adds caching, rewrites queries, and runs data backfills, pinpointing a canary failure becomes very difficult.

You can split into releases:

- Release A: upgrade Hibernate with schema and domain behavior largely unchanged.
- Release B: modify mappings/queries as required.
- Release C: expand schema and deploy compatible code.
- Release D: backfill/switch.
- Release E: contract/drop legacy.

Splitting is not always possible, yet reducing changing variables per release makes investigation and rollback far easier.

---

## 22. Testing N/N+1 Compatibility Before Rollout

A useful integration matrix:

| Test case | App | Schema | Data | Expected |
| --- | --- | --- | --- | --- |
| Baseline | N | S | Old | Pass |
| Expand compatibility | N | S+1 | Old | Pass |
| New version on expanded schema | N+1 | S+1 | Old | Pass |
| Backfilled data | N+1 | S+1 | New | Pass |
| Rollback candidate | N | S+1 | Data written by N+1 | Pass if rollback is committed |
| Contract validation | N+1 | S+2 | New | Pass |
| Legacy removed | N | S+2 | New | No longer supported |

The critical case often missed is **N running on the expanded schema against data written by N+1**.

If that case cannot pass, reverting the binary to N requires alternatives: disabling new writes, reversing data transforms, restoring the database per RPO, or forward-fixing in N+1. Document the choice before deployment.

## 23. Test Rollback as a Real Scenario

Knowing how to pick an old image in the deployment tool is not enough.

A rollback rehearsal should:

1. Create a database from a production-like snapshot/fixture.
2. Apply the expand migration.
3. Deploy N+1.
4. Write a representative dataset using N+1.
5. Run backfills/feature flags if included in the release.
6. Route traffic back to N.
7. Run critical APIs/workers on N.
8. Check data integrity and SQL errors.
9. Measure recovery time.
10. Document conditions that cause rollback to fail.

Rehearsals must use realistic data formats, including new enums/statuses, nullability, associations, and boundary values. Testing rollback before N+1 writes any data does not prove post-release rollback is actually safe.

## 24. Classifying Migrations by Reversibility

| Change type | Typical rollback feasibility | Approach |
| --- | --- | --- |
| Add nullable column | Easier | Keep column when rolling back app |
| Add table/index | Usually easier | Can keep new structure |
| Add nullable FK | Conditional | Check data and writers |
| Backfill copy to new column | Possible | Retain old data and check mismatches |
| Normalize/transform values | Can lose information | Preserve mapping/original value if needed |
| Tighten `NOT NULL`/`UNIQUE` | Conditional | Validate data first, check old writers |
| Change enum vocabulary | Hard | Expand readers before writing new values |
| Drop column/table | Hard | Contract only after rollback window |
| Change PK/FK graph | Very complex | Multiple stages, dependency inventory |
| Delete/merge rows | May be irreversible | Backups, audit mapping, compensating data |

A migration tool supporting down migrations does not mean a data transformation is business-reversible.

## 25. Why Down Migrations Are Not Always the Right Rollback

Suppose you migrated:

```text
full_name = "An Nguyen"
display_name = "An Nguyen"
```

Later, the new binary lets users edit `display_name` to "An N." while the old column still holds "An Nguyen".

Running a down migration copying `display_name` back to `full_name` alters legacy data. Copying the other way loses new data.

Before writing a down migration, ask:

- Can old values be restored accurately?
- Are writers actively changing data during rollback?
- Must original values/audits be preserved?
- Can it reverse by key/version?
- Can we roll back via application compatibility while keeping the new schema?

For lossy changes, a forward-fix is usually safer than a speculative down migration.

## 26. Forward-Fix: Fixing Errors by Migrating Forward

When schema/data have progressed too far for safe rollback:

- Halt the rollout.
- Keep or revert to a compatible binary if possible.
- Create a new migration to fix the issue.
- Backfill/repair data in batches.
- Deploy the patched artifact.
- Verify integrity.
- Preserve required audits/backups.

For example, a migration set a wrong default. Instead of editing an already-executed migration file, create a new migration adjusting the default and repairing affected rows.

Forward-fix is not an excuse to skip rollback planning. It is the pre-defined recovery branch when data rollback is unsafe.

## 27. Backups, Snapshots, and Point-in-Time Recovery

Backups are not an instant Undo button.

Before risky migrations:

- Confirm backups completed and restores have been rehearsed.
- Know RPO/RTO.
- Check PITR windows and WAL/binlog retention.
- Record migration timestamps.
- Identify database/schema/tenant scope.
- Know how to restore into an isolated instance for verification before cutover.
- Have a plan for writes occurring after the snapshot.

Restoring an entire database to pre-migration time can erase legitimate transactions committed afterward. In live-traffic systems, decide how to freeze writes, replay events, or reconcile data per business processes.

Never treat "we have backups" as sufficient without knowing how long restore takes and which writes would be lost.

## 28. Managing Migration Locks and Deployment Time

DDL can acquire locks that block application traffic. Before running migrations:

- Inspect query/DDL execution plans if DBMS supports it.
- Identify lock modes and duration.
- Choose batched backfills.
- Set appropriate statement/lock timeouts.
- Avoid long-running transactions.
- Monitor replication lag.
- Define how to abort a migration mid-flight.
- Run against representative data sizes.
- Choose a maintenance window if required.

For example, PostgreSQL can create large indexes concurrently, which carries its own transaction restrictions. Do not copy that option to another DBMS or assume the migration tool automatically splits transactions properly.

## 29. Expanding Schemas Without Long Locks

Changes that look additive can still lock or rewrite tables depending on DBMS/version, such as adding columns with defaults, changing types, validating constraints, or creating indexes.

Do not judge a migration by SQL line count. Understand table rewrites, lock modes, full table scans, online/concurrent indexes, constraint validation, batching strategies, and disk/WAL/replication capacity.

Run migration rehearsals on production-sized databases and watch lock/replication metrics.

## 30. Rolling Deploys and Hibernate SessionFactory Startup

When an N+1 instance boots, Hibernate may scan entity metadata, validate schemas, initialize connection pools, build query/metadata caches, initialize L2 cache providers, and register event listeners.

A canary can fail before receiving traffic due to mapping/schema mismatches or DB permissions. Include startup readiness in rollout gates.

Readiness should confirm the application context started, the connection pool works, schema compatibility validation succeeded, required cache/providers initialized if mandatory, and migration state matches. Light critical read-only query smoke tests can be included where appropriate.

Do not let readiness checks run heavy queries every few seconds or put noticeable load on the database.

## 31. Background Workers and Message Consumers Must Be Included in the Plan

A system can have HTTP APIs, scheduled jobs, queue consumers, batch imports/exports, admin scripts, reporting services, and data warehouse pipelines reading the same schema.

If you roll out only web instances, worker N can still read new enums/statuses or columns and fail.

Inventory all database writers/readers with owners, versions, and upgrade timing. If message payloads/schemas also change, apply versioned event contracts and compatibility windows similar to the database.

## 32. Caching and Serialization During Rollback

External state outside the database can make binary rollback insufficient:

- Redis caches holding objects/JSON in new formats.
- Hibernate L2 caches holding entries from new mappings/versions.
- Different query cache invalidations.
- Session replication containing serialized classes.
- Distributed locks or job metadata using new formats.
- Outbox/event payloads already published externally.

Before deployment, define cache namespacing/versioning and safe invalidation. Do not arbitrarily deserialize Java objects across versions without a compatibility contract.

If cached data is reconstructible, controlled invalidation is usually safer than keeping entries with incompatible schemas. However, broad cache flushes can trigger cache stampedes; plan warm-up/rate limiting.

## 33. Message/Event Contracts Also Need Expand-Contract

If N+1 emits a new event that consumer N cannot understand, rolling back the consumer can fail even when the DB schema is compatible.

Principles:

- Add optional fields first.
- Old consumers ignore unknown fields if serialization contracts allow.
- Do not change the meaning of existing fields without versioning.
- Do not emit new enum values before readers are compatible.
- Use schema registries/contract tests if supported.
- Monitor consumer lag and dead-letter queues.
- Have a replay/reprocess plan.
- Do not delete old events before retention/replay windows expire.

Database compatibility is only one part of release compatibility.

## 34. Observability Must Be Defined Before Canary

A rollout cannot be controlled using only "pod healthy" signals.

| Group | Metrics |
| --- | --- |
| Application | Request rate, error rate, p95/p99 latency |
| Hibernate/JDBC | SQL exceptions, statement rate, slow queries, batch behavior |
| Connection pool | Active, idle, pending, acquisition timeouts |
| Database | CPU, locks, waits, connections, replication lag |
| JVM | CPU, heap, GC pauses, thread saturation |
| Domain | Validation failures, transition rejections, duplicate operations |
| Messaging | Consumer lag, retries, dead letters |
| Migration | Rows processed, rows remaining, errors, duration |
| Data integrity | Null counts, mismatch counts, orphan rows, duplicate keys |

Do not attach raw SQL, user IDs, or request IDs as high-cardinality metric labels. Use stable operation names/fingerprints and controlled trace/log correlation.

## 35. Set Actionable Rollout Gates

A gate should define metrics, baselines, stop thresholds, evaluation windows, minimum request volumes, decision-making authority, rollback triggers, and fallback handling if telemetry drops.

Example:

```text
Canary 5%:
  Continue if:
    - no new migration/schema errors
    - error rate within agreed threshold
    - p95/p99 within SLO
    - pool pending stable
    - no unexpected DB lock/replication regression
    - domain rejection rates unchanged

  Stop if:
    - sustained 5xx increase
    - critical persistence exceptions
    - data integrity mismatch
    - database saturation
```

Thresholds must come from the application's SLOs and production baselines, not one generic number across all systems.

## 36. Distinguish Deploy Errors from Migration Errors

When a canary fails, classify:

- **Application error:** null pointer, validation, serialization, API regression. Binary/flag rollback may suffice if the schema is compatible.
- **Hibernate/ORM error:** mapping mismatch, query parser, SQL generation, type binding. Check versions/dialects/drivers and SQL errors.
- **Migration error:** missing column/index/constraint, lock timeout, checksum mismatch. May require halting deployment, repair, or forward migration.
- **Data compatibility error:** new enum, null/format unreadable by old code. Rolling back the binary may worsen the incident.
- **Infrastructure error:** pool, network, DB capacity, cache. Rolling back code may not fix the root cause.

Runbooks need a classification step before taking actions that could lose data.

---

## 37. Recommended Phased Release Workflow

```mermaid
flowchart TD
    A["1. Inventory + compatibility matrix"] --> B["2. Expand migration"]
    B --> C["3. Verify N on S+1"]
    C --> D["4. Deploy N+1 canary"]
    D --> E{"Gates pass?"}
    E -->|No| R["Stop rollout<br/>Rollback N+1 if compatible"]
    E -->|Yes| F["5. Increase rollout"]
    F --> G["6. Backfill / switch flags"]
    G --> H["7. Observe rollback window"]
    H --> I["8. Contract in later release"]
```

**Step 1 — Inventory:** list instances, workers, readers/writers, schema versions, cache formats, event contracts, and external consumers.

**Step 2 — Expand migration:** add compatible structures without breaking drops/renames. Rehearse locks and runtime.

**Step 3 — Verify N on S+1:** run the current binary against the new schema with the test suite and smoke tests.

**Step 4 — Canary N+1:** use immutable artifacts, small traffic, feature flags, and monitoring. Do not enable incompatible writes.

**Step 5 — Increase rollout:** ramp traffic per gates. Confirm all app/worker versions.

**Step 6 — Backfill and switch:** run checkpointed batches; validate data; enable new reads; keep dual-writes/fallbacks during the rollback window if needed.

**Step 7 — Observe rollback window:** keep old schemas and artifact N ready. Rehearse rollback whenever data semantics change.

**Step 8 — Contract:** drop legacy fields/indexes/tables in a separate release once no readers/writers need them.

## 38. Rollback Runbook: When Canary Fails

A minimal runbook should contain clear steps:

1. **Stop rollout:** stop increasing traffic or instances.
2. **Freeze risky migrations/backfills:** pause jobs at safe checkpoints; do not kill transactions recklessly.
3. **Classify failure:** application, ORM, schema, data, infrastructure, or downstream.
4. **Check compatibility:** can N read/write the current schema and data?
5. **Disable new behavior:** turn off feature flags if it is a safely toggleable code path.
6. **Route traffic to N:** only once compatibility is proven.
7. **Drain N+1:** shut down new consumers/schedulers gracefully to avoid losing messages.
8. **Verify health:** APIs, workers, SQL errors, pools, DB locks, and data integrity.
9. **Preserve evidence:** logs, traces, migration versions, artifact digests, backfill checkpoints.
10. **Choose repair:** application rollback, forward-fix, data repair, or PITR per RPO.
11. **Confirm recovery:** compare SLO/data metrics against baseline.
12. **Keep contract migrations paused:** do not drop legacy structures until the incident is resolved.

Do not reflexively run down migrations immediately after rolling back a binary.

## 39. Example Rollback Decision Conditions

| Situation | First action | Condition |
| --- | --- | --- |
| N+1 spikes 5xx due to code regression | Stop canary, route to N | N is compatible with schema/data |
| N+1 hits mapping error at startup | Stop rollout | Identify schema/config mismatch |
| Add-column migration succeeded, N+1 fails | Keep expanded schema, roll back N+1 | N was verified on S+1 |
| N+1 wrote new enum, N cannot parse | Do not route blindly to N | Stop writes/repair/forward-fix needed |
| Backfill corrupted yet old column intact | Stop job, assess data | Rebuild from old source/audit |
| Old column already dropped | Do not expect N to run directly | Restore/recreate compatibility/forward-fix |
| DB saturation during migration | Halt rollout ramp, throttle migration | Monitor locks/replication and resume policy |

## 40. Safely Stopping a Migration Job

A backfill may be mid-batch. When stopping:

- Wait for the current transaction to commit/roll back per policy.
- Save the committed checkpoint.
- Confirm the job can resume idempotently.
- Do not mark the overall migration complete while rows remain unprocessed.
- Record failed rows and error reasons.
- Check whether new writers altered the predicate.
- Do not drop the source column before validation finishes.

If the job uses a cursor/checkpoint, persist the checkpoint in the same transaction as batch progress where possible to avoid "data written without checkpoint" or vice versa.

## 41. Rollback Artifacts Must Be Immutable and Reproducible

Retain container image digests/JAR checksums, Git commit SHAs, dependency locks/SBOMs, build metadata, runtime configuration versions, before/after migration versions, feature flag states, image registry retention, and deployment manifest/chart versions.

Do not rely solely on mutable tags like `latest` or `stable`. Rollback needs the exact verified binary, not a rebuild from an old branch against changed dependency repositories.

## 42. Configuration Rollback and Database Permissions

Old applications may not understand new configuration: renamed properties, feature flag keys, connection pool settings, Hibernate settings, cache region configs, rotated secrets, or TLS/driver options.

Version configs alongside artifacts and check compatibility. If secrets rotated, old binaries must work with new credentials or have an overlap window. Never restore revoked secrets just to roll back code.

Upgrades can also alter DB grants. If rolling back to N, roles/permissions must remain sufficient for N. Do not grant DDL privileges to the application runtime user just for startup migration convenience.

## 43. Blue-Green with Database Migrations: Two-Phase Cutover

If Blue and Green share a DB:

- Expand the schema before starting Green.
- Blue must keep working.
- Green runs smoke tests.
- Switch traffic.
- Keep Blue warm without letting background jobs run twice.
- Roll back traffic only if Blue understands data Green wrote.
- Contract the schema in a later release.

If each color has its own database, you need data replication/sync, a defined write leader, zero-lost-write guarantees, and a reverse replication or freeze/reconcile plan. Never let both environments write independently without a consistency protocol.

Application blue-green does not solve database cutovers by itself.

## 44. Upgrading Cache Providers, Envers, and JDBC Drivers

When upgrading Hibernate or a cache provider, check provider/module versions, serialization formats, region naming, key structures, tenant isolation in cache keys, eviction/invalidation, cluster topology, startup/warmup, and cached entries from old versions.

If formats are incompatible, version namespaces or clear caches in a controlled way. Account for cold-start cache load so the DB is not overwhelmed after deployment.

If using Envers, check the Envers version on the same Hibernate line, audit table schemas, revision entities, custom revision listeners, transaction rollbacks, audit table migrations, and historical queries before/after upgrading.

When upgrading the JDBC driver or DB server, run integration tests on the target version; check timezones, UUIDs, JSON, arrays, numeric precision, generated IDs/defaults, batch updates, timeouts/cancellation, exception translation, and TLS/authentication. Opening a connection is not enough; run representative persistence operations.

## 45. Query Behavior and Indexes After Upgrading

A new Hibernate version can generate different SQL for the same HQL/Criteria. After upgrading, re-measure critical queries:

- Query counts.
- Result correctness.
- Execution plans.
- Rows scanned/returned.
- Index usage.
- Lock durations.
- p95/p99.
- Connection holding time.

Do not add new indexes by guesswork before verifying the SQL. Indexes carry write overhead and migration locks; base decisions on plans and workloads.

## 46. Contract Tests for Schemas and Consumers

A contract test suite can verify required columns/constraints, supported enum/string values, critical queries executing, data formats readable by N and N+1, event schemas accepted by consumers, migrations from old versions producing expected schemas, and rollback compatibility holding throughout the committed window.

You can query schema catalogs or run integration tests on every migration. Avoid writing contract tests coupled to internal aliases/SQL formatting that are not part of the API.

---

## 47. Complete Rollout Example: Adding a New Status

Suppose we need to add `REFUNDED` status to `Order`.

### Initial State

- App N has enums `DRAFT`, `CONFIRMED`, `PAID`, `CANCELLED`.
- Database stores the enum as `VARCHAR`.
- App N deserializes every value into a Java enum.
- App N does not recognize `REFUNDED`.

### Dangerous Plan

1. Deploy N+1 with enum `REFUNDED`.
2. N+1 writes `REFUNDED`.
3. Canary fails.
4. Roll back to N.
5. N reads the `REFUNDED` row and throws an error.

### Phased Plan

1. **Expand readers:** deploy a compatible version that can read `REFUNDED` without producing it yet.
2. Confirm all APIs/workers/consumers needing rollback understand the value.
3. If using DB `CHECK` constraints, expand the constraint to accept `REFUNDED` before writing.
4. Deploy feature code producing the status behind a disabled flag.
5. Canary new code on limited traffic.
6. Enable the flag by cohort after verification.
7. Monitor transitions, refunds, audits, and reports.
8. Maintain compatible read/write support during the rollback window.
9. Remove compatibility code in a later release only after N is no longer a rollback target.

If readers cannot be upgraded first, model the new state/refund record so binary N ignores it safely or choose forward-fix instead of rolling back to N once new values are written.

## 48. Hibernate Major Upgrade Rollout Example

Suppose upgrading from Hibernate 5.x to 6.x:

**Preparation**

- Verify Java/Spring Boot/Jakarta compatibility.
- Read migration guides and release notes.
- Inventory custom `UserType`s, dialects, listeners, native queries, caches, and Envers.
- Pin dependency versions.

**Compatibility branch**

- Fix Jakarta imports when required by the target stack.
- Fix changed APIs/SPIs.
- Run unit tests.
- Run ORM integration tests on the production DB engine.
- Validate migrations/schemas.

**Staging**

- Run smoke tests.
- Compare query outputs.
- Measure statement counts and latency.
- Check batching, generated IDs, optimistic locks, and caches.
- Rehearse rolling back to the old Hibernate binary against the new schema.

**Production**

- Expand schema first if needed.
- Deploy canary.
- Watch startup, SQL errors, DB load, p95/p99, lock waits.
- Ramp traffic per gates.
- Keep old artifact and schema compatibility window.
- Contract schema/clean old compatibility in a later release.

Do not change domain schemas unnecessarily just to prove a Hibernate major upgrade succeeded.

## 49. Release Evidence: What to Record After Each Stage?

A release record should include:

```text
Release: order-api 42
Artifact digest: sha256:...
Git commit: ...
Java: ...
Spring Boot: ...
Hibernate ORM: ...
JDBC driver: ...
Database engine/version: ...

Schema before: V041
Schema after:  V043
Migration IDs applied: V042, V043

Deployment strategy: canary
Initial traffic: 5%
Rollback artifact: order-api 41 (digest ...)
Rollback compatibility: verified on schema V043
Data format changes: none / described
Feature flags: ...
Backfill checkpoint: ...
SLO gates: ...
Owner: ...
Rollback decision: ...
```

This record tells on-call engineers exactly which artifact is running and where they can revert.

## 50. Regular Rollback Drills

An untested rollback plan is an assumption.

In staging or game days:

- Deploy N+1.
- Run migrations.
- Write data via the new code.
- Inject a controlled fault.
- Stop the rollout.
- Roll back the binary.
- Verify DB/data/cache/event behavior.
- Measure recovery time.
- Document failure points and update the runbook.

Do not rehearse only the case where N+1 wrote nothing. Include at least one scenario with new writes, partial backfill, and active workers.

## 51. Common Upgrade Mistakes

1. **Renaming/dropping columns immediately on deploy:** old binaries break. Use expand-contract.
2. **Assuming rolling back a JAR rolls back the DB:** they are independent states. Keep schemas compatible.
3. **Backfilling in one massive transaction:** locks/WAL/replication lag. Batch and checkpoint.
4. **Dual-writing with no source of truth:** two columns diverge. Define writers and consistency.
5. **Testing only N+1 on the new schema:** overlooks binary N. Test N on S+1.
6. **Not testing N reading data written by N+1:** rollback can fail. Rehearse write compatibility.
7. **Running contract migrations too early:** burns the way back. Wait out the rollback window.
8. **Editing already-applied migrations:** history/checksum drift. Add a new migration.
9. **Using `ddl-auto=update` in production:** uncontrolled schema drift. Use migrations.
10. **Using H2 to validate native SQL:** dialect differs. Use the target DB.
11. **Upgrading Hibernate and schemas together:** hard to isolate root causes. Split releases when possible.
12. **Overlooking custom Hibernate SPIs:** startup/runtime failures. Inventory extension points.
13. **Adding an enum and writing the new value immediately:** old binaries fail parsing. Expand readers first.
14. **Canarying reads only, ignoring writes:** new data can break N. Verify write compatibility.
15. **Blue-green with an incompatible shared DB:** old color cannot roll back. Expand schema.
16. **Forgetting old workers:** background jobs still use old schemas. Inventory all consumers.
17. **Ignoring cache formats:** rollback reads corrupt cache entries. Version/invalidate caches.
18. **Not pinning artifacts:** rollback tag can point to a different binary. Use digests/checksums.
19. **Trusting backups without restore drills:** unknown RTO/RPO. Rehearse restores.
20. **Restoring DB and losing recent writes:** no transaction reconciliation. Build a data recovery plan.
21. **Lossy down migrations:** irreversible data. Choose forward-fix or preserve originals.
22. **No rollout gates:** canary lingers despite errors. Define thresholds/owners.
23. **Ignoring migration locks:** deploy stalls the DB. Rehearse on representative data.
24. **Turning off flags after data format shifted:** old binary still fails. Flags must pair with compatibility.
25. **Not recording migration checkpoints:** unknown backfill progress. Persist reliable progress.
26. **Not verifying schemas post-migration:** code runs on wrong schemas. Validate and smoke test.
27. **No rollback owner:** incident wastes decision time. Assign owner and authority upfront.
28. **Bundling contract migration with canary:** removes fallback path. Split phases.
29. **Not testing event/message schemas:** old consumers fail. Version contracts.
30. **Measuring only process health:** misses ORM/data regressions. Track SLOs and data integrity.

---

## 52. Practice Exercises

1. **Build a compatibility matrix:** list apps N/N+1, schemas S/S+1, data formats, and workers; mark required compatible combinations.
2. **Expand-contract column rename:** create `full_name`/`display_name`, write additive migration, dual-write, idempotent backfill, read-path switch, and separate contract.
3. **Batched backfill:** use keyset pagination, checkpointing/rate limiting; stop after a few batches, resume, and verify newer data is not overwritten.
4. **Test old binary on expanded schema:** boot artifact N against S+1, run critical APIs/queries/workers, and archive evidence.
5. **Test rollback after new writes:** deploy N+1, write new data, route back to N, and verify N reads/writes cleanly.
6. **Canary rollout:** define gates for 5xx, p95, SQL errors, pool pending, DB locks, and data mismatches.
7. **Feature flag for read path:** deploy code supporting both old/new read paths, toggle by cohort, compare, and toggle back off.
8. **Add enum value:** add `REFUNDED`; test old readers, `CHECK` constraints, event consumers, and rollback.
9. **Rehearse Hibernate upgrade:** inventory SPIs/custom types/dialects/queries and run the integration suite on the target DB.
10. **Test cache compatibility:** populate cache entries from the old version, deploy the new version, and test reads/invalidation.
11. **Migration lock rehearsal:** run DDL/backfill on a representative dataset and observe lock durations and replication lag.
12. **Backup restore drill:** take a snapshot, restore into a separate environment, check integrity, and measure RTO.
13. **Blue-green with shared DB:** verify schema compatibility, background jobs, caches, and traffic rollback switches.
14. **Event contract compatibility:** add an optional field, test old/new consumers, retries, DLQs, and replay.
15. **Write a rollback runbook:** document artifact digests, migration versions, flags, checkpoints, stop conditions, owners, and verification queries.

---

## 53. Self-Check Questions

**1. Why does rolling back a binary not roll back the schema?**  
The binary and database schema are two independent states; deployment tools swap only the artifact.

**2. What is expand-contract?**  
Adding compatible structures, migrating/switching over, and removing legacy structures only in a later phase.

**3. What does N/N+1 mean?**  
The current production version and the next candidate version that may coexist during rollout.

**4. Why test N on schema S+1?**  
To prove the old binary still works if rollback is needed after an expand migration.

**5. How does read compatibility differ from write compatibility?**  
Read is understanding existing data; write is producing data that coexisting/rollback versions still understand.

**6. Why not rename a column directly?**  
Old binaries still reference the legacy column name and can fail.

**7. What does an idempotent backfill mean?**  
Re-running it causes no corruption and does not overwrite validly processed data.

**8. Why batch backfills?**  
To bound locks, transaction duration, WAL/redo, memory, and replication lag.

**9. When is it safe to contract the schema?**  
Once all legacy readers/writers have stopped and the rollback window has ended.

**10. Does canary guarantee safe rollback?**  
No; canary bounds traffic yet can still write incompatible data into a shared DB.

**11. Does blue-green automatically solve schema compatibility?**  
No; when both colors share a DB, schema/data must still remain compatible.

**12. Can a feature flag fix a destructive migration?**  
No; a flag changes code paths, not dropped columns or deleted data.

**13. Why can a new enum break rollback?**  
The old binary may fail to deserialize the new value.

**14. Should you edit a migration already executed in production?**  
Normally no; add a new migration to keep schema history consistent.

**15. Do down migrations always reverse data?**  
No; some transformations are lossy or lack an inverse mapping.

**16. What is a forward-fix?**  
Resolving an incident via a forward migration/code patch rather than reverting schema/data to the old state.

**17. Are backups enough for immediate rollback?**  
No; you need restore drills, known RPO/RTO, and plans to reconcile post-snapshot writes.

**18. Why inventory background workers?**  
Old workers may continue reading/writing legacy schemas and event formats while the web app upgrades.

**19. What must a Hibernate major upgrade check?**  
Jakarta APIs, SPIs, dialects, types, SQL, queries, IDs, caches, Envers, and integration compatibility.

**20. Which namespace can change from Hibernate 5 to 6?**  
Persistence APIs move from `javax.persistence` to `jakarta.persistence` in Jakarta stacks.

**21. Should you assert exact legacy SQL strings after upgrading Hibernate?**  
Only when SQL text is a contract; usually test results, constraints, query counts, and execution plans.

**22. Can `ddl-auto=update` replace production migrations?**  
It should not; migrations need explicit intent, versioning, and review.

**23. What does `ddl-auto=validate` prove?**  
Certain mapping/schema compatibilities Hibernate checks, not the entire database contract.

**24. Why use immutable artifact digests?**  
To ensure rollback deploys the exact verified binary rather than a mutable tag that may have been overwritten.

**25. When is dual-write dangerous?**  
When multiple writers update two representations out of sync or without a clear source of truth.

**26. Why test rollback after N+1 has written data?**  
That is the real rollback state; testing before any writes misses format incompatibilities.

**27. Does caching affect rollback?**  
Yes; entries/serialization/key formats from a new version may be incompatible with the old version.

**28. What must be observed during migration locks?**  
Lock modes/durations, blocked queries, replication lag, transaction timeouts, and resumability.

**29. Why do event schemas also need expand-contract?**  
Old consumers may fail on new payloads/values even when the database schema is compatible.

**30. What must a rollback runbook contain?**  
Stop conditions, artifact digests, migration states, compatibility evidence, owners, commands, and verification steps.

**31. When use forward-fix instead of down migration?**  
When data underwent lossy transformation or a down migration risks erasing valid writes.

**32. Why not combine a Hibernate upgrade with a domain schema redesign?**  
Changing too many variables at once makes root causes hard to isolate and rollback complex.

**33. What is the benefit of read-only shadow testing?**  
Compares behavior of the new version while limiting writes, though DB load/side effects must still be controlled.

**34. When can contract migrations run?**  
Once confirmed no binaries, workers, reports, or consumers need the legacy structures.

**35. How do you know a rollout has recovered?**  
SLOs, persistence errors, DB/pool health, and data integrity return to baseline; critical workflows are verified.

---

## 54. Pre-Upgrade and Pre-Rollout Checklist

### Compatibility and Design

1. [ ] Recorded N/N+1 artifacts, Hibernate, Spring Boot, JDK, JDBC driver, and DB versions.
2. [ ] Inventoried all readers/writers: APIs, jobs, consumers, scripts, reports.
3. [ ] Defined schema/data compatibility for the rolling window.
4. [ ] Distinguished application rollback, schema rollback, and data rollback.
5. [ ] Selected expand-contract for breaking schema changes.
6. [ ] Defined source of truth during dual-write.
7. [ ] Verified enum/message/cache compatibility.
8. [ ] Defined rollback window and contract timing.

### Migrations and Data

9. [ ] Additive migrations reviewed and rehearsed.
10. [ ] Previously applied migrations kept immutable per policy.
11. [ ] Backfills are idempotent with batching/checkpointing/rate limiting.
12. [ ] Metrics track rows processed/remaining/failures.
13. [ ] Checks verify nulls, mismatches, duplicates, and orphan rows.
14. [ ] Evaluated DDL locks, table rewrites, indexes, and replication lag.
15. [ ] Confirmed DBMS supports required transactional behavior.
16. [ ] Backups/PITR exist and restores have been rehearsed.
17. [ ] Destructive contract migrations are not executed prematurely.

### Hibernate/Application

18. [ ] Read migration guide for the exact version.
19. [ ] Verified Jakarta imports and dependency alignment.
20. [ ] Inventoried custom dialects, types, listeners, interceptors, Envers, and caches.
21. [ ] Ran unit and ORM integration tests on the target DB.
22. [ ] Validated mappings/schemas after migrations.
23. [ ] Tested critical query results, pagination, IDs, locks, and batch behavior.
24. [ ] Tested N on S+1.
25. [ ] Tested N reading data written by N+1 if rollback is committed.

### Rollout and Rollback

26. [ ] Artifacts/image digests are immutable and traceable.
27. [ ] Suitable canary/rolling/blue-green strategy chosen.
28. [ ] Rollout gates tied to SLOs and data integrity.
29. [ ] Feature flags have owners, defaults, and cleanup plans.
30. [ ] Background workers/consumers have a rollout plan.
31. [ ] Cache namespacing/invalidation addressed.
32. [ ] Rollback commands and owners defined.
33. [ ] Rehearsed rollback after N+1 wrote data.
34. [ ] Defined when to use forward-fix/PITR.
35. [ ] Safe pause/resume available for backfills.
36. [ ] Smoke tests and verification queries ready post-rollback.
37. [ ] Contract migration separated into a later phase.
38. [ ] Release record captures artifacts, schemas, flags, and checkpoints.

## 55. Summary

- Upgrading Hibernate is a coordinated change across application artifacts, ORM/provider, schema, and persisted data.
- **Rolling deployments require N and N+1 to be compatible with the shared schema during coexistence.**
- **Expand-contract** lets you add new structures, backfill, switch behavior, and drop legacy structures only after the rollback window.
- Application rollback does not automatically roll back the database; distinguish code, schema, and data rollback.
- Canary/blue-green limits or shifts traffic, yet does not automatically protect data written by the new version.
- Feature flags help switch code paths, yet cannot restore broken schema/data changes.
- Backfills need idempotency, batching, checkpoints, rate limiting, and data validation.
- Hibernate major upgrades require inspecting APIs/SPIs, Jakarta namespaces, dialects, SQL, queries, identifiers, caches, and Envers.
- Rollback tests must include data written by N+1, not just a traffic-free deployment.
- When data transforms are irreversible, forward-fix or backup/PITR recovery may fit better than down migrations.
- Run contract migrations only after all legacy readers/writers leave the system and the rollback window closes.

**Final takeaway:** an upgrade can revert cleanly to a verified version when compatibility is designed from the very first migration. Keep legacy schemas during the transition, verify the old binary against new data, monitor canaries with clear signals, and contract only when a return path is no longer needed.

---

## References

1. [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): mappings, schema validation, SQL, transactions, locking, and persistence behavior.
2. [Hibernate ORM Migration Guides](https://hibernate.org/orm/documentation/): upgrade guidance across major/minor versions.
3. [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): persistence APIs, entity lifecycle, relationships, and transactions.
4. [Spring Boot Reference — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): datasource/JPA integration and persistence configuration.
5. [Flyway Documentation](https://documentation.red-gate.com/flyway): versioned migrations, validation, and migration history.
6. [Liquibase Documentation](https://docs.liquibase.com/): changeSets, deployment, and rollback behavior.
7. [PostgreSQL Documentation — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): locks and semantics of schema changes on PostgreSQL.
8. [PostgreSQL Documentation — CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html): index creation and concurrent index operations.
9. [Testcontainers for Java](https://java.testcontainers.org/): database containers for integration tests and migration rehearsals.

SQL and configuration examples must be tailored to your specific DBMS, Hibernate, Spring Boot, and migration-tool versions. Consult documentation for your exact versions and rehearse on representative data before applying in production.
