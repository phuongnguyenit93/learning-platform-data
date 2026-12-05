# Creation Order for UDTs, Tables, and Indexes

A **Spring Data Cassandra** application can use entity mapping, `CassandraRepository`, `CassandraTemplate`, and CQL queries to access Apache Cassandra. However, before data can be read or written, the **CQL schema** must exist and its components must be created in **exact dependency order**.

When a table has a column of a **User-Defined Type (UDT)**, Cassandra needs that type defined before creating the table. When creating a **secondary index**, Cassandra needs the target table and column to already exist. Without the keyspace, neither types, tables, nor indexes can be created in the desired namespace.

This lesson focuses on the rule:

**Keyspace → base UDTs → dependent UDTs → tables → indexes → load data and consume from the application.**

That is the order for **greenfield deployment from an empty state**. When upgrading a live system, multiple migration and backfill waves may be needed, yet dependency relationships among CQL objects must still be respected.

After this lesson, you will be able to:

- Draw the dependency graph across keyspaces, nested UDTs, tables, and indexes.
- Write a set of CQL schema creation scripts that apply cleanly in order.
- Explain why `IF NOT EXISTS` is not equivalent to checking schema compatibility.
- Know when to use a secondary index versus when a query-driven table is needed.
- Map UDTs and tables in Spring Data Cassandra without relying on startup to auto-repair schemas.
- Design migrations, verify schema agreement, handle deployment errors, and evolve schemas that already contain data.

## 1. Three Concepts to Distinguish

| Concept | Role | Depends On |
| --- | --- | --- |
| **UDT (`CREATE TYPE`)** | Defines a CQL type containing named fields, e.g., session location | Keyspace; may depend on other UDTs |
| **Table (`CREATE TABLE`)** | Stores Cassandra rows, with partition key, clustering columns, and data columns | Keyspace and every UDT referenced in columns |
| **Index (`CREATE INDEX`)** | Adds a column-based access path for certain supported query forms | Table, target column, index type supported by Cassandra version |

A UDT is a **data type**, not a table. Creating a UDT does not create standalone rows to query. If you want to find all sessions at the same `building`, having a `building` field inside a UDT does not automatically create an index or table keyed by `building`.

Nor is an index a primary key. The table's **partition key** still governs how Cassandra distributes data; an index adds column-lookup capability under a specific mechanism and carries its own cost.

### Running Example: Course Schedule

A learning platform needs an API:

```text
GET /tenants/{tenantId}/courses/{courseId}/sessions
```

The API returns a course's sessions ordered by time, optionally displaying location (building, room) and status. We design:

- `geo_point`: UDT storing latitude/longitude coordinates.
- `session_location`: UDT storing campus, building, room, and `geo_point`.
- `sessions_by_course`: table with partition key `(tenant_id, course_id)`, clustering keys `(starts_at, session_id)`, and column `location` of type `session_location`.
- `sessions_by_course_status_idx`: an **optional index** on `status`, deployed only if query requirements and the Cassandra version genuinely justify it.

Dependency diagram:

```mermaid
flowchart TD
    K["Keyspace learning"] --> G["UDT geo_point"]
    G --> L["UDT session_location"]
    K --> L
    L --> T["Table sessions_by_course"]
    K --> T
    T --> I["Index on status (optional)"]
    T --> A["Data + Spring Data repositories"]
    I -. "Only when query needs it and verified" .-> A
```

If `session_location` is created before `geo_point`, CQL lacks the `geo_point` type. If the table is created before `session_location`, CQL lacks the type for the `location` column. If the index is created before the table or before the table has the `status` column, the index has no target to attach to.

## 2. Step 0: Verify the Right Cluster, Version, and Keyspace

Before changing any schema, know **which cluster you are connecting to**. Each environment—local, test, staging, and production—should have independently controlled keyspaces and credentials.

Verify:

1. The actual Apache Cassandra version and supported index features. In open-source Apache Cassandra, **SAI (Storage-Attached Indexing) is integrated in Cassandra 5.0**; on older releases such as 4.1, do not use the same SAI syntax unless your distribution specifically supports it.
2. Keyspace name, datacenter, and replication policy.
3. Type/table/index creation privileges on the migration account.
4. Which objects already exist in the schema; never assume the environment is empty.
5. Current load and deployment timing if creating an index on a table that already holds significant data.

### Create the Keyspace Before Child Objects

Example for **single-node local development**:

