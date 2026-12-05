# @Indexed and Index Management from Mapping Metadata in Spring Data Cassandra

In **Spring Data Cassandra**, the `@Indexed` annotation can be placed on an entity property to declare **secondary index metadata**. When Spring Data's schema management mechanism is enabled in an appropriate mode, this metadata can be used to generate index creation operations in Apache Cassandra. However, **adding the annotation does not immediately create an index in the cluster**, and an existing index **does not guarantee that every query on that column will be efficient**.

This lesson belongs to the **Indexes and Extensions** chapter of the `SPRING_DATA_CASSANDRA` module. It focuses on how `@Indexed` relates to `@Table`, `@Column`, and the mapping context; how index creation from schema metadata works; the limits of `SchemaAction`; how to verify the actual schema; comparing traditional secondary indexes with advanced indexing mechanisms; and deciding between an **index** and a **query-specific table**. The examples use entity mapping, repositories, `CassandraTemplate`, CQL, and the Java Driver, while accounting for partition keys, consistency, paging, tombstones, and distributed operational costs.

> **Core point:** `@Indexed` is an **application-side declaration**, not a command that automatically alters every running database. Queries on an indexed column must still be evaluated by cardinality, partition count, volume, index type, and Cassandra version. For high-load primary read paths, query-driven table design is usually more predictable.

## 1. How Do Cassandra Indexes Differ from RDBMS Indexes?

In a relational database, developers often create indexes on columns and write queries with multiple filters and sorts, letting the query planner pick an access strategy. Cassandra organizes data differently:

- **Partition keys** determine the logical location of data by token and replicas.
- **Clustering columns** determine ordering and read ranges **within a partition**.
- **Secondary indexes** add a way to look up data by one or more non-primary-key values, depending on the index types Cassandra supports.
- **Query-driven design** favors creating tables with primary keys directly serving critical queries, even when that requires denormalizing and maintaining multiple tables.

Decision diagram:

```mermaid
flowchart TD
    A["Query requirement"] --> B{"Has full partition key?"}
    B -->|Yes| C["Read by partition + clustering"]
    B -->|No| D{"Suitable index model available?"}
    D -->|Yes| E["Evaluate selectivity, distribution, and cost"]
    D -->|No| F["Design a query-specific table"]
    E --> G{"Meets SLA on representative data?"}
    G -->|Yes| H["Can use index with monitoring"]
    G -->|No| F
```

An index can be a reasonable choice for a few auxiliary query paths with good selectivity and moderate data sizes. However, a periodic query that must read all orders across the system for a common status value is usually unsuited to traditional secondary indexes, even with the `@Indexed` annotation.

## 2. What Is @Indexed?

In Spring Data Cassandra, the annotation commonly used is:

```java
import org.springframework.data.cassandra.core.mapping.Indexed;
```

The `@Indexed` annotation marks **a mapped persistent property** as a candidate for creating a secondary index. It operates at Spring Data Cassandra's **mapping metadata** layer, not as an annotation that automatically executes CQL whenever `repository.findBy...()` is called.

Example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Indexed;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("tickets_by_id")
public class SupportTicket {

    @PrimaryKey("ticket_id")
    private UUID ticketId;

    @Column("tenant_id")
    private UUID tenantId;

    @Indexed("tickets_external_ref_idx")
    @Column("external_ref")
    private String externalRef;

    @Column("status")
    private String status;

    @Column("created_at")
    private Instant createdAt;

