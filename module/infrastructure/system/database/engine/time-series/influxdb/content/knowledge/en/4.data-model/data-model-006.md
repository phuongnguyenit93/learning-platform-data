# Data point identity in InfluxDB 1.x and 2.x

> **Chapter:** Data Model  
> **Version scope:** InfluxDB **1.x** and **2.x OSS / Cloud TSM**, using the TSM storage engine and line protocol. Duplicate-point rules in this lesson **must not be assumed to apply to InfluxDB 3.x**.  
> **Application context:** Server metrics, industrial sensors, operational numbers, and time-stamped events. This provides the foundation for designing tags, fields, and timestamps; collecting with Telegraf; retaining data; and querying reliably.

## 1. What identifies a data point in InfluxDB?

For **InfluxDB 1.x and 2.x**, within a single storage container, **point identity** is determined by the combination:

**Measurement + tag set + timestamp**

Conceptual notation:

```text
PointIdentity = (measurement, canonical_tag_set, timestamp)
```

**Field keys** and **field values** do not participate in this point-identifying tuple. One point can carry **multiple fields**. Two writes with the same measurement, same tag set, and same timestamp are treated as **writing to the same point**: field sets are merged, and any duplicate field key receives the newer write's value in a defined write order.

Minimal example:

```text
sensor,device_id=s01,site=hcm temperature_c=24.0,humidity_pct=60.0 1704067200000000000
sensor,device_id=s01,site=hcm temperature_c=25.5 1704067200000000000
```

After **both sequential writes** succeed, the point at `2024-01-01T00:00:00Z` has:

| Component | Result |
| --- | --- |
| Measurement | `sensor` |
| Tag `device_id` | `s01` |
| Tag `site` | `hcm` |
| Timestamp | `1704067200000000000` ns |
| Field `temperature_c` | **25.5** — new value replaces old value |
| Field `humidity_pct` | **60.0** — preserved because the second write omitted it |

This is a **field-set union**, not automatic creation of two independent historical rows. If the business requirement is "record two separate events," those events need **distinct point identities** or a more suitable event storage model.

### Lesson objectives

You should be able to:

1. Determine independently whether two line protocol lines share the same point identity.
2. Predict the outcome of overwriting a duplicate field, adding a new field, and changing tags or timestamps.
3. Distinguish **point identity**, **series**, **field**, **tag**, and **storage scope**.
4. Explain why changing precision from nanoseconds to seconds can collapse multiple observations together.
5. Design metrics, sensor, and event data to avoid losing information during retries, batched writes, or Telegraf collection.
6. Verify this behavior using InfluxQL in 1.x and Flux in 2.x.

---

## 2. Reading a line protocol entry properly

Common structure:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

The **first space** separates measurement/tags from fields; the next space, if present, separates timestamp from fields. **Commas** join tags or fields within their respective sections.

Example:

```text
machine_metrics,host=web01,region=ap_southeast cpu_pct=83.2,requests=125i,healthy=true,status="busy" 1704067200000000000
```

| Part | Example | Part of point identity? | Notes |
| --- | --- | --- | --- |
| Measurement | `machine_metrics` | **Yes** | Observation group name |
| Tag key/value | `host=web01` | **Yes** | Identifies/groups source |
| Tag key/value | `region=ap_southeast` | **Yes** | Tag values are always strings |
| Field key/value | `cpu_pct=83.2` | **No** | Measured float |
| Field key/value | `requests=125i` | **No** | Integer using `i` suffix |
| Field key/value | `healthy=true` | **No** | Boolean |
| Field key/value | `status="busy"` | **No** | String field requires double quotes |
| Timestamp | `1704067200000000000` | **Yes** | Unix nanoseconds, equal to 2024-01-01T00:00:00Z |

Multiple fields can be placed on the same point: e.g., CPU percentage, request count, and status of the same machine at the same timestamp. Splitting each field into its own write line **does not create separate points** when measurement, tags, and timestamp remain identical.

**Do not mistake numeric-looking entries for tags or vice versa.** `host=web01` is a tag because it sits **before the first space**; `requests=125i` is a field because it sits after the space. Key name alone does not determine role.