```sql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

In multi-node/multi-datacenter production, you must choose `NetworkTopologyStrategy` and replication factors matching the real topology, rather than copying RF=1 from local.

The keyspace is the naming scope for UDTs, tables, and indexes alike. Using qualified names like `learning.geo_point` and `learning.sessions_by_course` in scripts reduces reliance on `USE learning` or a tool's active default keyspace.

> **Note:** `CREATE KEYSPACE IF NOT EXISTS` only avoids an error when the keyspace already exists. It does not compare the existing replication policy against your desired configuration. In a production migration, still inspect the actual schema and decide how to handle differences.

## 3. Step 1: Create Base UDTs

A UDT describes a group of attributes that belong together semantically. Here, a campus location includes coordinates:

```sql
CREATE TYPE IF NOT EXISTS learning.geo_point (
    latitude double,
    longitude double
);
```

`geo_point` has two `double` fields. This type only describes a data structure; it **does not create coordinates for every course** and has no partition key.

### When Should You Use a UDT?

A UDT can fit a small structured value—such as a shipping address, session location, or instructor contact—when the application typically reads and writes it as part of a row.

Do not use a UDT as a substitute for a separate table when storing an **unboundedly growing** collection of elements. For example, storing millions of sessions inside a UDT collection on one row makes reads and writes increasingly unwieldy; instead, design a table with clustering columns.

### Frozen UDTs and Update Implications

In the next example, we use `frozen<...>` for nested UDTs and table columns. `frozen` treats the UDT value as **a single unified value** where declared, which fits when location details are usually read and written together.

For a `frozen<session_location>` column, changing a sub-field such as `room` typically requires rewriting **the entire UDT value** for that column; do not assume individual fields can be updated independently like regular columns. Detailed rules for frozen/non-frozen UDTs depend on the CQL version, so choices must align with the deployed Cassandra version.

## 4. Step 2: Create UDTs That Depend on Earlier UDTs

Now create `session_location`, whose `point` field uses the `geo_point` type just created:

```sql
CREATE TYPE IF NOT EXISTS learning.session_location (
    campus text,
    building text,
    room text,
    point frozen<geo_point>
);
```

Because both types belong to the `learning` keyspace, the `point` field can reference `geo_point` by name within the keyspace scope. A dependent UDT must be created **after** the UDT it uses.

Correct order:

```text
1. CREATE TYPE learning.geo_point
2. CREATE TYPE learning.session_location
```

Wrong order:

```text
1. CREATE TYPE learning.session_location  -- references geo_point before it exists
2. CREATE TYPE learning.geo_point
```

### Building a Dependency Graph with Multiple UDTs

A system might have:

```mermaid
flowchart LR
    G["geo_point"] --> L["session_location"]
    P["phone_number"] --> C["contact_details"]
    L --> T["sessions_by_course"]
    C --> T
```

Here, `geo_point` and `phone_number` can be created independently first; `session_location` and `contact_details` can be created once their underlying types exist; the table waits for all UDTs it references.

This is a **topological order** of a directed graph. Do not order by filename, class name, or alphabetical order unless they reflect dependencies. Assign migration versions along this graph so replaying on a clean cluster yields deterministic results.

### Why Not Rename Fields Arbitrarily?

A UDT is part of the **CQL data contract**. Both Java mappings and existing tables depend on its field names and types. An `ALTER TYPE` operation affects every place using that UDT across the keyspace, not just a single repository.

Choose clear names upfront and establish compatibility plans when evolving schemas. Adding a field is generally easier to handle than changing the meaning of an existing field.

## 5. Step 3: Create Tables Once UDTs Are Ready

Table serving course session queries:

```sql
CREATE TABLE IF NOT EXISTS learning.sessions_by_course (
    tenant_id uuid,
    course_id uuid,
    starts_at timestamp,
    session_id uuid,

    title text,
    status text,
    location frozen<session_location>,

    PRIMARY KEY ((tenant_id, course_id), starts_at, session_id)
) WITH CLUSTERING ORDER BY (starts_at ASC, session_id ASC);
```

Reading the schema:

- `(tenant_id, course_id)` is the **composite partition key**. One tenant/course identifies the set of sessions to read.
- `starts_at` and `session_id` are **clustering columns**, determining row ordering and identity inside the partition.
- `title` and `status` are regular columns.
- `location` has type `frozen<session_location>`. If the `session_location` UDT has not been created yet, this `CREATE TABLE` statement cannot be processed validly.

### The Primary Query Already Has a Good Access Path

```sql
SELECT starts_at, session_id, title, status, location
FROM learning.sessions_by_course
WHERE tenant_id = ? AND course_id = ?;
```

Cassandra can locate the exact logical partition from the composite key. This is the primary read pattern the table was designed for, requiring no secondary index.

You can bound the time range using the clustering column:

```sql
SELECT starts_at, session_id, title, location
FROM learning.sessions_by_course
WHERE tenant_id = ? AND course_id = ?
  AND starts_at >= ? AND starts_at < ?;
