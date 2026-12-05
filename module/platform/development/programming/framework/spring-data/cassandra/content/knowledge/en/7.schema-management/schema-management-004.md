# RECREATE, RECREATE_DROP_UNUSED, and Scope of Deleted Data in Spring Data Cassandra

In Spring Data Cassandra, the two configuration values **`SchemaAction.RECREATE`** and **`SchemaAction.RECREATE_DROP_UNUSED`** can cause data to disappear **as soon as the application starts**. These are schema management modes meant for recreating table structures, not data-preserving migration mechanisms. The most important difference is the **scope of objects dropped**: only the tables and user-defined types (UDTs) recognized by the application, or all tables and UDTs in the keyspace including those unknown to the application.

This lesson belongs to the **Schema Management** chapter of `SPRING_DATA_CASSANDRA`. The goal is to determine exactly what will be deleted, why a table without `@Table` in the application can still lose data, how to configure schema actions in Spring Boot, and how to use a safe schema-change process for applications with entity mappings, repositories, `CassandraTemplate`, and CQL queries.

> **Lab warning:** Only test `RECREATE` or `RECREATE_DROP_UNUSED` on a dedicated keyspace used for learning/testing where wiping all data is acceptable. For data you need to keep, set `schema-action: NONE` and manage changes with controlled CQL/migrations. Never test these two modes on a production keyspace or a shared keyspace.

## 1. What Is SchemaAction and When Does It Run?

Apache Cassandra requires defining a **keyspace**, **tables**, partition/clustering keys, indexes, and custom data types before querying data. Spring Data Cassandra includes a mechanism to build part of the schema from metadata on Java classes via `SchemaAction` in the package:

```java
org.springframework.data.cassandra.config.SchemaAction
```

During the application's **connection/session factory initialization**, Spring Data Cassandra may execute CQL object creation or deletion operations according to the configured `SchemaAction` value. This runs at application startup, **not** every time you call `repository.save()`, `repository.findById()`, or `cassandraTemplate.select(...)`.

Common options:

| SchemaAction | Core Meaning | Does It Delete Existing Data? |
|---|---|---|
| `NONE` | Do not automatically create or drop tables or UDTs | Not via schema action |
| `CREATE` | Create schema based on mapped entities/UDTs; fails if an object to create already exists | Does not proactively DROP, though it can cause startup failure |
| `CREATE_IF_NOT_EXISTS` | Create missing objects; skip existing names | Does not proactively DROP; **does not auto-update old schemas** |
| `RECREATE` | DROP and then recreate **tables/UDTs known and managed by the application** | **Yes**, on the dropped objects |
| `RECREATE_DROP_UNUSED` | DROP **every table/UDT in the targeted keyspace**, then recreate only objects known to the application | **Yes**, including on unmapped tables/UDTs |

`NONE` is the default for the schema action mechanism. When modifying a schema that already contains data, do not treat `CREATE_IF_NOT_EXISTS` as an automatic migration: if `orders_by_id` already exists, adding a field to the Java entity does not mean Cassandra automatically runs `ALTER TABLE ... ADD`.

Official Spring Data Cassandra reference documentation describes both `RECREATE` and `RECREATE_DROP_UNUSED` as **destructive operations**. The exact handling scope for UDTs, indexes, and schema dependencies should be verified against your specific Spring Data and Cassandra versions.

## 2. Consistent Example: A Keyspace with Application Tables and an External Table

Suppose we have a **`schema_lab`** keyspace running on a single Cassandra node in datacenter `dc1`. Use only in a learning environment:

```sql
CREATE KEYSPACE IF NOT EXISTS schema_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
}
AND durable_writes = true;
```

In this keyspace there are three tables:

```sql
CREATE TABLE schema_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_status text,
    total_amount decimal
);

CREATE TABLE schema_lab.orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    created_at timestamp,
    order_id uuid,
    total_amount decimal,
    PRIMARY KEY ((customer_id, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);

CREATE TABLE schema_lab.legacy_audit (
    audit_id uuid PRIMARY KEY,
    description text
);
```

- `orders_by_id`: table for looking up orders by ID; the application **has a corresponding `@Table` entity**.
- `orders_by_customer_month`: table for reading order lists by customer/month; the application **has a corresponding `@Table` entity**.
- `legacy_audit`: table created by another tool or another team via CQL; in this Spring application **no entity is scanned or mapped to this table**.

