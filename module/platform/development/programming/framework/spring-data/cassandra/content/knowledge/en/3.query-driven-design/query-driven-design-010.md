# Evaluating Business Changes When Adding a New Query Pattern

> **Topic:** Query-driven design in Spring Data Cassandra. This lesson walks through turning a new business requirement into decisions on data models, repositories, CQL, consistency, pagination, and operational costs on Apache Cassandra.

## 1. Why can a new screen lead to a new table?

In a relational database, when the product needs another filter, developers typically think of extending `WHERE`, adding an index, or writing a `JOIN`. Cassandra works under a different model: data is **distributed by partition key** and sorted **within each partition** by clustering columns. Consequently, a new access pattern may demand a **new read table**, even when the underlying business data has not changed.

For example, an IoT system already has a history screen for a single device. Operators now want to view the newest low-battery alerts across **all devices in a site**. Both screens use the same events, yet how data is looked up differs dramatically.

The evaluation question is not "can we write CQL that executes?" but:

- Is the complete partition key known as soon as the request arrives?
- How many partitions, replicas, and rows must each read touch?
- Does the query return the desired order without scanning or sorting large datasets?
- How does writing data to another table increase latency, storage, and synchronization overhead?
- How will old data, late events, pagination, and deletes be handled?

**Learning objective:** be able to produce an impact assessment before changing code; choose between keeping the old table, adding a query-serving table, using an appropriate index, or moving the requirement to a search/analytics engine; and design a verifiable rollout process.

## 2. Current system: history by device and day

Suppose a platform manages multiple tenants (`tenant`), each having sites (`site`) and many devices (`device`). Devices emit events with:

| Field | Meaning |
| --- | --- |
| `tenant_id` | Tenant owning the data |
| `device_id` | Device that generated the event |
| `site_id` | Site the device belonged to **at the time of the event** |
| `event_time` | Event timestamp, normalized to UTC |
| `event_id` | Event ID stable across retries |
| `event_type` | `TEMPERATURE`, `BATTERY_LOW`, `DISCONNECTED`, ... |
| `payload` | Event details (e.g., JSON string) |
| `received_at` | Timestamp when the system ingested the event |

The query currently served well is:

> View up to the 50 newest events of a device on a UTC day, or load older events.

