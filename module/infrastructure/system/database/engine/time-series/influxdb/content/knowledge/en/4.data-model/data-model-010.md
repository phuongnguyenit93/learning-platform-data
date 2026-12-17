# Schema-on-write, type inference, and data type conflicts

> **Chapter:** Data Model. **Scope:** Designing time-series data for metrics, sensors, and events in InfluxDB, emphasizing write-time type inference and preventing type errors. Labs use **InfluxDB OSS 1.8.x**, the `influx` CLI, and **InfluxQL**. When comparing with InfluxDB 2.x and InfluxDB 3.x, differences are noted per generation; do not run 1.x admin commands on other versions.

## 1. Objectives and real-world problem

A sensor initially sends temperature `temperature_c=28.6`, then after a firmware update sends `temperature_c="28.6"`. A network agent sends `bytes_recv=9000i`, but an intermediate pipeline turns it into `bytes_recv=9000`. An event team uses `status` as a **tag** in v1 of a service and as a **field** in v2. All three look like minor changes, yet they can cause writes to be rejected, produce hard-to-query data, or skew statistics.

Core takeaway: **InfluxDB can create schemas as data is written without declaring every table upfront, yet that does not mean any write with any type is valid.** Line protocol carries measurement, tags, fields, timestamp, and the type of each field value. Once the first point is accepted, subsequent writes must obey the engine's type consistency rules.

After this lesson, you can:

1. Explain **schema-on-write**, when schemas form, and how it differs from inferring schemas only at read time (*schema-on-read*).
2. Parse line protocol and identify **float, integer, boolean, string, tag string, and timestamp** types inferred by InfluxDB from a point.
3. Explain the exact scope of **field type conflict in InfluxDB OSS 1.x**, specifically consistency within a **measurement and shard**; contrast with table schemas in InfluxDB 3.
4. Practice intentionally triggering a type conflict, reading error messages, inspecting schemas with InfluxQL, and rewriting normalized points.
5. Design data contracts between applications, sensors/Telegraf, and InfluxDB; prevent drift, dropped points, high cardinality, and unit mix-ups.

## 2. What is schema-on-write?

### 2.1. Schemas do not always need upfront declaration

In traditional relational databases, you usually run `CREATE TABLE` declaring columns and types before `INSERT`. In InfluxDB, an application can send **line protocol** to the ingest endpoint; the system parses measurement/table, tags, fields, and data types from the incoming record, creating or extending the logical structure according to version rules.

InfluxDB line protocol example:

```text
sensor,device=thermo-01,site=hcm temperature_c=28.6,battery_pct=92i,online=true 1735689600000000000
```

Here:

- `sensor`: **measurement**, representing a group of measurements.
- `device=thermo-01` and `site=hcm`: **tags**; both keys and values are strings used to select/group series.
- `temperature_c=28.6`: **float** field.
- `battery_pct=92i`: **64-bit integer** field in InfluxDB 1.x.
- `online=true`: **boolean** field.
- `1735689600000000000`: Unix nanoseconds **timestamp**, equal to `2025-01-01T00:00:00Z`.

Measurement and field names do not need to be pre-declared in a separate DDL script for the 1.x lab. Once written successfully, names and types can be inspected via `SHOW MEASUREMENTS`, `SHOW FIELD KEYS`, and `SHOW TAG KEYS`.

### 2.2. "Flexible" does not mean "schemaless"

Schema-on-write is a **write-time contract**: data types and roles are determined from incoming records and enforced prior to persistence. New writes can usually **add new fields** without running DDL to alter the measurement, whereas **changing an existing field's type** is constrained.

```mermaid
flowchart TD
    A["Application / sensor / Telegraf"] --> B["Build line protocol"]
    B --> C["Parse and identify measurement, tags, fields, timestamp"]
    C --> D{"Valid syntax, types, and existing schema?"}
    D -->|Yes| E["Write point to time-series storage"]
    E --> F["Query via InfluxQL / Flux / SQL per version"]
    D -->|No| G["Return write error / reject partial or full batch"]
    G --> H["Normalize producer, fix schema/field, controlled retry"]
```

**Comparison with schema-on-read:** A raw file store can persist bytes first and interpret columns or types at query time. In InfluxDB, **parsing and type validation happen at ingest**; reading later cannot arbitrarily treat `"28.6"` as numeric simply because the string looks like a number. Query languages offer limited casting syntax, which never substitutes for a clean schema contract on write.

