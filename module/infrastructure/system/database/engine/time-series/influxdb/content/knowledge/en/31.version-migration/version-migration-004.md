# Mapping Buckets, Measurements, and Tags to Databases and Tables in InfluxDB 3

## Objectives and Scope

When migrating from InfluxDB 1.x or 2.x to InfluxDB 3 Enterprise, most data can still be represented using familiar line protocol. The critical task is accurately mapping storage boundaries and schemas:

- An InfluxDB 2.x bucket becomes a database in InfluxDB 3.
- An InfluxDB 1.x/2.x measurement becomes a table.
- Tag keys/values become tag columns with string values.
- Field keys/values become typed field columns.
- The timestamp remains the `time` column, storing the point's instant in UTC Unix time.

For InfluxDB 1.x, retention policies (RPs) require extra handling: database and RP are combined into a single database in InfluxDB 3. If compatibility with InfluxQL and v1 DBRP conventions is still required, use database names in the form `database_name/retention_policy_name`.

This lesson focuses on data model mapping, schemas, and steps to move data to the target. Examples target current InfluxDB 3 Enterprise; certain schema enforcement and table retention features depend on the Enterprise version. Simply keeping the same bucket or measurement names is not enough to guarantee a successful migration.

After this lesson, you will be able to build a database/RP or organization/bucket mapping table, convert measurements to tables, classify tags/fields/time, choose retention periods, resolve schema conflicts, write line protocol, and verify data post-migration.

## 1. Cross-Generation Data Map

### 1.1. General Mapping

| Source component | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
|---|---|---|---|
| Storage scope | Database + retention policy | Organization + bucket | Database |
| Data group | Measurement | Measurement | Table |
| Series-identifying metadata | Tag key/value | Tag key/value | Tag column/value |
| Measured values | Field key/value | Field key/value | Typed field column/value |
| Instant in time | Timestamp | Timestamp | `time` |
| Retention duration | RP duration | Bucket retention | Database/table retention period |
| Primary query | InfluxQL | Flux or InfluxQL compatibility | SQL or InfluxQL |

Two key equivalences:

```text
InfluxDB 2 bucket          -> InfluxDB 3 database
InfluxDB 1/2 measurement   -> InfluxDB 3 table
```

An InfluxDB 3 database can contain multiple tables. When a legacy bucket has multiple measurements, you normally create one target database for that bucket and write each measurement to a corresponding table.

### 1.2. InfluxDB 1.x Model

In v1, a database can have multiple retention policies. Each RP defines retention duration, replication factor, and shard group duration. Measurements and tag sets reside within a database/RP scope.

Example:

```text
Database: plant_metrics
  RP: autogen       (no expiration)
    measurement: temperature
    measurement: pressure
  RP: short_term    (retain 7 days)
    measurement: temperature
    measurement: pressure
```

If you need to keep both data groups with different retention periods in InfluxDB 3, create two target databases:

| Source DB/RP | Target database | Target retention period |
|---|---|---|
| `plant_metrics/autogen` | `plant_metrics/autogen` | `none` |
| `plant_metrics/short_term` | `plant_metrics/short_term` | `7d` |

Both databases can have tables with the same names such as `temperature` and `pressure`. Data from the two RPs is not mixed into the same database if they require separate retention policies.

### 1.3. InfluxDB 2.x Model

In v2, a bucket is the unit holding data and retention period. Organizations manage scopes for users, tokens, and buckets. A bucket can contain multiple measurements.

Example:

```text
Organization: factory-east
  Bucket: telemetry
    measurement: temperature
    measurement: motor_status
    measurement: energy
```

Mapping:

| v2 Source | InfluxDB 3 Target |
|---|---|
| Organization `factory-east` | Does not become a separate database layer |
| Bucket `telemetry` | Database `factory-east-telemetry` or equivalent unique name |
| Measurement `temperature` | Table `temperature` |
| Measurement `motor_status` | Table `motor_status` |
| Measurement `energy` | Table `energy` |

A v2 organization is an administrative scope; a v3 database is a data container scope. If multiple organizations have buckets with colliding names, prefix the database name with the organization to avoid collisions and record it in the source-to-target mapping table. User/token permissions must be redesigned around Enterprise auth/RBAC mechanisms; do not assume legacy organizations are automatically converted into databases.

## 2. Databases, Tables, and Columns in InfluxDB 3

### 2.1. Database as the Storage Boundary

A database is a logical container holding time-series data. A database can have many tables, each representing a type of data with an appropriate tag/field structure.

For example, the `factory_east` database can contain `temperature`, `pressure`, `motor_status`, and `energy`. Do not create a database per measurement if they originally belonged to the same bucket and share access permissions/retention. Conversely, separate databases when different security boundaries, retentions, ownerships, or data lifecycles are needed.

