# Role of Primary Keys, Data Ordering, and Tag Design

> **Chapter:** InfluxDB 3 Engine  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Schema design for InfluxDB 3 Core and corresponding aspects in InfluxDB 3 Enterprise. This lesson explains the automatically generated primary key from timestamp and tag set, how the key identifies a point, how tag order affects column order and Parquet data, how to choose tags based on query workloads, and cardinality differences compared to InfluxDB OSS 1.x/2.x using TSM.

## 1. Why Must Primary Keys and Tags Be Designed Together?

A factory monitoring system can record temperature, humidity, and status for thousands of sensors. Every point must answer three questions:

- Which table/measurement does the data belong to?
- Which device, region, or context did the point originate from?
- At what timestamp was the point observed?

In InfluxDB 3, the timestamp and tag set work together to identify a row of data. Fields store measured values, while tags provide identifying and contextual information. How tags are chosen therefore simultaneously affects point uniqueness, duplicate-write behavior, storage ordering, and query efficiency.

For example, two sensors both send a temperature of 24 °C at the exact same timestamp. If both points share the same table, tag set, and timestamp, the system treats them as the same point identity. If the `sensor_id` tag is omitted, data from the two sensors risks being merged into a single row.

This lesson focuses on the **InfluxDB 3 Core 3.x** model; primary-key and tag-ordering principles are also described in InfluxDB 3 Enterprise documentation. Enterprise-specific details will be noted explicitly. Do not apply TSM 1.x/2.x cardinality rules to InfluxDB 3.

After this lesson, learners can:

- Describe a row's primary key in InfluxDB 3.
- Distinguish tag set, field set, and timestamp in point identification.
- Explain what happens when writing duplicates with the same table, tag set, and timestamp.
- Choose tags to identify devices, services, regions, tenants, or events.
- Distinguish the number of tag values from the number of tag columns.
- Design tag order around common queries.
- Understand why the first write matters for column order and sort order.
- Use SQL and line protocol to verify schema design.
- Recognize cardinality differences between TSM 1.x/2.x and InfluxDB 3.
- Plan table creation or migrations when an established schema needs to change.

## 2. InfluxDB 3 Data Model

InfluxDB 3 organizes data with the following structure:

~~~text
Database
  └── Table
        ├── time
        ├── tag columns
        └── field columns
~~~

- **Database** is a logical data storage area; this concept corresponds to a bucket in InfluxDB v2 and a database/retention policy in the InfluxDB v1 model.
- **Table** is a group of data with a shared structure; equivalent to a measurement in InfluxDB v1/v2.
- **Tag** is a string metadata column, typically used to identify source or context.
- **Field** is a column holding measured values or business data.
- **Time** is the point's timestamp, with nanosecond resolution in the InfluxDB 3 data model.

A row can be represented as:

| time | region | host | sensor_id | temperature_c | humidity_pct |
| --- | --- | --- | --- | ---: | ---: |
| 2026-12-07T08:00:00Z | ap-southeast-1 | edge-07 | s-17 | 23.7 | 61.2 |
| 2026-12-07T08:00:00Z | ap-southeast-1 | edge-07 | s-18 | 24.1 | 58.9 |
| 2026-12-07T08:01:00Z | ap-southeast-1 | edge-07 | s-17 | 23.8 | 61.0 |

In this example:

- `region`, `host`, and `sensor_id` are tag columns.
- `temperature_c` and `humidity_pct` are field columns.
- `time` is the timestamp.
- Two sensors share the same timestamp but differ in `sensor_id`, so their tag sets differ and the two points have distinct identities.

In InfluxDB 3, tag values are strings only. Fields can be integer, unsigned integer, float, string, or boolean. Do not store a temperature measurement as a tag merely because it might be filtered; measurements are fields.

## 3. A Row's Primary Key in InfluxDB 3

### 3.1. Automatically Determined Key

In InfluxDB 3 Core, the primary key of a row is the combination:

~~~text
primary key = timestamp + tag set
~~~

The table defines the scope of the key. The tag set is the set of tag key/value pairs on the point. The field set is not part of the primary key.

Conceptually:

~~~text
Table: sensor_readings

Tag set:
  region=ap-southeast-1
  host=edge-07
  sensor_id=s-17

