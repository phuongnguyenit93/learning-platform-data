# Cardinality in TSM and the Risks of Using Dynamic Values as Tags

> **Chapter:** Schema Design  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Context:** Learning how to organize and query InfluxDB time series for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and corresponding query languages. This lesson focuses on **series cardinality on the InfluxDB OSS 1.x/2.x TSM engine**, the impact of high-churn tags, and how to measure and remediate it across Telegraf, retention, dashboards, and alerting.

## 1. One Schema Bug Can Turn 100 Requests/Second into Millions of Series

An Orders application emits latency metrics for 100 HTTP requests per second. Initially, the author sets tags **service=orders**, **env=prod**, **route=/orders/{id}**, and stores response time in field **latency_ms**. There may be millions of points, yet only a finite number of tag combinations.

After a deployment, a developer adds **request_id** as a tag to look up individual requests easily. Because every request has its own ID, the system starts creating nearly **100 new series keys per second**, equivalent to **8,640,000 new keys in 24 hours** under steady traffic when all IDs are unique. The points-per-second rate stays unchanged, while the number of index keys grows continuously.

That phenomenon is **high series cardinality**. On TSM, it can increase indexing overhead, RAM/page cache usage, I/O, write times, and query latency. The issue is not that InfluxDB "cannot store many samples"; the problem is that an attribute changing on every event was promoted into a **series identity component**.

After this lesson, learners can:

1. Distinguish **point count**, **tag-value cardinality**, and **series-key cardinality**.
2. Estimate the number of tag combinations and **new series creation rate**, including when tags have dependent relationships.
3. Distinguish the **TSM data engine** from the **inmem/TSI index** and explain cardinality's impact on resources.
4. Choose tags and fields based on business semantics, filter/group needs, stability, and cost.
5. Spot anti-patterns such as request IDs, full URLs, timestamps, pod UIDs, or log messages in tag positions.
6. Measure cardinality using **InfluxQL on 1.x** and **Flux on OSS 2.x**, and understand differences with **InfluxDB 3 Core**.
7. Build a workflow to fix schemas and validate Telegraf pipelines, retention, dashboards, and alerts while preserving data meaning.

## 2. Tags, Fields, Timestamps, and Series Identity

### 2.1. Reading a Point

~~~text
http_requests,env=prod,route=/orders/{id},service=orders latency_ms=15.3,success=true 1735689600000000000
~~~

| Component | Example | Purpose |
| --- | --- | --- |
| Measurement (v1/v2) | **http_requests** | Groups metrics of the same meaning |
| Tag keys | **env**, **route**, **service** | Categorical attribute names, filterable and groupable |
| Tag values | **prod**, **/orders/{id}**, **orders** | String values paired with tag keys |
| Fields | **latency_ms=15.3**, **success=true** | Measured values, floats/booleans and other field types |
| Timestamp | **1735689600000000000** | 2025-01-01T00:00:00Z, nanoseconds since Unix epoch |

In InfluxDB OSS 1.x/2.x using TSM, **measurement + entire tag set** is the indexed identifier used to locate a series. A tag set is a set of key=value pairs, such as **{env=prod, route=/orders/{id}, service=orders}**. Field values do not participate in the tag set combination; changing latency from 15.3 to 24.7 does not create a new tag set.

**Tag values are strings**, even if they look like numbers or booleans; a temperature requiring `AVG`/`MAX` must be a numeric field, not a tag. Timestamp is the point's observation time, not a tag; putting a timestamp string into a **received_at** tag turns every sample into a new series.

### 2.2. Series Key, Point Identity, and Documentation Nuances

OSS 2.x **high-cardinality** troubleshooting docs describe a **series key** as the combination of measurement + tags. Under that view:

~~~text
cpu,host=web-1,region=asia usage_idle=91.1 1735689600000000000
cpu,host=web-1,region=asia usage_idle=89.3 1735689660000000000
cpu,host=web-2,region=asia usage_idle=84.5 1735689600000000000
~~~

There are **3 points** but only **2 measurement + tag set combinations**. The first two points share one tag set, differing only in timestamp and field value.

