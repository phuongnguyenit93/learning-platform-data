# Absent values, empty strings, and NULL in query results

> **Chapter:** Data Model. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson clarifies the differences between **missing data**, **an actual written empty string**, **NULL appearing in query results**, and **0/false values** in time-series data. Examples target metrics, sensors, and events, with syntax separated across InfluxDB 1.x (InfluxQL), InfluxDB OSS 2.x (Flux), and InfluxDB 3 Core (SQL). These distinctions govern storage, statistics, charting, alerting, and Telegraf data processing.

## 1. Why are these three concepts easily confused?

A sensor emits two fields: **temperature_c** and **status_text**. At 10:00:00, it sends temperature 25.3 °C without `status_text`. At 10:00:10, it sends `status_text` as an **empty string**. By 10:00:20, the device stops sending altogether.

A display table may show three cells that all look "blank," yet carry completely different meanings:

- **Field absent at a timestamp that has other fields:** the source omitted the field, or the parser dropped it; it can appear as NULL in tabular results.
- **Empty string:** the field genuinely exists with a zero-length string value; UIs may display a blank cell.
- **No point/row over an entire interval:** there is no measurement to return, so queries may return **no row at all**. The database does not inherently know the device was supposed to report.

Additionally, a query engine can **synthesize NULLs** when pivoting columns, joining datasets with unmatched keys, aggregating empty windows, or generating time buckets without data. Such NULLs do not imply the source sent a "NULL value."

**Core principle:** always answer **"was a value actually written?"** separately from **"what does the query return?"** and **"how does the UI render it?"**.

## 2. Glossary used throughout

| Condition | Level | Was an actual value written? | Meaning |
| --- | --- | --- | --- |
| **No point** | An expected sensor and timestamp | No | Source may not have measured, failed to send, failed write, arrived late, or query scoped wrongly. |
| **Field absent** | A point carrying other fields | No value for that field | E.g., `battery_v` present while `temperature_c` is absent. |
| **Empty string** | String field | **Yes** | Exact value is a 0-character string, written as two double quotes in line protocol. |
| **Whitespace-only string** | String field | **Yes** | `"   "` differs from `""`; may be trimmed by UIs or normalization steps. |
| **Literal string `"null"` or `"NULL"`** | String field | **Yes** | Plain text, not SQL NULL. |
| **NULL in query results** | Query engine column/expression | Not necessarily | Unknown/missing value in result row; can stem from absent field or query transformations. |
| **0, 0.0** | Numeric field | **Yes** | Valid or invalid number depending on business rules, yet real written data. |
| **false** | Boolean field | **Yes** | False/off state, not an absent value. |
| **Imputed value** | Analytical output | **Derived** origin | E.g., replacing NULL with 0, carry-forward, or interpolation; must be tagged distinct from raw. |

For periodic measurements, **no point** can be a data-quality indicator. For events like "door open" or "failed login," having no event can be completely normal. You cannot infer a fault from an empty cell without knowing the data contract.

### 2.1. Having a row with missing columns differs from having no row

Consider a conceptualized result table:

| time (UTC) | device | temperature_c | status_text |
| --- | --- | ---: | --- |
| 10:00:00 | th-07 | 25.3 | NULL |
| 10:00:10 | th-07 | NULL | "" |
| 10:00:20 | th-07 | *(no row)* | *(no row)* |

This is a **conceptual presentation**. In InfluxDB, actual result shapes depend on query language: Flux against a 2.x bucket normally emits **one row per field in `_field/_value` pairs**; 3.x SQL or multi-field InfluxQL `SELECT` displays fields as multiple columns per row. Do not assume every API returns a table shaped identically to the illustration.

## 3. What can InfluxDB line protocol represent?

Suppose a system records events from device `th-07`. To illustrate clearly, use a `variant` tag with three fixed values in a lab environment:

~~~text
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
~~~

Each line is a point with **measurement** `device_events`, **tags** `device`/`variant`, and at least one **field** `kind`. Timestamps are intentionally **omitted** so the server stamps receive time during lab runs. The `variant` tag supports comparative experiments, **not** a recommendation to add per-request distinct labels in production.

| variant | Field `kind` | Field `message` | Meaning |
| --- | --- | --- | --- |
| empty | `"heartbeat"` | **""** | `message` exists with an empty string value. |
| missing | `"heartbeat"` | **no `message` key in line protocol** | Point has other data, yet `message` was not written. |
| filled | `"heartbeat"` | **"retry"** | `message` exists with a non-empty string. |

For string fields, values are enclosed in **double quotes**. The following lines have distinct meanings:

~~~text
# Valid data-type concepts: empty string, literal text "NULL", integer 0, boolean false
device_events,device=th-07 message=""
device_events,device=th-07 message="NULL"
device_events,device=th-07 retry_count=0i
device_events,device=th-07 healthy=false
~~~