The first two tables serve query-driven data design, with partition keys and clustering tailored to read paths. The third table is intentionally excluded from the application's entity set to observe the difference between the two schema actions.

We can insert sample data:

```sql
INSERT INTO schema_lab.orders_by_id
    (order_id, customer_id, order_status, total_amount)
VALUES
    (11111111-1111-1111-1111-111111111111,
     22222222-2222-2222-2222-222222222222,
     'NEW', 120.00);

INSERT INTO schema_lab.legacy_audit
    (audit_id, description)
VALUES
    (33333333-3333-3333-3333-333333333333,
     'Seed data from external tool');
```

At this point, we have sample data to answer two questions: **which tables remain** and **which rows remain** after each application startup under a given schema action.

## 3. What Does "The Application Knows the Table" Mean?

Spring Data Cassandra typically recognizes entities annotated with `@Table` and UDTs annotated with `@UserDefinedType` within **the configured package scanning scope**. It does not automatically treat every table existing in Cassandra as an entity to recreate.

Example entity for `orders_by_id`:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("order_status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Add constructors and getters/setters.
}
```

For the second table, the `OrderByCustomerMonth` class needs full mapping for the composite partition key `(customer_id, bucket_month)` and clustering key `(created_at, order_id)`. This lesson assumes that class is already declared with `@Table("orders_by_customer_month")` and scanned. Do not add a Java class for `legacy_audit`, since the purpose of the example is to observe what happens to an **unmapped** table.

**Distinguish three states:**

1. **Table exists in Cassandra:** e.g., `legacy_audit` created manually.
2. **Java class exists in source code:** not necessarily recognized by Spring Data; it might lack `@Table` or sit outside the scan package.
3. **Table is mapped by Spring Data in the current application:** has a matching entity and is included in the metadata used by schema management.

With `RECREATE`, the third state determines which objects are recreated. With `RECREATE_DROP_UNUSED`, tables existing in the keyspace **outside that group are also targeted for deletion**.

This matters especially when deploying a service that manages only part of a keyspace, or when accidentally changing `entity-base-packages` so Spring fails to find entities as expected.

## 4. RECREATE: Drop and Recreate Mapped Objects

According to official documentation, `SchemaAction.RECREATE` **drops and recreates existing tables and UDTs that the application knows it uses**. Tables/UDTs not configured in the application **are not dropped by this action**.

Using the example in Section 2:

```text
Before startup:
schema_lab
  orders_by_id                [mapped, has data]
  orders_by_customer_month    [mapped, may have data]
  legacy_audit                [unmapped, has data]

SchemaAction.RECREATE
  DROP orders_by_id
  DROP orders_by_customer_month
  CREATE orders_by_id
  CREATE orders_by_customer_month

After successful startup:
  orders_by_id                [table exists, old data lost]
  orders_by_customer_month    [table exists, old data lost]
  legacy_audit                [table exists, data preserved]
```

These `DROP` and `CREATE` lines are a **logical model** to illustrate the action's scope, not an exact log transcript or guaranteed DDL ordering for a specific Spring Data version. When UDTs and dependency constraints exist, the actual process may involve UDT/index operations and can fail partway through.

### Data Consequences to Remember

- **Data loss on mapped tables:** `DROP TABLE` removes the table along with all rows inside, and `CREATE TABLE` creates an **empty** table with the same name.
- **Unmapped tables are not dropped by RECREATE:** `legacy_audit` remains in the keyspace with its existing data, unless affected by other tasks.
- **No automatic data migration:** rows from `orders_by_id` are not copied to the new definition, even if columns and table names did not change.
- **Entity changes can yield different outcomes:** if you rename the table in `@Table` from `orders_by_id` to `orders_current`, the old name is no longer in the mapped set; `RECREATE` will create the new table, but will not automatically consider the old table for dropping.

For example, after `RECREATE` finishes:

```sql
SELECT *
FROM schema_lab.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;