Current schema:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    tenant_id   uuid,
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    site_id     uuid,
    event_type  text,
    payload     text,
    received_at timestamp,
    PRIMARY KEY ((tenant_id, device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

`(tenant_id, device_id, event_day)` is the **composite partition key**; `event_time` and `event_id` are **clustering columns**. Matching query:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry.events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 22222222-2222-4222-8222-222222222222
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Cassandra routes directly to the partition of the exact device and day, then reads in stored clustering order. **The presence of column `site_id` in the row does not mean `site_id` is an efficient lookup key.** Data columns and partition keys serve completely different roles.

## 3. Reading the new business requirement as a query contract

Product introduces a user story:

> "As a site operator, I want to view the 50 most recent `BATTERY_LOW` alerts across all devices in my site over the past 24 hours, and be able to load older pages."

Do not start by editing a repository. First clarify the **read contract**:

| Question | Assumed agreement for the example |
| --- | --- |
| What does the user select? | `tenantId`, `siteId`; fixed alert type `BATTERY_LOW` |
| Order? | `event_time` descending; with a stable tie-breaker |
| Time window? | `[now - 24h, now)` in UTC, i.e., start-inclusive, end-exclusive |
| Page size? | 50 events per page, continuing via cursor |
| Acceptable freshness? | For example, allow up to 10 seconds read-table sync lag |
| Retention? | For example, retain alert data for 30 days |
| Access control? | User may only view `siteId` belonging to an authorized `tenantId` |
| Performance target? | For example, p95 under 300 ms for the first page at projected load |

Numbers like 10 seconds, 30 days, and 300 ms are **assumptions for practicing analysis**, not default Cassandra guarantees. In a real project, align them with product/SRE and measure in a representative environment.

Ask immediately if anything is unclear: does "24 hours" use `event_time` or `received_at`? If a device moves sites, do historical events belong to the old or new site? Is there an extra "unacknowledged" status filter? Certain filters change the partition key and completely alter the design choice.

### Describing the query as an access pattern

~~~text
Name:     Q2 — Latest low-battery alerts by site

Input:    tenantId, siteId, eventType=BATTERY_LOW, from, to, pageSize, cursor
Filter:   [from, to), capped at 24 hours
Sort:     eventTime DESC, deviceId ASC, eventId ASC
Output:   <= 50 alerts + cursor for continuation
Tenant:   Mandatory authorization check on site
SLO:      p95 <= 300 ms (assumption to benchmark)
~~~

This exact definition prevents accidentally expanding into "search any event by arbitrary conditions," a requirement ill-suited to a single Cassandra table.

## 4. Gap analysis: the old table does not serve Q2

`events_by_device_day` is optimized for Q1: **one device + one day**. For Q2, the client only knows `tenantId`, `siteId`, `eventType`, and a time range; it **does not have a list of partition keys for all devices**.

Three commonly proposed approaches that carry problems:

1. **Add `WHERE site_id = ... AND event_type = ...` to the old table.** Neither column is in the partition key or clustering key. Cassandra cannot route the query like a relational database with appropriate indexes. `ALLOW FILTERING` does not fix performance limits; it can force the engine to read huge amounts of data only to discard most results.
2. **Fetch every device in the site and fan out.** If a site has 2,000 devices and the window spans two UTC days, you might need to read up to ~4,000 partitions before merging results. This is only worth considering for small device sets, infrequent calls, and tight caps.
3. **Use `CassandraTemplate` or a repository to build more flexible CQL.** Java APIs help write queries, yet **do not change how Cassandra routes data**. When the access pattern mismatches the schema, switching APIs does not fix the root cause.

The difference is **query shape**, not syntax or framework. Before deciding, estimate partition counts, result sizes, call frequency, and ordering requirements.

## 5. Estimating load and testing options

Suppose the largest site has 1,500 devices, each sending one event/minute:

~~~text
Events/day/site = 1,500 × 60 × 24 = 2,160,000
Assumed BATTERY_LOW rate = 2%
Alerts/day ≈ 43,200
Assumed projection row size = 400 bytes
Raw row data ≈ 17.3 MB/day/site/alert-type
~~~

This is only a **raw data volume estimate**, excluding overhead, replication factor, memtable/SSTables, tombstones, and compaction. Measure real distributions, especially **the highest-traffic site**, not just averages. In event systems, alerts can spike simultaneously when many devices lose power or connectivity.

A dedicated table for Q2 stores only `BATTERY_LOW` events, without needing to duplicate all 2.16 million events/day. If Q2 only touches ~43,200 alerts/day, maintaining an extra projection can be far more reasonable than thousands of partition reads on every dashboard load.

Checks that must produce measurable results:

- **Reads:** buckets/partitions per request, rows scanned to return 50 rows, p95/p99.
- **Writes:** new rows per event, concurrent write peaks, latency, and failure rate.
- **Storage:** rows/partition, bytes/partition, retention, replication, tombstones.
- **Correctness:** time until data appears in the new table, duplicates/errors on retries, parity with legacy data.

These calculations ground the decision; if numbers reveal a hot partition, adjust buckets or partition keys **before** rollout.

## 6. Comparing options side by side

| Option | When viable | Limits to evaluate |
| --- | --- | --- |
| Keep old table, fan out by device | Few devices, low request rate, result-merge cost acceptable | Cost scales with devices × days; multi-source sorting and paging are complex |
| Add a table serving Q2 | Stable, frequently called query pattern needing predictable latency | Denormalization, extra writes and storage, synchronization and backfill |
| Secondary index / Storage-Attached Index (if supported by running Cassandra) | Filter properties suit the index, verified with real data | Support depends on version/platform; verify selectivity, latency, hot partitions, and consistency |
| Materialized view | Only when Cassandra's technical and operational constraints are met | Does not replace query-key analysis; evaluate limits, backfill, and view state |
| Dedicated search / OLAP engine | Free-form multi-condition search, cross-device stats/aggregations, or long history | Syncing another system, operational cost, data lag |

**Choice in this example:** add table `alerts_by_site_type_day` for Q2. This decision assumes the dashboard runs frequently, queries are fixed by site and alert type, and data can lag up to a few seconds. It does **not** mean adding a table for every product request.

## 7. Designing the new table around Q2

Design a projection storing only the columns needed for display, with a partition key comprising tenant, site, alert type, and UTC day:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.alerts_by_site_type_day (
    tenant_id   uuid,
    site_id     uuid,
    event_type  text,
    event_day   date,
    event_time  timestamp,
    device_id   uuid,
    event_id    uuid,
    message     text,
    received_at timestamp,
    PRIMARY KEY (
        (tenant_id, site_id, event_type, event_day),
        event_time, device_id, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, device_id ASC, event_id ASC
);
~~~

Key breakdown:

- `(tenant_id, site_id, event_type, event_day)` is the **partition key**. Each tenant–site–alert-type–day tuple routes to one partition.
- `event_time DESC` places newest alerts first within the partition.
- `device_id` and `event_id` act as **tie-breakers** and prevent overwriting two events sharing the exact same timestamp from different devices/events.
- `message` and `received_at` are UI data columns, not involved in routing.

There is no need to copy the entire JSON payload from Q1 if the alert screen only shows a summary message. Keeping payloads slim cuts transfer and read costs. When a user opens event details, the app can query Q1 using `tenantId`, `deviceId`, date, and event key.

### Example projection write

~~~sql
INSERT INTO telemetry.alerts_by_site_type_day (
    tenant_id, site_id, event_type, event_day,
    event_time, device_id, event_id, message, received_at
) VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    'BATTERY_LOW',
    '2026-11-25',
    '2026-11-25T08:30:00Z',
    22222222-2222-4222-8222-222222222222,
    44444444-4444-4444-8444-444444444444,
    'Device battery at 8%',
    '2026-11-25T08:30:02Z'
);
~~~

If an event is redelivered, keep `event_id`, `device_id`, and millisecond-normalized `event_time` identical. Rewriting the same primary key updates the same row. Generating a new `event_id` on each retry causes duplicates in the new table.

### CQL reading one bucket

~~~sql
SELECT event_time, device_id, event_id, message
FROM telemetry.alerts_by_site_type_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND site_id = 33333333-3333-4333-8333-333333333333
  AND event_type = 'BATTERY_LOW'
  AND event_day = '2026-11-25'
  AND event_time >= '2026-11-25T08:00:00Z'
  AND event_time <  '2026-11-25T09:00:00Z'
LIMIT 50;
~~~

This CQL provides the **full partition key** and a range filter on the first clustering column. It needs neither `ALLOW FILTERING` nor `JOIN`, and does not assume global sorting across partitions.

## 8. The "last 24 hours" pattern must handle multiple buckets

With UTC date in the partition key, a 24-hour interval can span **two different days**. For example, at `2026-11-25T09:00:00Z`, the window is:

~~~text
from = 2026-11-24T09:00:00Z
to   = 2026-11-25T09:00:00Z (exclusive)

Day 24 partition:
  [2026-11-24T09:00:00Z, 2026-11-25T00:00:00Z)

Day 25 partition:
  [2026-11-25T00:00:00Z, 2026-11-25T09:00:00Z)
~~~

Read workflow:

1. Fix `from` and `to` on the server once for the entire browse session; do not recompute `now()` when the client requests the next page.
2. Determine UTC days intersecting `[from, to)`. For a 24-hour window, at most two days; for arbitrary windows, cap the number of days.
3. Read each partition with its exact key and time bounds; inside each partition, data is already ordered by `event_time DESC`.
4. Merge up to `pageSize` results in the same global order, using `device_id` and `event_id` to break timestamp ties.
5. Return a continuation token holding each partition's read state plus info on returned records or unconsumed buffers.

**A single `ORDER BY event_time DESC` cannot make Cassandra sort across two partitions.** Merging is the application's responsibility. Because partitions are split by day with non-overlapping ranges, you can read the newer day first and then the older day, though the cursor must still track per-partition progress and exact time boundaries.

If the dashboard asks for "all alert types" rather than one specific `event_type`, `event_type` in the current partition key no longer serves a single query. Evaluate another table, fanning out across a small bounded set of types, or picking a different engine.

## 9. Mapping the new table in Spring Data Cassandra

CQL defines the access pattern; Spring Data Cassandra structures entities, repositories, `CassandraTemplate`, and read/write operations. The code below illustrates representing the **composite primary key** of the Q2 table; place classes in separate Java files.

**`SiteAlertKey.java`**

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
public class SiteAlertKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "site_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID siteId;

    @PrimaryKeyColumn(name = "event_type", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private String eventType;

    @PrimaryKeyColumn(name = "event_day", ordinal = 3,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "device_id", ordinal = 5,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_id", ordinal = 6,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID eventId;

    public SiteAlertKey() {}

    public SiteAlertKey(UUID tenantId, UUID siteId, String eventType,
                        LocalDate eventDay, Instant eventTime,
                        UUID deviceId, UUID eventId) {
        this.tenantId = tenantId;
        this.siteId = siteId;
        this.eventType = eventType;
        this.eventDay = eventDay;
        this.eventTime = eventTime;
        this.deviceId = deviceId;
        this.eventId = eventId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getSiteId() { return siteId; }
    public void setSiteId(UUID value) { siteId = value; }
    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }
    public Instant getEventTime() { return eventTime; }
    public void setEventTime(Instant value) { eventTime = value; }
    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID value) { deviceId = value; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof SiteAlertKey that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(siteId, that.siteId)
            && Objects.equals(eventType, that.eventType)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(eventTime, that.eventTime)
            && Objects.equals(deviceId, that.deviceId)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, siteId, eventType, eventDay,
                            eventTime, deviceId, eventId);
    }
}
~~~

**`SiteAlert.java`**

~~~java
import java.time.Instant;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("alerts_by_site_type_day")
public class SiteAlert {
    @PrimaryKey
    private SiteAlertKey key;

    @Column("message")
    private String message;

    @Column("received_at")
    private Instant receivedAt;

    public SiteAlert() {}

    public SiteAlert(SiteAlertKey key, String message, Instant receivedAt) {
        this.key = key;
        this.message = message;
        this.receivedAt = receivedAt;
    }

    public SiteAlertKey getKey() { return key; }
    public void setKey(SiteAlertKey value) { key = value; }
    public String getMessage() { return message; }
    public void setMessage(String value) { message = value; }
    public Instant getReceivedAt() { return receivedAt; }
    public void setReceivedAt(Instant value) { receivedAt = value; }
}
~~~

**`SiteAlertRepository.java`**

~~~java
import java.time.Instant;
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
         + "AND event_type = ?2 AND event_day = ?3 "
         + "AND event_time >= ?4 AND event_time < ?5")
    Slice<SiteAlert> findBucket(
        UUID tenantId, UUID siteId, String eventType,
        LocalDate eventDay, Instant from, Instant to, Pageable page);
}
~~~

