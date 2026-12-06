# Testing Compatibility When Multiple Application Versions Run Concurrently

In systems using JPA and a relational database, application updates usually do not happen instantaneously. During a rolling update, canary release, or blue-green deployment, **old and new versions may simultaneously read from and write to the same schema and the same dataset**. This is an error-prone phase because each version may assume different table structures, value meanings, and update rules.

This lesson explains how to define compatibility contracts, design phased migrations, and test read/write paths when multiple versions coexist. The focus is on the relationship between **application, JPA entity mapping, SQL, transactions, and actual data** during operations and migration.

## 1. Understanding the Concurrent Multi-Version Problem

Suppose an ordering system has two versions:

- **V1**: 10 instances currently serving customers, using the existing entities and schema.
- **V2**: canary deployment on 2 instances, adding new fields, changing queries, and modifying update logic.
- **Shared database**: all instances connect to the same database.
- **Background workers**: consumers, scheduled jobs, or batches may still run V1 even if the HTTP service has upgraded to V2.

During the transition window, a request may go through V2 on a record created by V1; conversely, V1 may read data just written by V2. Asynchronous events emitted by V2 may also be processed by V1. Therefore, testing V2 only against the new schema and new dataset is insufficient.

~~~text
                 Load balancer
                       |
            +----------+----------+
            |                     |
        App V1 x 10            App V2 x 2
        (old JPA)              (new JPA)
            |                     |
            +----------+----------+
                       |
                  Shared DB
                 schema S1/S2
                       |
             +---------+---------+
             |                   |
         Job V1             Consumer V2
~~~

A similar situation occurs on rollback: application V1 is restarted after V2 has already written data in a new format or state. Hence, distinguish:

1. **Schema compatibility:** SQL statements and entity mappings of each version still work against the post-migration schema.
2. **Data compatibility:** each version understands and handles all values that surviving versions can write.
3. **Behavior compatibility:** concurrent operations do not lose data, violate constraints, or produce contract-breaking outcomes.
4. **Operational compatibility:** migrations, caches, long transactions, background jobs, replication, rollbacks, and feature flags operate properly during the version-overlap window.

A change can be schema-compatible yet **data-incompatible**. For example, adding a new enum value to a string column does not change the table structure, yet V1 using `@Enumerated(EnumType.STRING)` may fail to read the value just written by V2.

## 2. Building an Application-Version and Schema-Version Matrix

Let:

- **A1** be the current application; **A2** be the new application.
- **S1** be the current schema; **S2** be the expanded schema supporting A2.
- **D1/D2** be the data shapes that each version can produce.

A safe path typically requires testing:

| Combination | Test Objective |
| --- | --- |
| A1 + S1 + D1 | Baseline works properly before migration |
| A1 + S2 + D1 | A1 keeps running after schema expansion |
| A2 + S2 + D1 | A2 reads and processes historical data |
| A2 + S2 + D2 | A2 handles data created by itself |
| A1 + S2 + data written by A2 | A1 still reads/writes during the rolling deployment window |
| Concurrent A1 and A2 + S2 | Write contention, transactions, and side effects coexisting |
| Rollback from A2 to A1 + S2 | A1 continues operating with modified schema and data |

This matrix **does not assume A1 must work with all future schemas**. It specifies the exact version pairs committed for support at each deployment stage. Deploy breaking migrations only after confirming no A1 instances or components depending on A1 remain.

For instance, when renaming a column from `customer_name` to `full_name`, while A1 still uses `customer_name`, S2 **must continue keeping `customer_name`**. Even if A2 code compiles and runs with `full_name`, dropping `customer_name` immediately will break A1 reads/writes.

## 3. Three Phases: Expand → Migrate → Contract

The common pattern for zero-downtime schema changes is:

~~~text
S1 / A1
   |
   v
EXPAND: add new schema, preserve legacy read/write capability
   |
   v
MIGRATE: deploy compatible A2, backfill, and switch data usage paths
   |
   v
CONTRACT: confirm no legacy dependencies remain, then drop old columns/constraints
   |
   v
S3 / A3
~~~

### Expand Phase: Additive Changes

Commonly suitable operations:

- Adding **nullable** columns that can remain null for old data.
- Adding new tables not yet used by the old version.
- Adding indexes using low-lock methods appropriate for the running DBMS and version.
- Adding a parallel data representation or column to prepare for replacing an old column.
- Adding compatible configuration and logic without enabling the new behavior yet.

