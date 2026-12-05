# @AllowFiltering and the Costs to Evaluate Before Using It

> **Chapter:** Derived Queries  
> **Technologies:** Spring Data Cassandra, CassandraRepository, CassandraTemplate, CQL, and Apache Cassandra.  
> **Goal:** understand accurately how `@AllowFiltering` affects derived queries, why it can make latency unpredictable, and how to replace it with a data model aligned with partition keys, paging, and business requirements.

## 1. Scenario: A Repository Method That Looks Very Reasonable

An IoT system uses Spring Data Cassandra to store events from many devices. Users already have a screen showing the 50 newest events for **one device on a UTC day**. Then the product requests an addition:

> "Show the latest `BATTERY_LOW` events across all devices at a branch."

A developer tries adding the method:

~~~java
List<DeviceEvent> findByEventType(String eventType);
~~~

The method name is valid under Spring Data's **derived query** rules. Yet on a Cassandra table whose primary key is based on device and day, querying by `eventType` can be rejected by the server. The developer adds:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String eventType);
~~~

Now the query runs against demo data, leading the team to think the problem is solved. However, once the cluster holds hundreds of millions of events, that call may have to read massive volumes of data just to find a handful of results.

**Key takeaway:** `@AllowFiltering` is not an optimization directive. It permits Cassandra to perform filtering that the system would otherwise reject or warn against due to unpredictable cost.

## 2. What Do Derived Queries in Spring Data Cassandra Do?

Spring Data generates a query from the repository method name, for example:

~~~java
findByEventType("BATTERY_LOW")
~~~

`findByEventType` can be interpreted as `event_type = ?` based on the entity's properties and mapping. Keywords like `And`, `Between`, `GreaterThan`, or `LessThan` express conditions, yet still must align with CQL and Cassandra's key structure.

The process has two distinct layers:

~~~mermaid
flowchart LR
    A["Repository method<br/>findByEventType"] --> B["Spring Data<br/>parses name, builds CQL"]
    B --> C["Java driver<br/>sends query"]
    C --> D["Cassandra<br/>checks keys, indexes, filtering"]
    D --> E["Reads data and returns results"]
~~~

Spring Data **does not create secondary indexes automatically**, **does not change partition keys**, and **does not redirect `WHERE` conditions to another read table**. Every derived query must ultimately execute on Apache Cassandra against the existing schema.

A method name that is "grammatically valid in Spring Data" does not imply an efficient access pattern. When reviewing derived queries, always check filter conditions against the real table's partition key, clustering columns, and indexes.

## 3. Illustrative Schema: Data Partitioned by Device and Day

We use the `events_by_device_day` table designed for timeline queries. Demo CQL:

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
    event_time DESC,
    event_id ASC
);
~~~

`SimpleStrategy` and replication factor 1 are strictly for a single-node learning environment. Multi-node/multi-datacenter production needs `NetworkTopologyStrategy`, appropriate replication factors, and topology-aligned consistency.

| Column | Role | Consequence |
| --- | --- | --- |
| `tenant_id` | Partition key component | Isolates tenant data by design |
| `device_id` | Partition key component | Locates the device |
| `event_day` | Partition key component | Time bucket, preventing unbounded partition growth |
| `event_time` | First clustering column, DESC | Orders newest first **within one partition** |
| `event_id` | Next clustering column | Disambiguates events sharing a timestamp |
| `site_id`, `event_type`, `payload` | Regular columns | Do not automatically provide cluster-wide search paths |

Reading along the proper access pattern:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Cassandra has the complete composite partition key, so it can route straight to a single partition. Conversely, filtering only on `event_type` skips the entire partition key and can touch massive amounts of data.

**Point to remember:** a single table need not answer every filter product teams invent. Cassandra favors **query-driven table design** over arbitrary `WHERE` clauses.

## 4. Entity Mapping and Repository Example

In Spring Data Cassandra, a composite key can be mapped via `@PrimaryKeyClass`:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class DeviceEventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID eventId;

    public DeviceEventKey() { }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID v) { tenantId = v; }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID v) { deviceId = v; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate v) { eventDay = v; }

    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant v) { eventTime = v; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID v) { eventId = v; }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof DeviceEventKey that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(deviceId, that.deviceId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(eventTime, that.eventTime)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, deviceId, eventDay, eventTime, eventId);
    }
}
~~~