SELECT *
FROM schema_lab.legacy_audit
WHERE audit_id = 33333333-3333-3333-3333-333333333333;
```

The first query is expected to have no old rows; the second query is expected to still return the audit row. This conclusion holds when the lab starts in the exact state described and no other writer re-inserts data after the schema action runs.

## 5. RECREATE_DROP_UNUSED: Drops Unmapped Tables Too

`SchemaAction.RECREATE_DROP_UNUSED` has a broader scope: it **drops all tables and UDTs in the target keyspace**, then **recreates only the tables/UDTs known to the application**. The word "unused" is misleading: it does not mean Spring only deletes tables "verified to have no users"; here it means **objects outside the current application's mapping metadata**.

With the same example:

```text
Before startup:
schema_lab
  orders_by_id                [mapped, has data]
  orders_by_customer_month    [mapped, may have data]
  legacy_audit                [unmapped, has data]

SchemaAction.RECREATE_DROP_UNUSED
  DROP orders_by_id
  DROP orders_by_customer_month
  DROP legacy_audit
  CREATE orders_by_id
  CREATE orders_by_customer_month

After successful startup:
  orders_by_id                [table exists, empty]
  orders_by_customer_month    [table exists, empty]
  legacy_audit                [table gone, data lost]
```

**Two levels of data loss:**

1. Data in **every table mapped by the application** is wiped because those tables are dropped and recreated.
2. Data in **unmapped tables** is also wiped because those tables are dropped and **not recreated**.

If a table is used exclusively by **service B**, but service A and service B share the same keyspace, service A running `RECREATE_DROP_UNUSED` can delete B's table even though A's source code never mentions it. That is why this mode is only suitable for test keyspaces with strictly controlled ownership and deletion scope.

Never interpret `RECREATE_DROP_UNUSED` as "clean up only leftover tables and preserve data in tables still in use." **Every recreated table loses its data**, including actively used tables.

## 6. Comparison Table of DROP Scope and Post-Recreation Outcome

Assuming only this application runs the schema action, the DDL completes successfully, and no other automatic restore/seed mechanism runs:

| Initial Object | Has Mapping Metadata? | After `RECREATE` | After `RECREATE_DROP_UNUSED` |
|---|---|---|---|
| `orders_by_id` | Yes | Table recreated; **old data lost** | Table recreated; **old data lost** |
| `orders_by_customer_month` | Yes | Table recreated; **old data lost** | Table recreated; **old data lost** |
| `legacy_audit` | No | Table and data preserved | **Table dropped**, not recreated |
| A UDT annotated with `@UserDefinedType` and scanned | Yes | Dropped/recreated if in managed set | Dropped/recreated |
| A UDT in the keyspace unknown to the app | No | Outside the action's DROP scope | Targeted for dropping |
| Table in a **different keyspace** | Outside target keyspace | Outside the action's scope | Outside the action's scope |
| The **target keyspace** itself | Not a table/UDT | Not proactively `DROP KEYSPACE`d by this action | Not proactively `DROP KEYSPACE`d by this action |

**Boundary point:** the described behavior operates within **the keyspace managed by the application**, not cluster-wide. `RECREATE_DROP_UNUSED` scans tables/UDTs inside **that keyspace**, rather than wiping every Cassandra keyspace.

Do not overgeneralize this into a guarantee that all other objects—such as materialized views, roles, functions, or security policies—are treated identically. Spring Data Cassandra documents schema actions primarily for **tables and UDTs**. Indexes attached to a dropped table may vanish when the table is dropped; other objects and dependency relationships must be checked against your Cassandra version, actual DDL, and permissions.

## 7. UDTs, Indexes, and Dependencies: Scope Goes Beyond Data Rows

### 7.1. User-Defined Types

Cassandra supports **UDTs** to group fields into a single CQL data type. Spring Data can recognize Java classes annotated with `@UserDefinedType`:

```java
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address")
public class ShippingAddress {
    private String street;
    private String city;

