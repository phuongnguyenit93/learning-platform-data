# Deleting by Time Range and Predicate in InfluxDB 1.x or 2.x

> **Chapter: Retention and Deletion.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, helping learners organize and query time-series data for metrics, sensors, and events. This article focuses on selective data deletion by **time range** and **predicate** in InfluxDB OSS 1.x and OSS 2.x. It clarifies InfluxQL `DELETE` syntax, 2.x CLI/API deletion, supported predicate scope, differences from `DROP SERIES`/`DROP MEASUREMENT`, and how to verify data has been removed from query results.

## 1. Learning Objectives

After this lesson, learners can:

1. Choose the right deletion mechanism for InfluxDB 1.x or 2.x.
2. Write InfluxQL `DELETE` statements by measurement, retention policy, tag, and timestamp.
3. Use `influx delete` or `POST /api/v2/delete` to delete data in a 2.x bucket.
4. Accurately define time ranges, timezones, and `start`/`stop` bounds.
5. Write syntactically valid delete predicates and understand their limitations.
6. Distinguish `DELETE` from `DROP SERIES`, `DROP MEASUREMENT`, `DROP DATABASE`, and retention expiry.
7. Understand why data may no longer be queryable yet disk space does not shrink immediately.
8. Recognize differences between InfluxDB OSS 2.x and InfluxDB Cloud (TSM).
9. Build a workflow to preview, back up, test delete, verify, and audit operations.
10. Handle cases requiring deletion by field value even though OSS does not support field predicates.

## 2. Version Scope and Core Principles

This lesson applies to:

- **InfluxDB OSS 1.x:** uses databases, retention policies (RP), measurements, and InfluxQL. The primary command is `DELETE`.
- **InfluxDB OSS 2.x:** uses organizations, buckets, measurements, and the delete API/CLI. The CLI command is `influx delete`; the endpoint is `POST /api/v2/delete`.
- **InfluxDB 1.8+:** additionally provides the `/api/v2/delete` endpoint compatible with 2.x predicates; the `bucket` parameter maps to `database/retention-policy`.

Do not apply these examples to InfluxDB 3 Core SQL. InfluxDB 3 has a different storage/query engine and API.

**Core principle:** `DELETE` in OSS 1.x/2.x selects points by timestamp and measurement/tag predicate. You cannot write deletion conditions directly on field values in InfluxDB OSS 1.x or OSS 2.10. If a business requirement says "delete points where temperature is greater than 80," you need a separate filtering and data-rebuilding workflow; never mechanically turn a `SELECT` condition into a `DELETE`.

## 3. What Does Deleting Data Mean?

An InfluxDB point consists of measurement, tag set, field set, and timestamp. A delete command specifies the set of points to remove from queryable data.

Distinguish three milestones:

| Milestone | Meaning |
|---|---|
| Delete command accepted | Server receives and processes the request per version semantics |
| Points no longer queryable | Normal queries no longer return the deleted points |
| Physical capacity reclaimed | Compaction removes old data blocks/tombstones from storage files |

In the TSM engine, deletion does not necessarily rewrite entire TSM files immediately. InfluxDB records delete/tombstone entries, updates necessary caches/indexes, and lets compaction clean up marked data blocks. Thus, disk usage may decrease later than when data disappears from queries.

Do not treat an HTTP `204` or an empty InfluxQL result as proof that data files have been compacted and disk space has been reclaimed instantly.

## 4. InfluxDB 1.x: Using InfluxQL DELETE

### 4.1. General Syntax

Within a selected database, basic syntax:

```sql
DELETE FROM <measurement>
WHERE <tag_predicate> AND <time_predicate>
```

You can omit `FROM` or `WHERE` depending on the scope to delete. Examples:

- `DELETE FROM measurement`: deletes all points of that measurement in the default RP.
- `DELETE FROM measurement WHERE host='web-01'`: deletes points belonging to the selected series/tag `host`.
- `DELETE FROM measurement WHERE time < '2026-01-01T00:00:00Z'`: deletes points of the measurement before that timestamp.
- `DELETE WHERE time < '2026-01-01T00:00:00Z'`: deletes data across the database matching the time condition—use with extreme caution due to its broad scope.

A successful `DELETE` command returns an empty result. Run a `SELECT` query afterward to verify.

### 4.2. Selecting the Right Database and Retention Policy

InfluxDB 1.x can store the same measurement across multiple RPs. Before deleting, confirm the target database and RP:

```sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "observability";
```

Select the database:

```sql
USE "observability";
```

If deleting within a specific RP, qualify both RP and measurement in `FROM`:

```sql
DELETE FROM "realtime"."cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND "host" = 'web-01';
```

This avoids accidentally acting on the default RP when the actual data resides in another RP. When deleting series in an RP, InfluxQL `DELETE` requires specifying a single RP in `FROM`; do not use regex to select RP names.

### 4.3. Deleting by Time Range

Example deleting CPU data older than December 1:

```sql
USE "observability";

DELETE FROM "cpu"
WHERE time < '2026-12-01T00:00:00Z';
```

Example deleting a specific day using a half-open interval:

```sql
DELETE FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

Using an inclusive lower bound (`>=`) and exclusive upper bound (`<`) prevents adjacent windows from overlapping. If you must delete a single exact timestamp, verify precision and how InfluxQL compares timestamps in your running version.

### 4.4. Combining Time with a Tag Predicate

Example deleting only an old host's data over a range:

```sql
DELETE FROM "cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z';
```

The tag predicate narrows the series set; the time predicate narrows the time span within those series. This fits removing data for a decommissioned device while preserving data from other hosts.

### 4.5. Deleting by Multiple Tags

```sql
DELETE FROM "sensor_environment"
WHERE "site" = 'hcm'
  AND "device_id" = 'sensor-017'
  AND time < '2026-12-01T00:00:00Z';
```

Tag predicates are combined with `AND` to select the exact tag combination. Verify tag keys/values before deleting; tag values are compared as strings and must match exact spelling, case, and escaping.

### 4.6. Deleting by Regex Tag in InfluxQL 1.x

InfluxQL `DELETE` supports regular expressions in `FROM` when selecting measurements and in `WHERE` when selecting tag values. Example:

```sql
DELETE FROM /cpu_.*/
WHERE "host" =~ /test-node-.*/
  AND time < '2026-12-01T00:00:00Z';
```

Regexes can match more broadly than expected. Use only after previewing with `SELECT` using the same conditions and confirming the list of measurements/series. InfluxQL `DELETE` does not support regexes for selecting retention policies in `FROM`.

### 4.7. DELETE Does Not Support Field Predicates

The following example is **invalid** for deleting by field value:

```sql
-- Not supported: temperature_c is a field.
DELETE FROM "sensor_environment"
WHERE "temperature_c" > 80;
```

`DELETE` does not support fields in `WHERE`. Valid conditions center on time and tags; measurements are selected via `FROM`.

To remove points whose field exceeds a threshold, use a separate pipeline to:

1. `SELECT` data and identify points to retain.
2. Write the valid dataset to a temporary measurement/database or a new database/bucket.
3. Verify point counts, timestamps, tags, and field types.
4. Switch applications to the cleaned data source.
5. Delete the old source only after confirming the replacement.

This procedure requires careful checks on cardinality, retention, permissions, and rewrite cost. Never substitute a broad tag/time `DELETE` to simulate an unsupported field predicate.

## 5. DELETE vs. DROP SERIES and DROP MEASUREMENT in 1.x

These commands have similar names but different scopes:

| Command | Scope | Time Predicate? | Series Index Impact |
|---|---|---|---|
| `DELETE` | Deletes points in matching measurements/series | Yes | Does not remove series from index |
| `DROP SERIES` | Deletes all points of matching series | No | Yes, removes series from index |
| `DROP MEASUREMENT` | Deletes all data and series in measurement | No | Removes measurement/series from index |
| `DROP DATABASE` | Deletes entire database, RPs, and associated data | No | Removes entire database scope |

### 5.1. DROP SERIES Is Not a Time-Range DELETE

Example:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'retired-node-07';
```