**Duplicate points** in TSM are identified by **measurement + tag set + timestamp**. If two readings from two devices share a measurement/time but accidentally omit the device-identifying tag, they collide and fields can merge/overwrite under TSM rules.

**Terminology note:** some InfluxDB 1.x glossary pages describe a logical series as **measurement + tag set + field key**, while OSS 2.x cardinality troubleshooting uses **measurement + tag set** for series key. When comparing metrics or commands across versions, state clearly whether you are counting **tag keys, logical field series, or server tool output**. In this lesson, **C_tagset** counts **measurement + tag set** combinations and is the quantity directly inflated by high-churn tags.

### 2.3. One Device Can Contribute Multiple Series

A sensor **s-17** at plant-a has tag set **device=s-17,site=plant-a**. If the device moves to plant-b and **site** is also a tag, there are now two historical tag sets for the same physical sensor. If **firmware_version** takes 5 values over the retention window, even more combinations can appear. **Counting series does not equal counting devices.**

## 3. Cardinality Math: Counting Real Combinations

### 3.1. Three Easily Confused Numbers

- **Point count:** total samples over time. One sensor measuring every 10 seconds produces **8,640 points/day**.
- **Tag-value cardinality:** number of distinct values for a single tag key; e.g., tag **site** has 12 values.
- **C_tagset:** number of measurement + full tag key/value pair combinations actually seen within the data scope considered.

For a measurement with three tags A, B, C, the theoretical upper bound when all values combine independently is:

~~~text
C_tagset <= |values(A)| × |values(B)| × |values(C)|
~~~

With multiple measurements, sum the combinations across measurements; do not assume every measurement shares the same tags. The formula above is an **upper bound**, not a guaranteed count: dependencies between tags can make the actual count much smaller.

### 3.2. Sensor Case with Stable Tags

Assume **12 sites × 40 sensors/site = 480 sensors**. Each sensor sends **1 point every 10 seconds** to measurement **environment**, with stable tags **site** and **device**, and each device belongs to exactly one site:

~~~text
(site,device) combinations: 12 × 40 = 480
Points/sensor/day: 86,400 / 10 = 8,640
Total points/day: 480 × 8,640 = 4,147,200
C_tagset: 480 (constant if tags do not change)
~~~

There are **4.1 million points/day** but only **480 tag sets**. This is classic time-series data: long sequences of values over time across a few stable identities.

### 3.3. Adding a Unique reading_id to Every Point

~~~text
# Before the dynamic ID:
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a temperature_c=26.7 1735689610000000000

# After attaching reading_id:
environment,device=s-17,reading_id=r-001,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,reading_id=r-002,site=plant-a temperature_c=26.7 1735689610000000000
~~~

If **reading_id** is new on **every point** and never repeats system-wide:

~~~text
New tag sets/day ≈ 4,147,200
Increase vs. 480 tag sets = 8,640×
Over 7 days: 29,030,400 tag sets generated
~~~

That seven-day figure is an idealized count of **combinations ever seen**, not a guarantee of series simultaneously active in the index: data age, shards, retention, metadata, and compaction behave per engine. Nor can it be converted directly to GB without knowing actual configuration.

### 3.4. Dependent Tags

Suppose there are **5 regions, 100 global device IDs**, and each device belongs to exactly one region. **5 × 100 = 500** is only the possible combinations if every device appeared in every region; active tag sets total only **100**. If devices migrate across regions within the retention period, historical cardinality can rise.

Forecasting models should look simultaneously at **actual combinations**, **new values per day**, **churn per redeploy**, **measurement count**, and **retention duration**. Looking only at tag value counts in a current snapshot can hide rapid identity churn.

## 4. Why Must TSM and TSI Be Distinguished?

### 4.1. TSM Stores Points; Series Index Locates Tags

**TSM (Time-Structured Merge Tree)** is the time-series storage engine in InfluxDB OSS 1.x/2.x. Compressing and storing points over time is one cost; managing the catalog of measurements, tags, and series keys to locate and write data is **another** cost.

InfluxDB 1.x supports the **inmem** index (lookup index primarily in RAM) and **TSI / tsi1** (Time Series Index storing most index structures on disk using memory mapping/page cache). TSI was built to handle more series when a purely RAM-resident index hits limits.