    // Add constructors and getters/setters.
}
```

A conceptually corresponding CQL definition:

```sql
CREATE TYPE schema_lab.shipping_address (
    street text,
    city text
);
```

If this UDT belongs to the set managed by Spring, both `RECREATE` and `RECREATE_DROP_UNUSED` may drop and recreate it. If there is a `legacy_metadata` UDT managed by another tool and unknown to Spring, **`RECREATE` does not target it**, whereas **`RECREATE_DROP_UNUSED` can drop it** within the keyspace.

UDTs can be used as column types in tables; `DROP TYPE` operations are governed by dependencies. Do not assume deletion will always succeed if views, tables, or other types still reference that object. In a learning environment, avoid complex dependency chains when observing the basic behavior of the two actions.

### 7.2. Indexes and Other Schema Objects

When `DROP TABLE` executes, data and structures attached to the table can be removed, including indexes belonging to that table. If mappings declare indexes, Spring may recreate them according to the mapping definition within what the mechanism supports. However, do not assume every manually created index or every Cassandra feature is automatically restored after `CREATE TABLE`.

Example:

```sql
CREATE INDEX IF NOT EXISTS orders_status_idx
ON schema_lab.orders_by_id (order_status);
```

If `orders_by_id` is dropped and recreated, the application must verify whether required indexes were recreated. **`CREATE TABLE` does not imply recreating every auxiliary structure that previously existed**.

For critical queries, prioritize designing tables around **partition keys and clustering keys**; a new index does not replace evaluating data distribution, cardinality, and CQL access patterns.

## 8. Spring Boot Configuration for a Test Keyspace

In **Spring Boot 3.x/4.x** versions integrating the corresponding property, the configuration key is **`spring.cassandra.schema-action`**. Example profile strictly for a lab environment:

```yaml
# application-schema-lab.yml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: schema_lab
    schema-action: RECREATE
```

Changing the last line to `RECREATE_DROP_UNUSED` changes the deletion scope as described in Section 5. **This is not a recommended production configuration**.

The application must select the right keyspace (`schema_lab`), the right DC, and hold DDL privileges if the schema action is to execute. If it cannot `DROP` or `CREATE`, initialization may fail; whether an operation executed before the failure is rolled back is not guaranteed.

### Recommended Configuration When Data Must Be Preserved

```yaml
# application-prod.yml
spring:
  cassandra:
    contact-points: cassandra-1.internal,cassandra-2.internal
    local-datacenter: dc1
    keyspace-name: orders_prod
    schema-action: NONE
```

With `NONE`, the application does not instruct the schema action mechanism to automatically drop/create tables and UDTs. Schema changes are performed through a controlled migration process using CQL or appropriate operational tooling. Setting `NONE` **does not prevent** other code from explicitly issuing `DROP TABLE` via `CqlSession`, custom startup scripts, or admin tools; it only controls this specific schema management mechanism.

In some older Spring Boot versions, the property prefix was **`spring.data.cassandra.*`**. Verify the exact dependency version and property metadata in your project instead of copying blindly across versions.

### Configuring via Java

When using Spring Data Cassandra configuration based on `AbstractCassandraConfiguration`, you can override the method:

```java
import org.springframework.data.cassandra.config.SchemaAction;

