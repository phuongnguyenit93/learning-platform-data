# Executing a Schema Change with Migrations and Compatibility Testing

A new feature requires every order to carry an `external_reference` for reconciliation with a partner system. In Java, adding a field to an entity takes only a few minutes. However, if production runs multiple application versions concurrently, the `orders` table already holds millions of rows, and older workers are still writing data, a schema change can cause downtime or corrupt data.

A safe database change must coordinate at least four things: **the schema, existing data, running application versions, and the deployment procedure**. Hibernate mappings are only part of the picture. Migrations create or alter the schema; backfills transform old data; compatibility tests prove old and new application versions can operate against the schema at every stage.

This article uses adding `external_reference` as a running example. We will add a nullable column, deploy application code capable of compatible reads/writes, backfill data in chunks, verify data, tighten constraints, and drop legacy structures only after all old versions have stopped using them.

~~~text
Design the change
      |
      v
Expand schema (nullable column / new index)
      |
      v
Deploy code compatible with both old and new schema
      |
      v
Backfill existing data in chunks
      |
      v
Validate data + enable new read path
      |
      v
Enforce constraints (NOT NULL / UNIQUE)
      |
      v
Contract schema (drop old column/logic when safe)
      |
      v
Test, observe, and verify
~~~

**Core principle:** Schema migration and data migration are two related yet distinct tasks. Apply changes in backward/forward-compatible steps so each deployment works against the currently active schema, even when application instances are not upgraded simultaneously.

> **Scope:** Java 17+, Spring Boot, Spring Data JPA, Hibernate ORM 6.x, Jakarta Persistence, Flyway or Liquibase, and PostgreSQL serve as the illustrative context. DDL, transactional DDL, online index creation, locking, and migration tool syntax vary across DBMSs/versions. PostgreSQL examples must be adapted if production uses MySQL, SQL Server, Oracle, or another database.

## 1. Learning objectives

After this lesson, you can:

1. Plan a schema change where old and new application instances operate concurrently.
2. Distinguish schema migrations, data migrations, and Hibernate schema generation.
3. Apply the expand–migrate–contract strategy.
4. Write versioned migrations using Flyway or Liquibase.
5. Design nullable-first rollouts and chunked backfills.
6. Maintain compatibility across application versions during rolling deployments.
7. Safely add `NOT NULL`, `UNIQUE`, indexes, and foreign keys.
8. Validate Hibernate mappings against migration-managed schemas.
9. Write integration tests on production-like databases using Testcontainers.
10. Test both fresh migrations from an empty schema and upgrades from an old schema with data.
11. Build rollback/roll-forward, checkpointing, and recovery strategies.
12. Monitor migration progress and handle failures in production.

## 2. Distinguishing schema migration and data migration

**Schema migration** modifies database structure:

- Adding/dropping/renaming columns.
- Creating indexes, constraints, tables, or sequences.
- Changing data types, precision, or nullability.
- Changing foreign keys or unique constraints.

**Data migration/backfill** modifies existing row contents:

- Populating a new column from legacy data.
- Normalizing values.
- Converting enum codes.
- Merging/splitting data.
- Generating new keys or references.
- Cleaning up legacy data after transition.

For example, adding `external_reference` involves at least two tasks:

1. `ALTER TABLE orders ADD COLUMN external_reference ...`
2. Computing and writing values for already-existing orders.

Doing only the first step leaves the feature incomplete if new code expects every row to have a reference.

## 3. Why not let Hibernate modify the production schema?

Hibernate offers `hibernate.hbm2ddl.auto` options such as `none`, `validate`, `update`, `create`, or `create-drop` depending on configuration/version.

In production, an explicitly managed migration tool should be the source of truth for the schema. Reasons:

- Migrations have ordering and history.
- They can be reviewed in code reviews.
- They can run in a separate pipeline/operational step.
- Upgrades from previous versions can be tested.
- Checksums/versions are tracked.
- Controlled data backfills can be executed.
- Prevents every application instance from attempting schema changes on startup.

`update` is not a complete production migration strategy: it does not clearly express data transformations, deployment compatibility, or rollbacks.

## 4. Designing the change before writing DDL

Suppose the current table is:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(50) NOT NULL,
    source_code VARCHAR(64),
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

New requirements:

- Each order has an external reference supplied by a partner or derived from source data.
- The reference must be stable.
- Must not collide within the same tenant.
- New APIs must return the reference.
- Old instances may still read/write `source_code` during rolling deployments.

Before writing migrations, decide:

- Is the reference required for every historical order?
- Can it be derived from `source_code`?
- If no source exists, is generating a replacement value allowed?
- Is uniqueness global or scoped per tenant?
- Is the reference case-sensitive?
- Can it change after the order is created?
- Which applications/workers write new data?
- Does `source_code` need to be kept long-term for legacy integrations?

These are domain decisions; migrations must never invent fake business values just to fill `NULL`s.

## 5. Checking compatibility between application and schema

During a rolling deployment, the database schema and application version do not switch simultaneously. Combinations can include:

| Application | Schema | Situation |
|---|---|---|
| App v1 | Old schema | Initial state |
| App v1 | Expanded schema | Old app running on new schema |
| App v2 | Expanded schema | Main new version |
| App v1 + v2 | Expanded schema | Rolling deploy |
| App v2 | Contracted schema | After old instances stop |
| App v1 | Contracted schema | Disallowed if v1 still needs old column |

A safe migration must identify which pairs must work together. Do not test only "new app on new schema".

## 6. The expand–migrate–contract strategy

### Expand

Add new structures in a way that does not break old code:

- Add nullable columns.
- Create new tables without requiring them yet.
- Add indexes/constraints that do not reject old data.
- Keep old columns.

### Migrate

Transition applications and data:

- Deploy code that can read the new schema while falling back to the old schema when needed.
- Dual-write during the compatibility window while old instances still read the old column.
- Backfill historical rows.
- Validate data.
- Enable the new read path via a feature flag or controlled rollout.

