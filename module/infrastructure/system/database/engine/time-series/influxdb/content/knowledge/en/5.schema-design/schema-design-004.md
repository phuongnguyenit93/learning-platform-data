# Naming Conventions, Measurement Units, and Schema Versioning

## Why Does a Time-Series Schema Need an Explicit Contract?

Suppose three sensors all send temperature to InfluxDB. Device A writes `temp=27.5` in degrees Celsius, Device B writes `temperature=81.5` in degrees Fahrenheit, and Device C writes `temperature_mk=300650i` in milli-Kelvin. All three points are syntactically valid Line Protocol, yet a dashboard calling `mean()` over them will produce wrong results if units are unknown. The same happens when `cpu_usage=0.82` from an application is a **0–1 ratio**, while `usage=82` from Telegraf is a **0–100 percentage**.

Column names are part of the **data contract**. Renaming a column, changing units, changing numeric types, or swapping a **tag/field** role can break reports and alerts even while the database keeps accepting writes. Therefore, in module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, schema design must combine three axes:

1. **Naming** clearly identifies the subject, quantity, and query usage; simple enough for InfluxQL, Flux, and SQL.
2. **Units and data types** keep calculations, threshold comparisons, and Telegraf ingestion consistent.
3. **Schema versioning** records changes in data meaning and governs safe transitions for producers and consumers.

This lesson belongs to the **Schema Design** chapter. It uses InfluxDB Line Protocol for illustration; product choice, write APIs, query languages, and schema limits differ among **InfluxDB 1/2 (TSM)**, **InfluxDB 3 Core**, and **InfluxDB 3 Enterprise**.

### Learning Outcomes

Upon completing this lesson, learners can define a naming convention and unit table for CPU metrics, sensors, and events; clearly explain tags, fields, and time; classify schema changes as compatible or breaking; plan version upgrades with testing and rollback capability; and validate incoming data before building dashboards or alerts.

## 1. Start with the Data Contract, Then Choose Names

In **InfluxDB 1.x**, data typically lives under **database → retention policy → measurement**; in **InfluxDB 2 OSS**, **organization → bucket → measurement**; in **InfluxDB 3 Core/Enterprise**, **database → table**. All three ingest points of the form:

```text
<measurement_or_table>,<tag_key>=<tag_value> <field_key>=<value> <timestamp>
```

Standardized example for a sensor:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_v=3.74 1735689600000000000
```

| Component | Role | Recommended Convention |
|---|---|---|
| Database/bucket | Logical partition, permissions, and retention | `plant_metrics`, `prod_metrics`; stable names by environment and purpose |
| Measurement/table | Group of observations of the same kind | `environment`, `cpu`, `device_event` |
| Tag key | Identity/filter/group dimension | `device_id`, `site`, `host`, `env` |
| Tag value | **String** context value | `sensor-07`, `factory-a`, `prod` |
| Field key | Measured quantity or state | `temperature_c`, `humidity_pct`, `battery_v` |
| Field value | Strongly typed value | Float, integer, Boolean, or string per schema |
| Timestamp | Observation time | Unix epoch UTC, with precision declared separately in the write API |

**What to avoid:** `environment` is not the database name; `device_id` is the tag key and `sensor-07` is the tag value; `battery_v` is a voltage measurement field, not an identity tag; timestamp is not a substitute field. A point can have multiple fields, but only **one timestamp**.

### Process for Drafting a Measurement Contract

Before writing production data, answer all seven questions:

1. **What is the event/quantity?** CPU usage, environmental telemetry, or device events? One measurement should contain rows of similar meaning.
2. **What does one point correspond to?** One sample per host every 10 seconds, one reading per sensor every minute, or one event on state change?
3. **Which dimensions are frequently used in WHERE/GROUP BY?** Place them in appropriate tags, such as `site` and `device_id`.
4. **Which values vary and need calculations?** Place them in fields with explicit types and units.
5. **Is the timestamp event time or ingest time?** Document clock source, resolution, and late-point handling.
6. **Who are the consumers?** Dashboards, alerts, historical reports, backfill pipelines, SDKs?
7. **What constraints come from the InfluxDB generation?** TSM incurs series cardinality costs; InfluxDB 3 stores in tables/columns with different column limits and sorting traits.

## 2. Consistent Naming Conventions

### 2.1. A Cross-Generation Rule Set

We recommend **ASCII, lowercase, snake_case** names starting with a letter, using only `a-z`, `0-9`, and underscore `_`. This is a **team convention**, not a claim that every InfluxDB product permits only those characters. The benefit is names that work smoothly across **InfluxQL, Flux, and SQL**, require minimal escaping/quoting, and align cleanly with schema contracts.

| Component | Recommended Name | Avoid | Rationale |
|---|---|---|---|
| Database/bucket | `prod_metrics`, `lab_sensors` | `My DB!` | Fewer escaping issues and product-specific limits |
| Measurement/table | `cpu`, `environment`, `device_event` | `cpu-web-01`, `temperature_factory_a` | Do not embed tag values into names |
| Tag key | `host`, `device_id`, `region` | `HostName`, `site/region` | Single spelling, easy to query |
| Field key | `usage_user_pct`, `temperature_c`, `latency_ms` | `VALUE`, `temp`, `latency` | Clearly conveys quantity and unit |
| Categorical values | `prod`, `staging`, `warning` | Mixing `Production` and `production` | Tag values are case-sensitive |
| Timestamp | System column `time` | Adding a custom text field named `time` | Avoid colliding with the system timestamp column |

**One name, one meaning:** `host` must not mean machine hostname in Service A and Kubernetes namespace in Service B. If meanings differ, create distinct keys like `host` and `namespace`. Never use the same key as both a tag and a field in one measurement/table; InfluxDB 3 stores them in a **shared column namespace** and can reject writes due to conflicts.

### 2.2. Measurement/Table Names Describe Observation Groups

**Do not create a new measurement per host, device, day, or dynamic value.** Compare two approaches:

```text
# Hard to manage: host ID embedded in measurement name:
cpu_web_01 usage_pct=53.1
cpu_web_02 usage_pct=46.5