Corresponding entity:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey key;

    @Column("site_id")
    private UUID siteId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() { }

    public DeviceEventKey getKey() { return key; }
    public void setKey(DeviceEventKey v) { key = v; }

    public UUID getSiteId() { return siteId; }
    public void setSiteId(UUID v) { siteId = v; }

    public String getEventType() { return eventType; }
    public void setEventType(String v) { eventType = v; }

    public String getPayload() { return payload; }
    public void setPayload(String v) { payload = v; }
}
~~~

Repository with a method to **avoid in production** on large tables:

~~~java
import java.util.List;

import org.springframework.data.cassandra.repository.AllowFiltering;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    // Syntax illustration; DO NOT call on large tables:
    @AllowFiltering
    List<DeviceEvent> findByEventType(String eventType);
}
~~~

`@Column("event_type")` tells Spring Data that `eventType` maps to the CQL column `event_type`. However, that regular column does not belong to the primary key: the annotation allows filtering, **without making reads by `eventType` cheap**.

Different Spring Data versions use slightly different APIs and query-generation internals. Examples follow modern Spring Data Cassandra; pin the version managed by Spring Boot and verify generated CQL in your project's integration tests.

## 5. What Annotation Is @AllowFiltering Actually?

Full name:

~~~java
import org.springframework.data.cassandra.repository.AllowFiltering;
~~~

`@AllowFiltering` is placed on **derived query repository methods**. In the Spring Data Cassandra API, it acts as a meta-annotation configuring `@Query(allowFiltering = true)` for **query derivation**.

Example of two ways to express the same intent for query derivation:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String eventType);
~~~

~~~java
@org.springframework.data.cassandra.repository.Query(
    allowFiltering = true)
List<DeviceEvent> findByEventType(String eventType);
~~~

You do not need both on the same method.

**Critical scope:**

- The annotation tells Spring Data that the derived query may include the `ALLOW FILTERING` option.
- Cassandra still decides whether the query executes and how many resources it consumes.
- The annotation **does not add an index** or promote a regular column into a clustering key.
- The annotation does not apply automatically to every method in the repository.
- On `@Query("SELECT ...")` with **explicit CQL**, never assume `@AllowFiltering` will rewrite your hand-written CQL. If filtering is intentionally needed, write and test the CQL per your API/version semantics without hiding the decision.

`@AllowFiltering` is a tool for deliberate, bounded cases—not a blanket toggle to "make every method run."

## 6. What CQL Does Spring Data Generate and How Does Cassandra Handle It?

Essentially, the method:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String eventType);
~~~

can generate CQL equivalent to:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE event_type = 'BATTERY_LOW'
ALLOW FILTERING;
~~~

The CQL above illustrates result shape; the real Java driver uses bound parameters and Spring Data's statement builder. Inspect the actual statement in an integration environment whenever optimizations depend on exact behavior.

Cassandra may have to examine many partitions because `event_type` does not appear in the partition key, and the table has no specialized index for this condition. When `ALLOW FILTERING` is enabled, the server filters data after reading instead of rejecting the query merely because it cannot predict cost cleanly.

Do not think:

~~~text
@AllowFiltering
    = enables an index
    = reads only rows matching eventType
    = Cassandra magically knows how to JOIN/scan fast
    = guarantees LIMIT 50 reads only 50 rows
~~~

Accurate mental model:

~~~text
@AllowFiltering
    = permits the server to filter if the query requires it
    = actual data read scope is still governed by partition keys, indexes,
      and the specific CQL statement
    = cost must be evaluated before frequent use
~~~

## 7. Filtering Within One Partition vs. Full-Table Filtering

`ALLOW FILTERING` **does not mean every query performs a full cluster scan**. A query supplying the full partition key while additionally filtering a regular column may only need to inspect rows **inside that single partition**.

Example within a known partition:

~~~sql
SELECT event_time, event_id, event_type
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
  AND event_type = 'BATTERY_LOW'
ALLOW FILTERING;
~~~