### 2.1. Tag set is a set, not an ordered list

These two lines:

```text
cpu,host=web01,region=sg usage_pct=42.0 1704067200000000000
cpu,region=sg,host=web01 usage_pct=43.0 1704067200000000000
```

have the **same measurement, same two tag key/value pairs, and same timestamp**. Tag order does not create a different identity. After both sequential writes succeed, the final `usage_pct` is **43.0**.

In real systems, still normalize **tag key ordering** when emitting line protocol to avoid unnecessary variants and improve compression/write efficiency. However, swapping `host` and `region` cannot be used as a trick to "create a new record."

### 2.2. Differing by even one character in a tag value creates a different identity

```text
cpu,host=web01,region=sg usage_pct=42.0 1704067200000000000
cpu,host=web01,region=vn usage_pct=42.0 1704067200000000000
```

These are **two different points** because `region` differs (`sg` vs. `vn`), even though measurement, host, field, and timestamp are identical. Tag values are case-sensitive, so `site=HCM` and `site=hcm` are distinct values when written literally.

If a device previously sent `site=hcm` and an app starts sending `site=danang`, those become **two point identities**, not a tag update on old points. Changing a tag makes data look like a **new source**.

### 2.3. Field set is not a unique point key

The two lines below are **not two points**:

```text
sensor,device_id=s01 temperature_c=24.0 1704067200000000000
sensor,device_id=s01 humidity_pct=62.0 1704067200000000000
```

They form **one point with two fields** after merging. To store two observations at two times, change the timestamp; to separate two sensors, change the sensor-identifying tag; to record two metrics for the **same** sensor at the **same** time, putting both fields on one point is ideal.

---

## 3. Scope of identity: 1.x and 2.x have different "namespaces"

The measurement + tag set + timestamp tuple only applies **within the storage container holding the point**.

### 3.1. InfluxDB 1.x: Database and retention policy

InfluxDB 1.x typically organizes data as:

```text
database
  └── retention policy
       └── measurement
            └── points
```

Example:

- Database `factory`, retention policy `raw_30d`, measurement `sensor`.
- Database `factory`, retention policy `hourly_1y`, measurement `sensor`.

Two points with identical measurement/tags/timestamp stored in **two different retention policies** do not overwrite each other. Likewise, separate databases are isolated storage namespaces.

To compare within the same namespace, hold **database + retention policy** constant. A v1 HTTP write can specify `db` and `rp`:

```text
POST /write?db=factory&rp=raw_30d&precision=ns
```

Omitting `rp` targets the database's **default retention policy**. Do not expect writes across different RPs to merge into one point.

### 3.2. InfluxDB 2.x: Organization and bucket

InfluxDB 2.x organizes data as:

```text
organization
  └── bucket
       └── measurement
            └── points
```

Inside **one bucket**, two writes with the same measurement + tag set + timestamp trigger field-set merging. Writing the same "visible identity" into **two different buckets** still creates independent datasets. Each bucket also carries its retention policy; expiration is **data lifecycle management**, not a point-keying mechanism.

Example v2 write endpoint:

```text
POST /api/v2/write?org=factory&bucket=sensors_raw&precision=ns
```

**Note:** DBRP mapping for InfluxQL compatibility on 2.x maps a **v1-style database + retention policy** to an **actual bucket**. That mapping neither merges two buckets into one nor alters point-identity rules inside each bucket.

### 3.3. Scope summary table

| Aspect | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Storage namespace to hold constant | Database + retention policy | Organization/bucket |
| Point-identifying key within namespace | Measurement + tag set + timestamp | Measurement + tag set + timestamp |
| Two writes, same key, different field keys | Merge fields | Merge fields |
| Two writes, same key, same field key | New value replaces old value by write order | New value replaces old value by write order |
| Same key in different containers | No cross-DB/RP merging | No cross-bucket merging |
| Typical query language | InfluxQL | Flux; InfluxQL when DBRP mapping is configured |
| Engine | TSM | TSM (OSS/Cloud TSM) |