In production systems, maintain an explicit **schema contract** in your repository or pipeline specs: measurement names, metric meanings, tags, fields, types, units, null rules, timestamp precision, cadence, and producer versions. InfluxDB cannot inherently know that `temperature_c` must be Celsius or that `errors_total` is a cumulative counter.

### 2.3. Units and semantics are not data types

| Value | Writable type | Semantics requiring governance outside parser |
|---|---|---|
| `temperature_c=28.6` | float | Temperature in °C, a gauge |
| `requests_total=9000i` | integer | Cumulative counter since process start |
| `requests_per_second=14.2` | float | Derived rate over a specific window |
| `door_open=true` | boolean | Open state, not necessarily an edge event |
| `release="v2.1.0"` | string | Deployment release, not a floating-point number |
| `status_code=503i` | integer | Status code; should not be averaged |

A field with a stable type can still **change semantics** (e.g., °C switched to °F while keeping `temperature_c`): InfluxDB accepts the writes, yet analytics and operations break. Thus **correct data type is necessary, not sufficient**, for data quality.

## 3. Type inference from line protocol in InfluxDB 1.x

Simplified syntax:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Measurement, tag set, and field set are separated by **unescaped** spaces. Commas separate tags or fields; timestamp is optional on ingest (if omitted, the server uses receive time). When present, the v1 API interprets timestamps as **nanoseconds** by default unless `precision` specifies another unit.

### 3.1. Identical-looking numbers can be two different types

| Field value in 1.x line protocol | Actual type | Explanation |
|---|---|---|
| `28` | float | Numbers without `i` suffix default to float |
| `28.0` | float | Decimal float |
| `2.8e1` | float | Scientific notation |
| `28i` | integer | Mandatory `i` suffix for 64-bit signed integer in 1.x |
| `true` or `false` | boolean | Unquoted |
| `"true"` | string | Literal text `"true"`, **not** boolean |
| `"28"` | string | Literal text `"28"`, **not** numeric |
| `site=hcm` in **tag set** | string | Tag values are always strings |
| `status=200` in **field set** | float | Looks like an integer status code, parsed as float |
| `status=200i` in **field set** | integer | Status code stored as integer |

Same field name, different types:

```text
machine,host=edge-01 cpu_percent=75 1735689600000000000
machine,host=edge-01 cpu_percent=75i 1735689660000000000
```

The first point declares `cpu_percent` as **float**; the second declares it as **integer**. On InfluxDB OSS 1.x, if both timestamps fall into the same shard, the second write is rejected with a **field type conflict** error. The fact that the first float mathematically equals a whole number (`75.0`) does not make the parser convert types automatically.

### 3.2. Booleans, strings, and character escaping

```text
device_state,device=thermo-01 online=true,status="ok" 1735689600000000000
device_state,device=thermo-01 online="true",status="ok" 1735689600000000000
```

The first writes `online` as boolean, the second as string. They behave differently in queries and collide within the same shard.

When measurements, tag keys/values, or field keys contain spaces, commas, or equals signs, escape them per line protocol rules. Example:

```text
device\ room,device=thermo-01,site=ho\ chi\ minh temperature_c=29.1,note="sensor calibrated" 1735689600000000000
```

Measurement name is `device room`; tag `site` has value `ho chi minh`; string field `note` is wrapped in double quotes. **Never wrap measurement names or tag values in double quotes to "force string type"**: escaping syntax, tag parsing, and double quotes for *string field values* are three distinct mechanisms.

A point must carry **at least one field**. Fields can be added incrementally, and a point need not include every field ever seen in the measurement. Line protocol does not support SQL-style `null` field values; when a sensor omits a reading, normally **omit the field** or attach a dedicated status/quality field rather than sending `"null"` hoping numeric aggregates will understand.

### 3.3. Timestamps also have an implicit "type": precision

`1735689600000000000` has 19 digits and parses as Unix nanoseconds in the example. If an application sends `1735689600` (Unix seconds) **without** setting `precision=s` on the v1 HTTP API, InfluxDB defaults to nanoseconds, placing the point around **1970** or rejecting it via retention policies.