// Inside a configuration class extending AbstractCassandraConfiguration:
@Override
public SchemaAction getSchemaAction() {
    return SchemaAction.NONE;
}
```

If changing `NONE` to `RECREATE` or `RECREATE_DROP_UNUSED`, restrict it strictly to an explicit test configuration. When using Spring Boot auto-configuration, overriding the Java method is usually unnecessary; manage schema actions via properties/profiles to avoid overlapping configuration sources.

## 9. An Experiment Illustrating Both Actions

The goal of this experiment is **observing the difference**, not updating a real database.

### Setup

1. Use a dedicated Cassandra instance for the lab and the `schema_lab` keyspace.
2. Create the three tables from Section 2; ensure only `orders_by_id` and `orders_by_customer_month` have entities recognized by Spring.
3. Seed at least one row in `orders_by_id` and `legacy_audit`.
4. Record the list of tables and sample data with read queries.
5. Run the test application with `schema-action: RECREATE` and **do not let any other application write to the keyspace concurrently**.

Commands to inspect tables before and after:

```sql
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'schema_lab';
```

Check rows by key using `SELECT ... WHERE <primary-key> = ...` queries as written in Section 4. Losing data in `orders_by_id` while preserving the row in `legacy_audit` is the expected outcome if the lab assumptions hold.

### Second Run on a Freshly Seeded Lab Keyspace

1. Recreate test data in the three tables, since mapped tables were reset on the first run.
2. Stop the previous test application; launch only the variant using `schema-action: RECREATE_DROP_UNUSED`.
3. Inspect `system_schema.tables` and run the read queries.

Expected result: `orders_by_id` and `orders_by_customer_month` exist as new empty tables; `legacy_audit` **no longer exists**. `SELECT ... FROM schema_lab.legacy_audit` no longer succeeds because the table was dropped.

Observed comparison:

| Before Schema Action | After `RECREATE` | After `RECREATE_DROP_UNUSED` |
|---|---|---|
| 2 mapped tables + 1 unmapped table | 2 empty mapped tables + 1 unmapped table with data intact | 2 empty mapped tables; unmapped table gone |
| `orders_by_id` has rows | Old rows lost | Old rows lost |
| `legacy_audit` has rows | Rows preserved | Both table and rows lost |

Each run should start **independently from a known initial state**. If you run `RECREATE_DROP_UNUSED` right after `RECREATE` without re-seeding, the result will still show `legacy_audit` dropped, but you will not be able to tell which run wiped `orders_by_id`.

## 10. Commonly Overlooked Data-Loss Scenarios

### 10.1. Renaming an Entity or Table Name

Initially:

```java
@Table("orders_by_id")
public class OrderById {
    // ...
}
```

Later changed to:

```java
@Table("orders_current")
public class OrderCurrent {
    // ...
}
```

If the application no longer recognizes `orders_by_id` while the keyspace still holds the old table:

- With **`RECREATE`**, `orders_current` is created from the new mapping; `orders_by_id` is outside the mapped set and remains unless touched by another operation.
- With **`RECREATE_DROP_UNUSED`**, `orders_by_id` is dropped because it is no longer in the mapping set; `orders_current` is created empty.

There is no automatic **"rename table and keep rows"** behavior. Changing how data is organized by partition key or clustering key usually requires designing a new table and migrating/backfilling data.

### 10.2. Misconfigured Entity Package Scanning

If `OrderById` is accidentally moved outside component/entity scanning scope:

- `RECREATE` no longer targets that table as a known table.
- `RECREATE_DROP_UNUSED` still scans existing tables in the keyspace to drop them, while lacking metadata to recreate the missed table.

This is a particularly dangerous failure mode: **changing Java package scan scope can alter which data is deleted**, even though nobody touched any CQL.

### 10.3. Multiple Services Sharing a Keyspace

Service A manages `orders_by_id`, service B manages `invoices_by_id`; both connect to the same keyspace. If A runs `RECREATE_DROP_UNUSED`, `invoices_by_id` is absent from A's mappings and risks being dropped. The fact that B is actively using its repository **does not protect** the table from A's DDL.

Even `RECREATE` is unsuitable for a live system: if service A recreates `orders_by_id`, other services can observe the table temporarily missing and data disappearing.

### 10.4. Repeated Restarts

A schema action does not "remember that it already ran yesterday." If the active profile keeps `RECREATE`, each time the application initializes the schema mechanism it can drop and recreate tables again. Data written after the previous startup **can be wiped on the next restart**.

Similarly, `RECREATE_DROP_UNUSED` can repeatedly wipe tables created by other services between restarts.

### 10.5. Having Replicas Does Not Prevent Data Loss

Replication factor and consistency levels govern how data is read and written across replicas; **they do not turn a valid `DROP TABLE` into a data-preserving operation**. Once table-dropping DDL is applied in the cluster, data replicas of that table are affected too. You cannot recover dropped rows simply by raising `LOCAL_ONE` to `LOCAL_QUORUM` after the table has been dropped.

Depending on Cassandra configuration, pre-DDL snapshots/backups may exist; recoverability depends on **having a valid backup, a tested restore procedure, and retention settings**. There is no automatic rollback by default for `RECREATE`.

## 11. Why Is CREATE_IF_NOT_EXISTS Not a Migration?

A common question: "If I need to add a column, why not choose `CREATE_IF_NOT_EXISTS` instead of `RECREATE`?"

Suppose `orders_by_id` already exists, and a `shipping_note` field is added to the Java entity. With `CREATE_IF_NOT_EXISTS`, the table name already exists so table creation is skipped. **The `shipping_note` column does not appear automatically** just because the entity changed.

Small, compatible changes can use an explicit CQL migration:

```sql
ALTER TABLE schema_lab.orders_by_id
ADD shipping_note text;
```

This adds the column without dropping the entire table. Still, it remains a distributed schema change; you must consider schema agreement, client compatibility, and rollout sequencing. Not every change is a simple `ALTER TABLE`: **partition keys and clustering keys cannot be arbitrarily modified while keeping existing data in place**. When changing access patterns or primary keys, you need to create a new table, backfill, and shift traffic under control.

Purpose comparison:

| Need | Appropriate Approach |
|---|---|
| Create tables for the first time in an empty keyspace | `CREATE` or CQL migration |
| Run labs/tests and intentionally reset mapped tables to empty | `RECREATE` in an isolated keyspace |
| Completely wipe tables/UDTs in a lab keyspace and rebuild only the mapped set | `RECREATE_DROP_UNUSED` in an isolated keyspace |
| Preserve data and add an optional column | Controlled `ALTER TABLE ... ADD` migration |
| Change partition/clustering key | Create new table, backfill, switch reads/writes |
| Production with live data | `NONE` + migration process, backups, and change approval |

`CassandraTemplate`, repositories, and `CqlSession` can all query data, but none replace migration planning. An efficient read path still depends on partition keys, clustering, paging, consistency, and query-driven table design.

## 12. Deploying Controlled Schema Changes Instead of DROP

For a table whose data must be preserved, a reference workflow:

1. **Clarify the requirement:** simple column addition or a change to the query model/primary key?
2. **Inspect the actual schema:** check DDL for keyspaces, tables, indexes, and UDTs; identify all services sharing them.
3. **Assess compatibility:** can old and new application versions coexist with the transitional schema?
4. **Plan data handling:** verified backup/snapshot; if creating a new table, include backfill and reconciliation steps.
5. **Test the migration:** run in an environment with representative data/load, measuring duration and checking errors.
6. **Deploy in sequence:** create the required schema first, then deploy code capable of reading/writing the new model, then shift traffic.
7. **Observe:** monitor schema agreement, CQL errors, latency, tombstones, compaction, and query results.
8. **Decommission the old table last:** only after confirming old readers/writers have stopped and data is verified.

Moving from `orders_by_id` to `orders_by_customer_month` to optimize list queries is **an additive data design**. The workflow typically includes creating the new table, syncing new writes to both tables, backfilling historical data, and comparing counts/results per partition. `RECREATE_DROP_UNUSED` performs none of that backfill work.

In distributed Cassandra, running DDL must be coordinated so nodes and applications have time to converge on the new schema. Never let each microservice instance run `RECREATE` during a multi-replica deployment: concurrent startups can cause DDL errors, transient query failures, and repeated data loss.

## 13. Inspecting Keyspaces and Objects Before/After Changes

To determine which objects currently exist, you can query CQL metadata:

```sql
-- Tables in a specific keyspace
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'schema_lab';