# Easy to filter/group: one measurement and a host tag:
cpu,host=web-01 usage_pct=53.1
cpu,host=web-02 usage_pct=46.5
```

With the second approach, you simply query `cpu` and filter by `host` or aggregate across hosts. Each measurement/table should serve **one observation type with a relatively uniform schema**. Dumping CPU, HTTP, temperature, and events into a single `metrics` table with hundreds of mostly-`null` columns creates a **wide/sparse schema**, increasing query effort and consuming extra resources in InfluxDB 3.

**Avoid generic names** like `data` or `value` for miscellaneous datasets lacking metadata. However, `value` is a reasonable field name when a table represents a **single quantity** with its own documented unit contract—for example, `ambient_temperature` with one `value` field and unit °C recorded in the catalog.

### 2.3. Tag Keys, Tags, and Varying Data

Classify by **read purpose**, **repetition**, and **cardinality**:

| Attribute | Tag or Field? | Rationale |
|---|---|---|
| `host`, `service`, `region`, `site` | Tag | Repeated lookup/grouping dimensions |
| `device_id` | Tag when per-device history is needed | Watch cardinality in TSM v1/v2 |
| `temperature_c`, `usage_user_pct`, `latency_ms` | Field | Varying numeric values needing statistics |
| Unique `request_id`/`trace_id` | Usually field on TSM; workload-dependent on v3 | Creates huge series counts as a tag in TSM |
| `status` | Tag **or** field, per contract | Tag for grouping a few labels; field when recorded as an observation outcome |
| Free-form `message` | String field | Unsuitable as a high-cardinality dimension |
| `schema_major` | Usually kept in catalog; tag only if direct filtering is truly needed | Adding a tag changes the series key and can produce a separate point |

In **InfluxDB 1/2 TSM**, tag values are indexed; `measurement + tag set` combinations form series keys. Many unique tag values raise cardinality and can pressure index/memory. **InfluxDB 3 Core** handles high-cardinality tags differently from TSM; still, overly wide rows, many tags, and column ordering impact storage/queries. Therefore, do not mechanically apply "high-value-count IDs can never be tags" across every version.

### 2.4. Special Characters, Keywords, and System Fields

InfluxDB Line Protocol provides escaping for spaces, commas, and equals signs. However, the more special characters you use, the more often SQL/InfluxQL requires quoting identifiers; for instance, `cpu-usage` may require `"cpu-usage"` in SQL. Column `time` is tied to system time, while words such as `SELECT`, `FROM`, and `GROUP` are SQL/InfluxQL keywords and should be avoided as field/tag names.

In **InfluxDB 3 Core**, naming documentation specifies rules for databases/tables and recommends **not starting names with an underscore** to avoid colliding with system namespaces. We adopt the team convention **`^[a-z][a-z0-9_]*$`** for common logical names and verify length/character limits against the **running product**; do not treat this regex as the sole accepted syntax of every InfluxDB version.

## 3. Units Are Part of the Schema, Not Just Dashboard Labels

### 3.1. Choose One Canonical Storage Unit per Field

Units belong in the **field contract** and must remain stable over time. Prefer SI units or familiar operational units and always document precision:

| Quantity | Suggested Field | Storage Unit | Valid Example | Convention to Document |
|---|---|---|---|---|
| Temperature | `temperature_c` | °C | `27.4` | °C is Celsius, not Kelvin |
| Relative humidity | `humidity_pct` | % | `61.0` | 0–100 scale, not 0–1 |
| CPU usage | `usage_user_pct` | % | `17.5` | 0–100; document per-core vs. aggregate semantics |
| Response latency | `latency_ms` | millisecond | `12.5` | Or `latency_seconds` for SI; pick one standard |
| Memory size | `memory_used_bytes` | byte | `67108864i` | Binary KiB/MiB differ from decimal kB/MB |
| Transfer rate | `throughput_bytes_per_s` | byte/second | `1048576.0` | Distinguish bytes/s from bits/s |
| Pressure | `pressure_pa` | pascal | `101325.0` | Do not mix kPa, hPa, bar |
| Voltage | `battery_v` | volt | `3.74` | Convert millivolts beforehand if needed |
| Power | `power_w` | watt | `240.0` | Do not mix watts and kW |
| Energy | `energy_wh` | watt-hour | `120.0` | Wh is energy, W is power |
| Error count | `error_total` | count | `12i` | Specify cumulative counter and reset handling |
| Status | `online` | Boolean (no physical unit) | `true` | Do not turn Boolean into string `"true"` |
| Concentration | `co2_ppm` | ppm | `840.0` | Specify ppm standard/conversion rules if needed |

Never infer units from value magnitude alone. `1000` could be **1000 ms**, **1000 µs**, **1000 bytes**, or **1000 kPa**; without a contract, alerts cannot be verified.

**Avoid suffixes like `mb`, `MB`, or `m` without a dictionary:** they are easily confused across megabit, megabyte, millibar, and meter. Use `bytes`/`bits`, `_ms`, `_seconds`, and `_pa`, and document the convention. If you choose **SI base units** instead of common suffixes (e.g., `duration_seconds` over `latency_ms`), apply them consistently from data source to dashboard.

### 3.2. Convert at the Ingest Boundary

Suppose a gateway receives temperature in °F, battery in millivolts, and time in microseconds. The pipeline should normalize to the canonical schema:

```text
# Sensor input (hypothetical payload):
temperature_f = 81.32
battery_mv    = 3740
sample_time_us = 1735689600000000

