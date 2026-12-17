# Handling Optional Attributes and Type Changes While Preserving Historical Data

> **Chapter:** Schema Design  
> **Scope:** Time-series data modeling on InfluxDB for metrics, sensors, and events. This lesson focuses on intermittently present attributes, adding fields over time, data-type changes, reading older data, and safe migration rollouts. Differences across **InfluxDB 1.x, InfluxDB 2.x (TSM)**, and **InfluxDB 3 Core/Enterprise** are highlighted to avoid mixing up storage rules, query languages, and APIs.

## 1. Problem: Schemas Evolve, Yet Historical Data Must Keep Its Meaning

A company operates temperature sensors across multiple factories. Firmware upgrades roll out in three stages:

| Stage | Data Devices Can Send | Change |
| --- | --- | --- |
| V1 | `temperature_c` | Legacy sensors report temperature only |
| V2 | `temperature_c`, `humidity_pct` | Newer devices add humidity |
| V3 | `temperature_c`, `humidity_pct`, `battery_pct`, `quality` | Adds battery and quality status |

Within each stage, not all devices upgrade simultaneously. A V3 device may still temporarily **fail to send `battery_pct`** on a battery read error. Later, one data source sends `battery_pct=93i` (integer), while a newer processor emits `battery_pct=93.0` (float). Using the same field name with inconsistent types can trigger a **field type conflict** error.

The engineering team must satisfy four requirements simultaneously:

1. **No loss of old data:** last year's temperature charts must stay accurate even though devices did not measure humidity/battery back then.
2. **Add new information:** a single measurement/table holds both old and new points as long as the data shape remains sensible.
3. **Never distort meaning:** an absent `battery_pct` differs from `battery_pct=0`; °C differs from °F.
4. **Zero ingest downtime during upgrades:** data flowing via Telegraf, gateways, and SDKs must honor type contracts and compatibility rules.

This is the **schema evolution** problem: schemas expand over time while applications continue reading data recorded prior to expansion. "Preserving historical data" also means **preserving historical semantics**: never fabricate unobserved values, silently alter units, or treat replayed data as new observations.

### Learning Objectives

After this lesson, you can decide which attributes should be **optional**, represent **missing/null/zero** accurately, design fields with **stable types**, handle type changes via **normalization or versioning**, write historical queries in InfluxQL/Flux/SQL, and plan **backfill/cutover/rollback** without losing older data.

---

## 2. Foundational Rules of Line Protocol and Measurement Points

InfluxDB 1.x/2.x/3.x can all ingest **line protocol**, though storage models and APIs differ:

```text
<measurement-or-table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Example:

```text
environment,device_id=s01,site=hcm temperature_c=24.5,humidity_pct=61.2,battery_pct=93i 1704067200000000000
```

| Component | Role | Notes When Schema Changes |
| --- | --- | --- |
| `environment` | Measurement (1.x/2.x), table (3.x) | Should represent a relatively homogeneous observation type |
| `device_id=s01` | Source-identifying tag | Changing/adding tags can create different series/point identities |
| `site=hcm` | Tag used for filtering and grouping | Avoid shifting spelling conventions across sources |
| `temperature_c=24.5` | Float field | Suitable for mean, max, and min calculations |
| `humidity_pct=61.2` | Float field | May be absent on older firmware |
| `battery_pct=93i` | Integer field | The `i` suffix is part of the type syntax |
| `1704067200000000000` | Unix nanosecond timestamp, UTC | Use observation time; do not blindly stamp current time |

**A point must contain at least one valid field.** You cannot store an "empty point" using only measurement/tags/timestamp in line protocol. If every sensor reading fails, decide whether there is a **real status event** (e.g., `ingest_ok=false`) to record, or only an error metric in the pipeline. Never invent fake fields just to satisfy the minimum-field requirement.

### 2.1. Missing Fields Do Not Mean Writing a `null` Value

Line protocol **has no literal `null` syntax to write a NULL field**. To represent "battery was not observed," **omit the battery field** from the point while still writing the measured fields:

```text
# Valid: temperature measured, no battery info yet
environment,device_id=s01 temperature_c=24.5 1704067200000000000

# Valid: temperature measured and battery is 0 percent
environment,device_id=s01 temperature_c=24.5,battery_pct=0i 1704067260000000000

# Invalid as an attempt to write null: "null" is not a null type in line protocol
environment,device_id=s01 temperature_c=24.5,battery_pct=null 1704067320000000000

# Not null: this is the string "null", not a missing battery reading
environment,device_id=s01 temperature_c=24.5,battery_pct="null" 1704067380000000000
```

Lines starting with `#` are explanatory comments in the example, not points to send. The third record has an invalid field value; the fourth uses the wrong **type** and wrong **semantics** if `battery_pct` is numeric.