These conclusions apply to **InfluxDB 1.x/2.x**. InfluxDB 3 Core/Enterprise uses a new engine with **different duplicate-point semantics**; never mechanically carry "last write wins" assumptions over to 3.x.

---

## 4. Point merging rules on duplicate writes: case-by-case clarity

Assume we write **sequentially**, waiting for each write to succeed, into the **same bucket or DB/RP**. All lines below use measurement `environment`, tags `site=hcm,device_id=s01`, and timestamp `1704067200000000000`, unless noted otherwise.

### 4.1. First write: create point

```text
environment,site=hcm,device_id=s01 temperature_c=25.0,humidity_pct=60.0 1704067200000000000
```

Result:

| Field key | Value |
| --- | ---: |
| `temperature_c` | 25.0 |
| `humidity_pct` | 60.0 |

### 4.2. Write same point and same field key: field overwrite

```text
environment,device_id=s01,site=hcm temperature_c=26.0 1704067200000000000
```

Swapping tag order does not change identity. `temperature_c` updates to **26.0**; `humidity_pct` **remains 60.0**.

Crucially, the second write **does not delete** `humidity_pct` just because the new line omits it. Removing data or deleting a field from a point requires proper deletion/retention workflows, not "rewriting the point with fewer fields" as a full-row replacement.

### 4.3. Write same point with a new field key: union

```text
environment,site=hcm,device_id=s01 battery_pct=90i 1704067200000000000
```

Combined result:

| Field key | Value | Source |
| --- | ---: | --- |
| `temperature_c` | 26.0 | 2nd write |
| `humidity_pct` | 60.0 | 1st write |
| `battery_pct` | 90 | 3rd write |

Three writes map to **one point identity** with **three fields**. Content-wise, this is equivalent to writing from the start:

```text
environment,device_id=s01,site=hcm temperature_c=26.0,humidity_pct=60.0,battery_pct=90i 1704067200000000000
```

### 4.4. Same measurement and timestamp, different tag: different point

```text
environment,device_id=s02,site=hcm temperature_c=31.0 1704067200000000000
```

This is a **second point** because `device_id=s02` differs from `s01`. It does not overwrite `s01`'s temperature. Differing in even one tag makes a different tag set.

### 4.5. Same measurement and tags, different timestamp: different point

```text
environment,device_id=s01,site=hcm temperature_c=27.0 1704067201000000000
```

This timestamp is **2024-01-01T00:00:01Z**, exactly 1 second after the first point. Even with identical measurement and tags, this is a **new point**. InfluxDB stores both distinct temperatures at their respective timestamps.

### 4.6. Everything identical except measurement: different point

```text
ambient,device_id=s01,site=hcm temperature_c=26.0 1704067200000000000
```

`ambient` and `environment` are two distinct measurements. They never merge points even with matching tags, fields, and timestamps.

### 4.7. Quick decision table

| Two writes compared | Same point identity? | What happens |
| --- | --- | --- |
| Identical measurement, tags, timestamp; overlapping field key | **Yes** | Overlapping field takes the newer write's value; other fields remain |
| Identical measurement, tags, timestamp; disjoint field keys | **Yes** | Field sets are merged (union) |
| Tags only reordered | **Yes** | No new point created |
| One tag value differs | **No** | Distinct point |
| A tag key added/removed | **No** | Distinct point |
| Different measurement | **No** | Distinct point |
| Timestamp differs by even 1 ns | **No** | Distinct point |
| Different DB/RP (1.x) or different bucket (2.x) | **Different scope** | Stored independently |
| Only field value differs | **Yes** | Overwrites matching field |

**Practical limitation:** When multiple clients write **concurrently** to the same identity, do not rely on "whichever packet hits the network last wins" as an ordered transactional mechanism. The overwrite examples above assume the **prior write completed** before the next write began. InfluxDB 1.x/2.x is a TSDB optimized for time-series ingestion, not a version manager or transactional lock manager for resolving concurrent business update conflicts.

---

## 5. How does point identity differ from series and cardinality?

This is one of the easiest areas to confuse.

### 5.1. Point: observation at one instant

Example:

```text
cpu,host=web01,cpu=cpu-total usage_user=12.4,usage_system=7.1 1704067200000000000
cpu,host=web01,cpu=cpu-total usage_user=14.2,usage_system=8.0 1704067210000000000
```

There are **two points**, 10 seconds apart, sharing measurement and tags with different timestamps. Each point carries two fields.

### 5.2. Series: stream of one quantity over time

Analytically, `usage_user` of `cpu` for `host=web01,cpu=cpu-total` is **one value stream over time**; `usage_system` is another field stream. Across various InfluxDB 1.x/2.x docs, a series is described as **measurement + tag set + field key**, whereas **point identity only needs measurement + tag set + timestamp**. These are two concepts at different levels:

```text
Point identity:
  cpu + {host=web01, cpu=cpu-total} + 2024-01-01T00:00:00Z

Field streams observed over time:
  cpu + {host=web01, cpu=cpu-total} + usage_user
  cpu + {host=web01, cpu=cpu-total} + usage_system
```

Never conclude that "adding another field creates another point at the same timestamp." **Field key** can participate in distinguishing field-value streams, yet is **not** part of the **point** identity key on duplicate writes.

### 5.3. What is high series cardinality?

**Cardinality** relates to the number of distinct series-identifying combinations. In TSM 1.x/2.x, tags with many distinct values—especially tags **identifying individual requests/events**—rapidly expand the number of tracked series.

Compare two API metrics designs:

**Design A — request ID as a tag:**

```text
http_requests,service=checkout,request_id=86a1 latency_ms=17.5 1704067200000000000
http_requests,service=checkout,request_id=86a2 latency_ms=21.3 1704067200000000000
http_requests,service=checkout,request_id=86a3 latency_ms=18.8 1704067200000000000
```

Each `request_id` is a different tag value. Millions of requests generate vast numbers of series identities, consuming index and memory in InfluxDB 1.x/2.x.

**Design B — aggregated metrics on stable dimensions:**

```text
http_metrics,service=checkout,route=/orders,method=POST request_count=125i,latency_p95_ms=68.0 1704067200000000000
```

Here tags capture stable query dimensions (`service`, `route`, `method`), while request count and p95 are fields. A separate log or event store can retain individual request IDs for deep investigation.

**Trade-off:** Turning `request_id` into a **string field** relieves tag-driven cardinality pressure, but does not make "find arbitrary request ID" queries fast; field filtering in TSM is not tag-indexed. If lookup by ID is a core requirement, consider a log/event store or dedicated index.

---

## 6. Precision and timestamps can accidentally collapse two observations into one

Timestamp is **part of point identity**. Losing timestamp precision can make distinct observations share one point identity even when source and measurement are accurate.

### 6.1. Two measurements 200 ms apart

Device readings:

| Actual time | Temperature |
| --- | ---: |
| 2024-01-01T00:00:00.100Z | 25.0°C |
| 2024-01-01T00:00:00.300Z | 29.0°C |

When written properly in **nanoseconds**:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200100000000
sensor,device_id=s01 temperature_c=29.0 1704067200300000000
```

Two distinct timestamps → **two points**.

If a gateway **truncates both to seconds** and sends `1704067200` with `precision=s`:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200
sensor,device_id=s01 temperature_c=29.0 1704067200
```

Both lines have identical measurement + tags + **normalized** timestamp → same point. Written sequentially, 29.0°C replaces 25.0°C. Peak and per-sample granularity are lost.

**Solution:** Choose precision matching true device rate and preserve device observation timestamps; never truncate to seconds just because a dashboard displays 1-minute buckets. If two genuinely distinct events collide at maximum precision, design a distinguishing identifier or event-storage path while evaluating cardinality.

### 6.2. Unit mismatch errors on HTTP writes

V1 endpoint:

```text
/write?db=factory&precision=s
```

V2 endpoint:

```text
/api/v2/write?org=factory&bucket=sensors_raw&precision=s
```

`precision=s` tells the server that payload timestamps are **seconds**. Likewise, `precision=ms` specifies milliseconds, `precision=us` microseconds, and `precision=ns` nanoseconds per the endpoint spec.