# Conversions:
temperature_c = (temperature_f - 32) * 5 / 9   # 27.4
battery_v     = battery_mv / 1000              # 3.74
sample_time_ns = sample_time_us * 1000          # 1735689600000000000
```

Canonical Line Protocol after transformation:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,battery_v=3.74 1735689600000000000
```

**Recommendation:** convert once in the collector/processor/SDK, alongside validation and error logging. Never leave unit conversions up to individual dashboards, which leads to conflicting versions of the same metric. If raw values must be preserved for auditing, use a **distinct field name explicitly indicating the raw unit**, such as `temperature_f_raw`, rather than overwriting `temperature_c`.

### 3.3. Precision and Rounding

Distinguish three concepts:

- **Sensor resolution**: e.g., a sensor reports in 0.1 °C increments.
- **Measurement accuracy**: e.g., ±0.5 °C error margin; adding more decimal places does not make a sensor more accurate.
- **Timestamp resolution**: e.g., sampling every 10 seconds; using nanosecond epochs does not give the data nanosecond information content.

Write data with the right types: `temperature_c=27.4` is float, `packets_total=42i` is signed integer, `ok=true` is Boolean, `state="running"` is string. When rounding, define rules and where rounding occurs; **do not repeatedly round across multiple conversions**, which accumulates error.

### 3.4. Metric Type Must Also Be Defined

Two fields with the same unit can still carry different semantics:

| Type | Examples | Interpretation and Alerting |
|---|---|---|
| **Gauge** | `temperature_c`, `memory_used_bytes` | Instantaneous value; can rise or fall |
| **Cumulative counter** | `http_requests_total`, `error_total` | Non-decreasing between resets; rate/delta must detect resets |
| **Computed rate** | `requests_per_s` | Average rate over a defined window |
| **Duration** | `latency_ms` | Elapsed time of an event/transaction; supports percentiles |
| **State** | `online=true` or `state="running"` | Categorical/Boolean value; do not arbitrarily average state strings |