    // Constructor, getters/setters, and business validation.
}
```

Meaning:

1. `@Table("tickets_by_id")` identifies the CQL table to which the entity is mapped.
2. `@PrimaryKey("ticket_id")` specifies a single primary key, locating the partition by ticket ID.
3. `@Column("external_ref")` links the Java property `externalRef` to the CQL column `external_ref`.
4. `@Indexed("tickets_external_ref_idx")` tells the mapping metadata to record an index on that column with the declared name.
5. `@Column("status")` is **not automatically** indexed just because it is a regular property.

In corresponding Spring Data Cassandra versions, `@Indexed` can be used without passing a name so the framework picks an index name according to its implementation convention. However, an **explicit index name** makes migrations, monitoring, and DDL comparisons much more predictable. Verify the exact annotation API of the library line in use; this lesson does not claim every Spring Data version supports identical annotation options.

**Do not confuse `@Indexed` with JPA's `@Index` or index annotations from another Spring Data store.** Each Spring Data module has its own metadata and schema mechanisms; import from the Cassandra package specifically.

## 3. From Annotation to Cassandra Schema: What Can Happen

To see the difference between **declaration** and **database state**, consider the high-level flow:

```mermaid
flowchart TD
    A["Java entity with @Table/@Column/@Indexed"]
      --> B["Spring Data Cassandra mapping context"]
    B --> C["Persistent entity and property metadata"]
    C --> D{"SchemaAction / schema management?"}
    D -->|NONE| E["Do not auto-create indexes from metadata"]
    D -->|Schema creation mode| F["Generate DDL if supported"]
    F --> G["Cassandra executes CREATE INDEX"]
    G --> H["Actual schema metadata in cluster"]
    H --> I["Run CQL queries and measure performance"]
```

There are **at least four conditions** for an index declared in Java to actually take effect:

- **The entity is recognized by Spring Data:** the `@Table` class belongs to the managed package/mapping context.
- **The annotation is recognized:** `@Indexed` is placed on a persistent property and matches the Spring Data version's API.
- **DDL generation is enabled and supports the index type:** an appropriate schema action is configured and the Cassandra account has sufficient privileges.
- **DDL executes successfully and schema/index are ready:** the index actually exists in the right keyspace and table, metadata has propagated to nodes, and it can serve queries.

A Java code change alone is not a migration guaranteeing the index is added in every environment. In production, many teams deliberately use `SchemaAction.NONE` and create indexes via approved CQL migrations instead of relying on application startup.

## 4. CQL Equivalent for the @Indexed Example

Before using mapping metadata, understand the target schema for the index:

```sql
CREATE TABLE tickets_by_id (
    ticket_id uuid PRIMARY KEY,
    tenant_id uuid,
    external_ref text,
    status text,
    created_at timestamp
);
```

A traditional secondary index on `external_ref` can be created with CQL:

```sql
CREATE INDEX IF NOT EXISTS tickets_external_ref_idx
ON tickets_by_id (external_ref);
```

This statement illustrates the **intended meaning** of `@Indexed("tickets_external_ref_idx")`: an index attached to the `external_ref` column of `tickets_by_id`. It **does not assert** that Spring Data in every version generates this exact CQL statement, options, or index type. To know the actual DDL, inspect Cassandra metadata after the schema management mechanism runs.

When the table has a row with `external_ref = 'EXT-1042'`, the application might want to find it:

```sql
SELECT ticket_id, tenant_id, external_ref, status, created_at
FROM tickets_by_id
WHERE external_ref = 'EXT-1042';
```

If the index is available and the Cassandra version and index type support this predicate, the query can be served using the index. Still, several constraints apply:

- `external_ref` values may collide across tenants; **an index does not enforce uniqueness**.
- Querying solely by `external_ref` may need to inspect data across multiple nodes/partitions, depending on index type and data distribution.
- The index does not automatically enforce tenant authorization rules.
- Adding `ORDER BY created_at` is invalid merely because `external_ref` is indexed, since `created_at` is not a clustering key in the table.
- For very large datasets and critical workloads, a lookup table keyed by `(tenant_id, external_ref)` may be a better fit.

**Do not enable `ALLOW FILTERING` to mask a missing index or poor access pattern.** It can force the server to perform broad filtering over vast amounts of data.

## 5. What Does SchemaAction Control?

Spring Data Cassandra offers several options for schema management, typically through `org.springframework.data.cassandra.config.SchemaAction`. Common modes:

| SchemaAction | General Meaning | Relation to @Indexed |
|---|---|---|
| `NONE` | Do not automatically manage schema objects from mappings | **Does not create indexes** just from seeing the annotation |
| `CREATE` | Create schema from entity metadata per library mechanism | May include index metadata, depending on version and supported objects |
| `CREATE_IF_NOT_EXISTS` | Create missing objects within supported scope | **Should not be treated as a full migration** for existing schemas |
| `RECREATE` | Drop/recreate application-managed tables/UDTs | Risks **data loss**; indexes may be dropped along with tables |
| `RECREATE_DROP_UNUSED` | Broader drop of tables/UDTs in the target keyspace, then recreate mapped set | **Very dangerous** for shared keyspaces; can delete unmapped tables |

With `CREATE`/`CREATE_IF_NOT_EXISTS`, how Spring Data handles indexes on **existing tables** must be checked for your specific library version and enabled schema-creation flow. Never conclude solely from the mode name that a missing index was added or a misdefined index was fixed. `CREATE_IF_NOT_EXISTS` is not a mechanism that detects every entity change and runs equivalent database migrations.

In particular, **`RECREATE` is not a safe way to add an index to a table holding data**. When dropping/recreating tables, existing table data can be lost completely; replication factor does not replace backups.

### Spring Boot Configuration

For modern Spring Boot lines using `spring.cassandra.*` properties:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: helpdesk_lab
    schema-action: NONE
```

