# Wide-Column Databases and Looking at Data Through CQL Tables

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why Apache Cassandra is classified as a **wide-column database**, and why CQL tables do not behave identically to tables in relational databases.
- Distinguish between **keyspace**, **table**, **partition**, **partition key**, **clustering column**, and regular data columns.
- Read a `CREATE TABLE` statement to determine which data is placed in the same partition, which rows are unique, and the sort order inside a partition.
- Recognize queries that align with the primary key versus queries prone to expensive scans, and understand why tables must be designed around how the application reads data.
- Connect Cassandra's storage model to choices made when using Spring Data Cassandra: entity mapping, repositories, `CassandraTemplate`, and CQL statements.

## 1. In What Sense Is Cassandra a Wide-Column Database?

Apache Cassandra is a distributed database designed to store and access data across multiple nodes, supporting data replication and horizontal scaling. Cassandra is commonly referred to as a **wide-column store** or **column-family database**.

The term *wide-column* is easily misunderstood. It **does not mean** every Cassandra table has to define thousands of columns like an ultra-wide SQL table. A more useful way to think about Cassandra when learning it is:

1. A table's data is divided into multiple **partitions** based on the partition key.
2. Within a partition, **multiple CQL rows** can exist, identified and ordered by clustering columns.
3. Each row stores values for the columns defined in the schema; data columns do not have to be populated in every row.

Consequently, a partition can contain many rows over time or along another ordering dimension. This is the practical origin of the *wide row/partition* concept: a single partition key can hold many related records. However, **partitions must not grow unbounded**; oversized partitions put pressure on reads, writes, memory, and compaction.

Cassandra uses **Cassandra Query Language (CQL)**, whose syntax resembles SQL in statements like `CREATE TABLE`, `INSERT`, and `SELECT`. The similarity lies mainly in **syntax**, whereas data placement and queryability depend on partition keys, clustering columns, and distributed architecture.

### Looking from a CQL Table Down to Physical Data

```text
Keyspace: learning_demo
└── Table: page_views_by_user_day
    ├── Partition (user_id = U1, view_day = 2026-11-25)
    │   ├── Row (viewed_at = 10:05, view_id = V3) -> page_url, device
    │   ├── Row (viewed_at = 09:40, view_id = V2) -> page_url, device
    │   └── Row (viewed_at = 08:30, view_id = V1) -> page_url, device
    ├── Partition (user_id = U1, view_day = 2026-11-26)
    │   └── Row (...)
    └── Partition (user_id = U2, view_day = 2026-11-25)
        └── Row (...)
```

This is a **logical diagram**, not a mapping of one partition onto exactly one machine. Cassandra hashes the partition key into a token to determine data placement in the cluster; *replicas* of a partition can live on multiple nodes depending on the replication strategy. Inside each partition, Cassandra organizes rows by clustering columns.

Compared to relational tables, where the first question is often "how are entities related?", in Cassandra the design question usually starts with "which records does the application need to read together, by what key, and in what order?".

## 2. Components to Recognize in a CQL Table

| Component | Meaning | Design Takeaway |
| --- | --- | --- |
| **Keyspace** | Namespace containing tables and replication configuration. | Analogous to a schema grouping, but also directly tied to data replication. |
| **Table** | Defines columns, data types, primary key, and storage/query options. | One table typically serves a single query pattern or closely related patterns. |
| **Partition** | Group of rows sharing the same partition key value. | Primary unit for routing and accessing data. |
| **Partition key** | One or more columns used to distribute data across nodes. | Choose so queries pinpoint a partition and avoid skewed distribution. |
| **Clustering column** | Primary-key column identifying rows and ordering them inside a partition. | Suitable for time-based, range, or ordered queries. |
| **Regular column** | Column holding business data, outside the primary key. | Does not automatically serve as an efficient filter column. |
| **Static column** | Column with a single value shared across all rows in a partition. | Useful for partition-level attributes; requires a table with clustering columns. |

### Reading `PRIMARY KEY` Syntax Correctly

Parentheses in the primary key change how Cassandra partitions data:

```sql
-- id is the partition key; no clustering column
PRIMARY KEY (id)

-- customer_id is the partition key; order_id is the clustering column
PRIMARY KEY (customer_id, order_id)

-- (customer_id, order_day) together form the partition key;
-- order_id is the clustering column
PRIMARY KEY ((customer_id, order_day), order_id)
```

