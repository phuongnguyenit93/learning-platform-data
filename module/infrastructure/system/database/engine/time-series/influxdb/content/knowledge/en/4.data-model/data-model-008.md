# Duplicate-key points: field merging, overwrites, and version differences

> **Chapter:** Data Model  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data in InfluxDB for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and query languages; using Telegraf, retention, alerting, and operational optimization.

## 1. Problem: does sending twice create two points?

Suppose a temperature sensor sends a sample at 00:00:00. One minute later, a service supplements humidity for that exact timestamp while the source adjusts the original temperature value. In an auto-incrementing row store, you might picture two separate records. **InfluxDB does not operate that way for duplicate-key points.**

A point in line protocol carries four groups of information:

| Component | Example | Role |
| --- | --- | --- |
| Measurement (1.x/2.x), table (3.x) | `environment` | Measurement group name |
| Tag set | `site=hn,device=s1` | Context, usually for filtering and grouping by source |
| Field set | `temperature_c=23.5,humidity_pct=60i` | Measured values and their types |
| Timestamp | `1735689600000000000` | Observation time (2025-01-01T00:00:00Z in nanoseconds) |

**The point-identifying key within the same storage container** consists of **measurement/table + entire tag set + timestamp**. **Field keys and field values do not participate in deciding whether two points share the same key.** Two writes with different fields still collide on the same point when the three identifying components match exactly. Whether a field can be overwritten and which field value is kept are **version-dependent behaviors**.

For example, consider three sequential line protocol writes in order:

```text
# A: initial write
environment,site=hn,device=s1 temperature_c=23.5,humidity_pct=60i 1735689600000000000

# B: supplementary write and temperature update, same key
environment,site=hn,device=s1 temperature_c=25.0,battery_pct=91i 1735689600000000000

# C: sensor measures at a new timestamp, different key
environment,site=hn,device=s1 temperature_c=25.6,humidity_pct=59i 1735689660000000000
```

Lines starting with `# ...` are illustrative comments only. When testing via write APIs, send only data lines and strip comments so you do not rely on client comment handling. The two timestamps correspond to **00:00** and **00:01 UTC on 2025-01-01**. Since these are simulated historical timestamps, ensure retention covers them or substitute current timestamps when testing live.

**A and B collide on key; C has a different key because the timestamp changed.** In InfluxDB 1.x/2.x OSS using TSM, the observed point at 00:00 after A then B is **one point** with three fields:

```text
environment,site=hn,device=s1 temperature_c=25.0,humidity_pct=60i,battery_pct=91i 1735689600000000000
```

B's `temperature_c` **overwrites** 23.5 with 25.0; `humidity_pct` from A only is preserved; `battery_pct` from B is added. **For InfluxDB 3 Core, however, you cannot assert that temperature is deterministically 25.0**, because value selection across duplicate-key writes is not guaranteed by arrival order. This difference is the focus of this lesson. <sup>[1], [2], [3]</sup>

## 2. Identifying the exact key: what does "duplicate" mean?

Conceptual model:

```text
identity(point) = (
  storage namespace,
  measurement / table,
  set {tag_key = tag_value},
  timestamp
)

fields(point) = {field_key -> typed_field_value}
```

Including **storage namespace** emphasizes that two independent databases or buckets do not collide with each other; *inside* a namespace, the three components identifying a point are measurement/table, tag set, and timestamp. Never treat the full field set as part of the point key.

Commonly confused cases:

| First write | Second write | Same key? | Why? |
| --- | --- | :---: | --- |
| `environment,site=hn,device=s1` @ 00:00 | Same tags and timestamp, only `temperature_c` changed | **Yes** | Fields do not create a new point |
| `environment,site=hn,device=s1` @ 00:00 | `environment,device=s1,site=hn` @ 00:00 | **Yes** | Tag declaration order does not alter the key–value set |
| `environment,site=hn,device=s1` @ 00:00 | `environment,site=hn,device=s2` @ 00:00 | No | Tag value differs |
| `environment,site=hn,device=s1` @ 00:00 | `environment,site=hn,device=s1,source=gateway` @ 00:00 | No | Adding a tag changes the tag set |
| `environment` with same tags @ 00:00 | `device_state` with same tags @ 00:00 | No | Measurement/table differs |
| `environment` same tags @ 00:00:00.000 | `environment` same tags @ 00:00:00.001 | No | Timestamp differs (1 ms) |
| Same measurement/tags/time in bucket `building_a` | In bucket `building_b` | Do not interact | Two independent storage scopes |

The tag set is order-independent, yet you should **sort tag keys consistently** to reduce parse/index overhead and improve readability. Tag strings are **case-sensitive**: `site=hn` and `site=HN` are distinct values. Never assume `room=A` and `room=a` refer to the same room.

### Timestamps must be interpreted with the right precision

InfluxDB stores timestamps representing instants in time, not the precision the sender *intended*. For example:

```text
1735689600          (if precision = s)  = 2025-01-01T00:00:00Z
1735689600000       (if precision = ms) = 2025-01-01T00:00:00Z
1735689600000000000 (if precision = ns) = 2025-01-01T00:00:00Z
```

If two processes send seconds and nanoseconds **with matching declared precision**, all three represent the same instant and can collide on point identity. Conversely, if an API configured for nanoseconds receives a seconds-scale integer, data lands at the wrong timestamp or is rejected; that is a precision bug, not a way to avoid key collisions.

**By API:** InfluxDB 3 v1/v2 compatibility endpoints accept explicit precisions (`s`, `ms`, `ns`, and supported formats); the native write endpoint `/api/v3/write_lp` can infer precision by digit magnitude by default, though passing precision explicitly is best when sources have fixed units. Writing the same point via v1/v2 compatibility endpoints and native v3 still follows **InfluxDB 3 storage semantics**, providing no TSM-style overwrite guarantee. <sup>[3], [4]</sup>

## 3. TSM 1.x/2.x: field-set union and "newer field wins"

In InfluxDB 1.x OSS and InfluxDB 2.x OSS using **TSM (Time-Structured Merge Tree)**, InfluxData docs describe the logical duplicate-key algorithm as:

1. Locate any existing point with the same measurement, tag set, and timestamp.
2. Merge the old field set and the new field set (union).
3. If a field key appears on both sides, the value from the **newer point** replaces the corresponding value on the old point.
4. If an old field is **absent** in the new write, it is **not deleted** simply for being omitted.

Visualize the transformation on sample data:

```text
F_A = {temperature_c: 23.5, humidity_pct: 60}
F_B = {temperature_c: 25.0, battery_pct: 91}

F_A union (B wins on matching field keys)
    = {temperature_c: 25.0, humidity_pct: 60, battery_pct: 91}
```

This is **selective field updating** within the same point; do not confuse it with record deletion, full-row replacement like relational `UPDATE ... SET ...`, or storing two temperature revisions for history lookup. After merging, standard queries return one `temperature_c` value at 00:00 for that tag pair. <sup>[1], [2]</sup>

| Field | Point A | Point B | Final result in TSM 1.x/2.x |
| --- | ---: | ---: | ---: |
| `temperature_c` | 23.5 | 25.0 | **25.0** (B wins on duplicate field key) |
| `humidity_pct` | 60i | Omitted | **60i** (value kept from A) |
| `battery_pct` | Omitted | 91i | **91i** (new field added) |

### 3.1. Three misconceptions to eliminate

**"Omitting a field sets that field to NULL."** False. Leaving a field out of a subsequent write does not delete the old field. A value of **0** also differs from an omitted field; never use 0 as a generic delete operation.

**"Sending a field with the same name creates an independent series."** False when measurement/tags/time match. `temperature_c=23.5` and `temperature_c=25.0` on the same key contend over **one field**, not two distinct time-series points.