Sending `1704067200` while omitting `precision` on endpoints defaulting to **nanoseconds** causes the server to interpret the timestamp near Unix epoch (year 1970), not 2024-01-01. That is **not a duplicate point identity problem**, yet looks similar when "recent" queries return empty.

Conversely, sending `1704067200000000000` nanoseconds while declaring `precision=s` places the timestamp far in the future beyond supported bounds and gets rejected. **Never guess timestamp units from digit count in pipeline code**; specify units explicitly from source to API.

### 6.3. Is omitting the timestamp okay?

InfluxDB assigns **server receive time** if a write line omits a timestamp. That is convenient for live metrics or demos, yet for IoT devices experiencing network outages and backfills, **server receive time ≠ observation time**.

Risks include:

- Late-arriving data gets stamped at the present time, skewing charts and alerts.
- Two metrics sent in separate requests/batches receive different timestamps, failing to align in one point when they belong to the same sample cycle.
- Multiple sub-second events from one device collide if the collector resolves timestamps only to seconds.
- Clock skew between collector and sensor causes "future" data, out-of-order series, or missing samples in query windows.

Good design mandates **timestamp source**, **precision**, **UTC**, NTP synchronization, and replay handling rules.

---

## 7. Consequences for Telegraf and metrics pipelines

Telegraf collects CPU, RAM, disk, sensor, or message-broker data on an `interval` and writes to InfluxDB via an output plugin.

| System | Common output plugin | Target |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | `database`, optional retention policy |
| InfluxDB 2.x OSS/Cloud (TSM) | `[[outputs.influxdb_v2]]` | `organization` and `bucket` |

Example **Telegraf → InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "YOUR_WRITE_TOKEN"
  organization = "factory"
  bucket = "metrics_raw"
```

Assume `inputs.cpu` emits measurement `cpu` with tag `host` and `cpu=cpu-total`, carrying fields `usage_user`, `usage_system`, `usage_idle`. At each timestamp it produces **one point with multiple fields**. If another agent or gateway simultaneously writes the same measurement, tags, and timestamp with different field values, **overwrites** occur.

### 7.1. Avoiding unintended collisions

- **Clear source identification:** keep `host`, `device_id`, or `sensor_id` consistent. Two separate devices lacking an identifying tag collide whenever they share measurement and timestamp.
- **Never vary tags arbitrarily:** `host=server-1` and `host=SERVER-1` create two identities, splitting group-by-host charts.
- **Single authority for timestamps:** if both gateway and agent rewrite timestamps, distinguishing retries from new points becomes hard.
- **Beware duplicate agents on the same source:** running two identical agents does not double point counts; it either overwrites fields or generates slightly offset timestamps depending on flush timing.
- **Consistent batches/retries:** retrying identical point identity and field values avoids spawning duplicates, yet merging does not prove end-to-end *exactly-once* semantics. Track original point counts alongside retry/failure metrics operationally.
- **Never use a field as an identity key:** to separate `sensor_id`, place it in the **tag set** (within controlled cardinality) rather than only a string field.

### 7.2. Designing for safe retries

Suppose a gateway polls every 10 seconds, experiences a 5-minute outage, and replays buffered points. To retry a record without creating a duplicate measurement:

1. Preserve **measurement**, **tag set**, and **observation timestamp captured at the sensor**.
2. Keep field types and values identical when retrying already-emitted data.
3. Use batching with bounded retry policies and monitor write errors.
4. When intentionally **correcting** an old point, write deliberately to the same identity with the corrected field key and await write acknowledgment; keep an external audit log if you must prove who/when changed it.
5. If you must retain **full revision history**, do not expect point union/overwrite to preserve revisions. Use a dedicated event log or versioned model.

Adding a new field such as `sensor_status` at an existing timestamp merges cleanly with existing fields in InfluxDB 1.x/2.x. While convenient for multi-metric cycles, this can also mask collector bugs that omit fields because old values are never cleared.

---

## 8. Querying results in InfluxDB 1.x and 2.x

The examples below share measurement `environment` and timestamp `1704067200000000000` (2024-01-01 UTC). Because these timestamps are **historical**, your test environment needs sufficient retention (or substitute current timestamps matching retention). Assume writes go to a DB/RP or bucket without prior conflicting points.

### 8.1. Writing three simulated lines sequentially

```text
environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000
environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000
environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000
```

After sequential writes, you have **one point** for `s01` at that instant with three fields: `temperature_c=26.0`, `humidity_pct=60.0`, and `battery_pct=90i`.

**Write via InfluxDB 1.x v1 API** (assuming database `factory` exists and local server has no auth):

```bash
curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000'
```

If multiple retention policies exist, specify `rp`; this example uses the **default RP**. On authenticated servers, pass appropriate credentials.

**Write via InfluxDB 2.x OSS v2 API** (assuming organization `factory`, bucket `sensors_raw` exist with write access):

```bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000'
```

In real deployments, load `YOUR_WRITE_TOKEN` securely from a secret store or environment variable; never commit tokens. Commands are split into three sequential HTTP requests so **overwrite order is observable** rather than racing across concurrent workers.

### 8.2. InfluxQL on InfluxDB 1.x

Run against DB `factory` with default RP:

```sql
SELECT *
FROM "environment"
WHERE "device_id" = 's01'
  AND "site" = 'hcm'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T00:00:01Z';