This command deletes every point belonging to that host's series in the measurement, not just a range of days. `DROP SERIES` does not support time filtering in `WHERE`. Use it only when you want to permanently purge the series and accept deleting its entire history.

### 5.2. When to Use DROP MEASUREMENT?

```sql
DROP MEASUREMENT "temporary_debug";
```

This deletes all points and series of the measurement and removes the measurement from the index. Do not use it if your goal is only to delete a time range or a specific tag.

### 5.3. Why Does DELETE Not Reduce Cardinality Like DROP SERIES?

`DELETE` removes points without removing series from the index. If your goal is reducing series cardinality after certain series become obsolete, `DROP SERIES` or `DROP MEASUREMENT` may be appropriate, though with a broader deletion scope and potential CPU cost from compaction.

Do not run `DROP SERIES` in frequent small batches if time-based `DELETE` suffices. InfluxData documentation notes that `DROP` commands can be CPU-intensive because they often trigger TSM compaction.

## 6. InfluxDB 2.x OSS: Using influx delete

### 6.1. CLI Syntax

InfluxDB OSS 2.x provides the command:

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "2026-12-01T00:00:00Z" \
  --stop "2026-12-02T00:00:00Z" \
  --predicate '_measurement="cpu" AND host="web-01"'
```

Meaning:

- `--org`: organization owning the bucket.
- `--bucket`: bucket to delete from.
- `--start`: start time in RFC3339 format.
- `--stop`: stop time in RFC3339 format.
- `--predicate`: optional, restricts measurement/tags to delete.

If `--predicate` is omitted, the CLI deletes all data in the bucket with timestamps inside `start`/`stop`. Therefore, omitting `--predicate` does not mean "delete nothing"—it widens the scope to the entire bucket within the time range.

The CLI can pull host, organization, and token from the active configuration. If not configured, pass connection/token flags per CLI instructions. Never embed real tokens in committed or shared script files.

### 6.2. Deleting All Measurements in a Time Range

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "2026-01-01T00:00:00Z" \
  --stop "2026-02-01T00:00:00Z"
```

With no predicate, every measurement and series in the bucket during that time range falls within the deletion scope.

### 6.3. Deleting a Measurement and Tag

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "1970-01-01T00:00:00Z" \
  --stop "2026-12-01T00:00:00Z" \
  --predicate '_measurement="cpu" AND host="retired-node-07"'
```

This example uses an early `start` to cover full history prior to `stop`. In production, select precise `start`/`stop` bounds per requirements rather than defaulting to a massive range.

### 6.4. Delete Predicates in OSS 2.10

In InfluxDB OSS 2.10, predicates can select supported measurements and tags/columns. You cannot use a predicate to delete by field value. Excluded system columns include:

- `_time`: time is passed via `start`/`stop`.
- `_field`: deleting by field is not supported.
- `_value`: deleting by field value is not supported.

In OSS 2.10, delete predicates do not support `OR`, regex, or `!=`; only equality (`=`) and conjunction (`AND`) are supported. Specific limits:

| Feature | OSS 2.10 |
|---|---|
| Equality `=` | Yes |
| Conjunction `AND` | Yes |
| `OR` | No |
| `!=` | No |
| Regex | No |
| Condition on `_measurement` | Yes |
| Condition on tag | Yes |
| Condition on field value | No |
| Time condition in predicate | No; use `start`/`stop` |

Valid predicate example:

```text
_measurement="cpu" AND host="web-01" AND region="ap-southeast"
```

Unsupported examples:

```text
host="web-01" OR host="web-02"
temperature_c>80
_field="temperature_c"
_value>80
```

To delete multiple tag values, issue multiple requests with separate predicates or redesign the workflow without `OR`/regex. To delete by field, see the clean-dataset rebuild procedure in Section 10.

## 7. InfluxDB 2.x OSS: Delete API

### 7.1. Endpoint and Request Body

InfluxDB OSS 2.x provides the endpoint:

```http
POST /api/v2/delete?org=<org>&bucket=<bucket>
```

The request body is JSON containing `start`, `stop`, and optional `predicate`:

```json
{
  "start": "2026-12-01T00:00:00Z",
  "stop": "2026-12-02T00:00:00Z",
  "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
}
```

`curl` example:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?org=acme&bucket=metrics" \
  --header "Authorization: Token YOUR_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
  }'
```