For example, a counter going from 999 down to 3 after a restart **does not mean** "-996 errors" occurred in the interval. Rate calculations must handle resets. Writing deltas sometimes and cumulative totals other times into `http_requests_total` is a **semantic schema bug**, even when the integer type stays valid.

## 4. Timestamp and Event Conventions

Point timestamps must be defined explicitly in the contract:

| Property | Recommendation | Why It Matters |
|---|---|---|
| `timestamp_semantics` | `event_time` or `sample_time` | Offline sensors must preserve measurement time rather than resend time |
| `timestamp_timezone` | `UTC` | Prevents offset errors across timezones and DST |
| `timestamp_precision` | `ns`, `ms`, or `s` declared in the API | Prevents off-by-10^3, 10^6, or 10^9 errors |
| `clock_source` | NTP-synced device / Telegraf host clock | Identifies error sources |
| `late_data_policy` | Accept late arrivals within a bounded window | Prevents backfills from masquerading as live events |

Examples representing the same instant **2025-01-01T00:00:00Z**:

```text
# precision=s
environment,device_id=sensor-07 temperature_c=27.4 1735689600

# precision=ms
environment,device_id=sensor-07 temperature_c=27.4 1735689600000

# precision=ns
environment,device_id=sensor-07 temperature_c=27.4 1735689600000000000
```

Each line is an **alternative** example; do not send all three to the same database when demonstrating a single reading. The write API's `precision` parameter must match the integer at the end of Line Protocol. InfluxDB v1/v2 APIs commonly use `s`/`ms`/`us`/`ns`; InfluxDB 3 Core's native write API uses precision names such as `second`/`millisecond`/`microsecond`/`nanosecond` and can infer via `auto`. For reproducibility, **always declare precision explicitly** rather than guessing from digit count.

## 5. Schema Versioning: Data Contract Version vs. Server Version

**Schema version** is the version of the **data contract owned by the team**, such as `environment/2.0.0`. It is distinct from three other versions:

- **Server version**: InfluxDB OSS `2.10.x` or InfluxDB 3 Core `3.12.x`.
- **CLI/SDK version**: version of the client library or CLI calling the API.
- **Producer version**: sensor firmware, Telegraf agent, or application release.

Firmware `5.0.0` may continue emitting schema `environment/2.1.0`. Conversely, producer `1.6` might have to emit both `environment/1.x` and `environment/2.x` during migration. **Never infer schema version from server or firmware version.**

### 5.1. Proposed Versioning Policy Using Semantic Versioning

Teams can use `MAJOR.MINOR.PATCH` for **schema contracts** with clear release rules; this is a **recommended governance policy**, not an automatic InfluxDB feature:

| Change Type | Example | Proposed Bump | Deployment Strategy |
|---|---|---|---|
| Add **optional** field without altering old meanings | `battery_v` added to `environment` | **MINOR**: `1.2.0 → 1.3.0` | Keep old consumers working; verify new column |
| Update docs/definitions without changing data | Clarify accuracy notes, add examples | **PATCH**: `1.3.0 → 1.3.1` | Update catalog/docs; no data rewrite required |
| Rename field | `temp` → `temperature_c` | **MAJOR** if dropping old name | Maintain both names during transition or use a new table |
| Change **unit** while keeping field key | `latency_ms` changed from ms to seconds without renaming | **MAJOR, avoid** | Create `latency_seconds` or a new field; never mix units in the old field |
| Change field type | `error_total` float → integer | **MAJOR** | New field/table; guard against type errors and migrate data |
| Swap tag to field or vice versa | `device_id` tag → field | **MAJOR** | Changes identity/series semantics and queries |
| Change timestamp meaning | Ingest time → event time | **MAJOR** | Verified backfill/cutover |
| Change sampling frequency | 10s → 5s | MINOR or MAJOR depending on API/dashboards | Update sampling contract, retention, alerts, and inspect charts |

**No single rule fits every system:** even adding a field can break a consumer running `SELECT *` that expects a fixed column set. Judge compatibility against the published **consumer contract**, not merely whether InfluxDB accepts an extra column.

### 5.2. Where Should Schema Version Live?

Prefer a **catalog/manifest alongside source code** as the source of truth. Do not add `schema_version` to **every point** by default, as that bloats data and can change point identity if placed in a tag.