**"Overwrites always succeed even when changing types."** False. TSM enforces field types per shard; if a field was previously float and a later write sends string or incompatible integer, the write can be rejected with a type conflict error instead of updating normally. InfluxDB 3 enforces column/schema types. Always keep data types and units consistent. For example, `temperature_c=25.0` is float, while `temperature_c=25i` is integer; do not alternate formats on the same field.

### 3.2. Should multiple fields at the same timestamp be split across requests?

InfluxDB accepts a point with **multiple fields** on a single line:

```text
environment,site=hn,device=s1 temperature_c=25.0,humidity_pct=60i,battery_pct=91i 1735689600000000000
```

When values stem from a single observation, **writing one complete point** is clearer and causes less contention than splitting into multiple requests and relying on merges. If each field was measured at a genuinely different time, consider using separate observation timestamps per reading rather than forcing distinct-time measurements onto one timestamp to auto-merge.

On TSM, re-sending an identical point during a retry yields the same final value for that key, yet **retry safety depends on payload constancy**. If a retry regenerates altered values or another process writes concurrently to the same key, you trigger an overwrite that can mask an observation needing historical retention. Collector "at-least-once delivery" does not automatically equal business-level "exactly-once events."

## 4. InfluxDB 3 Core: merging still happens, but overwrites are non-deterministic

**InfluxDB 3 Core** uses tables, tag columns, field columns, and time; line protocol still identifies points by **table + tag set + timestamp**. Official documentation states that fields from duplicate-key writes merge into one point, **yet does not guarantee which value wins when field names collide**.

On dataset A and B from section 1:

| Component of the 00:00 point | Guaranteed in InfluxDB 3 Core? |
| --- | --- |
| Tags stay `site=hn,device=s1`, timestamp 00:00 | **Yes** — this is the same identity |
| `humidity_pct` written only in A | **Yes** — A's unique field joins the merge |
| `battery_pct` written only in B | **Yes** — B's unique field joins the merge |
| `temperature_c` collides with A=23.5 and B=25.0 | **Cannot guarantee 25.0 wins**; either value may be observed |
| Waiting a few seconds before writing B guarantees B wins | **No** — waiting creates no overwrite ordering guarantee |

The issue is not merely "a stale value might appear briefly before flush." InfluxDB 3 Core uses write buffers, snapshots, Parquet files, and compaction; **both query results and persisted Parquet files can depend on internal processing order**. Hence a query might read 23.5 or 25.0 depending on processing state, and post-compaction state need not favor the later arrival. Never build business correctness on a "last write wins" assumption in InfluxDB 3 Core. <sup>[3]</sup>

### Overwrite "workarounds" that do not work

```text
# Wrong when trying to keep the latest state via overwrites on InfluxDB 3:
device_state,device=s1 status="active",revision=1i 1735689600000000000
device_state,device=s1 status="inactive",revision=2i 1735689600000000000
```

**`revision` is a field**, so adding it creates no new identity. Both `status` and `revision` contend on the same key; you cannot infer that `"inactive"` wins just because `revision` is higher. Throttling writes, splitting into two POST requests, targeting the same node, or sleeping between writes **creates no ordering guarantee** in InfluxDB 3 Core.

Even if a single SQL test happens to return the expected value, that is only one **observed run**, not proof of deterministic behavior across all ingests and compactions. Other variants in the InfluxDB 3 family (Cloud Dedicated, Clustered, Enterprise) have their own documentation and operational constraints; verify your exact variant's docs rather than extrapolating from TSM.

## 5. Comparing versions and query languages