In OSS, pass `org` or `orgID` and `bucket` or `bucketID`. The token needs write permission on the bucket (`write-bucket` or `write-buckets` per API permissions). The endpoint returns HTTP `204` on success.

### 7.2. Start/Stop Time Range

The Delete API uses:

- `start`: inclusive, includes points exactly at the start timestamp.
- `stop`: exclusive, excludes points exactly at the stop timestamp.

For example, `start` 08:00 and `stop` 09:00 deletes points with timestamps from `08:00:00Z` up to just before `09:00:00Z`. Half-open intervals prevent consecutive deletes from touching the same boundary point.

Use RFC3339 with an explicit timezone, typically UTC marked with `Z`. Avoid passing local timestamps without an offset when unsure how the server interprets them.

### 7.3. No Predicate Means Deleting the Whole Bucket in That Range

If the body contains only:

```json
{
  "start": "2026-12-01T00:00:00Z",
  "stop": "2026-12-02T00:00:00Z"
}
```

every point in the bucket within the selected time range will be deleted. This is intentional API behavior, not a missing-predicate error.

### 7.4. Responses and Synchronicity

In InfluxDB OSS 2.x, the API validates and processes the delete synchronously before returning a success response. HTTP `204` confirms the deletion is complete at the API level; deleted points are no longer queryable. Physical data may remain in TSM files until compaction runs.

InfluxDB Cloud (TSM) has different semantics: deletes are validated, queued, processed asynchronously, and reach eventual consistency. HTTP `2xx`/`204` in Cloud may confirm only that the request was queued, not that every query immediately sees the deletion result.

## 8. InfluxDB 1.8+ and the v2-Compatible Endpoint

InfluxDB OSS 1.8+ includes `/api/v2/delete` to support predicates compatible with 2.x clients. In this API:

- The `bucket` query parameter has the format `database/retention-policy`.
- `start` and `stop` are in the JSON body.
- `start` is inclusive, `stop` is exclusive.
- `precision` can be `ns`, `us`, `ms`, or `s`.
- `predicate` uses `_measurement` and tag keys.

Example:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?bucket=observability/realtime&precision=ns" \
  --header "Authorization: Bearer YOUR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
  }'