**Avoid** immediately dropping/renaming columns read by A1, changing data types in ways A1 cannot parse, or adding `NOT NULL` without a value suitable for A1's `INSERT` statements.

### Migrate Phase: Shifting Data and Behavior

Once the schema is ready, deploy A2 with compatible read/write logic. Backfill legacy data in batches, monitor progress, and handle records modified during backfill. Once all applications are on A2, switch to logic reading only new data if no old write paths remain.

### Contract Phase: Cleaning Up the Legacy Contract

Only after verifying **no applications, jobs, consumers, migration scripts, reporting queries, or rollback paths need the old column**, stop writing old data and remove unused structures. Contract is typically performed in a subsequent release, not bundled with Expand.

The duration of each phase depends on system scale and rollback requirements. This is a **contract-change process**, not merely three SQL migrations.

## 4. Walkthrough Example: Renaming a Column While V1 and V2 Run Together

Suppose the `orders` table has a `customer_note` column:

~~~sql
-- Initial schema
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_note VARCHAR(500),
    created_at TIMESTAMP NOT NULL
);
~~~

V1 mapping:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private Long id;

    @Column(name = "customer_note", length = 500)
    private String customerNote;

    // other attributes and accessors
}
~~~

The new requirement is to rename it to `delivery_note` and eventually remove `customer_note`. Running:

~~~sql
ALTER TABLE orders RENAME COLUMN customer_note TO delivery_note;
~~~

immediately during the A2 rollout may break A1 because SQL generated by the JPA provider still references `customer_note`. Instead, deploy in phases.

### Step 1. Expand Schema

PostgreSQL example:

~~~sql
ALTER TABLE orders
    ADD COLUMN delivery_note VARCHAR(500);
~~~

Do not alter or drop `customer_note`. The new column allows nulls so A1's `INSERT`s remain valid.

### Step 2. Compatible Version Still Treats Old Column as Source of Truth

A2 can map both columns in one entity:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private Long id;

    @Column(name = "customer_note", length = 500)
    private String customerNote;

    @Column(name = "delivery_note", length = 500)
    private String deliveryNote;

    public String getEffectiveNote() {
        return customerNote;
    }

    public void updateNoteDuringTransition(String value) {
        this.customerNote = value;
        this.deliveryNote = value;
    }

    // other attributes and accessors
}
~~~

During the A1/A2 overlap window, **`customer_note` remains the source of truth**, because A1 can only write to that column. A2 continues reading `customer_note` and updates both columns when performing note-update operations. The snippet assumes A2's note-update path calls `updateNoteDuringTransition`; all other write paths must follow the same rule.

**Common pitfall:** if A2 prioritizes reading `delivery_note` while A1 can still update `customer_note`, A2 will return stale data because `delivery_note` has not been updated. Dual-writing in A2 alone does not synchronize writes coming from A1.

When `customer_note` cannot serve as the source of truth throughout the overlap window, there must be a reliable synchronization mechanism (such as triggers with well-defined semantics and tests, or CDC with event-ordering handling) or an accepted write restriction. Uncontrolled bidirectional synchronization can cause infinite loops or overwrite data.

### Step 3. Backfill Once Source of Truth Is Defined

During the overlap period, `delivery_note` can be backfilled from `customer_note` in batches. However, A1 can still modify `customer_note` after a backfill batch; this result is only a temporary snapshot.

PostgreSQL example illustrating a key-bounded batch:

~~~sql
UPDATE orders
SET delivery_note = customer_note
WHERE id >= :from_id
  AND id < :to_id;
~~~

This is an illustrative SQL statement run via a migration job's bind parameter mechanism. In production, define per-batch commits, rate limiting, lock checks, retries, and safeguards against improperly overwriting newer changes. If data continues changing, run a final synchronization pass after all A1 instances stop writing.

### Step 4. Switch Read Source After V1 Has Stopped

Once confirmed no A1 remains and all write paths use A2 or newer:

1. Prevent legacy write paths from reactivating unexpectedly (old jobs, out-of-window rollbacks, dependent clients).
2. Perform a final sync from `customer_note` to `delivery_note` per defined policy.
3. Inspect both columns' values, anomalous records, and job lag.
4. Enable the version/feature flag that reads `delivery_note`.
5. Monitor errors and discrepancies before dropping the old column.

The new read path can be:

~~~java
public String getEffectiveNote() {
    return deliveryNote;
}
~~~