| Management Approach | When Appropriate | Caveats |
|---|---|---|
| **External manifest** (`schema_id`, `version`, fields, units, owner, effective date) | **Recommended default** | Reviewed with producers/consumers; does not alter series |
| Metadata in pipeline/producer telemetry | Debugging which collector versions are active | Distinguish producer version from schema version |
| `schema_major=2` as a **tag** | Consumers must isolate major versions via direct filtering | A new tag alters the **series key**; same-timestamp points become distinct points |
| `schema_version="2.1.0"` as a **string field** | Recording version alongside individual observations | Does not alter point identity; hard to use as a dimension in TSM |
| New table such as `environment_v2` | Heavy breaking changes requiring parallel operation | Dashboards/queries must target the right table; manage retention/backfill |

Never put a timestamp-like `schema_version=2026-12-07T12:34:56Z` tag on **every write**: it creates massive tag combinations, especially dangerous for TSM. On **InfluxDB 3**, splitting tables per version also increases query and migration work; weigh the goal rather than appending `_vN` for every minor release.

### 5.3. Sample Schema Contract (Not a Mandatory InfluxDB File)

The YAML sample below is a **team-managed specification** for review across applications, Telegraf, and dashboards. It is neither `module-info.json` syntax nor an InfluxDB server config:

```yaml
schema_id: telemetry.environment
schema_version: 2.0.0
owner: observability-team
effective_from_utc: "2026-12-07T00:00:00Z"
target:
  product: InfluxDB 3 Core
  database: plant_metrics
  table: environment
time:
  semantic: sample_time
  timezone: UTC
  precision: ns
  source: sensor_clock_synchronized
tags:
  device_id: {type: string, required: true}
  site: {type: string, required: true}
fields:
  temperature_c: {type: float64, unit: Cel, required: true}
  humidity_pct: {type: float64, unit: "%", range: [0, 100]}
  battery_v: {type: float64, unit: V, range: [0, 6]}
quality:
  missing: omit_field
  duplicate_points: reject_or_handle_before_write
  invalid_measurements: quarantine
compatibility:
  previous_schema: telemetry.environment/1.4.0
  dual_read_until: "2027-01-31T00:00:00Z"
```

Fields such as `range`, `required`, `duplicate_points`, and `invalid_measurements` are **pipeline/team validation rules**, not promises that InfluxDB enforces them automatically. You still need validators in the producer/collector, data-quality checks, and quarantine handling for rejected records. Under InfluxDB 3 Core's **implicit schema**, a new field can be created on first appearance; schema governance remains the team's responsibility.

## 6. Schema Evolution Across InfluxDB Generations

Several decisions depend on knowing the **exact deployment**. The table below summarizes common constraints:

| Aspect | InfluxDB 1/2 OSS (TSM) | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|---|
| Data grouping | Measurement in database/RP (v1) or bucket (v2) | Table in database | Table in database |
| Adding new fields | Schema-on-write; points with new fields extend data | **Implicit schema**: auto-creates table/columns from Line Protocol | **Implicit by default**, or **explicit** when database is created in a supporting mode |
| Locking field types | Within a TSM shard, **field type conflicts** reject mismatched writes; cross-shard nuances exist | Typed columns; mismatched types are rejected | Typed columns; explicit schema validates against declared table/columns |
| In-place rename / type change | Should not be treated as a risk-free migration | **Column changes are additive only; renaming, dropping, or changing existing column types via table update is not supported** | Same; requires a dedicated migration workflow |
| High-cardinality tags | Must evaluate **series cardinality** and index impact | Different engine from TSM; still watch tag count and schema width | Depends on version/storage mode and cluster config |
| Query languages | InfluxQL (v1), Flux and InfluxQL compatibility (v2) | SQL and InfluxQL | SQL and InfluxQL |

**Release-specific detail:** in InfluxDB 3 Core, current official documentation describes **implicit schema mode**: tables/columns are created via writes; Core does not support creating databases in `explicit schema mode`. With **InfluxDB 3 Enterprise 3.12+**, you can choose `explicit` at database creation to require pre-declaring tables/columns before writing; this mode **cannot be changed in place** after database creation. On older Enterprise versions or clusters below the required catalog feature level, verify availability. When modifying schemas, **only adding columns** is supported via table update; renaming or changing types requires a new column/table strategy and migration.

### 6.1. Tag Order in InfluxDB 3 Is an Early Design Decision

In **InfluxDB 3 Core**, schema design documentation states that **the first write to a table** establishes **physical column order**; prioritize tags frequently used in query filters. For example, if most queries filter `site` then `device_id`, consistently place those priority tags first on the initial write:

```text
environment,site=factory-a,device_id=sensor-07 temperature_c=27.4
```