```

Logically, the expected result is **one row** at `2024-01-01T00:00:00Z` with `temperature_c=26.0`, `humidity_pct=60.0`, `battery_pct=90`. Tag columns `device_id` and `site` appear depending on the UI/query client. Tag keys can be inspected with InfluxQL metadata queries, and tag order does not affect identity.

**Device-filtered query:**

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T00:00:01Z';
```

Points at other timestamps or tag sets are not "duplicates" simply for sharing measurement `environment`. Always verify time range, DB, and RP.

### 8.3. Flux on InfluxDB 2.x: why do multiple rows share the same timestamp?

Flux normally represents each **field** as its own row with `_time`, `_measurement`, `_field`, and `_value` columns. Thus after writing **one point with three fields**, a Flux query can return **three rows**, even split across different **tables** by group key.

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:01Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r.site == "hcm"
  )
  |> keep(columns: [
    "_time", "_measurement", "_field", "_value",
    "device_id", "site"
  ])
```

Interpreting the result (ignoring auxiliary columns):

| `_time` | `device_id` | `_field` | `_value` |
| --- | --- | --- | ---: |
| 2024-01-01T00:00:00Z | s01 | `temperature_c` | 26.0 |
| 2024-01-01T00:00:00Z | s01 | `humidity_pct` | 60.0 |
| 2024-01-01T00:00:00Z | s01 | `battery_pct` | 90 |

**Three rows in Flux output do not mean three distinct points.** To view fields as columns on the same row, use `pivot`:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:01Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r.site == "hcm"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: [
    "_time", "device_id", "site",
    "temperature_c", "humidity_pct", "battery_pct"
  ])
```

This produces one row with three value columns, provided the query preserves the right group key and matching measurement/tag set. `pivot` only **reshapes query presentation**; it does not alter or merge data stored on disk.

### 8.4. Counting results requires answering "counting what?"

In a system with 1,000 sensors and multiple fields:

- **Distinct point identities:** number of measurement + tags + timestamp combinations inside the scoped namespace.
- **Rows in Flux output:** can exceed point count because one point has multiple fields.
- **Valid field values:** depends on selected fields, missing/nulls, time range, and pipeline transforms.
- **Business events:** need not equal point count, since two events might collide on identity or one event might carry multiple fields.

When configuring an alert like "at least 20 samples in 5 minutes," specify **which field**, **which sensor**, and **which window**. Counting all Flux rows without filtering `_field` can accidentally multiply sample counts by the number of fields.

---

## 9. Real-world design bugs involving point identity

### 9.1. Missing sensor-identifying tag

Devices A and B both send:

```text
temperature,site=hcm value=24.0 1704067200000000000
temperature,site=hcm value=29.0 1704067200000000000
```

In the same bucket/DB-RP when written sequentially, both share the same point identity; **value=29.0** overwrites **24.0**. The system loses the distinction between the two devices.

**Schema fix:**

