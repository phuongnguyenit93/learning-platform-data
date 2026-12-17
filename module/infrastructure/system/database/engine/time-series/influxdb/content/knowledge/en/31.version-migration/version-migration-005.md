# Evaluating Data Types, Primary Keys, Schemas, and Cardinality Before Loading

## 1. Why Must Data Be Evaluated Before Migration?

Migrating to InfluxDB is not just changing an endpoint and replaying Line Protocol. Before loading data, you must determine what type each value will be stored as, which attributes identify a data point, how stable table structures are, and how many series or how complex the row keys the tag combinations will produce.

Skipping this step may still allow data to be written, yet post-migration results are no longer equivalent to the source: integers get cast to floats, timestamps shift by three or six orders of magnitude, multiple events get merged into a single point, tags containing unique IDs bloat the TSM index, or an InfluxDB 3 table turns into an overly wide and sparse schema.

The scope of this lesson is **evaluating the data contract before the first load**. You must distinguish InfluxDB 1.x/2.x using TSM from InfluxDB 3 Core/Enterprise using a table model with primary keys defined by timestamp and tag set. Only then can you decide how to map source data, design the target schema, and define acceptance criteria for a pilot batch.

## 2. Profiling Source Data

Do not design schemas solely from column names or a handful of sample rows. Profile the entire data source, time ranges, and actual values.

### 2.1. Information That Must Be Inventoried

| Item | Questions to answer | Risk if skipped |
|---|---|---|
| Source and version | Pulling from InfluxDB 1.x, a 2.x TSM bucket, or another database? | Using the wrong database/bucket/measurement/table model |
| Source measurement or table | Which data types share the same meaning and structure? | Merging heterogeneous record types into one table |
| Column types | Integer, unsigned, decimal, float, boolean, string, timestamp, or JSON? | Type conflicts, precision loss, or queries needing constant casting |
| Nulls and missing values | Does null mean unmeasured, not applicable, or sensor fault? | Confusing missing values with 0, false, or empty string |
| Source keys | Is the primary key a single column or composite? Is it unique across history? | Points overwritten or merged due to duplicate identity |
| Time | Which column is event time, and is its unit seconds, milliseconds, microseconds, or nanoseconds? | Data shifted in time or falling outside retention |
| Tag candidates | Which attributes are filtered/grouped frequently and how many distinct values exist? | High cardinality on TSM or overly complex primary keys in v3 |
| Frequency and volume | Points per second/day, device count, retention, and growth rate? | Underestimating storage and ingest cost |
| Update rules | Is the source append-only or does it update existing records? | Mistaking InfluxDB for a database supporting arbitrary upserts |

### 2.2. Gathering Data Type and Value Statistics

For each column, collect at minimum:

- Declared type at the source and actual type observed in live data.
- Min, max, decimal places, maximum string length, and anomalous values.
- Counts of nulls, empty strings, and sentinels such as `-1`, `9999`, `N/A`, or `unknown`.
- Distinct value count, repetition rate, and rate of change.
- Whether any data exceeds the expected target type bounds.

Do not automatically interpret `0`, `-1`, or empty strings as null. Ask for their business meaning. For example, `0°C` is a valid measurement; `-1` might be an invalid negative retry count or an error code defined by the source system.

### 2.3. Checking Keys and Timestamps Before Choosing a Schema

Suppose the source has a table:

```sql
SELECT
    device_id,
    observed_at,
    COUNT(*) AS row_count
FROM staging.sensor_readings
GROUP BY device_id, observed_at
HAVING COUNT(*) > 1;
```

This query finds duplicate records by device and timestamp combination. If the source has its own primary key, inspect that key as well and determine why the same device/timestamp appears across multiple rows: data arriving from multiple sub-sensors, multiple measurements within the same cycle, or the source resending already processed records.

Do not delete duplicates just because two rows share a timestamp. Two real events can occur within the same millisecond. You must identify the true business key before deciding whether to merge, keep separate, or move an ID into the tag set.

