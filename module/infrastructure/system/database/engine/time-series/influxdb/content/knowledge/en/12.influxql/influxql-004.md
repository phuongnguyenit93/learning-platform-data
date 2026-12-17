# SHOW MEASUREMENTS, TAG KEYS, FIELD KEYS, and Supported Discovery Commands

> **Chapter:** InfluxQL. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through exploring time-series data structures using InfluxQL metaqueries: SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW FIELD KEYS, SHOW TAG VALUES, SHOW SERIES, and related commands. It distinguishes support capabilities across InfluxDB 1.x, InfluxDB OSS 2.x via DBRP compatibility, and InfluxDB 3 Core; focusing on database/measurement scope, filter predicates, returned results, limits, and safe usage on large datasets.

## 1. Objectives and Scope

When taking over an unfamiliar InfluxDB database, the first question is usually not "how do I write SELECT?" but rather:

- Which measurements exist in the database?
- Which measurements have tags site, host, or sensor?
- Which fields are stored, and what are their data types?
- Which values does the sensor tag currently hold?
- Which tag combinations (series) exist in a measurement?
- Which discovery commands are actually supported by the running version?

InfluxQL has a group of **metaqueries** starting with SHOW. These commands return schema or metadata information rather than measurement data points like SELECT.

After this lesson, you will be able to:

1. Properly use SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW FIELD KEYS, and understand each command's output.
2. Use SHOW TAG VALUES to list tag values with clear bounds and scope.
3. Use SHOW SERIES to inspect measurement/tag combinations in supported versions.
4. Apply FROM, WHERE, regex, LIMIT, and OFFSET with correct syntax and understand predicate limits.
5. Identify database context in 1.x, DBRP mappings in OSS 2.x, and the database/table model of 3 Core.
6. Avoid confusing schema exploration commands with administrative commands or unsupported cardinality metaqueries.

**Scope:** focuses on schema exploration with InfluxQL. This lesson does not dive into SELECT/aggregates, schema design, the HTTP write API, or Flux. Examples assume data already exists; all SHOW commands below read metadata only.

## 2. InfluxQL Metaqueries and the Data Model

InfluxQL was built for the InfluxDB 1.x model:

| Concept | Meaning |
| --- | --- |
| Database | Namespace containing measurements and retention policies |
| Retention policy (RP) | Data retention policy of the database |
| Measurement | Group of points of the same data type, analogous to a table in relational models |
| Tag key/value | String-typed metadata used for identification, filtering, and grouping |
| Field key/value | Measured value or property typed as float/integer/string/boolean |
| Series | A measurement combined with a specific set of tag key/value pairs |

Example line protocol:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800000000000
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644810000000000
cpu,host=app-01,cpu=cpu-total usage_idle=94.8,usage_user=3.2 1796644800000000000
~~~

From the three illustrative lines:

- Measurements: weather, cpu.
- Tag keys: site, sensor, host, cpu.
- Tag values: hn-01, th-07, th-08, app-01, cpu-total.
- Field keys: temperature_c, humidity_pct, usage_idle, usage_user.
- Series in weather: one series for sensor=th-07 and one series for sensor=th-08 (same site).

The timestamps above only illustrate nanoseconds; do not use these historical timestamps to test a now() - 1d query if your practice data has short retention.

**Metaqueries answer questions about structure and label sets**, and do not replace data queries. For instance, SHOW FIELD KEYS tells you temperature_c is a float field, but does not answer what the current temperature is; use SELECT for measured values.

## 3. General Syntax: Selecting Database and Scope

### 3.1. InfluxDB 1.x

In the Influx CLI, select the database:

~~~sql
USE factory
SHOW MEASUREMENTS
~~~

Or specify the database directly in the statement:

~~~sql
SHOW MEASUREMENTS ON "factory"
SHOW TAG KEYS ON "factory"
SHOW FIELD KEYS ON "factory"
~~~

ON clarifies the database scope. When calling InfluxQL over HTTP v1 /query, you can pass the database via the db query parameter instead of USE.

### 3.2. InfluxDB OSS 2.x

InfluxDB OSS 2.x organizes data using organizations and buckets. InfluxQL is a compatibility interface with the legacy model, requiring a **DBRP mapping** (database/retention policy → bucket) to resolve the corresponding bucket.

Conceptual example:

~~~text
organization = training
bucket       = iot_raw
DBRP mapping = database "factory", retention policy "autogen" -> bucket "iot_raw"
~~~

When using the v1-compatible query API, the request specifies db and optionally rp:

~~~bash
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-urlencode "db=factory" \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

The database/RP name must have a matching mapping. Do not assume bucket names and database names automatically match if DBRP is not configured.

### 3.3. InfluxDB 3 Core

In 3 Core, InfluxQL still uses measurement/tag/field terminology for compatibility, but the storage model has changed:

- 1.x databases and retention policies are merged into a single database entity.
- A measurement corresponds to a table.
- SHOW does not need ON database in CLI examples; select the database with the --database flag.
- InfluxDB 3 Core supports SQL and InfluxQL; Flux is not supported.

Run via CLI:

~~~bash
influxdb3 query \
  --language influxql \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW MEASUREMENTS"
~~~

Or use the native v3 HTTP query endpoint:

~~~bash
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

--database/db sets the database context. A measurement in InfluxQL 3 Core corresponds to a table; do not assume 1.x retention policies remain a separate resource.

## 4. SHOW MEASUREMENTS: Listing Measurements

### 4.1. Basic Syntax

~~~sql
SHOW MEASUREMENTS
~~~

This command returns the list of measurements that contain data within the current database scope. It is the starting point to see which data groups exist in a database.

Example output:

~~~text
name: measurements
name
----
cpu
http_requests
weather
~~~

Measurement names in the output are data source names, not lists of fields or tags.

### 4.2. Filtering by Tag Key/Value

You can filter measurements based on tags:

~~~sql
SHOW MEASUREMENTS WHERE "site" = 'hn-01'
~~~

The command returns measurements that have at least one point carrying tag site=hn-01. The WHERE clause of SHOW MEASUREMENTS is a **tag predicate**; do not use field predicates like temperature_c > 25 to filter the measurement list.

### 4.3. Filtering Names with Regex

~~~sql
SHOW MEASUREMENTS WITH MEASUREMENT =~ /^weather/
~~~

The regex above selects measurements starting with weather. You can combine it with tag conditions:

~~~sql
SHOW MEASUREMENTS
  WITH MEASUREMENT =~ /^(weather|cpu)/
  WHERE "site" = 'hn-01'
  LIMIT 20
~~~

This combined example is only meaningful for measurements that have the site tag; the cpu measurement may lack that tag and therefore will not appear.

### 4.4. LIMIT and OFFSET

~~~sql
SHOW MEASUREMENTS LIMIT 10 OFFSET 20
~~~

LIMIT caps the number of measurement names returned, and OFFSET skips a number of leading results. Use them when paging through parts of a large list. Returned ordering should not be treated as a stable sort contract unless guaranteed by the version.

## 5. SHOW TAG KEYS: Exploring Grouping Labels

### 5.1. Basic Syntax

~~~sql
SHOW TAG KEYS
SHOW TAG KEYS FROM "weather"
~~~

Without FROM, the command discovers tag keys across the database and results may be grouped by measurement. With FROM, the scope narrows to the specified measurement.

Example:

~~~text
name: weather
tagKey
------
sensor
site
~~~

### 5.2. Filtering by Tag Value

~~~sql
SHOW TAG KEYS FROM "weather" WHERE "site" = 'hn-01'
~~~

The WHERE clause of SHOW TAG KEYS supports tag comparisons, not fields. The example above finds tag keys in weather data where site=hn-01.

### 5.3. Across Multiple Measurements

~~~sql
SHOW TAG KEYS
WHERE "host" = 'app-01'
LIMIT 50
~~~

The command can return tag keys grouped per measurement containing the matching tag value. Multiple result groups may appear under different measurement names; do not merge them into a single schema if each measurement has a distinct tag set.

### 5.4. Distinguishing Tag Keys from Tag Values

SHOW TAG KEYS returns **label names**, such as site, sensor, and host. It does not return the list hn-01, th-07, or app-01; use SHOW TAG VALUES to list values.

## 6. SHOW FIELD KEYS: Exploring Fields and Data Types

### 6.1. Basic Syntax

~~~sql
SHOW FIELD KEYS
SHOW FIELD KEYS FROM "weather"
~~~

This command returns field keys and their data types. Without FROM, it lists field keys across measurements in the database.

Example:

~~~text
name: weather
fieldKey       fieldType
--------       ---------
humidity_pct   float
temperature_c  float
~~~

### 6.2. Reading fieldType

Common types:

| fieldType | Line protocol example | Meaning |
| --- | --- | --- |
| float | temperature_c=26.7 | Floating-point number |
| integer | retry_count=3i | Integer with i suffix |
| string | message="sensor offline" | String |
| boolean | healthy=true | Boolean |

A field key with a given name should have a type consistent with the data contract. SHOW FIELD KEYS helps detect which field is stored as string instead of float or whether an unexpected new field appeared.

### 6.3. Notes on Type Conflicts by Version

In InfluxDB 1.x/TSM, a field's type cannot change within the same shard; the same field key can have different types across different shards. SHOW FIELD KEYS may return multiple types for the same field key when historical data is inconsistent. When reading the output, do not conclude the whole database has only one type if multiple rows appear.

In InfluxDB 3 Core, table/schema column types are stricter; writes with mismatched types may be rejected. Use SHOW FIELD KEYS to inspect the current schema and combine with write error logs to locate producers sending wrong types.

## 7. SHOW TAG VALUES: Listing Tag Values

### 7.1. Basic Syntax

SHOW TAG VALUES requires the WITH KEY clause to specify which tag key to list:

~~~sql
SHOW TAG VALUES FROM "weather" WITH KEY = "sensor"
~~~

Example output:

~~~text
name: weather
key     value
---     -----
sensor  th-07
sensor  th-08
~~~

### 7.2. Filtering by Time and Tags

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY = "sensor"
  WHERE time >= now() - 1d
~~~

You can filter tag values with tag conditions:

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY IN ("sensor", "site")
  WHERE "site" = 'hn-01'
  LIMIT 100
~~~

WITH KEY = selects one tag key; WITH KEY IN (...) selects multiple keys. Regex on KEY can also be used to select a group of tag names, depending on version support.

### 7.3. Important Notes Specific to InfluxDB 3 Core

In InfluxDB 3 Core:

- Without a WHERE time predicate, SHOW TAG VALUES defaults to returning only unique tag values from the **last day**.
- Specify FROM covering **1–50 tables** to explore.
- Without FROM, the query engine must read data from every table to find unique tag values; databases with many tables/tag values can experience slowdowns, timeouts, or heavy resource usage.

Therefore, on 3 Core you should write:

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY = "sensor"
  WHERE time >= now() - 1d
  LIMIT 100
~~~

Do not interpret an empty result as meaning the tag never existed if you have not expanded the time range. For historical data, specify the time span containing the measurements.

## 8. SHOW SERIES: Exploring Measurement and Tag Combinations

### 8.1. What Is a Series?

In the 1.x/2.x TSM model, a series is a measurement combined with a tag set. Example:

~~~text
weather,site=hn-01,sensor=th-07
weather,site=hn-01,sensor=th-08
~~~

These are two series because their tag sets differ. Field values and timestamps do not create a new series identity.

### 8.2. Syntax and Examples

~~~sql
SHOW SERIES
SHOW SERIES FROM "weather"
SHOW SERIES FROM "weather" WHERE "site" = 'hn-01' LIMIT 20
~~~

The output resembles the measurement/tag-set portion of line protocol:

~~~text
key
---
weather,site=hn-01,sensor=th-07
weather,site=hn-01,sensor=th-08
~~~

WHERE in SHOW SERIES filters by tag, not by field. Use LIMIT to avoid returning an overly large series list.

### 8.3. InfluxDB 3 Core Differences

Current InfluxDB 3 Core feature support lists SHOW SERIES, though InfluxQL is being re-architected and not every metaquery has identical TSM semantics. When using it in applications, verify against the exact running Core release and do not assume 1.x parity.

Do not run database-wide SHOW SERIES as a routine dashboard query on large datasets. It is helpful for schema investigation, but tag combination lists can grow huge and do not replace performance monitoring tools.

## 9. Other Discovery Commands and Support Limits

### 9.1. SHOW DATABASES and SHOW RETENTION POLICIES

In InfluxDB 1.x:

~~~sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
~~~

These two commands help identify databases and retention policies before exploring measurements. They are resource-discovery commands, not field/tag listing commands.