Example reading **one** partition via the repository:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<SiteAlert> first = repository.findBucket(
    tenantId, siteId, "BATTERY_LOW", day, from, to,
    CassandraPageRequest.first(50));

if (first.hasNext()) {
    Slice<SiteAlert> next = repository.findBucket(
        tenantId, siteId, "BATTERY_LOW", day, from, to,
        first.nextPageable());
}
~~~

This paginates **within one bucket**, not a complete solution for stitching multiple days. `Slice` reports "is there a next page?" without needing a total row count, and `CassandraPageRequest` carries Cassandra-compatible continuation state. Do not design APIs allowing jumps to `page=1000` via SQL-style offsets. If dynamic read conditions within the right keys are needed, use `CassandraTemplate` with `Query` and `Criteria`; the template remains bound by the partition design.

### Validating inputs right at the application layer

Before invoking the repository, the service should:

- Authorize the user to view `tenantId` and `siteId`; Cassandra does not enforce site-level business authorization automatically.
- Cap `pageSize`, buckets traversed, time window width, and concurrent requests.
- Normalize `Instant` to millisecond precision when used in keys or boundaries; define clear rules for sub-millisecond timestamps.
- Lock `from`/`to` inside the cursor; never substitute fresh timestamps on each page.
- Bind continuation tokens to query conditions and sign/verify tokens when needed; never let clients tamper with paging state.