This example sets `NONE` because the schema is managed by CQL/migrations outside Spring application startup. For a lab using a **disposable** keyspace, you can explore schema creation modes appropriate to your version, but never test `RECREATE` on a real database.

In older Spring Boot versions, property names may be `spring.data.cassandra.*`; check the exact resolved dependencies.

A Java-based configuration typically extends `AbstractCassandraConfiguration` and overrides `getSchemaAction()`:

```java
import org.springframework.data.cassandra.config.SchemaAction;

// Method inside an AbstractCassandraConfiguration subclass:
@Override
public SchemaAction getSchemaAction() {
    return SchemaAction.NONE;
}
```

Do not mix overlapping Java and YAML configurations without knowing which beans take effect. If Spring Boot auto-configures Cassandra, verify exactly which session/template beans and package scans are active.

## 6. Why @Indexed Does Not Equal a Created Index

Consider three distinct states:

| State | What Evidence Is Needed? |
|---|---|
| `@Indexed` appears in source code | Inspect source files and entity mappings |
| Spring Data mapping metadata has the index | Mapping context registers the entity and property |
| Cassandra has created the index in the keyspace | Inspect system schema and actual DDL |

Common pitfalls:

1. **Entity outside package scan.** The annotation is in code, but Spring Data never registers the class.
2. **Wrong table/column name.** `@Indexed` is placed on a property not mapped to the right CQL column, or the naming strategy differs from expectations.
3. **`schema-action: NONE`.** No automatic index DDL is executed.
4. **Table already existed.** Adding the annotation later does not guarantee the schema creation mode automatically runs the missing migration.
5. **Account lacks `CREATE` index privileges.** DDL fails to execute.
6. **Duplicate index name or incompatible configuration.** The create-index command may fail or be skipped if a conflicting object already exists.
7. **Schema agreement or index build incomplete.** Accepted DDL is not enough to conclude every node is immediately ready to serve queries.
8. **Driver/session points to the wrong keyspace.** The application may inspect metadata somewhere other than the keyspace holding the real table.

Therefore, concluding "it is indexed because the Java field has `@Indexed`" lacks sufficient technical basis.

## 7. Verifying Actual Indexes with CQL and cqlsh

Cassandra stores schema details in `system_schema` tables. For example:

```sql
SELECT keyspace_name, table_name, index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'helpdesk_lab'
  AND table_name = 'tickets_by_id';
```

Inspect DDL in `cqlsh`:

```sql
DESCRIBE TABLE helpdesk_lab.tickets_by_id;
DESCRIBE KEYSPACE helpdesk_lab;
```

`DESCRIBE` is a `cqlsh` utility command, not an arbitrary CQL `SELECT` statement you can send verbatim through every Java Driver API. Querying `system_schema.indexes` shows the **declared schema object**, but does not prove the index finished building, queries route efficiently, or SLAs are met.