Timestamp:
  2026-12-07T08:00:00Z

Primary key of row:
  (region, host, sensor_id, time)
~~~

This key is determined by InfluxDB from the schema and written points. Users do not declare a `PRIMARY KEY` column in SQL as in a traditional relational database.

### 3.2. Fields Do Not Make a Point Unique

The following two line protocol lines share the same table, tag set, and timestamp:

~~~text
sensor_readings,region=ap-southeast-1,host=edge-07,sensor_id=s-17 temperature_c=23.7 1796630400000000000
sensor_readings,region=ap-southeast-1,host=edge-07,sensor_id=s-17 humidity_pct=61.2 1796630400000000000
~~~

Both write to the same point identity. InfluxDB 3 Core merges the field sets of duplicate writes; the logical result can contain both `temperature_c` and `humidity_pct` in the same row.

Adding a field like `version=2i`, `sequence=10i`, or `event_number=3i` does not change the primary key. A new field does not create a distinct point.

### 3.3. Null Tags Do Not Participate in the Key's Tag Set

InfluxDB 3 documentation specifies that tags with NULL values are excluded from the primary key's tag set. In line protocol, empty tag values are not accepted; if a tag has no value, omit that tag from the tag set.

This matters when designing optional tags. For example, if `tenant_id` is absent on some points, do not arbitrarily substitute an empty string for missing values. Decide clearly which tenant a point belongs to and how missing-tenant cases should be represented.

### 3.4. Why Does the Primary Key Matter?

The primary key decides whether two writes refer to the same point. If an identifying tag is missing, data from two sources can collide. If timestamps are rounded too coarsely, multiple distinct events can collapse into the same identity.

Proper design must ensure:

- Points that must stay separate have distinct tag sets or distinct timestamps.
- Fields belonging to the same logical measurement can be written with the same tag set and timestamp.
- Never rely on field values to distinguish points.
- Never use overwrites on the same key to implement latest-state tracking in InfluxDB 3 Core.

## 4. Duplicate Point Writes and Overwrite Behavior in Core

### 4.1. Different Fields Are Merged

If two writes share the same table, tag set, and timestamp but have different field keys, InfluxDB 3 Core merges the field sets of duplicate writes.

Example:

~~~text
device_metrics,device_id=m-01 cpu_usage=42.5 1796630400000000000
device_metrics,device_id=m-01 memory_used_bytes=8589934592u 1796630400000000000
~~~

The two lines can form one row containing both `cpu_usage` and `memory_used_bytes`, because they share the same point identity and supply different fields.

### 4.2. Overwriting the Same Field Is Nondeterministic

If two duplicate-key writes set the same field to different values, InfluxDB 3 Core does not guarantee which value is retained. Queries may return either value; the outcome depends on write rate, flush/snapshot timing, compaction, and how data flows across ingest nodes in clustered environments.

Example not to use for status updates:

~~~text
device_status,device_id=sensor01 status="active" 1700000000000000000
device_status,device_id=sensor01 status="inactive" 1700000000000000000
~~~

Both points have the same table, tag set, and timestamp. You cannot rely on the second line being sent later to guarantee `inactive` wins.

Waiting a few seconds between two writes still does not make overwriting a deterministic ordered operation. InfluxDB 3 Core recommends an append-only write pattern when tracking changes.

### 4.3. Adding a `version` Field Does Not Resolve Collisions

The following example still has the same key:

~~~text
device_status,device_id=sensor01 status="active",version=1i 1700000000000000000
device_status,device_id=sensor01 status="inactive",version=2i 1700000000000000000
~~~

`version` is a field, so it does not participate in identity. If each state transition must be preserved, use distinct event timestamps or add an event-identifying tag if business logic requires distinguishing events at the same timestamp.

### 4.4. Append-Only Pattern for Status

Write each change as a point with the event's actual timestamp:

~~~text
device_status,device_id=sensor01 status="active" 1700000000000000000
device_status,device_id=sensor01 status="inactive" 1700000300000000000
device_status,device_id=sensor01 status="maintenance" 1700000600000000000
~~~

Query the latest status in SQL:

~~~sql
SELECT
    device_id,
    status,
    time