TSI still maintains hot LogFiles/indexes, SeriesFile, IndexFiles, WAL, compaction/merging, and query memory. **Using TSI does not make millions of new series per hour free**; it only changes the shape of resource bottlenecks.

### 4.2. Path of a New Tag Set

~~~mermaid
flowchart LR
    A["Point + measurement + tags"] --> B{"Does series key exist?"}
    B -->|Yes| C["Reuse index ID/entry"]
    B -->|No| D["Register new series in index"]
    C --> E["Write TSM data"]
    D --> E
    D --> F["Increase metadata, index I/O, and compaction"]
    E --> G["Query by tags and time"]
~~~

Each new tag set requires metadata and corresponding lookup structures. When retaining many distinct combinations, indexing, querying, and caching operations can become far more expensive than appending points to existing series.

**Observed symptoms** include rising RAM or page cache, high CPU/index I/O, lower write throughput, slower tag-filtering or series-listing queries, and higher p95/p99 latency; `inmem` can even risk OOM on constrained infrastructure. There is no universal "X series guarantees OOM" threshold across all versions or servers. Always test with realistic workloads.

### 4.3. High Point Count Is Not High Cardinality

One sensor writing 1,000,000 points with constant tags can be heavy on **storage and scan time** while creating only one tag set. Conversely, 1,000,000 points where each point has a unique request ID tag can place heavy pressure on the index even with roughly similar raw data size.

Two distinct resource-control questions:

1. **How many points/second and bytes/point?** → TSM ingestion, storage, and compaction capacity.
2. **How many new tag sets/second, and how many series must queries touch?** → index overhead and query complexity.

## 5. High-Churn Tags to Avoid on TSM

| Risky Tag | Why It Causes Problems | Usually Better Option |
| --- | --- | --- |
| **request_id**, **trace_id**, **span_id** | Nearly a new value per event | String field or logs/traces |
| **event_uuid**, **reading_id**, **message_id** | New ID per point | Field if ID must accompany point; event store for fast lookup |
| **timestamp_string**, **ingest_at** | Every write produces a different value | Native point timestamp, or diagnostic field |
| **path=/orders/98431** | URL contains dynamic ID | **route=/orders/{id}** |
| **raw_log**, **stacktrace**, **error_message** | Free text with IDs/addresses/timestamps | Log store; low-cardinality **error_class** tag |
| Large-scale **session_id**, **user_id** | Users/sessions grow over time | Field or separate analytics store; check PII |
| **pod_uid**, **container_id** | IDs change on every scale/redeploy | **service/workload/namespace** tags at aggregate level |
| **build_hash**, **commit_sha** | Grows with every release | Field; release channel or version tag if comparison is needed |
| **temperature_c**, **latency_ms**, **bytes** | Continuously changing measurements | Numeric fields for AVG/MAX/SUM/rate |

**Not every ID is bad:** a stable **device_id** for 500 sensors is a sensible tag if dashboards need per-device charts. **Status class** with a few groups (2xx, 4xx, 5xx) also fits well. Evaluate tag values by **creation rate**, **total cardinality**, **cross-product with other tags**, **query needs**, and **server capacity**.

### 5.1. Bad vs. Good: API Latency

~~~text
# TSM risk: every request brings a unique path and ID
http_requests,path=/orders/83921,request_id=ab62,service=orders latency_ms=15.3
http_requests,path=/orders/83922,request_id=de91,service=orders latency_ms=245.1

# Reasonable for latency dashboards by service and route
http_requests,env=prod,method=GET,route=/orders/{id},service=orders,status_class=2xx latency_ms=15.3,request_id="ab62"
http_requests,env=prod,method=GET,route=/orders/{id},service=orders,status_class=5xx latency_ms=245.1,request_id="de91"
~~~

Here **service**, **route template**, **method**, and **status_class** repeat across many requests; **request_id** lives in a field. String fields do not have a tag-style value lookup index: if fast lookup of individual requests by ID is required, storing detailed events in **tracing/log search** fits better.

### 5.2. Bad vs. Good: Frequently Replaced Pods

~~~text
# Creates series per UID; useful for short-term debugging but high churn:
cpu,cluster=cluster-a,namespace=payments,pod_uid=p-92e61 usage_pct=73.0