| Property | InfluxDB 1.x OSS (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Storage container | `database` + retention policy | `organization` + `bucket` | `database` |
| Point group name | Measurement | Measurement | Table |
| Point identity | Measurement + tags + time | Measurement + tags + time | Table + tags + time |
| Duplicate-key field sets | **Union** | **Union** | **Union** |
| Overlapping field key, different value | **Newer write's value wins** | **Newer write's value wins** | **No guarantee which value wins** |
| Illustrative query language | InfluxQL | Flux | SQL (or InfluxQL) |
| Primary design target | Time-stamped metrics and measurements | Time-stamped metrics and measurements | Time-stamped metrics, events, analytics; avoid overwrites |

To verify behavior, write sample data A, B, and C into **separate environments per version**. The queries below inspect **2025-01-01T00:00:00Z** with tags `site=hn` and `device=s1`. On 1.x/2.x you can verify deterministic merge outcomes. On 3 Core, **do not** assert `temperature_c=25.0` as a pass criterion; check merged fields and log whichever value was retained.

### 5.1. InfluxDB 1.x: InfluxQL

Assume database `building` and an appropriate retention policy are selected:

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE time = '2025-01-01T00:00:00Z'
  AND "site" = 'hn'
  AND "device" = 's1'
```

Expected result after A and B: one row at `2025-01-01T00:00:00Z` with `temperature_c=25.0`, `humidity_pct=60`, `battery_pct=91`. InfluxQL displays tags as series-distinguishing values; this is not a relational `INSERT`.

### 5.2. InfluxDB 2.x OSS: Flux

Assume bucket `building` exists:

```flux
from(bucket: "building")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:00:01Z)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.device == "s1")
  |> filter(fn: (r) => r._field == "temperature_c"
                    or r._field == "humidity_pct"
                    or r._field == "battery_pct")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> keep(columns: ["_time", "site", "device", "temperature_c", "humidity_pct", "battery_pct"])
```

Flux typically returns rows keyed by `_field` and `_value`. Here `pivot()` presents one point as a multi-column row. Expected values remain 25.0, 60, and 91 at that timestamp. The `stop` bound of `range()` is **exclusive**; `[00:00:00,00:00:01)` captures 00:00 without scanning the entire bucket.

### 5.3. InfluxDB 3 Core: SQL

Assume database `building` has table `environment`:

```sql
SELECT time, site, device, temperature_c, humidity_pct, battery_pct
FROM environment
WHERE time = TIMESTAMP '2025-01-01T00:00:00Z'
  AND site = 'hn'
  AND device = 's1'