```

This is a compatibility API added in 1.8+, which does not mean InfluxDB 1.x has native 2.x buckets. `bucket` is simply how the API represents the `database/RP` pair.

## 9. Delete Predicates: Understanding Scope Properly

A predicate specifies the measurement and tags/columns targeted by the request. It does not replace the time range; in the 2.x API, time bounds reside in `start`/`stop`.

### 9.1. Measurement Predicate

```text
_measurement="sensor_environment"
```

Selects points belonging to measurement `sensor_environment` within the request's time range.

### 9.2. Tag Predicate

```text
site="hcm" AND device_id="sensor-017"
```

Selects series matching the tag pair. When two tags must both match, use `AND`.

### 9.3. Combined Measurement and Tag Predicate

```text
_measurement="sensor_environment" AND site="hcm" AND device_id="sensor-017"
```

This is a standard pattern to delete only one sensor in one measurement over a specific time range.

### 9.4. Escaping Tag Names with Special Characters

Predicates follow InfluxQL-like syntax. If a tag key is a reserved keyword or contains special characters, double-quotes must be escaped inside the predicate string so the parser recognizes the identifier. For example, a tag name with a hyphen must be quoted per predicate rules.

Test with a small request in a test environment before running predicates with complex escaping. Never concatenate unvalidated raw user input into a predicate.

## 10. When You Must Delete by Field Value

InfluxDB OSS 1.x `DELETE` does not support fields in `WHERE`. InfluxDB OSS 2.10 likewise does not support deleting by field; `_field` and `_value` are excluded from predicates. For example, "delete points with `temperature_c > 80`" cannot be expressed directly using OSS `DELETE`/predicates.

A safe alternative is building a clean dataset:

1. Identify the time range, measurement, tags, and fields to inspect using `SELECT`/Flux.
2. Read or export points to keep, preserving timestamps, tag sets, and field types.
3. Write the retained data to a new target measurement/bucket.
4. Reconcile point counts, series counts, min/max timestamps, tag cardinality, and random samples.
5. Switch dashboards, tasks, and applications to the new data source.
6. Only after confirming cutover and backups, delete the old source using `DROP MEASUREMENT`, bucket deletion, or an appropriate procedure.

This approach can cost time and temporary disk space, rather than pretending to use a field predicate the engine does not support.

**Product exception:** InfluxDB Cloud (TSM) has separate documentation supporting deletion by `_field`. Do not extrapolate that Cloud feature to InfluxDB OSS 2.10. If your environment is Cloud TSM, check the exact docs and service limits in use.

## 11. DELETE vs. Retention Policy/Bucket Retention

`DELETE` is a conditional operation invoked by an operator. A retention policy in 1.x or a 2.x bucket retention period is an automatic policy removing data by age.

| Requirement | Appropriate Mechanism |
|---|---|
| Delete data before a date in one measurement | Time-based `DELETE` |
| Delete data for a host/tag over a time range | Time + tag predicate `DELETE` |
| Delete data for an entire measurement | `DROP MEASUREMENT` or measurement predicate in 2.x |
| Continuously delete all old data by age | Retention policy/bucket retention |
| Delete all data in a database/bucket | `DROP DATABASE` or delete bucket |
| Remove series from index in 1.x | `DROP SERIES` |

Retention policies delete by retention duration and shard groups, not by tag predicates. Changing retention duration is not a way to isolate a specific host or measurement. Conversely, `DELETE` does not replace an automatic retention policy.

If you only want to keep detailed data for 30 days, configuring retention is usually better than running manual `DELETE` daily. To remove just a faulty device's data, use an appropriate tag/time predicate.

## 12. Tombstones, Compaction, and Disk Space

### 12.1. InfluxDB 1.x TSM

In the TSM engine, deletes are written as delete entries in the WAL and update the Cache/FileStore. For TSM files containing affected data, the engine creates tombstones marking blocks to ignore. Queries skip marked data; compaction later strips deleted blocks out of TSM files.

Therefore, after `DELETE`:

- Queries may stop returning points.
- Old TSM files can still remain on disk.
- Tombstone files can persist until compaction.
- Disk space is reclaimed after compaction writes new files and drops old ones.

### 12.2. InfluxDB 2.x OSS

OSS 2.x docs likewise distinguish query visibility from physical storage: once deletion finishes, points are no longer queryable, yet remain on disk until the compaction service runs.

Do not manually run compaction or delete TSM files to force capacity reclamation without understanding shard state. Use operational tools supported for your exact version.

### 12.3. DELETE Does Not Automatically Reduce Series Cardinality

In 1.x, `DELETE` does not remove series from the index. If the goal is reducing cardinality, consider `DROP SERIES` or `DROP MEASUREMENT`. Those commands have broader scope and can cause CPU load due to compaction.

In 2.x, deleting points from a bucket does not equate to deleting the bucket or all associated metadata/schema. Re-check series, measurements, and fields using your version's query capabilities.

## 13. Safety Procedure Before Deletion

Data deletion is usually not directly reversible. Before issuing `DELETE`, follow these steps:

1. **Confirm exact instance and version:** OSS 1.x, OSS 2.x, or Cloud TSM.
2. **Confirm exact scope:** database/RP or organization/bucket.
3. **Confirm timezone:** convert business timestamps to RFC3339 UTC.
4. **Preview with SELECT/Flux:** use the same measurement, tags, and time range to inspect affected data.
5. **Estimate volume:** count points/series or query samples before deleting.
6. **Back up/export:** ensure a recovery copy exists if the selected scope is wrong.
7. **Test on a small window:** delete a short time window or one specific tag first.
8. **Execute:** use `DELETE`, `influx delete`, or the API for your exact version.
9. **Verify:** re-run queries and confirm target data is no longer returned.
10. **Monitor compaction:** check disk usage after compaction has time to complete.
11. **Record audit log:** store operator, timestamp, database/bucket, `start`/`stop`, predicate, response, and verification results.

### 13.1. Preview in InfluxQL 1.x

Before running:

```sql
SELECT COUNT("usage_user")
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z';
```

You can inspect sample points:

```sql
SELECT *
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z'
LIMIT 20;
```

A `SELECT` preview does not guarantee the exact number of deleted points if data changes concurrently between preview and `DELETE`. For continuously ingesting workloads, consider pausing writers or accepting that scope can shift during the operation.

### 13.2. Preview in Flux 2.x

Example reading data prior to deletion:

```flux
from(bucket: "metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-12-01T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.host == "retired-node-07"
    )
