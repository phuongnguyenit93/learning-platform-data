# Distinguishing Metadata in InfluxDB 1.x vs. InfluxDB 2.x

> **Chapter:** TSM Engine (1.x/2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This article compares how InfluxDB 1.x and InfluxDB 2.x organize, manage, and explore metadata. The focus covers two layers to distinguish: administrative metadata for storage and access (databases, retention policies, organizations, buckets, users, tokens) and schema metadata describing the time-series structure (measurements, series, tag keys/values, field keys/types).

The biggest change between the two generations lies at the management layer. InfluxDB 1.x places data in databases and retention policies; InfluxDB 2.x organizes resources by organizations and buckets, using API tokens for access control. However, the core point model remains familiar: measurements, tags, fields, and timestamps. A system upgrading from 1.x to 2.x should not view a bucket as a new kind of measurement; a bucket is a higher-level storage and retention scope.

This article focuses on InfluxDB OSS 1.x and OSS 2.x under the TSM model. Do not equate administrative metadata with on-disk TSM/TSI files: TSM/TSI belong to the storage and indexing layer, whereas databases/RPs or organizations/buckets are management concepts seen by operators and clients.

## 1. Learning Objectives

After this article, you can:

1. Distinguish administrative metadata from schema metadata for measurements and series.
2. Explain the database → retention policy → measurement hierarchy in InfluxDB 1.x.
3. Explain organization → bucket and retention periods in InfluxDB 2.x.
4. Identify unchanged components: measurements, tags, fields, timestamps, and series identity.
5. Use InfluxQL SHOW commands to explore metadata in 1.x.
6. Use the CLI, HTTP API, and Flux schema package to explore metadata in 2.x.
7. Distinguish standalone retention policies from bucket retention periods.
8. Understand DBRP mapping and how to map a database with multiple retention policies to 2.x.
9. Avoid common pitfalls during migration, authorization, and schema inspection.

## 2. Metadata Has Two Distinct Layers

### 2.1. Administrative Metadata

This is information used to organize where data resides, data lifecycle, and access permissions.

| Category | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Logical storage scope | Database | Bucket belonging to an organization |
| Retention policy | Retention policy (RP) attached to a database | Retention period configured on a bucket |
| User scope | Users and grants | Organization, users, authorizations/tokens |
| Data access permissions | Grants on databases | Tokens with read/write permissions on resources |
| Legacy API compatibility | InfluxQL /query, /write | v1-compatible API plus DBRP mapping |
| Administration tools | influx CLI 1.x, HTTP API, InfluxQL | influx CLI 2.x, /api/v2/*, UI |

In 1.x, a database is the logical container for measurements and retention policies. In 2.x, an organization groups users, buckets, and resources like dashboards/tasks; a bucket is where data is written and holds its own retention period.

### 2.2. Schema Metadata (Data-Schema Metadata)

Schema metadata describes the time-series structure inside a storage scope.

| Component | Meaning |
| --- | --- |
| Measurement | Logical data group name, e.g., cpu, temperature, http_requests |
| Tag key | Indexed metadata attribute name, e.g., host, region, device_id |
| Tag value | String value of a tag, e.g., api-01, hcm, sensor-17 |
| Field key | Measurement metric or value name, e.g., usage_user, temp_c, requests_total |
| Field value | Actual field value; can be numeric, string, or boolean per type rules |
| Series | A measurement combined with a specific tag set |
| Timestamp | Point timestamp |

These schema components do not disappear when moving from 1.x to 2.x. How schema is explored changes with query languages/APIs, yet the meaning of measurements/tags/fields remains foundational to the data.

### 2.3. Do Not Confuse Metadata with Data Points

Example point in line protocol:

~~~text
cpu,host=api-01,region=hcm usage_user=12.5,usage_system=3.2 1700000000000000000
~~~

Breakdown:

- Measurement: cpu.
- Tag keys: host, region.
- Tag values: api-01, hcm.
- Field keys: usage_user, usage_system.
- Field values: 12.5, 3.2.
- Timestamp: 1700000000000000000 (nanoseconds if write precision is ns).

Series identity is formed by measurement and tag set. Timestamps distinguish points across time; field values are the point's measured payload. Tags are typically indexed for fast filtering/grouping; fields store observed values and are not indexed like tags.

An example series is:

~~~text
cpu,host=api-01,region=hcm
~~~

Changing to host=api-02 makes it a different series. Only changing usage_user from 12.5 to 18.0 at a different timestamp keeps it in the same series.

### 2.4. The Same Schema Can Live in Different Administrative Scopes

The same point cpu,host=api-01 usage_user=12.5 ... can be written to:

- InfluxDB 1.x: database telegraf, retention policy autogen.
- InfluxDB 2.x: organization platform, bucket telegraf-autogen.

Measurements, tags, fields, and timestamps do not need to change simply because database/RP was replaced by bucket. What must be mapped are the storage scope and access permissions.

## 3. InfluxDB 1.x: Databases and Retention Policies

### 3.1. Administrative Structure

In InfluxDB 1.x, the logical structure is typically understood as:

~~~text
InfluxDB instance
  └── Database: telegraf
       ├── Retention policy: autogen
       │    ├── Measurement: cpu
       │    ├── Measurement: mem
       │    └── Measurement: disk
       └── Retention policy: downsampled_daily
            ├── Measurement: cpu
            └── Measurement: mem
~~~

A database can have multiple retention policies. Each RP defines retention duration, shard group duration, replication factor, and whether it is the default RP. When queries/writes omit an RP, InfluxDB uses the database's default RP.

Example database with two RPs:

~~~sql
CREATE DATABASE "telegraf";

CREATE RETENTION POLICY "autogen"
ON "telegraf"
DURATION INF
REPLICATION 1
SHARD DURATION 7d
DEFAULT;

CREATE RETENTION POLICY "downsampled_daily"
ON "telegraf"
DURATION 365d
REPLICATION 1
SHARD DURATION 30d;
~~~

autogen keeps data infinitely in this example; downsampled_daily keeps up to 365 days. The RP name is not the retention duration: autogen is the policy name, whereas DURATION INF defines the retention span.

### 3.2. Database and RP Participate in Query/Write Context

In InfluxQL, a database can be selected via USE in the CLI or the db parameter in the HTTP API. A retention policy can be specified using fully qualified measurement syntax:

~~~sql
SELECT MEAN("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time > now() - 1h
GROUP BY time(5m);
~~~

The fully qualified form is database.retention_policy.measurement. Using FROM cpu without specifying an RP causes the query to use the default RP in the database context.

RP is part of the storage path, not a tag or measurement. Two RPs can contain the same measurement and tag set with different retention durations.

### 3.3. User Metadata and Access Permissions

In 1.x, users authenticate with username/password when authentication is enabled. Grants attach permissions to databases:

~~~sql
SHOW USERS;
SHOW GRANTS FOR "telegraf_writer";

GRANT READ ON "telegraf" TO "dashboard_reader";
GRANT WRITE ON "telegraf" TO "telegraf_writer";
~~~

Permissions are typically granted per database; there is no organization/bucket/token layer like 2.x's native model. Some 1.x deployments have authentication disabled by config, so verify auth-enabled and HTTP endpoint protection policies instead of assuming every instance requires login.

## 4. Exploring Schema Metadata with InfluxQL in 1.x

### 4.1. Listing Databases and Retention Policies

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telegraf";
~~~

SHOW DATABASES lists databases visible to the account. SHOW RETENTION POLICIES reports name, duration, shard group duration, replication factor, and default policy.

Abbreviated output example:

~~~text
name      duration   shardGroupDuration   replicaN   default
----      --------   ------------------   --------   -------
autogen   0s         168h                  1          true
archive   365d       720h                  1          false
~~~

Duration 0s in retention policy output indicates infinite retention. Distinguish RP duration from shardGroupDuration: one is data lifecycle, while the other is the time span covered by a single shard group.

### 4.2. Listing Measurements

~~~sql
SHOW MEASUREMENTS ON "telegraf";

SHOW MEASUREMENTS ON "telegraf"
WITH MEASUREMENT =~ /^cpu/;
~~~

This command identifies measurements existing in the database. A measurement is a logical name, not a list of fields and tags. Regex or tag predicates can narrow results.

### 4.3. Listing Series

~~~sql
SHOW SERIES ON "telegraf"
FROM "cpu"
LIMIT 10;
~~~

SHOW SERIES returns series keys—that is, measurement plus tag set. This directly shows tag combinations generating series. Note: InfluxDB 1.x docs specify SHOW SERIES returns series only in the database's default retention policy; if a database lacks a default RP, this query may fail.

Avoid running unbounded SHOW SERIES on high-cardinality databases during peak hours. Results can be huge and unnecessary when you only want to inspect a specific measurement/tag.

### 4.4. Listing Tag Keys and Tag Values

~~~sql
SHOW TAG KEYS ON "telegraf" FROM "cpu";

SHOW TAG VALUES
ON "telegraf"
FROM "cpu"
WITH KEY = "host";
~~~

The first command shows tag keys like host, region, cpu. The second lists values of tag key host, such as api-01, api-02.

Tag values can be filtered further to inspect a specific region:

~~~sql
SHOW TAG VALUES
ON "telegraf"
FROM "cpu"
WITH KEY = "host"
WHERE "region" = 'hcm';
~~~

Tag values are metadata categorizing series. If a tag key receives a unique value per request or per UUID, series count can grow rapidly. When exploring metadata, inspect tag value counts rather than only tag key names.

### 4.5. Listing Field Keys and Data Types

~~~sql
SHOW FIELD KEYS ON "telegraf" FROM "cpu";
~~~

Example output:

~~~text
name: cpu
fieldKey       fieldType
--------       ---------
usage_user     float
usage_system   float
usage_idle     float
process_count  integer
~~~

SHOW FIELD KEYS reveals field names and data types. In InfluxDB 1.x, the same field key can have different types across shards. Metadata queries can list multiple types for one field key; do not assume a single database-wide type if data spans a long period or past ingestion wrote mixed types.

### 4.6. Limitations When Filtering Metadata by Time

Some meta queries can filter by time at the shard level. Results therefore have granularity roughly equal to shard group duration, not necessarily a precise per-second boundary. SHOW MEASUREMENTS also does not support time filtering in the same manner. When inspecting historical schema, consider shard group duration and data lifetime.

## 5. InfluxDB 2.x: Organizations and Buckets

### 5.1. Administrative Structure

In InfluxDB 2.x, an organization is a workspace grouping users and resources. A bucket stores data and carries a retention period:

~~~text
InfluxDB instance
  └── Organization: platform
       ├── Bucket: telegraf-live (retention 30d)
       │    ├── Measurement: cpu
       │    ├── Measurement: mem
       │    └── Measurement: disk
       ├── Bucket: telegraf-archive (retention 365d)
       │    ├── Measurement: cpu
       │    └── Measurement: mem
       └── Bucket: _monitoring
~~~

An organization can own multiple buckets. A bucket has one retention period applying to data inside that bucket. If two datasets share the same measurement yet need different lifecycles, you usually create two separate buckets.

An organization is not a database and a bucket is not a measurement:
- Organization defines administrative scope, members, and resources.
- Bucket defines where data is written and its retention period.
- Measurement remains the point group name inside a bucket.

### 5.2. Retention Period Replaces Retention Policy

In 1.x, a database can have multiple independent RPs. In 2.x, retention duration is configured directly on each bucket. Example:

~~~text
Organization: platform
  Bucket: metrics-raw          retention: 30d
  Bucket: metrics-downsampled  retention: 365d
  Bucket: audit-events         retention: 0 (infinite)
~~~

Retention period is a bucket property, no longer a separate RP object created by administrators with CREATE RETENTION POLICY. 0 denotes infinite retention in the bucket API; finite retention periods must obey minimum limits of the version/service in use.

### 5.3. Users and API Tokens

InfluxDB 2.x requires authentication. Users are members/owners in an organization; API tokens represent API/CLI access with read/write permission sets on specific resources.

For example, one token may only read bucket metrics-raw while another only writes to bucket metrics-raw. Splitting tokens by workload lets you revoke or scope access without sharing an instance-wide admin credential.

Do not confuse tokens with buckets:
- Bucket is the resource holding data.
- Token is the authentication and authorization credential.
- Organization is the scope grouping resources and members.

Tokens are created with fixed permissions; when permissions must change, you generally create a new authorization with the right permission set and rotate the client credential. Never embed real tokens in documentation, logs, or repositories.

## 6. Exploring Administrative Metadata in InfluxDB 2.x

### 6.1. Listing Organizations

Using the Influx CLI:

~~~bash
influx org list
~~~

Or calling the HTTP API:

~~~http
GET /api/v2/orgs
Authorization: Token <API_TOKEN>
~~~

Organization results contain ID, name, status, and resource links. The API is paginated; if an instance has many organizations, read subsequent pages rather than assuming one response always contains every result.

An organization is the scope grouping buckets, users, and certain resources. In OSS, an operator token can view resources across organizations; standard tokens are restricted to their granted permissions.

`influx org list` typically requires an operator token to list organizations instance-wide. A standard organization-scoped token may only see the organization it has access to; fewer results than expected do not prove the instance has only one organization.

### 6.2. Listing Buckets and Retention

~~~bash
influx bucket list --org platform
~~~

Corresponding API:

~~~http
GET /api/v2/buckets?org=platform
Authorization: Token <API_TOKEN>
~~~

Bucket metadata typically includes:
- Bucket ID and bucket name.
- Owning organization ID.
- Retention rules/retention period.
- Created/updated timestamps and resource links.

Bucket ID is the resource identifier; bucket name is the human-readable label used in queries/CLI. In automation, store the ID returned by the API/CLI rather than inferring IDs from names.

### 6.3. Listing User Authorizations and Tokens

~~~bash
influx auth list
~~~

API:

~~~http
GET /api/v2/authorizations
Authorization: Token <API_TOKEN>
~~~

An authorization describes the owning/scoped user, organization, and list of read/write permissions on resources. If expected tokens or authorizations are missing, check the permissions of the token calling the API; not every token is authorized to list all authorizations.

Tokens are sensitive credentials. Never place real token values in lesson outputs, logs, or screenshots. Some cloud services return redacted tokens when listing; in OSS, access to the authorizations API must be carefully protected.

### 6.4. Listing DBRP Mappings

~~~bash
influx v1 dbrp list
~~~

API:

~~~http
GET /api/v2/dbrps?org=platform
Authorization: Token <API_TOKEN>
~~~

A DBRP mapping contains:
- Database name per 1.x convention.
- Retention policy name per 1.x convention.
- Target bucket ID in 2.x.
- Owning organization.
- Default flag for the database's default retention policy.

This is compatibility metadata for 1.x clients/APIs. A native Flux application uses bucket names directly; it does not treat DBRP as native storage structure.

## 7. Exploring Schema Metadata with Flux in 2.x

### 7.1. Listing Buckets in an Organization

In Flux, `buckets()` returns accessible buckets in the current organization:

~~~flux
buckets()
~~~

Results can include organization ID, bucket name, bucket ID, associated retention policy, and retention period. This function discovers administrative containers; it does not list measurements or fields inside a bucket.

### 7.2. Listing Measurements

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "telegraf-live",
    start: -90d,
)
~~~

The function returns a `_value` column containing measurement names. `start` and `stop` can bound the exploration time range.

### 7.3. Listing Tag Keys, Tag Values, and Field Keys

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "telegraf-live",
    measurement: "cpu",
    start: -90d,
)

schema.measurementTagValues(
    bucket: "telegraf-live",
    measurement: "cpu",
    tag: "host",
    start: -90d,
)

schema.measurementFieldKeys(
    bucket: "telegraf-live",
    measurement: "cpu",
    start: -90d,
)
~~~

The three functions return tag keys, tag values, and field keys in the selected measurement. To explore across an entire bucket, use `schema.tagKeys()`, `schema.tagValues()`, and `schema.fieldKeys()` on the bucket.

### 7.4. Default Time Bound of the Schema Package

`schema.measurements()`, `schema.tagKeys()`, `schema.tagValues()`, and `schema.fieldKeys()` inspect only the last 30 days by default. `start` defaults to `-30d`; `stop` defaults to now and is exclusive.

Functions in the schema package are supported from Flux 0.88.0+. Early InfluxDB 2.x releases shipped older Flux versions; check the actual Flux version and schema API supported by your runtime. Older schema functions in package `influxdata/influxdb/v1` were deprecated in Flux 0.88.0 in favor of the schema package.

If a measurement or tag appeared only in data older than 30 days, default results may omit it. Widen the time range when checking historical schemas:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "telegraf-live",
    start: 2024-01-01T00:00:00Z,
    stop: 2025-01-01T00:00:00Z,
)
~~~

Schema package functions must execute within an InfluxDB context; Flux documentation notes they are unsupported in the standalone Flux REPL. If a query fails in the REPL, check the execution environment before concluding the schema does not exist.

### 7.5. Schema Exploration Is Not Reading Data

Schema functions return lists of measurement/tag/field names based on data inside the time range. They do not show every point, every field value, or every series key that has ever existed. To verify actual data, run a data query with an explicit measurement, field, and time range.

Example reading fields of measurement cpu:

~~~flux
from(bucket: "telegraf-live")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> keep(columns: ["_time", "host", "_value"])
~~~

Schema metadata tells you which columns to query; data queries return the observed points.

## 8. Direct Comparison of InfluxDB 1.x and 2.x

| Aspect | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Administrative boundary | Database | Organization containing buckets |
| Where points live | Database + retention policy | Bucket |
| Retention | RP is a separate object in database | Retention period is a bucket property |
| One database with multiple retention policies | Can have multiple RPs | Typically maps each DB/RP to a separate bucket |
| Measurement | Unchanged | Unchanged |
| Tag keys/values | Unchanged | Unchanged |
| Field keys/values | Unchanged | Unchanged |
| Series identity | Measurement + tag set | Measurement + tag set within bucket |
| Schema exploration | InfluxQL SHOW statements | Flux schema package and queries/APIs |
| Container discovery | SHOW DATABASES, SHOW RETENTION POLICIES | influx org list, influx bucket list, API |
| Authentication | Username/password, auth toggleable by config | Users, organizations, and API tokens; API requires auth |
| Data permissions | Grants per database | Token permissions per resource |

### 8.1. What Stays the Same When Upgrading?

- Measurement names do not automatically turn into buckets.
- Tag keys/values remain series-categorizing metadata.
- Field keys/values remain measurement data.
- Timestamps continue identifying point time.
- Series identity remains based on measurement and tag set.

### 8.2. What Must Be Redesigned?

- Databases and RPs must be mapped to buckets.
- Users/grants must convert to user memberships and token permissions.
- Clients must choose native 2.x API/Flux or the v1-compatible API.
- Administrative queries like CREATE DATABASE cannot run as before on the compatibility API.
- Retention, token scopes, and organizations must be tested independently after migration.

## 9. DBRP Mapping: Bridging Database/RP and Bucket

### 9.1. Why Is DBRP Mapping Needed?

InfluxDB 2.x provides a 1.x compatibility API for legacy clients using databases and retention policies. A DBRP mapping maps a database + retention policy pair to a bucket within an organization.

Example:
- A 1.x request sends database=telegraf, retention policy=autogen.
- Mapping locates target bucket telegraf/autogen.
- A 1.x request sends database=telegraf, retention policy=downsampled_daily.
- Mapping locates a different bucket telegraf/downsampled_daily.

DBRP is routing metadata for the compatibility API. When querying/writing with the native 2.x API or Flux, clients specify the bucket directly.

The retention policy name in a DBRP mapping is a 1.x compatibility label; it does not create an independent retention policy inside 2.x. Actual retention duration is governed by the target bucket's retention period. Therefore, do not infer retention duration from the `rp` name in a mapping.

### 9.2. One Database with Multiple RPs Must Map to Multiple Buckets

Suppose InfluxDB 1.x has:

~~~sql
CREATE DATABASE "telegraf";

CREATE RETENTION POLICY "autogen"
ON "telegraf"
DURATION INF
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "downsampled_daily"
ON "telegraf"
DURATION 365d
REPLICATION 1;
~~~

When migrating to 2.x, the corresponding design is:

~~~text
Organization: platform
  Bucket: telegraf/autogen
      retention: infinite
  Bucket: telegraf/downsampled_daily
      retention: 365d
~~~

Do not merge two RPs into one bucket if independent data lifecycles must be preserved. Merging them applies a shared retention and loses separation between raw and downsampled streams under the original policies.

### 9.3. Creating Buckets and Mappings via CLI

Example with Influx CLI 2.x:

~~~bash
influx bucket create --name "telegraf/autogen" --org "platform" --retention 0s
influx bucket create --name "telegraf/downsampled_daily" --org "platform" --retention 365d
~~~

Save the bucket IDs returned by the commands. Then create explicit mappings if mappings were not created automatically:

~~~bash
influx v1 dbrp create --db "telegraf" --rp "autogen" --bucket-id "<BUCKET_ID_AUTOGEN>" --default
influx v1 dbrp create --db "telegraf" --rp "downsampled_daily" --bucket-id "<BUCKET_ID_DOWNSAMPLED>"
~~~

Verify mappings:

~~~bash
influx v1 dbrp list
~~~

Retention 0s in the example denotes infinite retention. For finite retention, verify minimum bounds and supported units for the exact InfluxDB OSS 2.x release running.

### 9.4. InfluxDB 2.x Version Notes

InfluxDB OSS 2.10 docs describe virtual DBRP mappings created automatically when creating buckets following the database/retention_policy naming convention. A bucket named telegraf/autogen can generate a virtual mapping for database telegraf, RP autogen; if the database has no default RP yet, that mapping can be marked default.

Virtual mapping behavior and CLI commands must be verified on the exact 2.x version in use. On older releases or buckets not following the naming convention, check influx v1 dbrp list and create mappings manually when needed.

Each database + retention policy pair can map to only one bucket at a time. Creating a new mapping for the same pair can replace the old mapping. Before changing production mappings, record the current target bucket and verify which clients depend on it.

### 9.5. Two Access Styles After Migration

**Native 2.x clients** use buckets:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
~~~

**1.x-compatible clients** send InfluxQL requests with database/RP, and DBRP mapping routes requests to the corresponding bucket. Both access paths can read the same data while using different routing metadata.

## 10. 1.x Compatibility API in InfluxDB 2.x

### 10.1. Query/Write Endpoints

InfluxDB 2.x exposes compatibility endpoints:
- /query accepts InfluxQL per 1.x request conventions.
- /write accepts data per 1.x write conventions.
- DBRP mapping uses database and RP in the request to find the target bucket.

A compatible query request typically passes db, optionally rp, and q containing InfluxQL. Native 2.x APIs use organization, bucket, and token; Flux queries typically go through /api/v2/query.

### 10.2. Compatibility API Is Not All of InfluxDB 1.x

InfluxDB 2.x supports InfluxQL through the compatibility API with certain limitations. 1.x database administration commands are not fully supported; docs note INTO is unsupported, whereas DELETE and DROP MEASUREMENT are exceptions among permitted data management operations.

Therefore, do not use the /query compatibility endpoint to replace all 1.x administrative workflows. Create buckets via 2.x API/CLI, manage users/tokens via the authorization API, and manage DBRP mappings via DBRP commands/API.

### 10.3. Org Is Not Replaced by the Database Parameter

In v1-compatible requests, db and rp identify the DBRP mapping. Organization remains the scope owning buckets/mappings in 2.x. Native 2.x clients specify org and bucket; 1.x-compatible clients keep sending database/RP and rely on mappings.

Do not assume a database named telegraf in a legacy request equals an organization named telegraf. They are two separate metadata layers.

## 11. Common Mistakes When Reading or Migrating Metadata

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Measurement not found in Flux schema query | Default range is only the last 30 days | Widen start/stop |
| Schema function errors in Flux REPL | Schema functions need InfluxDB execution context | Run queries via InfluxDB, not standalone Flux REPL |
| Bucket has data, yet InfluxQL client sees nothing | Missing DBRP mapping or wrong org/bucket mapping | Check influx v1 dbrp list |
| Legacy DB can read only one retention policy | Only one bucket/mapping created for the database | Create separate buckets for each DB/RP pair |
| Data lands in wrong bucket | DBRP mapping points to wrong bucket or wrong default RP | Check database, RP, bucket ID, and default flag |
| SHOW SERIES missing series | Command returns series only in default RP | Verify default RP and use properly scoped queries |
| Field key shows multiple types | Data across shards has different field types | Check shards and ingest history; standardize field types |
| API returns 401/403 | Token lacks permissions or wrong organization | Check token scope and resource permissions |
| Cannot run CREATE DATABASE on 2.x | Database is no longer a native 2.x resource | Create buckets using 2.x CLI/API |
| Changing mapping causes clients to read different data | Old DBRP mapping was replaced | Save current mappings and verify consumers before changing |
| Admin token shared with Telegraf | Overly broad permissions granted | Issue a dedicated token with write permission only on the target bucket |
| Schema query returns incomplete results | Time range too narrow or token lacks read access | Widen time range and verify permissions |

### 11.1. Cardinality and Tag Metadata

Tag keys/values are indexed metadata; every measurement + tag set combination can form a distinct series. Tags like host, region, or device_id are usually helpful for filtering and grouping. Tags holding request UUIDs, session IDs, or timestamps can create very high cardinality.

When auditing metadata, do not merely count measurements. Check which tag keys have many values, which series grow rapidly, and whether continuously varying values were mistakenly placed in tags. Continuously varying measurements should usually be fields.

### 11.2. Do Not Compare Metadata Counts Across Mismatched Scopes

SHOW TAG VALUES output in 1.x may evaluate a specific database/RP/time context; schema functions in 2.x default to looking back only 30 days. Comparing two lists without aligning retention, time range, and measurement can falsely suggest metadata was lost during migration.

Compare the exact same:
- Measurement.
- Tag keys and tag values.
- Field keys and data types.
- Time range where data still exists.
- RP scope in 1.x vs. bucket/DBRP in 2.x.

## 12. Lab: Inventorying Metadata and Mapping from 1.x to 2.x

### 12.1. Scenario

A monitoring system runs InfluxDB 1.x:
- Database: telegraf.
- RP autogen: retains raw data infinitely, default RP.
- RP downsampled_daily: retains aggregated data for 365 days.
- Measurements: cpu, mem.
- Tag keys: host, region.
- Field keys of cpu: usage_user, usage_system, usage_idle.

The goal is migrating metadata to InfluxDB 2.x while preserving data semantics, retention, and legacy client access paths during the transition.

### 12.2. Step 1 — Inventory InfluxDB 1.x

Run read-only commands:

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telegraf";

SHOW MEASUREMENTS ON "telegraf";

SHOW TAG KEYS ON "telegraf" FROM "cpu";

SHOW TAG VALUES ON "telegraf" FROM "cpu" WITH KEY = "host";

SHOW FIELD KEYS ON "telegraf" FROM "cpu";
~~~

Record database, default RP, duration, measurements, tag keys/values, and field types. If series keys are needed, run SHOW SERIES with measurement and an appropriate LIMIT; avoid dumping all series when cardinality is high.

### 12.3. Step 2 — Design Organization and Buckets in 2.x

Create or select organization platform. Design two buckets:

| Bucket | 1.x Source | Target Retention |
| --- | --- | --- |
| telegraf/autogen | telegraf.autogen | Infinite |
| telegraf/downsampled_daily | telegraf.downsampled_daily | 365 days |

cpu/mem measurements and tags/fields do not need renaming unless separate schema requirements exist.

### 12.4. Step 3 — Create Buckets and DBRP Mappings

Create buckets following Section 9.3. Capture bucket IDs from CLI output, create mappings for each DB/RP, and mark autogen as default. Then run influx v1 dbrp list to verify:
- Both mappings exist.
- Both point to the right bucket IDs.
- Only autogen is marked default for database telegraf.
- No old mapping points mistakenly to another bucket.

### 12.5. Step 4 — Verify Metadata in 2.x

~~~bash
influx org list
influx bucket list --org platform
influx v1 dbrp list
influx auth list
~~~

Next, use Flux to inspect measurements and schema:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "telegraf/autogen", start: -90d)

schema.measurementTagKeys(
    bucket: "telegraf/autogen",
    measurement: "cpu",
    start: -90d,
)

schema.measurementFieldKeys(
    bucket: "telegraf/autogen",
    measurement: "cpu",
    start: -90d,
)
~~~

If data is older than 90 days, widen start to the required audit interval. Compare results against the 1.x inventory over the same data scope.

### 12.6. Step 5 — Test Native and Compatibility Clients

For native 2.x clients, query the bucket directly:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> limit(n: 5)
~~~

For legacy clients using InfluxQL, send queries through the compatibility endpoint with database=telegraf and RP=autogen. Verify mappings route to the target bucket; test both the default RP and downsampled_daily RP.

Do not check read queries alone. Perform a test write into a test environment, verifying the point lands in the target bucket with the right measurement/tags/fields and retention policy. Never run test writes in production without a test-data control procedure.

### 12.7. Step 6 — Pre-Cutover Reconciliation

- Compare measurement and field key counts.
- Compare tag keys and tag value sets across the same time range.
- Compare representative series and first/last points.
- Verify field data types.
- Verify retention periods and DBRP defaults.
- Confirm each writer/reader token has only required permissions.
- Test active dashboards, alerts, and Telegraf/clients.
- Prepare a rollback plan back to 1.x endpoints if queries/writes or mappings fail.

## 13. Metadata Administration Checklist

### When Operating InfluxDB 1.x

- [ ] Databases and retention policies follow a naming convention.
- [ ] Every database has an explicit default RP.
- [ ] Duration, shard group duration, and replication factor are documented.
- [ ] Users/grants are scoped per database.
- [ ] SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW TAG VALUES, and SHOW FIELD KEYS are used to inspect schema.
- [ ] SHOW SERIES includes LIMIT or filters suited to cardinality.
- [ ] Field types are verified across shards.

### When Operating InfluxDB 2.x

- [ ] The owning organization for each bucket is clearly identified.
- [ ] Bucket names, bucket IDs, and retention periods are recorded in inventory.
- [ ] Tokens are separated by workload with least-privilege read/write permissions.
- [ ] DBRP mappings exist for every active 1.x client/API.
- [ ] Default mappings match pre-migration default RPs.
- [ ] Flux schema queries specify start/stop covering the audit history.
- [ ] Schema functions run inside an InfluxDB context, not standalone Flux REPL.
- [ ] Do not rely on the compatibility API as a full database administration API.
- [ ] Never store real tokens in source code or logs.

## 14. Self-Check Exercises

### Exercise 1 — Distinguishing Two Metadata Layers

Which metadata do measurement, tag key, and field key belong to? Which metadata do bucket and organization belong to?

**Answer:** Measurement/tag/field are schema metadata describing data. Bucket and organization are administrative metadata defining storage scope and workspace.

### Exercise 2 — Database with Two RPs

A 1.x database has a 30-day raw RP and a 365-day archive RP. When moving to the 2.x bucket model, how many buckets should be created if separate retentions must be preserved?

**Answer:** Two buckets, one bucket per database/RP pair. A bucket has only one retention period applying to data inside the bucket.

### Exercise 3 — Is a Bucket a Measurement?

Bucket telemetry holds measurements cpu, mem, and disk. Do bucket and measurement share the same role?

**Answer:** No. A bucket is a storage container with a retention period; measurements are groups of points inside the bucket.

### Exercise 4 — Why Did Flux Schema Miss an Old Tag?

A tag appeared only 8 months ago, yet schema.tagKeys() was called without passing start. What is the likely cause?

**Answer:** Schema functions inspect only the last 30 days by default. Widen start and stop to cover historical data.

### Exercise 5 — What Does DBRP Mapping Do?

A 1.x client sends database=telegraf, rp=autogen. Which metadata does InfluxDB 2.x use to route the request?

**Answer:** DBRP mapping maps the database + retention policy pair to a bucket ID inside an organization.

### Exercise 6 — Can CREATE DATABASE Be Used on InfluxDB 2.x?

A 1.x admin script sends CREATE DATABASE through the /query compatibility endpoint. Why should you not expect it to work?

**Answer:** The compatibility API supports only a subset of InfluxQL; 1.x database management commands are not fully supported. Use native 2.x bucket API/CLI.

### Exercise 7 — SHOW SERIES Missing Data

SHOW SERIES returns fewer series than expected. What should be checked first?

**Answer:** Check the database's default RP because SHOW SERIES in InfluxDB 1.x returns series only in the default RP. Then check measurement, filters, and time/shard scope.

### Exercise 8 — Field Key Has Multiple Types

SHOW FIELD KEYS reports integer in one shard and float in another for the same field key. Can you conclude the metadata query is wrong?

**Answer:** No. InfluxDB 1.x can have differing field types across shards. Inspect ingest history and standardize data types.

### Exercise 9 — Tokens and Buckets

A Telegraf agent only needs to write to bucket metrics-raw. Should an operator token be used for the agent?

**Answer:** No. Create a token granted only write access to the required bucket, separating operational tokens from administrative tokens.

### Exercise 10 — Changing DBRP Mapping

A DBRP pair currently points to bucket A. An operator creates a new mapping with the same database/RP pointing to bucket B. What is the risk?

**Answer:** The old mapping can be replaced; compatibility clients may start reading/writing bucket B. Record the existing mapping and check consumers before changing.

## 15. Takeaways

- Administrative metadata defines where data is stored, retention, and permissions; schema metadata describes measurements, series, tags, and fields.
- InfluxDB 1.x uses databases and retention policies; a database can have multiple RPs with one marked default.
- InfluxDB 2.x uses organizations and buckets; buckets carry retention periods.
- Measurements, tag keys/values, field keys/values, timestamps, and series identity remain the shared point model across both generations.
- InfluxQL 1.x uses SHOW DATABASES, SHOW RETENTION POLICIES, SHOW MEASUREMENTS, SHOW SERIES, SHOW TAG KEYS, SHOW TAG VALUES, and SHOW FIELD KEYS to explore metadata.
- InfluxDB 2.x uses influx org list, influx bucket list, influx auth list, `/api/v2/*` APIs, and the Flux schema package.
- Flux schema functions default to a 30-day window; widen start/stop when checking history and run inside an InfluxDB context.
- DBRP mappings connect each 1.x client database + RP pair to a 2.x bucket; a database with multiple RPs usually requires multiple buckets.
- The 1.x compatibility API does not replace the full 2.x administration API. Use bucket API/CLI for native management.
- Separate tokens per workload, protect credentials, and verify mappings/retention before cutover.

## Official Reference Documentation

1. [InfluxDB 1.x — Explore your schema using InfluxQL: SHOW DATABASES, RETENTION POLICIES, SERIES, TAG KEYS, TAG VALUES, and FIELD KEYS](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/)
2. [InfluxDB 2.x — InfluxDB data schema: measurements, tags, fields, and TSM/TSI](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-schema/)
3. [InfluxDB 2.x — Manage buckets: buckets and retention periods](https://docs.influxdata.com/influxdb/v2/admin/buckets/)
4. [InfluxDB 2.x — Organizations API: organization as workspace grouping users, buckets, and resources](https://docs.influxdata.com/influxdb/v2/api/organizations/)
5. [InfluxDB 2.x — Buckets API: bucket metadata and retention rules](https://docs.influxdata.com/influxdb/v2/api/buckets/)
6. [InfluxDB 2.x — Explore your data schema with Flux: buckets and schema functions](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/)
7. [Flux — schema package: measurements, tag keys, tag values, and field keys](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/)
8. [InfluxDB 2.x — Database and retention policy mapping: DBRP](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)
9. [InfluxDB 2.x — Manually upgrade from InfluxDB 1.x to 2.10: DBRP mapping and migration](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/)
10. [InfluxDB 2.x — InfluxDB 1.x compatibility API: query/write and InfluxQL limitations](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)
11. [InfluxDB 2.x — Security and access endpoints: authorization and token permissions](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/)

*This document focuses on InfluxDB OSS 1.x and OSS 2.x under the TSM model. Compatibility commands/APIs must be verified against the exact minor release deployed; in particular, virtual DBRP mapping is documented for OSS 2.10. Article has not yet passed the STEP 6 NEW technical Content QA review.*