Risks remain: Cassandra may have to read many rows in the partition only to discard non-matching events. If the partition has only a few dozen tightly bounded rows, low call frequency, and benchmarks confirm it, the cost can be acceptable. If one device emits millions of rows/day and only 0.01% are low-battery alerts, filtering inside that partition can still be far too expensive.

Comparison:

| Query | Potential Scope Examined | Initial Assessment |
| --- | --- | --- |
| Full partition key, no regular-column filter | One partition, read in clustering order | Appropriate if partition size is controlled |
| Full partition key + regular column + filtering | One partition, potentially filtering many rows | Consider only for small partitions and low QPS |
| Only `event_type` + filtering | Can read huge numbers of partitions/table | Unsuited to frequent APIs on large tables |
| `site_id` + `event_type` + filtering | Still lacks the table's partition key | Cannot be considered an efficient site-level query |
| Partition key of a dedicated read-model table | One or a few known buckets | Appropriate once design and load are verified |

**The first question during code review is not "is the annotation present?" but "how many partitions and rows must the server read to find results?"**

## 8. Why a Small LIMIT Does Not Guarantee a Cheap Query

A developer tries to limit impact with:

~~~java
@AllowFiltering
List<DeviceEvent> findFirst20ByEventType(String eventType);
~~~

Even when Spring Data builds a query with a result limit, Cassandra still has to find matching rows. If only one in 10,000 events has `eventType = BATTERY_LOW`, finding 20 matching rows can force scanning vastly more data than the 20 rows returned.

Similarly:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE event_type = 'BATTERY_LOW'
LIMIT 20
ALLOW FILTERING;
~~~

`LIMIT` caps **returned rows**, not an absolute budget on **rows read prior to filtering**. It does not turn a query missing a partition key into an O(20) lookup.

### Distinguishing Three Types of Limits

| Concept | What It Controls | What It Does Not Guarantee |
| --- | --- | --- |
| `LIMIT 20` | At most 20 rows returned by CQL | Does not guarantee scanning only 20 rows |
| Fetch page size 20 | Target chunk size per driver fetch | Does not cap total data when client keeps reading |
| API request timeout | How long the client waits | Does not alter access paths or reliably abort server work already started |

When filtering is active, even a tiny result page can trigger heavy Cassandra reads. **Never** use `LIMIT`, tiny page sizes, or huge timeouts as the sole excuse to accept a broad scan query.

## 9. Slice and CassandraPageRequest Do Not Eliminate Filtering Overhead

Spring Data Cassandra supports pagination via paging state. An intentionally **not recommended** example:

~~~java
import org.springframework.data.cassandra.repository.AllowFiltering;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

@AllowFiltering
Slice<DeviceEvent> findByEventType(
    String eventType, Pageable pageable);
~~~

Called with:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

var first = repository.findByEventType(
    "BATTERY_LOW", CassandraPageRequest.first(50));
~~~

Returning a `Slice` avoids holding all results in a `List` and uses paging state to resume. **Yet the filtering cost to assemble each page still remains.** If the query touches many partitions, pagination does not meaningfully shrink server-side work.

Cassandra does not use SQL offsets to jump straight to page 1,000. Paging state must stay bound to the right statement, conditions, and paging rules; never expose unvalidated raw state outside the system.

Using `CassandraPageRequest` makes sense when **the underlying query is already healthy**: such as reading one device/day partition or one site/type/day alert partition. It cannot cure a query lacking an access pattern.

## 10. existsBy, countBy, and findFirstBy Must Be Evaluated Too

Derived queries can return data in several shapes:

~~~java
boolean existsByEventType(String eventType);

long countByEventType(String eventType);

List<DeviceEvent> findFirst10ByEventType(String eventType);
~~~

These methods look lighter than `findByEventType` because they only return a boolean, a number, or 10 entities. Yet in Cassandra, **how much data must be inspected to produce the result** is what matters.

- `existsBy...` does not mean the server has a free global index/metadata entry for that predicate.
- `countBy...` can require processing huge numbers of rows. Cassandra does not maintain precomputed counts for arbitrary filters.
- `findFirst10By...` still must search for matching rows; the word `First` creates no global chronological ordering.
- When a derived method fails key/index rules, it gets rejected without filtering configured, or turns into a very costly query once filtering is enabled.