FROM device_status
WHERE
    device_id = 'sensor01'
    AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
~~~

If multiple events can occur at the exact same timestamp and each must be stored separately, add an `event_id` tag or another suitable identifying tag. Do not use an `event_id` field expecting it to alter the primary key.

## 5. Choosing Tag vs. Field

### 5.1. Use Tags for Metadata and Identification

Values like the following generally suit tags:

- `sensor_id`, `device_id`, `host`, `service`.
- `region`, `site`, `building`, `rack`.
- `environment`, `cluster`, `namespace`.
- `tenant_id`, `trace_id`, `event_id` when identifying or filtering on them is needed.

Tag values are strings and participate in the tag set. They fit information that identifies where a point came from or which context it belongs to.

### 5.2. Use Fields for Measured or Changing Data

Values like the following generally suit fields:

- `temperature_c`, `humidity_pct`, `pressure_kpa`.
- `cpu_usage`, `memory_used_bytes`, `duration_ms`.
- `request_count`, `error_count`, `energy_wh`.
- `status`, `message`, `is_connected` when they represent point-in-time data values to record.

Fields do not participate in the primary key. Changing field values over time produce distinct observations when timestamps differ.

### 5.3. Decision Table

| Question | If yes | Typically suitable design |
| --- | --- | --- |
| Does the value identify the source or context? | host, sensor, region | Tag |
| Need frequent filtering/grouping by attribute? | service, site, tenant | Tag |
| Is the value a measurement or computed metric? | temperature, latency, bytes | Field |
| Does the value vary from observation to observation? | CPU, temperature, status | Field |
| Must the value distinguish two points at the same timestamp? | unique event ID | Key-participating tag |
| Is the value solely for display or analysis? | message, payload size | Field |

Do not turn every filterable column into a tag. Evaluate the value's role in point identity and its effect on the number of tag columns in the table.

## 6. Cardinality: InfluxDB 3 Differs from TSM 1.x/2.x

### 6.1. High Cardinality in TSM

In InfluxDB OSS 1.x/2.x using TSM, each measurement + tag-set combination creates a series. An index manages these series; growing series counts can increase index memory and strain resources. A tag containing a per-record UUID, hash, or request ID can drive very high cardinality.

In TSM systems, schema design usually avoids putting every unique ID into tags. Depending on configuration, TSI can offload part of the index to disk and ease RAM pressure, yet cardinality remains a factor to control.

### 6.2. InfluxDB 3 Supports Very High Tag Value Cardinality

InfluxDB 3 uses a different storage engine and storage model than TSM. Core documentation notes that the storage engine supports very high tag value cardinality and series cardinality; tag value cardinality no longer impacts overall performance in the way TSM's in-memory index did.

This changes how IDs are evaluated:

- A `sensor_id` with millions of values can still be a reasonable tag.
- `trace_id` or `event_id` can be tags if filtering and point differentiation are required.
- Do not mechanically apply the old TSM rule that every UUID must be a field.

However, supporting very high cardinality does not mean resources are infinite or that unlimited tag keys can be added. Distinguish **the number of values of a tag** from **the number of tag columns in the schema**.

### 6.3. Too Many Tag Columns Still Complicate the Key

Each tag column adds another component to the tag set and key structure. Too many tag columns make schemas wide and increase primary-key sorting complexity.

Therefore:

- Using high tag value counts for identification works well in InfluxDB 3.
- Keep tag key counts aligned with what queries and the data model actually require.
- Avoid stuffing dozens of unnecessary attributes onto every point.
- Do not pack multiple attributes into one long tag string just to reduce column count; that complicates queries and often forces pattern matching.

## 7. Tag Order Affects Sorting and Queries

### 7.1. The Primary Key Is an Ordered Set

In InfluxDB 3, the primary key is formed from the tag set and timestamp in a defined schema order. Core and Enterprise docs describe the primary key as an ordered set of tags and time; this key determines data sort order inside Parquet files.

Example tag design:

~~~text
region, host, service, device_id, time
~~~

If workloads frequently filter by `region` and then `host`, place those two tags early in the tag order. Less frequently queried tags can go later.

### 7.2. Column Order Is Set on the First Write