### Contract

Only after proving no old consumers remain:

- Alter the new column to `NOT NULL` if required by the domain.
- Add remaining unique/FK constraints.
- Stop writing the old column.
- Deploy code that no longer reads the old column.
- Drop the old column in a separate migration.

Never merge expand and contract into a single migration when rolling deployments are required.

## 7. Compatibility matrix for the external_reference example

| Phase | Schema | App behavior | Compatible with App v1? |
|---|---|---|---|
| Initial | Only `source_code` | v1 reads/writes `source_code` | Yes |
| Expand | Add nullable `external_reference` | v1 unaware of new column | Yes |
| Dual-write deploy | Both columns exist | v2 writes both, reads with fallback | Yes if old logic is preserved |
| Backfill | Populate new column | v1 and v2 both active | Yes if write paths are coordinated |
| Read switch | New column complete | v2 reads `external_reference` | v1 can still run if old column stays valid |
| Contract | Old column dropped | Only v2 | No |

The compatibility matrix clarifies when it is safe to run breaking migrations.

## 8. Step 0: inventory every consumer of the schema

Before altering anything, locate everywhere `orders.source_code` is read or written:

- Hibernate entities/repositories.
- Native SQL queries.
- Batch jobs.
- Scheduled tasks.
- ETL/reporting jobs.
- Stored procedures/triggers.
- Other services.
- BI tools or data warehouse pipelines.
- Admin scripts and operational tools.

A column might disappear from Java code yet still be consumed by another integration. Only drop columns after identifying all consumers and their owners.

## 9. First migration: adding a nullable column

Example Flyway SQL migration:

`V102__add_external_reference_to_orders.sql`

~~~sql
ALTER TABLE orders
    ADD COLUMN external_reference VARCHAR(64);
~~~

The new column is nullable so old application instances can keep inserting without knowing about it.

In PostgreSQL, adding a nullable column without a default is generally lighter than adding a `NOT NULL` column with a default on some versions/configurations, though lock acquisition still occurs and must be checked on your target DB/version.

Never assume every `ALTER TABLE` is metadata-only or non-blocking to traffic.

## 10. Why adding NOT NULL upfront can break rolling deployments

Suppose v1 inserts:

~~~sql
INSERT INTO orders(id, tenant_id, source_code, status, created_at)
VALUES (?, ?, ?, ?, ?);
~~~

If the migration adds:

~~~sql
ALTER TABLE orders
ADD COLUMN external_reference VARCHAR(64) NOT NULL;
~~~

without a suitable default, v1's INSERT fails because it provides no value for the new column.

Even with a database default, verify:

- Does the default make business sense?
- Does Hibernate's insert behavior omit the column so the DB default applies?
- Can old code read that value?
- Could the default create duplicate references?
- Must historical data still be backfilled?

Nullable-first usually expands the schema more safely; constraints are tightened once data and applications are ready.

## 11. Hibernate mappings during the expand phase

Entity v2 can add:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false, length = 50)
    private String tenantId;

    @Column(name = "source_code", length = 64)
    private String sourceCode;

    @Column(name = "external_reference", length = 64)
    private String externalReference;

    @Column(name = "status", nullable = false, length = 30)
    private String status;
}
~~~

During the initial phase, `externalReference` stays nullable. Do not declare `nullable=false` before data and rollout enforce the invariant.

The `nullable` annotation is mapping/DDL metadata; schema migrations perform the actual database change when using Flyway/Liquibase.

## 12. New code must be compatible with old data

While historical rows are not yet backfilled, read code needs a policy:

~~~java
public String referenceForDisplay(Order order) {
    if (order.getExternalReference() != null) {
        return order.getExternalReference();
    }
    return legacyReferenceFrom(order.getSourceCode());
}
~~~

This applies only if `source_code` can genuinely represent the reference per the domain. If they are not equivalent, never invent a bogus fallback.

Extract mapping logic into a domain service so APIs, workers, and reports share one rule. Do not duplicate fallback logic across multiple locations.

## 13. Dual-write during rolling deployments

If App v1 reads only `source_code`, App v2 must keep updating `source_code` while v1 is still running.

~~~java
@Transactional
public void assignReference(Order order, String reference) {
    order.setExternalReference(reference);
    order.setSourceCode(reference); // Only when both fields share equivalent semantics.
}
~~~

Dual-writes need an owner and a sunset plan. If the two fields have different semantics, never copy blindly; use an explicit transformation.

Other write paths must also be updated:

- API requests.
- Message consumers.
- Scheduled jobs.
- Import pipelines.
- Admin tools.
- Native SQL writers.

If a writer updates only the old column after backfill, the new column can become stale. A database trigger, dual-write across all writers, or a controlled sync mechanism may be required.

## 14. Dual-read and feature flags

During rollout, you can deploy:

~~~java
public String resolveReference(Order order) {
    if (featureFlags.useExternalReference()) {
        return order.getExternalReference();
    }
    return order.getSourceCode();
}
~~~

A feature flag allows switching the read path after backfill and validation finish.

Conditions before flipping the flag:

- Backfill is complete.
- No unexpected `NULL`s remain.
- Duplicate checks pass.
- New writes dual-write accurately.
- Monitoring shows no mismatches.
- A rollback path is prepared.

Never flip the feature flag solely because the migration SQL succeeded.

## 15. Backfilling historical data is a separate job

Once the column exists, populate existing rows. If `source_code` is the valid source:

~~~sql
UPDATE orders
SET external_reference = source_code
WHERE external_reference IS NULL
  AND source_code IS NOT NULL;
~~~

For small tables, this single statement may work. For large tables, a full-table `UPDATE` can cause lock contention, large WAL/transaction logs, replication lag, and vacuum pressure.

Measure volume and DB behavior before choosing a single monolithic `UPDATE`.