```

Flux previews help verify tag/time selection, but OSS 2.x delete predicates have separate limitations. Do not translate arbitrary Flux filter expressions into delete predicates. For instance, conditions on `_value` can be queried in Flux yet cannot be used in an OSS delete predicate.

## 14. Post-Deletion Verification

### 14.1. InfluxDB 1.x

Re-run the query with the same time/tags:

```sql
SELECT *
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z'
LIMIT 10;
```

If no points remain, the query returns empty for that scope. If results still appear, check database/RP, measurement, tag values, timezone, and time conditions; do not repeat `DELETE` with a wider scope until the cause is identified.

### 14.2. InfluxDB 2.x OSS

After CLI/API success, query the same bucket and predicate via Flux or the query API. OSS handles deletes synchronously; once the request completes, deleted points are no longer queryable. Disk usage may still not drop until compaction.

### 14.3. Cloud TSM

Cloud handles deletes asynchronously. HTTP `2xx` indicates the request was accepted/queued. Queries may continue seeing data for a period until the delete queue completes. Monitor status via service mechanisms and verify queries once processing finishes.

## 15. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| InfluxQL `DELETE` fails with field value | `DELETE` does not support fields in `WHERE` | Use time/tag predicates or rebuild a clean dataset |
| `DROP SERIES` deletes more history than expected | `DROP SERIES` does not support time predicates | Use `DELETE` if deleting only a range |
| No data in queries yet disk hasn't shrunk | Tombstones marked; compaction hasn't removed old files | Monitor compaction; don't delete files manually |
| `DELETE` targets wrong data | Wrong database/RP or bucket selected | Verify namespace before executing |
| 2.x API returns `401` | Invalid token or missing bucket permission | Check token and `write-bucket`/`write-buckets` permissions |
| 2.x API returns `400` | Invalid JSON, RFC3339, or predicate | Read response body, fix piece by piece, test small scope |
| 2.x API returns `404` | Wrong org/bucket | Verify resource name or ID |
| Predicate with `OR` fails | OSS 2.x delete predicates don't support `OR` | Send separate `AND` requests |
| Regex predicate fails in 2.x | Delete predicates don't support regex | Enumerate tag values and issue separate requests |
| `!=` predicate fails | OSS 2.x supports equality only | Use predefined set of equalities |
| Using `_field` or `_value` rejected | OSS 2.10 does not support field deletion | Use data rebuild approach |
| Some points remain after 1.x `DELETE` | Tag value, RP, or time range mismatch | Re-preview with `SELECT` and verify exact RP |
| Queries still see data after `204` on Cloud | Delete processed asynchronously | Wait for queue completion and re-check |
| `DROP SERIES` spikes CPU | Index removal and possible compaction trigger | Batch operations over a schedule and monitor load |
| Old data reappears | Upstream keeps re-writing the same data | Stop/fix writers or replay pipelines before deleting |

## 16. Practice Exercises with Solutions

### Exercise 1 — Delete One Day of CPU Data in InfluxDB 1.x

Requirement: delete measurement `cpu` from 00:00 Dec 1 to before 00:00 Dec 2, 2026.

**Solution:**

```sql
DELETE FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