In InfluxDB 3 Core, the first write to a table establishes the physical column order. Columns appearing earlier are generally faster to filter/access during queries.

Example first-write line protocol:

~~~text
cpu,region=ap-southeast-1,host=edge-07,service=checkout usage_system=21.4 1796630400000000000
~~~

The tag order is:

1. `region`
2. `host`
3. `service`

If queries mainly filter by `region` and `host`, this order fits the query workload.

Once a table is created, column order cannot be changed in place. Any new tag added after the first write is appended after existing columns in column order. Plan ahead before ingesting production data into a table.

### 7.3. Pre-Create Tables to Control Tag Order

To control schema before ingest, create the table via CLI:

~~~bash
influxdb3 create table \
  --database telemetry \
  --tags region,host,service,device_id \
  --fields usage_system:float64,usage_user:float64 \
  cpu
~~~

The order in `--tags` defines the declared tag column order. This example puts `region` and `host` first because they are the two most common filter predicates.

Tables can also be created via the HTTP API with a tags array in the desired order. Verify exact CLI/API syntax for your running version before applying in production.

Note: Core's manual table creation command requires declaring tag columns; line protocol still treats the tag set as an optional part of a point.

### 7.4. Do Not Confuse Physical Ordering with `ORDER BY`

`ORDER BY` in SQL sorts rows returned for a query. It does not change the primary key, alter tag order, or rewrite physical data order on disk.

Example:

~~~sql
SELECT time, region, host, usage_system
FROM cpu
WHERE
    time >= now() - INTERVAL '1 hour'
    AND region = 'ap-southeast-1'
ORDER BY time DESC
LIMIT 100;
~~~

`ORDER BY time DESC` requests newest rows first in the output. Tag order in the schema is a storage and data-sorting design choice. The two concepts both relate to performance but do not replace one another.

## 8. Designing Tags Around the Query Workload

### 8.1. List Real Queries Before Finalizing the Schema

Before creating tables, gather critical queries from dashboards, alerts, and applications:

| Common query | Required tags |
| --- | --- |
| CPU for a region | `region` |
| CPU for a host within a region | `region`, `host` |
| Latency by service | `service` |
| Sensor by site and device | `site`, `sensor_id` |
| Events for a tenant | `tenant_id` |
| Specific trace | `trace_id` |
| Events for a device | `device_id`, optionally `event_type` |

Then order tags by filter frequency and importance. Do not choose ordering alphabetically by habit if it does not reflect actual queries.

### 8.2. Prefer Simple Filters

Separate attributes into distinct tags:

~~~text
sensor_readings,location=kitchen,sensor_model=A612,sensor_id=1726ZA temperature_c=22.1
~~~

Query:

~~~sql
SELECT time, temperature_c
FROM sensor_readings
WHERE sensor_id = '1726ZA'
  AND location = 'kitchen'
  AND time >= now() - INTERVAL '1 hour';
~~~

Avoid merging multiple attributes into one tag:

~~~text
sensor_readings,sensor=loc-kitchen.model-A612.id-1726ZA temperature_c=22.1
~~~

With combined tags, querying a single ID requires pattern matching or string splitting. Separate tags allow clean equality filters and easier maintenance.

### 8.3. Tag Values Must Keep Stable Semantics

Do not overload the same tag key for different concepts depending on the point. For instance, `location` should always mean location—not sometimes region, sometimes rack, sometimes tenant. If sources have incompatible schemas, consider separate tables or normalizing tag names before ingest.

Tag values are case-sensitive. `prod`, `Prod`, and `PRODUCTION` become distinct values. Standardize casing and naming conventions at the producer to avoid creating unwanted extra values.

## 9. Avoiding Wide Schemas and Sparse Schemas

### 9.1. Wide Schemas

A wide schema is a table with too many tag and field columns. It can:

- Increase resource costs during persistence.
- Complicate the primary key due to many tags.
- Increase query work when selecting many columns.
- Approach configured column limits per table.

If one table holds completely unrelated event types with hundreds of distinct fields, consider splitting tables by data type instead of putting everything into one giant schema.

### 9.2. Sparse Schemas

A sparse schema occurs when many rows contain NULL across many columns. One cause is writing heterogeneous points into one table: source A has `price`, source B has `cost` and `volume`, yet fields share no common semantics.