## 16. Backfilling in chunks

A general pattern:

1. Select a batch of IDs where `external_reference IS NULL`.
2. Update that batch.
3. Commit the transaction.
4. Save a checkpoint or advance the cursor.
5. Repeat until no rows remain.
6. Run reconciliation queries to verify.

Pseudocode:

~~~java
while (true) {
    List<Long> ids = repository.findNextUnprocessedIds(lastId, 500);

    if (ids.isEmpty()) {
        break;
    }

    transactionTemplate.executeWithoutResult(status -> {
        repository.backfillChunk(ids);
    });

    lastId = ids.get(ids.size() - 1);
    checkpointStore.save(lastId);
}
~~~

Methods must be scoped properly by tenant/range, with stable ordering and clear transaction boundaries. With multiple workers, use claiming/locking to prevent processing the same chunk twice.

## 17. Keyset cursors for backfills

Large offset pagination incurs high row-skipping costs and shifts page boundaries as data changes.

Use keyset pagination:

~~~sql
SELECT id
FROM orders
WHERE id > :last_id
  AND external_reference IS NULL
ORDER BY id
LIMIT 500;
~~~

After each chunk succeeds, update `last_id` to the last committed ID.

Decide how to handle newly created rows while the job runs. You can:

- Record a high-water mark at startup.
- Ensure new writers always populate the new column.
- Run a final reconciliation pass.
- Use a queue/change capture if the source mutates continuously.

Save checkpoints after chunks commit to avoid skipping un-updated rows.

## 18. Backfill idempotency

Backfills should be safe to rerun:

~~~sql
UPDATE orders
SET external_reference = source_code
WHERE id = :id
  AND external_reference IS NULL;
~~~

The `IS NULL` predicate prevents overwriting values already set by App v2.

If transformations are complex, determine:

- Is it deterministic?
- Does running twice produce identical output?
- Could it overwrite newer data?
- Should transformation source/version be recorded?
- Can it resume from a checkpoint?

A migration/job can fail mid-run; idempotency makes restarting safe without corrupting completed rows.

## 19. Race conditions between backfill and live writes

Suppose the backfill reads `source_code = A` while the application updates the reference to `B`. If the backfill then writes `A` into `external_reference`, it can overwrite newer data.

Mitigations:

- Update only when the target is still `NULL`.
- Dual-write concurrently in the new app.
- Use version/timestamp predicates.
- Lock rows while processing chunks if suitable.
- Use triggers or change capture if continuous synchronization is needed.
- Reconcile after backfill.

Never hold a single transaction locking the entire table just to avoid races on a large table serving production traffic.

## 20. Do not fabricate dummy values to fill NULLs

If `source_code` is insufficient to derive `external_reference`, never do:

~~~sql
UPDATE orders
SET external_reference = 'UNKNOWN'
WHERE external_reference IS NULL;
~~~

A dummy placeholder can:

- Violate uniqueness.
- Cause confusion during reconciliation.
- Trick downstream systems into treating records as synced.
- Mask missing source data.
- Destroy recoverability of business meaning.

Instead, report rows that cannot be backfilled and apply a domain policy: keep nullable, send to manual remediation, reject/close records, or generate references via a domain-approved algorithm.

## 21. Checking completeness and duplicates

After backfill:

~~~sql
SELECT COUNT(*) AS missing_count
FROM orders
WHERE external_reference IS NULL;
~~~

Duplicates per tenant:

~~~sql
SELECT tenant_id, external_reference, COUNT(*) AS occurrences
FROM orders
WHERE external_reference IS NOT NULL
GROUP BY tenant_id, external_reference
HAVING COUNT(*) > 1;
~~~

Check mismatches during dual-write:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE external_reference IS DISTINCT FROM source_code;
~~~

`IS DISTINCT FROM` is PostgreSQL syntax; other DBs require equivalent NULL-safe comparisons.

These queries serve as validation evidence. On large tables, aggregate scans can be resource-heavy; plan reads, indexes, and load impact.

## 22. Adding indexes and unique constraints

If lookups commonly use:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = :tenant
  AND external_reference = :reference;
~~~

consider an index:

~~~sql
CREATE INDEX ix_orders_tenant_external_reference
ON orders(tenant_id, external_reference);
~~~

If uniqueness is required:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT uq_orders_tenant_external_reference
UNIQUE (tenant_id, external_reference);
~~~

Before adding a unique constraint, check for duplicates and verify how your DBMS handles `NULL`s. Many DBs permit multiple `NULL`s in unique constraints; behavior varies by DBMS/index type.

Building indexes on large tables can block writes or create heavy load. In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces blocking yet has constraints, including not running inside normal transaction blocks; configure your migration tool for non-transactional migrations per its version documentation.

## 23. Adding NOT NULL after backfill

Only after all writers populate the field and historical rows are complete:

~~~sql
ALTER TABLE orders
ALTER COLUMN external_reference SET NOT NULL;
~~~

Before running:

- `missing_count` must be 0.
- New writes already populate the field.
- No remaining app version omits the field.
- Backfill reconciliation passes have finished.
- Lock/validation impact has been evaluated.
- Rollback/roll-forward plans are ready.

In PostgreSQL, you can add a `CHECK` constraint with `NOT VALID`, run `VALIDATE CONSTRAINT`, and then switch to `NOT NULL` following version-appropriate steps to shorten lock times in some scenarios. This is DB-specific; do not apply that syntax to other DBs.

## 24. Using a CHECK constraint to validate first

PostgreSQL example:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT ck_orders_external_reference_present
CHECK (external_reference IS NOT NULL) NOT VALID;
~~~

Then:

~~~sql
ALTER TABLE orders
VALIDATE CONSTRAINT ck_orders_external_reference_present;
~~~

`NOT VALID` adds the constraint without scanning all historical rows at creation time, while enforcing it for new/modified rows per PostgreSQL semantics. Once validated, it can assist the `SET NOT NULL` step depending on version/plan.