Lines starting with `#` inside code blocks are explanatory comments—**never include comment lines in write payloads**. The four lines without timestamps should be tested individually; if sharing identical measurement, tag set, and server-assigned timestamp, outcomes depend on engine point-merging behavior. The three-variant lab above avoids collisions via distinct tag sets.

### 3.1. Why can't you send NULL directly?

**Line protocol has no `NULL` literal for field values.** Lines such as:

~~~text
# Invalid: not a valid null value representation
device_events,device=th-07 message=NULL

# Invalid: field value omitted
device_events,device=th-07 message=
~~~

do not represent valid SQL NULLs. Writing **message="NULL"** stores a four-character string. When the source emits **JSON null**, a parser or ingestion service must decide whether to **omit the field**, write an auxiliary state label, reject the point, or handle it specially; null cannot be mapped naively to line protocol field syntax.

**At least one valid field value is required** to form a writable point. If a payload contains only measurement/tags and zero fields after filtering, the point cannot be written as an "all-NULL record."

### 3.2. An empty string is string-typed, not an empty tag

**message=""** above is a **string field**. Tags follow different syntax and carry identity/index semantics. Never apply string-field syntax to tags, nor rely on empty tag values as an "unknown" signal: parser, normalization, and indexing rules differ across InfluxDB generations.

When distinguishing "source omitted key," "source supplied empty," and "has content," use a **dedicated status field** with finite values like `message_state="missing"`, `"empty"`, `"present"`, or track state at the application layer if required. Never silently turn missing into an empty string for display convenience and erase upstream distinctions.

### 3.3. Never confuse data types

These three writes are completely different:

~~~text
sensor,device=th-07 temperature_c=0.0
sensor,device=th-07 available=false
sensor,device=th-07 status_text=""
~~~

- `temperature_c=0.0` is a float with value 0, which can be a valid temperature.
- `available=false` is a boolean indicating "unavailable" status.
- `status_text=""` is a recorded string field containing zero characters.

If a field is numeric, rewriting that same field with **" "** or **""** causes a type/schema conflict. Keep numeric measurement fields numeric and move quality/error descriptions to a **separate field**, rather than flipping numbers to strings to signal "unreadable."

### 3.4. Omitting a field in a later write does not delete the old value

Suppose `message="ok"` was written earlier, and later a system writes to the **same measurement + tags + timestamp** with only field `kind`. Do not treat the absence of `message` in the second request as deleting the prior `message`. Point merging, overwrites, and duplicate-key handling depend on engine/version. Deleting/updating data requires version-appropriate data procedures; **never use omission as DELETE**.

## 4. Separating three layers: source, storage, and query output

~~~mermaid
flowchart TD
    A["Source sends empty message, omits message, or sends JSON null"] --> B["Parser / Telegraf / application"]
    B --> C["Line protocol: field present or omitted"]
    C --> D["InfluxDB: points actually accepted"]
    D --> E["Raw query"]
    E --> F["Pivot / join / aggregate / gap-fill"]
    F --> G["Result: empty string, NULL, no row, or imputed value"]
    G --> H["Dashboard / alert / API consumer"]
~~~

**Source layer:** in JSON, these three payloads differ:

~~~json
{"device":"th-07","message":""}
{"device":"th-07"}
{"device":"th-07","message":null}
~~~

The first has the key with an empty string; the second **lacks the key**; the third **has the key with JSON null**. If the ingest layer converts both the second and third into **omitted field**, querying InfluxDB afterward cannot reconstruct the difference. When an application must distinguish them, the parser must emit a **presence indicator** or raw state field.

**Storage layer:** InfluxDB stores written fields; it does not materialize physical NULL placeholders for every missing field at every expected timestamp. Nor does the schema inherently know every sensor or expected reporting schedule.

**Query layer:** InfluxQL, Flux, and SQL format results differently; NULLs may originate only after pivoting, joining, or aggregating. Dashboards may also render NULL as an empty string or 0. Always inspect **raw query results before transformations** when debugging.

## 5. Compatibility map across InfluxDB generations

| Aspect | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Primary language in lesson | **InfluxQL** | **Flux** (plus InfluxQL compatibility with DBRP mapping) | **SQL**, plus InfluxQL; **Flux is not supported** |
| Typical raw output shape | Multi-field SELECT creates multiple time-aligned columns; missing field cells may display null | Long format **_field / _value**, rows only for present fields; pivot to build columns | Table with **time**, tag columns, field columns |
| Empty string | Valid string value, distinct from null | String value in `_value`, distinct from null | String value, distinct from SQL NULL |
| Detecting absent fields | Select target field alongside other fields/same time; `COUNT(field)`; requires inventory | Filter `_field`; use **pivot**, **exists**, and inventory | **IS NULL**, **COUNT(field)**, paired with inventory/expected schedule |
| Windows with no points | `GROUP BY time` and `fill` per supported behavior | `aggregateWindow/createEmpty`, noting empty-table behavior | `DATE_BIN` or `DATE_BIN_GAPFILL` depending on goal |
| Key reminder | Full standard SQL syntax is not assumed | **`fill()`** does not invent missing timestamps | SQL NULL follows three-valued logic; `DATE_BIN` does not emit missing buckets |