ORDER BY time;
```

In InfluxDB 3's columnar table, `temperature_c` can be **23.5 or 25.0** under duplicate-key writes like this example. To re-test, write into a separate test table or at a fresh timestamp; do not corrupt production dashboard metrics with intentional overwrites.

## 6. Where do duplicate-key points come from in practice?

Not every duplicate-key point is a bug. Many metric pipelines intentionally share a timestamp across fields of one observation, yet data can also be silently lost when two sources accidentally share an identity.

### 6.1. Retries during unstable network or output connections

A `source → Telegraf/SDK → HTTP write → InfluxDB` pipeline can drop the connection **after the server persists the write** but **before the client receives the acknowledgment**. The client retries because it cannot tell whether the write succeeded. If the payload is identical with a fixed source timestamp, the retry hits the exact same key.

- On InfluxDB 1.x/2.x TSM, rewriting identical field values avoids creating a duplicate point at that timestamp, making retries relatively safe for pure gauge metrics.
- On InfluxDB 3 Core, retrying an **identical payload** is not intended to update values. However, if **two different payloads** target the same key (e.g., an adjusted measurement), never rely on retry ordering to pick the "newer" value.
- If each retry regenerates a send-time timestamp, retries **create new points**, inflating `COUNT` and skewing charts. Freeze timestamps at original observation time, or use proper event IDs/deduplication.

**Duplicate-key merging** only resolves identity at the time-series database layer; it does not prove end-to-end **exactly-once processing** across queues, downstream exports, and alert notifications.

### 6.2. Timestamps rounded too coarsely

Suppose a device measures at:

```text
2025-01-01T00:00:00.100Z  ->  temperature_c=23.5
2025-01-01T00:00:00.800Z  ->  temperature_c=23.7
```

If the collector rounds **both** down to `2025-01-01T00:00:00Z` with the same measurement/tags, they become two writes with the **same key**. In TSM, the second overwrites the first; in 3 Core, which conflicting value survives is non-deterministic. Queries cannot recover lost sub-second history afterward.

**Prevention:** send timestamps at a resolution matching real device sampling (e.g., milliseconds) and set matching precision on the write API. Do not arbitrarily add 1 nanosecond per point as a default hack if it falsifies business timestamps.

### 6.3. Two distinct sources missing a distinguishing tag

```text
# Two physically distinct sensors, yet schema only carries room:
environment,room=A temperature_c=23.5 1735689600000000000
environment,room=A temperature_c=28.0 1735689600000000000
```

When both write to the same measurement with only `room=A` and identical timestamps, InfluxDB cannot tell they belong to **two devices**. Attach a stable identifying tag such as `device=s1` and `device=s2`. This is a **meaningful dimension** well suited to tags. Conversely, generating random per-sample `request_id` tags on TSM can explode series counts.

### 6.4. Multiple processors "updating" the same timestamp

One process writing `temperature_c` and another writing `humidity_pct` at the same timestamp produces the expected field merge. Yet if both write `quality_flag` or `status` with conflicting values, they contend. The resulting row can become a **hybrid of fields from different collection passes**, no longer an atomic snapshot of one instant. When cross-field consistency matters, assemble **one complete point** at collection time before writing.

## 7. Choosing storage strategies by business semantics

The crucial question is not "how do I make overwrites work," but **do you genuinely want to replace a value or keep history?**

| Requirement | Design approach | Caveats |
| --- | --- | --- |
| Collector retries an unchanged sample | Keep identical timestamp/tags/field values across retries | Avoids logical duplicates; verify pipeline end-to-end |
| Multi-field metrics at one sample time | Combine fields from the same observation into one point | Prevent two writers from mutating the same field |
| Two readings actually occurred at two times | Write **two true distinct timestamps** | Ensure precision avoids rounding into collisions |
| Two devices report at the same timestamp | Add a stable source tag such as `device` | Monitor cardinality in TSM |
| Need state-change history | Write **append-only** with a new timestamp per change | Query latest state ordered by `time` |
| Need both original and corrected values for the same observation time | Separate **event time** and **revision/change time**, writing each correction as a new point | Query latest revision; do not rely on a `revision` field on the same point key |
| Need two distinct events sharing exact event time | Use a stable event identifier in the tag set or a dedicated event/log store | Unique ID tags can raise cardinality sharply in 1.x/2.x |

### 7.1. Append-only device state in InfluxDB 3 Core

Instead of overwriting `status` at the same timestamp, record each **state transition** as a new point:

```text
device_state,device=s1 status="active",temperature_c=23.5 1735689600000000000
device_state,device=s1 status="inactive",temperature_c=25.0 1735689660000000000
device_state,device=s1 status="active",temperature_c=24.0 1735689720000000000
```

Each line has a distinct timestamp, forming **three separate points** even though `device=s1` stays unchanged. This retains the full state trajectory, durations between states, and the latest transition.

InfluxDB 3 Core SQL to fetch the latest state at query time:

```sql
SELECT time, device, status, temperature_c
FROM device_state
WHERE device = 's1'
ORDER BY time DESC
LIMIT 1;
```

In this sample dataset, the current state across the three observations is `active` at `2025-01-01T00:02:00Z`. "Current" here means the **newest sample in stored data**, not proof the device is still live right now if ingestion stalled. Add a **freshness check** (`NOW() - MAX(time)` or equivalent) before treating it as live status.

When one device emits multiple distinct events within the same nanosecond, incrementing timestamps is valid **only if consistent with time semantics and resolution**; if all truly share the same instant, use a stable event disambiguator. Remember that `event_id` as a **field** does **not** separate identities; only an `event_id` **tag** enters the tag set. On high-volume TSM event workloads, a dedicated event store may be preferable to unbounded tag cardinality.

### 7.2. Preserving edit history without losing event time

A sensor emits a reading at 00:00; a technician spots an error and corrects it at 00:05. Distinguish two timestamps:

- **`observed_at`:** when the original reading occurred (`00:00`).
- **`changed_at` / revision write time:** when the correction was issued (`00:05`).

Design an append-only revision table with **`time` = revision time**, plus a field storing the original timestamp:

```text
observation_revision,device=s1 observed_at_ns=1735689600000000000i,temperature_c=23.5,revision=1i 1735689600000000000
observation_revision,device=s1 observed_at_ns=1735689600000000000i,temperature_c=25.0,revision=2i 1735689900000000000
```

Here both points have different `time` values so they do not collide despite identical `observed_at_ns`; `observed_at_ns` is a **metadata field**, not part of the key. For **one device and one measurement time**, query the latest revision with SQL:

```sql
SELECT time AS changed_at, observed_at_ns, temperature_c, revision
FROM observation_revision
WHERE device = 's1'
  AND observed_at_ns = 1735689600000000000
