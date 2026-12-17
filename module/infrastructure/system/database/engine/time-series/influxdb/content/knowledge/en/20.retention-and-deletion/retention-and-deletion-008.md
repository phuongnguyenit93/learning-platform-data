# Distinguishing Point Deletion, Measurement Deletion, and Full Resource Deletion

> **Chapter:** Retention and Deletion  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Distinguishing deletion scopes in InfluxDB: a set of points selected by time/tags, an entire measurement/table, and an entire bucket/database. This lesson presents syntax and APIs for InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core, and Enterprise; clarifying differences among data deletion, structural deletion, soft delete, hard delete, and retention.

## 1. Why Must You Identify the Exact Deletion Scope?

A factory monitoring system may store temperature, pressure, power, and machine status in the same database. When a gateway is discovered sending bad data, operators may want to delete only points emitted by that gateway over a time window. When retiring an old measurement, they want to remove the entire measurement. When shutting down a test environment, they may want to delete the whole database or bucket.

These three operations have very different consequences:

| Scope | Target Removed | Structure Preserved? | Example Purpose |
|---|---|---|---|
| **Point/row deletion** | Points matching time range and filter conditions | Measurement/table and database/bucket remain | Remove a bad batch or one device's data |
| **Measurement/table deletion** | All data and series/rows of one measurement/table | Database/bucket remains | Retire an obsolete measurement or wipe one table |
| **Full resource deletion** | Entire bucket/database along with its data and contained objects | Deleted resource no longer exists | Tear down a test environment or close an entire data scope |

A command containing the keyword `DELETE` does not necessarily delete just a single point. For example, `DELETE FROM cpu` in InfluxDB 1.x deletes every point belonging to measurement `cpu`; `DROP MEASUREMENT` removes both data and the measurement from the index. In InfluxDB 3, deleting a table defaults to a soft delete that renders the table unqueryable, whereas `data_only=true` deletes data while keeping the schema and related resources.

Before executing, always clarify four pieces of information: version/edition, database or bucket, measurement/table, and time range/predicate. Never copy a delete command from InfluxDB 1.x to 2.x or 3.x without checking semantics.

## 2. Distinguishing Points, Series, Measurements, Tables, and Databases/Buckets

### 2.1. Point and Series

A point is an observation at a timestamp, consisting of a measurement, tag set, and field set. Example:

```text
environment,site=plant-a,device=s07 temp_c=28.4,humidity=71.2 1735689600000000000
```

This point has:

- Measurement: `environment`.
- Tag set: `site=plant-a`, `device=s07`.
- Field set: `temp_c=28.4`, `humidity=71.2`.
- Timestamp: `1735689600000000000` nanoseconds.

A series is identified by measurement and tag set. Multiple points at different timestamps can belong to the same series. One point can hold multiple fields; series/tag-based delete APIs typically affect all fields of matching points, not just one individual field.

### 2.2. Measurement and Table

In InfluxDB 1.x/2.x, a measurement is a data group name inside a database/retention policy or bucket. InfluxDB 3 Core/Enterprise uses tables; in the InfluxDB 3 model, tables and measurements are corresponding objects.

This matters when reading commands:

- InfluxDB 1.x: `DROP MEASUREMENT`.
- InfluxDB 2.x: delete predicates can select `_measurement`; or use compatible InfluxQL to manage measurements.
- InfluxDB 3: manage tables via `influxdb3 delete table` or HTTP API `/api/v3/configure/table`.

### 2.3. Database and Bucket

| Generation | Data Container | Relationship to Measurement/Table |
|---|---|---|
| InfluxDB 1.x | Database, containing retention policies | Measurement resides within a database and retention policy |
| InfluxDB 2.x OSS/Cloud TSM | Bucket, belonging to an organization | Measurement resides within a bucket |
| InfluxDB 3 Core/Enterprise | Database | A database contains multiple tables |

Consequently, deleting an entire data resource is usually `DROP DATABASE` in InfluxDB 1.x, bucket deletion in InfluxDB 2.x, or database deletion in InfluxDB 3. Do not confuse InfluxDB 3's database with InfluxDB 1.x's separate database and retention policy pair.