### Exercise 2 — Delete Only One Host

Requirement: delete host `web-01` in measurement `cpu` within the same time range.

**Solution:**

```sql
DELETE FROM "cpu"
WHERE "host" = 'web-01'
  AND time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

### Exercise 3 — Why Not Use DROP SERIES?

Requirement is only to delete `web-01` data for Dec 1.

**Answer:** `DROP SERIES` does not support time predicates and deletes the entire history of matching series. Use `DELETE` with time + tag.

### Exercise 4 — Delete a Measurement in a 2.x Bucket

**Solution:**

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "1970-01-01T00:00:00Z" \
  --stop "2026-12-02T00:00:00Z" \
  --predicate '_measurement="cpu"'
```

### Exercise 5 — What Does Omitting Predicate in the 2.x API Mean?

**Answer:** Deletes all points in the bucket falling within `start`/`stop`. Omitting the predicate does not mean deleting nothing.

### Exercise 6 — Deleting Where `temperature_c > 80` in OSS 2.10

**Answer:** Cannot use a delete predicate because `_value`/fields are unsupported. You must query/export, build a filtered dataset, switch to the new measurement/bucket, and then clean up the old source.

### Exercise 7 — Why Are Queries Empty Yet Disk Usage Still High?

**Answer:** Tombstones cause queries to skip data blocks; compaction has not yet run or finished rewriting TSM files to strip old blocks.

### Exercise 8 — Distinguishing OSS and Cloud TSM

**Answer:** InfluxDB OSS 2.x processes deletes synchronously; Cloud TSM queues deletes asynchronously with eventual consistency. `2xx` on Cloud may confirm only that the request was queued.

### Exercise 9 — Predicate with OR

Requirement to delete `web-01` or `web-02` in OSS 2.x.

**Answer:** Delete predicates do not support `OR`. Send two separate requests, each using an equality predicate, after previewing and confirming the time range.

### Exercise 10 — Choosing Retention vs. DELETE

Requirement: keep all data in a bucket for at most 30 days, continuously auto-cleaning.

**Answer:** Configure 30-day bucket retention. No need to run manual `DELETE` daily. If only one faulty device needs separate cleanup, use a tag/time delete predicate.

## 17. Pre-Delete Checklist

- [ ] Confirmed exact product and version: OSS 1.x, OSS 2.x, or Cloud TSM.
- [ ] Confirmed exact database/RP or organization/bucket.
- [ ] Confirmed exact measurement and tag values.
- [ ] Defined `start`/`stop` in RFC3339 UTC.
- [ ] Accounted for v2 API inclusive `start` and exclusive `stop`.
- [ ] Previewed data using `SELECT` or Flux.
- [ ] Confirmed delete predicates do not use field values in OSS.
- [ ] Understood 2.x predicates support equality and `AND` only; no `OR`/regex/`!=`.
- [ ] Backed up/exported data if hard to recreate.
- [ ] Tested operation on a small scope.
- [ ] Confirmed token/permissions or required admin privileges.
- [ ] Read response and distinguished errors from partial/queued requests.
- [ ] Re-queried to confirm data is no longer queryable.
- [ ] Monitored compaction before evaluating disk space.
- [ ] Stopped or fixed writers if data could be re-ingested.
- [ ] Saved audit log of deletion scope and outcome.

