# Limits of JOIN, Arbitrary Filtering, and Aggregation Across Wide Datasets

> **Chapter:** CQL and CqlTemplate  
> **Scope:** Spring Data Cassandra, Apache Cassandra, `CqlTemplate`, `CassandraTemplate`, and the Java driver.  
> **Goal:** accurately recognize the limits of `JOIN`, `ALLOW FILTERING`, `GROUP BY`, and multi-partition counts/aggregations; design query-driven tables, pre-aggregate data, and use `CqlTemplate` within its proper scope.

## 1. The Problem: A Dashboard Needs Different Queries Than Device History

An IoT system stores millions of temperature, low-battery, and disconnect events every day. Current APIs already answer: “50 newest events for **one device on one UTC day**.” Product wants to add a dashboard:

1. Display events alongside device names and branch/site names.
2. Filter `BATTERY_LOW` events across **all devices at a site** within 24 hours.
3. Plot a chart of **alerts per hour** and find the **top 10 devices with the most errors over 7 days**.

If accustomed to relational SQL, a developer might try writing a single query with `JOIN`, flexible `WHERE`, `GROUP BY`, and `ORDER BY COUNT(*) DESC`. Cassandra is not a general-purpose relational/OLAP query engine. Data is distributed by **partition key** and ordered within a partition by **clustering columns**. Access paths must be designed upfront.

`CqlTemplate` helps execute CQL, bind parameters, map results, and translate exceptions; it **does not add JOINs or a multi-table query optimizer**.

After this lesson, you will know how to distinguish a query with predictable cost from a wide scan job, and choose the right data model and pipeline for each kind of report.

## 2. Source Schema: Keys Serve Only Specific Read Patterns

Assume the keyspace and tables are created via migrations. The replication example below is solely for a single-node Cassandra setup:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    tenant_id   uuid,
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    site_id     uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id ASC
);

CREATE TABLE IF NOT EXISTS telemetry.devices_by_id (
    tenant_id    uuid,
    device_id    uuid,
    site_id      uuid,
    display_name text,
    PRIMARY KEY ((tenant_id), device_id)
);

CREATE TABLE IF NOT EXISTS telemetry.sites_by_id (
    tenant_id uuid,
    site_id   uuid,
    site_name text,
    PRIMARY KEY ((tenant_id), site_id)
);
~~~

In multi-node/multi-datacenter production environments, choose `NetworkTopologyStrategy` and replication factors matching actual topology. Never copy the example's `SimpleStrategy`/RF=1 configuration into production infrastructure.

| Event Table Component | Role | What It Supports |
| --- | --- | --- |
| `tenant_id, device_id, event_day` | Composite partition key | Locates where one device's events for a day are stored |
| `event_time DESC` | First clustering column | Newer events come first within the partition |
| `event_id ASC` | Second clustering column | Disambiguates events sharing the same millisecond |
| `site_id, event_type, payload` | Regular columns | Store information; do **not** automatically create a cluster-wide lookup index |

Query matching the access pattern:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Cassandra has the full partition key for routing; data inside the partition is already in clustering order. However, knowing only `site_id` and `event_type` does **not** identify the relevant device partitions. A table optimized for device history does not automatically serve site-wide dashboards.

## 3. CQL Does Not Support JOINs Between Tables

CQL `SELECT` reads from **one table**. Joining events, devices, and sites like relational SQL is **invalid** in Cassandra:

~~~sql
-- PSEUDO-SQL THAT CANNOT RUN IN CASSANDRA:
SELECT e.event_time, d.display_name, s.site_name
FROM events_by_device_day e
JOIN devices_by_id d ON e.device_id = d.device_id
JOIN sites_by_id s ON e.site_id = s.site_id
WHERE e.event_type = 'BATTERY_LOW';
~~~

Cassandra also has no relational-SQL-style subqueries to replace JOINs in this statement. The reason lies in the distributed model: each table has its own partition key, and data can live on different nodes. Arbitrary JOIN queries would require fan-out, massive data shuffling, and multi-node processing, contradicting Cassandra's goal of predictable read latency.

**No JOIN support at the CQL layer does not mean the UI cannot combine information.** Three common approaches exist:

- **Denormalization:** write display fields like device/site names directly into the dashboard's read table.
- **Application-side lookup:** if only a few known partition keys are involved, read metadata via a few queries and combine in the service layer.
- **Separate systems:** if broad cross-table linking, ad hoc filtering, and frequent analytics are required, stream data to a search engine, OLAP store, or data warehouse.