Never put `@AllowFiltering` on `countByEventType` and turn it into a dashboard metric polled every second. If you need hourly alert counts, build a **rollup table** or dedicated aggregation pipeline.

## 11. Cost Model: Few Results Can Require Many Reads

Suppose an illustrative workload:

~~~text
10,000 devices
30 days of retained data
1,000 events / device / day

Approximate total events:
10,000 × 30 × 1,000 = 300,000,000 rows
~~~

An API asks for the 50 newest `BATTERY_LOW` events at a branch. Filtering on the device/day table without a routing path can force inspecting vastly more data than the 50 rows returned.

The numbers above **merely illustrate scale**, not a benchmark or exact row count Cassandra is guaranteed to scan. Actual cost depends on data distribution, indexes, node count, whether filters narrow the scope, caching, driver settings, compaction, and query frequency.

Use these questions as a "cost worksheet" before approving the annotation:

| Dimension | Question | Meaning |
| --- | --- | --- |
| Partition fan-out | Does the query supply the full partition key; how many partitions are touched? | Determines routing precision |
| Rows examined | How many rows must be checked before filtering? | Read amplification |
| Selectivity | What % of rows match the condition? | Low selectivity forces long scans |
| Partition size | How many rows/bytes does the largest partition hold? | Hot partition and tail latency risk |
| Query frequency | What are normal and peak QPS? | Load amplification under repetition |
| Concurrency | How many requests run in parallel? | Coordinator/replica pressure |
| Data retention | 7 days, 30 days, or unbounded? | Scannable footprint grows over time |
| Tombstones | Heavy TTLs or deletes on older data? | Extra I/O for reads and reconciliation |
| SLO | What are the API's p95/p99 and error budgets? | Operational acceptance threshold |

**Never measure only a single local execution.** Workloads must simulate partition count, row sizes, low-selectivity data, and concurrent traffic.

## 12. When Might @AllowFiltering Be Considered?

`@AllowFiltering` is not unconditionally forbidden in every case. Certain scenarios can be considered once limits are explicitly assessed:

1. **Experimental tables or tiny datasets** with no plans for significant growth.
2. **A known partition with very few rows**, needing an extra regular-column filter where creating a separate read table is not yet justified.
3. **Very rare admin tasks** with bounded data scope and clear ownership.
4. **Temporary migration windows** with a concrete removal date, capped QPS, and an active plan to move to a read-model table.

However, never approve it just because it "ran under 50 ms in dev." Require a **maximum data threshold**, **QPS cap**, **monitoring**, an **owner**, and a **replacement plan** for growth.

For example, if a device emits at most 100 events/day, filtering `event_type` inside a known `tenant+device+day` partition might be acceptable after clear benchmarking and checks. Once a device can emit 100,000 events/day or the query runs frequently per minute, revisit the model.

Never treat the annotation as a guarantee of accuracy or freshness. Read consistency, replication factor, timeouts, retries, and projection data still must be managed independently.

## 13. Replacement Read Table: Alerts by Site and Type

Concrete business requirement:

~~~text
Input: tenantId, siteId, eventType, time range, cursor
Output: 50 newest alerts with device info
Sort: eventTime DESC, deviceId ASC, eventId ASC
Freshness: per product SLO
~~~