In the third example, Cassandra computes the partition key from **both** `customer_id` and `order_day`. You cannot treat `customer_id` alone as a complete partition key. All components of the primary key together uniquely identify a CQL row; two writes with the same primary key affect the same row.

An important point: clustering columns **do not determine which node holds the partition**. They determine row identity and ordering **after** the partition has been located.

## 3. Example from a Query Need: Page View History by User and Day

Suppose the system needs to display the **20 most recent page views of a user on a given day**. The application knows `user_id` and the target date, and wants the newest entries first.

This query pattern leads to the design:

- **Partition key**: `(user_id, view_day)` to group page views by user and day.
- **Clustering columns**: `viewed_at` and `view_id` to sort chronologically while distinguishing two page views with the same timestamp.
- **Regular columns**: `page_url` and `device` as the returned payload.

### 3.1. Creating the Keyspace and Table

```sql
-- Example for a single-node test environment; do not apply this
-- replication configuration as a production default.
CREATE KEYSPACE IF NOT EXISTS learning_demo
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE learning_demo;

CREATE TABLE IF NOT EXISTS page_views_by_user_day (
    user_id uuid,
    view_day date,
    viewed_at timestamp,
    view_id uuid,
    page_url text,
    device text,
    PRIMARY KEY ((user_id, view_day), viewed_at, view_id)
) WITH CLUSTERING ORDER BY (viewed_at DESC, view_id DESC);
```

In multi-datacenter environments, configure replication appropriately (typically `NetworkTopologyStrategy`), choosing the replica count based on availability and consistency requirements.

### 3.2. Writing Rows to the Same Partition

```sql
INSERT INTO page_views_by_user_day
  (user_id, view_day, viewed_at, view_id, page_url, device)
VALUES
  (11111111-1111-4111-8111-111111111111,
   '2026-11-25', '2026-11-25T08:30:00Z',
   22222222-2222-4222-8222-222222222222,
   '/courses/cassandra', 'desktop');

INSERT INTO page_views_by_user_day
  (user_id, view_day, viewed_at, view_id, page_url, device)
VALUES
  (11111111-1111-4111-8111-111111111111,
   '2026-11-25', '2026-11-25T10:05:00Z',
   33333333-3333-4333-8333-333333333333,
   '/courses/spring-data-cassandra', 'mobile');
```

Both rows have the **same partition key** `(user_id, view_day)` but different clustering keys. They live in the same logical partition. Because the table declares `viewed_at DESC`, the 10:05 row appears before the 08:30 row when read in the partition's default order.

`view_day` is a *time bucket* (grouping by day). If a user generates too many views in a single day, consider hourly bucketing or adding an appropriate shard segment. Changing the bucket affects how queries are written and how results are stitched together; there is no single optimal bucket size for every system.

### 3.3. Reading the Right Partition

```sql
SELECT viewed_at, view_id, page_url, device
FROM page_views_by_user_day
WHERE user_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25'
LIMIT 20;
```

The query specifies **both partition key components**, then reads up to 20 rows in the partition in the default clustering order. It directly matches the requirement "the 20 newest views of U1 on Nov 25".

To filter by a time range within the day, you can add a condition on the first clustering column:

```sql
SELECT viewed_at, view_id, page_url
FROM page_views_by_user_day
WHERE user_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25'
  AND viewed_at >= '2026-11-25T09:00:00Z'
LIMIT 20;
```

Date and time values in the example use UTC. When computing `view_day` in the application, explicitly standardize whether buckets use UTC or a business time zone; inconsistent conventions can cause data to land in a different day than expected when reading.

### 3.4. How Does a CQL Row Differ from a Partition?

Consider two keys:

```text
Partition key: (U1, 2026-11-25)
  Clustering key: (2026-11-25T10:05:00Z, V2) -> one CQL row
  Clustering key: (2026-11-25T08:30:00Z, V1) -> one CQL row
```

Writing another view with a new `view_id` causes Cassandra to add a logical row to the same partition. Writing again with the **exact same full primary key** performs an *upsert*: the column values in the statement update the existing row according to Cassandra's write semantics. Primary keys do not behave like auto-increment sequence IDs in a relational database.