### 2.2. Table Equivalent to Measurement

The measurement name in line protocol becomes the table name. For example:

```text
temperature,site=plant-a,sensor_id=s-001 value=26.4 1700000000000000000
```

In InfluxDB 3, `temperature` is the table; `site` and `sensor_id` are tag columns; `value` is a field column; `time` is the timestamp.

A bucket can contain multiple measurements, so a target database can contain multiple tables. Do not merge all measurements into one table just to reduce database count; each table should represent a group of data with a relatively uniform schema.

### 2.3. Tag, Field, and Time Columns

| Component | Role | Data type |
|---|---|---|
| Tag | Metadata identifying source/context | String |
| Field | Measured value or property of the point | `float64`, `int64`, `uint64`, `string`, `bool` |
| `time` | Timestamp when point was recorded | Unix timestamp, nanosecond precision |

Tag values are strings only. Field values are typed as floating point, signed/unsigned integer, string, or boolean. `time` is neither a tag nor a field; it is a dedicated time column and cannot be null.

### 2.4. Primary Key of a Row

In InfluxDB 3 Enterprise, the primary key of a row is the combination:

```text
time + entire tag set of the point
```

Fields are not part of the primary key. Two points with the same table, timestamp, and tag set share the same identity, even if their field sets differ. Null tag values do not participate in the primary key's tag set.

This matters during imports or dual-writes: if two streams write the same timestamp and tag set but write different values for the same field, do not rely on overwrite behavior to guarantee the latest value. InfluxDB 3 Enterprise does not guarantee deterministic results for duplicate point overwrites; use a unique timestamp for each change or control backfill/live-write windows.

## 3. Mapping v2 Buckets to v3 Databases

### 3.1. One Bucket to One Database

This is the easiest default rule to manage:

```text
v2 organization = factory-east
v2 bucket       = telemetry

v3 database     = factory-east-telemetry
```

The database name does not have to match the bucket name. You can keep `telemetry` if that name is unique across the entire cluster. If multiple organizations share bucket names, create unique database names following an internal naming convention.

### 3.2. Organizations Are Not a Schema Layer in v3

Do not map an entire organization into a single database if the organization contains multiple buckets needing separate retentions, access permissions, or lifecycles.

| Organization | Bucket | Target database |
|---|---|---|
| `factory-east` | `telemetry` | `factory-east-telemetry` |
| `factory-east` | `audit` | `factory-east-audit` |
| `factory-west` | `telemetry` | `factory-west-telemetry` |

Maintain a mapping manifest containing organization ID/name, bucket ID/name, target database, and target tokens/permissions. A bucket ID is not a database name; do not use IDs as names without a clear operational reason.

### 3.3. Bucket Retention

A v2 bucket has a retention period. When creating the v3 database, set the corresponding retention period:

```bash
influxdb3 create database --retention-period 90d factory-east-telemetry
```

If the bucket does not expire, use `none` or leave the default non-expiring setting. Do not skip retention when creating a database: v3 databases do not expire data by default.

In Enterprise, tables can have individual retentions that override the database retention. If a legacy bucket used the same retention for every measurement, database retention is sufficient; if a single table needs to be kept longer or shorter, use table-level retention according to the capabilities of your running Enterprise release.

## 4. Mapping v1 Databases and Retention Policies

### 4.1. Each DB/RP Combination to a Target Database

InfluxDB 3 no longer has retention policies as separate objects in the data model. A v3 database has a retention period. Because InfluxQL still uses the v1 database/retention policy convention, InfluxDB 3 supports the naming convention:

```text
database_name/retention_policy_name
```

Examples:

| v1 Database | v1 RP | v3 Database | Retention period |
|---|---|---|---|
| `db` | `rp` | `db/rp` | According to RP duration |
| `telegraf` | `autogen` | `telegraf/autogen` | `none` |
| `webmetrics` | `1w-downsampled` | `webmetrics/1w-downsampled` | `7d` |

This convention helps InfluxQL DBRP mapping recognize legacy databases/RPs. The `/` in the database name is a v1 compatibility delimiter, not an indication that v3 still creates retention policy objects.

### 4.2. Do Not Confuse RP Name with Retention Duration

`short_7d` is a retention policy name, while `7d` is a retention duration. These two values may be identical or different. During migration, record both the RP name to preserve DBRP identification for InfluxQL and the RP duration to configure the v3 database retention period.

Example:

```bash
influxdb3 create database --retention-period 7d telegraf/short_7d
```

### 4.3. RP Semantics Do Not Transfer Completely