| Real-World State | Recommended Representation | Why |
| --- | --- | --- |
| Device lacks battery sensor hardware | Omit `battery_pct` | Battery value never existed |
| Battery measured and returned `0%` | `battery_pct=0i` | Zero is a valid measurement |
| Measured `false` value | `alarm=false` | False differs from missing |
| Battery sensor read failed | Do not write `battery_pct`; optionally add `battery_read_ok=false` | Separates "no sample" from "measured 0" |
| Attribute not applicable to device model | Omit field; document in metadata/schema version | Do not fabricate numeric values |
| No data due to network outage | No point exists; track expected sample counts | A missing field on a point differs from a missing point |

**Caution when rewriting the same timestamp:** On InfluxDB **1.x/2.x TSM**, rewriting a point while **omitting** an older field **does not delete that field**; field sets are unioned. Therefore, you cannot "rewrite the point without `battery_pct`" to mark an old field missing. Correcting or deleting history requires a controlled workflow, not omitting keys on subsequent writes.

### 2.2. Do Not Replace Missing Values with Numbers Just to Smooth Charts

- `0` can be a real physical reading; substituting it for missing values skews **AVG**, **MIN**, and alerts.
- `-1` or `9999` are sentinels carrying special meaning; if not filtered before querying, they corrupt statistics.
- `fill(previous)` **assumes** "the last value remains valid," which does not prove the sensor kept measuring.
- "Zero rows in 5 minutes" differs from "rows exist without `battery_pct`." Both cases need separate monitoring.

Example: three battery cycles yield `90`, *missing*, `92`. The average over the **two real readings** is `91`. Replacing missing with `0` yields `(90 + 0 + 92) / 3 = 60.67`, severely wrong.

---

## 3. Adding Optional Attributes Without Breaking Old Data

### 3.1. Scenario: Adding Fields Over Time

The example below assumes writes go to the same **database/retention policy** (InfluxDB 1.x), **bucket** (InfluxDB 2.x), or **database/table** (InfluxDB 3). Timestamps are UTC nanoseconds:

```text
# V1: 2024-01-01T00:00:00Z
environment,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000

# V2: 2024-01-01T00:01:00Z
environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067260000000000

# V3: 2024-01-01T00:02:00Z
environment,device_id=s01,site=hcm temperature_c=24.8,humidity_pct=61.0,battery_pct=93i,quality="ok" 1704067320000000000
```

**Logical result if all three points were accepted and remain within retention:**

| Timestamp UTC | `temperature_c` | `humidity_pct` | `battery_pct` | `quality` |
| --- | ---: | ---: | ---: | --- |
| 00:00 | 24.5 | *missing* | *missing* | *missing* |
| 00:01 | 25.0 | 60.0 | *missing* | *missing* |
| 00:02 | 24.8 | 61.0 | 93 | ok |

**Nothing automatically attaches humidity or battery to V1 points.** Queries may show empty/null cells on older points, or omit corresponding rows in Flux's `_field`/`_value` model. V1 data remains untouched, which is the right behavior.

This is an **additive compatible change**: older consumers needing `temperature_c` keep working; newer consumers can read `battery_pct` where present. However, API/UI contracts must be updated to handle the new field being **absent in older history**.

### 3.2. Add Optional Fields to the Same Measurement or Create a New Measurement?

Use the **same measurement/table** when sources produce the same kind of observation, share tags, have meaningful common fields, and keep added columns reasonable. For example, `environment` holding `temperature_c`, `humidity_pct`, and `battery_pct` fits sensors in the same family.

Consider a **separate measurement/table** when:

- Two event types are fundamentally different, e.g., `sensor_reading` vs. `maintenance_event`.
- The two groups' field sets barely overlap, producing an overly **sparse/wide** schema.
- Retention, permissions, write cadence, or query patterns differ sharply.
- Units, calculation definitions, or data lifecycles change so much that the old measurement name no longer reflects its meaning.

In InfluxDB 3 Core/Enterprise, fields and tags become table columns; very wide sparse tables force queries through many NULLs and face version-dependent column caps. In InfluxDB 1.x/2.x, many tag values raise **series cardinality** in TSM. Do not apply one engine's tuning rules verbatim to the other.

### 3.3. Should an Optional Attribute Be a Tag or a Field?

| Attribute | Default Choice | Rationale and Exceptions |
| --- | --- | --- |
| `device_id` | **Tag** | Identifies measurement source, frequently filtered |
| `site` | **Tag** | Groups metrics by installation site |
| `temperature_c` | **Float field** | Numeric value requiring statistics |
| `battery_pct` | **Numeric field** | Time-varying value; 0 is valid |
| `firmware_version` | **String field** if mainly for display/tracing | Can be a tag if routinely used in `GROUP BY`/`WHERE` and cardinality is vetted |
| `quality` = ok/degraded | **String field** or controlled tag | Tag if routinely filtered/grouped with bounded states |
| `request_id`/`event_uuid` | Do not default to a TSM tag | Very high cardinality in 1.x/2.x; consider a dedicated event store |
| Hundreds of type-specific metadata keys | Do not push all into one measurement | Avoid wide/sparse tables; group by meaning |