```

Clustering range predicates must follow clustering order and CQL rules. Use driver paging if a course has many sessions instead of loading everything into application memory.

### Do You Need Another Table If Queries Change Direction?

If a new API asks for "sessions taught by an instructor in a month," the table above does not have an instructor partition key. Do not slap on an index simply because the table already exists. Consider a `sessions_by_instructor_month` table or another read model designed around the actual query.

**UDTs and indexes cannot fix a poorly chosen partition key.** This is a core principle of query-driven Cassandra design.

## 6. Step 4: Create Indexes Once the Table Exists

An index depends on a **specific table** and a **specific column**. You cannot create an index before `sessions_by_course` or `status` exists.

However, **proper dependency order does not mean an index should be created**. First identify queries not served by the table, and evaluate cardinality, data distribution, selectivity, cluster size, read/write ratio, and index type.

### 6.1. Traditional Secondary Index (2i)

For Apache Cassandra versions supporting traditional secondary indexes, illustrative syntax is:

```sql
CREATE INDEX IF NOT EXISTS sessions_by_course_status_2i_idx
ON learning.sessions_by_course (status);
```

This index is created **after** the table. Although the statement may be valid, using 2i on a low-cardinality column such as `status` (e.g., `DRAFT`, `PUBLISHED`) and scanning broadly across many partitions is usually inefficient. Never push a "system-wide report of all published sessions" onto 2i without validating on real data and load.

In some cases 2i behaves better when queries remain bounded by the partition key and data distribution is favorable. 2i performance and limits depend on version and workload; benchmark first.

### 6.2. Cassandra 5.0 Storage-Attached Indexing (SAI)

On **Apache Cassandra 5.0** with SAI support, instead of traditional 2i, you can create an SAI index on the corresponding column:

```sql
CREATE INDEX IF NOT EXISTS sessions_by_course_status_sai_idx
ON learning.sessions_by_course (status)
USING 'sai';
```

**The two `CREATE INDEX` snippets above are alternative illustrations; do not create both indexes on the same column.** Pick the approach suited to your running version, query patterns, and operational requirements.

SAI integrates with SSTable storage and offers a different feature profile than 2i. Even so, SAI is **not a general-purpose full-text search engine**, does not turn Cassandra into an RDBMS with JOINs, and does not eliminate the need for query-driven partition design. Index configuration, indexable data types, and valid `WHERE` predicates must be verified against your **exact version**.

On open-source Apache Cassandra 4.1, do not assume `USING 'sai'` works. Some distributions ship proprietary indexing features; distinguish carefully between your deployed database's docs and upstream Apache Cassandra.

### 6.3. Testing Queries with an Index

Suppose the application wants to filter by status **within a single course**:

```sql
SELECT starts_at, session_id, title
FROM learning.sessions_by_course
WHERE tenant_id = ?
  AND course_id = ?
  AND status = ?;
```

Whether this executes directly and its actual cost depend on the index type and version. Do not assume the CQL is valid in every version or that an index automatically provides an optimal read path. Run the query on a test cluster with the chosen index type, observe execution behavior, and evaluate representative data.

For tables with small session counts per course, reading by the full partition key and filtering a few statuses at the application layer may be acceptable. For high-frequency, high-volume queries, a dedicated `sessions_by_course_status` table may be worth considering.

### 6.4. Index Build Does Not Mean the Application Is Ready

Creating an index on a table that already contains data may require building index structures for existing rows. **Schema agreement** indicates that schema metadata has converged across nodes per Cassandra's protocol; it **does not mean** all indexes have finished building, all data is backfilled, or queries meet target latency.

Before shifting traffic to queries relying on a new index:

1. Verify the index exists in the schema.
2. Verify the index is in a queryable state according to the index type and version's mechanisms/metrics.
3. Test queries against representative real data.
4. Monitor index build load, read latency, write latency, disk/memory usage, and errors.
5. Enable the new read path only once rollout criteria are met.

## 7. Complete Ordered CQL Migration Set

Organize versioned migration files so the exact same schema can be rebuilt from scratch. Example convention:

```text
db/cassandra/
  V001__create_learning_keyspace.cql
  V002__create_geo_point_type.cql
  V003__create_session_location_type.cql
  V004__create_sessions_by_course_table.cql
  V005__create_session_status_index.cql
  V006__seed_demo_sessions.cql