A v1 retention policy can contain duration, replication factor, and shard group duration. In InfluxDB 3, duration maps to retention period; replication factor and shard group duration do not become properties of the retention period.

Enterprise HA/replication design is a separate cluster architecture decision. Do not infer v1 replication factor from the number of query nodes, compactor nodes, or database retention periods.

### 4.4. Infinite Retention Values

In v1/v2, duration `0` was commonly used to indicate non-expiring data. In InfluxDB 3, use `none` for infinite retention. `0d` or `0h` in InfluxDB 3 means data expires immediately at query time, which is not equivalent to infinite retention.

This is a dangerous migration pitfall: copying `0d` verbatim from legacy configurations into v3 can render data unqueryable. Normalize all non-expiring values to `none`.

## 5. Mapping Measurements to Tables

### 5.1. Keep One Measurement as One Table

Source example:

```text
Database/RP: plant_metrics/autogen
  measurement: temperature
  measurement: pressure
  measurement: motor_status
```

Target:

```text
Database: plant_metrics/autogen
  table: temperature
  table: pressure
  table: motor_status
```

Each measurement keeps its own table name unless renaming is required to meet naming restrictions or fix schemas. When renaming, record the mapping to update queries, dashboards, and applications.

### 5.2. Check Measurement Names Before Migrating

Table names in InfluxDB 3 Enterprise are case-sensitive. Prefer ASCII letters, numbers, underscores, and hyphens; names should start with a letter or digit. Names containing spaces, dots, or special characters can cause friction with APIs and SQL.

| Legacy measurement | Target table | Reason |
|---|---|---|
| `sensor.temperature` | `sensor_temperature` | Avoid dots |
| `motor status` | `motor_status` | Avoid spaces |
| `HTTP-Requests` | `http_requests` | Standardize casing and conventions |

Do not rename silently. Update the mapping manifest, SQL/InfluxQL queries, dashboards, and Telegraf configurations in the same cutover wave.

### 5.3. Do Not Mechanically Merge Measurements with Different Schemas

A table should have relatively uniform tag keys and field keys across rows. Merging unrelated measurements into a single table can yield a wide and sparse schema with many null columns.

| Measurement | Tags | Fields |
|---|---|---|
| `temperature` | `site`, `sensor_id` | `value`, `quality` |
| `motor_status` | `site`, `motor_id` | `rpm`, `running`, `fault_code` |

These two data types have different entities and fields; keeping two tables makes queries clear and schemas compact.

## 6. Mapping Tags to Tag Columns

### 6.1. Tags Remain String Metadata

Tag keys and values in line protocol continue to become tag columns/values. Example:

```text
temperature,site=plant-a,sensor_id=s-001,zone=north value=26.4 1700000000000000000
```

| Source | Target |
|---|---|
| Measurement `temperature` | Table `temperature` |
| Tag `site=plant-a` | Tag column `site`, value `plant-a` |
| Tag `sensor_id=s-001` | Tag column `sensor_id`, value `s-001` |
| Tag `zone=north` | Tag column `zone`, value `north` |
| Field `value=26.4` | Field column `value`, type float |
| Timestamp | Column `time` |

Tags fit metadata identifying source or context such as `host`, `region`, `site`, `sensor_id`, `device_type`, and `status_code`.

### 6.2. Do Not Convert Tags to Fields Solely Because of High Cardinality

InfluxDB 3 supports very high tag value and series cardinality; tag value cardinality no longer incurs the same global penalty as TSM. Nevertheless, the tag set remains part of the primary key. Too many tag columns complicate the primary key and can degrade sorting performance.

Choose tags for identifying attributes frequently used for filtering/joining; choose fields for measured values or analytical data. Do not arbitrarily make every dynamic value a tag.

### 6.3. Tag Values Must Be Strings

In line protocol, tag values are always strings. If a v1/v2 source placed numeric values in a tag, v3 still stores it as a string. If arithmetic calculations are required, consider making that attribute a field after intentionally adjusting the schema and column name.

Example:

```text
# Tag: rack_id is identifying metadata
temperature,rack_id=12 value=25.1

# Field: rack_id is a numeric value for calculation
temperature value=25.1,rack_id=12i
```

These two representations are not equivalent. Choose the representation suited to queries and primary keys before writing data.

### 6.4. Tag Keys of a Table Should Be Stable

In InfluxDB 3 Enterprise, a table's tag columns are immutable in the sense that you cannot arbitrarily convert an existing tag into a field or change a column's type. Additional tag/field columns can be added via supported schema evolution, but you should not rely on altering existing column kinds.

If a source uses the same column name sometimes as a tag and sometimes as a field, rename one side prior to import. Missing tags on a point can have null values; empty tag values are invalid in line protocol, so omit the tag from the point instead of sending `key=`.