-- User-defined types in the keyspace
SELECT type_name
FROM system_schema.types
WHERE keyspace_name = 'schema_lab';

-- Declared indexes
SELECT table_name, index_name
FROM system_schema.indexes
WHERE keyspace_name = 'schema_lab';
```

In `cqlsh`, you can view exact DDL:

```sql
DESCRIBE KEYSPACE schema_lab;
DESCRIBE TABLE schema_lab.orders_by_id;
```

`DESCRIBE` is a `cqlsh` utility, whereas `system_schema.*` are Cassandra metadata tables queryable via CQL. Listing tables **does not prove whether row data is intact or lost**; pick sample primary keys and read them back with `SELECT` queries.

If an application ran the wrong schema action, first identify **which keyspace**, **which tables/UDTs**, **which deployment/profile**, **startup timestamps**, and **which backups/snapshots exist**. Re-enabling a destructive schema action or restarting more instances before knowing the current state can make investigation harder. Recovery must rely on verified backups or replayable data sources using tested procedures; running `CREATE TABLE` alone only creates an empty structure.

## 14. True and False Statements to Remember

| Statement | Assessment and Explanation |
|---|---|
| "`RECREATE` updates the schema while preserving rows." | **False.** It drops and recreates mapped tables, so existing data is lost. |
| "`RECREATE_DROP_UNUSED` only deletes unused tables." | **False.** It drops both mapped and unmapped objects, then recreates only mapped ones. |
| "A table without `@Table` is safe under every action." | **False.** `RECREATE_DROP_UNUSED` can still drop that table in the keyspace. |
| "`RECREATE_DROP_UNUSED` wipes the entire cluster." | **False.** The action's main scope is tables/UDTs inside the target keyspace. |
| "If the Java entity didn't change, restarting won't lose data." | **False** if `RECREATE` remains configured; the next startup can drop/recreate again. |
| "`CREATE_IF_NOT_EXISTS` will add missing columns." | **False.** It keeps the existing schema and does not perform migrations. |
| "RF=3 automatically restores a table after DROP." | **False.** Replication does not replace backups or migrations. |
| "`NONE` is the sensible choice when managing migrations externally." | **True.** It disables automatic table/UDT creation and deletion by `SchemaAction`. |

## 15. Scenario Exercises with Answers

**Scenario 1.** Keyspace `schema_lab` contains `orders_by_id` and `legacy_audit`. The application maps only `orders_by_id`. Both tables hold data. When starting with `RECREATE`, which table loses data?

**Answer:** `orders_by_id` is dropped and recreated, losing its old data. `legacy_audit` is unmapped and therefore outside `RECREATE`'s drop scope.

**Scenario 2.** Keeping the same schema, switch to `RECREATE_DROP_UNUSED`. Which tables remain after startup succeeds?

**Answer:** `orders_by_id` is recreated empty; `legacy_audit` is dropped and not recreated because it has no mapping.

**Scenario 3.** A deployment accidentally scans zero `@Table` classes, while the keyspace holds dozens of tables managed by multiple services. What is the biggest risk with `RECREATE_DROP_UNUSED`?

**Answer:** the action can drop all tables and UDTs in the keyspace and recreate virtually nothing because the discovered metadata set is empty. This is why this mode must never be used on shared keyspaces.

**Scenario 4.** Need to add `shipping_note` to a table holding production data. Should you switch `SchemaAction` to `RECREATE` for a single restart?

**Answer:** no. You need an `ALTER TABLE ... ADD` migration (where appropriate), compatible Java mappings, and result verification. `RECREATE` will wipe the table's data.

**Scenario 5.** Switched off `RECREATE_DROP_UNUSED` and changed it to `NONE` after a table was dropped. Does the old data come back immediately?

**Answer:** no. `NONE` only prevents future automatic schema operations from this mechanism. Dropped data must be restored from backups/snapshots or rebuilt from another source.

## 16. Pre-Flight Checklist Before Setting SchemaAction

1. **Does the keyspace hold real data?** Is losing every row in dropped tables acceptable?
2. **Who owns the keyspace?** Do other services, tools, or teams manage tables/UDTs in it?
3. **Have mappings been checked?** Which `@Table` and `@UserDefinedType` classes are actually scanned?
4. **Is the scope understood?** `RECREATE` affects the mapped set; `RECREATE_DROP_UNUSED` affects all tables/UDTs in the keyspace.
5. **Are restarts automated?** Each startup can re-run the action and wipe data written since the previous boot.
6. **Are backups and restores tested?** Replication/CL do not replace backups.
7. **Are there dependent indexes or UDTs?** Have drop/recreate behavior and schema-change order been checked?
8. **Is data migration needed?** To preserve rows, use proper migrations instead of drop/recreate modes.
9. **What config does the app actually use?** Check active profiles, keyspace, `spring.cassandra.schema-action`, or Java overrides.
10. **Verified with metadata and data?** Inspect `system_schema`, DDL, and keyed `SELECT` queries before and after in the lab.

Two easy formulas to remember:

- **`RECREATE` = drop and recreate tables/UDTs managed by the app → loses data in that group; unmapped objects are normally preserved.**
- **`RECREATE_DROP_UNUSED` = drop all tables/UDTs in the target keyspace → recreate only the app-managed set → loses data in both mapped and unmapped tables.**

In Spring Data Cassandra, reserve these two modes strictly for **resetting disposable environments**. For distributed data you need to keep, combining `SchemaAction.NONE` with a controlled schema migration plan, query-driven table design, and consistency verification is the appropriate operational choice.

## References

- [Spring Data Cassandra — Schema Management](https://docs.spring.io/spring-data/cassandra/reference/cassandra/schema-management.html): semantics of `NONE`, `CREATE`, `CREATE_IF_NOT_EXISTS`, `RECREATE`, `RECREATE_DROP_UNUSED`, and managed tables and UDTs.
- [Spring Data Cassandra — SchemaAction API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/config/SchemaAction.html): enum description and keyspace-level operation scope.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.cassandra.schema-action` and other Cassandra connection properties.