Query-driven table design:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_site_type_day (
    tenant_id     uuid,
    site_id       uuid,
    event_type    text,
    event_day     date,
    event_time    timestamp,
    device_id     uuid,
    event_id      uuid,
    display_name  text,
    message       text,
    PRIMARY KEY (
        (tenant_id, site_id, event_type, event_day),
        event_time, device_id, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, device_id ASC, event_id ASC
);
~~~

| Key/Column | Role | Why |
| --- | --- | --- |
| `tenant_id` | Partition key | Isolates queries by tenant |
| `site_id` | Partition key | Caller knows the site at query time |
| `event_type` | Partition key | Dashboard filters by one alert type |
| `event_day` | Partition key | Time bucket controlling partition size |
| `event_time` | Clustering DESC | Shows newest alerts first |
| `device_id, event_id` | Clustering tie-breakers | Disambiguates events in the same millisecond |
| `display_name, message` | Regular columns | Lightweight projection, avoiding JOINs at display time |

CQL query:

~~~sql
SELECT event_time, device_id, event_id, display_name, message
FROM telemetry.alerts_by_site_type_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW'
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

The **full partition key** is supplied, eliminating `ALLOW FILTERING`. Cassandra reads rows in clustering order inside the partition. If a user selects a time window crossing two UTC days, the application reads the needed buckets and merges results in a controlled manner.

**Note:** a site with massive alert volume can still form a hot partition. Measure bytes/partition and burst traffic; hourly bucketing or controlled sharding are options when daily buckets are not enough. A good model always needs verification rather than swapping one anti-pattern for an unmeasured schema.

## 14. Reading the New Table via Repository Without @AllowFiltering

On `alerts_by_site_type_day`, Spring Data Cassandra can map the corresponding entity/key and use an explicit query method:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface SiteAlertRepository
        extends CassandraRepository<SiteAlert, SiteAlertKey> {

    @Query("SELECT * FROM alerts_by_site_type_day "
         + "WHERE tenant_id = ?0 AND site_id = ?1 "
         + "AND event_type = ?2 AND event_day = ?3")
    Slice<SiteAlert> findDayAlerts(
        UUID tenantId, UUID siteId, String eventType,
        LocalDate utcDay, Pageable pageable);
}
~~~

In this example, `SiteAlert` and `SiteAlertKey` must be defined using `@Table`, `@PrimaryKeyClass`, and `@PrimaryKeyColumn` matching the read-model DDL. The key point is that CQL queries **the exact four partition key components**, with no filtering annotation needed.

Usage:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;

var firstPage = repository.findDayAlerts(
    tenantId, siteId, "BATTERY_LOW", utcDay,
    CassandraPageRequest.first(50));

if (firstPage.hasNext()) {
    var nextPage = repository.findDayAlerts(
        tenantId, siteId, "BATTERY_LOW", utcDay,
        firstPage.nextPageable());
}
~~~

`Slice` and `CassandraPageRequest` support paging forward via paging state. They work well **because the base query already narrows down to a partition**. If an API reads multiple day buckets, manage separate cursors per bucket and keep filter/time bounds identical while continuing.

Although this chapter focuses on derived queries, showing explicit `@Query` for tables with many key components avoids overly long derived method names and makes real CQL easy to review. If using derived methods with nested keys, verify property path names and generated CQL via integration tests.

## 15. Another Option: Version-Appropriate Cassandra Indexes

Besides denormalization, some workloads can use **secondary indexes** or **Storage-Attached Indexes (SAI)** depending on Cassandra version and platform. However, indexes do not automatically turn every ad hoc query into an efficient read path.

Before creating an index to support `event_type`, ask:

- Which Cassandra/SAI version is the cluster running? Are the syntax and features supported?
- What is the cardinality/selectivity of `event_type`? Is `BATTERY_LOW` common or rare?
- Does the query also filter by `site_id`, time, and tenant, and require sorting by `eventTime`?
- Does the index locate matching rows across few nodes/partitions, or still fan out and merge?
- What are the write, storage, index-build, compaction, and rollback costs?
- Do p95/p99 and error rates hold up during an alert storm at a site?

For instance, **"the 50 newest alerts for one site/type/day"** is usually served much more predictably by a `site/type/day` read table, since an index on `event_type` alone does not provide global ordering across thousands of device partitions.

Never swap `@AllowFiltering` for `CREATE INDEX` reflexively. Benchmark both options against real workloads and operational plans.

## 16. Denormalization and Multi-Table Write Costs

A projection must be updated along the ingest pipeline; new DDL alone does not synchronize data:

~~~mermaid
flowchart LR
    A["Device emits event"] --> B["Ingest / event log"]
    B --> C["events_by_device_day"]
    B --> D{"Alert to display?"}
    D -->|Yes| E["alerts_by_site_type_day"]
    D -->|No| F["Skip projection"]
    E --> G["Site dashboard"]
    C --> H["Device timeline"]
~~~

Key risks:

- Writing to the source table succeeds while the projection write fails or lags.
- Retries resend an event. If `eventId` changes, the projection table can accumulate duplicates.
- Device/site names change: is the projection a point-in-time snapshot or must current names be updated?
- Changing bucket keys, TTLs, and retention can make counts diverge between the two tables.
- Late-arriving events must land in the right UTC `event_day`, not blindly use the server's current processing date.

A resilient design uses stable event IDs, replayable event sources, idempotent projectors, retries with backoff, checkpoints, and reconciliation. Two writes to two tables/partitions **are not automatically an ACID cross-table transaction**.

Consistency levels like `LOCAL_QUORUM` govern replica acknowledgments per write, yet cannot make an asynchronous projection appear before the worker writes it.

## 17. Procedure to Safely Replace a Running @AllowFiltering Query

Suppose a system currently runs:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String eventType);
~~~