This is a **timestamp unit error**, not a field type error. It causes `SELECT WHERE time >= now() - 1h` to return empty even when writes succeed. Standardize UTC, precision, and producer clock synchronization. If server receive time is acceptable, you can omit the timestamp, yet never treat receive time as actual event time for delayed data.

## 4. Field type conflict in InfluxDB OSS 1.x: a very specific scope

### 4.1. Exact rule: measurement + field key + shard

In **InfluxDB OSS 1.x** (TSM engine), a field key within the same measurement cannot have two different types **inside the same shard**. Example:

```text
sensor,device=d-01 temperature_c=28.5 1735689600000000000
sensor,device=d-02 temperature_c=29i 1735689660000000000
```

Even though `device` differs, both write field `temperature_c` in measurement `sensor`. With timestamps one minute apart in the same shard, the second write **conflicts** because `28.5` is float while `29i` is integer. Adding tags, changing hosts, or raising cardinality **does not bypass** the type error.

The scope of the rule is **the same shard**, not "forever across the database." Two shards covering different time ranges can contain the same field key with different types. That does not make the schema healthy: cross-shard queries become unpredictable or awkward because points have mixed types. Never rely on crossing shard boundaries as a production "migration strategy."

```mermaid
flowchart LR
    A["sensor.temperature_c"] --> B["Shard group A<br/>2025-01-01"]
    A --> C["Shard group B<br/>2025-01-08"]
    B --> D["float: 28.5, 29.1"]
    B --> E["integer 29i → conflict"]
    C --> F["Can hold a different type in 1.x"]
    F --> G["Risk of inconsistent multi-shard queries"]
```

**Tags and fields have distinct roles.** Tag values are always strings and indexed for filtering/grouping series; field values are typed and hold measurements. Avoid using the same key name for both a tag and a field in one measurement. In InfluxDB 1.x, duplicate key names make queries emit extra `_1`-suffixed columns requiring `::tag` / `::field` qualifiers; in InfluxDB 3 Core, tags and fields share table column names and role collisions can be rejected. Separate names upfront to reduce risk.

### 4.2. Other symptoms often mistaken for type conflicts

| Symptom | Root cause | How to tell apart |
|---|---|---|
| `field type conflict` | A field key already exists with a different type in the same shard | Error typically names measurement, field, incoming type, and existing type |
| `unable to parse ...` | Invalid line protocol syntax/escaping/value | Inspect spaces, commas, quotes, and special characters |
| Point invisible despite write success | Wrong timestamp precision or wrong database/RP | Check HTTP response, default RP, and time filters |
| `partial write` | Some points in a batch were rejected | Inspect response body and dropped count; never assume full-batch success |
| Value overwritten or fields merged | **Same measurement + tag set + timestamp** | InfluxDB 1.x merges field sets; duplicate keys take newer values |
| Query returns null or misses old points | Field absent at that timestamp or type-filtered across shards | Inspect `SHOW FIELD KEYS`, time range, and data types |
| High cardinality, slow ingest | Tag has too many unique values | Audit tag design, not a field type error |

**Duplicate points are not type conflicts:** In InfluxDB 1.x, writing identical measurement, tag set, and timestamp merges fields, taking the newer value on matching keys. This never converts strings to floats or bypasses type constraints. For instance, an `event_id` **field** does not force each event into a separate point when timestamp and tag set match.

### 4.3. Inspecting existing schemas in InfluxQL

In InfluxDB 1.x, run:

```sql
SHOW MEASUREMENTS ON "schema_lab"
SHOW FIELD KEYS ON "schema_lab" FROM "sensor"
SHOW TAG KEYS ON "schema_lab" FROM "sensor"
SHOW SERIES ON "schema_lab" FROM "sensor" LIMIT 10
SHOW SHARDS
```

`SHOW FIELD KEYS` shows recorded types per field. If a measurement holds different types for the same field **across different shards**, output lists multiple type rows for that field. Do not misread `SHOW FIELD KEYS` as a single database-wide historical type constraint.

When a field has differing types across shards, plain `SELECT *` follows precedence/coercion rules and **may omit values** unexpectedly. InfluxQL 1.x supports `"field"::float`, `"field"::integer`, `"field"::string`, or `"field"::boolean` to select values of a specific type; **direct casting works between float and integer**, not turning arbitrary strings into numbers. Casting inside `SELECT` **does not alter stored point types**.