# Workload-level aggregated metric:
cpu,cluster=cluster-a,namespace=payments,workload=checkout usage_pct=73.0
~~~

The second line is meaningful **only if `usage_pct` has been properly computed/aggregated at the workload level**. If 20 pods emit points at the same timestamp, dropping pod UID and writing 20 points with identical measurement/tag set causes point collisions—it **does not automatically average or sum CPU**. Either aggregate intentionally or retain a source-distinguishing tag in raw data.

### 5.3. Even a Version Label Can Grow Series

Tag **firmware_version** will not generate millions of values per hour, yet 500 sensors going through 10 releases during the retention period can multiply combinations. Deciding between tag and field for firmware depends on cross-version comparison needs and retention length; if dashboards only need the current version, a device registry may be better.

## 6. Designing Tags Around Business Needs

### 6.1. Questions Before Adding a Tag

1. Does this attribute describe a **stable source/context** or a **measured value**?
2. Will dashboards, Flux/InfluxQL queries, or alerts frequently **filter/group** by it?
3. How many values exist currently and **how many new values are created per day**?
4. Is it dependent on another tag? For example, each device belongs to one site.
5. If this tag is omitted, will distinct sensors, pods, or sources **collide on points** with equal timestamps?
6. Could it contain PII, tokens, sensitive URLs, or untrusted input?
7. What happens to **dashboard variables and alert labels** when a tag value changes?

In TSM, tags are indexed so tag filtering is usually faster than field-value filtering, at the cost of higher cardinality. Therefore, do not go to the extreme of moving **every ID to a field**: stable IDs queried often (device, service, bounded tenants) often belong as tags. **A tenant tag does not replace access control** at the bucket/database/app level.

### 6.2. Sensible Design for Sensors and APIs

| Attribute | Choice on TSM | Explanation |
| --- | --- | --- |
| **site**, **region**, **env** | Tag | Few values, filtered/grouped frequently |
| Stable **device_id** | Tag if per-device series are needed | Essential measurement identity |
| **service**, **method**, **route_template** | Tag | Supports SLO stats and dashboards |
| **status_class=5xx** | Tag | Few groups, easy alerting |
| **temperature_c**, **latency_ms** | Numeric field | Needs AVG/MAX/percentiles |
| **request_id**, **message_uuid** | Field or trace/log store | One-off ID, should not be indexed per event |
| **firmware_version** | Tag or field depending on goal | Values can accumulate across upgrades |
| **received_at** | Field/ingest metadata | Do not replace measurement timestamp; avoid timestamp tags |

Keep schema naming consistent: **service** differs from **Service**; **s-17** differs from **S-17**. Normalize tag values at the source when business rules allow. Avoid dynamic tag keys like **error_404=true**, **error_500=true**; use key **status_class** with finite values. Never generate separate measurements per host/device.

## 7. Telegraf: Stopping Cardinality at the Collection Gate

### 7.1. Gateway Data Contract

Suppose IoT sensors emit line protocol over MQTT. Good payload:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
environment,device=s-17,site=plant-a temperature_c=26.7,humidity_pct=64.0
~~~

Poor payload:

~~~text
environment,device=s-17,reading_id=3ba61,site=plant-a temperature_c=26.4
environment,device=s-17,reading_id=8f392,site=plant-a temperature_c=26.7
~~~

If **reading_id** is only for message tracing, fix the serializer at the gateway so it becomes a **string field** or move it to an event system, while tags **device + site** still separate sources cleanly. If low-latency lookup by reading ID is mandatory, consider an event/log store indexed by ID.

### 7.2. Illustrative MQTT → Telegraf → InfluxDB OSS 2.x Config

Assume broker **127.0.0.1:1883**, InfluxDB OSS 2.x **127.0.0.1:8086**, organization **plant-ops**, bucket **env_raw** created, and a write-authorized token.

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  omit_hostname = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  qos = 1
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

**omit_hostname = true** prevents Telegraf from automatically injecting the agent's **host** tag onto every metric in this example; production may wish to keep `host`, but must include it in cardinality math. **data_format = "influx"** expects line protocol payloads and does not automatically extract **device/site** from MQTT topics. To pull metadata from topics, configure an explicit parser/processor mapping or have the gateway embed it in the payload.