A risk-reducing migration plan:

1. **Inventory queries:** know which endpoints call the method, QPS, p95/p99, rows/partitions, and error rates.
2. **Lock down the business contract:** tenant/site/type/day, sort, paging, retention, SLO, and acceptable lag.
3. **Create the new table:** query-driven `alerts_by_site_type_day` schema, without altering the source table's primary key.
4. **Deploy dual-write/projection:** write new events to the read table with retries keyed by stable event ID.
5. **Backfill history:** scan source via offline checkpointed jobs, bounding concurrency and cluster impact.
6. **Reconcile:** count/compare IDs per bucket, detecting missing/duplicate rows and late events.
7. **Canary read:** route a slice of traffic to the new table; compare data/latency against source and monitor lag.
8. **Full cutover:** remove the filtering read path from production APIs while keeping a clear rollback plan.
9. **Tech cleanup:** delete the old method/annotation once safe, and add checks preventing reintroduction.

Never drop the source table or turn off the old path before proving projection completeness. Creating the schema and switching code in one step without backfill leaves dashboards missing historical data.

Never use giant Cassandra batches to move millions of rows in one statement. Cassandra batches are not efficient bulk-import or cross-partition transaction tools; backfills should flow through properly throttled pipelines.

## 18. Measuring Cost in Staging and Production

Run a load-test checklist on a test cluster matching production's Cassandra version, RF, data shape, and topology.

### Build a Representative Dataset

- Low-volume devices alongside very "hot" devices.
- Small, medium, and large partitions, including tombstones and TTLs.
- Realistic `event_type` distribution: rare types, common types, burst traffic.
- Data across multiple tenants/sites and multiple day buckets.
- Queries running at concurrency/QPS matching peak traffic.

### Compare Under the Same Query Contract

| Metric | Filtering Query on Source Table | Query Reading Projection Table |
| --- | --- | --- |
| Expected partition count | Can be huge | Usually 1–2 buckets for a 24h window |
| Rows examined | Can vastly exceed returned rows | Close to page scope when clustering aligns |
| p50/p95/p99 | Must measure | Must measure |
| Timeouts/retries | Must measure | Must measure |
| Coordinator/replica CPU & I/O | Must measure | Must measure |
| Data freshness | Follows source & consistency | Adds projection lag |
| Write/storage cost | Fewer projections | Extra read-model write/storage cost |

Never fabricate p95/p99 figures in reports: use only methodical measurements collected on the exact same dataset and load profile.

### Observability Tools

- `cqlsh` with `TRACING ON` to inspect execution paths **in test environments**. Tracing adds overhead; never turn it on indiscriminately across production traffic.
- Cassandra metrics: read latency, timeouts, unavailable errors, tombstones scanned, SSTable reads, compaction, CPU, disk I/O, dropped mutations.
- Application/driver metrics: query ID, p95/p99, retries, request timeouts, pages fetched, and total rows/bytes returned.
- Metadata on partition sizes/hot keys, replication factor, datacenter, and node health.

Cassandra does not provide an RDBMS-style `EXPLAIN` that predicts cost reliably for all queries. To tell whether a query causes fan-out, combine **schema inspection, CQL conditions, tracing, and real measurements**.

## 19. Guardrails and Repository Review Policies

Some teams enforce a policy **rejecting any new `@AllowFiltering` in online paths** without performance sign-off. Review template:

~~~text
Repository method: findByEventType
Annotation:        @AllowFiltering
Query category:    online / batch / admin
Primary key bound: tenantId? deviceId? day?
Maximum data:      partitions, rows, bytes
Query rate:        normal QPS / peak QPS
Latency budget:    p95 / p99 / timeout
Alternatives:      index / read table / analytics
Owner:             owning team
Expiry/plan:       when will the annotation be removed?
Benchmark:         link to test/staging results
~~~

You can add grep/static checks to PR reviews to flag new `@AllowFiltering` usages, though no extra script is needed within this lesson. Reviews must consider **data context**: an admin method reading a bounded tiny partition differs completely from a public API scanning an entire table.

Never let HTTP callers arbitrarily toggle `ALLOW FILTERING`, pass arbitrary filters, or set huge request timeouts: that surrenders critical operational decisions to external clients.

## 20. Consistency, Timeouts, and Retries Cannot Fix a Broken Query Model

A broad filtering query can fail in multiple ways:

- Cassandra rejects the query if server-side filtering is disallowed.
- The query runs yet reads huge amounts of data, driving p99 latency sky-high.
- Client requests time out while server work may already be underway.
- Automatic or service-level retries pile even more load onto the cluster.
- Other online queries slow down as they contend for shared resources.

Raising `basic.request.timeout` or Spring Boot's `spring.cassandra.request.timeout` only makes clients wait longer—it **does not shrink the partitions scanned**. Raising consistency from `LOCAL_ONE` to `LOCAL_QUORUM` trades freshness/availability across replicas, not regular-column filtering efficiency.

### Overload Spiral to Avoid

~~~text
Poorly routed query
    ↓
Reads many partitions, latency climbs
    ↓
More timeouts and retries
    ↓
Coordinators/replicas overload further
    ↓
Other queries begin timing out too
~~~

Prioritize fixing the access pattern and bounding work. If a temporary broad query is unavoidable, cap concurrency, QPS, data volume, timeouts, and retries—and configure circuit breakers when cluster health degrades.

## 21. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Derived query rejected for requiring filtering | `WHERE` does not align with keys/indexes | Check schema and design a different query |
| Adding `@AllowFiltering` works, yet p99 spikes | Cassandra must filter large amounts of data | Adopt a partition-aware read model and benchmark |
| `findFirst10By...` is still slow | Small `LIMIT` still must locate matching rows | Do not rely on `LIMIT` to rescue a scan |
| `countByEventType` causes high load | Counting regular columns across broad data | Use bounded rollups/counters or analytics |
| `Slice` does not reduce server CPU | Paging only bounds fetched output | Fix access pattern; measure read amplification |
| Annotation on `@Query` raw CQL behaves unexpectedly | Query derivation filtering differs from raw CQL | Check Javadoc/API and actual generated CQL |
| Single-partition filtering starts fast then degrades | Daily partition grew too large | Measure rows/partition; change bucketing or projection |
| Endpoint has only `eventId`, queries device/day table | Missing partition key | Build an ID lookup table or adjust API |
| New index fails to provide site-wide newest `ORDER BY` | Indexes do not create global clustering | Use a `site/type/day` read-model table |
| Projection data missing after migration | Incomplete backfill/retries/consumer | Run reconciliation, checkpoints, and canary checks |
| GET after write returns stale data | Consistency, projection lag, or caching | Isolate root cause and lock down freshness contract |
| Raising timeout and retries slows cluster further | Underlying partition/row scan unchanged | Shed load, optimize schema |

## 22. Hands-On Exercises

### Exercise A — Reading a Derived Query

A table has primary key `((tenant_id, device_id, event_day), event_time, event_id)`. A developer writes:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String type);
~~~

Identify which condition lacks the partition key, why the method can still produce valid-syntax CQL with unpredictable cost, and how to inspect the actual query sent.

**Hint:** the method targets a regular column; the annotation permits filtering without creating an index. Inspect schema, tracing/metrics, and run integration tests with representative data.

### Exercise B — Can LIMIT Save the Query?

Query:

~~~sql
SELECT * FROM telemetry.events_by_device_day
WHERE event_type = 'BATTERY_LOW'
LIMIT 10 ALLOW FILTERING;
~~~

If only 0.01% of rows match, is Cassandra guaranteed to read only 10 rows? Why does a fetch page size of 10 also fail to guarantee performance?

**Hint:** `LIMIT` and page size bound returned/fetched rows, never the total rows inspected to find matches.