Tags carry **identity dimensions**. In InfluxDB 1.x/2.x, **measurement + tag set + timestamp** identifies a point within a DB/RP or bucket. Writing at the same timestamp while adding a `firmware_version` tag can create a **distinct point**, splitting historical lines across series during filters/groupings. Therefore, do not "make every new metadata item a tag" just to store it.

Example:

```text
# Before upgrade
environment,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000

# After upgrade: firmware_version added as a tag
environment,device_id=s01,site=hcm,firmware_version=3.0 temperature_c=24.8 1704067320000000000
```

A query filtering only `device_id=s01` still sees both periods, yet grouping by the full tag set splits data into multiple series. If firmware is only displayed during investigations, field `firmware_version="3.0"` usually avoids complicating TSM series.

---

## 4. Changing Field Types: A Bigger Risk Than Adding Fields

### 4.1. Field Types Are Set at Write Time

Line protocol examples:

| Line | Actual Type of `battery_pct` |
| --- | --- |
| `battery_pct=93` | **Float** (default for unsuffixed numbers) |
| `battery_pct=93.0` | **Float** |
| `battery_pct=93i` | **Integer** |
| `battery_pct="93"` | **String** |
| `battery_pct=true` | **Boolean** |

A buggy SDK serializer can emit integer on one write and float or string on the next. That breaks the **write path**, not just queries.

**Conflict example on 1.x/2.x TSM:**

```text
environment,device_id=s01 battery_pct=93i 1704067200000000000
environment,device_id=s01 battery_pct=92.5 1704067260000000000
```

If both land in the **same shard** of the same measurement, the second write uses float while `battery_pct` already exists as integer; InfluxDB 1.x/2.x TSM can return an error:

```text
field type conflict: input field "battery_pct" ... is type float, already exists as type integer
```

The exact message depends on the deployment, yet the root cause is **same field key, inconsistent type within a shard**. Changing tags or precision does not resolve it.

### 4.2. Type Constraint Scopes Differ by Engine

| Product / Engine | Constraint to Understand | Design Consequence |
| --- | --- | --- |
| **InfluxDB 1.x TSM** | A field key's type in a measurement **cannot vary within the same shard** | Different types can exist across shards, yet cross-history queries may hit inconsistencies or require casting |
| **InfluxDB 2.x OSS / Cloud TSM** | Similar TSM shard architecture | Do not rely on "waiting for the next shard to change type" as a standard migration |
| **InfluxDB 3 Core** | Table column schema is set at ingest; writes conflicting with the existing schema in the database can be rejected | Choose field types upfront or use a new field/table |
| **InfluxDB 3 Enterprise and other 3 products** | Enforces schema conflict checks; check/partition scope depends on product | Consult docs for your exact **edition**; do not assume TSM shard rules |

In 1.x/2.x, writing the same field key with a new type into a **different shard** is sometimes accepted by the server. That **does not convert** previously written data. Queries spanning shards may behave unexpectedly or require casts/branching. Changing types by "waiting for a new shard" is unreliable for long-term apps and dashboards.

### 4.3. Changing Storage Type vs. Changing Meaning

- **Integer → float for the same quantity:** `battery_pct=93i` to `battery_pct=92.5`. To support fractional percentages, pick a formal type-migration strategy.
- **Number → string:** `status_code=1i` to `status_code="ok"`. This changes both type and semantic representation.
- **Celsius → Fahrenheit:** both are floats yet **differ in unit**. Data may ingest without errors while historical statistics break silently.
- **Gauge → counter:** both numeric yet **differ in aggregation semantics** (gauges use AVG/MAX; counters compute delta/rate).
- **Precision unit change:** integer `duration_ms` to float `duration_s`. Writing seconds under `duration_ms` silently mixes units with no type error.

Conclusion: **schema contracts must record type, unit, semantics, time source, and optionality**, not just key names.

---

## 5. Four Strategies to Change Types While Keeping History Readable

### Strategy A — Normalize at the Source Before Writing

This is usually the lowest-cost option **if the field does not yet exist with a conflicting type** or you already have a new target field.

Suppose Vendor A sends JSON `"temperature": 25` (integer) while Vendor B sends `"temperature": "25.4"` (numeric string). The collector converts both to **float Celsius** before generating line protocol:

```text
environment,device_id=A temperature_c=25.0 1704067200000000000
environment,device_id=B temperature_c=25.4 1704067200000000000
```

The normalizer must:

1. Parse numeric strings using a defined format (decimal dot; never treat `"n/a"` as 0).
2. Validate bounds and units; convert °F to °C with the exact formula if needed.
3. Enforce a **fixed float/int/boolean/string type per field key**.
4. If unparseable, **do not emit a mistyped field**; log/meter the error and flag quality if a real status field exists.
5. Preserve the device's observation timestamp; avoid losing precision when reformatting.

**Limitation:** If `temperature_c` **already holds** integer data in the same TSM shard, switching subsequent writes to float can still fail. Use a new destination field or an appropriate cutover plan.