## 5. Controlled lab: succeed, trigger error, remediate

**Lab scope:** InfluxDB OSS **1.8.x** at `http://localhost:8086`, `influx` **v1.x** CLI installed with database creation privileges. InfluxQL commands below target the v1.x CLI, entered **one statement per line** (do not paste comment lines if the client rejects them). Never run lab commands against production databases.

To keep examples runnable after 2025, we use fixed `2025-01-01` timestamps and a retention policy with **`DURATION INF`**; avoid short 7-day RPs where historical points would already be expired. All lab samples are minutes apart, landing in the **same shard** by default.

### 5.1. Create a dedicated database and RP

From the OS shell:

```bash
influx -precision rfc3339
```

Inside the CLI:

```sql
CREATE DATABASE "schema_lab"
USE "schema_lab"
CREATE RETENTION POLICY "lab_infinite" ON "schema_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "schema_lab"
```

Expected output: `lab_infinite` has `default=true` and infinite duration; RP `autogen` may also exist depending on config. On single-node InfluxDB OSS 1.x, `REPLICATION 1` does not provide HA.

### 5.2. Write valid data: schema forms automatically

Run sequentially:

```sql
INSERT sensor,device=d-01,site=hcm temperature_c=28.5,battery_pct=90i,online=true 1735689600000000000
INSERT sensor,device=d-01,site=hcm temperature_c=29.1,battery_pct=89i,online=true 1735689660000000000
INSERT sensor,device=d-02,site=hcm temperature_c=27.0,battery_pct=95i,online=false 1735689720000000000
INSERT sensor,device=d-02,site=hcm temperature_c=27.6,battery_pct=94i,online=true 1735689780000000000
```

All entries use float `temperature_c`, integer `battery_pct`, and boolean `online`. Tags `device` and `site` are strings, even in cases where tags look numeric.

Verify schema and points:

```sql
SHOW FIELD KEYS FROM "sensor"
SHOW TAG KEYS FROM "sensor"
SELECT "temperature_c", "battery_pct", "online" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC
```

Expected output: `SHOW FIELD KEYS` shows `temperature_c : float`, `battery_pct : integer`, `online : boolean`; `SHOW TAG KEYS` lists `device` and `site`. The `SELECT` query returns the written historical samples. If empty, verify the `USE`d database, RP, and timestamp bounds before assuming write failure.

### 5.3. Intentionally trigger `field type conflict`

**Only in the lab database**, run:

```sql
INSERT sensor,device=d-03,site=hcm temperature_c=30i 1735689840000000000
```

The new point uses `30i` → integer, yet `temperature_c` in `sensor` is already float. On 1.8.x in the same shard, expected output is an error similar to:

```text
ERR: {"error":"partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type int64, already exists as type float ..."}
```

This is an **illustrative error format**, not an exact string guarantee: CLI/API patch releases vary wording and may include `dropped=N`. The mistyped write **does not coerce integer to float**; changing `device=d-03` does not resolve it either.

Verify the rejected point did not persist:

```sql
SELECT "temperature_c" FROM "lab_infinite"."sensor" WHERE "device" = 'd-03' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:10:00Z'
```

### 5.4. Fix the producer: write the matching type

Replace `30i` with `30.0` at the same timestamp:

```sql
INSERT sensor,device=d-03,site=hcm temperature_c=30.0 1735689840000000000
```

Now the field type matches. Add **new fields** `firmware` (string) and `signal_dbm` (integer):

```sql
INSERT sensor,device=d-01,site=hcm temperature_c=29.4,signal_dbm=-67i,firmware="2.1.0" 1735689900000000000
```

This shows schema evolution by **adding fields**; older points lack `signal_dbm` and `firmware`, so querying the whole window shows null/empty cells on historical rows. Never assume historical rows default to `signal_dbm=0`.

```sql
SHOW FIELD KEYS FROM "sensor"
SELECT "temperature_c", "signal_dbm", "firmware" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:06:00Z'
```

Expected output: `firmware : string`, `signal_dbm : integer`, `temperature_c : float`. If a sensor vendor emits `temperature_c="30.0"`, normalize **upstream/in a transform** to `temperature_c=30.0` before retrying rather than hoping the database infers numeric types inside quotes.