Read PostgreSQL docs for your exact version and test locking. Do not treat `CHECK NOT VALID` as a way to skip data backfill.

## 25. Renaming or dropping columns requires expand–contract

A direct rename:

~~~sql
ALTER TABLE orders
RENAME COLUMN source_code TO external_reference;
~~~

immediately breaks App v1 while it still accesses `source_code`.

Instead:

1. Add the new column.
2. Deploy code reading/writing both compatibly.
3. Backfill the new column.
4. Switch the read path.
5. Stop writing the old column.
6. Wait until all old consumers stop.
7. Drop the old column in a separate migration.

Keep migrations small and focused so each stage can be deployed and verified independently.

## 26. Flyway versioned migrations

Common layout:

~~~text
src/main/resources/db/migration/
    V101__create_orders.sql
    V102__add_external_reference.sql
    V103__create_external_reference_index.sql
    V104__enforce_external_reference_not_null.sql
    V105__drop_legacy_source_code.sql
~~~

Flyway manages migration versions and records execution history in its schema history table. Names/versions must increment per project rules.

A versioned migration already applied to a shared environment should be treated as immutable. If a mistake is found, create a new migration to correct state; never edit applied files expecting checksums to align everywhere.

## 27. Flyway migration example

`V102__add_external_reference.sql`:

~~~sql
ALTER TABLE orders
    ADD COLUMN external_reference VARCHAR(64);
~~~

`V103__add_external_reference_index.sql` can create the index after evaluating data/lookup needs:

~~~sql
CREATE INDEX ix_orders_tenant_external_reference
ON orders(tenant_id, external_reference);
~~~

You do not always need to create an index immediately upon adding the column if queries do not use it yet. Indexes add write cost and storage; choose based on query workloads.

For PostgreSQL online index creation, isolate it in its own migration and configure non-transactional execution per Flyway version conventions. Never place `CREATE INDEX CONCURRENTLY` inside an ordinary transactional migration.

## 28. Liquibase changelogs

Liquibase defines changesets in XML/YAML/JSON/formatted SQL changelogs.

Conceptual YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 102-add-external-reference
      author: platform
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: external_reference
                  type: varchar(64)
                  constraints:
                    nullable: true
~~~

A changeset has an identity and checksum. Once applied in shared environments, avoid modifying applied contents; create a new changeset for corrections.

Liquibase preconditions can verify database state before running a changeset, though avoid turning migrations into ambiguous scripts that silently skip mandatory changes.

## 29. Migration ordering and ownership

Migrations should have:

- Unique version/ID.
- Descriptive name.
- Clear purpose.
- Scoped DDL/DML.
- Owner/reviewer.
- Test evidence.
- Operational notes if locks/backfills are large.

Avoid two branches creating the same migration version/ID. When merging, deliberately resolve migration order and check schema history in every environment.

Do not run manual migrations outside the tool leaving migration history out of sync; if manual intervention occurred, reconcile using the tool's official procedure.

## 30. Running migrations at startup vs deployment pipeline

Two common approaches:

**Running migrations on application startup:**

- Simple to configure.
- App refuses to boot if migration fails.
- Multiple instances may race to migrate, requiring tool locking.
- Can prolong startup.
- Heavy DDL impacts rollout availability.

**Running migrations as a separate deployment job:**

- Timing and ownership are explicitly controlled.
- Can run prior to rolling deployment.
- Separate logs and permissions.
- Easier coordination of backups, lock monitoring, and approvals.
- Pipeline must ensure migrations succeed before deploying code requiring the new schema.

Choose according to platform. For large/risky production migrations, a dedicated job usually offers better operational control. Wherever it runs, there must be a single trusted schema management mechanism.

## 31. DDL transaction behavior differs across DBs

Some DBs support transactional DDL for many operations; others have implicit commits or transaction limits. A failed migration can:

- Roll back all DDL.
- Leave partial objects behind.
- Leave invalid indexes behind.
- Hold locks until rollback/connection close.
- Leave migration history without a success record while schema partially changed.

Before relying on rollback, check DBMS and migration tool docs. For non-transactional operations, prepare recovery instructions and ways to detect partial state.

## 32. Hibernate schema validation

In Spring Boot:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

`validate` instructs Hibernate to verify a subset of mapping/schema compatibility at startup instead of altering the schema.

It helps catch:

- Missing tables/columns.
- Certain type mismatches.
- Mappings diverging from the schema.

However, it does not replace migration tests, prove data backfill correctness, check all indexes/constraints/triggers, or guarantee rolling compatibility with old app versions.

Use validation as a supplemental check after migrations.

## 33. Annotations do not replace migrations

Entity:

~~~java
@Column(
    name = "external_reference",
    length = 64,
    nullable = false
)
private String externalReference;
~~~

Annotations describe desired mappings. If the production database lacks the column or still has NULL rows, the application can fail at boot/insert/load.

Rollout order should be:

1. Migration adding nullable column.
2. Deploy compatible code.
3. Backfill.
4. Validate.
5. Enforce `NOT NULL`.
6. Deploy stricter mapping/validation if needed.

Never ship `nullable=false` in v2 code before schema and data actually satisfy the invariant.

## 34. Compatibility between Hibernate schema and migration DDL

Verify:

- Column SQL types and lengths.
- Numeric precision/scale.
- Timestamp precision/timezone semantics.
- Nullability/defaults.
- Identity/sequence strategies.
- Enum representation.
- Naming strategies.
- Foreign key/unique constraints.
- Indexes required by queries.
- Schema/catalog names.

Hibernate dialects can map Java types to different SQL types across DBMSs. Migration DDL should reflect a reviewed schema contract, not just copied output from another local database.

## 35. Application v1 and v2 running together during rolling deploy

Scenario:

~~~text
T0: v1 instances, old schema
T1: migration adds nullable column
T2: v1 instances keep running on expanded schema
T3: deploy v2 instances; v1 and v2 both serve traffic
T4: v2 dual-writes old + new fields
T5: backfill historical rows
T6: switch reads to new field
T7: scale down/remove all v1
T8: contract schema and drop old field
~~~

Key point: during T3–T6, both versions can write to the same table. Dual-writes and fallbacks must cover all write paths.

Never run the contract migration before T7.

## 36. v2 code compatible with the expanded schema

Initially, mappings can hold both fields:

~~~java
@Column(name = "source_code")
private String sourceCode;

@Column(name = "external_reference")
private String externalReference;
~~~

Service:

~~~java
@Transactional
public void updateReference(Order order, String value) {
    order.setExternalReference(value);
    order.setSourceCode(value); // Only if semantics are equivalent.
}
~~~

If `source_code` has a different format, build an explicit mapper. Never force two fields to be identical when their business meanings differ.

## 37. Determining when to switch the read path

A feature flag can control the read source:

~~~java
String getReference(Order order) {
    if (flags.useExternalReference()) {
        return order.getExternalReference();
    }
    return order.getSourceCode();
}
~~~

Before enabling:

- Backfill coverage meets requirements.
- Mismatch count is 0 or has an accepted exception list.
- New writes populate both.
- No old workers remain writing only `source_code` without synchronization.
- Metrics/alerts report no new NULLs or duplicates.

Rolling out the flag by tenant/cohort can reduce blast radius, provided semantics stay consistent when multiple consumers read the same order.

## 38. When to stop dual-writing?

Only stop writing the old column when:

- No v1 application instances remain.
- No legacy scheduled jobs/consumers remain.
- External integrations no longer read the old column.
- Backfill is finished and reconciliation passed.
- Rolling back to v1 is no longer a valid deployment option, or another compatibility plan exists.
- Observability confirms zero traffic to the old column over a sufficient window.

If application rollback remains possible, keep the old column and dual-writes longer. Contracting is not easily reversible once legacy data is gone.

## 39. Testing migrations from an empty database

An integration test must prove:

1. Create an empty database.
2. Run all migrations in sequence.
3. Boot the application context.
4. Hibernate schema validation passes.
5. Insert entities with the new mapping.
6. Query back via repository/entity manager.
7. Verify required constraints/indexes.

This catches new migrations failing to build the final schema from scratch.

However, it does not catch upgrade errors on an old database containing existing data. Add upgrade tests as well.

## 40. Testing upgrades from an earlier schema version

Create a database at state V101 with representative data:

~~~sql
INSERT INTO orders(id, tenant_id, source_code, status, created_at)
VALUES
    (1, 'tenant-a', 'EXT-001', 'NEW', CURRENT_TIMESTAMP),
    (2, 'tenant-a', NULL, 'NEW', CURRENT_TIMESTAMP),
    (3, 'tenant-b', 'EXT-003', 'PAID', CURRENT_TIMESTAMP);
~~~

Then:

- Run V102 add column.
- Run the backfill process.
- Run validation.
- Run V103/V104 constraints once conditions hold.
- Boot app v2.
- Assert historical rows have expected references or appear in the exception report per policy.

Tests must include representative legacy edge cases, not just one clean row.

## 41. Testing the old application on the expanded schema

This is a critical compatibility test for rolling deployments:

1. Build the old schema.
2. Run the expand migration.
3. Run v1 code (or contract tests representing v1's SQL).
4. Execute old write paths (INSERT/UPDATE).
5. Confirm nothing fails due to the new column.
6. Confirm default/null semantics behave properly.
7. Confirm v2 can read rows just written by v1 per fallback/backfill policy.

If two application versions cannot run in the same test suite, at least build SQL contract compatibility tests and keep v1 artifacts/containers for deployment testing.

## 42. Testing the new application on the expanded schema

App v2 must boot and operate before contraction:

- Entity mapping has nullable field.
- Repository queries do not prematurely assume `NOT NULL`.
- Fallback logic handles historical `NULL`s.
- Dual-write works.
- API responses handle un-backfilled records.
- Background jobs do not drop rows.

This is the schema version v2 encounters during most of the rollout, so test it explicitly.

## 43. Testing old/new writer concurrency

Create two actors:

- Writer v1 writes only `source_code`.
- Writer v2 writes both `source_code` and `external_reference`.

Use synchronization barriers to create interleaving, then verify:

- No new reference is overwritten by an old backfill.
- No row becomes inconsistent.
- Unique constraints do not race.
- Transaction rollbacks do not leave half a dual-write.
- Reconciliation queries catch mismatches.

If writers cannot dual-write simultaneously (e.g., an external service that cannot be modified), use triggers/change capture or a compatibility adapter at the database/integration boundary.

## 44. Testing backfill idempotency and restarts

Test simulation:

1. Backfill chunk 1 commits.
2. Chunk 2 fails partway through.
3. Job restarts from checkpoint.
4. Chunk 1 is not overwritten or duplicated.
5. Chunk 2 completes.
6. Run the job once more.
7. Outcomes remain unchanged.

Assert both checkpoints and row values. If checkpoints live in the same database, store them in the chunk transaction so data and progress commit atomically; if in separate storage, design an explicit consistency protocol.

## 45. Testing constraint migrations

Before adding `NOT NULL`/`UNIQUE`:

- Seed `NULL` rows.
- Seed duplicate values.
- Run validation queries.
- Confirm the migration refuses to contract while data is invalid.
- Fix/backfill data.
- Re-run validation.
- Apply constraint migration.
- Attempt `INSERT` with `NULL`/duplicate afterward and confirm the DB rejects it.

Migrations should fail loudly when preconditions are unmet rather than silently deleting or overwriting data.

## 46. Testing Hibernate validate at each stage

Run schema validation at each milestone:

| Milestone | Entity mapping compatibility |
|---|---|
| Schema expanded | Nullable field mapping |
| Backfill | Mapping reads both NULL and non-NULL |
| Constraints enforced | New mapping can declare required |
| Contracted | Mapping drops old column |

If v1 and v2 have differing mappings, test both against the expanded schema. Do not expect v1 mappings to pass once the old column is dropped.

## 47. Testing migration rollback and roll-forward

Migration rollbacks are not always safe.

When adding a nullable column, a rollback might drop the column if no critical data exists yet. Once v2 has written external references, dropping the column loses new data.

Before rolling back:

- Check whether new data has been written.
- Is a backup/restore strategy available?
- Can the new column stay while rolling back application code?
- Must data be copied back to the old column first?
- Does the rolled-back app version understand the new values?

In many systems, a **roll-forward migration** fixing mistakes with a new migration is safer than trying to reverse executed DDL.

## 48. Rolling back the application vs rolling back the schema

If v2 has a bug:

- You can roll the binary back to v1 while keeping the expanded schema.
- This is usually safer if the schema remains compatible with v1.
- No need to drop the new column immediately.
- Dual-writes/fallbacks can resume/continue.
- Fix the code and redeploy.

That is a major benefit of expand–contract: rolling back application code does not force a schema rollback.

Once the contract migration runs, v1 can no longer run. Therefore contraction is usually delayed past a release/observation window.

## 49. Migration failures and partial schema state

If a migration fails:

1. Inspect tool history and database state.
2. Determine whether DDL rolled back completely or partially.
3. Check for locks/invalid indexes/constraints.
4. Do not blindly re-run the migration file.
5. Use the tool's official repair/recovery mechanism when needed.
6. Write a corrective migration or perform documented manual recovery.
7. Re-run tests on a snapshot matching the failed state.

Never delete schema history rows or edit checksums manually without understanding the database's actual state. Doing so can make the tool believe the schema is at a different version than reality.

## 50. DDL and lock impact

A small migration file can have a major impact on production tables:

- `ALTER TABLE` may require metadata or table locks.
- Index creation may scan the whole table.
- Type conversions may rewrite the table.
- Adding constraints may scan all rows.
- Backfill updates generate WAL/undo and replication lag.
- Long-running transactions can block DDL lock acquisition.

Before running:

- Check row count/table size.
- Check DB version and DDL behavior.
- Configure lock timeouts/statement timeouts.
- Monitor replica lag.
- Schedule a maintenance window if needed.
- Dry-run on a production-sized dataset.
- Prepare abort/recovery steps.

## 51. Observable backfills

Log per chunk:

~~~text
job=external-reference-backfill
chunk=120
selected=500
updated=497
skipped=3
last_id=60500
duration_ms=820
committed=true
~~~

Metrics to track:

- Rows scanned/updated/skipped.
- Remaining missing count.
- Duplicate count.
- Chunk duration.
- Retry/failure count.
- DB CPU/IO.
- Lock waits.
- WAL/replication lag.
- Connection pool usage.

Do not put high-cardinality `last_id` or tenant IDs in metric labels. Put details in structured logs or checkpoint tables.

## 52. Data reconciliation before contraction

A reconciliation procedure:

1. Count total rows in scope.
2. Count NULL target values.
3. Count duplicates within the unique scope.
4. Compare targets against source transformations.
5. Spot-check sample records across tenants/times/statuses.
6. Confirm post-backfill writers continue dual-writing.
7. Re-run reconciliation after a live traffic window.
8. Record results and owner sign-off per organizational process.

Never rely solely on a "job completed" log. A job can finish while skipping rows lacking source data.

## 53. Migrations and tenant scope

For multi-tenant tables, backfills and validations must preserve tenant boundaries:

~~~sql
UPDATE orders
SET external_reference = source_code
WHERE tenant_id = :tenant
  AND external_reference IS NULL
  AND source_code IS NOT NULL;
~~~

If the migration runs table-wide, ensure transformations never mix data across tenants and unique constraints use the right `(tenant_id, external_reference)` scope.

If each tenant uses a separate schema/database, migrations must run across all tenant schemas/databases with clear tracking and failure handling.

## 54. Index strategy during rollout

Do not create an index solely because a column was added. Inspect query workloads:

~~~sql
SELECT id, status
FROM orders
WHERE tenant_id = ?
  AND external_reference = ?;
~~~

An index `(tenant_id, external_reference)` may fit if queries filter by tenant and reference.

Evaluate:

- Selectivity/cardinality.
- Column order.
- Query predicates.
- Sorting requirements.
- Write amplification.
- Index size.
- Whether existing indexes already have a matching prefix.
- Explain plans before and after.

An index does not replace a unique constraint if uniqueness is required; a non-unique index only optimizes lookups.

## 55. Data type and precision migrations

Changing a numeric column:

~~~sql
ALTER TABLE invoice
ALTER COLUMN amount TYPE NUMERIC(19, 4);
~~~

can trigger rounding, rejections, or table rewrites depending on DBMS/type conversion. Before running:

- Profile current values.
- Find values exceeding target range/scale.
- Decide rounding rules.
- Test boundary cases on a production-like DB.
- Back up/record rejected rows.
- Verify application types (`BigDecimal`) and validation.
- Check dependent indexes/views/functions.

Never use `CAST` to silently lose precision unless the business explicitly approves it.

## 56. Migrating enum representations

Switching an enum from ordinal to string is a real data migration.

Example legacy values:

~~~text
0 -> NEW
1 -> PAID
2 -> SHIPPED
~~~

The migration must map ordinals explicitly according to the old enum order:

~~~sql
UPDATE orders
SET status_text = CASE status_ordinal
    WHEN 0 THEN 'NEW'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'SHIPPED'
    ELSE NULL
END;
~~~

Before switching the application mapping:

- Identify out-of-range values.
- Report/abort on unknown ordinals.
- Deploy code that can read the new representation.
- Backfill.
- Validate no NULLs/unknowns.
- Enforce constraints.
- Switch reads/writes.
- Drop the old column in the contract phase.

Never use the new code's enum ordinal order to interpret old stored data after constants were reordered.

## 57. Migrating column or type renames with dual schemas

If renaming `customer_name` to `display_name`, never rename directly while old apps still run.

Pattern:

1. Add nullable `display_name`.
2. Deploy code dual-writing `customer_name` + `display_name`.
3. Backfill `display_name = customer_name`.
4. Verify parity.
5. Switch read paths.
6. Stop writing `customer_name`.
7. Wait until old apps/readers are gone.
8. Drop `customer_name`.

If the two fields have different semantics, apply transformations/validation rather than copying blindly.

## 58. CI pipeline for migrations and compatibility

A pipeline might include:

~~~text
Compile / unit tests
        |
        v
Start production-like database container
        |
        v
Apply all migrations from empty DB
        |
        v
Run schema validation + repository tests
        |
        v
Restore/seed previous schema + legacy data
        |
        v
Upgrade to current schema
        |
        v
Run backfill + compatibility tests
        |
        v
Run old/new application compatibility suite
        |
        v
Run constraint/rollback tests
        |
        v
Build deployment artifact
~~~

Not every pipeline needs to run a full production-scale backfill. Use representative fixtures in CI and a dedicated performance/load test for large scale.

## 59. Testcontainers and migration integration tests

Example structure:

~~~java
@Testcontainers
@SpringBootTest
class OrderSchemaMigrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Configure datasource to container.
    // Apply Flyway/Liquibase migrations.
    // Verify schema and exercise repositories.
}
~~~