### Strategy B — Create a New Field Key, Keep the Old Field Intact

This is a safe, explicit approach for type changes:

```text
# Historical: integer battery percentage
environment,device_id=s01 battery_pct=93i 1704067200000000000

# New version: supports decimals, uses a new field name
environment,device_id=s01 battery_pct_f64=92.5 1704067260000000000
```

The old `battery_pct` field stays intact without coercion. `battery_pct_f64` has a stable float type; queries/dashboards unify both sources at read time **around an explicit cutover timestamp**.

Pros: no need to rewrite historical points, easy producer rollback. Cons: temporarily, dashboards and alerts must understand two field keys or use a normalizing **view/transformation**.

You do not always have to append `_v2`/`_f64`; pick semantic names like `battery_pct_float` or `temperature_c_corrected` if that fits your team contract. Making **units** explicit in the name is even better.

### Strategy C — Create a New Measurement/Table When Meaning Changes Significantly

Suppose legacy telemetry recorded `power` in **watts**, while the new system provides **cumulative energy in watt-hours**. Mixing both in one measurement under a vague `value` field invites query bugs. Design:

```text
# Preserve legacy power data as-is
power_v1,meter_id=m01 power_w=480.0 1704067200000000000

# New energy data in its own measurement
energy_v2,meter_id=m01 energy_wh=12500.0 1704067260000000000
```

Keep historical data in the old measurement; readers must treat them as **two distinct quantities**. Never average `power_w` and `energy_wh` as if they were the same field.

Choose a new measurement when identity, semantics, cadence, retention, or column sets change substantially. If only adding a compatible optional field, a new measurement may be overkill.

### Strategy D — Verified Historical Migration to a New Destination

If business requirements **mandate** one unified schema across all history, run an ETL/backfill pipeline:

```mermaid
flowchart LR
    A["Old data (read-only)"] --> B["Export and inspect schema"]
    B --> C["Normalize types, units, timestamps"]
    C --> D["Write to new database/bucket/table"]
    D --> E["Reconcile counts, min/max, sums, samples"]
    E --> F["Cut over queries/dashboards"]
    F --> G["Retain old store until deletion criteria met"]
```

Never overwrite the original datastore without appropriate backups. In 1.x/2.x, writing duplicate points **merges field sets**, rather than performing a full-row `UPDATE` replacement. Attempting to "drop an old field by omitting it from a new point" will not work.

During migration, writing transformed data to a **new bucket/database/measurement** is far easier to test and roll back. Old data remains queryable throughout transition and follows the source store's retention.

---

## 6. Reading Optional Attributes: InfluxQL, Flux, and SQL Differ

### 6.1. InfluxQL — InfluxDB 1.x and Compatible Environments

Assume `environment` data from Section 3 resides in InfluxDB 1.x with retention covering 2024. Query:

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:03:00Z';
```

Results may show empty/null values for `humidity_pct` and `battery_pct` at timestamps before they were measured. Depending on query/client serialization, unpopulated columns may be omitted. **Never infer 0** from blank cells.

**Query points that have battery readings:**

```sql
SELECT "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:03:00Z';
```

Querying a single field returns timestamps where that field is present; in the example dataset, only one battery sample exists at 00:02. Using `COUNT("battery_pct")` over a range returns **the count of present battery values**, not the count of temperature points.

**Note on `fill()` in InfluxQL:** it applies only to **time-grouped** queries when windows are empty:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:10:00Z'
GROUP BY time(1m) fill(null);
```

`fill(previous)` or `fill(0)` for dashboards only **formats window output**; it does not create new points or prove the sensor actually measured anything. Never apply it blindly to safety alerts.

### 6.2. Flux — InfluxDB 2.x OSS/Cloud TSM

Flux represents each field as a row with `_field`, `_value`, and `_time`. With `battery_pct` present only in V3, filtering `_field == "battery_pct"` yields **only points containing battery**:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:03:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r._field == "battery_pct"
  )
```

To inspect same-timestamp fields as columns (for checking optionality), use `pivot`:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:03:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with battery_reported: exists r.battery_pct
  }))
  |> keep(columns: [
    "_time", "device_id", "temperature_c",
    "humidity_pct", "battery_pct", "battery_reported"
  ])
```

V1/V2 timestamps yield `battery_reported=false`, while V3 yields `true`. Note that points having at least one other field (like `temperature_c`) still produce a row for `pivot`; when **no point exists at all**, there is no row to flag.

**Warning on `fill()` in Flux:** `fill(usePrevious: true)` only fills NULLs in **existing rows** of a Flux table; it **does not generate missing time windows** or restore field series that never existed historically. To fill empty time gaps, build explicit windowing logic and only where business rules allow.

### 6.3. SQL — InfluxDB 3 Core/Enterprise

InfluxDB 3 supports SQL; it **does not run Flux**. Tags and fields become table columns. Over the sample data (assuming the table already has column `battery_pct`):