In InfluxDB OSS 2.x, InfluxQL compatibility uses DBRP mappings to represent legacy databases/RPs. Bucket/org administration should still use the v2 API/CLI rather than assuming all v1 admin commands are supported.

In InfluxDB 3 Core, databases and retention are modeled differently from 1.x; SHOW RETENTION POLICIES may return placeholder values for feature parity rather than the database's real retention settings. Use 3 Core database administration commands/APIs to inspect actual retention.

### 9.2. Cardinality Metaqueries

InfluxDB 1.x/OSS 2.x has cardinality-related commands such as:

~~~sql
SHOW SERIES CARDINALITY
SHOW TAG KEY CARDINALITY
SHOW FIELD KEY CARDINALITY
~~~

Some exact-cardinality variants may be supported depending on version/edition. They estimate or count series/tag/field structures; cost and support vary.

For InfluxDB 3 Core, feature support documentation states that cardinality metaqueries may **not be supported** because series cardinality is no longer a performance bottleneck as in the TSM storage engine. Do not design production workflows around these commands on Core; use tools/schema APIs and metrics suited to the 3 engine.

### 9.3. Administrative Commands Are Not Schema Exploration

Commands such as SHOW USERS, SHOW GRANTS, SHOW SHARDS, SHOW STATS, SHOW DIAGNOSTICS, or SHOW CONTINUOUS QUERIES serve administrative/diagnostic purposes and vary in support by version. They are not substitutes for SHOW MEASUREMENTS, SHOW TAG KEYS, or SHOW FIELD KEYS.

Do not run DROP, DELETE, CREATE, ALTER, or data-modifying commands in a read-only exploration lab.

### 9.4. Overview Matrix by Version

| Command | InfluxDB 1.x | InfluxDB OSS 2.x InfluxQL compatibility | InfluxDB 3 Core |
| --- | --- | --- | --- |
| SHOW MEASUREMENTS | Yes | Yes, per InfluxQL support | Yes |
| SHOW TAG KEYS | Yes | Yes | Yes |
| SHOW FIELD KEYS | Yes | Yes | Yes |
| SHOW TAG VALUES | Yes | Yes in schema exploration; verify query surface/version | Yes |
| SHOW SERIES | Yes | Yes | Listed in feature support; verify deployment |
| SHOW DATABASES | Yes | Via compatibility/DBRP, mapping scope | Listed in feature support; database is the Core model |
| SHOW RETENTION POLICIES | Yes | Depends on compatibility mapping | Syntax exists, but values do not reflect real retention |
| SHOW TAG/FIELD KEY CARDINALITY | Yes, variant-dependent | Some variants supported | Cardinality metaqueries may be unsupported |

**Note:** InfluxDB OSS 2.x InfluxQL is not a complete clone of InfluxDB 1.x. InfluxQL on 2.x uses the compatibility API and DBRP; some v1 commands are unsupported. InfluxDB 3 Core is also continuing to mature its InfluxQL support, so check the feature support table of your exact version before relying on commands in automation.

## 10. Reading Output and Understanding WHERE Limits

### 10.1. Result Columns Differ by Command

| Command | Common columns | Meaning |
| --- | --- | --- |
| SHOW MEASUREMENTS | name | Measurement name |
| SHOW TAG KEYS | name, tagKey (or tagKey per measurement) | Measurement and tag name |
| SHOW FIELD KEYS | name, fieldKey, fieldType | Measurement, field name, and type |
| SHOW TAG VALUES | name, key, value | Measurement, tag key, and value |
| SHOW SERIES | key | Measurement plus tag set |

When a command returns multiple groups, the CLI may display multiple result sets. Do not assume every output is a single flat table with the same schema.

### 10.2. WHERE in SHOW Is a Metadata Filter

WHERE in schema metaqueries primarily filters by **tag key/value**. Do not use field conditions like:

~~~sql
-- Not a valid way to filter SHOW MEASUREMENTS
SHOW MEASUREMENTS WHERE temperature_c > 25
~~~

If you need to find measurements containing points with temperature_c > 25, query the data with SELECT or use an appropriate data analysis tool; SHOW explores metadata only.

### 10.3. LIMIT and OFFSET Are Not Time Filters

LIMIT caps the number of metadata rows returned; OFFSET skips initial rows. They do not narrow the time span scanned. For SHOW TAG VALUES on 3 Core, add an appropriate time predicate and FROM clause to bound scan scope.