When switching, avoid leaving an older A2 reading `customer_note` while a newer version has already stopped writing that column, unless a mechanism keeps both columns synchronized until older A2 instances are drained.

### Step 5. Contract

Only after the V1 rollback window expires, all components have switched to reading/writing `delivery_note`, and data is reconciled, run the migration:

~~~sql
ALTER TABLE orders DROP COLUMN customer_note;
~~~

Syntax and locking characteristics depend on the DBMS. This operation breaks binaries still referencing `customer_note`; therefore it must be a separate step with explicit gates.

## 5. Schema Changes That Commonly Break Compatibility

| Change | Risk While V1 Runs | Deployment Approach |
| --- | --- | --- |
| Add nullable column | Usually low impact, except `SELECT *` SQL and specialized mappings | Expand first; check native SQL and mappers |
| Add `NOT NULL` column without default | `INSERT`s from V1 lacking the value will fail | Add nullable, deploy writers, backfill, then tighten constraint |
| Rename/drop column | V1 generates SQL with the old name | Add new column, bridge data, contract later |
| Change column type | Different JDBC values/mappings, data may not convert | Parallel column, convert and reconcile |
| Shrink `VARCHAR` length or precision | Writes rejected or data truncated/invalid | Observe real data; update writers first |
| Add unique constraint | Historical duplicates or old versions keep creating duplicates | Clean data, update all writers, create constraint later |
| Add foreign key | Writes fail if old path creates orphan records | Reconcile and ensure compatible writers |
| Change default rule | V1 omits column, new result may violate old assumptions | Clearly define contract across all writers |
| Rename table or sequence | V1 entity mappings, native queries, generators fail | Maintain both paths during transition |
| Add/alter index | May hold locks long, affecting latency | Choose DBMS-appropriate online method, watch locks |

Important behaviors to note:

- With Hibernate/JPA, **avoid letting `hbm2ddl.auto=update` or `ddl-auto=update` alter schemas automatically** across multiple instances during production deployment. Use a versioned migration tool with a controlled execution step.
- On PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces write locking compared to normal `CREATE INDEX` but has specific execution requirements, such as not running inside a standard transaction block. Configure Flyway/Liquibase or the migration runner appropriately.
- On Oracle, online index creation, column alteration, and constraint validation depend on edition, version, table types, and supported syntax. Do not copy a PostgreSQL script verbatim onto Oracle.
- A DDL migration can acquire locks or trigger recompile/reparse even if the change is schema-compatible. Evaluate execution under high traffic as well.

## 6. JPA Entity Mapping and Provider Compatibility

### Adding Columns and Entity Mapping

A1 typically ignores new columns if it selects only mapped entity columns. However, native `SELECT *` queries or column-order constructor mappings can be sensitive to column order/types. Therefore check manual SQL statements, not only JPQL repositories.

In A2, a newly declared field:

~~~java
@Column(name = "delivery_note")
private String deliveryNote;
~~~

only works after the `delivery_note` column exists. Deploying A2 before the migration can cause `SELECT`/`INSERT`/`UPDATE` statements to fail even if business code does not use the new field yet, because the provider may include mapped fields in generated SQL.

### Enums Stored as STRING

~~~java
public enum PaymentStatus {
    PENDING, PAID, CANCELLED
}

@Enumerated(EnumType.STRING)
@Column(name = "status")
private PaymentStatus status;
~~~

If A2 adds `REFUNDED` and starts writing the new status, A1 without `REFUNDED` defined may fail to hydrate the entity. This is a **data compatibility** error even though the schema did not change.

Safe sequence: release a version capable of understanding/reading the new status (or with an explicit unknown-state policy), wait until older versions are no longer running, and only then enable the feature that emits the new status. With JPA's default Java enum mapping, do not assume an unknown string automatically maps to `OTHER`; use a converter or a data model designed for that behavior.

Avoid `@Enumerated(EnumType.ORDINAL)` when enum lists may add, remove, or reorder constants. Reordering can make the same integer carry different meanings across two versions.

### Renaming Entities, Tables, or Relationships

Renaming a Java class does not necessarily change the table name if `@Table` and `@Column` are specified stably. Conversely, changing the naming strategy or provider can alter generated SQL if relying on implicit names. Compare the schemas actually used by each version.