Do not apply a Flux trick to InfluxDB 3, nor write SQL-style **WHERE field IS NULL** expecting it to work verbatim in InfluxQL 1.x. Cloud/Enterprise variants may have differing features, limits, and APIs; check docs for your exact product and release before production use.

## 6. InfluxDB 1.x: unwritten values and InfluxQL results

Assume a self-managed InfluxDB **1.x** server on default port 8086 with database **iot** already created. The three-variant lab can be written with Bash/cURL:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=iot&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'EOF'
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
EOF
~~~

This uses Bash shell syntax. An authenticated 1.x server requires credentials per configuration. **HTTP 204** indicates a successful write; still query back to verify.

### 6.1. Inspect raw data before concluding

~~~sql
SELECT "kind", "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "device" = 'th-07'
~~~

When matching data returns, `kind` is present while `message` can appear as **null** for `variant=missing`; the empty string on `variant=empty` may render as a blank cell. Exact formatting depends on CLI/API/UI and tag-series grouping. To isolate one case, filter by tag:

~~~sql
SELECT "kind", "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "variant" = 'missing'
~~~

Selecting only **message** may return **no rows** at timestamps that only wrote `kind`. Thus **SELECT message** and **SELECT kind, message** can look different despite querying the same underlying data.

### 6.2. Counting and filtering empty strings

~~~sql
SELECT COUNT("message") AS "message_values"
FROM "device_events"
WHERE time >= now() - 15m
GROUP BY "variant"
~~~

**COUNT("message")** counts observed `message` field values, including stored empty strings; it does not count events that only carry `kind`. Whether a group lacking `message` appears depends on series shape/empty-group behavior, so never infer a device does not exist just because a group disappears. To test event presence, count a mandatory field like **kind**.

To match actual empty strings:

~~~sql
SELECT "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "message" = ''
~~~

This compares against an **empty string**, **not** against NULL. InfluxQL lacks full standard SQL syntax; for thorough missing-field audits, query a mandatory field and reconcile against an expected events/sensors list at the analysis layer rather than expecting SQL-style `IS NULL` in InfluxQL.

### 6.3. Window-filled NULLs are not stored NULLs

~~~sql
SELECT COUNT("kind")
FROM "device_events"
WHERE time >= now() - 1h
  AND time < now()
GROUP BY time(5m)
fill(null)
~~~

In InfluxQL, **GROUP BY time** generates windows bounded by data and query range; **fill(null)** fills empty windows per query semantics. With aggregates like `COUNT`, empty bucket output can differ from `MEAN` or `LAST`; verify actual output. If the **entire range** has zero points, `fill` is not guaranteed to synthesize all time rows. It never writes NULL records into the measurement.

## 7. InfluxDB OSS 2.x: Flux separates absence from empty string

Assume InfluxDB **OSS 2.x** at `http://localhost:8086`, organization **training**, bucket **iot_raw**, and a token with read/write permissions. This Bash command writes the three cases:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'EOF'
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
EOF
~~~

Export **INFLUX_TOKEN** beforehand and protect it as a secret. Lines without timestamps get server ingest timestamps. Query in **2.x** Data Explorer or query API.

### 7.1. Query raw by field to observe absence

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r.device == "th-07" and
    r._field == "message"
  )
  |> keep(columns: ["_time", "device", "variant", "_field", "_value"])
~~~

The result contains only the two variants where `message` **was written**: `empty` and `filled`. For `missing`, Flux has no `_field="message", _value=null` row because **no `message` value point exists**. Looking only at this query could mislead someone into thinking `variant=missing` had no events at all, when it actually carries `kind`.

Find **empty strings** specifically:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r._field == "message" and
    r._value == ""
  )
~~~

This tests for actual empty strings, not absent fields.

### 7.2. Using `pivot` and `exists` to classify each event

Because **kind** is present on all three points and shares the string type with `message`, you can pivot both fields into columns and classify:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    (r._field == "kind" or r._field == "message")
  )
  |> group(columns: ["device", "variant"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with message_state:
      if exists r.message then
        (if r.message == "" then "EMPTY" else "NON_EMPTY")
      else
        "ABSENT"
  }))
~~~

Explanation:

- **group** groups records by device and variant in this example.
- **pivot** turns `_field=kind/message` rows into `kind`/`message` columns at each shared timestamp.
- **exists r.message** checks whether the field has a non-null value in the transformed record. If absent or null, it returns false; **"" still counts as an existing value**.
- Classification yields **EMPTY**, **ABSENT**, and **NON_EMPTY**. With three lab variants, those are the three expected outputs.