```sql
SELECT
  time,
  device_id,
  temperature_c,
  humidity_pct,
  battery_pct,
  battery_pct IS NOT NULL AS has_battery
FROM environment
WHERE device_id = 's01'
  AND time >= TIMESTAMP '2024-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2024-01-01T00:03:00Z'
ORDER BY time;
```

To avoid relying on how an SQL parser handles literal timestamps, you can also use `time >= now() - INTERVAL '1 hour'` when checking **recent data**. The 2024 timestamps are illustrative; in live labs, match ranges and retention to real data.

**Distinguish row counts from value counts:**

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(battery_pct) AS rows_with_battery,
  AVG(battery_pct) AS avg_battery
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
```

In SQL, `COUNT(*)` counts selected rows, while `COUNT(battery_pct)` counts only **non-NULL** battery values. `AVG(battery_pct)` ignores NULLs. Therefore, never interpret `COUNT(battery_pct)=0` as the device reporting 0% battery.

**Do not lump every 3.x product into one endpoint:** 3 Core/Enterprise offer SQL via native HTTP v3/Flight; Cloud Serverless, Dedicated, and Clustered expose different API surfaces. Use SQL only where the product and client genuinely support it. Type-conflict policies can also vary across 3.x offerings; consult the exact edition docs.

---

## 7. Normalization and Versioning in Telegraf Pipelines

Telegraf is a widely used collector for server metrics, sensors, and events. A pipeline flows **inputs → processors/aggregators → outputs**. Schemas are shaped not only inside InfluxDB, but also where Telegraf or applications construct field values.

### 7.1. Choose the Output Matching Your Version

| Target | Telegraf Output | Key Notes |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | `database`/`retention_policy` |
| InfluxDB 2.x OSS/Cloud TSM | `[[outputs.influxdb_v2]]` | `organization`, `bucket`, token |
| InfluxDB 3 Core/Enterprise (Telegraf 1.38+) | `[[outputs.influxdb_v3]]` | `database`, token, v3 API |
| Engine 3 via v2-compatible endpoint | `[[outputs.influxdb_v2]]` | Some products map `bucket` to database name; verify API |

Minimal configuration snippet for **InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
```

For Telegraf to interpolate the environment variable, set `INFLUX_TOKEN` in the agent's runtime environment. The example contains no real token.

### 7.2. Using `processors.converter` to Lock Types Before Writing

Suppose an input emits measurement `environment_v2` where `temperature_c` occasionally arrives as a numeric string and `battery_pct_f64` arrives as an integer. Telegraf offers the **converter processor** (available since Telegraf 1.7+) to cast **present** fields:

```toml
[[processors.converter]]
  namepass = ["environment_v2"]
  [processors.converter.fields]
    float = ["temperature_c", "battery_pct_f64"]
```

This converts listed field keys to float before output. It does not invent values for absent fields; unparseable values must be treated as **ingest errors** and tracked via logs/metrics. Naming it `environment_v2` here intentionally **avoids mutating types on an older measurement with an incompatible schema**.

**Never enable converter assuming "that fixes all historical data too."** Processors only transform **new metrics prior to writing after activation**; they do not reach back in time to rewrite TSM/Parquet history. If an older field already has conflicting types across existing shards/partitions, use a new field/table or migrate history to a new store.

### 7.3. Pipelines with Dropped Fields Need Independent Quality Metrics

An agent may receive a message like:

```json
{"device_id":"s01","temperature_c":24.5,"battery_pct":null}
```

The ingest layer should treat this as:

- `device_id` as the identity tag;
- `temperature_c` as a float field;
- `battery_pct: null` in source JSON means **no value**, so **omit** the battery field from line protocol;
- if the source payload reports a battery read error, emit `battery_read_ok=false` as a separate boolean field rather than substituting 0 for `battery_pct`.

Normalized output example:

```text
environment,device_id=s01 temperature_c=24.5,battery_read_ok=false 1704067200000000000
```

Dashboards can now distinguish "measuring temperature but missing battery" from "device completely unreachable." For devices **without battery hardware**, do not emit `battery_read_ok=false` by default, since "unsupported" differs from "read failed."

---

## 8. Backfill and Reading History: Clarifying When Source Data Exists

### 8.1. Without Source Data, You Cannot "Recover" a New Attribute

Last year's V1 only recorded `temperature_c`. This year devices upgraded to support `humidity_pct`. No algorithm can reconstruct exact minute-by-minute humidity from last year **solely from temperature**. Options:

- Leave `humidity_pct` missing during the V1 period.
- **Backfill** from another verified historical source if one exists.
- Use an estimation model, stored separately and clearly labeled **estimated** with source/confidence provenance—never impersonate real observations.

Capture this rule in the **data contract** rather than turning missing data into unlabeled "estimated" numbers.

### 8.2. When Source Data Exists, How Do You Backfill Safely?

Suppose a legacy log store holds humidity at the exact timestamps of temperature points, while InfluxDB V1 stored only temperature:

```text
# Existing point in InfluxDB 2.x
environment,device_id=s01 temperature_c=24.5 1704067200000000000

# Matching backfill record preserving measurement + tags + timestamp
environment,device_id=s01 humidity_pct=59.0 1704067200000000000
```

**InfluxDB 1.x/2.x TSM:** Writing to the **same DB/RP or bucket** with identical measurement + tags + timestamp **unions field sets**: old temperature remains and new humidity is added. However:

- Only do this when certain the **timestamps match the exact same measurement**, not two distinct events in the same second.
- Verify **field types** are compatible with the target shard.
- Do not use this to "erase" erroneous fields or replace entire points.
- Never treat backfill as an audit log. Rewriting the same key overwrites an old field if keys match.
- **InfluxDB 3:** do not assume TSM 1/2 last-write-wins and field-union semantics; check duplicate-point policy for your exact version.

**Easier-to-rollback approach:** backfill into a **staging bucket/database/table or versioned field**, verify checksums/totals, then cut over readers safely.

### 8.3. Distinguish Raw Observations from Derived Data

Suppose a legacy source stored Fahrenheit while the new system wants Celsius. Formula:

```text
temperature_c = (temperature_f - 32) × 5 / 9
```

Original record:

```text
weather_legacy,device_id=s01 temperature_f=77.0 1704067200000000000
```

Converted record:

```text
weather_normalized,device_id=s01 temperature_c=25.0,source_schema=1i 1704067200000000000
```

Store in a **new measurement** or new field so originals remain retrievable. `source_schema=1i` is an illustrative provenance field; it does not prove the conversion math itself was bug-free. Maintain mapping docs and migration code alongside data when audits apply.

### 8.4. Do Not Lose History to Retention or Query Time Ranges

Old data can vanish from queries because:

1. **Retention policy/bucket/database** already expired data by age.
2. Default queries scan `last 1h`, while sample points lie in 2024.
3. Timestamps used wrong units (`s/ms/us/ns`), landing far in the past or future.
4. Queries filter on a new field that **did not exist** in the older period.
5. A newly added tag changed series keys, causing queries filtering on the new tag to miss older points.
6. Field type conflicts caused new batches to be rejected so data was never written.

Schema evolution is **not a tool for recovering retention-purged data**. Check retention and backups **before** cutover or backfill, especially when merging multi-year history.

---

## 9. Controlled Migration Process

An operational migration process comprises the following phases.

### Phase 1 — Inventory Current Schema and Behavior

Document per measurement/table:

| Inventory Item | Example |
| --- | --- |
| Product/edition | InfluxDB OSS 2.x, bucket `sensor_raw` |
| Tag keys | `device_id`, `site` |
| Field keys and types | `temperature_c` float, `battery_pct` integer |
| Units and semantics | `temperature_c` = °C; battery = % |
| Timestamp precision | Milliseconds at gateway, written with `precision=ms` |
| Sampling interval | 60 seconds, late delivery possible |
| Retention | 90 days raw |
| Consumers | Dashboards, alerts, reports, data exports |
| Missing field rate | 10% sensors lack battery; 2% battery reads fail |
| Authoritative source | IoT gateway, cold log archive |

In InfluxDB 1.x, `SHOW FIELD KEYS FROM "measurement"` helps inspect metadata field keys/types. 2.x provides equivalent schema queries; 3.x exposes SQL/metadata APIs. A metadata inventory **does not replace** inspecting actual data across different time ranges and shards.

### Phase 2 — Author the New Data Contract

Example contract **`environment_v2`**:

| Field | Role | Type | Optional? | Interpretation |
| --- | --- | --- | --- | --- |
| `device_id` | Tag | String | No | Stable physical identifier |
| `site` | Tag | String | Per deployment | Site code normalized from catalog |
| `temperature_c` | Field | Float | No if temperature read succeeded | °C |
| `humidity_pct` | Field | Float | Yes | 0–100% when present |
| `battery_pct_f64` | Field | Float | Yes | 0–100%; absence never means 0 |
| `battery_read_ok` | Field | Boolean | Yes | Applies only to battery-equipped devices |
| `schema_version` | Field | Integer | Yes/recommended | Contract version emitted by gateway |
| `timestamp` | Time | UTC, declared precision | No | Observation time |

Each field needs **type**, **unit**, **valid range**, **source**, and **missingness semantics**. With `schema_version` as a field, readers must note it only tags the contract that produced the point without introducing a new series dimension like a tag would.

### Phase 3 — Pick the Cutover Boundary

Three common patterns:

| Cutover Pattern | Best When | Controls Needed |
| --- | --- | --- |
| **In-place additive**: add new field to same measurement | Compatible attribute additions only, old field types stable | Do not drop/rename old fields; queries handle missing |
| **Versioned field**: `battery_pct` → `battery_pct_f64` | Type changes for the same physical quantity | Queries/dashboards unify both fields; explicit cutover timestamp |
| **Versioned measurement/bucket**: `environment_v1` → `environment_v2` | Major structural/semantic changes or historical ETL required | Easy rollback, must prevent double-counting during overlap |