When splitting tables or relationships, do not compare only individual columns. Account for `cascade`, `orphanRemoval`, `FetchType`, unique constraints, join columns, and write paths to join tables. A2 changing cascade delete behavior while A1 still reads the relationship can cause unexpected data disappearance.

### `@Version` and Optimistic Locking

~~~java
@Version
@Column(name = "row_version")
private long version;
~~~

Optimistic locking helps prevent lost updates when all writers respect the version condition. However, **adding `@Version` only in A2 does not protect against A1**, because A1 may `UPDATE` without checking or incrementing `row_version`. If concurrency requirements change, design the upgrade so all active writers follow a compatible control mechanism, or use appropriate DB-level safeguards.

Adding a non-null version column for legacy records requires initializing values and constraints in the right order. Test legacy entity updates, batch updates, and native SQL because direct `UPDATE` statements do not necessarily participate in JPA's `@Version` mechanism.

### Entity Lifecycle, Converters, and Fetch Behavior

Differences between Hibernate/EclipseLink provider versions, JDBC drivers, or bytecode enhancement configs can alter generated SQL, lazy loading, flush timing, and how converters handle nulls. When multiple versions run concurrently, verify read/write and transaction behavior against the real DBMS; do not treat successful compilation as proof of compatibility.

## 7. New Data Must Be Understood by the Old Version

Even without schema changes, altering the **semantics** of a column can cause issues:

- Changing units from cents to dollars or from milliseconds to seconds.
- Changing timezone representation, expiration semantics, or booleans.
- Changing status codes and total-amount calculation rules.
- Changing JSON structure stored in a column that V1 still parses.
- Changing the meaning of `NULL`, empty strings, and defaults.
- Changing ID generation strategies such that V1 misassumes ordering or uniqueness.

For example, if V2 writes total amounts in cents into a column V1 interprets as dollars, both V1 and V2 still `SELECT`/`UPDATE` without errors, yet **business results are wrong**. For such changes, add a new unit-explicit column, convert at boundaries, and apply Expand–Migrate–Contract.

For JSON with its own schema, optional fields ignored by V1 can be added if the parser is configured accordingly; never assume every old decoder accepts new fields. If breaking changes are required, include a version field in the payload or use parallel structures and transition readers/writers in phases.

## 8. Transaction Compatibility When V1 and V2 Contend on Writes

Two versions may succeed individually yet fail under concurrent execution:

~~~text
T1 (A1): SELECT stock = 10
T2 (A2): SELECT stock = 10
T1 (A1): UPDATE stock = 9
T2 (A2): UPDATE stock = 8
~~~

If both read-modify-write operations lack concurrency control, the final result may fail to reflect all executed actions. This cannot be fixed merely by adding a new field or changing a Repository.

Options depending on requirements:

1. **Atomic SQL update**: `UPDATE inventory SET stock = stock - :amount WHERE id = :id AND stock >= :amount`; check affected row count.
2. **Optimistic locking**: use version or compare conditions before `UPDATE`; every writer must comply.
3. **Pessimistic locking**: `SELECT ... FOR UPDATE` or `LockModeType.PESSIMISTIC_WRITE`; define lock order, timeouts, and isolation.
4. **Business-level serialization**: partition work by key, queue, or ownership to reduce concurrent writes.

Choice of mechanism must match consistency requirements. For instance, atomic SQL can be cross-version compatible if both V1 and V2 use the same `UPDATE`, yet one version holding an older managed entity and flushing the entire row at transaction end can overwrite changes made by the other `UPDATE`. Inspect persistence contexts, bulk updates, and flush commands.

### Phenomena to Test

| Phenomenon | Practical Test |
| --- | --- |
| Lost update | Two versions update the same row and commit in different orders |
| Deadlock | Two transactions acquire locks in opposite orders |
| Unique race | Two instances simultaneously insert records with the same business key |
| Phantom/read skew | Repeated queries across transactions under current isolation |
| Lock wait/timeout | Migration or batch increases write wait time |
| Write skew | Two separate transactions observe a condition holding true and update different rows |
| Retry duplicate side effect | A request is retried after DB commit because the client missed the response |

Specify the isolation level used in production, especially differences between PostgreSQL and Oracle defaults. Results from H2 or in-memory databases do not fully represent the operating DBMS.

## 9. Data Migration While the Application Writes Continuously

Backfills can run for hours on large tables. If a migration reads a row and updates it later, A1/A2 may have modified the data in between.

Example risk:

