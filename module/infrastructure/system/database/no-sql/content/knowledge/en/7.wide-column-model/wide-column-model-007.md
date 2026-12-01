# Cross-Partition Queries, Broad Scans, and Filtering Limits

In the **wide-column** NoSQL model, fast reads typically depend on being able to identify the **partition** to access before executing the query. A query with a complete partition key and a narrow bounded row range can be very efficient. That same requirement, if lacking a partition key or demanding filtering across millions of rows spanning many partitions, can force the database to read and transfer far more data than the final output.

Difficulty emerges when the business shifts from "give me the 100 recent events for **one device**" to "find all **CRITICAL** events across **all devices** in the last 30 days." Both sound like time-filtered queries, yet the access paths, partitions touched, sorting capability, and cost are completely different.

This lesson uses **Apache Cassandra and CQL** for concrete illustration. Some principles also appear in Apache HBase, Google Cloud Bigtable, and distributed storage systems using row keys or partition keys, though **query syntax, indexes, data-location mechanisms, and filtering capabilities differ**. Never assume a CQL statement runs across every wide-column engine.

## 1. Starting from Three Different Access Requirements

Suppose an IoT platform records device events. Each event has:

~~~text
tenantId    : organization owning the device
deviceId    : device identifier
eventTime   : timestamp when the event occurred (UTC)
eventId     : unique identifier, stable across retries
eventType   : event type
severity    : INFO | WARN | CRITICAL
payload     : detailed information
~~~

The product needs three screens:

| Requirement | Inputs Available to Application | Desired Result |
|---|---|---|
| **A — Device Log** | tenantId, deviceId, time range | 100 newest events of one device |
| **B — Organization Alerts** | tenantId, CRITICAL level, last 7 days | 50 newest alerts across the entire organization |
| **C — System-Wide Investigation** | eventType, 90-day range, tenant and device unknown | Search and aggregate events across all organizations |

Requirement A knows the exact device and time range. Requirement B does not know the device, so it cannot directly use a read path optimized by **deviceId** without adding a query-serving structure. Requirement C is broader still: it is more suited to a background analytics job or dedicated data warehouse query than an interactive API returning instant results from the same event table.

Mental model:

~~~mermaid
flowchart TD
    A["What does the business need to read?"] --> B{"Can the partition key be identified?"}
    B -->|"Yes"| C["Read a specific partition"]
    C --> D{"Is the clustering range bounded?"}
    D -->|"Yes"| E["Read an ordered slice of rows"]
    D -->|"No"| F["May scan very many rows in one partition"]
    B -->|"Only a set of multiple keys known"| G["Bounded multi-partition query"]
    G --> H["Fan-out, merge results, control concurrency"]
    B -->|"No"| I["Broad scan / specialized index / read model / analytics"]
    F --> J["Measure rows read and cost"]
    H --> J
    I --> J
~~~

Choosing a solution starts with the **access pattern**: which filter predicates are always present, what the time bounds are, how many partitions each request can touch, and how long users can wait.

## 2. Partition Keys and Clustering Keys Define the Read Path

In Cassandra, a table's primary key has two parts:

- The **partition key** identifies a row's logical partition and routes requests to the appropriate replicas via token distribution.
- **Clustering columns** determine row order *within the same partition* and enable reading a range in that order.

Example event table keyed by **device × hour**:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

-- Keyspace is only for learning examples in a test environment.
-- Production requires a topology-appropriate replication strategy.

