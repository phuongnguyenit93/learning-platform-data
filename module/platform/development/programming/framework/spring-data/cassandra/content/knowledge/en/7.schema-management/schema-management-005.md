# Limitations of Automatic Schema Generation When Tables Already Exist

In **Spring Data Cassandra**, entity mapping helps Java applications read and write Apache Cassandra data via repositories, `CassandraTemplate`, or CQL queries. Spring Boot can initialize part of the schema from entity metadata at application startup. This is helpful in learning and testing environments, yet easily misunderstood: **automatic table generation is not a reliable migration mechanism for an existing table**.

This lesson belongs to the **Schema Management** chapter of the **SPRING_DATA_CASSANDRA** module. We will examine exactly what happens when an entity is modified while the Cassandra table retains its old structure, why partition keys and clustering columns must be managed deliberately, and how to roll out schema changes while protecting both existing data and live queries.

## 1. What Problem Does Auto Schema Creation Solve?

Spring Data Cassandra provides a **schema action** mechanism to control whether the application performs schema management operations based on mapped entity metadata. In a Spring Boot 3.x application, an illustrative configuration is:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: commerce_ks
    schema-action: none
~~~

The datacenter name, endpoints, and keyspace must match the actual cluster. Most production applications should manage schemas independently and explicitly; thus `schema-action: none` is the appropriate starting choice when tables have already been provisioned by a deployment workflow.

The modes below are commonly encountered in Spring Data Cassandra versions supporting `SchemaAction`; exact names and behavior should be checked against your actual Spring Boot/Spring Data version:

| Schema Action | Primary Intent | What to Watch Out For |
| --- | --- | --- |
| `NONE` | Do not instruct Spring Data to create/alter schema at startup | Tables, keyspaces, and data types must be prepared beforehand |
| `CREATE_IF_NOT_EXISTS` | Create required schema objects if they do not exist | **Does not synchronize all entity changes** into existing tables |
| `RECREATE` | Recreate schema managed by the framework | Can cause data loss; do not use casually on environments with real data |
| `RECREATE_DROP_UNUSED` | Recreate and also act on objects no longer managed by mappings, depending on version | Risk of destroying unexpected data/objects |

**Core point:** modes involving **recreate/drop** are not a way to "auto-fix tables safely." They can destroy data. For existing production tables, you need controlled, deliberately designed CQL migrations rather than letting every application instance recreate schemas on its own.

## 2. Why Is `CREATE TABLE IF NOT EXISTS` Not a Migration?

Suppose the system initially reads orders **by tenant and day**, newest first:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 3
};

CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_tenant_day (
    tenant_id  uuid,
    order_day  date,
    placed_at  timestamp,
    order_id   uuid,
    amount     decimal,
    status     text,
    PRIMARY KEY ((tenant_id, order_day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
~~~

This is **schema V1**. The `CREATE TABLE IF NOT EXISTS` statement only prevents an "already exists" error. If the physical table already exists, Cassandra **does not compare the entire current definition** against the new `CREATE TABLE` statement and automatically apply the diff.

For example, suppose the team modifies entity V2 to add a `channel` property. They might assume restarting the app in `CREATE_IF_NOT_EXISTS` mode will make Cassandra add the corresponding column. However, **the V1 table already exists**, so you cannot rely on table creation to upgrade it to V2.

~~~text
Entity V2 (Java)                        Table V1 (Cassandra)
----------------------------------      -------------------------------
tenantId        -> tenant_id            tenant_id
orderDay        -> order_day            order_day
placedAt        -> placed_at            placed_at
orderId         -> order_id             order_id
amount          -> amount               amount
status          -> status               status
channel         -> channel       X      no channel column

                    ENTITY-SCHEMA MISMATCH
~~~

Depending on the operation and generated CQL, errors may only surface when a query or write actually references the new column—such as an **undefined/unknown column** message from Cassandra. The fact that the application starts up without error **does not prove** that all entities and tables are compatible.

## 3. Two Schema Layers That Must Be Distinguished

| Layer | Examples | Who Decides? |
| --- | --- | --- |
| **Java entity mapping** | `@Table`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@Column` | Spring Data Cassandra source code |
| **Actual CQL schema** | `CREATE TABLE`, partition/clustering keys, column types, indexes, table options | Cassandra cluster |

Entity mapping describes how Spring Data maps data. Cassandra executes queries against **the schema currently stored and agreed upon by the cluster**, not based on the Java source code of a single instance.

This is especially important in distributed systems:

- Multiple instances may run **two code versions** concurrently during a rolling deployment.
- CQL schema changes must propagate to nodes; **schema agreement** is not always instantaneous.
- DDL usually affects the entire table/keyspace, not just a single repository in one application.
- Changing key names or types can cause queries to stop routing to the right partitions, even though the entity still compiles.

Therefore, comparing Java classes before and after is **not enough**. You must inspect the actual CQL schema, existing data, active consumers, and deployment plan.

## 4. V1 and V2 Entity Examples Do Not Imply Table Updates

Abbreviated Java entity matching the V1 table:

~~~java
@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Constructors, getters/setters, equals, and hashCode per actual mapping.
}

@Table("orders_by_tenant_day")
public class OrderRow {

    @PrimaryKey
    private OrderKey key;

    @Column("amount")
    private BigDecimal amount;

    @Column("status")
    private String status;
}
~~~

In V2, the team adds:

~~~java
@Column("channel")
private String channel;
~~~

This is a **metadata change on the Java side**. To store the new column in Cassandra, an explicit schema migration looks like:

~~~sql
ALTER TABLE commerce_ks.orders_by_tenant_day
ADD channel text;
~~~

Once the schema is applied and nodes reach agreement, new code can read/write `channel`. Existing rows lacking this column are typically mapped to `null`; if business logic requires a non-null value, you need a **bounded backfill** or an application-layer default. Cassandra does not automatically populate existing rows simply because a Java field was added.

**Do not rely on restarting N instances** to repeatedly execute DDL. Coordinated migrations avoid races between code versions and make failure tracking far easier.

## 5. Changing Partition Keys or Clustering Keys Is Not Like Adding a Regular Field

Consider the V1 primary key:

~~~sql
PRIMARY KEY ((tenant_id, order_day), placed_at, order_id)
~~~

Where:

- `(tenant_id, order_day)` is the **composite partition key** determining which partition owns the data.
- `placed_at` and `order_id` are **clustering columns** determining row identity and ordering within the partition.

Suppose V2 needs to subdivide partitions further, switching to:

~~~sql
PRIMARY KEY ((tenant_id, order_day, shard), placed_at, order_id)
~~~

This alters **data placement and query routing**. You cannot safely "add `shard` to the primary key" of a table already containing data merely by editing annotations or using auto schema creation. Cassandra does not support arbitrarily altering the primary key structure of an existing table the way you add a regular column.

The standard approach is to create a **new V2 table**, load data in a controlled manner, cut over writes/reads, and drop the old table only when certain:

~~~sql
CREATE TABLE commerce_ks.orders_by_tenant_day_v2 (
    tenant_id  uuid,
    order_day  date,
    shard      smallint,
    placed_at  timestamp,
    order_id   uuid,
    amount     decimal,
    status     text,
    channel    text,
    PRIMARY KEY ((tenant_id, order_day, shard), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id DESC);
~~~

With V2, every single-partition query must supply `tenant_id`, `order_day`, and `shard`. When displaying all orders for a tenant on a given day, the application may need to query multiple shards and **merge them in clustering order**. Choosing a new key is both a schema problem and a query/performance design problem.

Similarly, changing clustering column order or redesigning sort behavior cannot be treated as an add-column migration by default. Choosing a new table and data migration pipeline is usually clearer and safer.

## 6. Common Changes on Existing Tables

| Desired Change | Can You Just Edit the Entity? | Approach |
| --- | --- | --- |
| Add a regular column like `channel text` | **No** | Run `ALTER TABLE ... ADD` migration, then update mapping/application |
| Rename a regular column or change data semantics | No | Check version-specific CQL limits; typically add a new column, migrate data, and retire old column cleanly |
| Change a column's data type | No | Verify CQL/compatibility limits; for major changes, create a new column/table and convert |
| Change partition key or clustering key | No | Create a new table with the new primary key, backfill/cut over |
| Change clustering order | No | Usually requires a new table, since ordering is part of table schema |
| Add/adjust an index | Not inferred automatically from Java fields | Evaluate index capabilities/cost per version, apply DDL, and monitor impact |
| Change TTL/compaction/table options | No | Apply appropriate option DDL and test impact; changing options does not rewrite old data automatically |
| Change keyspace replication factor | No | `ALTER KEYSPACE` and corresponding operational/repair steps, not entity edits |
| Drop unused columns or tables | No | Execute only after zero consumers remain and backup/rollback options exist |

Support for `ALTER TABLE`, `RENAME`, and type changes depends on the **Cassandra version** and specific schema constraints. Do not treat arbitrary SQL examples found online as safe to run verbatim in production.

**Note:** in Cassandra, schema changes do not automatically solve distributed data layout, consistency, or paging issues. A new column may exist in the schema, yet queries scanning many partitions or huge partitions remain a data-modeling issue.

## 7. Why Is `RECREATE` Not an Upgrade Path?

Suppose `orders_by_tenant_day` already holds millions of orders. Someone wants to "sync the schema quickly" by enabling:

~~~yaml
spring:
  cassandra:
    schema-action: recreate
~~~

This is **a dangerous configuration when applied to data you need to keep**. Recreate mode means rebuilding schema objects managed by Spring Data—potentially dropping and recreating them—which puts **existing data at risk of loss**. `RECREATE_DROP_UNUSED` also risks affecting other objects depending on how the framework determines its management scope.

In dev/test environments with synthetic data, recreating tables for fast startup may be acceptable. In production, schema changes must be an independent, planned activity that can be evaluated prior to execution.

Never use `RECREATE` to fix a "mapping missing a column" state if preserving data is the goal. Controlled DDL or a V2 table plan has a far clearer blast radius.

## 8. Safe Phased Migration Workflow

A practical approach is **expand → migrate/backfill → switch → contract**:

~~~text
Code V1 + Schema V1 serving traffic
        |
        v
EXPAND: add column or create V2 table without breaking V1
        |
        v
MIGRATE: controlled backfill/dual-write if needed
        |
        v
SWITCH: cut over readers/writers, verify data and performance
        |
        v
CONTRACT: stop using old structure, clean up once conditions are met
~~~

### Step 1 — Audit and Define the Change

Document the current schema version, tables in use, column types, and keys; identify which repositories, `CassandraTemplate` calls, and manual CQL queries reference the table. Also inventory batch jobs, reporting pipelines, and external systems reading the same data.

Cross-check real queries: do they provide the full partition key? Do they read time ranges across multiple partitions? Do they rely on paging state? Primary key changes often entail **changing the read/write contract**, not just DDL.

### Step 2 — Expand Schema Before Deploying Dependent Code

For adding a column, run an explicit migration through a centralized management process:

~~~sql
ALTER TABLE commerce_ks.orders_by_tenant_day
ADD channel text;
~~~

If the column might already have been created previously, the migration runner must check state or use idempotent syntax **supported by your Cassandra version**. Do not assume every `ALTER TABLE` supports `IF NOT EXISTS`.

For key changes, create `orders_by_tenant_day_v2` first, verifying the keyspace, replication, table options, and new table schema.

### Step 3 — Wait for Schema Agreement and Verify

Cassandra distributes schema information across nodes. After DDL, verify that nodes have reached **schema agreement** before allowing multiple writers to use the new column or table; driver and admin tools provide version-appropriate checks.

You can inspect table structure through CQL schema metadata:

~~~sql
SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'commerce_ks'
  AND table_name = 'orders_by_tenant_day';
~~~

At the same time, you can run `DESCRIBE TABLE commerce_ks.orders_by_tenant_day;` in **cqlsh** to inspect the rendered DDL; `DESCRIBE` is a `cqlsh` utility command, not a standard CQL statement to send verbatim through every driver API.

### Step 4 — Backfill and Compatible Rollout

For the new `channel` column: older rows may lack a channel value. If lookups by channel are needed, build a partition-bounded backfill process and measure load before scanning data. Never run full-table `SELECT *` or unconditional `ALLOW FILTERING` on a busy cluster.

For a new V2 table: partition the backfill into clear buckets/partitions with checkpoints and resumability; if data continues changing, consider dual-writes or controlled delta sync. Account for Cassandra upsert/timestamp semantics, retries, TTLs, tombstones, and consistency to avoid stale overwrites or mismatched expirations.

Execute rolling deployments so that **V1 code still runs cleanly against the expanded schema**, and V2 code never starts before mandatory DDL completes. Do not drop old columns or tables while V1 instances or external consumers remain active.

### Step 5 — Cutover and Contract

Shift the read path to the V2 schema once results and performance are reconciled. Monitor p95/p99 latency, CQL errors, partition size, paging, write amplification, and record-count discrepancies.

Only remove old data or tables after completing verification, with a rollback plan and an appropriate retention buffer. "Rolling back code" does not necessarily roll back destructive DDL or migrated data.

## 9. Separating Migration Management from the Application Lifecycle

In production, the recommended organizational approach is:

1. **Versioned DDL:** store CQL changes with clear goals and preconditions, going through code review like application code.
2. **Single schema-application workflow:** apply migrations before or during a strictly ordered release step, avoiding all instances racing to execute DDL at startup.
3. **State tracking:** record which migrations have been applied; verify current schema before and after.
4. **Separated privileges:** the application runtime account mainly holds required DML permissions, while the migration account holds scoped DDL permissions.
5. **Compatibility testing:** test code versions running concurrently against intermediate schemas; measure schema propagation time and cluster impact.

You can use a migration framework/tool that supports Cassandra or an internal release system, provided it **actually manages CQL, ordering, state, and failures**. Do not assume every migration tool built for relational JDBC/SQL databases understands Cassandra the same way.

Example runtime application configuration:

~~~yaml
spring:
  cassandra:
    keyspace-name: commerce_ks
    local-datacenter: datacenter1
    contact-points: cassandra.service.internal
    schema-action: none
~~~

Here, **the schema has already been prepared by migrations**, and the application simply uses it. These property names match Spring Boot 3.x conventions; older Boot projects may use the `spring.data.cassandra.*` namespace, so verify against your version.

## 10. Watch Out for Legacy Data, TTLs, Indexes, and UDTs

The following changes often mislead teams even when DDL succeeds:

**New columns on existing rows:** Cassandra does not scan and backfill values across all existing rows by default. When querying rows without a value for the new column, the application must handle missing/null values; if business rules require a value, establish a backfill policy.

**TTL:** modifying `default_time_to_live` typically affects **new writes** per configuration and does not automatically "extend" or "shorten" TTLs already set on existing data. Deletions and TTL expirations generate tombstones; disk space is reclaimed during compaction under real cluster conditions, not immediately upon metadata changes.

**Indexes:** adding an index does not make querying by arbitrary columns cheap. Evaluate value distribution, selectivity, partition size, and the indexing features supported in your Cassandra version; indexes also carry maintenance overhead.

**UDTs and collections:** changing a user-defined type definition or composite data type can affect mappings and compatibility with historical data. Test both the schema and driver codecs; do not simply edit a Java class and expect Cassandra to convert data automatically.

**Clustering order:** a table's `WITH CLUSTERING ORDER BY (...)` setting governs local on-disk key ordering. Changing a Spring Data annotation does not automatically update the clustering order of an existing table.

## 11. Compatibility with Repositories, CassandraTemplate, and CQL Queries

Suppose the V2 repository requires the new column:

~~~java
public interface OrderRepository
        extends CassandraRepository<OrderRow, OrderKey> {

    @Query("""
        SELECT tenant_id, order_day, placed_at, order_id,
               amount, status, channel
        FROM orders_by_tenant_day
        WHERE tenant_id = ?0 AND order_day = ?1
        LIMIT 50
        """)
    List<OrderRow> recentByTenantAndDay(UUID tenantId, LocalDate day);
}
~~~

This snippet uses **Java text block** syntax (Java 15+); if the project uses an older Java version, use regular string concatenation. The example assumes the application is configured with the default keyspace `commerce_ks`.

If `channel` does not exist yet, the CQL statement can fail immediately when prepared or executed. `CassandraTemplate` and `ReactiveCassandraTemplate` are subject to the exact same schema constraints; they **do not run `ALTER TABLE` automatically** to fix missing columns.

Reactive repositories return `Mono`/`Flux` instead of blocking threads, but they are not exempt from requiring a deployed schema or an appropriate partition key. Table changes and CQL queries must be coordinated across both imperative and reactive read paths if both models are used.

Beyond column names, verify referenced keyspace/table names, CQL and Java codec types, null handling, primary key metadata, and hand-written queries outside repositories. Mapping code that "compiles cleanly" is not enough to guarantee runtime correctness.

## 12. Testing Migrations and Handling Failed Deployments

Before altering a table holding real data, run appropriate checks:

| Check | What It Must Prove |
| --- | --- |
| Pre-migration schema | Matches expected keyspace, tables, columns, primary key, and options |
| Run migration on V1 sample data | Change succeeds without losing rows that must be preserved |
| Run V1 code against expanded schema | V1 still reads/writes properly during rolling deployment |
| Run V2 code after migration | V2 works with the new columns/tables |
| Historical data | New fields handle null/default/backfill properly |
| Queries by partition key | Do not trigger unintended scans |
| Paging and consistency | Result pages, ordering, and CL remain valid |
| Failed deployment scenario | Code/cutover can roll back without requiring recovery of deleted data |

Examples of failure types and responses:

**Failure A — V2 code runs too early:** new instances query `channel` before DDL has been applied; the system reports an unknown column. Fix by bringing the schema to a compatible state first, or temporarily rolling back V2 code while preparing the migration. Enabling `CREATE_IF_NOT_EXISTS` alone will not help if the table already exists.

**Failure B — Changing primary key by editing annotations:** V2 code writes with `shard`, while the V1 table lacks `shard` in its primary key. Restarting will not solve this. You must create the V2 table, migrate data, and switch access paths properly.

**Failure C — Choosing recreate in production:** risk of losing stored data. Recovery depends on backups, snapshots, and cluster state; do not assume an instant schema rollback exists. This is why controlling DDL privileges and reviewing environment configs are essential.

## 13. Pre-Flight Checklist Before Choosing a Schema Action

- [ ] Clearly identified the versions of Spring Boot, Spring Data Cassandra, and Apache Cassandra.
- [ ] Inspected the actual schema on the cluster rather than reading only Java entities.
- [ ] Distinguished **creating new tables** from **upgrading tables with existing data**.
- [ ] Determined whether the change affects only regular columns or impacts the primary key/clustering.
- [ ] Prepared versioned migration scripts/procedures for production.
- [ ] Verified schema agreement before enabling code that relies on new columns/tables.
- [ ] Accounted for historical data, TTLs, tombstones, indexes, queries, and paging.
- [ ] Tested compatibility during rolling deployments and prepared a rollback plan.
- [ ] Verified production apps do not accidentally enable `RECREATE` or schema-dropping modes.
- [ ] Enabled post-deploy monitoring for CQL errors, latency, partition sizes, and replicas.

## 14. Self-Check

**Question 1.** Table `orders_by_tenant_day` already exists, and the entity adds `channel`. Does enabling `CREATE_IF_NOT_EXISTS` guarantee the new column will be added?

**Answer:** No. This mode targets creating objects that do not exist yet; it is not a general migration mechanism to synchronize all columns of an existing table. You must inspect the schema and apply an appropriate migration.

**Question 2.** Can you change from `PRIMARY KEY ((tenant_id, order_day), placed_at)` to `PRIMARY KEY ((tenant_id, order_day, shard), placed_at)` using annotations alone?

**Answer:** No. This changes the partitioning structure and data routing. You typically have to create a new table and migrate data and query paths.

**Question 3.** Why is a successful application startup insufficient to prove V2 schema compatibility?

**Answer:** Mismatch errors may only surface when the application executes a query or writes a specific column. Existing tables are also not automatically upgraded by Spring Data to match every entity change.

**Question 4.** To add a regular column to a table serving production traffic, what is the basic safe sequence?

**Answer:** Run an expand migration → verify schema agreement → deploy compatible code → backfill if needed → shift processing and monitor → clean up old structures only after zero consumers remain.

**Question 5.** Does switching from the imperative starter to the reactive starter fix a missing-column schema or wrong partition key?

**Answer:** No. Both execute CQL against the cluster's actual schema; reactive only changes how I/O is handled inside the application.

---

**Key takeaway:** automatic schema generation is useful when **bootstrapping new environments**, but **existing Cassandra tables do not automatically evolve with Java entities**. In production, you should usually set `schema-action: none` and manage CQL changes separately, checking schema agreement, V1/V2 code compatibility, data plans, and rollbacks. In particular, changing a **partition key or clustering key** is a data-modeling and query-design change, not a simple auto-schema operation.