When cross-checking Java against Cassandra, record:

- Actual keyspace, table, and target column names.
- Actual index name (especially if `@Indexed` omitted a name).
- `kind` and `options` for the index type implemented by Cassandra.
- Schema agreement status and index status via your Cassandra version's tooling.
- Actual query shape, latency, partitions touched, and related tombstones.

If a table or index in the cluster differs from Java metadata, **do not drop and recreate it** in production just to "sync" them. You need a migration plan and data-impact assessment.

## 8. The @Indexed Annotation and Traditional Secondary Indexes

A traditional secondary index (often called **2i**) enables extra lookups on a non-primary-key column, but has limitations in a distributed model.

Suppose `tickets_by_id` is partitioned by `ticket_id`. If you query by `external_ref` without knowing `ticket_id`, a secondary index can help the server locate matching rows. However, it does not turn `external_ref` into the table's **native partition key**.

Factors to evaluate:

| Factor | Risk When Using 2i |
|---|---|
| Selectivity | Values appearing in too many rows make queries expensive |
| Data distribution | Results spread across many nodes; coordinator may fan out |
| Cardinality | Either very low or very high carries distinct cost profiles depending on index/workload |
| Rows returned | A single predicate may match hundreds of thousands of records |
| Writes and updates | Maintaining the index increases write and storage work |
| TTL/deletes | Tombstones and index lifecycle can impact latency |
| Topology and consistency | RF/CL, node availability, repairs, and data convergence still matter |

**Anti-pattern example:** Putting `@Indexed` on `status` with a few values `NEW`, `PAID`, `CANCELLED`, then querying "all PAID orders across the cluster" over hundreds of millions of rows. The value `PAID` is non-selective; the index does not provide a narrow read path, and collecting all results can become an expensive scan/fan-out.

Better options depending on need: create a dedicated table keyed by status + time bucket + shard, or use a suitable search/analytics system. All options require evaluating actual data maintenance and read/write costs.

## 9. Advanced Indexes: SAI Is Not Created by Default via @Indexed

The Cassandra ecosystem includes multiple index types. Distinguish the mechanisms supported in your specific **Cassandra version and deployment platform**:

- **Traditional secondary index (2i)**: the long-standing secondary index mechanism in Apache Cassandra.
- **Storage-Attached Index (SAI)**: an integrated indexing mechanism in supporting Cassandra versions/platforms, with a different feature set and performance model than 2i.
- **SASI and other custom implementations**: support and operational recommendations vary by version; do not choose one merely because its syntax sounds advanced.

An example of SAI-style DDL in an environment supporting `StorageAttachedIndex` syntax:

```sql
-- Use only if your Cassandra/version/deployment supports SAI.
CREATE CUSTOM INDEX IF NOT EXISTS tickets_external_ref_sai
ON helpdesk_lab.tickets_by_id (external_ref)
USING 'StorageAttachedIndex';
```

Exact syntax, index implementation name, and support depend on the Cassandra version/provider. **Do not copy this statement onto a cluster without verifying SAI support.**

Key point: `@Indexed` is Spring Data Cassandra's general index metadata; **do not assume it picks SAI**, and do not assume an existing 2i index will automatically upgrade to SAI when changing a Java annotation. To deploy SAI or custom indexes, use explicit DDL/migrations and verify the actual schema.

### When Considering SAI

SAI can help with certain regular-column queries, but the choice must rest on:

1. Whether your Cassandra version officially supports that index type.
2. Which predicates, column types, collections, and combined conditions the index actually supports.
3. Selectivity, cardinality, size, and how many partitions may be involved.
4. Write amplification, index size, and compaction.
5. Interaction with partition keys, consistency, and paging results.
6. Benchmarks and monitoring on a representative workload.

Do not deduce that "SAI supports multi-column lookups" means you can skip partition key design for every query. For primary read paths and strict SLAs, still compare against dedicated tables.

## 10. Do Repositories and CassandraTemplate Automatically Use @Indexed?