Do not conflate this rule with the alphabetical tag-key sorting recommendation common in **TSM**. Optimization must match the **actual product and queries**, while the general rule remains keeping tag keys and field keys semantically consistent.

### 6.2. Prevent Unintended Schema Bloat

A buggy collector can emit `temp_sensor_001`, `temp_sensor_002`, ... as **new field keys**. In InfluxDB 3, these become **many columns**; overly wide/sparse tables increase cost and can hit **version/config column limits**. On TSM, dynamic schemas remain hard to aggregate and maintain.

**Better:** keep `temperature_c` as a **fixed field key** and place device identity in a **tag value** where appropriate:

```text
# Avoid creating dynamic fields per device
environment temp_sensor_001=27.4,temp_sensor_002=27.6

# Each device is a point with a stable schema
environment,device_id=sensor-001 temperature_c=27.4
environment,device_id=sensor-002 temperature_c=27.6
```

## 7. Upgrading Schemas Without Corrupting Historical Data

Suppose schema `environment/1.4.0` has `temp_f` (°F), while the new design uses `environment/2.0.0` with `temperature_c` (°C). **Changing units changes data meaning**; never start writing °C into the old `temp_f` field or blindly rename it while legacy dashboards still apply °F conversion formulas.

### 7.1. The "Expand → Migrate → Contract" Strategy

```mermaid
flowchart LR
    A["1. Contract v1 running"] --> B["2. Expand: add new field and verify"]
    B --> C["3. Controlled dual-read/dual-write"]
    C --> D["4. Backfill history, reconcile by time window"]
    D --> E["5. Switch dashboards, alerts, SDKs to v2"]
    E --> F["6. Deprecate old field after compatibility window"]
    F --> G["7. Monitor and publish new version"]
```

During the transition, producers can write **both old and new fields in the same point**, with the same source tags and timestamp, provided **both quantities genuinely measure the same event**:

```text
# Schema 1.x: old field
environment,device_id=sensor-07,site=factory-a temp_f=81.32 1735689600000000000

# During migration: one point holds both fields with explicit units
environment,device_id=sensor-07,site=factory-a temp_f=81.32,temperature_c=27.4 1735689660000000000

# After compatibility period: new field only
environment,device_id=sensor-07,site=factory-a temperature_c=27.5 1735689720000000000
```

**Do not rely on same-point overwrites to backfill fields like an SQL UPDATE.** In InfluxDB 1/2 TSM, field sets matching measurement/tag/timestamp merge, and overlapping field keys usually take the newer value. In **InfluxDB 3 Core**, colliding on point identity with the same field key can yield **non-deterministic overwrite behavior depending on write order**. For schema migrations requiring exact data, create an explicit target table/points, backfill and test in staging, and reconcile before switching reads.

### 7.2. When Must You Create a New Table?

Changing a field's type from `error_count=12.0` to `error_count=12i`, or changing identity structure from `device_id` as a field to a tag, **cannot be treated as a normal column addition** in InfluxDB 3. Consider:

- **A new field key** in the same table, if the tag set and observation semantics remain stable.
- **A new table** such as `environment_v2` if multiple components change, tag set/identity changes, or clean phase separation is needed.
- **A new database/bucket** if different retention policies, permissions, or environment isolation are needed. In particular, in InfluxDB 3 Core, a database's retention period is chosen at creation and **cannot be modified directly afterward**.

**Do not automatically create `_v2` just for an optional field addition**: that forces downstream consumers to union multiple tables unnecessarily. Balance compatibility, query complexity, backfill cost, and parallel maintenance duration.

### 7.3. Migration Verification Script with InfluxDB 3 SQL

Suppose table `environment` in database `plant_metrics` has dual-written both `temp_f` and `temperature_c`. Verification query in InfluxDB 3 Core/Enterprise:

```sql
-- Check deviation between old (°F) and new (°C) data.
SELECT
    time,
    device_id,
    site,
    temp_f,
    temperature_c,
    ABS(temperature_c - ((temp_f - 32.0) * 5.0 / 9.0)) AS delta_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND temp_f IS NOT NULL
  AND temperature_c IS NOT NULL
ORDER BY time DESC
LIMIT 100;
```

**Goal:** `delta_c` is smaller than the published rounding tolerance, e.g., `0.05 °C` if the pipeline rounds to two decimal places. This query only inspects points that have **both fields**; separately check the **missing rate** of the new field, otherwise dashboards could silently drop rows missed by this query.