Do not arbitrarily mix fields of different data types into this pivot pipeline: if `group` forces differently typed `_value` streams into one table, Flux can hit schema conflicts. Filter fields carefully and redesign typed queries when adding numeric metrics.

### 7.3. `COUNT` and `fill` in Flux can mislead

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r._field == "message"
  )
  |> group(columns: ["variant"])
  |> count(column: "_value")
~~~

**count()** on the `message` stream counts rows where `message` is present; empty strings are counted. Variant **missing has no `message` rows**, so it can vanish completely as a group in the output. To calculate "fraction of events with a message," count **kind** as denominator and `message` as numerator, then join/reconcile on source identifiers rather than treating the `message` table as the entire event set.

In Flux, **fill(value: ...)** or **fill(usePrevious: true)** only replaces **NULLs inside existing records**; it does not invent missing rows/timestamps. **aggregateWindow(createEmpty: true)** can emit empty tables for empty windows, though many clients or selectors suppress visual rows. Detecting total silence requires a time grid, heartbeat, or inventory.

Version references: [Flux exists](https://docs.influxdata.com/flux/v0/spec/operators/#exists), [Flux pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/), [Flux fill](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).

## 8. InfluxDB 3 Core: SQL uses `IS NULL` and `CASE`

Assume **InfluxDB 3 Core** at `http://localhost:8181`, database **iot_raw**, token configured in the CLI's environment variable, and table **device_events** receiving the three lab points:

~~~bash
influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=empty kind="heartbeat",message=""'

influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=missing kind="heartbeat"'

influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=filled kind="heartbeat",message="retry"'
~~~

The database must already exist and the token must have write access. Pass explicit host/auth flags if your CLI setup requires them. InfluxDB 3 Core uses **SQL or InfluxQL**, and **does not run Flux**.

### 8.1. Classifying all three states in SQL

~~~sql
SELECT
  time,
  device,
  variant,
  kind,
  message,
  CASE
    WHEN message IS NULL THEN 'ABSENT_OR_NULL'
    WHEN message = '' THEN 'EMPTY'
    ELSE 'NON_EMPTY'
  END AS message_state
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes'
  AND device = 'th-07'
ORDER BY time DESC;
~~~

Expected output for the three lab points:

| variant | kind | message | message_state |
| --- | --- | --- | --- |
| empty | heartbeat | "" | EMPTY |
| missing | heartbeat | NULL | ABSENT_OR_NULL |
| filled | heartbeat | retry | NON_EMPTY |

Because **line protocol has no NULL literal**, SQL NULL on `variant=missing` indicates **no value on an existing row**, not proof the source sent a key with JSON null. If the pipeline previously distinguished JSON null from an omitted key, that distinction must be recorded in an explicit state field to remain queryable.

In SQL, **message = NULL** does not match NULL; always use **IS NULL**. Likewise, **message <> ''** only returns rows where `message` is non-empty and non-NULL under three-valued logic; NULL never evaluates to true in string equality/inequality checks.

### 8.2. `COUNT(*)` differs from `COUNT(message)`

~~~sql
SELECT
  variant,
  COUNT(*) AS event_rows,
  COUNT(message) AS present_message_rows,
  SUM(CASE WHEN message = '' THEN 1 ELSE 0 END) AS empty_message_rows
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes'
  AND device = 'th-07'
GROUP BY variant
ORDER BY variant;
~~~

In SQL:

- **COUNT(*)** counts all returned rows, including rows where `message` is NULL.
- **COUNT(message)** counts only rows where `message` is **not NULL**, **including `""`**.
- **SUM(CASE WHEN message = '' THEN 1 ELSE 0 END)** counts rows where `message` is an exact empty string (does not treat whitespace-only strings as empty).

If entire rows vanish due to time filters, retention, or a sensor never reporting, there is no row for **IS NULL** to match. An external **expected sensor/event/slot** inventory is needed to detect total absence.

### 8.3. Using `COALESCE` for presentation without corrupting source semantics

~~~sql
SELECT
  time,
  device,
  message,
  COALESCE(message, '[missing]') AS display_message,
  CASE
    WHEN message IS NULL THEN 'ABSENT_OR_NULL'
    WHEN message = '' THEN 'EMPTY'
    ELSE 'NON_EMPTY'
  END AS quality_state
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes';
~~~

**COALESCE(message, '[missing]')** only substitutes display text in the query result; it **never alters stored source data** in the table. Writing **COALESCE(message, '')** makes NULL and empty string look identical in dashboards. Only do so when display specs intentionally merge both states while preserving **quality_state** for auditing.

Version references: [InfluxDB 3 Core – SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/), [InfluxDB 3 Core – Query data](https://docs.influxdata.com/influxdb3/core/query-data/).

## 9. Same question, three views of the data

Suppose you need to answer: **"In the last 15 minutes, how many heartbeat events occurred, how many had a message, and how many had an empty message?"**

| Goal | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Find events with data | Query `kind` or a mandatory field with InfluxQL | Flux filter `_field == "kind"` | SQL `COUNT(*)` on the event table |
| Count written messages | `COUNT("message")` | Flux filter `_field == "message"`, then `count` | SQL `COUNT(message)` |
| Find empty messages | `WHERE "message" = ''` | `r._value == ""` on `message` field | `WHERE message = ''` |
| Find events missing the field | SELECT `kind`/`message` and compare/group by tags | Pivot + `exists r.message` | `WHERE message IS NULL` |
| Find completely silent sensors | Requires inventory/heartbeat | Requires inventory/heartbeat | Requires inventory/heartbeat |

Crucially, **queries across generations do not automatically share output shapes**. InfluxQL 1.x returns series; Flux returns tables grouped by group key; SQL returns rows/columns. To compare metrics across systems, normalize outputs onto a common contract such as:

~~~text
timestamp_utc, device, event_id/variant,
message_state = ABSENT | EMPTY | NON_EMPTY,
raw_message, has_observation, source_version
~~~

**Never default missing fields to `message=""`** before computing completeness. Doing so artificially inflates "data present" metrics and hides collection bugs.

## 10. How do NULLs arise from query transformations?

### 10.1. Pivot: creates NULL cells when a field is absent

In OSS 2.x, a point with **kind** but without **message** emits a Flux row only for `kind`. **pivot** aligns fields by timestamp and adds a `message` column lacking a value for that row. When a pivoted query returns NULL, it is a **result cell** representing an absent field, not evidence that InfluxDB stored a literal NULL.

In 3.x SQL, the `message` column on a row containing `kind` is naturally NULL due to the table schema. Yet that still cannot distinguish whether the source sent a `message` key with JSON null or omitted the key completely unless an explicit state field was recorded.

### 10.2. Join: NULL can stem from an unmatched record

Suppose an inventory table lists sensors **th-07**, **th-08**, and **th-09**, while the telemetry table only has `th-07` and `th-08`. Under a **LEFT JOIN**, `th-09`'s measurement columns become NULL. This is a **join-generated NULL** meaning "no matching record on the right side"; you cannot conclude that "`th-09` sent a null reading."

Conversely, an **INNER JOIN** drops `th-09` altogether, even though it is a critical sensor requiring monitoring. To catch silent sensors, drive from the inventory and preserve unmatched rows.

### 10.3. Aggregations and empty windows

A 1-minute mean query over 0 samples cannot invent the true mean for that minute. Engines either omit the bucket, return a row with **mean = NULL**, or a presentation layer converts NULL to 0 via configuration.

- **InfluxQL 1.x:** `GROUP BY time(...)` and `fill(null/none/previous/linear)` have specific semantics; `fill` is not guaranteed to emit series when the entire range has no data.
- **Flux OSS 2.x:** `aggregateWindow(..., createEmpty: true)` creates empty tables for aggregate functions, whereas `fill()` never generates missing timestamps and selectors can drop empty tables.
- **InfluxDB 3 Core SQL:** `DATE_BIN` emits only buckets containing data; `DATE_BIN_GAPFILL` generates missing buckets when queries satisfy time bounds, leaving aggregate columns NULL on empty windows. `INTERPOLATE` or `LOCF` are query-time **estimation** steps.

Never treat fill functions as "recovering original data." A value computed from neighbors carries **quality=estimated**, never raw sensor fidelity.

## 11. How do metrics break if NULL, empty, and 0 are mixed?

Consider a temperature sensor expected to report **6 times per minute**, which actually sends four samples:

| Expected slot | Raw value | Notes |
| --- | --- | --- |
| 10:00:00 | 24.0 °C | Sample present. |
| 10:00:10 | 25.0 °C | Sample present. |
| 10:00:20 | *(no point)* | Lost sample. |
| 10:00:30 | 26.0 °C | Sample present. |
| 10:00:40 | *(no point)* | Lost sample. |
| 10:00:50 | 25.0 °C | Sample present. |

**Mean of actual samples** = (24 + 25 + 26 + 25) / 4 = **25.0 °C**.

If an application backfills the two missing points with **0**, the mean drops wrongly to (24 + 25 + 0 + 26 + 0 + 25) / 6 = **16.67 °C**. Carrying forward previous values yields another estimate; linear interpolation estimates differently, yet none prove what the sensor actually measured.

**Coverage** = 4 / 6 = **66.7%**; you cannot call that minute "complete" just because a chart filled six plotted values. In windows where **100% of raw data is lost**, a mean query alone cannot distinguish an unreporting sensor from one that never existed without an inventory.

### 11.1. COUNT, NULL, and empty strings

In standard SQL and 3.x SQL, **COUNT(*)** counts rows, while **COUNT(field)** skips NULLs yet still counts empty string fields. In InfluxQL, **COUNT("field")** counts present values of that field; in raw Flux, **count(column: "_value")** counts values on the `_field`-filtered stream. Therefore:

- On a mandatory event field, **COUNT(kind)** measures observed events.
- On an optional `message` field, **COUNT(message)** measures events with a `message` value, **including `""`**.
- To count **non-empty messages**, filter out empty strings and, per policy, whitespace-only strings.

Never use **COUNT(message) = COUNT(event)** as proof that every message holds meaningful text.

### 11.2. Null propagation and three-valued logic

SQL uses three-valued logic: **TRUE**, **FALSE**, **UNKNOWN**. Any direct comparison against NULL (e.g., `message = ''`) never yields TRUE when `message` is NULL. Consequently, **WHERE message <> ''** **excludes** rows where `message` is NULL. To select both NULL and empty strings:

~~~sql
SELECT time, device, message
FROM device_events
WHERE message IS NULL OR message = '';
~~~

This is **SQL for InfluxDB 3**; do not copy it verbatim to InfluxQL 1.x. In real workloads, always include a **time range** filter to prevent broad scans and stay within 3 Core's historical query limits.

### 11.3. Numeric sensor data must never contain empty strings

For a numeric sensor field like **temperature_c**: when unreadable, emit **quality=unavailable** or omit `temperature_c` while keeping heartbeat/quality, per your data contract. Never write `temperature_c=""` or `temperature_c="NaN"` as ad-hoc strings: that alters field type, breaks mean/min/max stats, and causes schema errors on write.

In dashboards, render **N/A**, **missing**, or **stale** per policy—never substitute 0 °C. When 0 °C is genuinely measured, keep numeric `0` with `quality=observed`.

## 12. Designing a data contract to preserve source semantics

An event may carry an optional **message** field. When you need to preserve all three states from a **JSON source layer**, design the mapping upfront:

| Source payload | Business meaning | What to write to InfluxDB |
| --- | --- | --- |
| `message` key omitted | Producer did not supply the attribute | Omit `message`; add **`message_state="not_provided"`** if tracking is needed. |
| `message: null` | Producer sent "unknown/not applicable" | Omit `message`; add **`message_state="source_null"`** if distinction is needed. |
| `message: ""` | Key present, empty content | Write `message=""`; if needed, add **`message_state="empty"`**. |
| `message: "retry"` | Non-empty content | Write `message="retry"`; if needed, add **`message_state="present"`**. |
| `message: "   "` | Whitespace characters | Preserve or normalize per contract; document trimming rules if trimmed. |

**message_state** is a finite-valued string field in this example; it can be considered as a tag if frequent filtering/grouping is needed, though never turn `request_id` or free-form payloads into tags due to 1.x/2.x cardinality growth. When states must be distinguished, the source/pipeline owns capturing them; **later queries cannot recover distinctions discarded by the parser**.

### 12.1. Schema patterns for metrics, sensors, and events

**Numeric metrics:** `time`, `host`/`service` tags, numeric fields like `cpu_usage` and `request_total`; never emit synthetic zeros when samples are missing. Add **up**, **quality_code**, or a separate heartbeat if needed. A counter equal to 0 and an "absent counter" are distinct situations.

**Sensors:** `time` is source measurement time, `sensor`/`site` tags, `temperature_c`/`humidity_pct` fields; optional string/boolean quality field for sensor health. When a sensor disconnects, measure freshness and coverage—never rely on `LAST(temperature_c)` alone, as `LAST` can return a stale reading.

**Events:** `time` is event occurrence time, stable `event_type` and source in tags, `message`/payload and message state in fields. Zero events in 5 minutes usually does not mean "data loss"; to monitor producer liveness, emit a separate heartbeat or sequence ID.

### 12.2. Never confuse a missing timestamp with a missing field

**Omitting the timestamp in line protocol** causes the server to stamp **receive time**, unlike omitting a field (leaving no field value). When a source carries an event time and the parser drops it, queries look at the wrong time window and appear to find "no data" at the expected timestamp. Always verify UTC, precision (`ns`/`us`/`ms`/`s`), source clocks, and query ranges before concluding NULL/missing.

## 13. Telegraf and the ingest path: where empty strings can vanish

Telegraf uses various **input plugins** and **data formats** (JSON, JSON v2, line protocol, etc.), along with **processors** and **outputs**. Given identical source JSON, different parsers treat omitted keys or JSON nulls differently; processors can rename or drop fields; outputs can strip unsupported values before sending. Thus **reading the source payload alone is insufficient** to know what actually lands in InfluxDB.

Verification workflow:

1. Build a tiny test fixture with **absent message**, **message=null**, **message=""**, and **non-empty message**; keep raw fixtures for comparison.
2. Audit parser and processor config: which fields are extracted, type rules, string trimming, renames, defaults, or empty-dropping?
3. Run **telegraf --config telegraf.conf --test** to inspect parsed metrics. **--test** exercises inputs/processors and prints metrics **without writing to outputs**.
4. Run **telegraf --config telegraf.conf --once** for a single collection pass that writes to outputs, then run raw queries in InfluxDB.
5. Compare stored points against your contract; inspect parse/write error logs, tokens, bucket/database, tag sets, time precision, and retention.

Example output for **OSS 2.x**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "iot_raw"
~~~

In Telegraf configs, environment variable substitution can use **$INFLUX_TOKEN** or **${INFLUX_TOKEN}** depending on parser/runtime context; ensure variables are exported, test with `--test`/`--once`, and never hardcode real tokens in files. **Note:** the snippet above shows only the **output**, not a complete `telegraf.conf`; pair it with an input matching your source format.

For **InfluxDB 3 Core** with a Telegraf release supporting the native plugin, **outputs.influxdb_v3** uses **database** instead of OSS 2.x's **organization/bucket**:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUX_TOKEN"
  database = "iot_raw"
~~~

On 1.x, use the 1.x output plugin; when using compatibility APIs on 3.x, verify how organization/bucket map to database. Examples illustrate **matching product families**, without assuming plugins, URLs, or permissions exist identically in every setup.

## 14. Data quality monitoring and alerting

A resilient system tracks **presence**, **freshness**, **completeness**, and **values** using separate indicators.

| Indicator | Calculation / meaning | Why it must not be conflated with NULL/empty |
| --- | --- | --- |
| **Point availability** | Fraction of expected slots having ≥1 valid point | Having no point is completely different from an empty string field. |
| **Field completeness** | Points with target field / points with mandatory field | Empty string counts as "field present" yet carries no text content. |
| **Content completeness** | Messages with valid content per contract / events needing a message | `message=""` fails "has content"; so do NULL and missing. |
| **Freshness** | Current time minus timestamp of latest valid sample | `LAST` still returns an old value if the sensor went silent. |
| **Ingest success** | Write successes/errors, retries, latency | DB point `COUNT` does not equal HTTP request `COUNT`. |
| **Data quality** | Rate of valid types, units, timestamps, zero parse errors | Valid `0` or `false` values must not be counted as missing. |

Example SLAs:

- For a sensor reporting every 10 seconds, fire a **no-data** alert if no valid point arrives for >40–60 seconds, factoring in jitter and maintenance windows.
- Fire a **low field completeness** alert if in a closed 5-minute window with sufficient heartbeats, <95% of points contain `temperature_c`.
- Fire an **empty message rate** alert if `message=""` spikes unusually on event types requiring message text.
- Fire a **schema errors** alert when a source starts sending `temperature_c` as a string or JSON null causes the parser to drop entire points.

**Silent-sensor** alerts cannot query only `temperature_c`: if that field has no data, the query simply returns empty. Monitoring needs an expected sensor list or heartbeat; never conclude "no errors" just because a field query returned zero anomalous rows.

## 15. Runbook when a chart shows a blank cell

**Step 1 — Identify what is displayed:** blank cell, literal `NULL`, `0`, broken line gap, missing row, or empty string? Run a raw query capturing UTC timestamps and specific sensor tags.

**Step 2 — Determine expected behavior:** periodic telemetry or event-driven? Mandatory field or optional? Is there an active sensor inventory? Never treat absent events as an outage without an expected schedule.

**Step 3 — Check point existence:** query a mandatory field (`kind`/`heartbeat`/`battery_v`), then the suspected missing field. If only the second field is absent, investigate schema/parser first; if the entire point is absent, check agent, network, permissions, write errors, and retention.

**Step 4 — Check types and transforms:** is there trimming, default empty strings, pivot, join, group-by, fill, `COALESCE`, or dashboard NULL-to-0 mapping? Inspect raw data before all transforms. Use `CASE`/`IS NULL` in InfluxDB 3; `_field` and `exists` after `pivot` in OSS 2.x; per-field comparisons in 1.x InfluxQL.

**Step 5 — Check clocks:** wrong timestamp precision or UTC offset places points outside the query range. Compare event time against receive time.

**Step 6 — Pinpoint root cause and fix the right layer:** e.g., "JSON null dropped by parser" needs ingest mapping; "UI hides NULL" needs dashboard config; "sensor stopped sending" needs source/Telegraf checks; "query hides silent sensors" needs inventory + outer join.

**Step 7 — Prove with readback:** after fixing, send four test payloads verifying **absent, source_null, empty, present** if required by contract; confirm `temperature_c=0.0` and `available=false` remain untouched.

## 16. Comprehensive capstone exercise

**Context:** a monitoring system tracks 100 hosts sending a heartbeat every 30 seconds. Each heartbeat has mandatory field **kind="heartbeat"**, optional field **message**, and numeric field **latency_ms** when the check succeeds. A dashboard shows lots of blank `message` cells; operators cannot tell "no message," "empty message," or "missing heartbeat."

**Tasks:**

1. Write three line protocol entries with **message=""**, **omitted message**, and **message="retry"**; add an example with **latency_ms=0.0** and explain why it is not NULL.
2. Specify read/write commands for **one** chosen product: InfluxDB 1.x/InfluxQL, OSS 2.x/Flux, or 3 Core/SQL. Do not mix query languages.
3. Design two metrics—**field completeness** and **content completeness**—over recorded heartbeats.
4. With 100 hosts every 30 seconds, calculate **200 heartbeats/minute** system-wide, **6,000 heartbeats/30 minutes**, assuming all hosts run and send one point/heartbeat. Suppose 5,700 heartbeats arrive, with 800 missing `message` and 250 empty `message`: **point coverage = 5,700/6,000 = 95%**; assuming zero overlap between the 800 missing and 250 empty, heartbeats with non-empty messages are 5,700 − 800 − 250 = **4,650**, or **81.58%** of received heartbeats. Explain each rate's denominator.
5. Design separate alerts for **host stopped sending heartbeats** and **excessive empty messages**. Never merge both into one alert.
6. Check JSON payloads with **message:null**: does the pipeline preserve the distinction from absent `message`? If not, add `message_state` before encoding line protocol.
7. Produce a sample output table with columns **time, host, message_state, message, observed_heartbeat, quality_source**, plus a readback verification covering all states.

**Passing criteria:** learners clearly identify which fields exist on actual points versus which are synthesized as NULL by queries, compute ratios accurately, use version-consistent query syntax, and design alerts that never arbitrarily conflate missing with 0 or empty.

### 16.1. Quick self-check questions

1. Is **message=""** the same as omitting `message` from line protocol? **No.** The first writes an empty string value; the second records no `message` value.
2. In 3 Core SQL, does **message = NULL** find rows missing `message`? **No.** Use **message IS NULL**.
3. Does **COUNT(message)** count empty strings? **Yes**, provided it is a stored empty string and not NULL.
4. In Flux 2.x, if filtering `_field == "message"` returns no rows for a sensor, does that prove the sensor sent no events? **No.** Events may contain only the `kind` field.
5. Does **COALESCE(message, '')** alter data on disk? **No**, it only transforms query output; however, it risks masking the distinction between NULL and empty.
6. Why should you never write **temperature_c=""** when a sensor fails? Because it is designed as a **numeric** field; writing a string breaks type consistency and can be rejected.
7. Can InfluxDB alone count sensors that **have never sent anything**? **Not automatically**; an external inventory/schedule/heartbeat reference is needed outside stored points.
8. Do **JSON null**, omitted keys, and empty strings become identical after parsing? **Only if the parser discards the distinction**; to analyze them later, persist the source state explicitly.

## 17. Design checklist and references

Before releasing a schema, verify:

- [ ] **Mandatory vs. optional fields**, data types, and units are explicitly defined.
- [ ] **Missing key**, **source null**, **empty string**, **whitespace-only**, **0**, and **false** are clearly separated.
- [ ] Parser behavior for empty/null keys is verified; lost distinctions are preserved via an explicit state field if needed.
- [ ] Raw queries can prove event existence even when optional fields are omitted.
- [ ] **COUNT(*)/COUNT(field)** or version-equivalent counts are tested on your target edition.
- [ ] Dashboards render NULL, N/A, `""`, and 0 consistently without swapping semantics.
- [ ] Alerts separate **no data** from **empty content** and **bad numeric values**.
- [ ] UTC/precision, write errors, field type conflicts, retention, and access permissions are verified.
- [ ] End-to-end write and readback tests have passed for all states.

Product-specific references:

- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): field types and line protocol rules.
- [InfluxDB 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): `SELECT`, `GROUP BY time`, `COUNT`, and `fill`.
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): write syntax and organizing fields/tags.
- [Flux — pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/), [exists](https://docs.influxdata.com/flux/v0/spec/operators/#exists), and [fill](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/): how result tables handle absent/null values.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) and [query data](https://docs.influxdata.com/influxdb3/core/query-data/): `IS NULL`, `CASE`, `COUNT`, windows, and query behavior.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): inspecting inputs, data formats, and `--test`/`--once` behavior.

**Conclusion:** "field absent," "field is an empty string," "query-result NULL," and "no point at expected time" are **four distinct stories**. Preserving those distinctions from source through queries and alerts ensures your InfluxDB data explains both what was measured and how trustworthy it is.