~~~text
12:00 Migration reads customer_note = "A"
12:01 A1 writes customer_note = "B"
12:02 Migration writes delivery_note = "A"
~~~

If V2 already treats `delivery_note` as the source of truth, the system loses update B on the new read path. To avoid this:

- Identify which column is the source of truth in each phase.
- Do not switch readers to the new column until all old writers have stopped and final synchronization is complete.
- Use small batches with stable-key progress checkpoints, bound transaction duration, and monitor failed rows.
- Design idempotent jobs for safe retries; distinguish backfill, new updates, and deletes.
- For complex conversions, use change capture, triggers, or event logs with pre-designed ordering and conflict handling.
- Reconcile results using counts, null counts, checksums, or group-by comparisons; account for data moving during measurement.

If migration requires row-by-row application logic, use a single worker controlling rate limits, batch size, transactions, and visibility rather than having every starting instance run it independently. Ensure pause and resume from checkpoint are supported.

### SQL to Detect Mismatches After Closing Legacy Write Paths

PostgreSQL example:

~~~sql
SELECT COUNT(*) AS mismatch_count
FROM orders
WHERE customer_note IS DISTINCT FROM delivery_note;
~~~

`IS DISTINCT FROM` handles `NULL` comparisons explicitly in PostgreSQL. On Oracle, depending on version and SQL capabilities, use an equivalent `NULL`-safe expression (such as explicit conditions for both sides being `NULL`) or application-level reconciliation tooling; do not assume all DBMSs share identical syntax.

If data requires transformation (e.g., trimming, Unicode normalization, unit conversion), reconcile according to the **defined transformation rules**, rather than forcing byte-for-byte comparison with the original string.

## 10. Compatibility When Releasing New Features via Feature Flags

Feature flags separate **code deployment timing** from **enabling behavior that can produce new data**.

A workflow:

~~~text
S2 is migrated first
      |
Deploy A2 (compatible old-data read/write)
      |
Observe A1 and A2 operating together
      |
100% A1 + A1 jobs stopped
      |
Complete backfill/reconciliation
      |
Enable new read -> enable new data writes if contract allows
      |
Monitor -> drop old path in subsequent release
~~~

Common flags:

- `read_new_column`: read data from the new column once conditions are met.
- `emit_new_status`: enable writing new enum values.
- `use_new_query`: switch queries to the new strategy.
- `require_new_field`: enforce new validation once all writers are upgraded.

Do not treat flags as a standalone fix for an incompatible migration. If different instances hold different flag states, test **coexistence of those flag states themselves**. Account for config propagation lag and flag rollback after new data has already been written.

## 11. Checking Background Jobs, Caches, and Messages

### Background Jobs and Consumers

A frequent operational mistake is upgrading the HTTP API to V2 while leaving:

- V1 scheduled tasks running on un-terminated pods;
- V1 consumers not yet upgraded or still consuming new messages;
- V1 nightly batch jobs;
- ETL/reporting queries referencing old columns;
- external admin tools writing directly to tables.

All of these components are **writers/readers capable of creating compatibility dependencies**. Before Contract, inventory must cover jobs and queries outside the main service.

### Application-Level Caches and JPA Second-Level Cache

If V1/V2 share cache keys, Redis keys, or Hibernate second-level cache, changing object formats, serializers, or region names can prevent the old version from deserializing entries. Different Hibernate versions may also not support sharing internal cache formats together.

The solution is defining cache contracts, versioning keys/prefixes or separating regions when formats are incompatible, ensuring TTL/invalidation, and monitoring miss rates. A row updated in the DB while stale in cache can mislead tests that check only via JPA Repositories.

### Messages, Events, and Outbox

A `CustomerUpdated` event emitted by V2 may be read by a V1 consumer. Evaluate the same data compatibility issues: new fields, new enums, changed semantics, serialization, and retry behavior.

Outbox ties business record writes and event writes into the same DB transaction, yet **does not automatically provide message schema compatibility**. During a rolling release, publishers and consumers must tolerate coexisting event versions, carry idempotency keys, and define duplicate-handling rules.

## 12. Building Realistic Compatibility Tests

Have a test environment running binaries A1 and A2 **concurrently** against the same database with S2 applied. Use the same database engine and major version as production; Testcontainers covers many integration test cases, though testing online DDL or real Oracle environments may require dedicated infrastructure.

### Minimum Test Suite