## 7. Mapping Fields to Field Columns

### 7.1. Fields Are Typed Measured Data

Example:

```text
temperature,site=plant-a,sensor_id=s-001 value=26.4,quality=98i,calibrated=true,unit="celsius" 1700000000000000000
```

| Field key | Value | Column type |
|---|---:|---|
| `value` | `26.4` | `float64` |
| `quality` | `98i` | `int64` |
| `calibrated` | `true` | `bool` |
| `unit` | `"celsius"` | `string` |

Line protocol defaults numeric literals to floats; the `i` suffix indicates signed integer and `u` indicates unsigned integer. Strings must be enclosed in double quotes; booleans are not quoted.

### 7.2. Standardize Data Types Before Import

A field key should have a consistent meaning and data type across the entire table. If the same field `value` is sometimes numeric and sometimes a string like `"N/A"`, normalize it before writing:

- Convert error values to null/omit the field, or
- Move string values to a different field name like `value_text`, keeping `value` numeric, or
- Split differing data types into separate tables if they represent different entity types.

Do not use strings for every field just to avoid type conflicts. Properly typed numeric fields enable far more efficient querying, comparison, and aggregation.

### 7.3. Tag and Field Names Cannot Collide Within One Table

TSM may allow some legacy schemas containing tags and fields with identical names, whereas InfluxDB 3 stores them as unique columns within a table. If a table has both tag `temp` and field `temp`, writes are rejected due to a column conflict.

Invalid source example:

```text
home,room=Kitchen,temp=F co=0i,hum=56.6,temp=71.0 1672531200000000000
```

If both a tag and a field are named `temp`, rename one side, for example:

```text
home,room=Kitchen,tempScale=F co=0i,hum=56.6,temp=71.0 1672531200000000000
```

Rename directly in the exported line protocol or in a transform step before writing. Record old/new mappings to update queries.

## 8. Timestamps and Time Units

Source timestamps continue to populate the `time` column. InfluxDB 3 stores UTC timestamps with nanosecond precision. When migrating data, preserve the actual measurement instant and specify the numeric timestamp's precision.

| Source timestamp | Precision |
|---|---|
| `1700000000` | seconds |
| `1700000000000` | milliseconds |
| `1700000000000000` | microseconds |
| `1700000000000000000` | nanoseconds |

If sending data via v1/v2 compatibility APIs, declare the corresponding precision. With the v3 API, you can specify `precision=second`, `millisecond`, `microsecond`, or `nanosecond`; `auto` mode infers precision from the magnitude of the timestamp number.

Do not multiply timestamps by 1,000,000,000 if the source is already in nanoseconds. Wrong precision can shift data by many years, breaking retention and time-range queries.

Write example with millisecond precision:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory_east&precision=millisecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a value=26.4 1700000000000"
```

Write example with nanosecond precision:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory_east&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a value=26.4 1700000000000000000"
```

## 9. Retention Periods During Conversion

### 9.1. v1 Retention Policy to Database Retention

RP duration is converted into the target database's retention period. If a v1 database has multiple RPs with different durations, create one target database per DB/RP combination to avoid altering data lifecycles.

### 9.2. v2 Bucket Retention to Database Retention

A v2 bucket has a retention period; when mapping a bucket to a database, set the matching database retention. If per-measurement retention differences are needed, Enterprise provides table-level retention to override database retention.

### 9.3. Table Retention

Example where a database has a 90-day retention but the `debug_metrics` table retains only 7 days:

```bash
influxdb3 create database --retention-period 90d factory_east
influxdb3 create table --database factory_east --tags host --fields value:float64 --retention-period 7d debug_metrics
```

Table-specific retention overrides database retention for that table. Other tables in the database continue using 90 days.

### 9.4. Distinguishing Queryable Window from Physical Deletion Time

Once a data point exceeds its retention period, it is no longer returned in queries; cleaning objects out of storage happens during retention enforcement and compaction. Do not immediately use object store disk usage to conclude retention is not working.

## 10. Naming and Schema Limits

### 10.1. Database Names

Enterprise database names have length and character limits. Use ASCII letters, digits, `_`, `-`; a single `/` may be used to encode a v1 RP. Do not use spaces, dots, or special characters. Database names are case-sensitive.

The database name limit is at most 511 ASCII characters. At most one `/` is allowed; it cannot appear at the start or end of the name. Therefore, when concatenating v1 database and RP, check total length and ensure exactly one delimiter.

| Valid | Avoid |
|---|---|
| `factory_east` | `factory east` |
| `plant-metrics` | `plant.metrics` |
| `telegraf/autogen` | `telegraf/autogen/extra` |