```

`V001`, `V002`, etc. are only a **naming convention**. Spring Data Cassandra does not automatically discover or execute these files. You need a dedicated pipeline or migration runner that supports Cassandra and records which migrations have run.

| Migration | DDL / Activity | Required Precondition |
| --- | --- | --- |
| `V001` | `CREATE KEYSPACE learning` | Running cluster and keyspace creation privileges |
| `V002` | `CREATE TYPE learning.geo_point` | Keyspace `learning` |
| `V003` | `CREATE TYPE learning.session_location` | UDT `geo_point` |
| `V004` | `CREATE TABLE learning.sessions_by_course` | UDT `session_location` and keyspace |
| `V005` | `CREATE INDEX ... ON sessions_by_course` | Target table/column and index-type support |
| `V006` | Seed demo data (appropriate environments only) | Table and mappings ready |

**Do not load demo fixtures into production merely because the file exists.** Seed data must be gated by environment. A production migration suite must separate schema migrations from test/demo fixtures.

### Complete Script for Local Cassandra 5.0

The snippet below demonstrates an executable sequence in a single-node local keyspace, **using Cassandra 5.0's SAI option**:

```sql
-- 1. Keyspace
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

-- 2. Base UDT
CREATE TYPE IF NOT EXISTS learning.geo_point (
    latitude double,
    longitude double
);

-- 3. Dependent UDT
CREATE TYPE IF NOT EXISTS learning.session_location (
    campus text,
    building text,
    room text,
    point frozen<geo_point>
);

-- 4. Table
CREATE TABLE IF NOT EXISTS learning.sessions_by_course (
    tenant_id uuid,
    course_id uuid,
    starts_at timestamp,
    session_id uuid,
    title text,
    status text,
    location frozen<session_location>,
    PRIMARY KEY ((tenant_id, course_id), starts_at, session_id)
) WITH CLUSTERING ORDER BY (starts_at ASC, session_id ASC);

-- 5. Index is optional; include only when the query requirement is verified
CREATE INDEX IF NOT EXISTS sessions_by_course_status_sai_idx
ON learning.sessions_by_course (status)
USING 'sai';
```

**To apply on Cassandra 4.1**, omit the SAI creation statement at the end and only use a version-supported index if truly needed. The keyspace, UDT, and table sections above still demonstrate the exact dependency order.

In production, replace local replication, verify DC names, permissions, access paths, and existing schemas; never copy a local script verbatim onto a cluster serving real data.

### Why Is `IF NOT EXISTS` Not Enough for Migrations?

Suppose `learning.session_location` already exists without the `room` field. Re-running:

```sql
CREATE TYPE IF NOT EXISTS learning.session_location (
    campus text,
    building text,
    room text,
    point frozen<geo_point>
);
```

Cassandra skips the command because the type already exists and **does not alter the type to the new definition**. Likewise, `CREATE TABLE IF NOT EXISTS` does not verify that the primary key or column types match the Java entity; `CREATE INDEX IF NOT EXISTS` does not verify that an existing index uses the desired type or options.

Therefore:

- Use **versioned migrations with an execution history**.
- Inspect the actual schema instead of relying on `IF NOT EXISTS` no-ops.
- Fail deployments explicitly on incompatible differences rather than silently letting the app run against an outdated schema.

## 8. How Does Spring Data Cassandra Participate in This Process?

Spring Data Cassandra maps Java classes to CQL UDTs and tables. Mapping makes queries and reads/writes convenient, but **does not replace the existence ordering of objects in Cassandra**.

### 8.1. Mapping the Base UDT

```java
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("geo_point")
public class GeoPoint {
    private Double latitude;
    private Double longitude;

    // Constructors, getters/setters.
}
```

### 8.2. Mapping the Dependent UDT

```java
import org.springframework.data.cassandra.core.mapping.Frozen;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("session_location")
public class SessionLocation {
    private String campus;
    private String building;
    private String room;

    @Frozen
    private GeoPoint point;