Datasource wiring can use `@DynamicPropertySource` or `@ServiceConnection` depending on Spring Boot/Testcontainers versions.

Test against the production-like engine/version to confirm DDL, constraints, timestamp/numeric behavior, indexes, and SQL syntax. H2 helps for fast feedback, yet never replaces dialect-specific migration tests.

## 60. Testing from an old schema with data

An upgrade test should seed the old schema version **before** running new migrations. If you only initialize from scratch using all migrations, you never test transforming legacy data.

Structure:

~~~text
Create database
  -> Apply migrations through V101
  -> Insert legacy fixtures
  -> Run V102 expand
  -> Run backfill job
  -> Validate data
  -> Run V103 constraints
  -> Start application v2
  -> Assert rows and queries
~~~

If your migration tool automatically executes all latest migrations by default, configure a dedicated test harness stopping at the prior version or seeding the earlier schema state.

## 61. Testing compatibility across multiple application versions

Maintain two test artifacts:

- `app-v1` built from the previous release.
- `app-v2` from the current branch.

Test matrix:

| Schema | App v1 | App v2 |
|---|---|---|
| Old | Expected pass | May fail before expand |
| Expanded | Must pass | Must pass |
| Contracted | No longer supported | Must pass |

This is an integration/deployment compatibility test. If CI cannot run the v1 binary directly, test SQL contracts and keep manual/automated smoke checks in pre-production.

## 62. Testing migration rollback and roll-forward

Separate two questions:

- Can the migration be rolled back without data loss?
- Can the application binary be rolled back while keeping the new schema?

With an expand migration, you can normally roll the app back to v1 without reverting the schema. After a contract migration, v1 is no longer compatible.

Prefer corrective/roll-forward migrations once critical new data exists in the schema. Rollback DDL scripts are only safe when proven not to discard needed data and when the DBMS handles transactional DDL as expected.

## 63. Schema change deployment runbook

**Pre-deployment**

- Review domain semantics and compatibility matrix.
- Create backup/restore point per policy.
- Test migrations on a production-like dataset.
- Measure DDL lock/statement durations.
- Prepare dashboards and abort criteria.
- Assign migration owner/on-call.

**Expand**

- Run migration adding nullable column/appropriate indexes.
- Confirm schema history.
- Confirm App v1 continues operating.
- Deploy v2 with fallback/dual-write.
- Monitor write paths and error rates.

**Migrate**

- Run chunked backfill.
- Monitor progress/lag/locks.
- Reconcile NULL, duplicate, and mismatch counts.
- Re-run passes if necessary.
- Enable read feature flag by cohort once data is ready.

**Contract**

- Confirm no v1/legacy consumers remain.
- Stop dual-writes.
- Enforce constraints.
- Deploy code dropping legacy mappings.
- Drop the legacy column in a separate migration.
- Monitor SQL/ORM errors after contraction.

## 64. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding `NOT NULL` immediately at expand | Old app `INSERT`s fail | Add nullable, backfill, enforce later |
| Using Hibernate `ddl-auto=update` in production | Unreviewed/unreplayable schema changes | Flyway/Liquibase |
| Renaming/dropping columns directly | Rolling instances break | Expand–migrate–contract |
| Backfilling whole table in one giant transaction | Lock/WAL/replication pressure | Chunked backfill |
| Checkpointing before commit | Restarts skip uncommitted rows | Checkpoint post-commit or in the same transaction |
| Backfill overwriting live writes | Data regression | Conditional updates/dual-write/reconciliation |
| Filling NULLs with placeholders | Wrong business meaning/duplicates | Explicit remediation policy |
| Creating unique constraints before cleanup | Migration fails | Detect/resolve duplicates first |
| Creating regular indexes on huge tables unassessed | Blocking/IO load | Online/concurrent strategy per DB |
| Editing applied migrations | Checksum/history mismatch | Create a new migration |
| Testing only from an empty DB | Misses upgrade/data migration bugs | Test from earlier version with fixtures |
| Testing only the new app | Old app may fail during rollout | Compatibility matrix |
| Contracting before v1 drains | Old app fails | Wait until all legacy consumers stop |
| Assuming DDL always rolls back cleanly | Partial schema state | Check DBMS/tool semantics |
| Treating `validate` as sufficient | Does not check data correctness | Migration + data + integration tests |