### 5.5. Verify via HTTP API v1

From a **Bash shell**, send a properly typed point to the explicit RP:

```bash
curl -i -XPOST 'http://localhost:8086/write?db=schema_lab&rp=lab_infinite' \
  --data-binary 'sensor,device=d-04,site=hcm temperature_c=26.7,battery_pct=88i 1735689960000000000'
```

On unauthenticated lab InfluxDB 1.x, successful writes typically return **HTTP 204 No Content**. On authenticated instances, supply proper credentials; never log plaintext passwords/tokens.

Next, test **one** mistyped point via the API to inspect error status/body (do not bundle it with valid points):

```bash
curl -i -XPOST 'http://localhost:8086/write?db=schema_lab&rp=lab_infinite' \
  --data-binary 'sensor,device=d-05,site=hcm temperature_c="26.7" 1735690020000000000'
```

Because this is a string instead of float, expect **HTTP 400** detailing the type conflict (exact text varies by release). Isolating the request simplifies verification. In multi-line batches, one failure triggers `partial write`: never blindly retry entire batches indefinitely, as valid lines may already have persisted.

### 5.6. Meaningful vs. meaningless InfluxQL queries

```sql
SELECT MEAN("temperature_c") AS "avg_temp" FROM "lab_infinite"."sensor" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:07:00Z' GROUP BY "device"
SELECT LAST("firmware") FROM "lab_infinite"."sensor" WHERE "device" = 'd-01' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:07:00Z'
```

`MEAN("temperature_c")` makes sense because temperature is float. `firmware` is a string, so use `LAST` to read the latest value in range rather than `MEAN("firmware")` or coercing firmware to float. Integer `battery_pct` supports `MEAN` numerically, while **units and aggregate validity** remain the designer's responsibility.

## 6. Differences across InfluxDB generations

Always check the exact **deployed product and version** before writing admin scripts or handling schema errors.

| Criterion | InfluxDB OSS 1.x (lab) | InfluxDB 2.x using TSM | InfluxDB 3 Core |
|---|---|---|---|
| Organization | Database + retention policy + measurement | Organization + bucket + measurement | Database + table/measurement, table schema created on write |
| Writing data | Line protocol via `/write`; v1 CLI `INSERT` | Line protocol via `/api/v2/write` or matching clients | Line protocol and supported 3.x APIs/CLI |
| Common field types | Float, signed integer, boolean, string | Float, integer, unsigned integer, boolean, string (per 2.x line protocol) | Tag/field columns with 3.x types and schema rules |
| Key schema rule | Field types consistent within **a measurement/shard**; can differ across shards | Must still satisfy bucket/series field type constraints; verify exact 2.x rules | First write shapes table schema; later writes checked against existing **column types/roles** |
| Recommended query language | InfluxQL | Flux/InfluxQL depending on API, features, deployment | SQL/InfluxQL per 3.x edition/product support |
| What never to assume | `SELECT` auto-fixes all cross-shard conflicts | Copy v1 RP/CLI commands verbatim to 2.x buckets | Rely on 1.x TSM "new shard allows new type" rule |

### 6.1. InfluxDB 1.x: per-shard type conflicts

Within one measurement/shard, switching `value=3.2` (float) to `value=3i` (integer) errors. A different shard may accept the new type, yielding mixed historical data. This is a **TSM 1.x engine trait** to watch for when reading old data or debugging errors—never treat it as a migration mechanism.

### 6.2. InfluxDB 2.x: buckets and write-time type checking

InfluxDB 2.x continues ingesting line protocol and enforcing types; TSM-backed deployments enforce bucket/series type rules on write. However, retention/bucket config, org structure, endpoints, auth, and query languages **differ from the 1.x lab**. Check docs for your exact 2.x build rather than carrying over `CREATE RETENTION POLICY` or v1 CLI `INSERT`. In 2.x, line protocol also supports **unsigned integers** (`u` suffix), so do not treat the 1.x lab's type list as exhaustive across versions.

### 6.3. InfluxDB 3: table schema established on first write

**InfluxDB 3 Core** documentation calls this schema-on-write: the first write can create the database, table, and schema; later writes are **validated against existing schema**, while validly adding new tag/field columns. Once a column type is fixed, you cannot send strings expecting automatic float coercion. InfluxDB 3 also prevents reusing the same name for a tag and field in one table due to **column conflicts**.