Timestamps must be verified for both unit and timezone. Epoch value `1760000000` is seconds, `1760000000000` is milliseconds, and `1760000000000000000` is nanoseconds. Confusing units shifts time by thousands or millions of times. Line Protocol defaults to nanoseconds; if sending seconds, milliseconds, or microseconds, declare the corresponding precision on the write API or convert accurately to ns before writing. InfluxDB represents nanosecond timestamps as 64-bit integers, spanning `1677-09-21T00:12:43.145224194Z` to `2262-04-11T23:47:16.854775806Z`. Normalize time to UTC and preserve original event time when it differs from ingest time.

## 3. Mapping Data Types to InfluxDB

Line Protocol is the write format across InfluxDB 1.x, 2.x, and 3.x, though supported data types and validation rules differ by generation. The table below is a mapping guide; verify against the exact server and client versions before bulk loading.

### 3.1. Numeric Types

| Source type | InfluxDB 1.x/2.x (TSM) | InfluxDB 3 Core/Enterprise | Pre-migration decision |
|---|---|---|---|
| Signed integer | 64-bit integer, Line Protocol uses `i` suffix | 64-bit integer, `i` suffix | Verify min/max fit within signed 64-bit range |
| Unsigned integer | TSM versions support unsigned integer via `u` suffix; verify version and client compatibility | 64-bit unsigned integer, `u` suffix | Do not force to signed if source can exceed `2^63 - 1` |
| Decimal / floating point | Un-suffixed numbers default to 64-bit float | Default float is IEEE-754 64-bit | Check precision; consider storing smallest unit as integer |
| Boolean | Unquoted `true`/`false` | Unquoted `true`/`false` | Do not write `"true"` if boolean is desired; quoted values are strings |
| String | Field strings enclosed in double quotes | Field strings enclosed in double quotes | Bound length and standardize encoding |
| UUID / identifiers | Usually represented as string; tag or field depending on role | No dedicated SQL UUID type; represent as string | Do not convert IDs to numbers if leading zeros or characters must be preserved |
| JSON / nested structures | No dedicated JSON field type in basic Line Protocol model | No general SQL JSON/array type in supported type list | Extract queried attributes into dedicated columns; store raw JSON string only if raw payload lookup is needed |

In Line Protocol, un-suffixed numbers are typically interpreted as floats. Thus:

```text
sensor_reading temperature_c=21.75,battery_mv=3610i,alarm=false 1760000000123456789
sensor_reading temperature_c=21.75,battery_mv=3610,alarm="false" 1760000000123456789
```

The first line writes `battery_mv` as an integer and `alarm` as a boolean. The second line writes `battery_mv` as a float and `alarm` as a string. The two writes are not equivalent, even if the values look similar at a glance.

### 3.2. Decimals and Precision

InfluxDB 3 SQL has `BIGINT`, `BIGINT UNSIGNED`, `FLOAT`, `DOUBLE`, and string types, but does not offer a general SQL `DECIMAL` type like many relational databases. If data requires exact decimal precision, such as currency or accumulated energy:

1. If scale is fixed, store the smallest unit as an integer. For example, `12.34` currency units can be stored as `1234` cents and the scaling rule documented in the data contract.
2. If floating-point error is acceptable, use float and set an error threshold for reconciliation.
3. If exact decimal representation must be kept without arithmetic in InfluxDB, keep the original string in a string field; accept that arithmetic queries become more complex.

Do not convert every decimal to float just because Line Protocol accepts floating-point numbers. Check significant digits and conversion error using source boundary values.

### 3.3. Field Types Changing Over Time

In InfluxDB 1.x/2.x, a field's type cannot differ within the same shard. Different types can appear in different shards, though queries spanning multiple shards may require casting and type-merged results become unintuitive. For example, a `temperature` field initially float that receives `"sensor offline"` in a later batch triggers a type conflict if in the same shard.

InfluxDB 2.x does not allow changing the type of an already-stored field on disk via a simple schema alteration. The safe route is normally creating a new meaningfully named field, migrating data in a controlled manner to a new bucket, or running a separate transformation pipeline and reconciling.