## 65. Migration review checklist

**Design**

- [ ] Is the new business invariant stated?
- [ ] Is the backfill data source identified?
- [ ] Is there an app/schema compatibility matrix?
- [ ] Are all readers/writers inventoried?
- [ ] Is rollback/roll-forward decided?

**Migration**

- [ ] Unique version/ID and descriptive name?
- [ ] DDL compatible with production DB/version?
- [ ] Lock/rewrite/index-build impact assessed?
- [ ] Preconditions/validations present?
- [ ] Applied migrations remain untouched?
- [ ] Transactional/non-transactional behavior explicit?

**Data**

- [ ] Backfill is idempotent?
- [ ] Chunking/checkpointing implemented?
- [ ] Races with live writes handled?
- [ ] NULLs/duplicates/mismatches reconciled?
- [ ] No arbitrary business placeholders invented?
- [ ] Tenant scope preserved?

**Application**

- [ ] Mappings match expanded schema?
- [ ] Old app runs on expanded schema?
- [ ] Dual-write/read fallback tested?
- [ ] Feature flags have guard conditions?
- [ ] Contraction waits until legacy consumers stop?

**Tests/operations**

- [ ] Empty database migration test?
- [ ] Upgrade test from old schema with data?
- [ ] Testcontainers uses production-like DB?
- [ ] Hibernate schema validation?
- [ ] App v1/v2 compatibility tests?
- [ ] Backfill restart/idempotency tests?
- [ ] DDL/backfill observability and abort criteria?

## 66. Practice exercises

1. Create an `orders` table with `source_code`; add `external_reference` via a nullable migration.
2. Write entity mappings for both columns and run Hibernate schema validation.
3. Have App v1 insert a row after the expand migration; confirm no failures.
4. Implement v2 dual-write path and test atomic updates of both fields.
5. Backfill historical rows using keyset chunks, checkpointing after commit.
6. Create a race test between backfill and live writer; prove newer references are never overwritten.
7. Write reconciliation queries for missing/duplicate/mismatch values.
8. Add index `(tenant_id, external_reference)` and compare EXPLAIN before/after.
9. Enforce `NOT NULL` and `UNIQUE` after backfill; verify invalid inserts are rejected by the DB.
10. Use Testcontainers to run migrations from an empty database.
11. Seed a V101 schema fixture with legacy data and upgrade to latest.
12. Run App v1 and v2 on the expanded schema to test rolling compatibility.
13. Simulate a migration failing mid-DDL and document the recovery procedure.
14. Practice rolling back the v2 binary to v1 while retaining the expanded schema.
15. Write a contract migration dropping `source_code` only after legacy consumers drain.
16. Measure backfill throughput/replication lag across different chunk sizes.
17. Migrate enum ordinals to strings using a migration with explicit mapping.
18. Create a CI job verifying migration history/checksums and Hibernate `validate`.

## 67. Decision diagram

~~~mermaid
flowchart TD
    A["Schema/data change needed"] --> B["Identify invariants + consumers"]
    B --> C{"Rolling deployment?"}
    C -- "Yes" --> D["Expand: add nullable/compatible structure"]
    C -- "No" --> E["Still use versioned migrations and tests"]
    D --> F["Deploy compatible read/write code"]
    E --> F
    F --> G["Backfill in chunks + checkpoints"]
    G --> H["Reconcile NULLs/duplicates/mismatches"]
    H --> I{"Data and writers ready?"}
    I -- "No" --> G
    I -- "Yes" --> J["Switch read path / enforce constraints"]
    J --> K{"Legacy app/consumers still exist?"}
    K -- "Yes" --> L["Keep old schema + dual-write"]
    L --> K
    K -- "No" --> M["Contract: drop old structures"]
    M --> N["Monitor and close migration"]
~~~

## 68. References

- [Flyway Documentation](https://documentation.red-gate.com/flyway) — versioned migrations, schema history, validation, and recovery.
- [Liquibase Documentation](https://docs.liquibase.com/) — changelogs, changesets, preconditions, and deployment.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — schema tooling, mappings, validation, and SQL generation.
- [Spring Boot Database Initialization](https://docs.spring.io/spring-boot/how-to/data-initialization.html) — schema/data initialization and migration tool integration.
- [Testcontainers for Java](https://java.testcontainers.org/) — database containers for integration tests.
- [PostgreSQL ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html) — column changes, constraints, and locking notes.
- [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html) — index creation, concurrent mode, and transaction restrictions.
- [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — lock modes and contention.

Documentation labeled `current` may describe versions newer than production. In particular, DDL locks, transactional behavior, concurrent index creation, and migration tool settings must be verified against your exact DBMS/tool versions.

## 69. Summary

**A safe production schema change is a sequence of compatible rollouts, not a single ALTER TABLE statement.**

- Use **versioned migrations** as the source of truth; Hibernate `validate` helps catch mapping/schema mismatches.
- Start with a compatible **expand** step: add nullable columns/structures while old code keeps running.
- Deploy applications with **fallback/dual-write** while multiple versions operate concurrently.
- Run **chunked backfills**, idempotent, checkpointed, and race-safe against live writes.
- Reconcile NULLs, duplicates, and mismatches before enforcing `NOT NULL`/`UNIQUE`/`FK`.
- Assess DDL locks, index builds, transaction behavior, WAL, and replication lag on a production-like database.
- Test from an empty database **and** upgrade from an old schema with data; test both old and new apps on the expanded schema.
- Only **contract** after all legacy readers/writers stop and rollback strategies no longer depend on old structures.
- Prefer roll-forward when rolling back DDL risks data loss.

For the `external_reference` example, the safe path is **add nullable column → deploy compatible code → dual-write → backfill → reconcile → switch reads → enforce constraints → stop old writers → drop old column**. When every step has migrations, compatibility tests, and explicit evidence, database changes can progress safely in stages without halting the entire system.