`@Indexed` **is not an instruction telling a repository to pick an index by name**. Repositories generate CQL from method names or `@Query`; the database decides whether a query is valid and executes access using the existing schema/indexes.

Example repository querying by an indexed column:

```java
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface TicketRepository
        extends CassandraRepository<SupportTicket, java.util.UUID> {

    List<SupportTicket> findByExternalRef(String externalRef);
}
```

Depending on the mapping version, `findByExternalRef` is typically translated into a condition on the `external_ref` column. This read path **can only run and behave as expected when the Cassandra schema/index or access path permits it**. The fact that a Java method compiles does not prove an index exists.

An explicit declared query:

```java
import org.springframework.data.cassandra.repository.Query;

// Declared inside TicketRepository:
@Query("SELECT * FROM tickets_by_id WHERE external_ref = ?0")
List<SupportTicket> findByExternalRefCql(String externalRef);
```

`@Query` makes the CQL explicit; it **does not create or attach an index**. If no index exists, Cassandra may reject the CQL for an unsupported filter, or require broad filtering if `ALLOW FILTERING` is forced.

With `CassandraTemplate`:

```java
import java.util.List;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

List<SupportTicket> tickets = operations.select(
    Query.query(Criteria.where("external_ref").is(reference)),
    SupportTicket.class
);
```

`operations` is an injected `CassandraOperations` bean; `reference` is a validated input value. The Query API handles entity mapping, **not storage engine constraints**. If a query returns many rows, apply an appropriate limit/paging strategy rather than materializing everything into a single `List`.

## 11. @Indexed Does Not Guarantee Uniqueness or Authorization

Creating an index on `external_ref` **does not** define `external_ref` as unique. If two tickets share the same value, the query can return multiple rows. Cassandra does not turn secondary indexes into RDBMS-style unique constraints.

If an external code must be unique per tenant, you need an appropriate key model and write mechanism. Example table:

```sql
CREATE TABLE tickets_by_tenant_external_ref (
    tenant_id uuid,
    external_ref text,
    ticket_id uuid,
    status text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, external_ref))
);
```

In this table, `(tenant_id, external_ref)` forms a composite partition key and uniquely identifies a row by CQL primary key. Query:

```sql
SELECT ticket_id, status, created_at
FROM tickets_by_tenant_external_ref
WHERE tenant_id = ?
  AND external_ref = ?;
```

That is a point lookup by **full partition key**, requiring no index on `external_ref`. However, **writing the same primary key has upsert semantics**; if business rules require "create only if not present", consider `INSERT ... IF NOT EXISTS` (LWT) with its latency/consensus trade-offs, and build a synchronization flow to `tickets_by_id`.

Authorization remains the application's responsibility. A query `WHERE external_ref = ?` against a system-wide indexed table can return another tenant's ticket if access checks are missing. An index cannot know which tenant the current actor is permitted to read.

## 12. When Should You Create a New Table Instead of Adding an Index?

Let us analyze several concrete access patterns:

| Need | Data Shape | Usually Reasonable Solution |
|---|---|---|
| View ticket by `ticket_id` | Single primary key | `tickets_by_id`, no secondary index needed |
| Find ticket by `tenant_id + external_ref` | Lookup with two known values | `tickets_by_tenant_external_ref` table |
| 20 newest tickets for a tenant in a day | Chronologically sorted list | Table partitioned by `tenant_id + bucket_day`, clustered by time |
| Filter a rare secondary attribute | Few results, modest workload | Consider version-supported index, benchmark |
| Find all tickets by a common `status` | May match massive volumes | Query-driven projection/bucketing or analytics |
| Arbitrary multi-field text search | Full-text or many complex predicates | Suitable search engine, or SAI if version/use case fits |

Example read table by tenant and day:

```sql
CREATE TABLE tickets_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    created_at timestamp,
    ticket_id uuid,
    status text,
    external_ref text,
    PRIMARY KEY ((tenant_id, bucket_day), created_at, ticket_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    ticket_id DESC
);
```

CQL:

```sql
SELECT ticket_id, created_at, status, external_ref
FROM tickets_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?
LIMIT 20;
```

This is a "newest first" query **within one partition**, using clustering order and requiring no `@Indexed` on `created_at`. However, the application must maintain data in both `tickets_by_id` and `tickets_by_tenant_day`; Cassandra does not automatically sync denormalized tables just because they share a ticket ID.

**Trade-off:** adding an index shifts auxiliary-structure maintenance onto Cassandra; adding a query-driven table requires the application/pipeline to manage multiple writes and reconciliation. Choose based on query shape, SLAs, selectivity, and operational manageability—not shorter Java code.

## 13. Managing Production Indexes via Controlled Migrations

A cautious process for environments holding real data:

1. **Confirm the query requirement:** identify columns, predicates, expected output, partition counts, and volume.
2. **Evaluate alternatives:** new partition/clustering keys, denormalized tables, 2i, SAI, or analytics systems.
3. **Verify Cassandra version:** index type, DDL syntax, data-type support, and deployment limits.
4. **Inspect current schema:** tables, indexes, UDTs, keyspaces, and shared services.
5. **Assess resources:** index disk size, data volume to index, and impact on CPU/I/O/network and compaction.
6. **Test in a representative environment:** create the index, run queries, verify index build/readiness and result counts.
7. **Backup and rollback plan:** understand that dropping an index is not a data rollback, and rebuilding an index can take significant time.
8. **Deploy DDL in a coordinated manner:** avoid concurrent schema operations from multiple pods/services.
9. **Observe after rollout:** index readiness, latencies, errors, repair/compaction, disk usage, p95/p99.
10. **Update Java metadata and tests:** `@Indexed` must stay aligned with how the schema is managed and operational docs; do not let annotations misrepresent reality.

A CQL migration can be as explicit as:

```sql
-- Run through a controlled migration tool/process.
CREATE INDEX IF NOT EXISTS tickets_external_ref_idx
ON helpdesk_lab.tickets_by_id (external_ref);
```

`IF NOT EXISTS` avoids errors on certain re-runs, **without comparing the full existing index definition** to ensure all options match. After migration, inspect metadata and queries; do not treat the DDL exit code alone as proof the system is ready for load.

For index changes, avoid using "restart the service so Spring auto-fixes the schema" as a deployment workflow when all instances hold DDL permissions. Above all, **never use `SchemaAction.RECREATE` to add an index**, as it can wipe table data.

## 14. Spring Data Schema Management and Permissions

In production systems, roles are typically separated:

- **Application runtime:** appropriate data read/write privileges; restricted from modifying schema.
- **Migration job/operator:** privileges to create/alter/drop schema under an approval workflow.
- **Code mappings:** describe entities/indexes the application expects, without altering DDL at startup.

This lowers risk when deploying multiple application replicas simultaneously. If the application lacks index-creation privileges while `CREATE` or another automatic DDL mode is enabled, startup may fail; that is not a codec or repository bug.

When using multiple keyspaces or sessions, align `@Table` and `@Indexed` with the exact mapping context, configured keyspace, and active `CqlSession`/`CassandraTemplate` beans. **Do not assume** an annotation in source code applies to every keyspace the application connects to.

Some projects omit `@Indexed` from entities if declaring it creates confusion about the schema source of truth. If you keep the annotation, document clearly that **migrations are the actual mechanism deploying indexes** in production and ensure both stay in sync.