```text
temperature,site=hcm,sensor_id=A value=24.0 1704067200000000000
temperature,site=hcm,sensor_id=B value=29.0 1704067200000000000
```

Now these are **two points** because the tag set differs.

### 9.2. Using a field to distinguish sources

```text
temperature,site=hcm sensor_id="A",value=24.0 1704067200000000000
temperature,site=hcm sensor_id="B",value=29.0 1704067200000000000
```

`sensor_id` is a **field**, not part of point identity. Both lines still resolve to the **same point**. The final `sensor_id` is `"B"` and `value` is 29.0; A's reading is lost. This is why source-distinguishing keys belong in the **tag set** when cardinality and query patterns permit.

### 9.3. Renaming a host without accounting for history

```text
cpu,host=web01 usage_idle=92.0 1704067200000000000
cpu,host=web-01 usage_idle=91.0 1704067200000000000
```

Two distinct tag values yield **two points**. Group-by-host charts display two hosts; changing a tag is not an in-place historical series rename. When standardizing tags, prepare an identity mapping table or backfill plan for long-term reporting consistency.

### 9.4. Recording multiple events in the same second

An application emits three events at 12:00:00.101, 12:00:00.256, and 12:00:00.913, yet truncates all three to `12:00:00` with identical measurement/tags/field `event_count=1i`. Three writes **do not produce** a counter of 3; sharing the same point identity, `1i` repeatedly overwrites itself, ending at **1**.

If the goal is **counting events**, choose between two approaches:

- Aggregate in the application/collector to emit `events_per_second=3i` for a defined window with clear retry summation policies.
- Preserve each event with high-precision timestamps and/or store in an event log; assess cardinality if using an event ID tag.

**Never treat union/overwrite as addition.** InfluxDB does not increment `event_count` when you write `event_count=1i` to the same key.

### 9.5. Field type mismatch during correction writes

Example:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200000000000
sensor,device_id=s01 temperature_c="hot" 1704067200000000000
```

First `temperature_c` is float, then string. In InfluxDB 1.x/2.x TSM, a field key must generally maintain the **same data type within a shard**; the second write can be rejected with a *field type conflict* error. When correcting a field value, keep types consistent; never write `"n/a"` in place of numbers—add a status field or standardized convention for missing readings instead.

### 9.6. Confusing retries with addition or transactional updates

Scenario: a gateway sends a point, times out without knowing whether the server persisted it, and retries. Retrying **identical measurement, tags, timestamp, and fields** avoids creating duplicate points in TSM, yet is insufficient to promise *exactly-once* semantics across the whole pipeline. Upstream systems may duplicate batches, reorder writes, or emit altered field values. Operational monitoring and **application-level idempotency semantics** are still required.

---

## 10. Thought exercise: determine identity and outcome yourself

Assume all lines below are written **sequentially** into the same InfluxDB 2.x bucket `lab`; timestamps are nanoseconds:

```text
# A
iot,device_id=s01,site=hcm t=20.0 1704067200000000000

# B
iot,site=hcm,device_id=s01 h=65.0 1704067200000000000

# C
iot,device_id=s01,site=hcm t=21.0 1704067200000000000

# D
iot,device_id=s01,site=hn t=18.0 1704067200000000000

# E
iot,device_id=s01,site=hcm t=22.0 1704067201000000000

# F
iot,device_id=s02,site=hcm t=23.0 1704067200000000000

# G
iot,device_id=s02,site=hcm battery=80i 1704067200000000000
```

**Note:** Lines starting with `# A`, `# B` are explanatory labels in this lesson, **not line protocol payload to send to InfluxDB**; when testing, send only lines starting with `iot,`.

### 10.1. Questions

1. After A, B, and C, how many points exist and with what fields?
2. Does D replace A's data?
3. Does E create a new point?
4. Do F and G belong to the same point or two points?
5. Across A–G, how many distinct point identities are created?
6. If `device_id` is moved to a field, how does the outcome change?
7. If all timestamps are truncated to **seconds**, does E still differ from A?

### 10.2. Solutions with explanations