Lock `cutover_at` in **UTC observation time** and define late-data handling. If dual-writing to two destinations, designate **which destination is authoritative** for each timestamp; never sum both for the same reading.

### Phase 4 — Test with Faulty Sample Data

Your test suite must cover at least:

- A V1 point with temperature only.
- A V2 point with humidity but no battery.
- A V3 point with genuine **0** battery.
- A V3 point with missing battery and an error status.
- A duplicate timestamp resent to observe engine behavior.
- Mixed old and new data (**integer vs. float**).
- Late-arriving data and mismatched timestamp units.
- Rejected write due to field type conflict.
- **Optional tag** presence/absence splitting series.

Compare outputs by both **values** and **semantics**: observation source, units, timestamps, and quality.

### Phase 5 — Run in Parallel and Reconcile

Pipeline flow:

```mermaid
flowchart LR
    A["Sensor source / Telegraf"] --> B["Normalizer + data contract"]
    B --> C["Old store: read-only / bounded legacy writes"]
    B --> D["New store: versioned field/table"]
    C --> E["Reconcile by time range"]
    D --> E
    E --> F["Dashboards / alerts on new contract"]
```

Reconcile:

1. **Actual measurement count** per device/time window, not blind `COUNT(*)`.
2. **`COUNT(field)`** to verify presence of optional fields.
3. **MIN/MAX/AVG** across fields converted to the same normalized unit.
4. **Missingness rate** before vs. after; any unexpected jump?
5. **Ingest errors** by category (type conflict, parse, auth, throttle, timeout).
6. **Timestamps** in proper precision and UTC; late arrivals placed at true event time.
7. **Alerts:** never flip state just because a query used `fill(0)` or dropped samples.

### Phase 6 — Cut Over Consumers and Retain Rollback

Roll over in sequence: **test queries → internal dashboards → monitored alerts → primary reports**. Keep legacy read paths active for a defined transition window; avoid deleting buckets or retention policies immediately after deploy. Retire fallbacks only after passing acceptance tests and confirming retention rules.

**Rollback** means reverting queries and collectors to the previous working version over preserved data—not trying to "revert a field type" in place on a store that already ingested new data.

---

## 10. Specific Decision Scenarios

### Scenario A — Adding Field `voltage_v` for 20% of Devices

Old data has only `temperature_c`. Newer devices also send `voltage_v`. **Solution:** add float field `voltage_v` to the same measurement if both belong to the same observation and do not create an excessively sparse schema. On dashboards, display "no voltage data" instead of 0 V for devices without that capability.

### Scenario B — Vendor Changes JSON `"battery": 80` to `"battery": 80.5`

If the InfluxDB field was previously `battery_pct=80i` and the shard enforces integer, **do not** immediately write `battery_pct=80.5` into the same field. Pick a new field `battery_pct_f64` or a v2 measurement/table. Add normalization in the gateway/Telegraf so all new writes stay float. Write queries bridging both periods around the cutover timestamp.

### Scenario C — Switching from Watts to Kilowatts

If data represents power and users want kilowatts, either compute `power_kw = power_w / 1000` at read time or store a new `power_kw` field. **Never write kW values into the existing `power_w` field**, which silently mixes two units in the same history without any database error.

### Scenario D — Event Data with Type-Specific Extension Fields

Network error events carry `error_code` and `latency_ms`; maintenance events carry `technician` and `parts_replaced`. Packing both into one `events` measurement creates lots of absent fields and confusing queries. Consider separate measurements `network_event` and `maintenance_event`, or a flexible-payload event store while InfluxDB retains time-aggregated metrics.

### Scenario E — Low-Battery Alert After Adding an Optional Field

A condition "battery below 15% for 5 minutes" must evaluate **actual battery samples present** plus a minimum sample count. Receiving 10 temperature points without `battery_pct` **does not** equal 10 zero-percent battery readings. Build a separate **no-data / battery read failed** alert if battery reporting is mandatory.

---

## 11. Common Pitfalls Table and Self-Check Questions

| Misconception | Reality |
| --- | --- |
| "For missing fields, write `field=null`." | Line protocol has no null literal; omit the field while keeping at least one valid field |
| "No battery value means 0% battery." | Missing and 0 are distinct business states |
| "Rewriting the point without the old field deletes the old field." | On 1.x/2.x TSM, duplicate points union field sets; omitted fields stay intact |
| "Keeping the field name and switching integer to float is harmless." | TSM enforces field types within shards; 3.x enforces schema conflicts per edition |
| "Waiting for a new shard migrates the type." | Only writes to future shards can use new rules; history keeps the old type |
| "Adding an optional tag is just like adding an optional field." | Tags alter point identity/series; fields do not |
| "`fill(0)` fixes missing data." | It only transforms query output and can skew statistics |
| "3 Flux rows means 3 points." | Flux organizes rows by `_field`; one multi-field point produces multiple rows |
| "Adding fields to a 3.x table is free." | Wide/sparse tables impact resources and queries and hit schema limits |
| "Swapping token/endpoint while keeping SQL/Flux works." | InfluxDB version dictates query language, client, and semantics |