If legacy DB/RP names are too long or contain invalid characters, create normalized database names and maintain an explicit mapping.

### 10.2. Table Names and Column Names

Table names, tag keys, and field keys should start with a letter or digit; prefer alphanumeric characters, `_`, and `-`. Table names are case-sensitive. Column names cannot collide between tags and fields within the same table.

Avoid naming a field/tag key `time`; that is the reserved timestamp column name.

### 10.3. Column and Table Count Limits

In InfluxDB 3 Enterprise, current documentation states the default limits:

- Maximum 100 databases.
- Maximum 10,000 tables cluster-wide.
- Maximum 500 columns per table, including the `time` column.

A table therefore has up to 499 tag/field columns by default. Limits can be configured, but raising them too high creates wide schemas and degrades performance. Before migrating, inventory measurements with excessive tag/field keys; consider splitting field groups into logical tables rather than unconditionally raising limits.

## 11. Choosing Schema Mode for the Target Database

### 11.1. Implicit Schema Mode

This is the default. When writing line protocol that references a table or column that does not yet exist, InfluxDB 3 Enterprise creates the schema from the incoming data. This fits fast workload migrations where schemas have already been vetted.

Example:

```bash
influxdb3 create database --retention-period 90d factory_east
```

Then write line protocol into the database; tables and columns are created from measurements, tags, and fields.

### 11.2. Explicit Schema Mode

Enterprise supports explicit schema mode to declare databases, tables, and columns prior to writing. Writes referencing undeclared tables/columns or mismatched types are rejected. This mode fits migrations requiring a strict schema contract.

Example:

```bash
influxdb3 create database --schema-mode explicit --retention-period 90d factory_east
influxdb3 create table --database factory_east --tags site,sensor_id --fields value:float64,quality:int64 temperature
```

The schema mode is chosen at database creation time and cannot be changed afterward. Core does not support explicit schema mode; this lesson focuses on Enterprise. On Enterprise 3.12 clusters, the catalog must commit feature level 3.12 before creating explicit databases; ensure all nodes are upgraded as required before enabling it.

### 11.3. Limited Schema Evolution

Enterprise allows adding tag/field columns using `influxdb3 update table`. Schema evolution is add-only: you cannot delete, rename, or change the type of an existing column. Consequently, fixing source schema issues after import typically requires creating a new table/database and re-migrating data under the updated mapping.

## 12. Preparing the Mapping Table Before Migration

Do not start exporting without a mapping manifest. A minimal manifest should include:

| Field | Meaning |
|---|---|
| Source product/version | InfluxDB 1.x or 2.x and specific release |
| Source organization | v2 organization if applicable |
| Source database/bucket | v1 database or v2 bucket |
| Source retention policy | v1 RP if applicable |
| Target database | v3 database name |
| Source measurement | Source measurement name |
| Target table | Target table name |
| Tag mapping | Legacy tag keys and new names if changed |
| Field mapping | Field keys, data types, and conversions |
| Timestamp precision | `s`, `ms`, `us`, or `ns` |
| Retention | Source duration and target retention period |
| Exceptions | Conflicting names, mismatched data types, fields to split |

Mapping example:

| Source | Target |
|---|---|
| v2 org `factory-east` | Prefix in naming manifest |
| v2 bucket `telemetry` | database `factory-east-telemetry` |
| measurement `temperature` | table `temperature` |
| tags `site`, `sensor_id` | tag columns `site`, `sensor_id` |
| field `temp_c` | field `temp_c:float64` |
| field `quality` | field `quality:int64` |
| bucket retention 90d | database retention `90d` |

## 13. Migration Workflow from InfluxDB 1.x

### 13.1. Inventory Databases and RPs

List databases, retention policies, measurements, tag keys, field keys, field types, and data time ranges. Each DB/RP combination needs a target database if separate retention or InfluxQL compatibility must be maintained.

Inspect schemas for colliding tag/field names and measurements with too many columns. Fix these before exporting; do not wait for write failures at the target to discover them.

### 13.2. Export Line Protocol

Use InfluxDB 1.x's `influx_inspect export` to export data. Export each database/RP combination into a separate file:

```bash
influx_inspect export -lponly -database plant_metrics -retention autogen -out plant_metrics_autogen.lp
```

`-lponly` exports line protocol without InfluxQL DDL/DML headers. If data or WAL directories are in non-default locations, specify `-datadir` and `-waldir` per v1 instructions.

### 13.3. Create Target Databases

If RP `autogen` does not expire:

```bash
influxdb3 create database --retention-period none plant_metrics/autogen
```

If RP `short_7d` retains 7 days:

```bash
influxdb3 create database --retention-period 7d plant_metrics/short_7d
```