Test publish when the broker requires no authentication:

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-2/environment \
  -m 'environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

This example omits timestamps so the server assigns ingestion time; production should carry accurate **event timestamps** if samples may arrive delayed. **Do not add timestamps as tags** just to record arrival time.

For InfluxDB 3 Core, use a Telegraf version with **outputs.influxdb_v3** and a native **database** configuration, or a supported v2-compatibility endpoint. Do not reuse OSS 2.x config verbatim as if InfluxDB 3 Core had native organizations/buckets.

## 8. Measuring Cardinality on a Running System

### 8.1. InfluxDB OSS 1.x — InfluxQL

Select the right database and retention policy scope before inspecting results. InfluxQL supports:

~~~sql
-- Estimate series count in the current database:
SHOW SERIES CARDINALITY;

-- Exact count; can be expensive on large databases:
SHOW SERIES EXACT CARDINALITY;

-- Inspect tags in a suspect measurement:
SHOW TAG KEYS FROM "http_requests";
SHOW TAG VALUES FROM "http_requests" WITH KEY = "route";
SHOW TAG VALUES FROM "http_requests" WITH KEY = "request_id";
~~~

Understand that **SHOW SERIES CARDINALITY** inspects data/index scope per the command's semantics, which does not necessarily equal series with points in the **last 1 hour**. **SHOW SERIES EXACT CARDINALITY** can be slow at very high series counts. Counting field keys does not replace measuring tag-set cardinality.

### 8.2. InfluxDB OSS 2.x — Flux

On OSS 2.x with bucket **env_raw**, use the dedicated function:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "env_raw",
  start: -24h,
  predicate: (r) => r._measurement == "environment",
)
~~~

**influxdb.cardinality()** returns the number of series matching the **time range and predicate**. It is not "newly created series in 24 hours"; an older series still receiving points is also counted. For longer history, adjust start/stop accordingly; large ranges can make the query slow.

Find a tag key with too many values using schema functions:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
  bucket: "env_raw",
  measurement: "environment",
  tag: "reading_id",
  start: -24h,
)
  |> count(column: "_value")
~~~

If **reading_id** is absent from your schema, substitute another suspect tag. To list tag keys first:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
  bucket: "env_raw",
  measurement: "environment",
  start: -24h,
)
~~~

**Counting distinct values of one tag** does not equal counting all tag-set combinations. Record **bucket, measurement, start, and predicate** consistently so day-over-day comparisons use the same scope. Schema queries enumerating distinct values can be expensive at massive counts.

### 8.3. Reading Growth Slope Properly

Suppose today C_tagset = 200,000. If yesterday was 199,000, the situation is completely different from yesterday being 500. Monitor:

- **New tag values/hour or day**, especially request_id, pod_uid, full URLs.
- **Cardinality over fixed windows** (24 hours, 7 days) and index series counts via system tools.
- **Write/query p95/p99 latency, RSS memory, CPU, index/disk I/O**, alongside baseline traffic.
- **Points/second rate**, because one million static series and one million continuously newly created series have very different cost profiles.

Use the right tool for your product. Never extrapolate TSM metrics from a **COUNT(DISTINCT device)** query on InfluxDB 3 Core.

## 9. Remediating Exploded Cardinality

### 9.1. Ordered Investigation

1. **Confirm exact InfluxDB version** and index type (for 1.x, `inmem` vs. `TSI`).
2. **Scope the data**: database/retention policy/bucket, measurement, and time window.
3. **Establish a baseline**: series count, write rate, memory, CPU, query latency, ingest errors.
4. **List tag keys and per-tag cardinality** on rapidly growing measurements.
5. **Inspect raw line protocol and exporter/Telegraf configs** to find which step injects each tag.
6. **Compare application releases** around the cardinality spike to locate new IDs, hashes, paths, or labels.
7. **Fix the serializer or processor at the source** to stop creating redundant series; only then plan historical cleanup.

### 9.2. When Dropping a Tag Corrupts Data

Do not mechanically strip every high-value tag. If 20 pods emit CPU metrics at the exact same timestamp, dropping the **pod** tag across all points while still sending 20 points with identical measurement/tags/time causes points to **collide on identity and overwrite/merge** in TSM—it does not sum CPU.