1. **Baseline:** A1 on S1 reads/writes normally.
2. **Schema expand:** apply S2 while A1 is active; continue running A1 write paths, queries, and background jobs.
3. **New app with legacy data:** A2 on S2 reads/writes records created by A1.
4. **Old app with new writes:** after A2 writes, A1 handles all data within the supported scope.
5. **Concurrent mixed writes:** A1/A2 concurrently update critical rows; verify transactions, locks, uniqueness, retries, and events.
6. **Backfill while live:** insert and update records between batches; stop/resume backfill; verify no lost updates.
7. **Rollback:** shift traffic back to A1 against S2 and A2-written data; measure errors and side effects.
8. **Contract gate:** verify via telemetry that no queries, services, jobs, or rollback paths use the old schema before dropping it.

Example system-level test scenario:

~~~text
Arrange:
  - Start database S1 and App A1
  - Create order #101 with customer_note = "old"
Act:
  - Run Expand migration to S2 while A1 remains active
  - Start A2 alongside A1
  - Send update via A1: customer_note = "from-v1"
  - Read via A2, must observe "from-v1"
  - Send update via A2: customer_note = "from-v2"
  - Read via A1, must observe "from-v2"
  - Stop A1, run final backfill, enable read_new_column
Assert:
  - No missing-column SQL errors or deserialization errors
  - No note states regressed by backfill
  - Data and event ordering match contract
  - Inspect failed requests and locks/timeouts
~~~

This is a multi-service coordination scenario and cannot be replaced by unit tests mocking Repositories.

### Narrow JPA Test Pattern to Catch Entity Errors

~~~java
@DataJpaTest
class OrderJpaMappingTest {

    @Autowired
    private TestEntityManager em;

    @Test
    void canPersistAndReadLegacyFields() {
        OrderEntity order = new OrderEntity();
        order.setId(101L);
        order.setCustomerNote("legacy");

        em.persistAndFlush(order);
        em.clear();

        OrderEntity reloaded = em.find(OrderEntity.class, 101L);
        assertThat(reloaded.getCustomerNote())
            .isEqualTo("legacy");
    }
}
~~~

This example uses the Spring Boot test API and assumes accessors, ID assignment, and entity mappings are declared consistently with the application. `@DataJpaTest` must be configured to use the target DBMS when testing vendor behavior. This test only verifies one mapping path in one version; the mixed A1/A2 suite above verifies concurrent multi-version operation.

### Read/Write Directional Test Matrix

| Writer | Reader | Test Case |
| --- | --- | --- |
| A1 | A1 | No regression in legacy business logic |
| A1 | A2 | A2 understands historical data and new updates from A1 |
| A2 | A1 | A1 does not fail when reading data created by A2 |
| A2 | A2 | New features work properly after migration |
| Backfill | A1/A2 | Job does not corrupt data being concurrently updated |
| A1 and A2 | A1/A2 | Concurrency, uniqueness, optimistic/pessimistic locking |
| A2 before rollback | A1 after rollback | New data and state do not incapacitate A1 |

When supporting multiple DBMSs, repeat critical tests per DBMS/dialect; H2 tests cannot confirm PostgreSQL/Oracle concurrency, schema locking, or SQL dialect behavior.

## 13. Pre-Deployment Verification Gates

Define **pass criteria** at each phase transition rather than relying solely on the migration tool exiting successfully.

### Before Expand

- Inventory of active application versions and jobs, plus expected rolling/rollback window.
- List of affected native SQL queries, entity mappings, ETL jobs, and schema objects.
- Migration has deterministic execution steps, proper privileges, and an error-handling plan.
- Locks, table size, backfill duration, and database observability have been evaluated.
- A1 confirmed running against the expanded schema in testing.

### Before Enabling New Behavior

- All active readers/writers are compatible with formats and values the new behavior can produce.
- Backfill complete per defined criteria; remaining data discrepancies resolved.
- Concurrent A1/A2 traffic and transaction/event error handling verified.
- Feature flag can be disabled without violating data semantics, or rollback limits are defined.

### Before Contract

- No instances, consumers, batches, or external apps require the old schema.
- Rollback window to A1 has closed, or a verified data/schema recovery plan exists.
- Metrics/logs show legacy query paths have had zero usage over an appropriate observation period.
- Backups and restore procedures exist; recovery time meets operational targets.
- Breaking migrations tested on data with production-like scale and distribution.

Contract should be an explicit change with its own deployment criteria, usually in a subsequent release.