CREATE TABLE IF NOT EXISTS telemetry.events_by_device_hour (
  tenant_id text,
  device_id text,
  hour_bucket text,
  event_time timestamp,
  event_id uuid,
  event_type text,
  severity text,
  payload_json text,
  PRIMARY KEY (
    (tenant_id, device_id, hour_bucket),
    event_time,
    event_id
  )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

**(tenant_id, device_id, hour_bucket)** is a **composite partition key**, because the three columns sit inside the inner parentheses of **PRIMARY KEY**. **event_time** and **event_id** are clustering columns. **event_id** breaks ties when multiple events share the same timestamp.

In this example, **hour_bucket** uses the invariant convention **YYYY-MM-DDTHH in UTC**, such as **2026-11-14T09**. Strings are easy to read; real systems can use another data type or bucket ID, provided every writer and reader computes buckets with the exact same rule.

Illustrating the partitions:

~~~text
Partition ("acme", "device-08", "2026-11-14T09")
  event_time DESC       event_id       severity
  09:59:55              uuid-a         INFO
  09:42:10              uuid-b         CRITICAL
  09:12:03              uuid-c         WARN

Partition ("acme", "device-08", "2026-11-14T10")
  10:49:00              uuid-d         INFO
  10:05:00              uuid-e         CRITICAL

Partition ("acme", "device-09", "2026-11-14T09")
  09:50:00              uuid-f         CRITICAL
~~~

The **event_time DESC** order applies **within each partition**. Cassandra does not automatically construct an organization-wide newest-events list just because multiple partitions are each locally sorted.

### Do Not Confuse a Partition with a Node

**A partition is not synonymous with a server.** Cassandra places replicas of a partition according to tokens and replication configuration; one node holds data for vast numbers of partitions. However, an oversized partition still creates read, write, repair, and compaction pressure even when the cluster has many nodes.

### Nor Confuse "Wide-Column" with Columnar Analytical Scanning

The name **wide-column** describes a data model family where rows are grouped by key with columnar structure, often with huge numbers of rows/clustering entries in a partition. It **does not automatically mean** every such system is a columnar analytical warehouse like OLAP engines optimized for scanning individual columns across an entire table.

## 3. Efficient Queries When the Full Partition Is Known

For requirement A, the application knows a specific tenant, device, and hour:

~~~sql
SELECT event_time, event_id, event_type, severity, payload_json
FROM telemetry.events_by_device_hour
WHERE tenant_id = 'acme'
  AND device_id = 'device-08'
  AND hour_bucket = '2026-11-14T09'
  AND event_time >= '2026-11-14T09:00:00Z'
  AND event_time <  '2026-11-14T10:00:00Z'
LIMIT 100;
~~~

The query has two advantages:

1. **Pinpoints one partition** from the three-part key.
2. **Reads a clustering range** on **event_time** within that partition, stopping once the required rows are returned under matching conditions.

Because the table is ordered descending by **event_time**, rows within a partition are read in that order without requesting reversal. The application can read history from newest to oldest without fetching an entire hour and sorting it itself.

If the screen needs "the 100 newest events in **24 hours**," this table may involve **24 hourly partitions** for one device. The application must determine the buckets covering the read interval and merge/sort results chronologically.

**LIMIT 100 on a single-partition query does not automatically mean "the 100 newest events across many partitions."** Across multiple buckets, pagination and cross-range result-merging rules are required.

## 4. What Is a Cross-Partition Query?

A **cross-partition query** requires data across multiple partition keys. Three levels should be distinguished:

| Case | Example | Nature of Cost |
|---|---|---|
| **Single partition** | Events for device-08 during hour 09 | One partition key, one clustering range |
| **Predetermined multiple partitions** | Events for device-08 over 24 hours, 24 buckets known | Multiple controlled queries, must merge results |
| **Matching partitions unknown** | All CRITICAL events across all devices over 30 days | Needs a different access path or broad scan/search |

Suppose a client must read 100 devices over 24 hours:

\[
N_{\text{partitions}}
  = N_{\text{devices}} \times N_{\text{hourly buckets}}
  = 100 \times 24
  = 2400
\]

The number **2,400** is the count of **potential logical partitions** the application may have to consider, not automatically 2,400 separate network connections; drivers/coordinators can batch or handle requests in their own way. Still, it represents a **fan-out** level that requires a load budget, concurrency cap, timeouts, and retries.

If scope grows to 10,000 devices over 30 days, the device–hour combinations reach:

\[
10\,000 \times 30 \times 24 = 7\,200\,000
\]

The pattern "loop over every device and every hour to query" is no longer viable for a fast interactive API. That signals the need to consider **a table designed for the other query**, an appropriate index, or an analytics system.

### Sorting Across Multiple Partitions

Each partition can be sorted by **event_time DESC**. Yet taking 10 rows from partitions A and B and concatenating them fails:

~~~text
A: 10:59, 10:50, 10:40
B: 11:00, 10:55, 10:30

Concatenate A + B:
  10:59, 10:50, 10:40, 11:00, 10:55, 10:30   (globally out of order)

Merge by event_time DESC:
  11:00, 10:59, 10:55, 10:50, 10:40, 10:30
~~~

The application can **merge sorted streams**, provided it maintains pagination state for **each partition** and a tie-breaking rule when timestamps match. Putting **ORDER BY event_time DESC** on an arbitrary query across thousands of partitions does not turn Cassandra into a table-wide sorting engine.

For the **N globally newest results**, enough candidates must come from relevant partitions; reading just the first page of a few arbitrary partitions will miss newer data in other partitions.

## 5. Broad Scans Take at Least Two Forms

### 5.1. Scanning Many Partitions

This happens when the system cannot pinpoint the exact partition key from filter predicates. For example, a user filters only by **severity = CRITICAL** on a table partitioned by **tenant + device + hour**.

A read path wanting to return 20 events may have to inspect huge volumes of data across many partitions to locate 20 matching records. A small result set **does not imply a small amount of read work**.

### 5.2. Scanning Too Many Rows Inside One Large Partition

Even when the partition key is known, the database may have to read massive numbers of rows because the predicate targets only a regular (**non-key**) column.

For instance, finding all CRITICAL events in one hour for one device when the clustering key only has **event_time, event_id**. There is no structure to jump straight to rows with **severity = CRITICAL**; when filtering on regular columns, the database may have to read many rows and discard non-matches.

A partition can also accumulate vast row counts due to overly wide buckets or an ultra-fast device. This is a **wide partition scan**: the partition count may be just 1, yet the row volume inside is huge.

| Characteristic | Scanning Many Partitions | Scanning Within an Overly Wide Partition |
|---|---|---|
| Lookup scope | Many partition keys or the whole table | One identified partition key |
| Typical cause | Missing partition key predicate; querying along another dimension | No useful clustering range; partition grew too large |
| Symptoms | Fan-out, latency scaling with partition count, many nodes involved | Reading huge numbers of rows/tombstones for a single key |
| Mitigation | Access table/index for the query, bound scope | Bucketing, clustering ranges, size caps, revise access pattern |

Both scan types can occur together: scanning wide rows across very many partitions is especially expensive.

## 6. Filtering Limitations in Cassandra CQL

CQL resembles SQL in keywords like **SELECT**, **WHERE**, and **ORDER BY**, yet **does not grant arbitrary query freedom like a relational system with an optimizer and indexes built for diverse joins and sorts**.

On **events_by_device_hour**, the following predicates behave very differently.

### Complete Partition Key Predicate

~~~sql
SELECT event_time, severity
FROM telemetry.events_by_device_hour
WHERE tenant_id = 'acme'
  AND device_id = 'device-08'
  AND hour_bucket = '2026-11-14T09'
LIMIT 20;
~~~

This is the natural read path of the primary key.

### Missing Part of a Composite Partition Key

~~~sql
-- Illustrates a request mismatched with the current primary key:
SELECT event_time, severity
FROM telemetry.events_by_device_hour
WHERE tenant_id = 'acme'
  AND device_id = 'device-08';
~~~

The application has not provided **hour_bucket** to identify a complete partition. In standard Cassandra CQL, such a query is not served as a complete partition-key lookup via the primary key; it may be rejected for requiring broad filtering unless another access path exists. To fetch multiple hours, **compute the explicit buckets** and read them within a bounded scope.

### Filtering by a Non-Primary-Key Column

~~~sql
-- Intentionally unsuitable example for an online query:
SELECT event_time, event_id, severity
FROM telemetry.events_by_device_hour
WHERE severity = 'CRITICAL'
LIMIT 20;
~~~

**severity** is a regular column; the table has no primary-key path for this predicate. Cassandra typically rejects the query when it risks broad filtering, unless a suitable index/capability exists or the caller explicitly opts into filtering.

### What Does ALLOW FILTERING Mean?

~~~sql
-- Syntax illustration only; should not be used as a production read path:
SELECT event_time, event_id, severity
FROM telemetry.events_by_device_hour
WHERE severity = 'CRITICAL'
ALLOW FILTERING;
~~~

**ALLOW FILTERING** is how the caller acknowledges the query may have to filter data after reading it. It **does not create an index**, does not optimize the partition key, and does not turn a regular-column predicate into an efficient direct-access query.

In some versions or predicate combinations, a query may still be rejected or hit other restrictions even with **ALLOW FILTERING**. Check errors and capabilities of the running Cassandra version rather than treating it as a "magic flag unlocking all SQL."

### ORDER BY Does Not Create a Global Sort

~~~sql
-- Cannot be used as a global sort across all tenants and devices:
SELECT event_time, device_id
FROM telemetry.events_by_device_hour
ORDER BY event_time DESC
LIMIT 50;
~~~

**ORDER BY** in Cassandra is tied to clustering order and valid partition key restrictions. You cannot assume it sorts all rows across the cluster by an arbitrary column and returns the top 50.

## 7. LIMIT and Pagination Do Not Fix Broad Scans

A common misconception:

> "I only need 20 results—just add LIMIT 20 and the query will be cheap."

**LIMIT 20** caps the result rows returned per query semantics, but **is not a budget on how many rows must be inspected**. If 20 matching events are scattered among millions of events, finding them can still burn heavy I/O and CPU.

Distinguish:

| Concept | What Does It Control? | What Does It NOT Guarantee? |
|---|---|---|
| **LIMIT 20** | At most 20 result rows for a matching query | Does not guarantee reading only 20 physical rows |
| **Driver page size** | Rows/response volume per page under driver pagination | Does not make an expensive query cheaper in total work |
| **Paging state** | Allows resuming reads from pagination state | Does not yield a stable global order across independent queries on mutating data |
| **Timeout** | Stops a request from waiting forever | Does not fix an unsuitable data model |
| **Fan-out limit** | Caps partitions processed concurrently | May increase total completion time; does not shrink total data to read |

At scale, pagination needs **bounded concurrency, bounded page size, and request cancellation**. For interactive histories, use cursors tied to partition/time buckets and stable sorting rather than deep offset requests.

In Cassandra, driver **paging state** is execution state that must be protected and paired only with its corresponding query; do not treat it as a universal pagination key shareable across queries with different predicates.

## 8. Partition Volume and the Impact of Bucketing

Suppose a device pushes **15 events/second**, with each event averaging **500 bytes** of payload and metadata before overhead/compression:

\[
15 \times 3600 = 54\,000\ \text{events/hour}
\]

\[
54\,000 \times 500 = 27\,000\,000\ \text{bytes}
\approx 27\ \text{raw MB/hour}
\]

If using **one daily partition** for this device:

\[
15 \times 86\,400 = 1\,296\,000\ \text{events/day}
\]

\[
1\,296\,000 \times 500 = 648\,000\,000\ \text{bytes}
\approx 648\ \text{raw MB/day}
\]

With **hourly** buckets, average raw data per partition stays around **27 MB**; with **daily** buckets, a partition can reach **648 MB** before storage overhead and physical layout.

This illustrates why **bucketing** exists: bounding a partition's growth over time. Actual target sizes must be determined by workload, compaction strategy, cluster config, hardware, and measurement; **no single MB threshold holds true for every Cassandra cluster**.

In return, smaller buckets **increase the partition count of time-range queries**. Reading 24 hours with hourly buckets can touch 24 partitions; with daily buckets it may touch only 1–2 partitions, though each partition is larger. Choosing bucket width is a balancing act:

~~~text
Bucket too large:
  fewer partitions, yet each partition holds many rows;
  reads/scans/compaction can become heavier

Bucket too small:
  each partition stays compact, yet long-range queries
  must fan out to very many partitions
~~~

If some devices emit 100× more events than normal devices, even an hourly bucket can produce an oversized or very hot partition. Examine load skew across devices and consider adding per-load sharding/bucketing, while accepting that reads must merge across branches.

## 9. Designing Another Table to Serve Cross-Device Queries

Requirement B is: "List the 50 newest **CRITICAL** alerts for tenant **acme** over 7 days." With **events_by_device_hour**, a query would have to traverse many devices and many hour buckets.

One option is creating a **dedicated access table keyed by tenant, severity, and day**, rather than hunting inside the per-device table:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_tenant_severity_day (
  tenant_id text,
  severity text,
  bucket_day date,
  event_time timestamp,
  alert_id uuid,
  device_id text,
  message text,
  PRIMARY KEY (
    (tenant_id, severity, bucket_day),
    event_time,
    alert_id
  )
) WITH CLUSTERING ORDER BY (event_time DESC, alert_id DESC);
~~~

Query for one day:

~~~sql
SELECT event_time, alert_id, device_id, message
FROM telemetry.alerts_by_tenant_severity_day
WHERE tenant_id = 'acme'
  AND severity = 'CRITICAL'
  AND bucket_day = '2026-11-14'
LIMIT 50;
~~~

To cover 7 days, the application knows there are at most **7 daily partitions** for that tenant and severity. It can read day by day from newest to oldest, merge by **event_time DESC, alert_id DESC**, stop once 50 results are gathered, and handle ties consistently per the pagination contract.

**This is query-driven data modeling**: the same event can be written to the device-history table and, if it is an alert, to the tenant-alert table. The second table provides another business read path.

### Two-Access-Path Diagram

~~~mermaid
flowchart TD
    E["Event emitted from device"] --> W["Event ingestion service"]
    W --> D["events_by_device_hour"]
    W --> A["alerts_by_tenant_severity_day, if alert"]
    D --> P["API: single-device log"]
    A --> Q["API: tenant-wide alerts"]
    E --> R["Analytics stream when needed"]
    R --> S["Analytics warehouse / multi-tenant reporting"]
~~~

Writing to two tables **does not automatically guarantee multi-table atomicity**. If the device-table write succeeds while the alert-table write fails, the two screens will be temporarily inconsistent. You must define:

1. Which data source is the **business source of truth**.
2. Retries and idempotency when writing events; **event_id/alert_id** must remain stable across retries.
3. How to replay or rebuild the alert table if a consumer fails.
4. Acceptable sync lag and backlog monitoring.
5. TTL/deletion policies so the two tables do not unintentionally retain data for mismatched periods.

Do not treat a **Cassandra batch** as a speed-up trick for multi-partition writes. Multi-partition batches have specific overhead and semantics; they are not equivalent to relational transactions with full isolation, nor do they replace business-level consistency design.

### Conditions Requiring Re-Evaluation

If a very large tenant generates millions of CRITICAL alerts per day, a **(tenant, severity, day)** partition can still grow too wide or too hot. You can switch to hourly buckets or shard further with **shard_id**:

~~~text
(tenant_id, severity, bucket_hour, shard_id)
~~~

Then reading top 50 must query multiple shards across relevant hours and merge; calculate **shards × buckets** upfront. Sharding improves write dispersion at the cost of read complexity, so base it on real load figures and fan-out budgets.

## 10. Can Indexes Replace Creating Separate Tables?

Cassandra and wide-column databases have varying indexing capabilities. In some Cassandra versions/configurations, **secondary indexes** or **Storage-Attached Indexing (SAI)** can support queries on columns outside the partition key.

Yet the right question is not "can an index be created?" but rather:

- Is the index supported on the running version/distribution?
- Does the filter have suitable **selectivity**?
- Must the index query across many nodes/partitions before gathering enough results?
- Does the query need **global newest ORDER BY**, or just find candidates and handle ordering in the application?
- How much do write load, updates, tombstones, and index storage overhead grow?
- Do multi-predicate combinations and index consistency guarantees satisfy the contract?

For instance, **severity = CRITICAL** may have low selectivity if CRITICAL events are numerous. An index does not automatically make "top 50 newest across 90 days cluster-wide" cheap, especially when chronological ordering is not directly served by that access path.

### Purpose-Based Options

| Purpose | Candidate Approach | Trade-offs |
|---|---|---|
| Fetch one device's events over a few hours | Table partitioned by device × hour | Great for the targeted read path; many buckets for very long lookups |
| Fetch alerts by tenant and severity | Table by tenant × severity × time bucket | Duplicates data per access pattern; requires synchronization |
| Filter by other attributes on large data | Secondary index/SAI if supported and benchmarked | Index cost; query restrictions vary by version |
| Flexible full-text and multi-field search | Search engine synced from source data | Operational overhead, sync lag |
| Cluster-wide multi-month scans and aggregations | Analytics warehouse / batch processing | Data may lag; queries differ from transactional APIs |
| Ad-hoc administrator queries | Background job with resource caps and progress tracking | Does not always satisfy instant-response expectations |

**Materialized views** or a set of read models can help in systems that support them, but understand their synchronization semantics, operational limits, and error-recovery behavior before relying on them for critical paths.

## 11. Full-Table and Token-Range Scans Only Fit When Cost Is Understood

Cassandra allows scan operations such as reading by **token ranges** in specialized tools or background jobs. This differs from online queries targeting a specific partition key.

Under hash/token partitioning:

~~~text
Entire token ring:
  [token range A] [token range B] [token range C] ...

Partition of each (tenant, device, hour):
  -> corresponding token
  -> replicas per cluster topology
~~~

A full-table job can split work across token ranges among multiple workers, manage checkpoints, and read in batches. However:

- **Token order is not chronological order**; scanning ascending tokens is not reading events from oldest to newest.
- Large scans compete with application workloads for I/O, caches, and network bandwidth.
- Stopping mid-scan, restarting, duplicate reads, or mutating data during a scan all require explicit handling rules.
- Concurrency, throughput, and task priority must be throttled so online services do not degrade.
- TTL/tombstone deletions and compaction can make the physical data traversed far exceed the exported result count.

For analytical scans, the standard approach is a **controlled, checkpointed, resource-throttled job**. Do not put a cluster-wide scan behind an API where users expect responses in a few hundred milliseconds.

## 12. Tombstones Make Read and Filter Costs Hard to See

Cassandra uses **tombstones** to represent deleted or TTL-expired data in its distributed storage model. Tombstones propagate deletion state across replicas; old data/tombstones can remain in SSTables until appropriate background cleanup runs.

A query returning 10 live rows may have to traverse vast amounts of deleted or expired data. Therefore, a small returned row count **does not prove** low I/O.

Example event data with TTL:

~~~sql
-- Illustrative example of TTL syntax on write.
-- Key values must match the exact table design.
INSERT INTO telemetry.events_by_device_hour (
  tenant_id, device_id, hour_bucket,
  event_time, event_id, event_type, severity, payload_json
)
VALUES (
  'acme', 'device-08', '2026-11-14T09',
  '2026-11-14T09:42:10Z', 11111111-1111-4111-8111-111111111111,
  'TEMPERATURE_ALERT', 'CRITICAL', '{"celsius":95}'
)
USING TTL 2592000;
~~~

`2592000 seconds` equals 30 days. TTL expires data logically per policy, yet does not mean physical bytes vanish at the exact expiration second, nor that compaction immediately shrinks disk usage.

When designing queries with wide scans, account for:

- Tombstones traversed when reading long ranges.
- TTL/deletion distribution and how the application updates and overwrites rows.
- Compaction strategy and data lifecycle.
- `gc_grace_seconds`, repair cadence, and safety conditions for purging deletes in the specific configuration.
- Risk of large queries or batches hitting latency spikes, timeouts, or tombstone warnings.

Never lower tombstone/repair safety parameters just to "make queries faster" without understanding replica recovery mechanics and the risk of deleted data resurrecting.

## 13. Quantifying Fan-Out, Selectivity, and Read Amplification

To spot hard queries, measure not only latency but also how much data is inspected.

### Query Fan-Out

For a query reading all devices over a range:

\[
\text{Expected Partitions}
\approx \text{Devices to inspect}
\times \text{Buckets/device}
\times \text{Shards/bucket}
\]

With 200 devices × 24 hours × 2 shards, the maximum is:

\[
200 \times 24 \times 2 = 9600\ \text{partitions}
\]

This is the candidate logical partition count under the example design. Some partitions may be empty, multiple replicas serve requests, and drivers may group network calls differently. The figure is useful for setting a **read-path budget**, though it does not replace real metrics.

### Selectivity and Rows Read

Suppose a range holds 1,000,000 events, and only 500 are CRITICAL:

\[
\text{Selectivity}=\frac{500}{1\,000\,000}=0.05\%
\]

Without an access path or index pinpointing those 500 events, the database may have to inspect nearly the entire range just to gather the results, even though the output is only 0.05%.

A conceptual measure:

\[
\text{Read amplification}
=\frac{\text{rows/bytes read or inspected}}{\text{useful rows/bytes returned}}
\]

This is a **conceptual metric**; exact formulas depend on the metrics exposed by the specific system. Not every database exposes a built-in read amplification counter in the same units.

### Resource Budgets to Set Upfront

| Budget | Design Question |
|---|---|
| Maximum time window | Is the API allowed to read 24 hours, 7 days, or 90 days? |
| Max partitions per request | How many buckets/devices/shards may be touched? |
| Concurrency | At most how many sub-queries run in parallel to avoid congestion? |
| Page size and max rows | How many rows/bytes does each response return? |
| Timeouts and retries | Which requests retry, how many times, and can they cause retry storms? |
| p95/p99 latency | At nominal system load, how many users experience slowness? |
| Derived-data lag | How much delay on alert/read-model tables is acceptable? |

Technical limits must align with business UX. If users truly need 90-day lookups, the right solution may be **submitting a background task and returning a result link upon completion**, rather than silently truncating the range to 7 days and presenting it as complete.

## 14. Observing Queries: Look Beyond Execution Time

With Cassandra, tools and versions may provide **tracing**, table statistics, JMX/metrics, warning logs, driver observability, and node monitoring.

Example in **cqlsh**:

~~~sql
TRACING ON;

SELECT event_time, severity
FROM telemetry.events_by_device_hour
WHERE tenant_id = 'acme'
  AND device_id = 'device-08'
  AND hour_bucket = '2026-11-14T09'
LIMIT 20;

TRACING OFF;
~~~

Tracing is used selectively in allowed environments; it carries overhead and should not be enabled indiscriminately on every production query. When optimizing, cross-check these signals:

| Signal | What to Infer |
|---|---|
| **Partition key and clustering range in requests** | Is the driver targeting the right partition and bounding the range? |
| **Partitions/buckets queried by the application** | Does real fan-out stay within budget? |
| **Token scans or filtering** | Is the query traversing a wider dataset than the output? |
| **Rows/bytes returned, page size** | Do responses fit system capacity and UI needs? |
| **Read latency p95/p99** | How do typical requests and the slow tail behave under load? |
| **Read timeouts, unavailable errors, retries** | Is the query too heavy, or are network/replication unhealthy? |
| **Partition size / rows per partition** | Has a device/bucket/tenant grown too large? |
| **Tombstones scanned / tombstone warnings** | Are deleted/expired rows slowing down reads? |
| **Compaction, disk I/O, cache hits, CPU** | Are physical and operational costs rising with this query pattern? |
| **Derived-table sync lag** | Is API B missing the newest alerts? |

You cannot conclude a "good query" from a single run against three sample partitions. Simulate large datasets, skewed tenants, realistic device counts, severity ratios, TTLs, and production-like concurrency.

### Classic Case: A Query Returning Few Rows Still Times Out

~~~text
Requirement:
  20 newest CRITICAL alerts system-wide

Table has:
  partition by tenant + device + hour
  severity is only a regular column

Query:
  does not pinpoint partition, filters many rows

Outcome:
  may find only 20 rows after reading massive amounts of data,
  causing timeouts or high latency
~~~

Changing **LIMIT 20** to **LIMIT 10** does not fix the root cause. You must fix the **access path**: an alert table aligned with the query dimension, a benchmarked index, or an analytics/search pipeline.

## 15. Comparing with Bigtable, HBase, and Other Systems

"Wide-column model" covers a family of concepts; query optimization must follow each product's mechanics.

| System | Typical Addressing | Behavior to Remember on Broad Scans |
|---|---|---|
| **Apache Cassandra** | Partition key routes tokens; clustering columns order inside partitions | CQL restricts partition/clustering predicates; broad filtering can be rejected or costly |
| **Google Cloud Bigtable** | Lexicographically ordered row key; reads one row or row-key range | Prefix/range scans perform well with proper row keys; cell filters do not replace row-key locality |
| **Apache HBase** | Ordered row key; regions serve key ranges | Start/stop row scans are the primary path; filters drop data yet still incur I/O |
| **Amazon DynamoDB** | Table/index partition key and sort key; Query or Scan | Keyed Query is efficient; Scan reads broadly, and FilterExpression does not cut pre-filter read consumption like a key lookup |

In Bigtable/HBase, **ordered row keys** give prefix and range design a different meaning than Cassandra's partition token hashing. For instance, a key like **tenant#date#device#event** enables prefix range scans, yet risks hotspots when timestamps increase monotonically. Do not apply "one hourly Cassandra partition" rules verbatim to Bigtable row-key range scans.

In DynamoDB, **FilterExpression** on a Query/Scan does not turn a Scan into a direct index read. It can return fewer items than were read to evaluate the filter; monitor that product's read capacity and pagination. These semantics and limits differ from Cassandra's **ALLOW FILTERING**.

## 16. Common Design Mistakes

| Mistake | Why It Fails Requirements | Fix |
|---|---|---|
| Choosing a partition key field rarely sent by the API | Query cannot pinpoint the partition | Start from real access patterns and inputs |
| Storing all events of a device in an unbucketed partition | Unbounded partition growth, hard long-range scans | Time bucketing sized to load and read needs |
| Making buckets tiny for all data | Multi-day queries trigger huge fan-out | Calculate buckets touched per query |
| Adding **ALLOW FILTERING** so every query runs | Only accepts scan risk, builds no good read path | Design tables/indexes around queries |
| Seeing a small **LIMIT** and assuming the query is cheap | May inspect huge row counts just to return a few | Monitor read work, selectivity, and tombstones |
| Assuming **ORDER BY** sorts the entire cluster | Clustering order only applies within supported bounds | Merge across partitions or build a read-path table |
| Building a single table for every screen | Device queries and tenant queries need different keys | Consider multiple access tables/read models |
| Duplicating tables without retries/reconciliation | Read paths can display inconsistent data | Stable event IDs, idempotency, replay, and metrics |
| Firing 10,000 partitions simultaneously | Causes traffic spikes, timeouts, retry storms | Cap fan-out and concurrency, or change architecture |
| Ignoring tombstones during optimization | Low-result scans can still be heavy | Measure tombstones, TTLs, compaction, and partition size |
| Using transactional tables for system-wide ad-hoc reports | Contends for resources with core APIs | Appropriate data pipelines and analytics warehouses |

## 17. Query Design Workflow When Read Scope Expands

A reusable workflow:

**Step 1 — Write the query contract.** Does the caller know tenant, device, time range, event type, or severity? Does it need details or aggregates? How fresh must results be?

**Step 2 — Derive the partition key from the contract.** If an exact key can be constructed, the query can pinpoint data. If only a set of keys can be constructed, count them. If none can be constructed, find another access path.

**Step 3 — Evaluate clustering.** Is data inside each partition ordered in the read direction? Can time ranges and LIMIT apply before loading payloads?

**Step 4 — Estimate partition sizes and counts.** Use write rate × size × bucket duration; account for tenants/devices above average load.

**Step 5 — Pick the read path.** An existing table, a bounded set of partitions, a derived data table, a suitable index, or a separate analytics service?

**Step 6 — Finalize sync and lifecycle.** If using derived tables, define source of truth, retries, deduplication, TTL, deletes, and reconciliation.

**Step 7 — Set budgets and measure.** Fan-out, page size, p95/p99 latency, tombstones, throughput, disk/compaction, and operational cost.

~~~mermaid
flowchart TD
    A["Query input"] --> B{"Can one partition key be built?"}
    B -->|Yes| C["Bounded clustering range + LIMIT"]
    B -->|No| D{"Can a few specific partitions be built?"}
    D -->|Yes| E["Bounded fan-out + merge + paging"]
    D -->|No| F{"Is a suitable supported query/index available?"}
    F -->|Yes| G["Benchmark index on real workload"]
    F -->|No| H["Design access table or analytics"]
    C --> I["Measure latency, row count, and tombstones"]
    E --> I
    G --> I
    H --> I
    I --> J{"Meets SLO and cost?"}
    J -->|No| A
    J -->|Yes| K["Monitor as load and data grow"]
~~~

## 18. Applied Exercises

### Exercise 1 — Identifying Partitions

For **events_by_device_hour**, identify the partition key, clustering columns, and physical order within a partition. Evaluate three queries:

1. Fetch 20 events for **acme/device-08** in hour **2026-11-14T09**.
2. Fetch 20 events for **acme/device-08** over 7 days, without specifying `hour_bucket`.
3. Fetch the 20 newest CRITICAL events across tenant **acme**.

Which query directly uses the primary-key path? For the remaining two queries, how many buckets are needed or how must the access pattern change?

### Exercise 2 — Choosing Bucket Size

A device writes 8 events/second, each 700 bytes before overhead/compression. Calculate row counts and raw bytes for partitions by **hour** and by **day**. If the API usually reads 6 hours but occasionally reads 30 days, explain the trade-off between partition size and number of partitions queried.

### Exercise 3 — Why LIMIT Is Not Enough

A table holds 5 million events and only 0.01% match the desired severity. A developer runs **ALLOW FILTERING LIMIT 10** and assumes the database only needs to read 10 rows. Show the difference between rows read and rows returned, and propose how to define a new access path.

### Exercise 4 — Tenant-Wide Alert Screen

Design a table to query the 50 newest CRITICAL events over 7 days per tenant. If a large tenant produces 5 million alerts/day, propose suitable time buckets/shards, state the maximum partitions inspected when reading 7 days, and describe how to merge chronological order.

### Exercise 5 — Preventing Drift in Replicated Tables

An event is written to **events_by_device_hour**, but writing **alerts_by_tenant_severity_day** fails due to a timeout. Describe idempotent retries, how to detect missing data in the alert table, and how to handle an event replayed hours later.

### Exercise 6 — Multi-Month Analytical Queries

The analytics team needs to aggregate the CRITICAL ratio per device type across all tenants over 180 days. Evaluate why fan-out from the transactional API is unsuitable. Propose the stages from source data to an analytics warehouse, specifying data freshness, backfill mechanisms, and data validation.

### Exercise 7 — Diagnosing Unexpectedly Slow Latency

Two queries both return 20 rows from the same partition key, yet one is fast and the other is very slow. Investigate differences in clustering range, rows traversed, tombstones, partition size, cache, and compaction. State which metrics or tracing outputs help verify each hypothesis.

When solving these exercises, present the chain **business inputs → partition/clustering keys → partitions and rows inspected → filtering, sorting, pagination → measured cost**. This is the core skill in wide-column modeling: understanding the exact data scope a query forces the system to read, and choosing the right access path rather than relying on **WHERE** or **LIMIT** syntax hoping the database optimizes it automatically.