Another cause is writing fields of the same measurement at slightly different timestamps. Example:

~~~text
sensor_readings,device=s-17 temperature_c=23.7 1796630400000000000
sensor_readings,device=s-17 humidity_pct=61.2 1796630400000001000
~~~

Two distinct timestamps produce two separate rows, each missing the other's field. If temperature and humidity are observed at the same instant, write them in the same field set:

~~~text
sensor_readings,device=s-17 temperature_c=23.7,humidity_pct=61.2 1796630400000000000
~~~

When schemas are consistent and fields of a point share the same timestamp, data stays more compact and easier to query.

### 9.3. Do Not Reuse the Same Name for a Tag and a Field

In InfluxDB 3, both tags and fields are stored as columns in the table. Using the same name for a tag and a field causes a column conflict and writes may fail.

For example, do not make `status` both a tag and a field in the same table. Choose one consistent role or rename them—such as `status_code` and `status_message`—when two columns represent different concepts.

## 10. Design Example: Factory Telemetry

### 10.1. Requirements

A factory has multiple regions, gateways, and sensors. Common queries:

- Average temperature of a region.
- History of a single sensor.
- Compare devices of the same model.
- Find sensors reporting data during a time interval.
- Analyze temperature and humidity readings at the same timestamp.

Suggested schema:

| Column | Role | Reason |
| --- | --- | --- |
| `region` | Tag | Filter by deployment region |
| `site` | Tag | Filter by factory site |
| `gateway_id` | Tag | Identify gateway |
| `sensor_id` | Tag | Identify measurement source |
| `sensor_model` | Tag | Group devices by model |
| `temperature_c` | Field | Measured value |
| `humidity_pct` | Field | Measured value |
| `battery_mv` | Field | Measured value |
| `time` | Timestamp | Observation time |

If dashboards mainly filter by `region` and `site`, place them first in tag order:

~~~text
sensor_readings,region=ap-southeast-1,site=plant-a,gateway_id=gw-02,sensor_id=s-17,sensor_model=A612 temperature_c=23.7,humidity_pct=61.2,battery_mv=3280i 1796630400000000000
~~~

### 10.2. Querying One Sensor

~~~sql
SELECT
    time,
    temperature_c,
    humidity_pct,
    battery_mv
FROM sensor_readings
WHERE
    region = 'ap-southeast-1'
    AND site = 'plant-a'
    AND sensor_id = 's-17'
    AND time >= now() - INTERVAL '24 hours'
ORDER BY time DESC;
~~~

Tags in `WHERE` identify the right series and query scope. Timestamp bounds the data window.

### 10.3. Querying to Compare Models

~~~sql
SELECT
    time,
    sensor_model,
    sensor_id,
    temperature_c
FROM sensor_readings
WHERE
    site = 'plant-a'
    AND sensor_model = 'A612'
    AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC;
~~~

`site` and `sensor_model` are metadata used for filtering and comparison. `temperature_c` is a measured field and should not be moved into the tag set just for querying.

## 11. Design Example: Service Metrics and Traces

An API system has metrics by service, region, and host. You can use:

~~~text
http_request,region=ap-southeast-1,service=checkout,host=api-07 duration_ms=42.6,status_code=200i 1796630400000000000
~~~

The tag set identifies `region`, `service`, and `host`. Fields hold latency and status code. If querying by a specific trace ID in InfluxDB 3 is needed, `trace_id` can be added as a tag:

~~~text
http_request,region=ap-southeast-1,service=checkout,host=api-07,trace_id=tr-8f31 duration_ms=42.6,status_code=200i 1796630400000000000
~~~

Core supports very high tag value cardinality, so there is no need to mechanically enforce TSM's UUID/trace-ID restrictions. However, add the tag only when trace ID truly needs to be filtered or used to distinguish points; avoid adding tags that serve no queries.

If each request is an independent event, timestamps must reflect request time and the tag set must distinguish events that may share a timestamp. A `request_id` field does not make a point unique.

## 12. Event ID and Timestamp: Ensuring Events Are Not Accidentally Merged

Suppose two alerts from the same device are emitted within the same nanosecond. If table, tag set, and timestamp match, they share the same key. To preserve both events, there are two options:

1. Use more accurate source timestamps if the two events actually occurred at different times.
2. Add an identifying tag such as `event_id` so the two points have distinct tag sets.

Example:

~~~text
device_events,device_id=s-17,event_id=evt-1001 severity="warning",code=301i 1796630400000000000
device_events,device_id=s-17,event_id=evt-1002 severity="critical",code=501i 1796630400000000000
~~~

The two points differ in `event_id`, so their tag sets differ. Do not turn `event_id` into a field if its purpose is to keep two same-timestamp events as two independent points.

Do not fabricate random fake timestamps merely to avoid collisions if the timestamp is a business time that must remain accurate. If a tie-breaker order is needed, use a deterministic sequence/event ID tag.

## 13. Schema Evolution: Changing Tags After a Table Exists

### 13.1. What Must Be Locked In Up Front

InfluxDB 3 is schema-on-write: tables can be created on first write or pre-created via CLI/API. The first write sets physical column order and tag order. Tags added later sit at the end of column order.

Existing column order cannot be altered in place inside an existing table. Tag/field definitions are also part of the table schema; you cannot switch a column's role from tag to field simply by re-sending line protocol with a different type.

### 13.2. When Tag Order Needs to Change

If a table already contains data and a new workload requires a different tag order:

1. Design the target schema and tag order based on the new queries.
2. Create a new table with tag columns in the desired order.
3. Write new data to the new table or backfill history through a verified procedure.
4. Reconcile row counts, tag values, time ranges, and query results.
5. Cut dashboards/consumers over to the new table.
6. Retain or retire the old table per migration and retention policy.

Do not attempt to edit Parquet files or the catalog manually to change the primary key. Use supported APIs/CLIs and migration workflows.

### 13.3. When Only a New Tag Needs to Be Added

If a new attribute must be filtered, a tag column can be added within the version's schema capabilities. However, the new tag will appear after existing columns. Evaluate whether it will become the most frequent filter condition; if so, designing a new table may be necessary rather than just appending a trailing column.

## 14. Comparing InfluxDB 3 with TSM 1.x/2.x

| Aspect | InfluxDB OSS 1.x/2.x TSM | InfluxDB 3 Core/Enterprise |
| --- | --- | --- |
| Identity model | Measurement + tag set + timestamp identify a point; series formed from measurement/tag set | Table-scoped primary key from tag set + timestamp |
| Tag values | Tags are indexed; high cardinality can increase index/memory cost | Storage engine supports very high tag value and series cardinality |
| Impact of tag column count | Many tags create many series and index entries | Many tag columns make schemas wide and sorting keys complex |
| Tag ordering | Mainly affects series key/index semantics; no 3.x-style first-write Parquet sort key rule | Initial tag order determines column order and primary-key sort order |
| Storage | TSM files, WAL, cache, compaction | Columnar Parquet-based storage engine |
| Common queries | InfluxQL in 1.x; Flux in 2.x | SQL and InfluxQL; Flux is not Core's native query engine |

A migration note: advice against putting UUIDs/trace IDs in tags under TSM aimed to curb series count and index pressure. InfluxDB 3 changes cardinality limits, so re-evaluate designs against real query workloads and tag column counts. Do not copy legacy guidelines blindly to the new engine.

## 15. Tag and Primary Key Design Checklist

| Item | Question | Pass criterion |
| --- | --- | --- |
| Point identity | Which points must stay distinct? | Tag set/timestamp sufficiently unique |
| Timestamp | Is precision fine enough to separate events? | No collisions from time rounding |
| Tag role | Are tags metadata/identifiers? | No measurement values stored as tags |
| Field role | Are fields measurements or payloads? | Fields are not misused as keys |
| Cardinality | Is the target engine TSM or InfluxDB 3? | Applied version-appropriate guidelines |
| Tag columns | Are there too many tag keys? | Schema is not needlessly wide |
| Tag order | Which tags are filtered most often? | Priority tags appear first |
| First write | Who creates the table and sends the first line? | Schema order is controlled |
| Queries | Do filters use tag equality and time bounds? | Clear queries aligned with workload |
| Duplicates | Are identical time/tagset writes repeated? | Do not rely on overwrites in Core |
| Homogeneity | Do points in a table share a similar schema? | No sparse schema |
| Naming | Are tag/field names clear and non-colliding? | Each column has one meaning |
| Migration | Does tag order need to change? | Create target table and reconcile |
| Validation | Were duplicate-timestamp edge cases tested? | Points are not accidentally merged |