For **InfluxDB 2 OSS/Flux**, the same check must work over `_measurement`, `_field`, and `_value`; do not send the SQL above to `/api/v2/query`. For **InfluxDB 1 OSS**, write InfluxQL or transform externally. Never reuse one migration script blindly across generations.

### 7.4. Schema Rollout Checklist

1. **Define the change:** document old/new schemas, semantics, types, units, tag identity, timestamps, and owner.
2. **Identify consumers:** queries, dashboards, alert thresholds, scheduled tasks/Telegraf processors, SDKs, ETLs, and downstream reports.
3. **Set version:** major/minor/patch per policy, effective timestamp, and parallel support window.
4. **Test in staging:** write and read back sample points on the exact target InfluxDB product/version; verify field type conflicts and reserved names.
5. **Intentional dual-write/dual-read:** avoid duplicating events or changing series keys unintentionally; compare both values and coverage.
6. **Controlled backfill:** verify exact timestamps, retention boundaries, rollback plan, and avoid v3 non-deterministic overwrites.
7. **Cut over:** update dashboards, alerts, and team docs; monitor write/query errors and data-quality metrics.
8. **Retire old contract:** after the compatibility window, stop emitting and mark deprecated; drop old columns/data only via product-supported procedures.

## 8. Connecting Conventions to Telegraf and Alerting

Telegraf supplies default measurement/tag/field names per plugin rather than enforcing your project's naming convention. For example, the CPU plugin may emit `usage_user`, meaning **CPU percentage**; under your team contract, you may normalize it to `usage_user_pct` in a processor/collector step if that is your standard name. What matters is that every CPU source goes through the **same mapping**; never let a single host emit a divergent name that dashboards skip.

Pipeline flow:

```text
Telegraf input / SDK / gateway
    -> parse source payload + identify firmware/producer version
    -> validate required tags, field types, bounds, and timestamp
    -> normalize names + convert units into canonical schema
    -> write to InfluxDB (right API for 1.x / 2 OSS / 3 Core/Enterprise)
    -> query/record schema_version and data-quality metrics
    -> dashboards / alerts read normalized data
```

Recommended validations at source/collector:

| Check | Example | Action on Failure |
|---|---|---|
| Required tag | Missing `device_id` or `site` | Reject/quarantine with reason; never fabricate dummy IDs |
| Type | `temperature_c="27.4"` is string instead of float | Parse/validate at boundary if valid; never feed strings into numeric columns |
| Unit | Source sends °F for field named `temperature_c` | Convert per source schema; if unit unknown, quarantine |
| Range | `humidity_pct=172` | Flag anomaly; physical/device bounds belong in the contract |
| Timestamp | Hours in the future or too old | Quarantine/log; avoid silently "fixing" with now() |
| Duplicate identity | Two events share tags and timestamp | Define event identity clearly; do not expect a `event_id` field alone to separate points |
| Unknown field | Misspelled `temprature_c` | Catch before v3 implicit schema creates a new column |

### Example of a False Alert Caused by a Unit Change

Operations has an alert threshold **temperature greater than 35 °C**. If a new producer sends `95` (°F) into `temperature_c`, the alert falsely triggers at 95 °C; if the dashboard converts from °F while the alert does not, the two disagree.

The solution is storing **`temperature_c=35.0`**, declaring the `35 °C` threshold in the same unit, and testing `95 °F → 35 °C` conversion before switching sources. If humidity alerts below `30%`, `humidity_pct=0.28` does not equal 28%; formally standardize on `28.0` on a 0–100 scale.

## 9. Hands-On Design Examples for Three Schemas

### 9.1. Server Metrics

```text
cpu,env=prod,host=web-01,region=ap-southeast-1 usage_user_pct=17.4,usage_system_pct=5.8 1735689600000000000
memory,env=prod,host=web-01,region=ap-southeast-1 used_bytes=67108864i,total_bytes=134217728i 1735689600000000000
```

- `cpu` and `memory` are two separate quantity groups sharing `env`, `host`, and `region` tags for correlation.
- `usage_user_pct` and `usage_system_pct` are both on a **0–100 scale**; `used_bytes` and `total_bytes` are integer bytes.
- If a dashboard computes RAM percentage from these two fields, handle samples where `total_bytes=0` or a field is missing; do not assume every host reports at the exact same timestamp.