## 4. Why Can't You Query a CQL Table Like Any SQL Table?

In many relational databases, you can write `WHERE` clauses over many columns and rely on a query optimizer and indexes to pick an execution plan. In Cassandra, efficient reads generally require **identifying the partition first**, then leveraging clustering columns to locate rows inside that partition.

For our example table, different query cases have different implications:

| Query Need | Assessment | Reason |
| --- | --- | --- |
| Fetch views for one `user_id` on one `view_day` | **Good fit** | Full partition key is provided. |
| Filter further by `viewed_at` within that partition | **Good fit** | `viewed_at` is the first clustering column. |
| Search by `user_id` alone without knowing `view_day` | **Not suitable for current key** | Partition key includes both `user_id` and `view_day`. |
| Find all views where `device = 'mobile'` | **Not efficiently supported by current key** | `device` is a regular column and cannot locate a partition. |
| Get the 20 newest views across **all** users | **Needs a different query model** | Clustering order only sorts **within each partition**, not globally by time. |

Depending on the table and Cassandra version, some non-key queries can use indexes or `ALLOW FILTERING`. However, `ALLOW FILTERING` does not turn a mismatched table design into a cheap query; it can force the system to read and filter huge volumes of data. Do not add `ALLOW FILTERING` merely to make a query run.

**`LIMIT 20` also does not guarantee a cheap query** if the system still has to scan across many partitions or skip many rows to collect enough results. Efficient queries start from the key model, not from `LIMIT`.

### What If You Need a "Views by URL" Screen?

The application may need another table, such as `page_views_by_url_day`, with a partition key starting with the URL (or page ID) and date, then clustered by view timestamp. The same page view is written to multiple tables to serve different read paths. This **query-driven denormalization** is a standard Cassandra design technique.

In return, the application must manage writes across multiple tables and handle temporary divergence between views. Cassandra does not provide `JOIN`s or relational foreign-key constraints to automate this.

## 5. Wide-Column Data Characteristics to Keep in Mind

### Partition Key: Data Distribution and Routing

Partition key values are hashed into tokens; Cassandra uses tokens together with cluster topology/replication to locate responsible replicas. Thus, the partition key affects both **queryability** and **load distribution**.

- A key with too few distinct values, such as `status = 'ACTIVE'`, easily creates large partitions or concentrated load.
- An overly granular key can create a huge number of tiny partitions, increasing management overhead and forcing queries to touch many partitions.
- A key containing both `user_id` and `view_day` usually spreads load better than a single shared constant, though suitability still depends on actual data volume and query patterns.

A *hot partition* can occur when many requests target the same key, even when the rest of the cluster has idle capacity.

### Clustering Columns: Local Ordering Inside a Partition

`WITH CLUSTERING ORDER BY (viewed_at DESC, view_id DESC)` sets the default row order within each partition. It is not a table-wide `ORDER BY`. CQL imposes rules restricting filtering and sorting on clustering columns; do not assume you can reverse order and filter arbitrarily as in SQL.

In the example, `view_id` serves as the final clustering column to keep views with the same timestamp as separate rows. If only `(user_id, view_day, viewed_at)` were used as the primary key, two views occurring at the exact same timestamp would share the key and overwrite each other on the same row.

### Regular Columns, Static Columns, and Sparse Data

A regular column like `page_url` is not part of the primary key; some rows may omit a value for it. Cassandra still enforces a CQL schema, so "sparse data" **does not mean** each row can invent arbitrary undeclared column names.

If a partition has a shared attribute, such as `user_display_name text STATIC`, that value is shared at the partition level instead of being duplicated on every CQL row. `STATIC` columns are only appropriate for data genuinely shared across the partition and require a table with clustering columns.

### Writes, Deletes, and Data Lifecycle

Cassandra uses a write path optimized for distributed storage. Both `INSERT` and `UPDATE` behave as *upserts* at the primary-key level; business logic should not assume "duplicate-key `INSERT` throws an error" as in many relational tables.

Deleting data or expiring it via TTL creates **tombstones** so replicas can coordinate recognizing deleted data. High tombstone counts and oversized partitions can slow down reads. When choosing buckets or TTLs for event data, weigh both data volume and read patterns.

### Replication and Consistency Do Not Change Key Rules