## 14. Real-Time Observability During Rolling Deployment

Signals to track broken down by **app_version** and **schema/migration version** where tagged:

| Observation Group | Signal |
| --- | --- |
| SQL/JPA | `SQLGrammarException`, missing column/table errors, mapping/conversion exceptions |
| Transactions | Deadlocks, serialization failures, optimistic lock conflicts, transaction timeouts |
| Performance | DB latency p95/p99, waiting connections, lock hold durations, slow queries |
| Data | Un-backfilled row count, mismatch between old/new columns, unexpected nulls |
| Writes | Unique constraint violations, foreign key violations, conflict/retry rates |
| Background | Consumer lag, retried/dead-letter messages, jobs running from old versions |
| Deployment | A1/A2 instance ratio, traffic share by version, old job completion time |

Measure over matching windows before and after changes, combining logs with distributed tracing to pinpoint which version originates errors. Aggregated metrics can hide 100% failure rate on A2 when it receives only 1% of traffic.

When anomalies appear, halt rollout and classify the error:

- **Code bug with compatible schema:** shift traffic back to A1 if A1 understands A2-written data.
- **New data incompatible with A1:** simple binary rollback may worsen the situation; disable the new-data-creation path and execute the recovery/sync plan.
- **Breaking DDL already executed:** code rollback will not restore dropped columns or data; follow the prepared recovery migration plan, if feasible.

## 15. Special Operational Cases

### Multi-Region or Multi-Cluster Deployments

Blue-green deployment does not isolate two environments if they share the same DB. A green cluster running A2 can create state that a blue A1 cluster cannot read. Treat every environment sharing a data source as versioned writers/readers within the same matrix.

### Replicas and Replication Lag

When reading from read replicas, consider how far the replica has applied schema migrations and new data. An A2 instance writing to primary and immediately reading from a replica may observe stale data. Define read-your-writes policies, routing, and lag bounds; a migration tool reporting success on primary does not prove all read paths are ready.

### Long-Running Transactions and Connection Pools

Long-lived transactions can hold snapshots/locks or keep using cached prepared statements/schema metadata on connections. During major schema changes, evaluate transaction durations, prepared statement caches, connection recycling, and appropriate job restarts. Do not rely on all HTTP requests finishing to conclude background workers and transactions have stopped.

### Sequences and Key Generation Strategies

When changing `@GeneratedValue(strategy = ...)`, sequence `allocationSize`, or table generators, V1 and V2 may allocate IDs under different rules. Verify uniqueness and ID ranges across all writers. A V2 batch using a pooled sequence is not guaranteed compatible if V1 computes IDs via `MAX(id) + 1` or an older generator uses another sequence.

### Upgrading Hibernate Versions

Upgrading Hibernate/JPA providers can alter generated SQL, alias names, batching, JSON/time types, or default naming strategies. During a rolling upgrade, V1 and V2 run two provider versions against the same schema; therefore test mappings, executed SQL, and data compatibility just as with an application change.

## 16. Applying the Process to a New Change

Suppose the development team wants to add a `normalized_email` column and later move the unique constraint from `email` to `normalized_email`:

1. **Define requirements:** email normalization rules, length, null handling, collation, and whether uniqueness differs from old `email`.
2. **Inventory:** identify APIs, batches, reports, consumers, and all versions still writing `email`.
3. **Expand:** add nullable `normalized_email`, defer applying the new `UNIQUE` constraint if historical data contains duplicates under normalization rules.
4. **Deploy compatible readers/writers:** all active versions continue accessing old `email`; new version can shadow-write `normalized_email` and log discrepancies.
5. **Backfill:** compute `normalized_email` in batches, detect duplicates, and resolve exceptions deliberately.
6. **Close legacy write paths:** upgrade all writers; run final sync so `normalized_email` misses no updates.
7. **Enable new behavior:** switch queries/validations to `normalized_email`, monitoring race/unique conflicts.
8. **Tighten constraints:** only once data and all writers guarantee the new rule; manage DBMS locking characteristics.
9. **Contract:** drop legacy logic and indexes after the rollback window closes and all downstream consumers have switched.

The crucial point is that **compatibility must be verified across the version combinations that actually coexist during deployment**, including data, transactions, and background tasks. With JPA, entity mappings working on a new schema are only the starting step; a change is safe only when old and new versions can concurrently read and write while preserving business meaning, and legacy contracts are removed only behind an explicit verification gate.