## 3. Pre-Delete Verification Procedure

Deleting data can erase operational evidence, skew dashboards, and disrupt downstream processes. A safe workflow should follow this order:

1. **Confirm target:** host/cluster, organization, database/bucket, measurement/table, and production vs. test environment.
2. **Define predicate:** exact tags, measurement, and time range. Avoid overly broad conditions or omitting time bounds when required by the API.
3. **Preview with read query:** run `SELECT` with the same conditions to inspect affected series, timestamps, counts, and earliest/latest times.
4. **Check dependencies:** dashboards, alerts, tasks, downsampling jobs, continuous queries, tokens, caches, triggers, and applications using the resource.
5. **Ensure recoverability:** confirm backups/snapshots can be restored and cover the data to be deleted.
6. **Choose the right deletion level:** delete points if fixing a subset; delete measurement/table when retiring that structure; delete database/bucket when shutting down the entire scope.
7. **Execute and verify:** inspect responses, wait for any asynchronous processing, then re-query to check remaining data and structure.

A preview query is not a server-guaranteed dry run. It only checks scope before sending the delete command; data may change between preview and execution. For continuously ingesting systems, coordinate a maintenance window or stop producers from writing to the scope being cleaned.

### 3.1. Preview Example Using the Same Conditions as Deletion

Suppose you need to delete data for sensor `s07` at `plant-a` for one day:

```sql
SELECT time, site, device, temp_c, humidity
FROM environment
WHERE site = 'plant-a'
  AND device = 's07'
  AND time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
ORDER BY time
LIMIT 100;
```

Also verify point counts and time bounds using aggregates appropriate for your version. If results include more sites/devices than expected, stop and fix the predicate before deleting.

## 4. InfluxDB OSS 1.x: DELETE, DROP SERIES, DROP MEASUREMENT, and DROP DATABASE

InfluxDB 1.x manages data with InfluxQL. Deletion commands have distinct scopes; do not use them interchangeably.

### 4.1. DELETE: Deleting Points by Measurement, Tag, and Time

General syntax:

```sql
DELETE FROM <measurement>
WHERE <tag predicate> AND <time predicate>;
```

Example deleting CPU points for host `edge-07` over a time range:

```sql
DELETE FROM "cpu"
WHERE "host" = 'edge-07'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z';
```

`DELETE` deletes matching points without removing series from the index. Specifying only a measurement without narrow tag/time conditions can delete all data in that measurement.

You can delete data prior to a date across the entire database using a time condition without `FROM`:

```sql
DELETE WHERE time < '2025-01-01T00:00:00Z';
```

Notes for InfluxQL 1.x:

- `DELETE` can filter by measurement/tag and time.
- Using fields in `WHERE` to select points for deletion is not supported.
- `DELETE` does not remove series from the index; that is a key difference from `DROP SERIES`.
- InfluxQL docs note `DELETE` defaults to applying up to the current time; to delete future-dated data, specify the corresponding time range explicitly.

### 4.2. DROP SERIES: Deleting Points and Removing Series from Index