## 18. Version Scope and Key Differences to Remember

| Feature | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB Cloud (TSM) |
|---|---|---|---|
| Primary mechanism | InfluxQL `DELETE` | `influx delete` / `POST /api/v2/delete` | `influx delete` / `POST /api/v2/delete` |
| Namespace | Database + RP | Organization + bucket | Organization + bucket |
| Time range | `WHERE time` | Required `start`/`stop` | Required `start`/`stop` |
| Predicate | Measurement/tag and time | Measurement/tag; equality + `AND` | Additional field capabilities per Cloud docs |
| Delete by field | No | No in OSS 2.10 | `_field` supported |
| Execution | Query engine over TSM | Synchronous in OSS | Asynchronous queue |
| Disk reclamation | Compaction | Compaction | Per storage service pipeline |

InfluxDB OSS 1.8+ adds a v2-compatible delete endpoint, where the `bucket` parameter maps to `database/RP`. InfluxDB 3 Core does not use these TSM `DELETE`/`DROP` commands; never port InfluxQL/2.x CLI examples to 3 Core SQL without verifying the corresponding API.

## 19. Conclusion

In InfluxDB OSS 1.x, use InfluxQL `DELETE` to remove points by measurement, tags, and timestamps. `DELETE` retains series in the index; `DROP SERIES` removes series from the index without supporting time predicates; `DROP MEASUREMENT` and `DROP DATABASE` carry broader deletion scopes. In InfluxDB OSS 2.x, use `influx delete` or `POST /api/v2/delete` with mandatory `start`/`stop` bounds and optional predicates restricting measurement/tags.

OSS 2.10 predicates support only equality and `AND`, not `OR`, regex, `!=`, or field values. After deletion completes, points are no longer queryable, though physical data may persist on disk until compaction. Verify version, namespace, time range, predicates, permissions, and backups; preview before deleting and re-query afterward. When deletion by field value is required, build a separate filtering/rebuilding workflow rather than using unsupported syntax.

## Official InfluxData References

1. InfluxDB OSS 1.x — Manage your database using InfluxQL, `DELETE`, `DROP SERIES`, `DROP MEASUREMENT`, and retention policies: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
2. InfluxDB OSS 1.x — TSM storage engine, delete entries, tombstones, and compaction: https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/
3. InfluxDB OSS 1.x — Delete v2-compatible API, supported on InfluxDB 1.8+: https://docs.influxdata.com/influxdb/v1/api/delete-v2-compatible/
4. InfluxDB OSS 2.x — Delete data, CLI and API: https://docs.influxdata.com/influxdb/v2/write-data/delete-data/
5. InfluxDB OSS 2.x — `influx delete` CLI reference: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/delete/
6. InfluxDB OSS 2.x — Delete API reference, `start`/`stop`, permissions, and responses: https://docs.influxdata.com/influxdb/v2/api/delete/
7. InfluxDB OSS 2.x — Delete predicate syntax, supported operators, and field limitations: https://docs.influxdata.com/influxdb/v2/reference/syntax/delete-predicate/
8. InfluxDB OSS 2.x — FAQ, delete by field, measurement, and verification: https://docs.influxdata.com/influxdb/v2/reference/faq/
9. InfluxDB Cloud (TSM) — Delete predicate syntax and field deletion capability: https://docs.influxdata.com/influxdb/cloud/reference/syntax/delete-predicate/
10. InfluxDB Cloud (TSM) — FAQ, field deletion, and asynchronous delete queue: https://docs.influxdata.com/influxdb/cloud/reference/faq/