### 13.4. Import Line Protocol

Write data to the target database using the native v3 write API:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=plant_metrics/autogen&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-binary @plant_metrics_autogen.lp
```

Set precision to match timestamps in the file. If the export contains seconds, use `precision=second`; if milliseconds, use `precision=millisecond`. Do not assume every export file uses nanoseconds without verifying.

If files are large, split by time range or batch to control memory, retries, and progress. Record imported batches/time ranges so you can resume without uncontrolled duplicate writes.

## 14. Migration Workflow from InfluxDB 2.x

### 14.1. Build Organization/Bucket Mapping

List organizations, bucket names/IDs, retention periods, measurements, and schemas for each bucket. Create a unique database name for every bucket to migrate. If two organizations have buckets with the same name, incorporate the organization into the database name or target naming rule.

### 14.2. Choose the Data Transfer Method

There are three common approaches:

1. **Enterprise Import Plugin:** the official plugin can import from InfluxDB v1/v2/v3, sample data to size batches, track progress, pause/resume, detect tag/field conflicts, and handle data type errors. Plugin documentation specifies a requirement of InfluxDB 3 Enterprise 3.8.2 or later; check installed plugins/versions in your deployment before using it.
2. **Export then write line protocol:** read source data in time chunks, serialize to line protocol, and write to the target database. This makes transforms and mappings easy to control.
3. **Dual-write workloads:** have applications/Telegraf write simultaneously to the v2 source and v3 target during the transition phase; used to cut over live data streams, not to replace historical backfill.

Do not confuse the compatibility write API with a command that automatically copies bucket history. `/api/v2/write` only ingests data sent by clients; it does not read legacy buckets on its own.

### 14.3. Writing Existing v2 Workloads to a v3 Database

InfluxDB 3 Enterprise supports the v2-compatible `/api/v2/write` endpoint. The `bucket` parameter accepts the target database name:

```bash
curl --request POST "http://localhost:8181/api/v2/write?bucket=factory-east-telemetry&precision=ns" --header "Authorization: Bearer DATABASE_TOKEN" --header "Content-Type: text/plain; charset=utf-8" --data-binary "temperature,site=plant-a,sensor_id=s-001 temp_c=26.4 1700000000000000000"
```

With the Telegraf v2 output plugin:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb3.example.internal:8181"]
  token = "DATABASE_TOKEN_FROM_SECRET_STORE"
  organization = ""
  bucket = "factory-east-telemetry"
```

In this configuration, `organization` is left as an empty string; `bucket` is the v3 database name. Do not keep the source bucket name if the mapping manifest renamed it to a different target database.

### 14.4. Maintaining Compatibility with v1 Workloads

InfluxDB 3 Enterprise provides the v1-compatible `/write` endpoint and supports InfluxQL via `/query`. For v1 clients, use the DBRP convention `database_name/retention_policy_name` to identify the target database and keep legacy call patterns within the scope supported by the compatibility API.

For new workloads, prefer `/api/v3/write_lp`; when migrating existing v1/v2 workloads, choose `/write` or `/api/v2/write` accordingly. Compatibility APIs reduce client changes, but do not guarantee every query behavior from older versions works identically.

## 15. Complete Example: `telemetry` Bucket to Database/Table

Suppose v2 bucket `telemetry` contains measurement `temperature` with tags `site`, `sensor_id`, `zone`; fields `temp_c` (float), `humidity` (float), `quality` (integer), `calibrated` (boolean); nanosecond timestamps and 90-day retention.

### 15.1. Create Database and Table

```bash
influxdb3 create database --retention-period 90d factory-east-telemetry
influxdb3 create table --database factory-east-telemetry --tags site,sensor_id,zone --fields temp_c:float64,humidity:float64,quality:int64,calibrated:bool temperature
```

Place frequently queried tags first in the tag list during table creation/first write. In Enterprise, column order is determined by the first write and cannot be reordered later.

### 15.2. Write Data

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory-east-telemetry&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a,sensor_id=s-001,zone=north temp_c=26.4,humidity=61.2,quality=98i,calibrated=true 1700000000000000000"
```

### 15.3. Inspect Tables and Columns

```sql
SHOW TABLES;
SHOW COLUMNS IN temperature;
```

You can also inspect via the HTTP SQL API:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer DATABASE_TOKEN" --data-urlencode "db=factory-east-telemetry" --data-urlencode "q=SHOW COLUMNS IN temperature"
```

### 15.4. Querying Data After Migration

```sql
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    humidity,
    quality,
    calibrated
FROM temperature
WHERE time >= now() - INTERVAL '1 day'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 100;
```