### Exercise 1 — Spot the Schema Bug

Inspect these points:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200000000000
sensor,device_id=s01 temperature_c=25.5,battery_pct=92i 1704067260000000000
sensor,device_id=s01 temperature_c=26.0,battery_pct=91.5 1704067320000000000
```

**Question:** Which field risks conflict in 1.x/2.x TSM? **Answer:** `battery_pct`, shifting from integer `92i` to float `91.5` in the same measurement/shard. Use a new field `battery_pct_f64` or normalize cleanly upfront; `temperature_c` stays float throughout.

### Exercise 2 — Count Samples Correctly

In 5 minutes, a device sends 5 temperature points, of which only 2 include battery: 80% and 90%. **Question:** What is the average battery? **Answer:** **85%** across **2** real battery readings—not `(80 + 90)/5 = 34%`. Alerts must check **coverage** (2/5) and battery reporting cadence before concluding.

### Exercise 3 — Can You Backfill Past Humidity?

Last year's V1 data contains only temperature, with no other humidity source. **Answer:** You cannot create **true observed** humidity history. Leave it missing or store a separate estimated model with explicit provenance—never pass estimates off as raw observations.

### Exercise 4 — What Does an Optional Tag Affect?

Initially:

```text
cpu,host=web01 usage_pct=42.0 1704067200000000000
```

Later:

```text
cpu,host=web01,firmware=3.0 usage_pct=43.0 1704067200000000000
```

**Question:** Does this overwrite the old point in 1.x/2.x TSM? **Answer:** **No**, because the tag set differs even though measurement, field, and timestamp match. If firmware is metadata rarely filtered on, consider a field to avoid splitting series.

### Exercise 5 — Design a Safe Type-Migration Plan

Requirement: upgrade `temperature_f` to `temperature_c`, keeping 12-month dashboards on Cloud TSM 2.x with Telegraf. Minimal plan:

1. Preserve legacy `temperature_f` data and verify retention/backups.
2. Add the new `temperature_c` field or measurement, always float Celsius from the collector.
3. Provide a `(°F - 32) × 5/9` mapping to read historical values if needed.
4. Define a cutover timestamp and never double-count old and new points.
5. Compare samples and statistics over identical UTC ranges; verify alerts updated thresholds to °C.
6. Cut over dashboards/alerts only after reconciliation passes; keep rollback ready for a defined window.

---

## 12. Production Schema Modification Checklist

- [ ] Confirmed exact InfluxDB **product/edition/version**, retention, and query limits?
- [ ] Documented each field's **name, type, unit, semantics, optionality, source, and precision**?
- [ ] Clearly separated missing, query null, zero, false, not-applicable, and ingest errors?
- [ ] Checked existing field types across time/shards/partitions?
- [ ] Classified whether the change is **field addition**, **type change**, **unit change**, or **meaning change**?
- [ ] Selected a new field or new measurement for incompatible changes?
- [ ] Kept tag identity stable and avoided unnecessary high cardinality in TSM?
- [ ] Normalized payloads in Telegraf/gateway/SDK prior to writing?
- [ ] Tested queries across old points, new points, missing fields, zeros, and late arrivals?
- [ ] Checked `COUNT(field)`/coverage instead of blindly using `COUNT(*)` for all alerts?
- [ ] Verified historical data is still within retention, backed up, and backfill sources exist?
- [ ] Defined cutover timestamp, reconciliation criteria, and rollback path?

**Final principle:** A sound time-series schema is **one that can evolve while preserving the meaning of every observation**. Adding an optional field is usually low-risk; changing types or units requires a new contract and verified migration. Choose **honest nullable/missing representation**, consistent types from the write boundary, and explicit time/version filters when reading history.

## Official References

Consult the pages matching your running server version before modifying production systems:

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — field types, intra-shard constraints, and duplicate points.
2. [InfluxDB 1.x — FAQ: Can I change a field's data type?](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — limitations and workarounds for changing types.
3. [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — `SELECT`, `GROUP BY time`, and `fill()`.
4. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — field/tag/timestamp syntax and duplicate write rules.
5. [InfluxDB 2.x — Schema design best practices](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — fields/tags and cardinality.
6. [InfluxDB 2.x — Flux query](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — handling `_field`/`_value`.
7. [Flux — Pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — reshaping fields into columns.
8. [InfluxDB 2.x — Fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — `fill` does not create new time windows.
9. [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — optional fields, wide/sparse tables, and schema constraints.
10. [InfluxDB 3 Core — Troubleshoot write](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — write rejections from schema conflicts.
11. [InfluxDB Cloud Dedicated — Troubleshoot write](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/troubleshoot/) — schema conflicts per partition/product.
12. [Telegraf — Converter processor](https://docs.influxdata.com/telegraf/v1/processor-plugins/) and [Configure processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/) — converting types before writing.