### 10.4. Distinguishing Measurement Name, Tag Key, and Field Key

A weather source might have:

- Measurement: weather.
- Tag keys: site, sensor.
- Field keys: temperature_c, humidity_pct.

If SHOW FIELD KEYS FROM weather returns sensor, a producer may have written sensor as a field instead of a tag. That is not necessarily a syntax error; check the query goal against the schema contract.

## 11. Systematic Schema Exploration Workflow

Proceed step-by-step to avoid overly broad queries:

1. **Identify version and database context.** In 1.x select database/RP; in 2.x verify DBRP mapping; in 3 Core select database via CLI/API.
2. **List measurements.** Use SHOW MEASUREMENTS, adding regex/tag predicates if scope is known.
3. **Pick one measurement to inspect.** Avoid scanning everything if the database has many measurements.
4. **List tag keys.** Use SHOW TAG KEYS FROM weather to understand grouping dimensions.
5. **List field keys and types.** Use SHOW FIELD KEYS FROM weather to inspect metrics and types.
6. **List sample tag values.** Use SHOW TAG VALUES FROM ... WITH KEY = ...; on 3 Core include FROM and a time predicate.
7. **Inspect series when needed.** Use SHOW SERIES only with tight limits, especially on large databases.
8. **Note version limits.** Do not automate cardinality or admin SHOW commands unless feature support is confirmed.

### 11.1. Sample Exploration Command Sets

InfluxDB 1.x CLI:

~~~sql
USE factory
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "weather"
SHOW FIELD KEYS FROM "weather"
SHOW TAG VALUES FROM "weather" WITH KEY = "sensor" LIMIT 50
SHOW SERIES FROM "weather" LIMIT 50
~~~

InfluxDB 3 Core CLI:

~~~bash
influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" "SHOW MEASUREMENTS"

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" 'SHOW TAG KEYS FROM "weather"'

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" 'SHOW FIELD KEYS FROM "weather"'

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  'SHOW TAG VALUES FROM "weather" WITH KEY = "sensor" WHERE time >= now() - 1d LIMIT 50'
~~~

On 3 Core, SHOW RETENTION POLICIES is not how you check real retention; use the database administration API/CLI. For 2.x, use the corresponding API/CLI when inspecting buckets and mappings.

## 12. Lab: Exploring a Sensor Database

### 12.1. Prerequisites

Select a test database containing measurement weather, tags site and sensor, and fields temperature_c and humidity_pct. Run only the SHOW commands below. Do not create or delete measurements or databases for this lab.

### 12.2. Tasks and Expected Observations

| Task | Command | What to note |
| --- | --- | --- |
| List data groups | SHOW MEASUREMENTS | Is weather present alongside any other measurements? |
| Find measurements by prefix | SHOW MEASUREMENTS WITH MEASUREMENT =~ /^wea/ | Only names starting with wea remain |
| Find measurements by site | SHOW MEASUREMENTS WHERE site = 'hn-01' | Measurements that have data with this site tag |
| Find labels of weather | SHOW TAG KEYS FROM weather | Are site and sensor present? |
| Find fields and types | SHOW FIELD KEYS FROM weather | Are temperature_c/humidity_pct floats? |
| List sensors | SHOW TAG VALUES FROM weather WITH KEY = sensor WHERE time >= now() - 1d | Are th-07/th-08 present in the last day? |
| View series | SHOW SERIES FROM weather WHERE site = 'hn-01' LIMIT 20 | Each site/sensor combination is one series |

On InfluxDB 3 Core, add double quotes around measurement/tag identifiers if names contain special characters or for clarity; select the database with --database. If data falls outside the last day, replace the time predicate with the time span containing the data. If a command is unsupported in a specific version, record the version and error instead of substituting unrelated administrative commands.

### 12.3. Result Interpretation Exercises

1. Why doesn't SHOW TAG KEYS FROM weather return temperature_c? Because it is a field key, not a tag key.
2. Why doesn't SHOW FIELD KEYS FROM weather return sensor? Because sensor is a tag in the sample schema.
3. Why might SHOW TAG VALUES miss older sensors on 3 Core? Because the default time range is only the last day; add WHERE time.
4. Why is SHOW MEASUREMENTS WHERE temperature_c > 25 invalid? Because metaqueries filter measurements by tag, not by field values.
5. Why can SHOW SERIES return very many rows? Because each measurement/tag-set combination is a series; combinations multiply across tag values.