    // Constructors, getters/setters.
}
```

`@UserDefinedType` specifies the UDT name. `@Frozen` represents a frozen UDT value at the exact position required in the mapping. Every class must be scanned/configured by Spring Data and match the CQL schema in the connected keyspace.

### 8.3. Mapping a Table with a Composite Primary Key

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class CourseSessionKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "course_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID courseId;

    @PrimaryKeyColumn(name = "starts_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant startsAt;

    @PrimaryKeyColumn(name = "session_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID sessionId;

    // Constructors, getters/setters, equals, hashCode.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Frozen;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("sessions_by_course")
public class CourseSession {

    @PrimaryKey
    private CourseSessionKey key;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    @Frozen
    @Column("location")
    private SessionLocation location;

    // Constructors, getters/setters.
}
```

The Java classes above are abbreviated mapping examples; place each in its own file and add required constructors and accessors. `Instant` maps to CQL `timestamp` per your Spring Data and driver version's capabilities. Do not assume the schema is valid merely because Java source compiles.

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseSessionRepository
        extends CassandraRepository<CourseSession, CourseSessionKey> {
}
```

The repository uses mappings to read and write data; it requires keyspaces, types, and tables to already exist when schema generation is disabled. Index-creation CQL is not automatically emitted simply because the application declares a `findByStatus` method.

### 8.4. `SchemaAction`: How to Use It Properly

Spring Data Cassandra supports several schema management modes via `SchemaAction`, typically configured in Spring Boot with `spring.cassandra.schema-action`.

| Mode | General Meaning | Scope to Consider |
| --- | --- | --- |
| `none` / `NONE` | Do not automatically create or drop schema | Recommended when schemas are managed by migrations |
| `create` / `CREATE` | Create schema objects from mapping metadata | Controlled environments; watch out for existing objects |
| `create_if_not_exists` / `CREATE_IF_NOT_EXISTS` | Create if absent; skip existing objects | Convenient for simple bootstrap; does **not** sync old schemas |
| `recreate` / `RECREATE` | Drop and recreate managed objects | Strictly test/dev environments with disposable data |
| `recreate_drop_unused` / `RECREATE_DROP_UNUSED` | Drop more aggressively and rebuild from known metadata | Can cause data loss; do not use casually |

Exact property names and accepted values should be checked against the Spring Boot version in use. `RECREATE` and `RECREATE_DROP_UNUSED` can **drop tables/types and destroy data**.

Spring Data can generate UDTs, tables, and certain index types from annotations (such as `@Indexed` or `@SaiIndexed` in supporting versions). However, when you need production migrations with audit history, explicit dependency ordering, specific index options, and pre-rollout CQL review, use **`schema-action: none`** with a versioned CQL pipeline.

Simply adding `@UserDefinedType` in code **does not make the UDT appear** when `schema-action` is `none`. Likewise, mapping annotations will not convert an existing UDT column to another type.

## 9. Modifying UDTs, Tables, and Indexes That Already Hold Data

Creating fresh objects and **upgrading an existing schema** are two different scenarios. Once live data exists, you must account for old code, new code, cluster schema, backfill strategy, and rollback options.

### 9.1. Adding a Field to a UDT

For example, adding `floor` to location:

```sql
ALTER TYPE learning.session_location
ADD floor int;
```

This change is typically compatible if code handles the new field being **absent/null** in older data. Under CQL semantics, UDT values written before the field existed lack a value for the new field; do not treat the field as immediately mandatory.

A sensible sequence:

1. Deploy `ALTER TYPE` before code begins depending on `floor`.
2. Wait for schema agreement and verify the actual definition.
3. Deploy code able to read both old and new UDT values.
4. If historical values are needed by business logic, run a controlled backfill.
5. Enforce required validation in the API only once data and write paths are ready.

Renaming or removing a field requires deeper evaluation since multiple entities/tables may reference it. Never treat `DROP TYPE` as a harmless fix when a UDT is already used in tables.

### 9.2. Adding a Regular Column to a Table

```sql
ALTER TABLE learning.sessions_by_course
ADD presenter_name text;
```

Old code unaware of `presenter_name` can normally continue running; new code must accept `null` for existing rows. This illustrates **expand first, switch code later**.

Conversely, if you need to change the partition key, Cassandra does not allow treating it as a minor annotation edit or simple migration. You must create a **new table** with the new key, write/backfill data, and switch read queries.

### 9.3. Modifying an Index

Depending on index type and version, changing options, type, or target may require **dropping and recreating** it. For SAI, Apache Cassandra documentation describes modifying indexes via drop/recreate rather than an arbitrary `ALTER INDEX` statement as in relational databases.

Pay special attention to:

- Building/rebuilding an index on a large table can consume heavy CPU, disk, and I/O and hurt latency.
- Dropping an index while the application still relies on that query can fail requests or force read-path changes.
- Replacing 2i with SAI requires verifying target-version SAI support and planning a controlled cutover—not merely swapping CQL statements between restarts.

### 9.4. Tearing Down Schema: Reverse Dependency Order

In a **test environment with disposable data**, if intentionally tearing down the entire example model, the reverse dependency order is:

```text
1. Stop code/queries still using the model.
2. DROP INDEX on the table.
3. DROP TABLE depending on the UDT.
4. DROP TYPE session_location.
5. DROP TYPE geo_point.
6. Only consider DROP KEYSPACE last if removing everything.
```

Example **data-destroying** commands (strictly to illustrate dependencies; do not run in production):

```sql
DROP INDEX IF EXISTS learning.sessions_by_course_status_sai_idx;
DROP TABLE IF EXISTS learning.sessions_by_course;
DROP TYPE IF EXISTS learning.session_location;
DROP TYPE IF EXISTS learning.geo_point;
```

Other objects in the same keyspace may hold additional dependencies; inspect actual references before running. Cassandra rejects dropping a UDT still referenced by another table or UDT. `DROP TABLE` deletes table data; `DROP KEYSPACE` destroys everything inside the keyspace. Never treat "we can re-run `CREATE`" as a backup or recovery strategy.

## 10. Schema Agreement and Step-by-Step Verification

Cassandra is distributed, so schema metadata must propagate to all nodes. When executing multiple DDL statements sequentially, the migration runner must ensure **each prerequisite step is fully recognized** before executing the next step.

A common failure scenario:

```text
Node A has applied CREATE TYPE geo_point
Node B still holds old metadata