`DROP SERIES` deletes all points of matching series and removes the series from the index:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'edge-07';
```

You can omit `FROM` to filter series by tag across measurements in the database:

```sql
DROP SERIES WHERE "region" = 'test-lab';
```

`DROP SERIES` does not support filtering by time interval in `WHERE`. If your goal is deleting only a time range, use `DELETE`. If your goal is eliminating entire series by tag across all time, `DROP SERIES` fits better.

### 4.3. DROP MEASUREMENT: Deleting an Entire Measurement

```sql
DROP MEASUREMENT "legacy_temperature";
```

This command deletes all data and series of the specified measurement and removes the measurement from the index. Other measurements in the database remain intact.

One thing to keep in mind: `DROP MEASUREMENT` does not automatically delete related continuous queries. If the measurement is an input or output of a continuous query, check and manage the continuous query separately.

### 4.4. DROP DATABASE: Deleting an Entire Database

```sql
DROP DATABASE "telemetry_test";
```

`DROP DATABASE` deletes the data, measurements, series, continuous queries, and retention policies of the specified database. This is the broadest scope among the InfluxQL commands covered here. Never run it on a production database just to delete one measurement or one time range.

### 4.5. Quick Comparison of InfluxDB 1.x Commands

| Command | Deletes Points | Removes Series from Index | Deletes Measurement | Deletes Database |
|---|---:|---:|---:|---:|
| `DELETE` | Yes | No | No | No |
| `DROP SERIES` | Yes | Yes | No | No |
| `DROP MEASUREMENT` | Yes, entire measurement | Yes | Yes | No |
| `DROP DATABASE` | Yes, entire database | Yes | Yes | Yes |

Administrative commands generally require admin privileges when authentication is enabled. Verify account permissions and the active database before executing.

## 5. InfluxDB OSS 2.x: Delete API and Buckets

InfluxDB 2.x organizes data in buckets. To delete points, the standard API route is `POST /api/v2/delete`; the CLI provides `influx delete`.

### 5.1. Deleting Points via CLI

Example deleting data from measurement `environment` with tag `device=s07` over an interval:

```bash
influx delete \
  --bucket telemetry \
  --start '2025-01-01T00:00:00Z' \
  --stop '2025-01-02T00:00:00Z' \
  --predicate '_measurement="environment" AND device="s07"'
```

- `--bucket` selects the bucket.
- `--start` and `--stop` define the RFC3339 time range.
- `--predicate` is optional to narrow measurement/tags. If omitted, all data in the bucket and time range is deleted.

Predicates use InfluxQL-like syntax. InfluxDB 2.10 supports filtering by measurement (`_measurement`) and tags; it does not support deleting by field (`_field`/`_value`) or field value conditions. Predicates support equality comparisons and `AND` combinations; regex, `OR`, or inequalities are not supported per current delete predicate docs.

### 5.2. Deleting Points via HTTP API

Endpoint:

`POST /api/v2/delete`

Example:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?org=plant-ops&bucket=telemetry" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2025-01-01T00:00:00Z",
    "stop": "2025-01-02T00:00:00Z",
    "predicate": "_measurement=\"environment\" AND device=\"s07\""
  }'
```

The request requires organization (for OSS), bucket, and `start`/`stop`; `predicate` is optional. Without a predicate, the API deletes all points in the bucket within the specified time range.

Regarding completion timing:

- **InfluxDB OSS:** the API validates, processes the delete synchronously, and returns success/failure.
- **InfluxDB Cloud (TSM):** the API validates and queues the request; the operation runs asynchronously with eventual consistency. HTTP `2xx` indicates the request was accepted/queued, not that data has vanished from queries immediately.

After deletion succeeds, data is no longer queryable, though physical disk capacity may be reclaimed only when compaction runs.

### 5.3. Deleting a Measurement in InfluxDB 2.x

In the delete API, a measurement is selected via the `_measurement` predicate:

```text
_measurement="environment"
```

Combine this predicate with a time range to delete points belonging to the measurement over the specified interval. To remove all data for a measurement in a bucket, use a time range covering all data to delete plus the measurement predicate. Do not confuse this with deleting the bucket: the bucket and other measurements remain.

InfluxQL compatibility in InfluxDB 2.x also includes measurement management commands, yet when integrating applications, use the documented bucket delete API rather than assuming every administrative InfluxQL query from 1.x behaves identically.

### 5.4. Deleting an Entire Bucket

`influx bucket delete` deletes the bucket and all data inside it:

```bash
influx bucket delete \
  --name telemetry-test \
  --org plant-ops
```

Requires the exact bucket name or ID and organization. This deletes the bucket resource, not just points within a time range. Once a bucket is deleted, dashboards, tasks, token permissions, and applications referencing that bucket may stop working as before; check dependencies prior to execution.

## 6. InfluxDB 3 Core: Deleting Data, Tables, and Databases