In InfluxDB 3, never assume a same-named field can switch types merely because its timestamp falls into another time partition. Validation follows 3.x table/column schemas, unlike OSS 1.x's per-shard rules. Consult Core/Enterprise/Cloud docs for exact API syntax, auth, database creation, and column limits.

**Cross-generation lesson:** Regardless of engine, declaring **stable field types, names, and units at the producer** remains the most effective way to prevent rejected writes, broken dashboards, and upgrade friction.

## 7. Preventing errors from applications, sensors, and Telegraf

### 7.1. Establish a schema contract before deployment

Example contract for measurement `sensor`:

| Component | Name | Type/value | Rule |
|---|---|---|---|
| Measurement | `sensor` | String identifier | Unified device/metric group |
| Tag | `device` | Device identifier string | Mandatory, bounded/controlled device set |
| Tag | `site` | Location string | Normalized `hcm`, `hn`, never arbitrary free text |
| Field | `temperature_c` | Float | Celsius; reject or flag missing if unreadable |
| Field | `battery_pct` | Integer | 0–100; normalize from JSON; use `i` in 1.x line protocol |
| Field | `online` | Boolean | `true`/`false`, never `"true"` |
| Field | `firmware` | String | E.g., `"2.1.0"`; never convert to float |
| Timestamp | `time` | Unix ns or declared API precision | UTC with synchronized clocks |

Pair the schema contract with **versioned producer mappings**, e.g., `firmware_v2` or `temperature_f` when semantics/units truly change. Introduce a new field on intentional type changes; when renaming fields across services, plan a transition phase and update dashboards, alerts, and CQs/downsampling.

### 7.2. Normalize before encoding line protocol

Suppose an application receives JSON:

```json
{
  "device": "d-07",
  "site": "hcm",
  "temperature_c": "29.4",
  "battery_pct": 87.0,
  "online": "true"
}
```

This JSON holds a **string for temperature**, a **float-formatted number for battery**, and a **string for online status**. Naive conversion to line protocol would emit `temperature_c="29.4"` or `online="true"`. Validate upfront:

1. Parse `temperature_c` into a **finite number**, validate reasonable bounds, encode as `29.4` (float).
2. Verify `battery_pct` is an integer in `[0,100]`, encode as `87i` (1.x integer); never truncate `87.9` to `87` without explicit rounding rules.
3. Convert whitelisted status strings (`"true"`, `"false"`) to true booleans `true/false`; reject or route invalid strings to ingest error queues.
4. Normalize `device`, `site` tags, and timestamps to target formats.

Normalized point:

```text
sensor,device=d-07,site=hcm temperature_c=29.4,battery_pct=87i,online=true 1735690080000000000
```

When a sensor omits a field, **never fabricate 0**: omit that field, record a separate quality indicator, or route invalid records to a dead-letter queue per pipeline policy. A valid line protocol line must still retain at least one field.

### 7.3. Telegraf: prevent source-driven type drift

Telegraf reads CPU/network/sensor data from input plugins, applies configured processors, and dispatches to outputs. On InfluxDB 1.x, the output is `outputs.influxdb`, such as:

```toml
[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "schema_lab"
  retention_policy = "lab_infinite"
```

This is an **output configuration snippet** illustrating the target, not a complete Telegraf collection config: at least one input plugin is required. Reserve `schema_lab` and infinite RPs for labs. In production, configure bounded RPs and enable authentication/TLS appropriately.

When an input parser (JSON, CSV, MQTT, Modbus, etc.) emits mismatched types, normalize in the **input parser/processor** before output. Telegraf offers type-conversion processors depending on plugin version—check option syntax against your installed Telegraf version. Never attempt to "patch" write-time type conflicts by rewriting dashboard queries: type conflicts happen **before queries run**.

### 7.4. Observe errors without silent data loss

Recommended controls:

- **Write success/error counts:** separate parse errors, schema conflicts, permission failures, retention drops, and overload; alert on rising dropped-point rates.
- **Compact structured logs:** measurement, field name, expected type, received type, producer version, timestamp; avoid logging full sensitive payloads.
- **Data quality metrics:** missing rates, stale timestamps, points/sec, clock skew, unexpected field types, and series/cardinality counts.
- **Batch failure handling:** inspect **response bodies**, not just generic status; apply bounded retries for transient errors and **dead-letter/quarantine** for persistent type errors. Retrying mistyped payloads endlessly causes a retry storm.
- **Schema checks in producer CI/CD:** run line protocol fixture tests verifying types/units, field renames, integer vs. float, numeric strings, and missing fields.

### 7.5. How do cardinality, retention, and downsampling relate?

Type conflicts are not the only operational cost of bad schemas. Dynamic field names like `temperature_device_12345` create unbounded field keys; nearly unique tags like `request_id` spawn massive series counts. Keep **measurement/field names stable** and tag domains bounded. Align retention and rollups with metric semantics (gauge/counter/event), not just field types:

- Temperature gauge: downsample with min/max/mean while considering peaks and sampling intervals.
- Cumulative counter: compute reset-aware deltas/rates before storing rollups; `MEAN` of a cumulative counter does not measure throughput.
- Events: occurrence counts can be windowed, yet rollups never replace raw event payloads/ordering when traceability is required.

When migrating a field from string to number, **retention does not repair old points**, and CQs/downsampling over mixed-type history can fail or drop values. Plan explicit migrations.

## 8. Production runbook for resolving field type conflicts

When write errors occur, work in order:

1. **Confirm InfluxDB version**, endpoint/API, database/bucket, RP, and measurement; do not apply 1.x rules blindly to 3.x.
2. **Capture essential error context:** field key, observed type, expected type, timestamp, and producer. Check clocks/precision before assuming which shard/window data hit.
3. **Inspect existing schema** using version tools (InfluxQL 1.x: `SHOW FIELD KEYS`, `SHOW TAG KEYS`; InfluxDB 3: SQL metadata/schema queries or APIs).
4. **Compare actual emitted payloads** across source, SDK, parser, transform, and Telegraf: `42` (1.x float), `42i` (int), `"42"` (string) are three distinct expressions.
5. **Fix producer/ingest** when conversion is buggy; add contract tests. When **meaning genuinely changed**, create a new field/measurement and schedule query updates.
6. **Quarantine failed records** for controlled replay after fixing, with retry limits; account for partially succeeded batches and duplicate-point semantics before replaying.
7. **Verify via readback queries:** correct type, correct timestamp, failed samples recovered, and no abnormal cardinality/retention side effects.

### 8.1. When is data migration required?

Examples:

| Scenario | Recommended action | Avoid |
|---|---|---|
| New producer accidentally emits `"29.1"` instead of `29.1` | Fix parser/encoder, replay rejected points | Flipping temperature field to string to "silence errors" |
| Intentional unit change from °C to °F | Keep `temperature_c` and convert °F → °C before write, or create `temperature_f` | Silently changing units under the same field name |
| Legacy 1.x history mixes string and float across shards | Partition by time/type; backfill into a clean measurement/field with a tested tool | Assuming `SELECT *` covers all types cleanly |
| Need numeric `status_code` when history stored `"500"` | Normalize on ingest; if clean history is needed, create `status_code_int` and migrate | Expecting InfluxQL to cast arbitrary strings to integers |
| Moving `device` from tag to field to cut cardinality | Design a new measurement, update queries and writers | Flipping role under the same name in an active table/schema |

Large migrations must account for backups, retention windows, I/O load, timestamp collisions, idempotency, and rollback. In InfluxDB 1.x, a common pattern queries history in small time slices and writes into a **new field or measurement** with the target type; `SELECT` casting only bridges float/integer, not arbitrary strings. Never run `DROP MEASUREMENT`, `DROP DATABASE`, or `DROP RETENTION POLICY` to "fix" schema errors unless data loss is explicitly accepted with verified recovery plans.

## 9. Reinforcement exercises

### Exercise 1 — Predict types

Classify fields, tags, and types for:

```text
api,service=checkout,site=1 latency_ms=14.0,error_count=3i,ready=true,release="2.1.0" 1735689600000000000
```

**Answer:** Measurement `api`; tags `service` and `site`, both string-valued (`site=1` is string `"1"`); `latency_ms` float, `error_count` integer, `ready` boolean, `release` string; timestamp in nanoseconds. `release="2.1.0"` has dots like a software version and is **not numeric**.