### 9.2. Environmental Sensors

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_v=3.74 1735689600000000000
```

- `device_id` and `site` are tags for querying history per device/site.
- Physical measurements are fields with unit suffixes.
- Timestamp is the sensor measurement time in **UTC**, not the time the server received a buffered batch after a network outage.

### 9.3. Device Events

```text
device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",battery_v=3.2,active=true 1735689600000000000
```

Events can include tag `severity` because it has few categories and is commonly filtered; `code` is a string field in this example. If grouping by `code` continuously is needed, evaluate promoting it to a tag based on cardinality and engine. **Two events with the same measurement, tag set, and timestamp can collide on point identity**; changing only `code` in the field does not make them two distinct points. If preserving every event is a strict requirement, add an event identification strategy matching the model and timestamp precision, then verify on the target engine.

## 10. Schema Contract Exercise

Given unnormalized data:

```text
SENSOR_A,site=FactoryA TEMP=77.0 1735689600
SENSOR_B,site=FactoryA temperature=298.15 1735689600
cpu_web01 usage=0.83
http_request,service=payments duration=1200i,status=500i
```

Assume **SENSOR_A measures °F**, **SENSOR_B measures Kelvin**, `usage=0.83` is a 0–1 ratio, and `duration=1200i` is in microseconds. Answer:

1. Propose canonical measurement/table, tag keys, and field keys so both sensors can be read as the same quantity.
2. Convert both sensors' values to °C and write an illustrative Line Protocol line with precision `s` for each sensor.
3. Normalize CPU usage and request duration: what field names and converted values should be used?
4. When legacy dashboards query `usage`, how should renaming the field to `usage_pct` be versioned? Which consumers must be checked?

**Suggested solution:**

```text
# Set precision=s on the write API for the two 1735689600 timestamps.
environment,device_id=sensor-a,site=factory-a temperature_c=25.0 1735689600
environment,device_id=sensor-b,site=factory-a temperature_c=25.0 1735689600

# Ratio 0.83 -> 83%:
cpu,host=web-01 usage_pct=83.0

# 1200 microseconds -> 1.2 milliseconds:
http_request,service=payments duration_ms=1.2,status_code=500i
```

- Both sensors measure **25 °C** because `(77 - 32) × 5/9 = 25` and `298.15 - 273.15 = 25`.
- `status_code=500i` is an **integer field** in the example. To group by status code, consider a (string) tag in a separate schema; never silently change its role.
- When `usage` changes to `usage_pct`, legacy dashboards/alerts reading `usage` will lose data. Use a compatibility strategy (dual-write or transform) and bump **MAJOR** when dropping the old name; inspect dashboards, alerts, ETLs, SDKs, and query consumers.

## 11. Pre-Release Schema Checklist

| Question | Passing Criterion |
|---|---|
| Are names consistent? | Unambiguous lowercase/snake_case names, no embedded host/date, no keyword collisions |
| Are units consistent? | Each field has a standard unit, scale, and documented conversion formula |
| Are field types stable? | Explicit float/int/bool/string types, zero write type conflicts |
| Are tags appropriate? | Useful for filtering/grouping, avoiding high cardinality on TSM; avoiding wide/sparse tables on v3 |
| Is timestamp semantics clear? | Event/sample time, UTC, precision, clock source, and late-data policy |
| Is schema version managed? | Manifest, owner, effective date, and migration/deprecation plan |
| Do consumers read correctly? | Dashboards, alerts, ETLs, Telegraf, and SDKs pass value/unit smoke tests |
| Has the target product been verified? | Explicitly names InfluxDB 1/2/3, Core/Enterprise/Cloud, and matching API/language |
| Is rollback possible? | Defined dual-read/write window, old/new mapping, and verified backfill |

**Takeaway:** naming conventions let you ask the right questions, measurement units make calculations accurate, and schema versioning keeps data evolution **under control**. A good schema preserves point meaning across applications, Telegraf, InfluxDB, dashboards, and alerts—not merely satisfying the Line Protocol parser.

## Official Product References

1. [InfluxDB 1 OSS — Schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — measurements, series, tags/fields, cardinality, and naming guidelines for TSM.
2. [InfluxDB 2 OSS — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — choosing measurements/tags/fields for query patterns and indexing.
3. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary keys, wide/sparse schemas, tag ordering, and naming.
4. [InfluxDB 3 Core — Naming restrictions](https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/) — database/table naming limits and reserved keywords.
5. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — types, timestamps, escaping, and point examples.
6. [InfluxDB 3 Core — Add columns to a table](https://docs.influxdata.com/influxdb3/core/admin/tables/update/) — **add-column-only** updates, no in-place renames or type changes.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — explicit schema mode in Enterprise 3.12+, column declarations, and differences from Core.
