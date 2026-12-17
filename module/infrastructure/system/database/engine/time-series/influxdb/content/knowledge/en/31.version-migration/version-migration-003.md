# Migrating InfluxQL Queries or Configuring DBRP When Upgrading to 2.x

When upgrading from InfluxDB 1.x to InfluxDB OSS 2.x, a major part of the work is ensuring applications, dashboards, and pipelines using InfluxQL continue accessing the right data. There are two main approaches:

- Keep InfluxQL during the compatibility phase: use the InfluxDB 1.x compatibility API and map each database/retention policy (DBRP) pair to a bucket.
- Migrate queries to Flux: use InfluxDB 2.x's native query model, especially when queries need complex data processing or features unsupported by the InfluxQL compatibility API.

Both approaches can coexist in the same system. For instance, legacy dashboards continue using InfluxQL while new analytics services use Flux. What must be controlled is that each query points to the right bucket, has appropriate read permissions, and returns equivalent results in terms of time, series grouping, and values.

## 1. Why Must DBRP and Queries Be Handled During Upgrade?

In InfluxDB 1.x, data is organized by database and retention policy. A database can have multiple retention policies; each policy defines data retention duration and can be set as the default policy. A query typically references a measurement within a database and policy, directly or via the default policy.

In InfluxDB 2.x, the storage unit is a bucket, and buckets belong to an organization. Data retention duration is configured on the bucket. InfluxQL still uses the 1.x database/retention policy naming convention, so the compatibility layer needs to know which bucket corresponds to each legacy DBRP pair.

| InfluxDB 1.x | InfluxDB 2.x | Migration implication |
|---|---|---|
| Database | No longer an independent storage unit | Legacy database name is kept in DBRP mapping for compatibility |
| Retention policy | Bucket retention period | Legacy RP name is part of the mapping; actual retention duration lives on the bucket |
| Database + retention policy | DBRP mapping | Maps a legacy pair of names to a bucket |
| User/password and database permissions | Organization, API token, and bucket permissions | Must set up corresponding authentication and read/write permissions |
| InfluxQL | InfluxQL compatibility API or Flux | Choose between keeping legacy queries or rewriting for the 2.x model |

DBRP mapping is a compatibility routing layer. It does not create buckets, copy data, automatically convert query statements, or grant access permissions. The target bucket must exist, contain the data to be queried, and the token must have appropriate permissions.

**Do not equate the retention policy name with the data retention duration.** For example, a mapping with the RP name **autogen** does not automatically give a bucket infinite retention. If data needs to be kept for 30 days, configure a 30-day retention period on the bucket. The name **autogen** only helps legacy InfluxQL queries locate the bucket through DBRP.

## 2. Choosing Between Keeping InfluxQL or Converting to Flux

| Criterion | Keeping InfluxQL via compatibility API | Converting to Flux |
|---|---|---|
| Existing dashboards and apps | Suitable when queries fall within the supported command set | Requires updating queries and usually updating datasource/client configurations |
| Initial effort | Often lower once DBRPs and permissions are prepared | Higher due to conversion and result re-verification |
| Processing capability | Limited to the InfluxQL subset supported by the compatibility API | Provides pipelines for filtering, grouping, transforming, aggregating, and writing data |
| Write-from-query statements | **SELECT INTO** is not supported in the InfluxQL compatibility API | Can use **to()** in appropriate pipelines; scheduled jobs are typically implemented as tasks |
| Long-term goal | Bridge to maintain compatibility | Suitable for standardizing applications on 2.x APIs and query model |

You can keep InfluxQL if applications mainly run read-only **SELECT** queries using supported functions and clauses, and you want to minimize changes during the initial upgrade. Migrate queries when they depend on **SELECT INTO**, database administration commands, unsupported syntax, or require processing pipelines that Flux expresses more clearly.

You do not need to convert every query at once. You can categorize by application or dashboard, keep stable queries via DBRP, and convert query groups with new requirements incrementally. Whichever path you choose, test against the exact InfluxDB 2.x version to be deployed; supported commands and compatibility behavior can vary across minor versions.

## 3. How Does DBRP Mapping Work?

A DBRP mapping contains the following key information:

- **database**: the database name used by legacy InfluxQL queries.
- **retention policy**: the RP name in that database; this is an identifier name, not a retention duration value.
- **bucket ID**: the actual bucket receiving queries or writes through the compatibility layer.
- **default**: indicates whether this RP is the database's default RP.

For example, the **sensors** database in InfluxDB 1.x has two policies:

| Legacy DBRP | Purpose | Recommended target bucket |
|---|---|---|
| **sensors.autogen** | Near-real-time sensor data | **sensors-raw-30d**, 30-day retention |
| **sensors.downsampled** | Aggregated data for longer storage | **sensors-summary-365d**, 365-day retention |

Create a separate bucket for each DBRP pair with a different retention policy. If you map two RPs with different retention durations into the same bucket, they will share the bucket's retention period and may alter data lifecycles. Bucket names can follow your system's naming conventions; they do not have to match the legacy database or RP names.

A unique DBRP pair can map to only one bucket. If you create a new mapping for the exact same database and retention policy pair already mapped to another bucket, the old mapping is overwritten. Therefore, export the current mapping list and check bucket IDs before making changes.

If a query does not specify an RP, InfluxDB uses the RP marked as default for that database. When creating mappings, only set **--default** for the policy that legacy applications actually use as default. For databases with multiple RPs, remaining mappings must not also be configured as the default policy.

### Creating and Verifying Mappings via CLI

Before creating mappings, create buckets with appropriate retention periods and retrieve their bucket IDs. The commands below assume the **influx** CLI is configured with a valid host, organization, and API token.

Example creating a bucket for 30-day raw data retention:

~~~sh
influx bucket create \
  --name sensors-raw-30d \
  --org my-org \
  --retention 720h
~~~

After obtaining the bucket ID, create the mapping for the default RP:

~~~sh
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id BUCKET_ID_RAW \
  --default
~~~

Create the mapping for the aggregated RP:

~~~sh
influx v1 dbrp create \
  --db sensors \
  --rp downsampled \
  --bucket-id BUCKET_ID_SUMMARY
~~~

Replace **BUCKET_ID_RAW** and **BUCKET_ID_SUMMARY** with actual bucket IDs. Repeat for every DBRP pair requiring compatibility. Then list mappings:

~~~sh
influx v1 dbrp list
influx v1 dbrp list --db sensors
~~~

Cross-check database, RP, bucket ID, and default flag against the initial inventory table. Do not rely solely on bucket names: two buckets with similar names can still have different retention periods or contents.

### Creating Mappings via HTTP API

You can create mappings using the **POST /api/v2/dbrps** endpoint. For example:

~~~sh
curl --request POST "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token INFLUX_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "bucketID": "BUCKET_ID_RAW",
    "database": "sensors",
    "retention_policy": "autogen",
    "orgID": "ORG_ID",
    "default": true
  }'
~~~

List mappings with **GET /api/v2/dbrps?orgID=ORG_ID** and the same authentication header. The API token must have permission to manage mappings and related resources according to server configuration. When automating, check the HTTP response and read back the mapping after creation; do not treat a command sending without error as proof the bucket ID was mapped correctly.

### Notes on Automatic Mapping and Versions

InfluxDB OSS 2.10 documentation describes virtual DBRP mappings for buckets without explicit mappings and automatic mapping creation during certain operations such as writing through the compatible **/write** endpoint or upgrading from 1.x. Inferring database/RP from bucket names also has specific rules: names containing **/** can be split into database and RP; names without **/** can use the bucket name as database and **autogen** as RP.

This is behavior documented for 2.10; do not assume every 2.x release shares the exact same automatic mechanism. For upgrade processes requiring deterministic results, create explicit mappings, list them, and verify them on the exact target version. Virtual mappings are read-only according to 2.10 documentation; to replace one with a custom mapping, create an explicit mapping.

## 4. Continuing to Run InfluxQL via /query

InfluxDB 2.x provides the 1.x compatibility endpoint **GET /query** to execute InfluxQL. A request typically includes:

- **db**: legacy database to query.
- **rp**: retention policy to use; can be omitted if the database already has the right default RP.
- **q**: URL-encoded InfluxQL query string.
- **Authorization: Token ...** header with a valid API token.

Example querying average sensor temperature over the last hour:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_API_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "rp=autogen" \
  --data-urlencode 'q=SELECT mean("temperature") FROM "environment" WHERE time > now() - 1h'
