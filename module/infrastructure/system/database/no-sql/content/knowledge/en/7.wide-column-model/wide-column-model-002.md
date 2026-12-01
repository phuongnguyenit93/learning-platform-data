# Partition Keys and Clustering Keys in Supporting Systems

## 1. The Problem in the Wide-Column Model

A learning platform records millions of events every day: learners unlock courses, start lessons, complete lessons, and take quizzes. The common question is not "find every event across the entire system," but rather:

- Get the 20 most recent activities of learner L001.
- Display L001's history on November 14.
- Fetch events from a device between 08:00 and 09:00.
- Look up a learner's progress in each course.

In a **wide-column** NoSQL database, the data structure must help the server locate the right group of records and read them in the appropriate order, while also distributing load across multiple machines. In supporting systems such as **Apache Cassandra** and **ScyllaDB**, two components play a central role:

1. **Partition key:** Identifies which rows belong to the same logical partition; in Cassandra, the key value is mapped via a partitioner into a token to determine storage and replication responsibility.
2. **Clustering key (consisting of one or more clustering columns):** Determines row ordering and row identity **within the same partition**.

A table well designed for the question "L001's latest activities on day D" can jump straight to the partition for L001/day D and read rows in descending chronological order. However, that same table may not suit the question "all events belonging to course C001 during the month."

**Lesson objectives:** Understand both key types, read CQL `PRIMARY KEY` syntax accurately, design tables around queries, anticipate search/sort limitations, and recognize risks involving large partitions, hotspots, pagination, uniqueness, and consistency.

> The primary examples use the CQL language of Cassandra/ScyllaDB. Other systems commonly grouped under wide-column may use a row key or sort key with different semantics. Do not apply CQL syntax directly to every product.

## 2. From Logical Partitions to Data Distribution

### 2.1. Which Data Group Does a Partition Key Create?

Suppose we have the following activities:

| tenantId | learnerId | date | UTC timestamp | activity |
|---|---|---|---|---|
| T1 | L001 | 2026-11-14 | 08:15 | OPEN_COURSE |
| T1 | L001 | 2026-11-14 | 08:19 | START_LESSON |
| T1 | L001 | 2026-11-14 | 08:31 | COMPLETE_LESSON |
| T1 | L001 | 2026-11-15 | 09:40 | LOGIN |
| T1 | L002 | 2026-11-14 | 09:05 | OPEN_COURSE |

If we choose a partition key consisting of **(tenantId, learnerId, date)**, the rows are grouped as follows:

~~~text
Partition (T1, L001, 2026-11-14)
    08:31 COMPLETE_LESSON
    08:19 START_LESSON
    08:15 OPEN_COURSE

Partition (T1, L001, 2026-11-15)
    09:40 LOGIN

Partition (T1, L002, 2026-11-14)
    09:05 OPEN_COURSE
~~~

The first three rows share the same partition key, so they belong to the same **logical partition**, even though their timestamps and activity types differ.

### 2.2. A Partition Is Not Synonymous with a Server

In Cassandra, the partitioner computes a **token** based on the partition key. Token ranges are assigned as responsibilities to nodes; data is also copied to replicas according to configuration. Therefore:

- The partition key determines how the partition is located via the token mechanism.
- A single partition can be stored across multiple replicas.
- A single node stores many different partitions.
- The clustering key does not itself determine which node a partition resides on.

~~~mermaid
flowchart LR
    A["Partition key value"] --> B["Partitioner / token"]
    B --> C["Replicas responsible for token"]
    C --> D["Rows sharing the partition"]
    D --> E["Ordered by clustering columns"]
~~~

You should not picture each learner as being pinned to a single machine. Adding nodes, rebalancing, or changing topology can alter physical storage locations while the application's partition key remains unchanged.

### 2.3. Partitions Are the Critical Scope When Reading

When the full partition key is known, a query can identify the exact group of data to read. If the partition key value is not known, the system may require another index, a different access path, or an expensive scan.

For example, "L001's history on day D" matches `(tenantId, learnerId, date)`. But if you only know `tenantId` and want to find activities across all learners, you do not have a complete partition key value; you must revisit the access path rather than assuming arbitrary SQL-like `WHERE` clauses.

## 3. Reading PRIMARY KEY Syntax in CQL