Each approach carries different costs; choose based on access patterns, row counts, acceptable data lag, and operational capacity.

## 4. When Does an Application-Side Join Make Sense?

For **one event's** detail screen, you can perform:

~~~text
1. Read the event by full primary key.
2. Read the device by (tenant_id, device_id).
3. Read the site by (tenant_id, site_id).
4. Combine all three results in Java.
~~~

That is just a handful of reads with **known partition keys**. Once latency and query frequency are measured, this can be completely reasonable.

However, if a page returns 1,000 events and the service fetches metadata separately for each event:

~~~text
1 query to fetch the event list
+ 1,000 queries to fetch device info
+ 1,000 queries to fetch site info
= up to 2,001 reads
~~~

That is an application-layer **N+1** bug. Deduplicate repeated IDs, cache results, cap row counts, or build projections pre-populated with display fields. Never fire thousands of unbounded parallel requests simply because Java supports async execution.

If storing `display_name` in an alerts table, clarify data semantics: **the name at the time the event occurred** or **the current name**? Snapshots rarely need historical updates; current names require lookups or projection synchronization whenever a device is renamed. That is a business decision, not a `CqlTemplate` option.

## 5. WHERE Conditions Must Align with the Key Model

Valid query on the event table:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_time >= '2026-11-25T08:00:00Z'
  AND event_time <  '2026-11-25T10:00:00Z';
~~~

This queries a single partition with a range on the first clustering column.

Conversely:

~~~sql
-- Does not align with the table's primary key:
SELECT *
FROM telemetry.events_by_device_day
WHERE site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW';
~~~

Both conditions here target regular columns; there is no partition key for Cassandra to locate the needed rows. Cassandra may reject the query or demand filtering, depending on schema, indexes, and version.

**A query that executes does not prove it scales under load.** On large datasets, estimate partitions touched, rows scanned, and bytes transferred—not merely the final row count returned to the client.

## 6. ALLOW FILTERING Is Not a Query Optimization

CQL supports `ALLOW FILTERING`:

~~~sql
-- Illustrative statement; do not use as a routine production API:
SELECT *
FROM telemetry.events_by_device_day
WHERE site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW'
ALLOW FILTERING;
~~~

This syntax allows server-side filtering for certain queries even when Cassandra must inspect many rows/partitions to locate matches. Yet it **creates no index**, **does not replace a partition key**, and **does not guarantee work scales with the final result count**.

Suppose the table holds 100 million events, and only a tiny fraction are `BATTERY_LOW` for a given site. To return 50 matching events, the system may have to scan vastly more data than 50 rows.

### LIMIT Does Not Protect Against Expensive Scans

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE event_type = 'BATTERY_LOW'
LIMIT 50
ALLOW FILTERING;
~~~

`LIMIT 50` caps the **number of returned results**, not the number of rows Cassandra reads from disk before filtering. If matches are sparse, the query can burn heavy I/O and latency despite a tiny response.

Consider `ALLOW FILTERING` only when you are certain the dataset is small/bounded or for specialized, capped, and benchmarked tasks. Never make it the default for multi-user APIs.

## 7. Secondary Indexes and SAI Have Their Own Limits

Cassandra offers various indexing options, including traditional secondary indexes and Storage-Attached Indexes (SAI) on supported versions/platforms. Indexes can assist certain filter queries, but do not turn Cassandra into a relational JOIN/OLAP engine.

When evaluating an index, ask:

1. Which Cassandra version is the cluster running, and which index types are supported?
2. What are the cardinality and selectivity of `event_type`/`site_id`?
3. How many nodes and partitions must an indexed query contact?
4. Is a global `ORDER BY event_time DESC` required, or must results still be merged?
5. What are the build, storage, write-amplification, and operational costs?
6. Do p95/p99 latencies meet targets for the largest site/tenant and during alert storms?

Adding an index on `event_type` **does not** automatically solve “50 newest events for a site” across thousands of device–day partitions. For stable business queries, a dedicated read table keyed by site/type/day usually bounds read volume much better.

## 8. Cassandra GROUP BY Is Not SQL GROUP BY

CQL includes `GROUP BY`, but only permits grouping by **primary key columns**, respecting key order and constraints. It does not support arbitrary grouping on any regular column.

Example request for stats by site and event type:

~~~sql
-- NOT VALID CQL on the source table:
SELECT site_id, event_type, COUNT(*)
FROM telemetry.events_by_device_day
GROUP BY site_id, event_type;
~~~

`site_id` and `event_type` are regular columns in this table, so they cannot be used for a cluster-wide general-purpose `GROUP BY`.

Limits to remember:

- Grouping is restricted to **primary key** columns following CQL ordering rules.
- When a leading key component is fixed by equality, CQL rules allow omitting it from `GROUP BY`.
- Aggregations must still process all rows within the query scope; `GROUP BY` does not materialize pre-computed stats tables.
- Cassandra does not offer a full SQL warehouse analytics toolkit with arbitrary `HAVING`, window functions, and cluster-wide sorting by aggregate.
- Multi-partition queries can incur costs across many nodes; do not infer `GROUP BY` makes aggregation cheap merely because syntax accepts it.

Needs like “hourly alert counts grouped by site” are usually better served by pre-computed **rollup tables**.

## 9. COUNT(*) Has Syntax Support, Not Zero Cost

Counting **within a known partition** is valid:

~~~sql
SELECT COUNT(*)
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25';
~~~

Cassandra must still read through matching rows to compute the count. It does not maintain an exact, instant, free row counter for arbitrary datasets.

| Requirement | Run COUNT on Source Table? | Better Approach |
| --- | --- | --- |
| Count a few hundred events in a small partition | Acceptable if infrequent and benchmarked | `COUNT(*)` with full partition key |
| Count 3 million rows in a huge partition | High cost; avoid calling frequently | Split into smaller buckets or store summaries |
| Count all events for a tenant over 30 days | Must read many partitions | Pre-aggregation or analytics pipeline |
| Hourly alert totals for a site | Wide filtering/aggregation on source table | Rollup by site/type/day/hour |
| Top 10 error-prone devices last week | No general top-N SQL aggregate | Top-N snapshot table or OLAP |

Do not use `LIMIT` to “speed up a full count”: capping scanned rows or returned results changes the meaning so it is no longer a **total**.

Counts also depend on write/read timing, consistency, TTLs/tombstones, and late-arriving data. If a product requires strict accuracy over a time window, establish synchronization, snapshot versioning, and reconciliation rules.

## 10. SUM, AVG, and Other Aggregates Also Read Data

CQL offers aggregate functions such as `SUM`, `AVG`, `MIN`, and `MAX` depending on version and supported data types. Yet the server returning one aggregate value **does not mean it only read one row**.

Suppose the table already had a numeric `temperature_celsius` column added by migration:

~~~sql
-- Illustrative only when column temperature_celsius actually exists:
SELECT AVG(temperature_celsius)
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25';
~~~

Even within one partition, the computation can read vast numbers of events. Requirements like “system-wide hourly average temperature for the year” call for a different aggregation/analytics model; you cannot simply raise timeouts on `AVG`.

Clarify: compute **directly on raw data** or read **pre-aggregated numbers**? Is lag acceptable? How are late events folded into buckets? If historical data is corrected/deleted, are metrics recomputed? Those answers determine the architecture.

## 11. ORDER BY and LIMIT Do Not Perform Cluster-Wide Top-N

On `events_by_device_day`, `CLUSTERING ORDER BY (event_time DESC, event_id ASC)` only orders rows **within a partition**. You cannot write a general query:

~~~sql
-- SQL-style intent, not a valid access pattern:
SELECT *
FROM telemetry.events_by_device_day
ORDER BY event_time DESC
LIMIT 50;
~~~

Cassandra does not gather every partition into one place for cluster-wide sorting like a relational engine.

Distinguish clearly:

- `LIMIT 50`: caps rows returned by the query.
- **Fetch page size:** target row count retrieved by the driver per fetch round-trip; not a total limit.
- **Paging state:** continuation state for the exact same query; not a random-access offset.
- `PER PARTITION LIMIT`: per-partition cap in applicable queries; not a global top-N.
- `ORDER BY`: bound to clustering order, not arbitrary sorting by regular columns or aggregates.

To serve “50 newest events for a site,” create a read table keyed by site and time bucket, then merge a bounded set of known buckets in the application.

## 12. Read Table by Site/Type/Day Instead of Broad Filtering

Access pattern Q2:

~~~text
Input: tenantId, siteId, eventType, from/to, cursor
Sort:  event_time DESC, device_id ASC, event_id ASC
Limit: 50 alerts/page
Scope: up to 24 hours, in UTC
~~~