InfluxDB 3 Core uses databases containing multiple tables; tables and measurements are corresponding objects. Deletion operations are documented in Core via CLI and the HTTP configuration API.

### 6.1. Deleting Data While Preserving Table Schema

Core supports deleting a table's data while keeping its schema and attached resources via `data_only=true`.

HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry&table=environment&data_only=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

The purpose of this operation is to empty the table's data so new data can be written into the same structure. Schema and table-level resources such as Last Value Cache (LVC) and Distinct Value Cache (DVC) are preserved per product docs.

This deletes data for the entire table, not one point or one tag set. If you only need to remove a few rows, do not use `data_only=true` as a substitute for row-level deletion.

### 6.2. Deleting a Table/Measurement

By default, `influxdb3 delete table` performs a soft delete: the table is scheduled for deletion and becomes unqueryable. You can use the CLI:

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  environment
```

Or HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry&table=environment" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

To schedule hard deletion at an ISO 8601 timestamp, pass `hard_delete_at`; to hard delete immediately, use `now` in the API or `--hard-delete now` in the CLI:

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --hard-delete now \
  environment
```

A soft-deleted table may appear under a renamed entry with a timestamp suffix in `SHOW TABLES` and `information_schema.tables` until hard deletion completes. Thus, when inspecting table lists post-delete, account for soft-deleted entries.

### 6.3. Deleting All Database Data While Preserving Database and Resources

Core has a `data_only=true` option on the database API to delete data while keeping schemas and database-level resources like tokens, triggers, LVC/DVC, and processing engine configuration.

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry&data_only=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

To delete both data and table resources while still keeping database-level resources, add `remove_tables=true`:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry&data_only=true&remove_tables=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Per current API docs, `remove_tables` applies only when `data_only=true`; it removes table resources/caches while preserving database-level resources such as tokens, triggers, and processing engine configuration.

### 6.4. Deleting an Entire Database

If the goal is deleting the entire database, do not pass `data_only=true`:

```bash
influxdb3 delete database \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry-test
```

Or call the HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry-test" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

By default, the database is soft-deleted and becomes unqueryable. Use `hard_delete_at` to schedule hard deletion; `now` means immediate hard delete, `never` retains soft delete, and `default` uses the system's default hard-delete time. Hard deletion is destructive; recovery via normal queries is impossible.

### 6.5. Does Core Delete Rows by Time/Tag Like 2.x?

Do not assume InfluxDB 2.x's point delete API or InfluxQL `DELETE` works on InfluxDB 3 Core. Current Core documentation describes deleting data at table/database scope via `data_only`, table deletion, and database deletion. Row-level deletion by time range and tag predicate is documented separately for InfluxDB 3 Enterprise with the upgraded storage engine.

If running Core and you must remove only a small group of points, design an alternative workflow matching your version/architecture, such as rebuilding clean data into a new table/database and switching consumers on schedule. Do not send SQL `DELETE FROM` statements if your server/edition does not support them.

## 7. InfluxDB 3 Enterprise: Conditional Row-Level Deletion

InfluxDB 3 Enterprise features row deletion by time range and tag predicate. This is not a universal capability across all InfluxDB 3 editions.

### 7.1. Storage Engine Requirement

Row-level deletion requires the upgraded storage engine. Current documentation states this is the default for new Enterprise clusters from version 3.11+. Clusters started on 3.10 or earlier must perform a storage engine upgrade using the supported procedure before using this feature.

Always check your cluster's release/upgrade guide. Never infer solely from server version numbers that an older cluster already runs the new storage engine.

### 7.2. Specifying Time Range and Tag Predicate

The `influxdb3 delete rows` command requires an explicit time scope:

- `--min-time`: start of range, inclusive.
- `--max-time`: end of range, exclusive.
- `--all-time`: delete across all time.

Scope can be narrowed with a tag predicate. Predicates support only tag comparisons against string literals combined with `AND`. Field columns, `OR`, `NOT`, or `IN` are not supported.

Example deleting rows for a region and host over an interval:

```bash
influxdb3 delete rows \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --min-time '2025-01-01T00:00:00Z' \
  --max-time '2025-01-02T00:00:00Z' \
  --predicate 'region = "us-west" AND host = "edge-07"'
```

Scope is defined by the intersection of time range and tag predicate. Without a tag predicate, all rows in the database within that time range can fall under deletion scope; read the command carefully and verify before sending.

### 7.3. Asynchronous Deletion and Application Delay

Row deletion in Enterprise is asynchronous:

1. Server records the delete request.
2. Request is persisted to object storage.
3. Compactor applies the request when rewriting affected run sets.
4. Only after compaction finishes do those rows stop appearing in queries.

By default, deletes may wait up to 24 hours after submission before being applied; `--row-delete-min-age` adjusts this minimum delay. Thus, the command returning success does not mean data immediately vanishes from queries.

Pending requests can be canceled before the compactor applies them via `influxdb3 cancel row-delete`. Status can be tracked via `system.row_deletes`; Enterprise also exposes compactor metrics related to row deletion. Clusters enforce a limit on pending delete requests, so do not submit large batches of delete requests without monitoring progress.

Current docs also note cases where ghost rows in un-compacted ingest tails can remain visible even after a request reports `completed`. If rows that should have been deleted still appear, inspect compaction and request status, then re-run per version guidance and verify row counts.

### 7.4. Delete Permissions

Deleting rows in Enterprise requires a token with `db:<DATABASE_NAME>:delete` permission on the target database. The `_internal` database requires an admin token. Do not grant delete permissions to dashboard/reader tokens that only need query access.

## 8. Comparison Across InfluxDB Generations

| Topic | InfluxDB 1.x OSS | InfluxDB 2.x OSS/Cloud TSM | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|---|---|
| Delete points by time/tag | InfluxQL `DELETE` | `influx delete` or `POST /api/v2/delete` | No row-delete workflow described in Core docs | `influxdb3 delete rows` on upgraded storage engine |
| Measurement predicate | `FROM measurement` | `_measurement` in predicate | Not applicable to Core row delete | By tag predicate and table/database |
| Field predicate | Unsupported | Unsupported in delete predicates | No Core row-level API | Unsupported; tag-only predicates |
| Remove series from index | `DROP SERIES` | No 1.x command as general API; bucket-scoped delete | No equivalent series-delete command in Core guides | Row delete is not 1.x's series-index operation |
| Delete measurement/table | `DROP MEASUREMENT` | Delete points by `_measurement`; or delete bucket | `influxdb3 delete table` / API | `influxdb3 delete table` / API |
| Delete entire resource | `DROP DATABASE` | `influx bucket delete` | `influxdb3 delete database` / API | `influxdb3 delete database` / API |
| Soft/hard delete | InfluxQL semantics; no v3 soft/hard resource delete pair | Delete points API; bucket deletion deletes resource | Table/database API has soft delete and hard-delete schedule | Table/database API and asynchronous row-delete |
| When data vanishes from queries | Per engine delete processing | OSS synchronous; Cloud eventual consistency | Table/database soft delete makes resource unqueryable; `data-only` per API | Row delete takes effect only after compaction |

The biggest difference: InfluxDB 1.x separates `DELETE`, `DROP SERIES`, `DROP MEASUREMENT`, and `DROP DATABASE`; InfluxDB 2.x uses bucket-scoped delete APIs; InfluxDB 3 Core focuses on table/database deletion and data-only deletion; InfluxDB 3 Enterprise adds tag/time row-level deletion on supported storage engines.

## 9. How Deleting Data Differs from Retention

Retention and explicit deletion both make data unqueryable, yet their purposes and operations differ:

| Criterion | Retention | Explicit Delete |
|---|---|---|
| Trigger | Automatic by data age/policy | Operator or application submits request |
| Scope | Data older than retention period | Points/series/measurement/table/database per API/command |
| Conditions | Primarily based on retention time | Time range, tag predicate, or resource name |
| When to use | Routine data growth control | Fixing bad data, removing disallowed data, cleaning up resources |