## 10. Write path: a new table does not populate itself

Adding a CQL table does not make `alerts_by_site_type_day` receive data from `events_by_device_day` automatically. The system must decide **who builds the projection, when, and how to recover on failure**.

~~~mermaid
flowchart LR
    A["Event from device"] --> B["Ingest stream"]
    B --> C["Q1 table: events_by_device_day"]
    B --> D{"BATTERY_LOW?"}
    D -- Yes --> E["Q2 table: alerts_by_site_type_day"]
    D -- No --> F["Skip projection write"]
    E --> G["Site alerts API"]
    C --> H["Device history API"]
~~~

Rows in Q1 and Q2 typically belong to **two different partitions**. Succeeding on Q1 and failing on Q2 leaves skewed data; writing Q2 while Q1 fails can also happen if executed independently. Wrapping two `repository.save(...)` calls in a Java method does **not** create an RDBMS-style multi-table ACID transaction.

For resilient operations, choose a **replayable event source** with consumers updating tables at-least-once and idempotently by event key, or use a verified CDC/pipeline mechanism. Example flow:

1. Receive an event validated for schema, `tenantId`, `siteId`, and timestamp.
2. Persist to a durable, replayable source; fan out to Q1 writer and Q2 projector.
3. The projector writes Q2 rows only for `BATTERY_LOW`, preserving stable keys for safe retries.
4. Commit offsets/checkpoints after successful processing per pipeline semantics, with retries, dead-letter queues, and reconciliation.
5. Monitor lag, retry counts, events missing projections, and display-data age.