Tag and field names in results can remain unchanged to minimize query changes; the primary changes are database/bucket scoping and measurement/table naming.

## 16. Tag Ordering, Schema Homogeneity, and Performance

### 16.1. Ordering Tags by Query Priority

The first write to a table establishes physical column order. Columns appearing earlier are typically filtered/accessed faster. If common queries filter by `region` and then `host`, put `region` before `host` in the schema/first write.

Column order cannot be changed after creation. Tag columns added later are appended at the end. Finalize tag mappings and query patterns before importing large datasets.

### 16.2. Avoiding Overly Wide and Sparse Schemas

A table with too many tag/field columns increases ingest, sorting, and query overhead. Sparse schemas occur when points in the same table use different sets of tag/field keys or write individual fields at different timestamps. Rows with many null columns increase work for the query engine.

Before migration, compare schemas of all producers writing to the same measurement. Standardize tag names, field names, and types; if two producers truly have different schemas, consider two tables. Do not create a tag key for every dynamic attribute.

### 16.3. Do Not Confuse Cardinality with Column Count

InfluxDB 3 handles high tag value cardinality better than TSM, but tables still have total column limits and primary key complexity if there are too many tag columns. One tag key with millions of values is not the same as creating millions of tag keys.

## 17. Queries and Applications After Model Changes

### 17.1. SQL and InfluxQL

InfluxDB 3 Enterprise supports SQL and InfluxQL. SQL queries tables like relational tables:

```sql
SELECT time, site, temp_c
FROM temperature
WHERE site = 'plant-a';
```

InfluxQL remains useful for v1 compatibility workloads. When using InfluxQL, ensure database names follow the DBRP convention if queries require database/RP mapping.

### 17.2. Flux Must Be Converted

Do not expect v2 Flux queries to run as-is on InfluxDB 3 Enterprise. When migrating from Flux-dependent workloads, inventory queries, dashboards, and tasks; convert to SQL or InfluxQL according to functional requirements and test results.

### 17.3. Updating Applications and Dashboards

After changing databases/tables:

- Replace the bucket parameter with the target database in v2-compatible writes.
- Replace the measurement name if the table name was normalized.
- Update renamed tag/field keys.
- Update query languages and endpoints.
- Update tokens/permissions for the new databases.
- Update retention assumptions in dashboards and alerts.

Compatibility APIs reduce client migration effort, but do not automatically fix dashboards, Flux scripts, tasks, Kapacitor jobs, or permission policies.

## 18. Verifying Data Post-Migration

Do not declare success just because writes returned HTTP 204. Compare source and target over the exact same time range:

1. Count of databases/buckets or DB/RP combinations.
2. Count of measurements/tables.
3. Tag keys, field keys, and data types.
4. Min/max timestamps per table.
5. Row/point counts across time windows.
6. Sample values at selected tag sets and timestamps.
7. Critical aggregate queries: count, min, max, mean/sum.
8. Retention periods and data near expiration boundaries.
9. Query latency and type/schema errors.

Example checking timestamp range:

```sql
SELECT
    MIN(time) AS first_point,
    MAX(time) AS last_point,
    COUNT(*) AS rows
FROM temperature;
```

Checking distribution by site:

```sql
SELECT site, COUNT(*) AS rows
FROM temperature
WHERE time >= now() - INTERVAL '7 days'
GROUP BY site
ORDER BY rows DESC;
```

If row counts differ, check duplicate points, tag sets, timestamp precision, retention, and batch export ranges before concluding data was lost.

## 19. Common Migration Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Table missing in target database | Measurement not yet written or table name changed | Check line protocol and mapping manifest |
| Write reports column conflict | Tag key and field key share the same name | Rename one side before importing |
| Write rejected due to type | A single field key has multiple types in source | Standardize types or split tables |
| Table has many null columns | Producers write different sets of tag/field keys | Standardize schemas or split tables |
| Data appears at wrong time | Timestamp precision declared incorrectly | Verify source unit and specify precision explicitly |
| Historical data unqueryable | Target retention shorter than source or `0d` used instead of `none` | Check retention period |
| InfluxQL cannot find DB/RP | Database name does not follow DBRP convention | Use `database_name/retention_policy_name` |
| v2 write API reports database/bucket not found | `bucket` sent old bucket name instead of target database or token lacks permission | Use target database name and database write token |
| Invalid table name | Measurement contains unsupported characters or reserved names | Rename table and transform line protocol |
| Duplicate writes for same time/tag return unstable values | Backfill and live writes send same identity with different fields | Control cutover or use unique timestamps |
| Flux query fails to run | InfluxDB 3 does not support Flux workloads like v2 | Convert queries to SQL or InfluxQL |

## 20. Practice Exercises