Do not use manual deletion instead of periodic retention. Nor should you shorten retention to handle one bad batch if doing so could expire other valid data.

In InfluxDB 3 Core, database retention determines maximum point age based on timestamp. Once points exceed retention, they are no longer queryable and will be purged by the engine's storage mechanism. Retention is a data lifecycle policy; deleting tables/databases is resource management.

## 10. Choosing the Right Operation by Scenario

| Scenario | Appropriate Scope | Rationale |
|---|---|---|
| One sensor emitted bad data for 30 minutes | Points/rows by time + tag | Preserves other sensors and other time spans |
| An entire host is decommissioned, but measurement stays for other hosts | Points/series by tag | Removes only the old host's series |
| Old measurement has no remaining consumers | Measurement/table | Removes all data and measurement structure |
| Unused test bucket in InfluxDB 2.x | Bucket | Cleans up the whole resource and data in the bucket |
| Staging database decommissioned | Database | Deletes all tables and data in the database |
| Need to empty a table while keeping schema to re-ingest | Table data-only in InfluxDB 3 | Preserves schema and table resources |
| Need to keep database-level tokens/triggers while wiping data | Database data-only in InfluxDB 3 | Preserves database-level resources |
| Must delete specific rows in InfluxDB 3 Enterprise | Row delete by time/tag | Row-level delete available on supported storage engine |

A useful rule: pick the smallest scope that fulfills the goal. If you want to delete one device, do not delete the measurement. If you want to empty a table, do not delete the database. If you want to shut down an entire bucket/database, inspect all consumers and dependent resources first.

## 11. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Running `DELETE FROM cpu` when intending to delete one host | Loses all CPU points for all hosts | Add tag predicate and time range |
| Using `DROP SERIES` to delete one time window | Command does not filter by time range as expected | Use `DELETE` with a time predicate |
| Using field values in 1.x/2.x delete predicates | Unsupported predicate or request error | Filter by tag/time; process data via another workflow |
| Omitting predicate in v2 API | Deletes all data in the bucket within the time range | Preview and verify bucket/time range |
| Confusing measurement deletion with bucket deletion | Wipes unrelated measurements too | Delete only the selected `_measurement` or table |
| Confusing soft delete with hard delete | Resource unqueryable yet entry remains until hard delete | Track status and hard-delete schedule |
| Assuming Cloud v2 HTTP `2xx` means data vanished immediately | Immediate queries may still see data due to eventual consistency | Wait for completion per Cloud semantics and re-check |
| Running 1.x commands on InfluxDB 3 Core | Wrong endpoint/syntax or unsupported | Read exact Core/Enterprise docs |
| Using `data_only=true` to delete a few rows | Deletes all data in the table/database | Use only when intentionally emptying the entire scope |
| Submitting many Enterprise row-deletes without checking compactor | Pending request backlog; hard to tell when finished | Monitor `system.row_deletes` and compactor metrics |
| No backup before hard delete | No recovery path for data | Verify backups and test restores regularly |

## 12. Pre- and Post-Deletion Checklist

### Before Deletion

- [ ] Verified exact InfluxDB version, edition, and storage engine.
- [ ] Verified host/cluster and environment.
- [ ] Verified database/bucket and measurement/table.
- [ ] Defined explicit time range and timezone.
- [ ] Verified tag predicate and avoided field predicates beyond API capabilities.
- [ ] Executed preview query with the same conditions.
- [ ] Evaluated dependent dashboards, alerts, tasks, continuous queries, and applications.
- [ ] Ensured backup/snapshot exists and restore procedure is known.
- [ ] Used a token with least-privilege permissions required.
- [ ] Distinguished data-only, soft delete, and hard delete.

### After Deletion

- [ ] Read HTTP status/CLI result and response body.
- [ ] If asynchronous, checked request/compaction status.
- [ ] Re-queried with the same time range/predicate.
- [ ] Verified measurement/table or bucket/database still exists as expected.
- [ ] Checked dashboards, alerts, and downstream pipelines.
- [ ] Recorded audit log: operator, timestamp, reason, scope, and outcome.
- [ ] Monitored physical capacity; did not assume disk space is freed immediately after delete.