Pipeline immediately sends CREATE TYPE session_location to Node B
=> May fail with unknown type or non-converged schema
```

You need a mechanism to wait for and verify schema agreement via your driver or tooling. Simply adding `sleep 5` is not a reliable guarantee on multi-node clusters or under heavy load.

### Inspecting with `cqlsh`

After migrating, you can use **`cqlsh`** commands:

```sql
DESCRIBE KEYSPACE learning;
DESCRIBE TYPE learning.geo_point;
DESCRIBE TYPE learning.session_location;
DESCRIBE TABLE learning.sessions_by_course;
```

`DESCRIBE` is a `cqlsh` utility, not a business-data `SELECT` sent from a repository. To query system metadata programmatically, Cassandra provides `system_schema` tables, subject to environment scope and permissions.

Example checking that objects exist:

```sql
SELECT type_name
FROM system_schema.types
WHERE keyspace_name = 'learning';

SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'learning';

SELECT index_name, table_name, kind
FROM system_schema.indexes
WHERE keyspace_name = 'learning';
```

These metadata queries verify presence only. They are **not enough** to prove Java mappings are valid, indexes have finished building, or large queries perform well.

### Smoke Test from the Java Driver

The following check can run **after the schema exists** using the Spring Boot-managed `CqlSession`:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.stereotype.Component;

@Component
public class SessionSchemaSmokeCheck {
    private final CqlSession session;

    public SessionSchemaSmokeCheck(CqlSession session) {
        this.session = session;
    }

    public void check(UUID tenantId, UUID courseId) {
        var statement = SimpleStatement.newInstance(
            "SELECT session_id, starts_at, location " +
            "FROM sessions_by_course " +
            "WHERE tenant_id = ? AND course_id = ? LIMIT 1",
            tenantId, courseId
        );
        session.execute(statement);
    }
}
```

This example assumes the default keyspace is `learning`, or you can use the qualified name `learning.sessions_by_course`. A `SELECT` returning zero rows is still useful to confirm the table/columns exist and the CQL is valid; it does not verify business-data correctness.

Do not run smoke checks as an automatic schema migration on every request; they belong in post-deploy verification or properly gated health/readiness checks.

## 11. Why Shouldn't Migrations Depend on Every Application Startup?

Suppose a deployment runs 10 Spring Boot instances. If all 10 instances try to create UDTs, tables, and indexes at startup, several problems readily arise:

- Multiple actors mutate the schema concurrently, causing "already exists" errors or unpredictable outcomes.
- `CREATE_IF_NOT_EXISTS` hides mismatches between the physical schema and desired mappings.
- Building an index on a large table can take time while instances are already taking traffic.
- Old and new code instances with differing mappings accidentally create startup-order dependencies.
- Application accounts must hold unnecessary DDL privileges for everyday traffic.

In production, separate a **migration step** with its own privileges and audit history, executed before new schema-dependent code versions roll out. Applications use `schema-action: none` and an account restricted to functional `SELECT`/`MODIFY` rights. DDL commands are reviewed, tracked, and paired with planned rollback or forward-fix procedures.

Suggested pipeline:

```mermaid
flowchart TD
    A["Build + unit/integration tests"] --> B["Validate CQL migrations and Cassandra version"]
    B --> C["Verify keyspace, permissions, cluster health"]
    C --> D["Apply base UDTs"]
    D --> E["Wait for schema agreement"]
    E --> F["Apply dependent UDTs"]
    F --> G["Wait for schema agreement"]
    G --> H["Apply tables"]
    H --> I["Wait for schema agreement"]
    I --> J["Apply approved indexes"]
    J --> K["Verify index readiness + queries"]
    K --> L["Deploy application / cutover"]
    L --> M["Monitor latency, errors, resources"]
```

In practice, these steps are managed through versioned migrations and deployment workflows; you do not necessarily need a separate CI stage for every tiny DDL statement. What is mandatory is **never breaking dependency order** and never shifting traffic prematurely.

## 12. Testing Migrations Against Real Cassandra

Unit tests for a service cannot verify UDT/table/index creation order. You need integration tests using **real Cassandra**, such as Testcontainers matching the exact target version and CQL scripts rebuilding the schema.

Useful test scenario:

1. Start an isolated test Cassandra instance and create the keyspace.
2. Apply migrations sequentially.
3. Verify UDTs have exact expected names and fields.
4. Verify tables and primary key/clustering order match entities.
5. Verify version-appropriate indexes; wait for readiness if tests query via the index.
6. Write a row with `SessionLocation` containing `GeoPoint` via repository/template.
7. Read it back by partition key, verifying the nested UDT mapped properly.
8. Replay against migration history to confirm steps are not erroneously re-executed, and verify that schema drift is not silently accepted.

### Example Data with UDTs

Once the schema exists, you can insert a session in `cqlsh` or via a prepared statement (CQL literals shown here for illustration):

```sql
INSERT INTO learning.sessions_by_course (
    tenant_id,
    course_id,
    starts_at,
    session_id,
    title,
    status,
    location
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-12-01T09:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'Cassandra and query-driven design',
    'PUBLISHED',
    {
        campus: 'Campus A',
        building: 'B1',
        room: '301',
        point: { latitude: 10.78, longitude: 106.69 }
    }
);
```

Read using the exact partition key:

```sql
SELECT starts_at, session_id, title, status, location
FROM learning.sessions_by_course
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND course_id = 22222222-2222-2222-2222-222222222222;
```

In applications, use prepared statements and bound parameters for UUIDs, timestamps, and UDTs instead of concatenating user input into CQL strings.

**Note:** Testcontainers Cassandra 4.1 can validate UDTs and tables, but cannot validate Apache Cassandra 5.0 SAI. If production uses SAI, index-related integration tests must run on a version/configuration supporting SAI or an equivalent environment.

## 13. Diagnosing Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Unknown keyspace` | Keyspace not yet created, wrong environment targeted, misspelled name | Check connection and run keyspace migration first |
| `Unknown type` when creating another UDT | Referenced UDT does not exist yet | Order UDTs by dependency |
| `Unknown type` when creating a table | `session_location` not yet created or wrong keyspace active | Check UDT and keyspace name |
| `Unknown table` when creating an index | Index ran before `CREATE TABLE` | Run table migration before index migration |
| `Unknown column` in index | Table lacks the indexed column | Inspect actual CQL table; apply `ALTER TABLE` if needed |
| `CREATE INDEX ... USING 'sai'` fails | Cassandra does not support SAI or index config/type is wrong | Check version and exact distribution documentation |
| Migration succeeds, yet Java mapping fails | Existing schema differs from CQL/UDT metadata expected by Java | Compare types/tables/fields and check migration history |
| `IF NOT EXISTS` does not fix old definition | Statement was skipped | Use intentional `ALTER` or compatible migration |
| API fails right after index creation | Index not finished building, unsupported query, or invalid predicate | Check readiness, query, metrics, and cutover |
| Queries slow down after adding index | Unfavorable data distribution/cardinality, multi-partition reads, extra load | Benchmark and consider a query-driven table |
| Dropping UDT is rejected | Another table or UDT still references it | Inspect dependency graph; never drop live data casually |
| App startup tries to alter production schema | Misconfigured `schema-action` or excessive DDL privileges | Move to a separate migration step; use `schema-action: none` |