A multi-partition `LOGGED BATCH` carries high overhead and **does not provide relational transaction isolation/rollback**; do not use it as a default way to "sync every table." Choosing batches, CDC, or an event log should rest on atomicity needs, event ordering, and operational feasibility.

**Projection freshness** is a separate requirement. Setting `LOCAL_QUORUM` consistency for each table's reads/writes improves guarantees across **replicas of the same record**, yet does not make Q2 appear immediately after Q1 finishes writing if the projector is lagging.

## 11. Business edge cases easy to overlook

### Late-arriving or out-of-order events

A device goes offline and backfills yesterday's events. If the system picks buckets from `received_at`, alerts appear on the wrong day relative to the business timeline. Since we agreed on **UTC `event_time`**, the projector must derive `event_day` from `event_time`.

Timestamps in Cassandra have millisecond precision. If two distinct events collide on the same millisecond, `(device_id, event_id)` separates rows. If a source retries the same event with a modified timestamp or ID, normalize and deduplicate at ingestion.

### Devices changing sites

Suppose device D belonged to site A when an event happened, but moved to site B today. Under the contract "site **at the time of the event**," historical projection rows stay under A. If product wants historical records reassigned to the current site, that is **a different access pattern**: it requires changing the read/data model or running a projection migration job rather than silently updating `site_id` on old rows.