## 13. Lab: Cleaning One Faulty Sensor Without Deleting the Measurement

### 13.1. Scenario

A database/bucket has measurement/table `environment`, covering multiple devices across multiple sites. Sensor `s07` at `plant-a` sent bad data from 00:00 to 00:15 UTC on 2025-01-01. The requirement is to remove bad data for that exact sensor while keeping all other data.

### 13.2. Preview

Run a read query with the same time range and tag predicate. Verify `site`, `device`, start/end timestamps, and sample field values. If the query returns any other sensor, do not send the delete command.

### 13.3. Execution by Version

**InfluxDB 1.x:**

```sql
DELETE FROM "environment"
WHERE "site" = 'plant-a'
  AND "device" = 's07'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
```

**InfluxDB 2.x OSS:**

```bash
influx delete \
  --bucket telemetry \
  --start '2025-01-01T00:00:00Z' \
  --stop '2025-01-01T00:15:00Z' \
  --predicate '_measurement="environment" AND site="plant-a" AND device="s07"'
```

**InfluxDB 3 Enterprise with upgraded storage engine:**

```bash
influxdb3 delete rows \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --min-time '2025-01-01T00:00:00Z' \
  --max-time '2025-01-01T00:15:00Z' \
  --predicate 'site = "plant-a" AND device = "s07"'
```

InfluxDB 3 Core lacks the row-level delete workflow shown in the Enterprise example. Do not substitute `data_only=true`, because that empties the entire table/database rather than just sensor `s07`.

### 13.4. Verification

After execution:

1. Re-query with the same conditions; no points should remain in the deleted range once the operation completes.
2. Query other devices at the same site to confirm their data remains intact.
3. Query `s07` outside the time range to confirm non-targeted history remains intact.
4. If using Cloud v2 or Enterprise row delete, wait for asynchronous processing/compaction and check status before concluding.
5. Record the audit entry and deletion reason.

## 14. Exercises and Solutions

### Exercise 1 — Delete One Host for One Day in InfluxDB 1.x

Measurement `cpu` has many hosts. Only host `edge-07` on 2025-01-01 is corrupted. Which command fits?

**Answer:** use `DELETE FROM cpu WHERE host='edge-07' AND time >= ... AND time < ...`. Do not use `DROP MEASUREMENT`, because that deletes data for every host.

### Exercise 2 — How Does DROP SERIES Differ from DELETE?

You want to delete the entire history of series with `host=edge-07`, without a time bound.

**Answer:** `DROP SERIES FROM cpu WHERE host='edge-07'` deletes points and removes series from the index. `DELETE` removes points without removing series from the index. `DROP SERIES` is not a tool for filtering a time range.

### Exercise 3 — InfluxDB 2.x Cannot Delete by Field

An application wants to delete all points with field `temperature > 90`.

**Answer:** InfluxDB 2.10 delete predicates do not support field values. Design another workflow based on tags/time or rebuilding a clean dataset; do not assume the API can delete by `_value`.

### Exercise 4 — Empty a Table in InfluxDB 3 Core While Keeping Schema

You want to re-ingest new data into the same table while keeping schemas/caches.

**Answer:** use the `DELETE` table API with `data_only=true`. Do not use the default table delete command if you want to preserve schema.

### Exercise 5 — Delete an Entire Bucket in InfluxDB 2.x

Test bucket `telemetry-test` is no longer used. What is the right command?

**Answer:** `influx bucket delete --name telemetry-test --org ORG`. This deletes the bucket and all data inside it, unlike `influx delete`, which deletes points by time range/predicate.

### Exercise 6 — InfluxDB 3 Enterprise Row Delete Has Not Made Data Vanish Yet

The CLI returned request accepted, yet queries still see the rows.

**Answer:** row deletion is asynchronous and applied by the compactor when rewriting run sets; by default it may wait up to 24 hours before applying. Inspect `system.row_deletes`, compactor metrics, and the ingest tail; do not conclude the operation failed simply because immediate queries still see rows.