| Line | Identity | Outcome |
| --- | --- | --- |
| A | `iot + {s01,hcm} + T0` | Creates point P1: `t=20.0` |
| B | Same as A, reordered tags | P1 gains `h=65.0` |
| C | Same as A | P1 updates `t=21.0`; keeps `h=65.0` |
| D | `iot + {s01,hn} + T0` | Creates P2 because `site` tag differs |
| E | `iot + {s01,hcm} + T1` | Creates P3 because timestamp differs (T1 = T0 + 1 second) |
| F | `iot + {s02,hcm} + T0` | Creates P4 because `device_id` tag differs |
| G | Same as F | P4 gains `battery=80i` |

Total: **four points** (P1, P2, P3, P4). P1 holds `t=21.0` and `h=65.0`; P4 holds `t=23.0` and `battery=80i`.

If `device_id` moves from **tag** to **field**, A and F (assuming identical measurement, remaining tags, and timestamp) merge into one point; readings from two devices collide. Truncating timestamps to **seconds**—does E land on the same second as A/B/C? Here **no**: E is exactly **one second** after A, so it remains distinct. To demonstrate *truncation collision*, change E to T0 + 200 ms; truncating to seconds then collides E with P1. Distinguishing these prevents jumping to the false claim that "lowering precision always merges nearby points."

---

## 11. Pre-production design checklist

For each measurement serving metrics/sensors/events, document these decisions:

| Question | Illustrative decision | Why it matters |
| --- | --- | --- |
| What does the measurement represent? | `sensor_reading` | Prevents mixing unrelated observations |
| Which tags identify sources? | `sensor_id`, `site` | Prevents collisions across devices |
| Which tags have high value counts? | `request_id`, `event_uuid` | Guards against series cardinality on TSM 1.x/2.x |
| What do fields measure and what types? | `temp_c` float, `battery_pct` integer | Enables math and avoids field type conflicts |
| Where does the timestamp come from? | Sensor clock, UTC | Preserves observation time on backfills |
| What precision suffices? | Milliseconds or nanoseconds as needed | Prevents merging sub-second observations |
| What storage container is fixed? | 1.x DB/RP; 2.x org/bucket | Establishes point-identity scope |
| Do retries alter field content? | Retries keep measurement/tags/time/fields identical | Minimizes unintended overwrites |
| Must edit history be preserved? | If yes, store revisions/events separately | Point overwrite is not an audit log |
| What does the query count? | Points, field samples, or business events? | Prevents miscounting Flux rows |
| How long is data retained? | 30 days raw, longer aggregates | Retention does not define point identity |
| Which field drives alerts? | `temp_c`, at least N samples/5 min | Prevents undercounting or multiplying across fields |

**When data appears to "vanish," check in order:** right database/RP or bucket → were measurement/tags altered → wrong timestamp precision/timezone → multiple sources sharing point identity → rejected field type conflict → expired by retention → Flux splitting one point into multiple `_field` rows.

### Key takeaway

For **InfluxDB 1.x and 2.x**, *point identity* is **measurement + tag set + timestamp within the same storage namespace**. Fields belonging to the same point **merge**, and matching field keys are **overwritten** by newer values. Tag order does not create a new identity; differing tags or timestamps do. Metrics, sensor, and event pipelines are accurate only when **source identity**, **observation time**, **field types**, and **retry behavior** are modeled deliberately.

## Official references

The pages below apply to **InfluxDB 1.x/2.x**; always select documentation matching your exact deployed version before practicing.

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — point identity, duplicate points, field-set union, data types.
2. [InfluxDB 1.x — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — point, measurement, tag set, field set, series, retention policy.
3. [InfluxDB 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — querying measurements, tags, and time.
4. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — measurement, tags, fields, timestamp, and duplicate point handling.
5. [InfluxDB 2.x — Design your schema](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — tags/fields, high cardinality, and schema selection.
6. [InfluxDB 2.x — Write data](https://docs.influxdata.com/influxdb/v2/write-data/) — write API, buckets, and timestamp precision.
7. [InfluxDB 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — `range`, `filter`, `_field`, `_value`.
8. [Flux — pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — reshaping multi-row field-value streams into columns.
9. [InfluxDB 2.x — Buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — retention and bucket scope.