Handle any DDL error by **inspecting the actual schema and dependencies** before retrying. Never resolve an "unknown type" error by dropping an entire keyspace, and never choose `RECREATE` on a cluster holding real data.

## 14. Design Exercise and Suggested Answers

Suppose the learning platform gets new requirements:

- Add a `contact_info` UDT holding the instructor's phone number and email.
- Add a `contact` column of this type to `sessions_by_course`.
- The API needs to filter sessions by `PUBLISHED` status within a course.
- Production currently runs Cassandra 4.1, with a planned upgrade to 5.0 later.

Answer the following:

1. Which object must be created before using `contact_info` in the table?
2. If `contact_info` has a `phone` field of UDT `phone_number`, what is the order between the two UDTs?
3. If `sessions_by_course` already exists, do you need to recreate it to add `contact`? What CQL statement makes sense?
4. On Cassandra 4.1, can you immediately use `USING 'sai'` in a production migration?
5. If using an index to filter `status`, do you need benchmarks? If you prefer not to use an index, what access options does the app have?
6. Why does `CREATE TABLE IF NOT EXISTS` not confirm that the schema matches Spring Data mappings?
7. When is code allowed to read the `contact` field or rely on a new index?
8. If you later need to remove `contact_info`, why can't you run `DROP TYPE` immediately while a table still uses it?

**Solution outline:**

- Create `phone_number` first, then `contact_info`, then add the column with `ALTER TABLE ... ADD contact frozen<contact_info>` once the UDTs exist; verify schema agreement and backward compatibility with older code.
- Open-source Cassandra 4.1 does not support SAI like Cassandra 5.0, so do not deploy `USING 'sai'` from the 5.0 example. Choose only an index supported by your version and benchmark it. If filtering within a small partition, you can read by partition key and filter in the application; for heavy load, consider a query-driven table.
- Enable code depending on the new field/index only after the migration finishes, the schema/read path is ready, and data satisfies the contract.
- Dropping a UDT requires removing all references in dependent tables/UDTs first, along with a data handling plan.

## 15. Short Pre-Deployment Checklist

- [ ] Verified Cassandra version, keyspace, DC, and replication match the target environment.
- [ ] Mapped the dependency graph across nested UDTs, tables, and indexes.
- [ ] Migrations create **keyspace → base UDTs → dependent UDTs → tables → indexes** in exact order.
- [ ] Never use `IF NOT EXISTS` to mask schema drift.
- [ ] Indexes are created only after verifying query need, version support, and cost.
- [ ] Added checks for schema agreement and index readiness where applicable.
- [ ] Spring Data mappings match the CQL schema, with `schema-action` under control.
- [ ] Tested migrations from both a clean environment and an earlier schema version.
- [ ] Prepared rollout/backfill/rollback or forward-fix plans for changes affecting existing data.
- [ ] Never run arbitrary `DROP`/`RECREATE` in production environments.

## Key Takeaways

**Schema creation order in Cassandra is dictated by dependency relationships among CQL objects.** Keyspaces must exist before UDTs, base UDTs must exist before UDTs referencing them, tables must have all required column types, and indexes require their target table and column.

Spring Data Cassandra assists with `@UserDefinedType`, `@Frozen`, `@Table`, repositories, and `CassandraTemplate`, yet schema generation settings do not replace a versioned production migration process with schema agreement and compatibility checks.

**An index is a query optimization choice, not a mandatory step for every table.** Prioritize partition-key-driven table design; only create 2i or SAI when supported by your version, beneficial to the query, and operationally validated.

### References

- [Apache Cassandra — Data Types and User-Defined Types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html)
- [Apache Cassandra — Data Definition Language](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html)
- [Apache Cassandra — Indexing Concepts](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/indexing-concepts.html)
- [Apache Cassandra — Storage-Attached Indexing](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/indexing/sai/sai-overview.html)
- [Spring Data Cassandra — Schema Management](https://docs.spring.io/spring-data/cassandra/reference/cassandra/schema-management.html)
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