### Exercise C — Filtering Inside a Small Partition

One device/day is guaranteed to have at most 100 events; an admin API runs once per day and filters `event_type`. List what metrics to verify before accepting temporary filtering. If each device/day grows to 100,000 events, how would you redesign?

**Hint:** prove small partition size, low QPS, met SLOs, clear owner, and sunset plan; consider a `device/type/day` read table or suitable model.

### Exercise D — Switching to a site/type/day Table

The product wants the 50 newest alerts at a site on a single day. Write the CQL `CREATE TABLE` with partition key `(tenantId, siteId, eventType, eventDay)` and clustering keys `eventTime`, `deviceId`, `eventId`. Write a `SELECT` needing no `ALLOW FILTERING`.

**Hint:** use `alerts_by_site_type_day` from Section 13, remembering tenant isolation and UTC day handling.

### Exercise E — Comparing @Query and @AllowFiltering

When do you use:

~~~java
@AllowFiltering
List<DeviceEvent> findByEventType(String type);
~~~

and when do you use explicit `@Query("SELECT ... WHERE ...")`? Why must you not assume `@AllowFiltering` automatically rewrites hand-written CQL?

**Hint:** the annotation applies to query derivation; raw CQL must explicitly include needed syntax and be tested separately. In production, prioritize queries supplying the full partition key.

### Exercise F — countBy and existsBy

A dashboard calls `countByEventType("BATTERY_LOW")` every second against a 300-million-row table. Estimate cost drivers, explain why a `long` return type does not make the query cheap, and design a rollup alternative.

**Hint:** rows examined matter far more than bytes returned; store pre-aggregated counts by `tenant/site/type/hour` and handle replays/late events.

### Exercise G — Performance Testing

Plan a benchmark comparing the filtering query against the read model: include the largest site, rare/common `eventType`s, multiple days, tombstones, normal QPS, and burst traffic. List at least eight metrics to collect and stop criteria.

**Hint:** p95/p99, timeouts, retries, partitions/rows scanned, bytes, CPU/I/O, compaction, tombstones, and projection lag.

### Exercise H — Safe Migration

A filtering API has run for months. Plan the new schema, new-event projection, backfill, reconciliation, canary, rollback, and when to remove the annotation. Why must old code not be deleted before backfill completes?

**Hint:** a valid schema does not prove complete data; compare event IDs per bucket, maintain checkpoints, and monitor lag.

**Passing criteria:** accurately explain `@AllowFiltering`'s effect on query derivation, distinguish single-partition filtering from wide scans, never confuse `LIMIT`/paging with scan budgets, quantify costs, and propose a replacement read-table model.

## 23. Checklist Before Approving @AllowFiltering

- [ ] Do you know the final CQL and which columns belong to partition/clustering keys?
- [ ] Does the query supply the full partition key, or does it risk scanning many partitions?
- [ ] If filtering within one partition, are partition size and QPS strictly bounded?
- [ ] Have selectivity, rows examined, p95/p99, timeouts, and retries been measured?
- [ ] Are `LIMIT` and paging understood properly rather than treated as I/O caps?
- [ ] Do `existsBy`/`countBy` methods avoid broad scans?
- [ ] Have indexes/SAI or read models been evaluated and benchmarked as better alternatives?
- [ ] Are tenant authorization, time buckets, retention, and freshness contracts defined?
- [ ] Tested on representative data/traffic with guardrails for load spikes?
- [ ] Are owner, purpose, expiration date, and replacement plan documented?
- [ ] If building a projection, are retries, idempotency, backfill, and reconciliation in place?
- [ ] Does the PR review explain why filtering is accepted rather than adding the annotation out of habit?

## References

- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): derived queries and `@AllowFiltering` examples.
- [Spring Data Cassandra — AllowFiltering Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/repository/AllowFiltering.html): annotation for query derivation.
- [Spring Data Cassandra — @Query Javadoc](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/repository/Query.html): `allowFiltering` in query derivation.
- [Apache Cassandra — CQL SELECT and ALLOW FILTERING](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): filtering limits, `LIMIT`, and CQL restrictions.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven design and partition keys.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): entities and composite keys.
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): organizing repositories.