## 13. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| SHOW MEASUREMENTS is empty | Wrong database, unmapped DBRP, token lacks permissions, no points in database | Check context, DBRP, and permissions; do not jump to assuming data loss |
| Measurement exists, but SHOW TAG KEYS misses expected tag | Tag was actually written as a field or producer did not send the tag | Compare line protocol/raw points with schema contract |
| SHOW FIELD KEYS returns multiple types for one key on 1.x | Type changed across shard groups | Identify shard/time range and fix producer to emit one consistent type |
| SHOW TAG VALUES is empty on 3 Core | Defaults to one day, missing FROM, or time predicate does not cover data | Specify FROM and the time span to explore |
| SHOW TAG VALUES is slow | Scanning too many tables/unique values | Specify 1–50 tables, specific tag key, time range, and LIMIT |
| SHOW SERIES returns too many results | High tag-set cardinality or database-wide scope | Bound with FROM/WHERE/LIMIT; avoid running periodically |
| SHOW RETENTION POLICIES does not reflect real retention on Core | 1.x RP model no longer maps directly | Use 3 Core database configuration API/CLI |
| Cardinality command reports unsupported | InfluxDB 3 Core does not support TSM-style cardinality metaqueries | Use observability approaches suited to the engine/edition; do not force legacy commands |
| API returns 401/403 | Missing/invalid token or lacks query permission | Grant read permission on the right database and use the proper auth scheme |
| API returns 404 or query cannot find database | Wrong database name or endpoint | Verify host, path, and database context |

## 14. Schema Exploration Checklist

- [ ] Identified the exact InfluxDB version/edition.
- [ ] Selected the right database; for OSS 2.x, verified the DBRP mapping.
- [ ] Used SHOW MEASUREMENTS first to list measurements.
- [ ] Used SHOW TAG KEYS FROM ... to discover tag keys per measurement.
- [ ] Used SHOW FIELD KEYS FROM ... to inspect field names and types.
- [ ] Used SHOW TAG VALUES FROM ... WITH KEY = ... with clear scope.
- [ ] On 3 Core, included FROM and a time predicate for SHOW TAG VALUES.
- [ ] Used SHOW SERIES with WHERE/LIMIT when inspecting tag combinations.
- [ ] Avoided field predicates inside WHERE of schema metaqueries.
- [ ] Did not assume cardinality metaqueries or admin SHOW commands are supported on every version.
- [ ] Did not use 3 Core's SHOW RETENTION POLICIES as the source of actual retention.
- [ ] Used read-only permissions; did not run DROP/DELETE/ALTER in an exploration lab.

## 15. Official References

- [InfluxDB 1.x — Explore schema with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/): SHOW SERIES, MEASUREMENTS, TAG KEYS, TAG VALUES, FIELD KEYS, and cardinality.
- [InfluxDB OSS 2.x — Explore schema using InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-schema/): schema metaqueries and field type behavior across shards.
- [InfluxDB OSS 2.x — InfluxQL support](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/spec/): syntax and supported InfluxQL statements.
- [InfluxDB OSS 2.x — DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/): mapping databases/retention policies to buckets.
- [InfluxDB 3 Core — Explore schema with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/explore-schema/): SHOW MEASUREMENTS, TAG KEYS, TAG VALUES, FIELD KEYS, and FROM/time range notes.
- [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): support status for metaqueries and cardinality.
- [InfluxDB 3 Core — InfluxQL SHOW statements](https://docs.influxdata.com/influxdb3/core/reference/influxql/show/): SHOW syntax in Core.
- [InfluxDB 3 Core — Query with influxdb3 CLI](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb3-cli/): selecting database and --language influxql.
- [InfluxDB 3 Core — Query data with InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/): database/RP differences, measurement/table mapping, and query languages.

**Key takeaway:** SHOW MEASUREMENTS tells you **which data groups exist**; SHOW TAG KEYS tells you **which labels exist for filtering/grouping**; SHOW FIELD KEYS tells you **which measured values exist and their types**; SHOW TAG VALUES tells you **which values labels hold**; SHOW SERIES tells you **which measurement/tag combinations exist**. Before using them in scripts, verify syntax, database context, and feature support for the exact InfluxDB generation.