~~~

The endpoint returns JSON by default; you can request CSV using the **Accept: application/csv** header. Use **--data-urlencode** to avoid errors from spaces, quotes, or special characters in the query string.

When migrating a 1.x client, check at least host/port, endpoint path, database, RP, authentication method, and bucket permissions. The compatibility API can use API tokens with the **Authorization: Token ...** header. If a client only supports 1.x-style username/password, you must create a suitable 1.x-compatible authorization. The username/password used to log into the InfluxDB 2.x UI cannot replace compatibility API credentials.

Do not expose tokens in URLs, logs, or source code. Prefer a secret store or managed environment variables; grant read permissions to read-only dashboards and write permissions to write-only agents. If a legacy client does not support the token scheme, check whether 1.x-compatible authentication can be used and test in a staging environment before switching production.

## 5. Converting InfluxQL Queries to Flux

Flux queries buckets instead of databases/RPs. For InfluxDB data, Flux results typically include system columns:

| Column | Meaning |
|---|---|
| **_time** | Timestamp of the data point |
| **_measurement** | Measurement name |
| **_field** | Name of the field being returned |
| **_value** | Value of the field |
| Tag columns | Each tag key becomes a column, e.g., **host**, **site**, **device_id** |

Therefore, a field in InfluxQL is typically represented by a **_field** and **_value** pair in Flux. Tags remain columns named after the tag keys. This difference affects filtering, grouping, aggregation, and output formatting.

### Mapping Common Operations

| InfluxQL | Common Flux equivalent | What to verify |
|---|---|---|
| **FROM measurement** | **from(bucket: ...)** and filter **_measurement** | Bucket replaces target DBRP |
| **WHERE time ...** | **range(start: ..., stop: ...)** | Check time bounds; **range()** is **start**-inclusive and **stop**-exclusive |
| **WHERE tag = value** | **filter(fn: (r) => r.tag == value)** | Column name is the tag key |
| **WHERE field = value** | Filter **_field** and **_value** | Must verify exact field data type |
| **SELECT field** | Filter **_field** | Values reside in **_value** |
| **GROUP BY tag** | **group(columns: [...])** | Group key determines Flux tables |
| **GROUP BY time(5m)** | **aggregateWindow(every: 5m, fn: ...)** | Check window alignment, offset, and gap handling |
| **SHOW MEASUREMENTS** | **schema.measurements()** | Schema queries scoped by bucket and time range |
| **SHOW TAG KEYS / SHOW FIELD KEYS** | **schema.tagKeys() / schema.fieldKeys()** | Schema results may depend on time range |

InfluxQL example getting average temperature per device in five-minute windows:

~~~sql
SELECT mean("temperature")
FROM "sensors"."autogen"."environment"
WHERE time > now() - 1h
  AND "site" = 'factory-a'
GROUP BY time(5m), "device_id"
~~~

Equivalent Flux query on bucket **sensors-raw-30d**:

~~~flux
from(bucket: "sensors-raw-30d")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> group(columns: ["device_id"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Reading the pipeline in order:

1. **from()** selects the bucket containing data.
2. **range()** restricts the time window before processing.
3. **filter()** restricts measurement, field, and tags.
4. **group()** defines data grouping by device.
5. **aggregateWindow()** computes the mean for each five-minute window.

The example illustrates semantic conversion. Before replacing production queries, compare actual results because window alignment, time boundaries, group keys, and missing data can cause differences. **createEmpty: false** is also not identical to every usage of **fill()** in InfluxQL.

### When Multiple Fields Need to Become Columns

InfluxQL typically returns each selected field as a column. Flux initially returns fields in **_field** and values in **_value**, often in separate tables by group key. If an application needs a wide table format, you can use **pivot()**:

~~~flux
from(bucket: "sensors-raw-30d")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

When using **pivot()**, check whether tag columns remaining in the group key properly distinguish devices, locations, and data sources. Two points with the same timestamp belonging to two different devices must not be merged into a single logical record. If a field has no point at the same timestamp, the corresponding cell may be empty; this must be accounted for in the charting or application layer.

### Querying Metadata with Flux

Queries listing measurements, tags, and fields can be written using the schema package:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "sensors-raw-30d")

schema.tagKeys(bucket: "sensors-raw-30d")

schema.fieldKeys(bucket: "sensors-raw-30d")

schema.tagValues(
    bucket: "sensors-raw-30d",
    tag: "device_id"
)
~~~

Some schema functions inspect only a recent time range by default. If you need to find measurements or tags that only appear in historical data, set an appropriate time range according to the function signature of the Flux version in use.

### Replacing SELECT INTO and Continuous Queries

**SELECT INTO** is not supported in the InfluxQL compatibility API of InfluxDB OSS 2.x. With an appropriate Flux pipeline, **to()** can write results to a target bucket; output data must contain required columns such as **_time**, **_measurement**, **_field**, and **_value**, along with desired tags.

If the legacy statement was a scheduled Continuous Query, convert it into a Flux task. A task defines the schedule, time range to read, aggregation, and target bucket. Do not replace **SELECT INTO** with a single read query and assume the periodic schedule was preserved; execution schedule, processing window, and duplicate write risks must be redesigned.

## 6. InfluxQL Limitations to Audit

Current InfluxDB OSS 2.x documentation lists a supported InfluxQL subset and unsupported commands. Notable groups:

| Group | Example | Handling |
|---|---|---|
| Reading data | **SELECT** | Supported in read mode; check specific functions and syntax |
| Schema exploration | **SHOW DATABASES**, **SHOW MEASUREMENTS**, **SHOW TAG KEYS**, **SHOW FIELD KEYS** | Verify results on target version; consider Flux schema functions |
| Deleting data | **DELETE**, **DROP MEASUREMENT** | Supported but can delete data; control permissions and time conditions |
| Writing from queries | **SELECT INTO** | Not supported; convert to Flux **to()** or appropriate task |
| Database admin | **CREATE**, **ALTER**, **GRANT**, **REVOKE**, **KILL**, and many **DROP** commands | Manage via 2.x API/CLI and organization, bucket, token model |
| Cardinality | **SHOW SERIES CARDINALITY** | Not supported; choose corresponding schema/cardinality queries if provided by version |

The list above serves as an audit guide based on current OSS 2.x documentation, not a substitute for testing on the exact minor version. In particular, **SELECT** is supported for reading; do not deduce that every InfluxDB 1.x write or admin command works through **/query**. **DELETE** and **DROP MEASUREMENT** can erase data and must be controlled as state-mutating operations.

## 7. A Verifiable Conversion Workflow

Follow this order to avoid situations where queries run without error but point to the wrong data:

1. **Inventory applications and queries.** Record every database, retention policy, default policy, retention duration, measurement, dashboard, client library, InfluxQL query, Continuous Query, and credential in use.
2. **Classify queries.** Mark simple read queries that can stay on the compatibility API; queries using **SELECT INTO**, admin commands, or unsupported syntax must be rewritten.
3. **Design buckets.** For each DBRP pair, identify the target bucket, organization, and retention period. Separate buckets if legacy RPs have different retention lifecycles.
4. **Create or verify buckets.** Confirm buckets exist, retention periods are right, and data is present after the data migration step. DBRP mappings do not replace this step.
5. **Create explicit mappings.** Map each database/RP pair to its bucket ID; mark default only for the actual default RP.
6. **List and cross-check mappings.** Use **influx v1 dbrp list** or **GET /api/v2/dbrps**; ensure no DBRP pair is misrouted or overwritten.
7. **Set up authentication.** Create API tokens or 1.x-compatible authorizations with least-privilege bucket permissions. Update client secrets securely.
8. **Run parallel testing.** Using the same time range, measurement, tag filters, and fields, run queries on both legacy and new systems; compare point counts, timestamps, values, groups, and aggregated results.
9. **Migrate clients by group.** Update endpoints or Flux queries, monitor authentication errors, empty queries, latency, and server load before migrating the next group.
10. **Verify operations and rollback.** Keep backups, mapping inventory, and legacy configurations during the transition window. Decommission the legacy system only after dashboards, alerts, and scheduled tasks are confirmed.

If data also needs to be migrated manually, you can export line protocol separately per DBRP using InfluxDB 1.x's **influx_inspect export**, then write into the corresponding bucket using **influx write**. Exporting each DBRP separately preserves the relationship between legacy policies and new buckets while making reconciliation easier. After writing, still verify the actual data; creating a mapping does not prove data was imported.

## 8. Result Verification and Common Errors

### Minimum Test Suite

- **Routing:** queries specifying **db** and **rp** must go to the desired bucket; queries omitting **rp** must use the right default policy.
- **Time:** compare the same UTC range, timestamp precision, start/stop bounds, aggregation windows, and offsets.
- **Schema:** confirm measurement, field keys, tag keys, and tag values are present; do not confuse tags with fields.
- **Values:** compare point counts, min/max, mean, count, and sample timestamps. For aggregations, compare the same windows and gap-handling behavior.
- **Retention:** check retention periods on buckets, especially for legacy RPs with differing durations.
- **Permissions:** test with each application's actual token; read tokens must not be able to write, and write tokens do not need out-of-scope admin permissions.
- **Operations:** confirm dashboards, alerts, Telegraf/client writers, and scheduled tasks continue running; monitor HTTP errors, response times, and query load.

### Quick Diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| **database not found** or no data found | Missing DBRP mapping, wrong DB/RP name, or wrong bucket ID | List mappings, verify **db**, **rp**, and target bucket |
| Query returns data when RP is specified but empty when omitted | Default RP not configured properly | Check the **default** flag on mappings in the database |
| Query returns data from a different time range | Target bucket holds different data or wrong retention period | Check bucket, timestamps, and retention policy |
| HTTP **401** or **unauthorized** | Using UI login username/password, invalid token, or unsuitable authorization | Use an API token or create a 1.x-compatible authorization; verify header |
| HTTP **403** or permission error | Token lacks bucket read permission or DBRP management permission | Check token permission scope and organization |
| **SELECT INTO** or admin command reports unsupported | Compatibility API only supports a limited InfluxQL subset | Rewrite using Flux/API or convert to a task |
| Mapping suddenly points to another bucket | Duplicate DBRP pair mapping was recreated | Check change history, bucket IDs, and mapping list |
| Flux returns multiple tables or different column structure from InfluxQL | Flux group keys and **_field**/**_value** model | Check **group()** and use **pivot()** when a wide table format is needed |

Do not modify a mapping to fix a single broken query before verifying the target bucket. Changing a mapping can cause every application using that same DBRP pair to read from or write to a different bucket.

## 9. Aligning Query Choices with Time-Series Operations

For server metrics, sensors, and events, migration quality also depends on how measurements, tags, fields, and timestamps are organized:

- Use tags for attributes frequently filtered or grouped on, such as **host**, **device_id**, **site**, or **sensor_type**; use fields for measured values such as **temperature**, **pressure**, **cpu_usage**, and numeric payloads.
- Preserve timestamp meaning and precision during export/import. Wrong precision can place data points at a different time, breaking comparison queries.
- Place time conditions in InfluxQL **WHERE** or Flux **range()** as early as possible to limit the data scanned.
- Keep bucket retention aligned with dashboard and incident investigation needs. Raw data can be kept shorter than downsampled data; DBRP mappings should reflect this separation.
- Test alerting queries using the same time windows, aggregation functions, and thresholds. A small difference in windowing or null handling can trigger alerts early, late, or not at all.

DBRPs allow legacy applications to keep querying data by familiar database/RP names. Flux clearly expresses processing pipelines over buckets. Whichever approach is chosen, buckets, retention, schema, and access permissions remain components that must be designed and verified separately.

## References

- [InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — **/query** endpoint, authentication, and InfluxQL limitations.
- [Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP required before querying buckets with InfluxQL and how to call the compatibility endpoint.
- [Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — creating, listing, updating, deleting mappings; default RP and mapping behavior.
- [Manually upgrade from InfluxDB 1.x to 2.x](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — upgrade workflow, buckets, DBRP, authorizations, and data migration.
- [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — filter, group, and aggregate patterns.
- [Query InfluxDB with Flux](https://docs.influxdata.com/flux/v0/query-data/influxdb/) — result table structure with **_time**, **_measurement**, **_field**, **_value**, and tag columns.
- [Migrate continuous queries to tasks](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/migrate-cqs/) — converting Continuous Queries to Flux tasks.

> Lesson scope is the compatibility path from InfluxDB 1.x to InfluxDB OSS 2.x. Examples use v2 CLI/API syntax; confirm supported features and commands on the exact minor version of your server and CLI before deployment.