### Exercise A — Mapping a v2 Bucket

An organization has a `factory_metrics` bucket with 30-day retention, containing `cpu` and `memory` measurements. Propose a mapping.

**Answer:** Create a single v3 database, e.g., `factory_metrics`, with `30d` retention; create `cpu` and `memory` tables; keep corresponding tags/fields/time.

### Exercise B — Mapping v1 DB/RPs

The v1 database `sensors` has an infinite `autogen` RP and a 7-day `7d` RP. How many v3 databases should be created?

**Answer:** Two databases: `sensors/autogen` with `none` retention and `sensors/7d` with `7d` retention. Each database can contain tables corresponding to the source measurements.

### Exercise C — Resolving Colliding Tag/Field Names

A measurement has tag `temp=F` and field `temp=72.0`. What happens when writing to InfluxDB 3?

**Answer:** The write is rejected due to a tag and field sharing the same name within a table. Rename one side, e.g., tag to `temp_unit`, then update mappings and queries.

### Exercise D — Classifying Tags and Fields

A point has `sensor_id`, `region`, `temperature`, and `battery_voltage`. Classify them.

**Answer:** `sensor_id` and `region` are tags; `temperature` and `battery_voltage` are fields; the timestamp is `time`.

### Exercise E — Infinite Retention

A v1 source uses RP duration `0` to retain data indefinitely. What value should be set in InfluxDB 3?

**Answer:** Use `none` or leave the default non-expiring retention. Do not use `0d`, as that value marks data as immediately expired.

## 21. Cutover Checklist

- [ ] Inventoried all organization/bucket or database/RP combinations.
- [ ] Created database/table/tag/field mapping manifest.
- [ ] Resolved invalid database/table names.
- [ ] Resolved colliding tag/field keys.
- [ ] Standardized field types.
- [ ] Checked column counts per table and avoided wide schemas.
- [ ] Selected tag columns and tag ordering according to query priority.
- [ ] Converted retention durations into database/table retention periods.
- [ ] Used `none` for infinite retention.
- [ ] Created databases and schemas before bulk import if explicit mode is needed.
- [ ] Confirmed timestamp precision.
- [ ] Exported/imported in batches with checkpoints and retries.
- [ ] Controlled duplicate points between backfill and live writes.
- [ ] Updated Telegraf/client endpoints and database names.
- [ ] Converted Flux queries to SQL or InfluxQL.
- [ ] Verified SHOW TABLES/SHOW COLUMNS and actual data.
- [ ] Compared timestamp ranges, counts, and query results.
- [ ] Tested cutover/rollback in a staging environment.

## 22. Official Documentation for Cross-Reference

1. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — databases, tables, tags, fields, primary keys, column order, and schema restrictions.
2. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/) — bucket/database equivalence, retention, and database/table limits.
3. [InfluxDB 3 Enterprise — Create a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/create/) — database naming and InfluxQL DBRP naming convention.
4. [InfluxDB 3 Enterprise — Manage tables](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/) — measurement/table mapping and schema management.
5. [InfluxDB 3 Enterprise — Line protocol reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — tables, tag sets, field sets, timestamps, and data types.
6. [InfluxDB 3 Enterprise — Compatibility APIs](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/compatibility-apis/) — `/write`, `/api/v2/write`, bucket-to-database mapping, and Telegraf.
7. [InfluxDB 3 Enterprise — v3 write API](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/v3-write-lp/) — native line protocol writes and timestamp precision.
8. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — implicit/explicit schemas, add-only evolution, and type validation.
9. [InfluxDB 3 Enterprise — Information schema](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/information-schema/) — `SHOW TABLES`, `SHOW COLUMNS`, and metadata queries.
10. [InfluxDB 3 Clustered — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/clustered/guides/migrate-data/migrate-1x-to-clustered/) — line protocol export, DB/RP mapping, and handling duplicate tag/field names prior to migration.
11. [InfluxDB 3 Enterprise — Import plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/import/) — importing data from InfluxDB v1/v2/v3, batching, progress, pause/resume, and conflict handling.
12. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention precedence and `none` value.
13. [InfluxDB 3 Enterprise — Naming restrictions and conventions](https://docs.influxdata.com/influxdb3/enterprise/reference/naming-restrictions/) — database/table/tag/field naming, 511-character limit, and DB/RP slash convention.

**Key takeaway:** v2 buckets become databases; measurements become tables; tags become tag columns; fields become typed field columns; timestamps become `time`. With v1, each DB/RP combination must be mapped individually if retention boundaries or InfluxQL compatibility must be preserved. Lock down schemas, retention, naming, and timestamp precision before importing; then verify both structure and data with actual queries.