### 3.1. General Form

~~~sql
PRIMARY KEY (
    (partition_col_1, partition_col_2),
    clustering_col_1,
    clustering_col_2
)
~~~

In this case:

| Component | Function |
|---|---|
| partition_col_1 + partition_col_2 | A **composite partition key** |
| clustering_col_1 | First clustering criterion within the partition |
| clustering_col_2 | Next clustering criterion when preceding columns are equal |
| All of the columns above | The **full primary key** identifying a row |

What matters is the **parentheses**. These two declarations:

~~~sql
PRIMARY KEY (tenant_id, learner_id, occurred_at)

PRIMARY KEY ((tenant_id, learner_id), occurred_at)
~~~

are different:

- First line: the partition key is only **tenant_id**; the clustering columns are `learner_id` and `occurred_at`, in that order.
- Second line: the partition key is **(tenant_id, learner_id)**; the clustering column is `occurred_at`.

With the first line, all data for a tenant can sit in the same logical partition, even with many learners. With the second line, each tenant–learner pair gets its own partition.

### 3.2. Partition Key Only

~~~sql
CREATE TABLE learner_profile (
    learner_id text PRIMARY KEY,
    display_name text,
    level text
);
~~~

This table has one row per `learner_id`. There are no multiple rows within the same partition distinguished by clustering columns.

### 3.3. One Partition Key and One Clustering Column

~~~sql
CREATE TABLE course_progress_by_learner (
    learner_id text,
    course_id text,
    progress_percent int,
    updated_at timestamp,
    PRIMARY KEY (learner_id, course_id)
);
~~~

Here **learner_id** is the partition key; **course_id** is the clustering column. Progress rows for the same learner are grouped together; each `course_id` distinguishes a row.

### 3.4. Composite Partition Key and Multiple Clustering Columns