For InfluxDB 3, keep a single stable type per column and check the types of a pilot batch before importing history. InfluxDB 3 Enterprise 3.12 can use explicit schema mode to pre-declare column names and field types; writes with mismatched types are then rejected. This schema mode is only available in Enterprise, not in Core.

## 4. Determining Point Identity and Primary Key

This decision directly determines whether data gets merged or overwritten during migration.

### 4.1. InfluxDB 1.x/2.x: Measurement + Tag Set + Timestamp

In TSM, a point is identified by measurement, tag set, and timestamp. Field keys are values inside the point; they do not make two points sharing the same measurement, tag set, and timestamp into two independent points.

When rewriting the same identity with a different field set, InfluxDB merges the old and new field sets. For duplicate field names, documented InfluxDB 2.x behavior is that the newer written value wins.

Example:

```text
device_status,device_id=TH-014 state="running",temperature_c=24.1 1760000000000000000
device_status,device_id=TH-014 state="stopped" 1760000000000000000
```

After the second write, these are not two independent events. They share the measurement, tag set, and timestamp; the `state` field is updated according to duplicate point rules, while `temperature_c` remains in the merged field set.

### 4.2. InfluxDB 3: Timestamp + Tag Set Is the Row Primary Key

In InfluxDB 3 Core, the primary key of a row is the timestamp combined with the point's tag set. The table name identifies the table holding the row. Tags with null values do not participate in the primary key's tag set. Fields do not belong to the primary key, so adding `event_id` as a field does not make two points with the same timestamp and tag set into two distinct rows.

There is an important difference on duplicate writes: InfluxDB 3 Core merges field sets for points sharing identity, but if two writes assign different values to the same field, the retained value is not guaranteed. Do not rely on request ordering or short delays to force the newer value to win. When multiple duplicates flush together, any one of the values may be persisted.

Therefore, **do not use duplicate overwrites as an upsert mechanism or to store latest state in InfluxDB 3**. For state data changing over time, write each transition as an append-only point with a unique timestamp based on event time, and query the latest record.

### 4.3. Mapping Primary Keys from Relational Databases

Do not mechanically copy an entire relational table's primary key into tags. Classify each component:

| Source key component | Consideration in InfluxDB |
|---|---|
| `device_id` identifying a sensor and filtered frequently | Usually a tag as device-identifying metadata |
| `site_id`, `region`, `service` | Tag if a common filter/group dimension with a controlled value set |
| `event_id` unique per record | Field if only needed for tracing; tag if required to participate in point identity |
| `observed_at` | Point timestamp if it is the observation/event time |
| `ingested_at` | Separate field if needed to compare ingest lag against event time |
| Measurements, states, payloads | Fields; they are observed data rather than identifying dimensions |

If two events for the same device can share the same timestamp and tag set yet must remain separate, decide upfront how to construct identity:

- If source timestamp resolution is fine enough that every event has a unique instant, use that event time as the timestamp.
- If events can collide in time yet must be distinguished, consider adding the ID to the tag set. This makes the ID part of the primary key but can sharply increase cardinality in TSM 1.x/2.x.
- If the unique ID does not need to be filtered on or distinguish points in InfluxDB, keep it as a field and accept that fields do not alter point identity.
- If the workload is actually an event ledger requiring per-row preservation by relational key, evaluate whether that portion of data fits time-series identity or should remain in a dedicated relational/event store.

Do not arbitrarily add nanoseconds to timestamps just to fabricate unique keys. Doing so alters event times. If a secondary sequence is needed, store the sequence as a field or design tags/identity per business rules while preserving the original event time.

## 5. Designing the Target Schema Before the First Write

### 5.1. Mapping Databases, Buckets, Measurements, and Tables

| Generation | Data container | Point structure descriptor |
|---|---|---|
| InfluxDB 1.x | Database + retention policy | Measurement |
| InfluxDB 2.x / Cloud TSM | Bucket | Measurement |
| InfluxDB 3 Core/Enterprise | Database | Table |

When moving from v2 to v3, a bucket corresponds to a database in InfluxDB 3 Core and a measurement corresponds to a table. Do not treat this purely as a rename: v3 has a columnar schema and row primary keys built from timestamp plus tag set. Source tables with heterogeneous structures must be re-evaluated.