ORDER BY time DESC, revision DESC
LIMIT 1;
```

This returns `temperature_c=25.0` and `revision=2` while retaining the original `revision=1`. In production, revision writers must guarantee distinct timestamps and explicit version ordering. If two revisions share the same `time` and tag set, a `revision` field alone **does not** prevent point collisions; disambiguate via a stable key or move revisions to an event store keyed by revision.

### 7.3. When should a tag ID disambiguate points?

InfluxDB 2.x docs show keeping both points by adding a unique tag or incrementing the timestamp. Technically, tags `event_id=e1` and `event_id=e2` create distinct tag sets even at identical timestamps:

```text
job_event,service=billing,event_id=e1 duration_ms=120i 1735689600000000000
job_event,service=billing,event_id=e2 duration_ms=200i 1735689600000000000
```

However, every new `event_id` creates a new series key in InfluxDB 1.x/2.x TSM; across millions of events, weigh memory/index cost, retention, and entity queries. **Never add a random tag on every retry**: the same event with a changing ID spawns a brand-new point, breaking idempotency. An ID must be **stable for the same event** and **distinct across distinct events**. <sup>[2]</sup>

## 8. Collecting via Telegraf: dedup is preprocessing, not deterministic overwrite

In this module, Telegraf collects metrics from hosts, sensors, message queues, or endpoints and forwards them to InfluxDB. Telegraf's `processors.dedup` plugin **drops metrics with identical repeated field values** within a configured interval:

```toml
# Illustrative processor block only; add to an existing Telegraf config with inputs/outputs
[[processors.dedup]]
  dedup_interval = "600s"