~~~sql
CREATE TABLE activity_by_learner_day (
    tenant_id text,
    learner_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    course_id text,
    activity_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, learner_id, activity_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Breakdown:

~~~text
Partition key  : (tenant_id, learner_id, activity_day)
Clustering     : (occurred_at, event_id)
Full primary key: (tenant_id, learner_id, activity_day,
                   occurred_at, event_id)
~~~

- Events for one learner on one day belong to the same partition.
- **occurred_at DESC** orders newer events first within the partition.
- **event_id ASC** distinguishes two rows if `occurred_at` is identical and defines the tie-break order.
- **course_id, activity_type, payload** are regular data columns. They do not automatically create efficient search paths by `course_id` or `activity_type`.

Clustering columns are part of the primary key, **not a secondary index**. A secondary index is a separate mechanism with its own query costs and limitations.

## 4. Row Uniqueness

In Cassandra, a row is identified by its **full primary key**. In `activity_by_learner_day`:

~~~text
(T1, L001, 2026-11-14, 08:15, E01) -> first row
(T1, L001, 2026-11-14, 08:15, E02) -> second row
(T1, L001, 2026-11-14, 08:19, E03) -> third row
~~~

Two rows can share the same tenant, learner, day, and timestamp, as long as **event_id differs**. If two requests use the **exact same full primary key**, they target the same logical row.

In CQL, a standard `INSERT` has **upsert** semantics: if the key already exists, the data can be updated according to the system's write rules. Do not assume `INSERT` always rejects duplicate keys like some SQL statements with unique constraints.

Example illustrating event insertion:

~~~sql
INSERT INTO activity_by_learner_day (
    tenant_id, learner_id, activity_day,
    occurred_at, event_id, course_id,
    activity_type, payload
) VALUES (
    'T1', 'L001', '2026-11-14',
    '2026-11-14T08:15:00Z',
    550e8400-e29b-41d4-a716-446655440001,
    'C001', 'OPEN_COURSE',
    '{"source":"dashboard"}'
);
~~~

If an operation should **create only when the row does not yet exist**, supporting CQL systems can use the condition:

~~~sql
INSERT INTO activity_by_learner_day (
    tenant_id, learner_id, activity_day,
    occurred_at, event_id, activity_type
) VALUES (
    'T1', 'L001', '2026-11-14',
    '2026-11-14T08:15:00Z',
    550e8400-e29b-41d4-a716-446655440001,
    'OPEN_COURSE'
) IF NOT EXISTS;
~~~

In Cassandra, this condition uses the **lightweight transaction (LWT)** mechanism, which carries a higher cost than normal writes. You must decide whether a uniqueness check at write time is truly necessary, or whether a stable full key and idempotent writes can be used.

**Important:** If the same event is retried but the application generates a new `event_id` or `occurred_at`, it can create a second row even though business-wise there is only one event. The clustering key must be chosen alongside identification and retry rules.

## 5. How Do Clustering Columns Help with Filtering and Ordering?

### 5.1. Ordering Exists Only Within a Partition

In `activity_by_learner_day`, L001's rows on November 14 can be read as:

~~~text
08:31 COMPLETE_LESSON
08:19 START_LESSON
08:15 OPEN_COURSE
~~~

Query:

~~~sql
SELECT occurred_at, event_id, activity_type
FROM activity_by_learner_day
WHERE tenant_id = 'T1'
  AND learner_id = 'L001'
  AND activity_day = '2026-11-14'
LIMIT 20;
~~~

This statement selects **one partition**, then reads rows in the declared clustering order. This is the right access path for "the 20 most recent events on that day."

However, events from November 15 live in a **different partition**. Clustering order does not create a global chronological list across multiple days, multiple learners, or multiple partitions.

### 5.2. Filtering a Range on the First Clustering Column

~~~sql
SELECT occurred_at, event_id, activity_type
FROM activity_by_learner_day
WHERE tenant_id = 'T1'
  AND learner_id = 'L001'
  AND activity_day = '2026-11-14'
  AND occurred_at >= '2026-11-14T08:00:00Z'
  AND occurred_at < '2026-11-14T09:00:00Z';
~~~

This example specifies the full partition key and then applies a range condition on **occurred_at**, the first clustering column.

### 5.3. The Declaration Order of Clustering Columns Determines the Read Path

Compare:

~~~sql
-- Model A: group by course first, then by time
PRIMARY KEY ((learner_id), course_id, occurred_at)

-- Model B: group by time first
PRIMARY KEY ((learner_id, activity_day), occurred_at, event_id)
~~~

Model A is better suited for the question "L001's history specifically in course C007." But if you want "L001's latest activities across all courses," because `course_id` precedes `occurred_at`, the rows do not form a convenient shared chronological sequence.

Model B is convenient for history by learner and day, but not optimal for reading a single course without extra filtering or building another read table.

### 5.4. Prefix Rules in Clustering Conditions

With the schema:

~~~sql
PRIMARY KEY ((tenant_id, learner_id),
             course_id, occurred_at, event_id)
~~~

A prefix-based query is typically suitable:

~~~sql
SELECT *
FROM activity_by_course_for_learner
WHERE tenant_id = 'T1'
  AND learner_id = 'L001'
  AND course_id = 'C001'
  AND occurred_at >= '2026-11-01T00:00:00Z';
~~~

This is an **illustrative pattern** assuming the table `activity_by_course_for_learner` has the schema above. `course_id` is constrained with equality before range filtering on `occurred_at`.

Conversely, if you filter only on `occurred_at` while skipping the preceding `course_id`, the access path from the current primary key is not suitable. CQL has specific rules for equality, range, and clustering order; you should not assume you can skip a preceding column and still search optimally on a subsequent column.

## 6. Which Queries Fit, and Which Require a Different Design?

With the table:

~~~sql
PRIMARY KEY ((tenant_id, learner_id, activity_day),
             occurred_at, event_id)
~~~

| Question | Does the Key Fit? | How to Handle |
|---|---|---|
| L001's history on a single day | Yes | Specify full partition key, LIMIT by clustering |
| L001's events during 08–09 on day D | Yes | Full partition key + occurred_at range |
| L001's history across 30 days | Requires multiple partitions | Read the daily buckets and merge results |
| All events for course C001 | Not directly | Need a read model by course_id or another lookup path |
| All errors for tenant T1 in the month | Not directly | Can use a table by tenant + event type + time, or an analytics pipeline |
| Top 10 most active courses today | Not directly | Usually requires an aggregation table or analytics system |

Bad examples if you expect them to be supported efficiently using only the current primary key:

~~~sql
-- Missing learner_id and activity_day of the composite partition key:
SELECT *
FROM activity_by_learner_day
WHERE tenant_id = 'T1';

-- Filtering on a regular column not in the access key:
SELECT *
FROM activity_by_learner_day
WHERE course_id = 'C001';
~~~

Depending on the version, these queries may be rejected for missing keys/indexes or require broad filtering. Using **ALLOW FILTERING** does not turn scanning lots of data into a good design. Read paths must be built around actual query keys.

A secondary read table:

~~~sql
CREATE TABLE activity_by_course_day (
    course_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    learner_id text,
    activity_type text,
    PRIMARY KEY (
        (course_id, activity_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

This table is better suited for events by course and day. A single event can be written to **two read tables**, so the system needs rules for updating and reconciling when write failures, retries, or event deletions occur.

### 6.1. Designing Around Query Patterns

A wide-column table is typically chosen from these requirements:

1. **Who is asking?** Learner, instructor, operations system, or reporting?
2. **Which keys are known?** learnerId, courseId, tenantId, day?
3. **How is it filtered?** Equality, time range, status?
4. **How is it sorted?** Newest first, highest score first, or by name?
5. **How much is fetched?** One item, 20 rows, or millions of records?
6. **How does data grow?** How many events can one entity produce in each bucket?

An application may have different read-serving tables: `activity_by_learner_day`, `activity_by_course_day`, `summary_by_tenant_day`. That is an intentional decision to avoid arbitrary queries against an unsuitable table.

## 7. Oversized Partitions and Hotspots

### 7.1. Why Is Partitioning Solely by Tenant Dangerous?

Suppose a log table has:

~~~sql
PRIMARY KEY ((tenant_id), occurred_at, event_id)
~~~

If a tenant generates millions of events per day, all events for that tenant share the same partition key. That creates risks of a **large partition**, a **hot partition**, and high cost when querying a single small learner out of the entire tenant.

Adding more nodes does not automatically split one logical partition into independent smaller partitions the way the application needs. That is why you must choose a partition key with reasonable distribution rather than simply picking a field present in every record.

### 7.2. Time Bucketing

A common way to bound partition size is to add a **time bucket**:

~~~text
(T1, L001, 2026-11)        month bucket
(T1, L001, 2026-11-14)     day bucket
(T1, L001, 2026-11-14-08)  hour bucket
~~~

Trade-offs:

| Bucket | Advantage | Cost |
|---|---|---|
| Month | Few partitions to query when reading multiple days | Can grow too large under high write volume |
| Day | Bounds growth per day | Viewing many days requires reading multiple partitions |
| Hour | Reduces size per partition at very high traffic | Multi-partition fan-out and harder pagination |

There is no universal bucket threshold suited to every system. You must calculate expected load, row size, rows/partition, partitions/query, and compaction capacity.

An estimation formula:

\[
\text{bytes/partition} \approx
\text{events/bucket} \times \text{average bytes/event}
\]

For example, a device writing 1,000 records/second writes roughly:

\[
1{,}000 \times 86{,}400 = 86{,}400{,}000\ \text{records/day}.
\]

If the average application payload is 200 bytes/record, raw volume is roughly 17.28 GB/day, before storage overhead and replication. A device/day partition risks becoming too large; smaller buckets or load splitting should be considered.

### 7.3. Secondary Sharding to Distribute Writes

For a user/device that is still too hot despite bucketing, you can add a **shard_id**:

~~~sql
PRIMARY KEY (
    (tenant_id, learner_id, activity_day, shard_id),
    occurred_at,
    event_id
)
~~~

The application distributes events across multiple `shard_id` values using a deterministic rule. This creates multiple logical partitions, but "20 most recent events" may have to read all relevant shards and merge them chronologically.

~~~text
Read shard 0 -> candidates
Read shard 1 -> candidates
Read shard 2 -> candidates
Merge by occurred_at DESC, event_id
Return first 20
~~~

Better write dispersion can come at the cost of **read fan-out**, higher query overhead, and more complex pagination state. It must be evaluated against measured load and read requirements.

### 7.4. Random Partition Keys Also Have Drawbacks

If you use a random `event_id` as the partition key, each event can spread to a different partition, but when asked for "L001's history," the system does not know which partitions to look in. High cardinality/distribution alone is not enough; **data frequently read together** must have a clear access path.

## 8. Pagination and Ordering Across Multiple Partitions

### 8.1. LIMIT Is Not Equivalent to OFFSET

~~~sql
SELECT occurred_at, event_id, activity_type
FROM activity_by_learner_day
WHERE tenant_id = 'T1'
  AND learner_id = 'L001'
  AND activity_day = '2026-11-14'
LIMIT 20;
~~~

The query returns at most 20 rows within the partition in clustering order. To fetch the next page, Cassandra drivers commonly support **paging state**. You should not assume efficient `OFFSET` syntax like the pattern often used in SQL.

Another option is **keyset pagination**, using the full clustering key of the last row as a marker. If two events share the same `occurred_at`, remembering only the timestamp can skip or duplicate records at page boundaries. You must keep `event_id` and compare according to the exact declared order.

### 8.2. Multiple Days Require Merging Results

With daily partitions, the 20 newest events for a person over 30 days require:

1. Reading the partition for the most recent day.
2. If there are not enough results yet, reading previous days.
3. Merging by `(occurred_at, event_id)` in the agreed order.
4. Storing enough pagination state to resume across multiple partitions.

Do not treat clustering order as a global order. When new data is continuously written, the next page does not automatically reflect a fixed snapshot of the first page either. If a consistent list at time T is required, you must define a data cutoff and rules for late-arriving events.

## 9. Consistency Cannot Be Inferred from Key Placement

Cassandra/ScyllaDB distribute and replicate data. The **partition key** determines the replica group, and the **clustering key** serves access within the partition; neither determines all read/write guarantees on its own.

- A write succeeding at a given consistency level does not mean every replica everywhere has updated simultaneously.
- A read query from a replica may observe data from a different point in time depending on consistency level and replication state.
- Two rows in the same partition do not mean all operations on those two rows are committed/rolled back like a general SQL transaction.
- Clustering by timestamp is not causal order or cluster-wide commit order. Events can arrive late, clocks can skew, and two events can have identical timestamps.

Invariants such as "each transaction code may only be created once" require conditional operations or an appropriate synchronization mechanism. Invariants spanning multiple systems also require error-handling and reconciliation workflows. **Key design helps locate and sort data, but does not replace business consistency design.**

### 9.1. TTL and Tombstones Also Affect Partition Design

Many event tables need to purge data after a retention period. For example:

~~~sql
INSERT INTO activity_by_learner_day (
    tenant_id, learner_id, activity_day,
    occurred_at, event_id, activity_type
) VALUES (
    'T1', 'L001', '2026-11-14',
    '2026-11-14T08:15:00Z',
    550e8400-e29b-41d4-a716-446655440001,
    'OPEN_COURSE'
) USING TTL 2592000;
~~~

A TTL of 2,592,000 seconds equals 30 days at 24 hours/day. In LSM-based storage engines like Cassandra, deletes and expirations can leave behind **tombstones** that must be processed through compaction and data maintenance mechanisms. Do not assume data vanishes physically the instant it expires.

TTL is typically calculated from write time, which can differ from when the event occurred. If data arrives late and must be retained for "30 days from measurement time," you must compute the corresponding retention rule. These decisions affect partition size, live record counts, and read performance.

## 10. Comparison with Systems Supporting Other Key Forms

The label **wide-column** is used for a family of systems with different organizational models; not all of them provide CQL-style clustering syntax.

### 10.1. DynamoDB: Partition Key and Sort Key

DynamoDB has tables with a **partition key** and an optional **sort key**. For example:

~~~text
PK = USER#L001
SK = ACTIVITY#2026-11-14T08:31:00Z#E003
~~~

The Query API can read items with the same PK and apply conditions on SK within supported bounds. The idea of grouping by key and sorting within the group resembles CQL, but DynamoDB does not have multi-clustering-column syntax the way Cassandra declares `PRIMARY KEY`. Query capabilities, size limits, throughput, consistency, and transactions must be evaluated specifically for DynamoDB.

### 10.2. Bigtable: Ordered Row Key

Google Cloud Bigtable uses a lexicographically sorted **row key**, along with column families, qualifiers, and value versions. You can encode learner and time into the row key:

~~~text
L001#20261114#reverseTimestamp#E003
~~~

Such a design helps guide range scans, but it is not a CQL partition key + clustering columns declaration. An overly concentrated row key prefix or monotonically increasing timestamps can cause hot ranges depending on how data is distributed.

### 10.3. HBase: Row Key and Regions

Apache HBase organizes data by **row key**, column families, and qualifiers. Regions manage contiguous ranges of rows ordered by row key. To look up by learner/time, designers must choose an appropriate row key structure. HBase does not provide the same style of clustering column declarations as Cassandra.

| System | Typical Key Structure | What to Remember |
|---|---|---|
| Cassandra / ScyllaDB | Partition key + clustering columns | Rows are grouped and sorted inside each partition by PRIMARY KEY |
| DynamoDB | Partition key + sort key (optional) | Query API by PK/SK; do not apply CQL verbatim |
| Bigtable | Row key | Scans across lexicographically sorted row key ranges |
| HBase | Row key | Row key determines data ranges across regions |

## 11. Practice: Telemetry by Device and Time

Suppose a service collects:

~~~text
deviceId
siteId
recordedAt
temperature
humidity
readingId
~~~

Operators want: (1) the 100 most recent records for a device; (2) data within a one-hour window; (3) devices exceeding a temperature threshold at a site; (4) 90 days of history retained.

### 11.1. Table by Device/Day

~~~sql
CREATE TABLE telemetry_by_device_day (
    device_id text,
    recorded_day date,
    recorded_at timestamp,
    reading_id uuid,
    site_id text,
    temperature double,
    humidity double,
    PRIMARY KEY (
        (device_id, recorded_day),
        recorded_at,
        reading_id
    )
) WITH CLUSTERING ORDER BY (
    recorded_at DESC,
    reading_id ASC
);
~~~

- Partition key `(device_id, recorded_day)` holds one device's records for a single day.
- Clustering `(recorded_at, reading_id)` enables fetching newest first and distinguishing measurements with the same timestamp.
- `site_id` and `temperature` are regular columns; they do not automatically create an optimal query path to find all devices at a site with high temperatures.

### 11.2. Querying One Hour

~~~sql
SELECT recorded_at, temperature, humidity
FROM telemetry_by_device_day
WHERE device_id = 'dev-17'
  AND recorded_day = '2026-11-14'
  AND recorded_at >= '2026-11-14T08:00:00Z'
  AND recorded_at < '2026-11-14T09:00:00Z';
~~~

This is a well-suited query: it selects the full partition key and applies a range condition on the first clustering column.

### 11.3. Site Alerts Require a Different Read Path

The question "In the last 10 minutes, which devices at site S had temperatures above 40°C?" does not fit `telemetry_by_device_day` alone because there is no input `device_id`.

You can design a **latest_reading_by_site_device** model to look up the latest state by site, or use stream processing to emit alert events, or send telemetry to an appropriate analytics engine. The choice depends on required accuracy, read/write load, freshness, and tolerance for replication/sync lag.

### 11.4. Late-Arriving Events

If a device loses network connectivity and later sends data recorded the previous day:

- **recorded_day** should be derived from `recordedAt` in an agreed timezone, typically UTC in distributed systems.
- `reading_id` must remain stable across retries.
- TTL measured from write time may make retention from measurement time differ from expectations.
- If expired data arrives late, the application needs a policy to accept, discard, or store it in a separate store.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing PRIMARY KEY (a,b) and PRIMARY KEY ((a,b)) | Completely different partition key, leading to wrong distribution | Read parentheses and each column's role carefully |
| Choosing tenantId as the sole partition key for huge logs | Large and hot partitions | Add user/device keys and time buckets |
| Assuming clustering sorts the entire table | Multi-partition queries have no global ordering | Merge deliberately and use appropriate cursors |
| Filtering regular columns without a read path | Requires scanning or gets rejected by the engine | Design tables around queries |
| Putting course_id before occurred_at when unified timeline is needed | No convenient chronological order across keys | Change key order or add another read table |
| Using only timestamp to distinguish events | Two events at the same instant overwrite one row | Add a stable event_id |
| Generating a new event_id on every retry | Duplicated data | Keep event identifiers deterministic/consistent |
| Bucketing too finely just for dispersion | Complex read fan-out and pagination | Balance partition size and query pattern |
| Using TTL and forgetting tombstones | Query latency, expensive compaction | Account for retention and deletes in the design |
| Assuming same partition guarantees multi-row transactions | Invariants can be violated | Choose appropriate write/conditional mechanisms |
| Carrying a CQL model verbatim to Bigtable or HBase | Misunderstanding row keys and storage order | Redesign according to each system's API |

## 13. Applied Exercises

### Exercise 1: Reading a Primary Key

Given the table:

~~~sql
CREATE TABLE comments_by_post (
    post_id text,
    created_at timestamp,
    comment_id uuid,
    author_id text,
    content text,
    PRIMARY KEY ((post_id), created_at, comment_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    comment_id ASC
);
~~~

Identify the partition key, clustering columns, and full primary key. Explain whether two comments can have the same `created_at` on one post; if so, what distinguishes them? Write a query to fetch the 10 newest comments for a post.

**Hint:** The partition key is `post_id`; the two clustering columns are `created_at` and `comment_id`. Two comments with the same timestamp are valid when `comment_id` differs. A `SELECT` by `post_id` with `LIMIT 10` leverages the declared order.

### Exercise 2: Distinguishing Parentheses

Compare:

~~~sql
PRIMARY KEY (tenant_id, learner_id, created_at)
PRIMARY KEY ((tenant_id, learner_id), created_at)
~~~

Explain why the first line has only `tenant_id` as the partition key while the second uses the `(tenant_id, learner_id)` pair. If the requirement is "activity history of one learner within a tenant," which design is more suitable? With millions of activities per learner, what component needs to be added?

### Exercise 3: From Queries to Tables

A store needs to:

1. Get the 20 most recent orders for customer C17.
2. Look up order details by `orderId`.
3. List pending orders by `storeId`.

Propose an `orders_by_customer_month` table with partition key `(customerId, month)` and descending time clustering; then propose read paths by `orderId` and `storeId`. Explain the cost of duplicating data across multiple read models and how to reconcile when updating order status.

### Exercise 4: Calculating Partition Size

A device writes 5,000 samples/second, each containing an average of 200 bytes of application data. Questions:

1. How many records are there in 24 hours?
2. Approximately how large is the total raw volume?
3. What problems might a device/day bucket cause?
4. If switching to minute buckets or adding `shard_id`, how does the "100 newest samples" query change?

**Hint:**

\[
5{,}000 \times 86{,}400 = 432{,}000{,}000\ \text{records/day}
\]

\[
432{,}000{,}000 \times 200 = 86{,}400{,}000{,}000\ \text{bytes}
\]

These figures exclude metadata, compression, and replication. Splitting partitions further trades off for reading/merging more partitions.

### Exercise 5: Design Rules

For the table `activity_by_learner_day`, evaluate the suitability of these requests:

| Request | Assessment |
|---|---|
| L001's history on a single day | Suitable |
| L001's history within an hour window on the same day | Suitable |
| All ERROR events across the entire tenant | No direct key-based access path |
| All events for course C001 | Needs another read model/index |
| 20 newest events across multiple days | Needs to query and merge multiple partitions |

For each case requiring another model, state the input key, result ordering, and update cost.

## 14. Summary

In Cassandra and ScyllaDB, the **partition key** determines which rows belong to the same logical partition and aids token-based routing; **clustering columns** identify and sort rows **within the partition**. That entire combination forms the **primary key**.

When designing, follow this sequence:

1. Write down business questions along with filter conditions, sorting, limits, and frequency.
2. Choose a partition key so data frequently read together stays in groups of acceptable size and traffic.
3. Choose clustering columns in filtering and sorting order, with a tie-breaker key to distinguish rows if needed.
4. Identify which queries need another read table or indexing system; do not rely on `ALLOW FILTERING` as a primary strategy.
5. Account for hotspots, bucketing, fan-out, pagination, TTL, tombstones, retries, and consistency.
6. Double-check the specific database engine's semantics: CQL clustering columns are not identical to DynamoDB sort keys or Bigtable/HBase row keys.

A good key is not simply a field with high cardinality. It must locate the right data for query needs, maintain useful ordering within an appropriate scope, and avoid imbalanced partitions as the system grows.