## 16. Practice Exercises with Answers

**Exercise 1 — Identify the key.** A row has table `cpu`, tag `host=node-01`, timestamp `T`, and field `usage=30`. Which parts form the primary key?

**Answer:** Table `cpu` defines the scope; the row's primary key is tag set `host=node-01` combined with timestamp `T`. Field `usage` does not participate in the key.

**Exercise 2 — Two sensors at the same timestamp.** Two sensors report at 08:00 with the same `region` and `host`. Which tag prevents merging into one point?

**Answer:** Add an identifying tag such as `sensor_id`; the two sensors have distinct tag sets.

**Exercise 3 — Field ID.** Can a field `event_id` distinguish two events with the same timestamp and tag set?

**Answer:** No. Fields do not participate in the primary key. To distinguish them, use distinct timestamps or an event-identifying tag.

**Exercise 4 — Duplicate field.** Two writes share the same table, tag set, and timestamp; one writes `temperature=20`, the other writes `temperature=21`. Does Core guarantee the final value is 21?

**Answer:** No. InfluxDB 3 Core does not guarantee winner order when overwriting the same field of duplicate points; use append-only writes with unique timestamps.

**Exercise 5 — Tag order.** Dashboards filter most frequently on `region` and `host`. Where should they sit in tag order?

**Answer:** Put `region` and `host` ahead of less frequently queried tags during table creation/first write.

**Exercise 6 — Changing tag order.** A table already ingested data with order `host, region, service`. Can it be changed in place to `region, host, service`?

**Answer:** No. Established column order cannot be changed in place; create a new table with the desired order and migrate the data.

**Exercise 7 — Cardinality.** Should `trace_id` be excluded from tags in InfluxDB 3 solely because every request has a unique trace ID?

**Answer:** Do not apply TSM rules mechanically. InfluxDB 3 supports very high tag value cardinality; base the decision on filtering/identification needs and the cost of adding another tag column.

**Exercise 8 — Wide schema.** A table has hundreds of tag columns, even though each tag has few values. What issues can arise?

**Answer:** Wide schemas and a more complex primary key, affecting sorting and resource usage. Reduce tag columns or split tables by data type.

**Exercise 9 — `ORDER BY`.** Does `ORDER BY time DESC` change the primary-key sort order in Parquet?

**Answer:** No. It only sorts query results. Primary key and tag order are schema/storage properties.

**Exercise 10 — Line protocol design.** Write a point for sensor `s-17` at site `plant-a`, region `ap-southeast-1`, measuring temperature 23.7 °C and humidity 61.2% at a single timestamp.

**Answer:**

~~~text
sensor_readings,region=ap-southeast-1,site=plant-a,sensor_id=s-17 temperature_c=23.7,humidity_pct=61.2 1796630400000000000
~~~

Tag order reflects query priority; both measurements for the same observation share the same timestamp and tag set.

## 17. Official Reference Documentation

1. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary keys, tags/fields, tag order, wide/sparse schemas.
2. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — primary keys and tag order in storage.
3. [InfluxDB 3 Core — Get started / Data model](https://docs.influxdata.com/influxdb3/core/get-started/) — databases, tables, columns, primary keys, and sort order.
4. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point identity, duplicate points, and append-only patterns.
5. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) — creating tables and tag ordering.
6. [InfluxDB 3 Core — SQL ORDER BY](https://docs.influxdata.com/influxdb3/core/reference/sql/order-by/) — sorting query outputs.
7. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — impact of series cardinality in TSM.
8. [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — tag indexing and design guidelines for TSM.

> **Design principle:** in InfluxDB 3, the table defines scope, the tag set and timestamp form the primary key, and fields hold measured values. Choose tags sufficient to distinguish points; order tags around critical queries right from table creation/first write; recognize that 3.x cardinality differs from TSM; and never use overwrites on the same key to manage latest state.