## 15. Common Errors When Using @Indexed

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Java has `@Indexed`, yet `system_schema.indexes` is empty | `SchemaAction.NONE`, entity not scanned, DDL not run | Check config and migrations; create index under control |
| `findByExternalRef` is rejected | No index or unsupported predicate | Check index/schema and actual CQL |
| Query has an index, yet remains slow | Low selectivity, fan-out, tombstones, many rows | Benchmark; consider another query-driven table |
| Index has an unexpected name | Generated name or naming strategy used | Set explicit name, compare metadata |
| Index-already-exists error | Name collision / non-idempotent DDL | Inspect existing definition, do not drop blindly |
| Newly created index causes errors or instability | Schema agreement or index build not ready | Monitor cluster/index status before rollout |
| Query on two columns is unsupported | Index type does not support combining those predicates | Check query restrictions; consider SAI or another table |
| `ORDER BY` regular column fails | Column is not a clustering key | Use a table clustered by the sort key |
| Changed `@Column`, yet index points to old column | Java metadata and schema out of sync | Run explicit migration and verify CQL DDL |
| Lookup by `external_ref` leaks another tenant's ticket | Missing permission/tenant check | Enforce authorization and partition-aware design |
| Restart wipes data | `RECREATE`/`RECREATE_DROP_UNUSED` enabled | Disable destructive mode, restore from verified backup |
| Trying to switch to SAI via `@Indexed` alone | Annotation does not guarantee index type | Use version-supported DDL/migration and test thoroughly |

A query error does not automatically mean "the index is broken." Distinguish between **invalid CQL**, **missing index**, **unsynced schema**, **query planner behavior**, **consistency timeouts**, and **an unsuitable data access model**.

## 16. A Lab: From Entity Annotation to Cassandra Index

Perform this in an **isolated, disposable test keyspace**, not in production or a keyspace shared by multiple services.

### 16.1. Setup

1. Start a test Cassandra instance and create `helpdesk_lab` keyspace with replication suited to your test node count.
2. Create the `tickets_by_id` table from Section 4 using CQL.
3. Declare `SupportTicket` with `@Indexed("tickets_external_ref_idx")` on `externalRef`.
4. Set `schema-action: NONE` and query `system_schema.indexes`: **the annotation alone does not create the index**.
5. In the test environment, run the `CREATE INDEX IF NOT EXISTS ...` migration from Section 13.
6. Check index metadata; proceed only once schema/index readiness is confirmed by your Cassandra version's tools.

You can insert sample data:

```sql
INSERT INTO helpdesk_lab.tickets_by_id
    (ticket_id, tenant_id, external_ref, status, created_at)
VALUES
    (11111111-1111-1111-1111-111111111111,
     22222222-2222-2222-2222-222222222222,
     'EXT-1042', 'OPEN', '2026-11-25T08:00:00Z');

INSERT INTO helpdesk_lab.tickets_by_id
    (ticket_id, tenant_id, external_ref, status, created_at)
VALUES
    (33333333-3333-3333-3333-333333333333,
     22222222-2222-2222-2222-222222222222,
     'EXT-1043', 'CLOSED', '2026-11-25T08:05:00Z');
```

### 16.2. Test Three Queries

Query by primary key:

```sql
SELECT * FROM helpdesk_lab.tickets_by_id
WHERE ticket_id = 11111111-1111-1111-1111-111111111111;
```

Query by indexed column:

```sql
SELECT * FROM helpdesk_lab.tickets_by_id
WHERE external_ref = 'EXT-1042';
```

Query by unindexed regular column:

```sql
SELECT * FROM helpdesk_lab.tickets_by_id
WHERE status = 'OPEN';
```

**Expected:** the first query matches the partition key; the second query can use the index if supported and ready; the third query may be rejected by Cassandra for lacking an appropriate access path. Do not enable `ALLOW FILTERING` to force the third query to run and conclude it performs well.

### 16.3. Verify in Spring Data

Create `TicketRepository` with `findByExternalRef` and verify:

- The entity is scanned and mapped accurately.
- Does the query return the right sample ticket?
- If you add another ticket with the same external reference, can the query return multiple rows?
- Does `CassandraOperations.select(...)` with `Criteria.where("external_ref").is(...)` behave similarly?
- When you drop the index in the test environment, is the query by external reference still supported?
- How does latency change when test rows scale to thousands or millions?

Testing with a handful of rows **only demonstrates CQL correctness**; it is not enough to conclude the index meets production SLAs.

## 17. Scenario Exercises

**Scenario 1.** A developer adds `@Indexed` to `status` on an entity, builds the application successfully, yet the production keyspace uses `schema-action: NONE`. Can we assume the index exists?