### Adding an acknowledgment status filter

"Show only **unacknowledged** alerts" sounds like `WHERE acknowledged = false`. Yet `acknowledged` is mutable, while the current table is keyed by site/type/day/time. Placing mutable state in a partition key forces status changes to **delete the old row and insert a new row**, creating tombstones, sync bugs, and race conditions. Re-evaluate the requirement: how frequently does status change, must queries filter by status, or can a separate index/task queue serve it? Never add a column assuming Cassandra filters it efficiently.

### Data deletion, retention, and TTL

Q1 and Q2 must have aligned retention rules per legal/product requirements. Cassandra TTL typically starts from the **row write time**, so late events can linger past the intended window if a fixed TTL is applied from ingest time. TTL also generates tombstones; compaction strategy and grace periods must fit write/update/delete patterns and replica repair.

When deleting all data for a device or tenant, locate and delete **every related projection**, not just Q1. Data-deletion workflows must keep a catalog of all query-serving tables so nothing is missed.

### Hot or oversized partitions

If one site emits hundreds of thousands of alerts/day, `(tenant, site, type, day)` can become an oversized or hot partition. Consider hourly buckets or controlled sharding, remembering each change increases partitions queried and pagination complexity. Benchmark with representative workloads, including coordinated alert bursts.

## 12. Safe rollout plan for changes

With a new table, the biggest risk usually lies in **data migration and read-path cutover**, not the `CREATE TABLE` statement.

| Phase | Action | Exit signal |
| --- | --- | --- |
| 1. Lock contract | Sign off filters, sort, freshness, retention, SLO, authorization | Clear example queries and acceptance criteria |
| 2. Measure load | Gather QPS, largest site, rows/day, fan-out, storage, p95/p99 | Confirmed partitions stay within measured bounds |
| 3. Create schema | Create Q2 table, configure RF/consistency per cluster and migration plan | Schema verified in staging environment |
| 4. Deploy projector | Wire ingest/replay/CDC, track lag and errors | New events land in Q2 with accurate keys and timestamps |
| 5. Backfill history | Scan Q1 history **by known partitions**; use appropriate metadata to avoid full-cluster scans; rate-limit Q2 writes | Covered required history range with checkpoints |
| 6. Reconcile | Compare source events vs projections by sample/site/day, check duplicates/missing | Discrepancies within agreed threshold |
| 7. Shadow read/canary | Run new API internally then for a small cohort; measure latency, errors, tombstones, lag | Meets SLO and correctness |
| 8. Shift traffic | Enable feature flag with rollback to legacy API or screen toggle | Runbook and monitoring dashboards active |
| 9. Clean up tech debt | Verify worker retries, retention, alerts, and steady operational cost | Clear operational ownership |

**Backfill caution:** Q1 splits data by tenant–device–day, so you cannot fetch all events for a site using `WHERE site_id = ...`. Backfill jobs must use a controlled device/partition list or historical event pipeline. Avoid cluster-wide `SELECT *` and avoid repeated `COUNT(*)` over large partitions for count comparisons.

**Safe sequence:** create Q2 table → enable writes for new data → backfill historical data → reconcile → enable user reads. If backfill and live writes run concurrently, use stable event keys to idempotently overwrite the same row, and checkpoint progress to resume after failures. When edits/deletes occur during backfill, define how reconciliation settles final state.

## 13. What must testing prove?

The following cases verify **the actual access pattern** rather than merely confirming a repository method returns data:

| Test | Expectation |
| --- | --- |
| Two devices at same site emit `BATTERY_LOW` on one day | Both appear in the site timeline ordered by `event_time` |
| Two tenants happen to share the same `site_id` | Data stays isolated via `tenant_id` in partition key and API authorization |
| Event arrives at exactly 00:00 UTC | Written into the new day's bucket |
| 24h window spans two UTC days | API reads both partitions without missing boundaries or duplicating items |
| Two alerts share the exact millisecond | Deterministic tie-breaker prevents rows from overwriting each other |
| Same event redelivered | No duplicate rows when key tuple stays unchanged |
| Q1 write succeeds while Q2 temporarily fails | Retry/replay pipeline fills projection; lag is measured |
| Site experiences alert burst | Latency, partition size, and compaction stay within bounds or bucketing strategy holds |
| Client changes filters while reusing old cursor | API rejects cursor instead of mixing pagination state |
| User lacks authorization for site | Rejected before querying database |
| TTL expires or data deletion requested | All related projection tables follow retention/deletion policy |

Test with **many devices, many partitions, late events, and high throughput**. A handful of rows working locally does not prove a schema fits production load. For time-series-oriented read tables, closely track p95/p99, timeouts, page size, partitions queried, dropped mutations, tombstone scans, compaction backlog, and projection lag.

## 14. Evaluation sheet template before accepting an access pattern

Every request to add a screen or filter should have a concise, reviewable record:

~~~text
Query name: Q2 — Latest BATTERY_LOW by site
Business owner: Operations team
Inputs: tenantId, siteId, eventType, from, to, cursor
Returned data: 50 records/page, eventTime DESC
Limits: max 24h/query, 30-day retention
Data freshness: <= 10 seconds (assumed target)
SLO: p95 <= 300 ms (assumed target)
Source table: events_by_device_day
Proposed read table: alerts_by_site_type_day
New partition key: (tenant_id, site_id, event_type, event_day)
Clustering key: event_time DESC, device_id ASC, event_id ASC
Additional writes: BATTERY_LOW events only
Pagination: per-bucket paging state + API cursor
Risks: projector lag, late data, hot partitions, backfill
Measurements: QPS, latency, lag, reconciliation drift, storage
Rollout criteria: backfill verified, dashboard/rollback ready
Re-evaluation triggers: added filters or load threshold exceeded
~~~

The evaluation sheet should explicitly state **which query patterns are supported** and which are not. This prevents misusing a table whose name sounds close while its partition key answers a different question.

## 15. Practice exercises

**Exercise A — Spotting a query-pattern shift.** On the Q1 table, product wants "the top 10 devices generating the most `DISCONNECTED` events system-wide this week." Explain why Q1 is unsuitable for answering this quickly; distinguish statistical/top-N needs from timeline needs, and propose an appropriate aggregation or OLAP architecture.

**Exercise B — Trying another access pattern.** Product changes Q2 to "all alert types of a site, without selecting `eventType`." Redesign the partition key or describe fanning out across a small set of types; estimate partitions read over 24 hours and changes to the API cursor.

**Exercise C — Operational planning.** Given a site with 100,000 alerts/day, average projection row 700 bytes, 30-day retention, RF=3. Estimate raw data size and RF-replicated size (excluding overhead); propose measurement criteria to choose between daily and hourly buckets. Do not use average row size alone to declare a partition safe.

**Exercise D — Failure scenario.** The system writes Q1 successfully, but the Q2 projector stops for 45 minutes. Describe how to detect lag, replay idempotently, reconcile, and decide when to re-enable the alerts screen. Explain the difference between single-table read consistency and cross-table completeness maintained by separate pipelines.

**Completion criteria:** learners clearly identify changes in inputs/filters/sorting, find the right partition key per query, estimate read and write costs, spot synchronization/backfill risks, and present a verification plan before shipping to production.

## References

- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): partition keys, clustering order, and queries.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): data models serving access patterns.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): composite primary keys and entity mapping.
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): `@Query`, repositories, and paging.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): querying with template and criteria.