### Exercise 2 — Identify why a conflict happens

An `metrics` measurement in InfluxDB OSS 1.x already holds:

```text
metrics,host=a memory_used=1048576i 1735689600000000000
```

Another producer sends:

```text
metrics,host=b memory_used=1048576 1735689660000000000
```

**Question:** Does a conflict happen if both timestamps share a shard? Does changing `host` prevent it?

**Solution:** Yes. `1048576i` is integer; `1048576` without a suffix is float in 1.x line protocol. Field `memory_used` in the same measurement/shard must share one type; changing the `host` tag does not prevent the conflict. Fix the second producer to `memory_used=1048576i` if the contract mandates integer.

### Exercise 3 — A compatible schema addition

Lab `schema_lab.sensor` already has float `temperature_c` and integer `battery_pct`. You want to add Wi-Fi signal strength `rssi_dbm` as integer `-68` and site location. Write one valid line protocol point at `2025-01-01T00:06:00Z`.

**Reference solution:**

```text
sensor,device=d-06,site=hcm rssi_dbm=-68i,temperature_c=28.0 1735689960000000000
```

This is type-valid in the lab: new field `rssi_dbm` can be added, `temperature_c` keeps float type, tags remain stable. If adding a `room` tag, analyze its distinct value count and standardize room naming before rollout.

### Exercise 4 — Fix a pipeline bug

An MQTT sensor sends JSON:

```json
{"device":"thermo-99","temperature_c":"31.2","battery_pct":77.0,"online":"false"}
```

Legacy SDK writes used float `temperature_c`, integer `battery_pct`, and boolean `online` into InfluxDB 1.x. Propose pre-write transforms and one case requiring quarantine.

**Suggested answer:** Parse `"31.2"` into float `31.2`; verify battery is integral and write `77i`; convert whitelisted `"false"` to boolean `false`; keep `device` as a tag. If a sensor sends `"31,2 deg"` failing numeric/unit rules, quarantine it or alert upstream rather than coercing to 0 or writing strings to `temperature_c`.

### Exercise 5 — Distinguish type errors from timestamp errors

An application writes `sensor,device=d-08 temperature_c=27.1 1735689600` to 1.x `/write` without `precision=s`. Querying `2025-01-01` returns nothing. Why?

**Answer:** `temperature_c` is a valid float; the bug is that `1735689600` parsed as nanoseconds, placing it near the 1970 epoch. If accepted, the point sits at the wrong timestamp; if policy bounds reject it, the write fails. Send nanosecond timestamp `1735689600000000000` or pass `precision=s` on the HTTP API.

## 10. Summary and official documentation

- **Schema-on-write:** schemas are formed and validated **on data write**. Not declaring every field upfront does not permit arbitrary type or semantic drift.
- **1.x type inference:** `12` and `12.0` are float; `12i` is integer; `true` is boolean; `"true"` and `"12"` are strings; tag values are always strings.
- **1.x field type conflict:** a field key's type must stay consistent within a measurement/shard; different shards can hold different types, producing hard-to-operate mixed history. Changing tag values does not avoid conflicts.
- **InfluxDB 3:** validates types and roles against established table column schemas; do not assume 1.x shard rules apply.
- **Reliable design:** keep field names, types, and units stable; normalize at the source, monitor rejected writes, test schema contracts, and plan migrations explicitly.

Official version references:

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — field types, escaping, timestamps, field type conflicts, and duplicate points.
2. [InfluxDB OSS 1.x — Explore your schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW FIELD KEYS`, `SHOW TAG KEYS`, field types across shards.
3. [InfluxDB OSS 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `SELECT`, `::float`/`::integer` type selectors, numeric casting.
4. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — fixing field types, cross-shard type differences, and query impact.
5. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) and [Manage databases](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `/write`, write errors, `DURATION INF`.
6. [InfluxDB OSS 2.x — Troubleshoot data writes](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — schema errors, parsing, retention, and rejected points in v2.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/get-started/write/) and [Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — schema-on-write table creation, column validation, tag/field collisions.
8. [Telegraf plugin documentation](https://docs.influxdata.com/telegraf/v1/plugins/) — verify parsers, processors, and outputs against your installed Telegraf version.