```

Meaning: metrics whose field values stay unchanged can be suppressed before sending, lowering bandwidth and ingest load. This is **not** a "keep the newest record" algorithm when two payloads have different field values on the same key. Nor does it guarantee end-to-end exactly-once delivery, replace event ID deduplication, or preserve periodic constant-value samples if your business counts every scheduled report.

For example, suppose a sensor reports 25.0°C continuously for 10 minutes. If you only care about **the latest value change**, suppressing identical samples can work when paired with heartbeats. If you need "how many times did the sensor report on schedule?" or compute freshness from **the newest point in InfluxDB**, suppressing repeated readings causes dashboards to think the sensor went silent. Verify requirements before enabling `processors.dedup`. <sup>[5]</sup>

Telegraf outputs must also match the target version: `outputs.influxdb` for InfluxDB 1.x, `outputs.influxdb_v2` for InfluxDB 2.x OSS, and `outputs.influxdb_v3` for InfluxDB 3 Core on Telegraf versions supporting it. Even when using InfluxDB 3 Core's v1/v2 compatibility APIs, **duplicate-field resolution still follows InfluxDB 3 Core rules**. Never assume keeping an older output plugin preserves "last write wins."

## 9. Impact on queries, retention, and alerting

### 9.1. `COUNT`, `MEAN`, and charts can hide overwritten data

Suppose a sensor emits two temperatures **at the exact same timestamp**. After point merging, `MEAN(temperature_c)` at that timestamp averages only the **single retained value** at that key, not both transmissions. On TSM that is 25.0 in the A/B example; on 3 Core it can be 23.5 or 25.0. To compute statistics over **two separate observations**, store them with distinct identities from ingest onward.

When counting, also clarify whether you are **counting points, field samples, or business events**:

- InfluxQL `COUNT("temperature_c")` counts non-null field values in the query range.
- Flux `count()` operates on filtered `_field` streams; without filtering `_field`, counts split across fields and do not equal raw point counts.
- InfluxDB 3 SQL `COUNT(*)` counts table rows returned by the query; if writes deduplicated onto one point, you cannot infer the original number of HTTP requests from `COUNT(*)`.

For instance, if a client sends 1,000 retry requests for 100 observations, stored point count **need not match HTTP request count**. Instrument client/collector metrics for attempts, failures, and retries rather than back-calculating request volume from database `COUNT`.

### 9.2. Retention does not "resurrect" overwritten values

Retention controls **how long data is kept**: 1.x uses retention policies, 2.x uses bucket retention, and 3 Core uses database retention. When two field values contend on one point key and one disappears from the stored point, extending retention **does not** bring back the overwritten field history. If edit history is needed, implement append-only or revision tracking at write time.

### 9.3. Unsafe alerting when sources rely on overwrites

A rule "if `temperature_c > 30`, alert" depends on unambiguous readings. If two writers send 25.0 and 35.0 to the same key, InfluxDB 3 Core's non-deterministic outcome can make the alert fire inconsistently. On TSM, a newer lower write can mask an earlier spike. For safety-critical or auditable alerts, store **every observation/correction** as a distinctly keyed event and evaluate alerts over appropriate streams or append-only data.

## 10. Controlled verification lab

Use a test database/bucket with **sufficiently long retention**, never testing overwrites on production dashboard measurements. The 2025 timestamps in examples may have expired under short retention policies; when running live, pick a fresh fixed nanosecond timestamp and use the **exact same timestamp** for both writes A and B.

1. **Write A:** one point with `temperature_c=23.5,humidity_pct=60i` at `site=hn,device=s1`.
2. **Write B:** same measurement/tags/timestamp, with `temperature_c=25.0,battery_pct=91i`.
3. **Query that exact timestamp** via InfluxQL (1.x), Flux + `pivot` (2.x), or SQL (3 Core). Record row count, present fields, and temperature value.
4. **Write C at a new timestamp:** verify the next minute's point appears separately.
5. **Change tag `device=s2` keeping the same time:** verify this forms a separate source and distinct identity.
6. **Repeat A/B on fresh data and a fresh test table** if observing 3 Core: note that seeing 25.0 a few times **does not** prove "last write wins."

Suggested comparison worksheet:

| Check item | TSM 1.x/2.x | InfluxDB 3 Core |
| --- | --- | --- |
| Do A and B share the same identity? | Yes | Yes |
| Does `humidity_pct` from A remain? | Yes | Field sets are merged |
| Does `battery_pct` from B appear? | Yes | Field sets are merged |
| Is final `temperature_c` guaranteed to be 25.0? | **Yes**, per newer-field-wins behavior | **No** |
| Does C at a different timestamp create a separate point? | Yes | Yes |
| Does adding/changing tag `device=s2` create a separate identity? | Yes | Yes |

### Diagnosing unexpected results

If no point appears: verify bucket/database, retention, token, write response, precision, and query range. If two rows still appear: inspect whether **all tags** match identically, measurement/table names match, and timestamps share precision. If temperature is missing, check field name (case-sensitive), data type, and write errors. If a duplicate field on 3 Core holds an unexpected value, that reflects documented **non-deterministic overwrite behavior**, not a broken query.

## 11. Review questions with answers

**Q1.** Two points have measurement `environment` and identical tags and timestamp; one writes `temperature_c=20`, the other `humidity_pct=55`. Do their keys collide?  
**Answer:** Yes. They share the same identity because fields are not part of the key; field sets merge. Differing field counts do not create two points.

**Q2.** In InfluxDB 2.x OSS TSM, you write `temperature_c=20.0`, then `temperature_c=25.0` with the same identity. Outcome?  
**Answer:** 25.0 wins because the newer field value replaces the older one; any unmentioned existing fields are preserved.

**Q3.** In InfluxDB 3 Core, does adding `revision=2i` as a **field** on a point with the same time/tags guarantee keeping the new `status`?  
**Answer:** No. Identity is unchanged; both `status` and `revision` contend on duplicate-key overwrite. Use append-only writes with new timestamps or a real disambiguator in the tag set.

**Q4.** Why do two readings at 00:00:00.1 and 00:00:00.8 easily lose data when the collector only records timestamps to the second?  
**Answer:** Both truncate to `00:00:00`; with matching measurement/tags they collide on key, causing overwrites or non-deterministic outcomes.

**Q5.** Should you attach a random request UUID tag on every retry?  
**Answer:** No. Retries of the same event must reuse a **stable ID**; a fresh UUID spawns a new identity while exploding cardinality on TSM. Evaluate data goals before adding ID tags.

**Q6.** After enabling `processors.dedup` in Telegraf, dashboards report no new points for a long time even though the sensor is running. Why?  
**Answer:** The processor likely filtered consecutive metrics with unchanged field values; verify freshness rules, heartbeats, and whether every periodic sample is needed.

**Q7.** Can `COUNT(*)` on an InfluxDB 3 table be treated as the number of HTTP POST requests sent?  
**Answer:** No. One request can carry many points; retries can collide on keys; some points can fail writes; and dedup decouples row counts from request counts.

## 12. Design checklist to prevent history loss

- Define **measurement/table, tags, and timestamp** from query questions; include enough source tags so distinct physical devices never share an identity.
- Fix **event time**, write precision, and clock-sync policies; keep original timestamps immutable across retries.
- When **one complete snapshot** is needed, assemble related fields before writing; govern which writer owns which fields.
- When **change history** is needed, write append-only and query latest by time/version; never use overwrites in InfluxDB 3 Core as a state store.
- When **two events at the same instant** must both survive, pick a stable disambiguator and assess cardinality or use a dedicated event store.
- Monitor retention, data-type errors, write/partial-write failures, and ingest latency; separate **missing-data** alerts from **threshold-exceeded** alerts.

## Official reference documentation

1. **[1]** [InfluxDB 1 OSS — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/). Confirms identity, field merging, and newer-field-wins semantics.
2. **[2]** [InfluxDB 2 OSS — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/). Examples of field-set union and preserving two points via tags or differing timestamps.
3. **[3]** [InfluxDB 3 Core — Line protocol reference: duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/). Confirms non-deterministic overwrites, warns against latest-value overwrite patterns, and recommends append-only writes.
4. **[4]** [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/). Precision handling on native write APIs and compatibility endpoints.
5. **[5]** [Telegraf — Dedup Processor Plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/). Scope of filtering metrics with repeated field values and `dedup_interval`.
6. [InfluxDB 2 OSS — Line protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/). Measurement, tag set, field set, timestamp, and field types.
7. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/). Querying table data with `WHERE`, `ORDER BY`, and `LIMIT`.