### 5.2. Choosing Tag vs. Field by Usage

**Tags** fit metadata describing source or context and are frequently filtered or grouped on: `host`, `device_id`, `region`, `service`, `sensor_model`.

**Fields** fit measured values or variable properties: `temperature_c`, `pressure_kpa`, `battery_mv`, `is_alarm`, `message`, `event_id`.

An attribute is not automatically a tag simply because it was in the source system's primary key. Consider three factors simultaneously:

1. Does it distinguish data sources or common analytical dimensions?
2. Does the number of distinct values grow unboundedly with every record?
3. Does it need to participate in point identity to prevent records sharing timestamp/tag set from merging?

For instance, `request_id`, `trace_id`, UUID, email, random hash, and command line typically have very high variability. On TSM, making them tags can produce massive series counts and consume index memory. On v3, tag cardinality does not carry the same memory penalty as TSM, yet each tag remains a schema column and participates in the primary key; too many tags complicate the key and can reduce sort/query efficiency.

### 5.3. Keeping Schemas Homogeneous and Avoiding Colliding Column Names

Points within a measurement/table should follow a clear contract with the same set of tag keys and field keys. If source A sends `source`, `code`, `price` while source B sends `src`, `currency`, `cost`, `volume`, writing into one table creates many null columns and a sparse schema.

When two event types have clearly distinct attribute sets, consider splitting them into separate tables. Do not reuse the same name for a tag and a field inside the same InfluxDB 3 table; tags and fields are unique columns, and name collisions cause column conflicts.

Keep each attribute as a separate key. Avoid packing multiple attributes into a measurement name or a single tag like `sensor=plant-a.model-m2.id-TH014`; that forces queries to use regex and makes schema evolution difficult. Use independent tags such as `site`, `model`, `device_id`.

### 5.4. Schema Characteristics Specific to InfluxDB 3

In InfluxDB 3 Core, the first write determines the physical column order of the table. Columns appearing earlier generally enjoy advantages when filtering/querying. Therefore, before sending the first batch:

1. Review which tags common queries will filter on.
2. Order the most frequently filtered tags first, followed by less queried tags.
3. Write a sample schema batch containing all expected tags/fields rather than letting a small test batch lock in an unintended column order.
4. Keep column counts reasonable; overly wide schemas raise ingest, sort, and query costs.

Do not add a tag/field with the same name as an existing column. Tags added after the first write are placed at the end of the column order; established column order cannot be changed by reordering Line Protocol lines in later batches.

### 5.5. Explicit Schema Mode in InfluxDB 3 Enterprise 3.12

Starting in InfluxDB 3 Enterprise 3.12, databases can be created with `schema_mode = explicit`. In this mode, tables and columns must be declared upfront; writes containing undeclared tables or columns are rejected. This is a useful way to control schema drift when preparing a migration with a fixed data contract.

```bash
influxdb3 create database \
  --schema-mode explicit \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  migration_target

influxdb3 create table \
  --database migration_target \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --tags site,device_id \
  --fields temperature_c:float64,battery_mv:int64,alarm:bool \
  sensor_reading
```

These commands illustrate declaring databases, tables, tags, and fields. Substitute names, column types, and tokens according to the approved schema; check syntax with the CLI matching your deployed version before running in production. Always declare at least one field when creating a table; in Enterprise 3.12 with the upgraded storage engine, a tag-only table without fields may not be queryable.

Limitations to know:

- Explicit schema mode is only in InfluxDB 3 Enterprise; Core rejects requests to create a database in this mode.
- The schema mode is fixed when creating the database; an implicit database cannot be converted to explicit or vice versa.
- Schema evolution is add-only: columns can be added, but declared columns cannot be deleted, renamed, or have their types altered.
- If a column is added on one cluster node, other nodes must synchronize the catalog before accepting writes to the new column.

Explicit schema enforces declared tables, columns, and types; it does not replace business rule validation such as value ranges, measurement units, decimal scaling, or null semantics. Therefore, finalize mappings and column lists before creating an explicit database. If frequent type changes or renames are still expected, resolve them in a staging database or create a new target database rather than expecting in-place schema edits.