Cassandra can store multiple replicas of the same partition. Read/write consistency levels, such as `LOCAL_QUORUM` when configured appropriately, govern how many replicas must respond for an operation. They **do not** allow CQL to automatically `JOIN` or arbitrarily filter on regular columns. Replication and consistency solve different problems from query modeling.

## 6. Connection to Spring Data Cassandra

Spring Data Cassandra helps map CQL rows into Java objects and offers multiple ways to work with data:

| Spring Data Cassandra Component | Relationship to the CQL Model |
| --- | --- |
| Entity mapping, e.g., `@Table`, `@PrimaryKey`, `@PrimaryKeyColumn` | Describes the table and primary key, including partition key and clustering columns. |
| Repository | Convenient for entity operations and queries expressible via repositories. |
| `CassandraTemplate` | Executes CQL/mapping operations with more explicit control. |
| CQL queries | Directly express partition selection, clustering-column filtering, and reads. |

For instance, a repository with a method reading views by `userId` and `viewDay` must still adhere to **the Cassandra table's primary key**. Using annotations or derived repository method names does not eliminate data-routing rules. When designing Java entities, define the CQL keys first and map partition and clustering parts accurately; missing a key column or assigning the wrong key type can lead to invalid queries or data written to unexpected places.

Nor should repositories be treated as a full relational ORM. Cassandra does not provide `JOIN`s, foreign keys, or ad-hoc querying like an RDBMS; Spring Data Cassandra follows Cassandra's constraints and strengths.

## 7. Query-Driven Table Design: Practical Workflow

When given a data requirement, follow this sequence:

1. **Write the query out in words.** Example: "Fetch the 20 newest events for user X on day D."
2. **Identify values always present in the request.** Here, `user_id` and `view_day`; these are natural partition key candidates.
3. **Determine ordering and range conditions.** Here, descending time; choose `viewed_at` as the first clustering column.
4. **Ensure every row has a unique key.** Add `view_id` to distinguish events with identical timestamps.
5. **Estimate how large a partition can grow.** Evaluate events/day, row size, and access frequency. Adjust bucketing if needed.
6. **Draft the critical CQL `SELECT` statements.** Check that they include the full partition key and use clustering columns in ways Cassandra supports.
7. **Review other read requirements.** If another screen needs to find events by page, consider a dedicated table, synchronized writes, and data duplication cost.
8. **Measure with representative data.** Track partition distribution, latency, paging, tombstones, and read/write throughput; never evaluate performance solely on tiny datasets.

For multi-row results, Cassandra and the driver support **paging** to fetch data page by page. This is sequential reading using paging state, not a SQL-style `OFFSET` mechanism. On an event screen, paging through a partition in clustering order is generally preferable to loading an entire history into memory.

## 8. Self-Check

**Question 1.** With `PRIMARY KEY ((tenant_id, month), event_time, event_id)`, which columns determine the partition?

**Answer:** The pair `(tenant_id, month)`; `event_time` and `event_id` are clustering columns. `tenant_id` alone is not enough to identify a specific partition.

**Question 2.** Are two events with the same `tenant_id`, `month`, and `event_time`, but different `event_id`, the same CQL row?

**Answer:** No. Both events live in the same partition, but they are two distinct rows because the full clustering key differs.

**Question 3.** If you need to filter all views with `device = 'mobile'` across the entire system, is simply adding `WHERE device = 'mobile'` to the sample table good enough?

**Answer:** No. The `device` column does not locate a partition. Clarify how users require the query, then evaluate an appropriate table/index and verify actual read cost.

**Question 4.** Does `CLUSTERING ORDER BY (viewed_at DESC)` guarantee returning the 20 newest events **cluster-wide**?

**Answer:** No. Clustering order only applies **within a single partition**, so reading cluster-wide data ordered by time requires designing a different access model.

## Conclusion

When inspecting a CQL table, picture the hierarchy **table → partition key → partition → clustering rows → regular columns**. A table looks like a SQL table, but what matters most is that **data is grouped and routed by the partition key, then ordered inside the partition by clustering columns**.

Understanding the wide-column model helps you choose primary keys, bound partition sizes, and craft appropriate CQL queries before mapping entities or writing repositories in Spring Data Cassandra. This is the foundation for building distributed systems with predictable performance that scale with real-world demand.