**Answer:** No. `NONE` does not create schema objects from annotations; you must inspect `system_schema.indexes` and run an approved migration.

**Scenario 2.** A system has 50 million tickets, and around 40% have `status = 'OPEN'`. Will a query for "all OPEN tickets" using `@Indexed` definitely be fast?

**Answer:** No. The predicate is poorly selective, and results are huge and distributed. You need a dedicated read path, bucketing/sharding or an analytics tool, and real load measurements.

**Scenario 3.** You need to look up tickets by `tenant_id` and `external_ref` with predictable latency, while guaranteeing no cross-tenant reads. Should you rely entirely on an index on `external_ref`?

**Answer:** Evaluate a lookup table with `PRIMARY KEY ((tenant_id, external_ref))`, combined with authorization and multi-table maintenance logic. It targets a single partition directly and avoids relying solely on a broad secondary index lookup.

**Scenario 4.** You want to switch an old index to SAI. Is changing the `@Indexed` annotation and restarting the application enough?

**Answer:** No. The actual index type depends on CQL DDL, Cassandra version, and the migration process. You must plan appropriate index creation/removal, verify functionality, and confirm readiness.

**Scenario 5.** After creating an index on `external_ref`, a developer adds `ORDER BY created_at DESC` to the external-reference query, but Cassandra rejects it. Why?

**Answer:** A secondary index does not create clustering order on `created_at`. The sample table has a single primary key `ticket_id`; you need to change the data model to serve the sorting requirement or handle small sets at the application layer when appropriate.

## 18. Checklist Before Adding @Indexed

1. **Access pattern:** which column will queries filter by, and do they touch one partition or many?
2. **Schema:** are table, partition key, clustering key, and CQL types clear?
3. **Annotation:** did you import `org.springframework.data.cassandra.core.mapping.Indexed` properly and map the property to the right column?
4. **Index name:** is an explicit name provided for easier migration and monitoring?
5. **Mapping context:** is the entity scanned and managed in the right keyspace?
6. **SchemaAction:** does production use `NONE` with separate migrations, or is DDL auto-managed?
7. **Index type:** is 2i, SAI, or another mechanism supported by your exact Cassandra version?
8. **Performance:** have cardinality, selectivity, fan-out, size, tombstones, and latency been measured?
9. **Authorization:** could an indexed query return rows outside the caller's tenant/role?
10. **Readiness:** does the index exist, has it finished building, and has the cluster converged on schema?
11. **Existing data:** does migrating an index on a large table have a resource and monitoring plan?
12. **Pagination:** are row counts, `LIMIT`, driver page size, and multi-partition load controlled?
13. **Consistency:** do RF/CL, timeouts, and retries suit the workload?
14. **Alternatives:** would a query-driven table be more stable or lower risk?
15. **Verification:** have you tested real queries and verified CQL index metadata on the production version?

**Conclusion:** `@Indexed` is a bridge between **Spring Data Cassandra mapping metadata** and **the intent to create a secondary index**. Its value lies in describing desired schema, not in automatically guaranteeing the index exists or queries run fast. Good design always distinguishes **Java metadata**, **actual schema/DDL**, and **Cassandra access paths**, choosing indexes based on data, query shape, and operational realities. For critical read paths, favor **query-driven design**, control partition/clustering keys, consistency, and paging, and measure performance before committing to an index.

## References

- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): persistent entities, mapping annotations, and metadata.
- [Spring Data Cassandra — Schema Management](https://docs.spring.io/spring-data/cassandra/reference/cassandra/schema-management.html): SchemaAction and schema management.
- [Spring Data Cassandra — Indexed API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/mapping/Indexed.html): `@Indexed` annotation and index name property.
- [Apache Cassandra — Secondary Indexes](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/2i/2i-overview.html): concepts and limitations of traditional secondary indexes.
- [Apache Cassandra — Storage Attached Indexes](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-overview.html): SAI, version requirements, and query capabilities.
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/): CREATE INDEX syntax, SELECT, and querying rules.