## 6. Estimating Cardinality by Version

Cardinality is not point count. One device can write millions of points yet create only a single series if the measurement and tag set never change. Conversely, adding each new tag value can generate additional series combinations.

### 6.1. InfluxDB 1.x/2.x: Tag Index and High Cardinality

In TSM, measurements and tags are indexed to accelerate queries. InfluxDB 2.x series cardinality is the number of distinct measurement and tag set combinations stored/indexed. Tags holding continuously changing values such as UUIDs, request IDs, hashes, or random strings can cause combination counts to grow rapidly, driving up index memory and operational pressure.

Initial estimate per measurement:

```text
series_estimate ≈ number of actual tag set combinations
upper_bound ≈ distinct(tag_1) × distinct(tag_2) × ... × distinct(tag_n)
```

The product of distinct counts is only an upper bound. Correlated tags may not form every combination. For example, `region` depends on `site` because each site belongs to only one region; use actual data to count distinct tag sets rather than merely multiplying nominal counts.

Example measurement with:

- `region`: 5 values.
- `site`: 80 values, each belonging to one region.
- `device_id`: 12,000 values.
- `firmware`: 6 values.

Naive upper bound is `5 × 80 × 12,000 × 6 = 28,800,000` combinations. Actual count may be lower due to dependencies or devices not running every firmware/site. Even so, this signals the need to measure actual cardinality before importing.

To reduce TSM cardinality:

- Do not put timestamps, request IDs, trace IDs, random UUIDs, or per-row values into tags if filtering/indexing by them is unnecessary.
- Put measurements, counters, variable payloads, and unique values into fields.
- Use tags for dimensions used frequently for filtering/grouping with a reasonable value set.
- Do not create new measurements or keys per data value; keep measurement/key names stable.
- Use the cardinality commands/APIs of your exact version to confirm estimates on actual data.

### 6.2. InfluxDB 3: Cardinality No Longer Shares TSM's Limits

InfluxDB 3 Core uses a storage engine supporting very high tag value and series cardinality; tag cardinality does not cause the same overall performance degradation as index memory in prior versions. Consequently, do not blindly apply every TSM high-cardinality threshold to v3.

That does not mean every column should become a tag. In v3, the tag set participates in the row primary key. Too many tags complicate the primary key and can affect sorting; too many tags and fields produce a wide schema, increasing ingest/persist overhead and forcing queries to process many columns. Tables still have configurable column count limits.

Distinguish two metrics:

| Concept | TSM 1.x/2.x | InfluxDB 3 |
|---|---|---|
| Many tag values | Can increase index memory and cause high-cardinality pressure | Does not incur the same overall performance penalty for cardinality |
| Many tag keys in one table | Increases tag set combinations and series count | Makes the primary key more complex |
| Many field/tag columns | Increases series/metadata and schema complexity | Creates wide schema, increases persist/query cost, and may hit column limits |
| Per-row unique ID | Very expensive for cardinality as a tag | Not penalized the same way, yet still a column/key; use only if needed for identity or queries |

The migration goal is not zero cardinality or pushing every distinct value into fields. The goal is a schema that accurately represents identity, supports real queries, and fits the target storage engine.

## 7. Example Mapping Before Loading Sensor Data

Suppose a relational source has a `sensor_readings` table:

| Source column | Source type | Meaning |
|---|---|---|
| `row_id` | BIGINT | Technical ID of the source record |
| `device_id` | VARCHAR | Sensor identifier |
| `site_code` | VARCHAR | Installation site |
| `firmware_version` | VARCHAR | Firmware version |
| `observed_at` | TIMESTAMP | Time sensor sampled |
| `temperature` | DECIMAL(8,3) | Temperature in Celsius |
| `battery_mv` | INTEGER | Battery voltage in mV |
| `alarm` | BOOLEAN | Alert flag |
| `payload` | JSON | Raw payload from device |

A viable mapping if the system has one sample per device at each timestamp:

| Target attribute | Kind | Reason |
|---|---|---|
| Table `sensor_reading` | Table/measurement | One stable measurement structure |
| `site`, `device_id` | Tag | Common identifying and filtering dimensions |
| `firmware` | Tag or field | Tag if frequently grouped by and version count is bounded; field if only needed for tracing |
| `temperature_c` | Float field | Decimal measurement value, accepting checked float error |
| `battery_mv` | Integer field | Integer with clear unit |
| `alarm` | Boolean field | True/false status |
| `row_id` | Integer field or omit | Technical ID does not need to be a tag unless participating in identity |
| `payload_json` | String field or store separately | Keep in InfluxDB only if payload lookup is needed; extract queried attributes into dedicated fields |
| `observed_at` | Timestamp | Event time of measurement |

Line Protocol example:

```text
sensor_reading,site=plant-a,device_id=TH-014,firmware=2.4.1 temperature_c=23.125,battery_mv=3610i,alarm=false,row_id=987654321i 1760000000123456789
```

This example assumes `device_id + timestamp` uniquely identifies a measurement. If there are multiple independent measurements for the same device and timestamp, the mapping must be reviewed before use. `row_id` is a field so it does not participate in point identity; to distinguish points when timestamp/tag set collide, resolve identity using timestamp or tags per Section 4.

If `temperature` must retain exact three-decimal precision, it can be converted to `temperature_milli_c=23125i` instead of float; schema documentation must explicitly note the `1/1000 °C` scale. Never allow one batch to write `temperature_c=23.125` while another batch writes `temperature_c="23.125"` or inadvertently writes an integer.

## 8. Pre-Bulk-Load Verification Workflow

### Step 1 — Lock the Data Contract

Build a mapping table for each measurement/table: target name, tag keys, field keys, field types, units, timestamp precision, identity key, and null handling. Document which fields must not be added to the schema automatically.

### Step 2 — Measure Cardinality and Check Duplicates

Count distinct values per tag candidate, actual tag set combinations, and duplicate points by timestamp plus business key. Run checks per measurement/table rather than only looking at total source row count.

### Step 3 — Standardize Data in Staging

- Normalize timezone to UTC and timestamp units.
- Convert numbers to target types, checking for overflow and scaling.
- Standardize booleans and string encoding.
- Separate event types with different structures.
- Resolve duplicates according to business rules; do not let the engine decide which record wins.
- Log counts of dropped, type-converted, missing, or invalid rows.

### Step 4 — Write a Small Batch to a Test Database/Bucket

Load a representative slice of data covering normal values, min/max, nulls, historical data, multiple tag combinations, and duplicate cases. Inspect write API responses and partial/rejected write logs. For InfluxDB 3 Enterprise explicit schemas, confirm all tables/columns are declared and write types match defined types.

### Step 5 — Reconcile After Write

Cross-check at minimum:

- Expected total row/point count per time range.
- Min/max timestamps and time resolution.
- Min/max, sum, count, and selected percentiles of key numeric fields.
- Null/missing field rates and boolean/string value distributions.
- Counts of devices/sites/regions and actual cardinality.
- Points sharing identity; verify no independent events were merged.
- Common business queries can filter by tags and return accurate results.

Do not compare total row count alone. Two datasets with identical row counts can still differ in time, type, unit, or point identity.

### Step 6 — Approve Bulk Load

Only begin bulk loading when:

- No unexplained type conflicts remain.
- Timestamps have verified unit, timezone, and precision.
- Target point keys preserve records that must remain separate.
- TSM cardinality fits verified memory/index budgets; v3 schemas are not overly wide or overloaded with unnecessary tags.
- No colliding tag/field keys or unexpected schema drift exist.
- Pilot batch has been queried and reconciled against the source.
- Retry/idempotency rules match duplicate behavior of the exact target version.

## 9. Common Preflight Pitfalls