The right fix depends on the business question: keep per-pod raw data in a short-retention bucket for diagnostics; **intentionally compute workload/service aggregates** for a longer-retention bucket or measurement. For sensors, keep a **stable `device_id`** so simultaneous readings from two devices remain distinct.

### 9.3. Retention and Index Cleanup

Retention bounds data age, yet a source emitting a **unique `request_id` per point** can still generate huge series counts within any retention window. Deleting points or letting data expire **does not guarantee all series metadata/index entries are freed immediately**. Depending on TSM, index, shards, and version, compaction or documented maintenance procedures may be required.

Never wipe entire buckets, hand-edit shard directories, or run generic index rebuild commands without verifying the exact product, backups, permissions, and recovery plan. The mandatory first step is **stopping unintended new tag-set creation**; data/index maintenance is a separate version-specific task.

### 9.4. Post-Fix Verification Metrics

| Check | Expectation |
| --- | --- |
| New tag values/day for the offending attribute | Drops dramatically |
| Recent-window cardinality | No longer scales linearly with request/point count |
| Schema accuracy | Still distinguishes each required sensor, pod, or service |
| Write/query latency and RAM/index I/O | Stabilizes or improves under comparable traffic |
| Dashboards and alerts | Required series remain intact; alert grouping behaves as expected |
| Data retention and legacy data | Clear cutover/backfill plan exists |

## 10. Queries, Downsampling, and Alerting When Tags Are Too Granular

### 10.1. Aggregation Still Needs Proper Grouping

Example Flux OSS 2.x query for mean temperature by site and device:

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c"
  )
  |> group(columns: ["_measurement", "_field", "site", "device"])
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

If raw points accidentally carried **reading_id**, calling **group(columns: ...)** without `reading_id` in the group key aggregates properly by device. However, this query **does not remove the series keys already indexed in the raw bucket**. To retain rollups longer, build a task/job writing to an appropriate bucket/measurement, accounting for window timestamps, retention, and late-arriving samples.

### 10.2. Alert Labels Must Be Stable

If alerting groups by **service,route**, alert states are easy to track. If grouping includes a fresh **request_id** each time, rules can spawn numerous groups and flood notifications. If **device=s-17** suddenly turns into **device=S-17**, a rule tracking the old ID may falsely fire a missing-data alert. Standardizing tags ensures **both accurate data and accurate alerting**, not just resource savings.

### 10.3. Do Not Ignore Rare/Critical Metrics

A rare error code still needs visibility, yet **status_class** (4xx/5xx) is usually better suited as a tag than **full_error_message**. To investigate the full story of individual errors, link metric dashboards to logs/traces via timestamp, service, and correlation IDs; keep granular IDs where they belong instead of making the TSM index pay per request.

## 11. Comparing 1.x/2.x TSM with InfluxDB 3 Core

| Aspect | OSS 1.x | OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Storage | TSM | TSM | Columnar/Parquet engine, no TSM/TSI |
| Data namespace | Database + retention policy | Org + bucket | Database + table |
| Tag indexing | Inmem or TSI per config | Corresponding TSM engine/index | New architecture supporting high tag-value cardinality |
| Query language | InfluxQL | Flux (and compatible InfluxQL) | SQL/InfluxQL, no native Flux |
| Key optimization focus | Monitor C_tagset, index memory/I/O | Avoid unique/dynamic tag values | Watch column count, wide/sparse schemas, primary key, and query priority |
| Schema inspection | SHOW SERIES CARDINALITY | influxdb.cardinality(), schema.measurementTagValues | SQL distinct and workload stats, do not infer TSM index counts |

**InfluxDB 3 Core** is engineered to handle **very large tag-value and series cardinality** compared to TSM. Still, tags remain row metadata/keys; **unbounded columns, long labels, heterogeneous schemas, or scanning huge row counts** still consume resources. 3 Core documentation also notes that **column order on the first write** affects queries: place frequently filtered tags first. This differs from the **alphabetical tag-key sorting** guideline for 1.x/2.x TSM writes.

Example SQL on InfluxDB 3 Core:

~~~sql
SELECT COUNT(DISTINCT device) AS active_devices
FROM environment
WHERE time >= NOW() - INTERVAL '24 hours';
~~~

The result is **distinct active devices in 24 hours**, not total tag-set cardinality. Do not use a single "device count" metric to draw conclusions about index/cardinality on another engine.

## 12. Worked Exercises

**Exercise 1 — Points and series:** 8 sites, 25 sensors per site, each sensor writes 1 point/5 seconds into one measurement, with only stable `site` and `device` tags. What are C_tagset and points/day?

**Answer:** **8 × 25 = 200 tag sets**; **200 × 86,400/5 = 3,456,000 points/day**.

**Exercise 2 — UUID per sample:** Add a unique **uuid** tag to every point in Exercise 1. How many new tag sets per day, assuming all UUIDs are distinct?

**Answer:** Roughly **3,456,000 tag sets/day**, an **17,280×** increase over the 200 stable combinations.

**Exercise 3 — Dependent tags:** 3 regions, each with 100 dedicated devices and no movement. What is total tag sets for region+device? What if every device appears in all three regions within the retention period?

**Answer:** Initially **300**, not 900. If all 300 devices appear in all three regions, historical combinations can reach **900**.

**Exercise 4 — Preserving accurate data:** 20 pods write CPU at the same timestamp, differing only in `pod_uid`. Does dropping `pod_uid` and writing all 20 points produce total workload CPU?

**Answer:** **No.** Points will collide on measurement/tag set/time. You must aggregate intentionally or retain pod identity in raw data.

**Exercise 5 — Reading two cardinality metrics:** Flux on OSS 2.x measures series over 24 hours while InfluxQL `SHOW SERIES CARDINALITY` returns a different number. Can we conclude one query is wrong?

**Answer:** **Not yet.** Time range, predicate, and index/database semantics differ; align their scopes and check version documentation.

**Exercise 6 — Choosing a schema:** A dashboard needs p95 latency per route, while request IDs change constantly. Should you use **route=/orders/{id}** or **path=/orders/98431** as a tag?

**Answer:** Use the **route template** with few stable values; put request ID in a field/log/trace. **latency_ms** is a numeric field.

**Exercise 7 — Migrating to 3 Core:** Can you copy the threshold "TSM has too many tags so it will OOM" directly to 3 Core?

**Answer:** **No.** 3 Core uses a different engine supporting high tag-value cardinality; you still need to control wide/sparse schemas, column counts, query scan sizes, and actual resources.

## 13. Pre-Release Checklist and Official Docs

| Question | Verification Criterion |
| --- | --- |
| Do measurement and tags separate sources cleanly? | Test two sources writing at the same timestamp |
| Does any key generate a new value per event? | Measure new distinct values/hour |
| What is projected 7-day and 30-day cardinality? | Forecast combinations, accounting for dependent tags |
| Do users truly filter/group by the new tag? | List queries/dashboards/alerts requiring it |
| Could schema changes cause point collisions? | Verify with simultaneous-timestamp test data |
| Does Telegraf inject global tags or `host`? | Read metrics back after ingestion |
| Does retention solve the actual problem? | Distinguish point age from index metadata |
| Are you running TSM or InfluxDB 3 Core? | Verify server/endpoint before choosing tools |
| Do you have a performance baseline and backout plan? | Test RAM, index, and p95 before/after |

Official InfluxData references by version:

1. [InfluxDB OSS 2.x: Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
2. [InfluxDB OSS 2.x: Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
3. [InfluxDB OSS 2.x: Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
4. [InfluxDB OSS 1.x: Time Series Index details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/).
5. [InfluxDB OSS 1.x: Glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/).
6. [InfluxDB OSS 1.x: Explore schema](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/).
7. [Flux: influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/).
8. [Flux: schema.measurementTagValues()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurementtagvalues/).
9. [InfluxDB 3 Core: Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
10. [InfluxDB 3 Core: Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
11. [Telegraf: MQTT consumer](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).

> **Operational principle:** With TSM, a useful tag distinguishes **sources or groups queried repeatedly**. Any tag carrying an ID or a new value on every event must be evaluated for **added combinations, creation rate, retention duration, and data separation needs** before reaching production.