### Exercise 7 — Delete Database While Keeping Tokens and Triggers in InfluxDB 3

You want to delete data while keeping schemas and database-level resources.

**Answer:** use the database API with `data_only=true`. To also remove table resources/caches while preserving database-level resources, add `remove_tables=true`. Do not omit `data_only=true`, because default deletes the entire database.

### Exercise 8 — Choosing the Smallest Scope

You want to delete one obsolete measurement in a database where 20 other measurements are actively used.

**Answer:** delete the specific measurement/table. Do not delete the database/bucket; that loses all measurements/tables in scope.

### Self-Check Questions

1. **What makes up a point?** Measurement/table, tag set, field set, and timestamp.
2. **How is a series identified?** Measurement and tag set.
3. **In InfluxDB 1.x, how does DELETE differ from DROP SERIES?** `DELETE` removes points while keeping the series index; `DROP SERIES` removes points and series from the index.
4. **What does DROP MEASUREMENT do?** Deletes all data/series of the measurement and removes the measurement from the index.
5. **What does DROP DATABASE delete in InfluxDB 1.x?** Data, measurements, series, continuous queries, and retention policies.
6. **Through which endpoint does InfluxDB 2.x delete points?** `POST /api/v2/delete`.
7. **What happens if predicate is omitted in the v2 API?** Deletes all data in the bucket within the time range.
8. **Can InfluxDB 2.10 delete by field?** No.
9. **How does deleting a bucket differ from deleting points?** Deleting a bucket removes the entire bucket resource and data; the delete API only removes points by time/predicate.
10. **In InfluxDB 3, does a table correspond to a measurement?** Yes.
11. **What does `data_only=true` on the table API do?** Deletes table data while preserving schema and table-level resources per the API.
12. **What does soft deleting a table/database mean?** The resource is scheduled for deletion and becomes unqueryable; only hard delete deletes permanently.
13. **Does Core have tag/time row-level deletion like Enterprise?** No row-delete workflow is described in current Core documentation.
14. **What does Enterprise row-level deletion require?** Upgraded storage engine and delete permission on the database.
15. **What do Enterprise row-delete predicates support?** Tag equality and `AND`; fields, `OR`, `NOT`, and `IN` are unsupported.
16. **Why might Enterprise row-delete not take effect immediately?** Requests are applied asynchronously when the compactor rewrites run sets.
17. **How does retention differ from explicit deletion?** Retention automatically removes data by age; explicit deletion is a scoped operation triggered by an operator.
18. **What is the most important step before deleting?** Verifying exact version, resource, time range, predicate, backups, and dependencies.

## 15. Official References

- [InfluxDB OSS 1.x — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/).
- [InfluxDB OSS 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB OSS 2.x — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/).
- [InfluxDB OSS 2.x — Delete API reference](https://docs.influxdata.com/influxdb/v2/api/delete/).
- [InfluxDB OSS 2.x — Delete predicate syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/delete-predicate/).
- [InfluxDB OSS 2.x — Delete a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/delete-bucket/).
- [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/).
- [InfluxDB 3 Core — Table API reference](https://docs.influxdata.com/influxdb3/core/api/table/).
- [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/).
- [InfluxDB 3 Core — Database API reference](https://docs.influxdata.com/influxdb3/core/api/database/).
- [InfluxDB 3 Enterprise — Delete data and row-level deletion](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/).
- [InfluxDB 3 Enterprise — Delete a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/delete/).
- [InfluxDB 3 Enterprise — Delete a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/delete/).

**Takeaway:** Choose the exact scope before deleting. InfluxDB 1.x distinguishes `DELETE`, `DROP SERIES`, `DROP MEASUREMENT`, and `DROP DATABASE`; InfluxDB 2.x deletes points via bucket-scoped delete APIs and deletes entire buckets via bucket delete; InfluxDB 3 Core supports wiping table/database data or deleting resources, while row-level deletion by time/tag is an Enterprise feature requiring the upgraded storage engine. Always preview with the same predicate, check backups, and verify post-operation state.