| Mistake | Manifestation | Prevention |
|---|---|---|
| Integer interpreted as float | `count=10` instead of `count=10i` | Determine types and Line Protocol suffixes before export |
| Quoted `"true"` interpreted as string | Boolean queries fail to filter properly | Write booleans unquoted |
| Decimals lose precision | Currency/energy values off in last digits | Use scaled integers or approved error rules |
| Milliseconds treated as nanoseconds | Data lands at wrong time | Declare precision on write API and check min/max timestamps |
| Unique ID placed in tag on TSM | Series cardinality and memory spike | Put ID in a field if not needed for identity/filtering |
| ID is only a field while timestamp/tag set collide | Independent events get merged | Redesign point identity; fields are not primary keys |
| Overwriting same primary key in InfluxDB 3 | Old/new value becomes non-deterministic | Use append-only and unique event timestamps |
| Heterogeneous schemas written to one table | Table accumulates many null columns | Split tables by data structure |
| Arbitrarily adding tags after first write in v3 | Column order suboptimal for queries | Finalize query priorities and tag order before first write |
| Changing field type after loading | Writes rejected or require conversion pipeline | Lock type contract, create new field/table/database when changing types |

## 10. Pre-Load Evaluation Checklist

- [ ] Confirmed source/target versions and storage engines.
- [ ] Inventoried measurements/tables and data time ranges.
- [ ] Profiled actual types, min/max, nulls, and anomalous values for each field.
- [ ] Checked signed/unsigned bounds, decimal scale, and 64-bit limits.
- [ ] Identified source timestamp, UTC normalization, precision, and event time column.
- [ ] Checked for timestamps outside InfluxDB's 64-bit nanosecond range.
- [ ] Distinguished technical keys, business keys, tag sets, and timestamps.
- [ ] Checked duplicates against the expected target identity.
- [ ] Decided tags/fields based on query patterns and data variability.
- [ ] Estimated cardinality individually per measurement/table on TSM.
- [ ] Evaluated tag key count, column count, and primary key complexity on InfluxDB 3.
- [ ] Kept schemas uniform and avoided colliding tag/field names.
- [ ] Ordered tags by query priority before the first write to a v3 table.
- [ ] If using Enterprise 3.12 explicit schema, declared tables/columns and accepted add-only limitations.
- [ ] Loaded pilot batch, checked write errors, and reconciled results with source.
- [ ] Defined retry/idempotency and duplicate handling per target version.

## 11. Key Takeaways

- InfluxDB TSM 1.x/2.x and InfluxDB 3 differ significantly in cardinality, schemas, and duplicate points; do not apply a single rule across all generations.
- Fields are measured data; tags are metadata participating in indexes or primary keys. Source IDs should only be tags when filtering or point distinction requires it.
- Timestamp is part of point identity. Wrong units or precision can skew data or create unintended duplicates.
- InfluxDB 1.x/2.x do not allow arbitrary field type changes within the same shard; InfluxDB 3 likewise needs a stable column schema, and Enterprise 3.12 explicit schema mode can lock the data contract before writes.
- In InfluxDB 3, identical table + timestamp + tag set form the same primary key. Duplicate overwrites are non-deterministic; use append-only for state history.
- InfluxDB 3 tolerates high tag cardinality better than TSM, but overly wide schemas and primary keys with too many tags still hurt performance.
- Migration is only ready when types, identities, timestamps, schemas, and cardinality have all been verified on a representative batch.

## 12. Official References

1. [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — points, measurements, tag sets, and field sets.
2. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — data types, precision, and field type discrepancies.
3. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — field type change limits in TSM.
4. [InfluxDB OSS 2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — choosing tags/fields and designing schemas to reduce cardinality.
5. [InfluxDB OSS 2 — Frequently asked questions](https://docs.influxdata.com/influxdb/v2/reference/faq/) — cross-shard field type discrepancies, duplicate points, and timestamp precision.
6. [InfluxDB OSS 2 — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/) — causes and measurement of high cardinality.
7. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — database/table, primary key, tag/field, column order, wide and sparse schemas.
8. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — data types, timestamps, duplicate points, and append-only patterns.
9. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — supported and unsupported SQL/Arrow types.
10. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — explicit schema mode, column declarations, add-only limits, and version requirements.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — schema changes, bulk import, and catalog compatibility by version.