Denormalized table:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_site_type_day (
    tenant_id    uuid,
    site_id      uuid,
    event_type   text,
    event_day    date,
    event_time   timestamp,
    device_id    uuid,
    event_id     uuid,
    display_name text,
    message      text,
    PRIMARY KEY (
        (tenant_id, site_id, event_type, event_day),
        event_time, device_id, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, device_id ASC, event_id ASC
);
~~~

Explanation:

- `tenant_id + site_id + event_type + event_day` forms a partition tailored to the API filter.
- `event_time DESC` provides newest-first ordering inside the partition.
- `device_id + event_id` prevents overwriting distinct events at the same timestamp and enforces deterministic tie-breaking.
- `display_name` serves the UI without per-row JOINs.
- `message` is a compact projection—no need to duplicate the entire payload if the UI does not use it.

Query:

~~~sql
SELECT event_time, device_id, event_id, display_name, message
FROM telemetry.alerts_by_site_type_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW'
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

The query supplies the full partition key and needs no `ALLOW FILTERING`. For a 24-hour window crossing UTC midnight, read at most two daily partitions and merge in the application, preserving proper continuation state per bucket.

If a site sees very high alert volume, a daily bucket can become a hot partition; measure bytes/partition, row counts, p95/p99 latency, and burst traffic to decide on hourly buckets or sharding. Sharding increases partition count and merge complexity.

## 13. Denormalization and Synchronizing Data Across Tables

A projection table does not automatically receive data from a source table just because they share column names.

~~~mermaid
flowchart LR
    A["Device sends event"] --> B["Ingest / event log"]
    B --> C["events_by_device_day"]
    B --> D{"Event needed by dashboard?"}
    D -->|Yes| E["alerts_by_site_type_day"]
    D -->|No| F["Skip projection"]
    E --> G["Site alerts API"]
    C --> H["Device timeline API"]
~~~

If writing the source table succeeds while the projector fails, the dashboard table temporarily lacks data. Maintain a replayable event source, stable event IDs, idempotent retries, checkpoints, and reconciliation jobs. Two writes to two tables/partitions **do not automatically form a multi-table ACID transaction**.

Consistency settings like `LOCAL_QUORUM` govern replica responses per read/write; they **do not push events to projection tables** when consumers lag. Monitor projection lag and agree on acceptable data freshness with product.

## 14. How Does CqlTemplate Differ from CassandraTemplate and CqlSession?

| API | Level | When to Use |
| --- | --- | --- |
| `CqlTemplate` | Execute CQL, bind parameters, map rows via callbacks | Need control over CQL and lightweight projections |
| `CassandraTemplate` | Entity mapping, `Query`/`Criteria`, CRUD | Domain-entity-centric business logic |
| `CassandraRepository` | CRUD interfaces and query methods | Simple, stable queries |
| `CqlSession` | Java driver, detailed statement/paging/timeout options | Need lower-level control and explicit paging state handling |

`CqlTemplate` lives in package `org.springframework.data.cassandra.core.cql.CqlTemplate`. It executes CQL, manages resources around operations, and translates Cassandra exceptions into Spring `DataAccessException`s. `CassandraTemplate` focuses on entity mapping.

Both must still respect partition keys and CQL constraints. If a query violates the data model, switching from a repository to a template **will not make it efficient**.

Spring Boot with the Cassandra starter can auto-configure `CqlTemplate`, `CassandraTemplate`, and `CqlSession`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
~~~

Connection example (datacenter must match the real environment):

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
~~~

Create schemas via migrations before using the template. `schema-action: none` does not auto-create keyspaces or tables.

## 15. Reading One Partition with CqlTemplate and RowMapper

Java example using bind markers, never concatenating HTTP values into CQL:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class EventTimelineDao {
    private final CqlTemplate cqlTemplate;

    public EventTimelineDao(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public record EventView(
        Instant time, UUID eventId, String type, String payload
    ) { }

    public List<EventView> latest(
            UUID tenantId, UUID deviceId, LocalDate utcDay) {

        String cql =
            "SELECT event_time, event_id, event_type, payload "
          + "FROM telemetry.events_by_device_day "
          + "WHERE tenant_id = ? AND device_id = ? "
          + "AND event_day = ? LIMIT 50";

        return cqlTemplate.query(
            cql,
            (row, rowNum) -> new EventView(
                row.getInstant("event_time"),
                row.getUuid("event_id"),
                row.getString("event_type"),
                row.getString("payload")
            ),
            tenantId, deviceId, utcDay
        );
    }
}
~~~

`query(String, RowMapper<T>, Object... args)` uses prepared/bound parameters and returns mapped results. It performs no table JOINs: each `row` comes from a valid `SELECT` on **a single table**.

The query targets one partition with full keys and `LIMIT 50`. For multi-request pagination, use the driver's paging state or Spring Data's `Slice`/`CassandraPageRequest`. A returned `List` does not carry a continuation token. Never load millions of rows into a `List` just because the driver supports fetch paging.

## 16. CqlTemplate.queryForObject Can Count, But Does Not Make COUNT Cheap

Example suitable only within a bounded partition and at reasonable frequency:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class EventCountDao {
    private final CqlTemplate cqlTemplate;

    public EventCountDao(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public long countDeviceDay(
            UUID tenantId, UUID deviceId, LocalDate day) {

        Long value = cqlTemplate.queryForObject(
            "SELECT COUNT(*) FROM telemetry.events_by_device_day "
          + "WHERE tenant_id = ? AND device_id = ? "
          + "AND event_day = ?",
            Long.class,
            tenantId, deviceId, day
        );

        return value == null ? 0 : value;
    }
}
~~~

`queryForObject` converts a single-row/single-column result to `Long`, but does not change the complexity of `COUNT(*)`. Cassandra must still process all data within the counted scope.

Dangerous example:

~~~java
// Anti-pattern: do not call routinely on large tables.
Long total = cqlTemplate.queryForObject(
    "SELECT COUNT(*) FROM telemetry.events_by_device_day",
    Long.class
);
~~~

Although syntactically valid CQL, this counts across a wide table and can generate massive load. Never use it to render a “total system events” badge every time a user loads the dashboard.

## 17. CqlTemplate.execute Fits Keyed DML, Not Fixing Access Patterns

Example updating a device name using the exact partition and clustering keys of the metadata table:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlTemplate;

public class DeviceNameWriter {
    private final CqlTemplate template;

    public DeviceNameWriter(CqlTemplate template) {
        this.template = template;
    }

    public void rename(UUID tenantId, UUID deviceId, String newName) {
        if (tenantId == null || deviceId == null
                || newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid input");
        }

        template.execute(
            "UPDATE telemetry.devices_by_id "
          + "SET display_name = ? "
          + "WHERE tenant_id = ? AND device_id = ?",
            newName, tenantId, deviceId
        );
    }
}
~~~

`CqlTemplate.execute` runs the statement with bound values. Yet no method on the template turns CQL missing a partition key into a fast read path. For custom consistency, page size, or timeouts, consult the driver/template configuration for your version.

## 18. Building a Rollup Table for Hourly Alert Charts

Product wants “`BATTERY_LOW` count for site S in each hour of day D.” Re-counting every raw event on every request makes the dashboard expensive. A read-model table holding **pre-computed metrics** works well:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alert_counts_by_site_day (
    tenant_id     uuid,
    site_id       uuid,
    event_type    text,
    metric_day    date,
    hour_utc      timestamp,
    event_count   bigint,
    calculated_at timestamp,
    PRIMARY KEY (
        (tenant_id, site_id, event_type, metric_day),
        hour_utc
    )
) WITH CLUSTERING ORDER BY (hour_utc ASC);
~~~

Each partition represents a site/type/day and holds one row per aggregated hour. Example snapshot write:

~~~sql
INSERT INTO telemetry.alert_counts_by_site_day (
    tenant_id, site_id, event_type, metric_day,
    hour_utc, event_count, calculated_at
) VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    'BATTERY_LOW',
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    126,
    '2026-11-25T08:05:00Z'
);
~~~

Dashboard read:

~~~sql
SELECT hour_utc, event_count
FROM telemetry.alert_counts_by_site_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW'
  AND metric_day = '2026-11-25';
~~~

With just a couple dozen rollup rows, loading the chart is vastly more stable than scanning all raw events. In exchange, you need a computation pipeline, retry handling, and late-data handling.

### Do Not Increment bigint with Addition Like Regular SQL

CQL does not allow `UPDATE event_count = event_count + 1` on a regular `bigint` column as SQL does. Counter-style increments belong to **counter columns**, which carry different semantics and are not automatically idempotent if events replay.

A more resilient design is:

1. Use stable event IDs and a replayable event source.
2. Deduplicate or reconcile in stream/batch processors per an explicit contract.
3. Sum by `(tenant, site, type, hour)`.
4. Upsert the **computed snapshot** at its full primary key.
5. Keep a version/timestamp and rules preventing older snapshots from overwriting newer ones.
6. Adjust buckets on late events or edits/deletes, monitoring lag and drift.

Counter tables can suit certain workloads, yet increments are non-idempotent under uncontrolled retries. Avoid counters as the default for reports demanding strict accuracy.

## 19. 7-Day Top-N Requires Processing Outside a Single CQL SELECT

Requirement: “Top 10 devices with the most `DISCONNECTED` events in the past seven days.”

A SQL-style idea:

~~~sql
-- NOT a valid CQL query on the source table:
SELECT device_id, COUNT(*) AS n
FROM telemetry.events_by_device_day
WHERE event_type = 'DISCONNECTED'
GROUP BY device_id
ORDER BY n DESC
LIMIT 10;
~~~

There is no access path by event type, and no cluster-wide top-N aggregate/sort like a SQL warehouse.

Practical approach:

- Aggregate events by device/site/day or hourly windows in stream/batch jobs.
- Compute top-N for a given site/tenant and agreed time window.
- Write the **top-N snapshot** to a read-model table or analytics store.
- APIs read the pre-ordered snapshot table (`count DESC` then `device_id ASC` as tie-breaker).
- Document snapshot timestamp, update lag, and late-event handling.

If the product wants arbitrary filter combinations, long time horizons, and multi-dimensional grouping, a search engine, warehouse, or OLAP store fits far better than creating Cassandra tables for every combination.

## 20. Multi-Partition Fan-Out Must Be Bounded

A stopgap for the site dashboard is fetching the device list and querying each device/day:

~~~text
2,000 devices × 2 days
= up to 4,000 partition reads
+ metadata lookups
+ merge/sort results
~~~

This can severely stress the coordinator, network, CPU, application RAM, and tail latency. For very few devices and low query rates, fan-out may be acceptable if measured; for frequent dashboards, use projections.

If fan-out is unavoidable:

- Cap maximum devices, day buckets, rows, and concurrency.
- Query each source using its proper partition key.
- Merge streams already ordered by clustering time; avoid buffering every row in RAM.
- Maintain separate paging states per partition; never reuse state across different filters/buckets.
- Pin `from`/`to` across multi-request pagination and enforce tenant/site authorization.
- Monitor p95/p99, request timeouts, and partitions per API call.
- Define a load threshold for migrating to a read model.

`CqlTemplate` can execute individual component queries, yet application-side joining/merging remains the service's responsibility.

## 21. Offline Wide Queries Differ from Online Wide Queries

Not every multi-row read is wrong. Backfills, historical exports, and analytics often require reading across many partitions. The problem is **letting those jobs contend with interactive HTTP APIs**, or reading unboundedly without checkpoints or cluster impact measurements.

For offline jobs, you can:

- Read known partitions/buckets from a controlled catalog.
- Split token ranges using suitable tools/pipelines to scan data with bounded concurrency.
- Use Spark/ETL, CDC, or event logs to move data into a data lake or warehouse.
- Break work into checkpoints resumable after failures.
- Configure dedicated schedules, throughput caps, rows/batch, and cluster budgets.
- Monitor impact on online latency, compaction, I/O, and error rates.

**A small driver fetch page size does not turn reading 200 million rows into a lightweight task.** It only bounds rows per fetch round-trip; if the client keeps iterating to the end, all data is still processed.

## 22. Decision Table by Access Pattern

| Goal | Preferred Approach | What to Avoid |
| --- | --- | --- |
| History for one device/day | Full partition key, clustering, and `LIMIT`/paging | Cluster-wide `SELECT *` then Java filtering |
| Single event details by full key | `CassandraRepository.findById` / full-key CQL | Filtering solely by regular columns |
| Device name on detail page | A few keyed lookups or snapshot fields | CQL JOIN |
| Alerts by site/type/day | `alerts_by_site_type_day` table | `ALLOW FILTERING` on the raw event table |
| Hourly count chart | `alert_counts_by_site_day` rollup table | Raw `COUNT(*)` per request |
| Weekly Top-N | Aggregate pipeline + snapshot table | Cluster-wide `GROUP BY` and `ORDER BY COUNT` |
| Multi-dimensional ad hoc queries | Search / OLAP / warehouse | Treating CQL like a SQL warehouse |
| Multi-year backfill | Checkpointed, load-bounded offline job | Unbounded synchronous HTTP requests |

The cost of extra projection tables lies in writes, sync, backfills, and storage. In return, critical APIs read a small set of partitions with predictable latency. Decide based on **total cost** and business requirements.

## 23. Performance and Operational Controls

Before shipping new queries to production, measure:

| Group | Metrics | Purpose |
| --- | --- | --- |
| API | p50/p95/p99 latency by query ID | Separate timeline, dashboard, and analytics profiles |
| Driver | Timeouts, unavailable errors, retries, page fetches | Spot fan-out and retry storms |
| Query | Partitions touched, rows/bytes read and returned | Real cost relative to final output |
| Cluster | CPU, disk I/O, tombstone scans, compaction | Impact on co-located workloads |
| Model | Rows/partition, largest partition size | Identify hot buckets |
| Index | Scan/selectivity, build and update cost | Verify index effectiveness |
| Pipeline | Lag, replays, duplicates, reconciliation drift | Read-model freshness and accuracy |

Never rely on local tests with a few hundred rows to claim a query scales to hundreds of millions of events. Load representative workloads, including the largest site and simultaneous alert bursts.

Distinguish **client-side timeouts** from Cassandra server errors: raising timeouts does not fix missing partition keys or scanning/counting too much data. Rising retries can also push cluster load even higher.

## 24. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Syntax error on `JOIN` | CQL does not support JOINs | Denormalization, bounded lookups, or analytics |
| `WHERE event_type` unsupported | No suitable routing key or index | Dedicated read table per access pattern |
| `ALLOW FILTERING` runs with terrible p99 | Scans many rows to return few | Fix partition key / read model |
| `LIMIT 50` still times out | LIMIT does not bound prior filtering cost | Avoid wide scans |
| `COUNT(*)` spikes cluster load | Counting across large datasets | Rollups / stream aggregates |
| `GROUP BY site_id` invalid | Regular column, violates CQL rules | Group in pipeline or summary table |
| `ORDER BY event_time` fails to sort cluster-wide | Bound to per-partition clustering order | Read models and bounded merges |
| `CqlTemplate.query` returns too many rows | Unbounded query / draining all pages | Bound queries and use cursors |
| 2,001 metadata queries for one page | N+1 application lookups | Cache/dedup/projections |
| Wrong counter totals after retries | Increments replayed | Idempotency and reconciliation |
| Projection lags behind | Consumer slow/failing | Monitor lag and replay, don't just tweak consistency |
| Page 2 cursor fails | Changed filter/window or mismatched paging state | Bind token to query; cursor per bucket |

## 25. Evaluation Template for a New Query Requirement

~~~text
Query ID:             Q2 — BATTERY_LOW by site
Input:                tenantId, siteId, eventType, from/to, cursor
Output:               50 alerts + display info
Sort:                 event_time DESC, device_id ASC, event_id ASC
Time window:          up to 24h in UTC
Candidate table:      alerts_by_site_type_day
Partition key:        tenant + site + eventType + eventDay
Clustering:           eventTime DESC, deviceId ASC, eventId ASC
Expected partitions:  at most two UTC buckets for 24h
SLO:                  p95/timeout agreed with product
Data freshness:       acceptable projection lag
Risks:                burst traffic, hot partitions, backfill, retries
Validation:           no ALLOW FILTERING, proper paging, reconciliation PASS
~~~

Application sequence:

1. Lock down inputs, filters, sorting, time window, page size, permissions, and freshness.
2. Match every filter against the existing table's partition/clustering keys.
3. Estimate worst-case partitions, rows, and bytes read.
4. Evaluate bounded lookups, denormalization, indexes, or analytics.
5. Choose schemas/pipelines, retry/idempotency rules, TTLs, and backfills.
6. Test with representative data, define SLOs, and monitor rollout.
7. Document which access patterns are **unsupported**; never let `WHERE` expand without limits.

## 26. Practice Exercises

### Exercise A — Joining Devices and Sites

A single-event detail screen needs the device name and site name. Compare a few partition-keyed lookups against writing snapshot info into the read table. When do lookups turn into a dangerous N+1 problem?

**Hint:** one event easily tolerates a couple of lookups; 1,000 events with two metadata queries each become thousands of requests. Use dedup/caching or projections.

### Exercise B — ALLOW FILTERING with LIMIT

Product wants the 50 newest `BATTERY_LOW` events system-wide from the device/day table; a developer adds `ALLOW FILTERING LIMIT 50`. Explain why the query can still scan broadly and propose a partition key for a site/type/day table.

**Hint:** `LIMIT` only caps output rows and cannot locate partitions; keys must align with known user inputs.

### Exercise C — Counting Large Datasets

One partition has 2,000 events, another has 3 million events. Do both `COUNT(*)` queries cost the same? When should you use a rollup?

**Hint:** aggregates must process the counted data; frequent queries or huge partitions should read pre-aggregated metrics.

### Exercise D — GROUP BY Not Following Primary Key

`site_id` and `event_type` are regular columns. Why can't you write `GROUP BY site_id, event_type` like in a SQL warehouse? Sketch a read-model table for metrics by site/type/hour.

**Hint:** CQL `GROUP BY` only accepts primary key columns per key rules, never arbitrary cluster-wide grouping.

### Exercise E — CqlTemplate

Write a `CqlTemplate.query` call with three bind values to read 50 events for a tenant/device/day and map `event_time`, `event_id`, and `event_type` into a DTO. Why doesn't `RowMapper` automatically create JOINs or change partition keys?

**Hint:** refer to `EventTimelineDao`; Java maps results only after Cassandra executes the CQL.

### Exercise F — Rollups and Duplicates

A consumer receives event E twice due to retries. If incrementing a counter each time, how can counts drift? Propose using stable event IDs, snapshot rollups, checkpoints, and reconciliation.

**Hint:** counter increments are non-idempotent under at-least-once delivery; use dedup/replay or bucket recomputation.

### Exercise G — Past Week Top-N

Product wants the 10 devices with the most errors over seven days, ordered and paginated. Why is `ORDER BY COUNT(*) DESC OFFSET 10` unsuitable? Propose a batch/stream pipeline and top-N snapshot table.

**Hint:** pin the window, snapshot version, tie-breaker, and continuation token—or use OLAP.

### Exercise H — Online vs. Offline

A backfill job needs to read 100 million events while an API returns 50 rows. Choose reading strategies, concurrency bounds, and metrics for each. Why shouldn't both use the same unbounded query?

**Hint:** online APIs must target exact partitions; offline jobs scan with checkpoints and separate load budgets without competing endlessly for resources.

**Pass criteria:** learners identify the limits of JOIN/ALLOW FILTERING/GROUP BY, explain `COUNT(*)` costs, write valid `CqlTemplate` calls with bound parameters, design projections/rollups with suitable partition keys, and distinguish interactive APIs from analytics.

## 27. Checklist Before Deploying Queries to Production

- [ ] Full partition key or a benchmarked, suitable index is used?
- [ ] Maximum partitions, rows, bytes, and page fetches have been estimated?
- [ ] No reliance on `ALLOW FILTERING` for frequent requests on large tables?
- [ ] No broad `COUNT(*)`/`GROUP BY` used as a dashboard API?
- [ ] `ORDER BY` matches clustering order and partition scope?
- [ ] `LIMIT`, fetch page size, and paging state are properly distinguished?
- [ ] Where a JOIN is needed, have you chosen projections, bounded lookups, or analytics?
- [ ] New read tables have sensible partition keys, buckets, and tie-breakers?
- [ ] Pipelines support replay, idempotency, backfills, and reconciliation?
- [ ] Consistency, data freshness, retention, and tenant/site authorization are defined?
- [ ] Measured p95/p99 latency, timeouts, and burst traffic on representative data?
- [ ] Operational dashboards, canary plans, and rollback strategies are in place?

## References

- [Apache Cassandra — Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): limits of `JOIN`, `GROUP BY`, `WHERE`, `ORDER BY`, `LIMIT`, and `ALLOW FILTERING`.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `SELECT`, aggregation, and primary key syntax.
- [Apache Cassandra — Query-driven Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html): denormalization and access-pattern-driven design.
- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlTemplate`, `RowMapper`, bind parameters, and execute.
- [Spring Data Cassandra — CqlTemplate Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/CqlTemplate.html): `query` and `queryForObject` overloads.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): comparing entity-mapping APIs.
- [Spring Boot — Cassandra](https://docs.spring.io/spring-boot/reference/data/nosql.html): starter and auto-configuration.
