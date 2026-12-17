# Exporting, Importing Historical Data, and Verifying Supported Migration Paths

> **Chapter:** Version Migration. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides selecting historical data migration paths across InfluxDB 1.x, 2.x, and 3.x; exporting data to line protocol, loading into target databases/buckets according to product capabilities; and verifying data, schemas, retention, and queries before cutover. Scope focuses on paths supported by InfluxData documentation, including InfluxDB OSS, Enterprise, and Cloud services.

Migrating is not as simple as swapping a client URL. One version uses databases/retention policies, another uses buckets, and InfluxDB 3 uses databases/tables. Query languages, tasks, access permissions, and schema limits also change. A sound procedure separates three tracks: migrating historical data, migrating application workloads, and migrating operational configurations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish in-place upgrades, backup/restore, export/import, and dual-write migrations.
2. Choose the right migration path by source, target, edition, and InfluxDB version.
3. Export InfluxDB 1.x data using `influx_inspect export` in line protocol format.
4. Use `influxd upgrade` when upgrading in place from InfluxDB 1.x to InfluxDB OSS 2.x.
5. Export InfluxDB OSS 2.x bucket data using `influxd inspect export-lp`.
6. Load line protocol into v2 buckets or v3 databases using the appropriate CLI/API.
7. Migrate Cloud TSM in time batches to stay within quotas and rate limits.
8. Map databases/retention policies, buckets, databases, and measurements/tables.
9. Identify TSM schemas invalid in InfluxDB 3, including colliding tag/field names and column limits.
10. Plan migration of Flux, InfluxQL, continuous queries, tasks, dashboards, alerts, tokens, and Telegraf.
11. Keep timestamp precision, field types, tag sets, and time boundaries consistent.
12. Verify counts, time coverage, aggregates, sample records, and queries post-import.
13. Execute cutover, rollback, and evidence-backed migration sign-off.

## 2. Distinguishing Upgrade, Backup/Restore, and Export/Import

### 2.1. In-Place Upgrade

An in-place upgrade converts the data/configuration layout of an instance to a new version via a tool-supported mechanism. For example, `influxd upgrade` converts InfluxDB 1.x to InfluxDB OSS 2.x, copying databases and retention policies into buckets.

This is a specific instance conversion path, not a universal tool to move arbitrary 1.x/2.x databases onto every InfluxDB 3 product.

### 2.2. Backup/Restore

Backup/restore recovers instances according to product formats and compatibility matrices. Do not treat a 1.x backup file as directly importable into InfluxDB 3, or use a 2.x restore in place of export/import into a different storage engine.

Before using backup/restore, check documentation for the exact source and target versions. When moving across generations or between products with different data models, line protocol export/import or batched query-and-write is typically the documented migration path.

### 2.3. Export/Import

Export/import decouples time-series data into a portable format between systems:

1. Select database/bucket and time range on the source.
2. Export points to line protocol.
3. Verify files, timestamp precision, and schemas.
4. Create target databases/buckets along with write permissions.
5. Load line protocol into the target.
6. Reconcile data and queries.

Line protocol carries each point's measurement, tag set, field set, and timestamp. It does not automatically carry users, tokens, dashboards, alerts, tasks, continuous queries, retention policies, or server configs. Those components must be created/mapped separately.

### 2.4. Dual-Write and Cutover

Dual-write is a temporary phase sending live data to both source and target while history is being loaded. It minimizes ingest downtime, though the two systems can temporarily diverge due to retries, network errors, or validation differences.

Do not begin dual-write before defining duplicate prevention, watermarks, and the authoritative data source. At cutover, you must know exactly when writes to the source stop and when the target has caught up.

## 3. Matrix of Paths by Source and Target

| Source | Target | Common approach | Points to watch |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS/Enterprise | InfluxDB OSS 2.x | In-place `influxd upgrade` or `influx_inspect export` → `influx write` | DBRP mappings, buckets, auth, continuous queries |
| InfluxDB 1.x OSS/Enterprise | InfluxDB 3 Core/Enterprise | `influx_inspect export -lponly` → line protocol write API | v3 schemas, target database, tokens, query language |
| InfluxDB 1.x OSS/Enterprise | InfluxDB Clustered | Export line protocol → create database via `influxctl` → v1/v2 write API | Do not use v2 `influx` CLI with Clustered |
| InfluxDB 1.x OSS/Enterprise | Cloud Serverless / Cloud Dedicated | Export line protocol per DB/RP and batch → write | Cloud schema limits and quotas |
| InfluxDB OSS 2.x | InfluxDB OSS 2.x or Cloud TSM | `influxd inspect export-lp` → `influx write` | Bucket ID, engine path, compression, and rate limit |
| InfluxDB OSS 2.x | InfluxDB 3 Core/Enterprise/Clustered/Cloud Serverless | Export bucket as line protocol → write API/CLI supported by target | Convert Flux to SQL/InfluxQL; check quotas if Cloud |
| InfluxDB Cloud (TSM) | Cloud Serverless | Flux task reading/writing in time batches | Rate limits, query timeouts, batch metadata |
| InfluxDB Cloud (TSM) | Cloud Dedicated | Flux task or batched query-and-write | Quotas, schemas, read/write permissions |
| InfluxDB 3 | InfluxDB 1.x/2.x | No default downgrade path equivalent to upgrade; design export via supported API/format | Query/export capabilities depend on edition and API |

This matrix is a directional guide, not a substitute for verifying exact releases. InfluxDB 1 and InfluxDB OSS 2 can continue to be used if workloads fit; do not migrate solely because a newer generation exists. Evaluate benefits like SQL, object storage, or cardinality before deciding ([which InfluxDB 3](https://docs.influxdata.com/influxdb3/which-influxdb-3/)).

## 4. Preparing Inventory and Pre-Migration Conditions

### 4.1. Identify the Exact Product

Record:
- Full InfluxDB version, e.g., 1.8.x, 2.10.x, or 3.x.
- OSS, Enterprise, Cloud TSM, Cloud Serverless, Cloud Dedicated, or Clustered.
- Storage engine and engine upgrade status if running InfluxDB 3 Enterprise.
- Operating system, CPU architecture, data directory, WAL directory, and engine path.
- Endpoints, TLS, auth schemes, and CLI tools in use.

The label "InfluxDB Cloud" alone is insufficient to identify the engine. Cloud TSM and Cloud Serverless are different products; export/import procedures and query languages differ.

### 4.2. Data Inventory

For each database/bucket:
- Database, retention policy, or bucket name.
- Retention duration, shard group duration, and actual data time span.
- Measurements/tables, tag keys, field keys, and field types.
- Estimated series count/cardinality.
- Earliest/latest timestamps.
- Point counts per day/hour or per critical measurement.
- Raw data, aggregated data, and system data to retain.

In InfluxDB 1.x, a database can contain multiple retention policies. Each database/retention policy pair is a distinct data scope when mapping to v2 buckets or v3 databases.

### 4.3. Workload and Operational Configuration Inventory

List non-data components:
- Client libraries and driver versions.
- Telegraf inputs/outputs, processors, aggregators, and timestamp precision configs.
- InfluxQL queries, Flux queries, dashboards, and datasources.
- Continuous queries (CQs), InfluxDB 2.x tasks, Kapacitor TICKscripts, and alert handlers.
- Tokens, users, authorizations, organizations, and bucket permissions.
- Retention, downsampling, backups, restores, monitoring, and alert endpoints.
- Scheduled jobs, scripts, reports, and data-reading services.

Do not assume these transfer inside line protocol files. Create separate conversion checklists for each component.

### 4.4. Checking Resources and Throughput

Estimate:
- Compressed and uncompressed export size.
- Source read time and target write time.
- Network throughput and write/query limits.
- Temporary disk space for export files.
- Catch-up time for data arriving during migration.
- Quotas, request rates, and batch sizes if targeting Cloud.

With Cloud, smaller batches may be slower yet carry less risk of timeouts/rate limits. With self-hosted targets, overly large batches can spike memory, write latency, or compaction pressure.

## 5. Mapping Data Models Across Generations

### 5.1. InfluxDB 1.x to 2.x

| InfluxDB 1.x | InfluxDB 2.x | Meaning |
| --- | --- | --- |
| Database + retention policy | Bucket | One DBRP usually maps to one bucket |
| Measurement | Measurement | Measurement name is preserved |
| Tag | Tag | Tag keys/values preserved |
| Field | Field | Field keys/values/types preserved if data is valid |
| Timestamp | Timestamp | Point instant preserved |
| Database/retention query convention | DBRP mapping | Allows v1 clients to keep using DB/RP names |

A database with three retention policies may need three buckets and three DBRP mappings. Do not merge retention policies that have different retentions or storage purposes without an explicit decision.

### 5.2. InfluxDB 1.x/2.x to InfluxDB 3

InfluxDB 3 uses databases, tables, and columns:
- Database is the data container, close to a bucket in v2.
- Table corresponds to a measurement.
- Time, tags, and fields become columns in the table.
- Tags remain series-classifying dimensions; fields are measured values.
- Retention is configured per database/product rather than multiple retention policies inside one database as in v1.

In InfluxDB Clustered, databases can be named `db-name/rp-name` to preserve DBRP conventions for InfluxQL compatibility. Clustered docs instruct creating one database per v1 database/retention policy pair. In Serverless, corresponding bucket names can preserve logical mappings, provided you select a retention period supported by the service plan.

### 5.3. Do Not Lose Retention When Transferring Line Protocol Alone

Line protocol does not carry retention policies. Upon import, data lands in the target database/bucket and inherits the target's retention. If v1 had:
- `autogen` retained indefinitely.
- `last_30d` retained 30 days.
- `archive_1y` retained one year.

then corresponding targets must be created and configured with matching retentions before loading data. Writing everything into an infinite bucket alters your storage policy even if initial counts match.

## 6. Checking Schemas Before Migrating to InfluxDB 3

### 6.1. Tags and Fields Cannot Share Names

TSM can allow a measurement to have a tag key and field key with the same name. InfluxDB 3 does not support identical column names between tags and fields in the same table.

Example source line protocol:

~~~text
home,room=Kitchen,temp=F co=0i,hum=56.6,temp=71.0 1672531200000000000
~~~

Here `temp` is both a tag and a field. Rename one of them, e.g.:

~~~text
home,room=Kitchen,tempScale=F co=0i,hum=56.6,temp=71.0 1672531200000000000
~~~

You can fix source data before exporting, transform the line protocol file in a controlled way, or use Flux `rename()` during query-and-write from Cloud TSM. Pick one consistent rule and update dashboards/queries/clients depending on the legacy tag.

### 6.2. Column Limits by Product

InfluxDB 3 products have differing schema limits:
- Cloud Serverless: migration docs specify a default maximum of 200 columns per measurement.
- Clustered and Cloud Dedicated: migration docs specify a default maximum of 250 columns per measurement.
- Core/Enterprise: check limits for your specific release and database configuration; do not assume Serverless or Clustered limits apply verbatim.

Total column count includes time, tags, and fields. If exceeded, split field groups into meaningful measurements/tables. Do not simply raise limits to keep legacy schemas if doing so hurts query efficiency.

### 6.3. Checking Field Types

A field key must have a consistent data type across the schema. For example, `temperature` being float at times and string `"unknown"` at others will fail or require normalization. Before migrating:
- Find type conflicts across shards or producers.
- Standardize integers, floats, booleans, and strings.
- Retain the integer `i` suffix where line protocol must represent integers.
- Inspect escaping in measurement, tag, field, and string values.
- Do not convert numeric measurements into strings merely to bypass import type errors.

### 6.4. Checking Tag Cardinality and Naming

Although InfluxDB 3 handles cardinality differently from TSM, schemas still require consistency. Avoid arbitrarily changing tag keys across sites. If renaming is unavoidable, update filters and queries post-migration. Do not convert a continuous measured field into a tag just to make querying convenient; that alters semantics and schema.

## 7. Line Protocol Format and Timestamp Precision

### 7.1. Point Structure

Line protocol format:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Example:

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=0.98 1735689600000000000
~~~

Line protocol carries:
- Measurement.
- Tag set.
- Field set.
- Timestamp (if provided).

Each line is one logical point. During export/import, keep these components intact unless schema transformation is planned.

### 7.2. Timestamp Precision Must Match

Write APIs can accept timestamps in `ns`, `us`, `ms`, or `s`. If a file contains nanoseconds yet the API is called with `precision=s`, timestamps will be misinterpreted by orders of magnitude. Results may land far in the future or be rejected.

Rules:
1. Determine the timestamp precision inside the export file.
2. Specify precision explicitly on the import command/API.
3. Use UTC/RFC3339 for start/end parameters.
4. Inspect first/last timestamps post-import.
5. Do not multiply/divide timestamps without knowing the original precision.

In line protocol examples from `influx_inspect export`, timestamps are exported in nanosecond format. With InfluxDB 3's compatible `/api/v2/write`, pass `precision=ns` when files contain nanoseconds.

### 7.3. Time Ranges and Batch Boundaries

When slicing history into batches, define explicit boundaries, for example:

- Batch A: from 00:00 Day 1 up to (before) 00:00 Day 2.
- Batch B: from 00:00 Day 2 up to (before) 00:00 Day 3.

If an export tool uses `-end` rather than `-stop`, check the running version's semantics and compare counts at boundary timestamps. Never allow a point to be skipped or double-loaded because two batches interpret boundaries differently.

Re-writing the same `measurement + tag set + timestamp` can merge/overwrite fields rather than creating a new point. This does not guarantee safe migration: data can be overwritten if two batches carry differing field values. Use watermarks, manifests, and per-batch reconciliation.

## 8. InfluxDB 1.x to InfluxDB OSS 2.x

There are two primary paths: in-place upgrade and manual export/import.

### 8.1. Path A — In-Place `influxd upgrade`

`influxd upgrade` converts an InfluxDB 1.x instance to InfluxDB OSS 2.x by copying databases and retention policies into buckets. Always back up first, check target disk space, and follow the exact release guide.

Example:

~~~bash
influxd upgrade \
  --v1-dir /var/lib/influxdb \
  --engine-path /var/lib/influxdbv2/engine \
  --bolt-path /var/lib/influxdbv2/influxd.bolt \
  --org platform \
  --username admin \
  --password "$ADMIN_PASSWORD" \
  --token "$OPERATOR_TOKEN"
~~~

`--v1-dir` points to the source directory holding `meta`, `data`, `wal`. `--engine-path` and `--bolt-path` specify v2 data and metadata paths. Do not use `--overwrite-existing-v2` without understanding how existing target data will be replaced.

Post-upgrade:
- Verify created buckets.
- Verify DBRP mappings if v1 clients continue querying via DB/RP.
- Verify tokens and authorizations.
- Review 1.x configurations lacking direct equivalents in v2.
- Migrate continuous queries to tasks per documentation.
- Re-run InfluxQL/Flux queries and dashboards.

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. If you retain plaintext tokens from legacy setups, securely store required tokens before starting the new version; hashed tokens on disk cannot be recovered back into plaintext. After upgrading, inspect authorizations and create new tokens if needed.

### 8.2. Configuring DBRP Mappings

A DBRP mapping ties a v1 database/retention policy pair to a v2 bucket. Example:

~~~bash
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id "$BUCKET_ID" \
  --default

influx v1 dbrp list
~~~

If a database has multiple retention policies, create mappings for each pair and mark `--default` only on the appropriate default retention policy. Buckets can be named following `db-name/rp-name` for clarity.

### 8.3. Path B — Manual Export/Import

Export each DBRP separately for clean mapping:

~~~bash
influx_inspect export \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp \
  -lponly
~~~

Create the corresponding bucket in v2, then import:

~~~bash
influx write \
  --bucket telemetry/autogen \
  --file telemetry_autogen.lp
~~~

Repeat for each DBRP. For large datasets, export by time range using RFC3339 `-start` and `-end` flags, or split files by database/retention. When using gzip, verify the CLI supports the compression format and pass the matching option during import.

`-lponly` omits DDL and DML context from the file; hence target databases/buckets, retentions, and DBRPs must be created separately before writing.

### 8.4. When to Choose Which Path?

| Situation | Choice |
| --- | --- |
| Moving one v1 OSS instance to v2 OSS in the same environment | `influxd upgrade` if compatible |
| Need to rename, filter, or split data before loading | Line protocol export/import |
| Moving individual DBRPs to different buckets | Manual export/import |
| Moving to Cloud or a different server | Export/import per service docs |
| Need independent rollback and parallel validation | Export/import to new target, leaving source untouched |

## 9. InfluxDB OSS 2.x to InfluxDB OSS 2.x or Cloud TSM

### 9.1. Exporting a Bucket with `influxd inspect export-lp`

On the v2 OSS server, retrieve the bucket ID:

~~~bash
influx bucket list --active-config oss
~~~

Export the bucket to line protocol:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --compress \
  --output-path telemetry.lp.gzip
~~~

You can add `--start` and `--end` to export specific time ranges. `--engine-path` must point to the instance's actual engine path. This export command reads data from the engine; it does not export users, tokens, tasks, dashboards, or server configs.

### 9.2. Importing to Target Bucket

~~~bash
influx write \
  --active-config target \
  --bucket telemetry \
  --file telemetry.lp.gzip \
  --compression gzip
~~~

For Cloud TSM, watch write rate limits and batch sizes. You can add `--rate-limit`:

~~~bash
influx write \
  --active-config target \
  --bucket telemetry \
  --file telemetry.lp.gzip \
  --compression gzip \
  --rate-limit "5MB/5min"
~~~

Rate limits should fit your plan/quota and concurrent live write traffic. Compression reduces network bandwidth, yet some Data In quotas meter uncompressed line protocol payloads; do not assume compressed file size equals actual quota usage.

### 9.3. Exporting via Stdout and Importing via Stdin

If temp storage or workflows allow, you can pipe export directly to import:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --compress \
  --output-path - |
influx write \
  --active-config target \
  --bucket telemetry \
  --compression gzip \
  --rate-limit "5MB/5min"
~~~

Use piping only after confirming both CLIs and compression settings are compatible. For large migrations, intermediate files with checksums and manifests are far easier to retry, audit, and re-run.

## 10. InfluxDB 1.x to InfluxDB 3 Core/Enterprise/Clustered

### 10.1. Exporting from the 1.x Source

Use `influx_inspect export` and select each DB/RP:

~~~bash
influx_inspect export \
  -lponly \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp
~~~

If data/WAL directories are non-default, pass `-datadir` and `-waldir`. For large files, add `-compress`. You can restrict bounds in RFC3339 using `-start` and `-end` to chunk history.

### 10.2. Creating Databases and Tokens on Target

For InfluxDB 3 Core/Enterprise, create the database and a token with write permissions before importing. The target database holds tables/measurements. For InfluxDB Clustered, use `influxctl database create` and `influxctl token create`; Clustered docs do not officially support using the v2 `influx` CLI to administer clusters.

Example creating database/token on Clustered:

~~~bash
influxctl database create --retention-period 365d telemetry/autogen

influxctl token create \
  --write-database telemetry/autogen \
  "Migration writer"
~~~

The retention period on the target is a separate decision; line protocol does not carry source retention policies.

### 10.3. Loading Line Protocol via v2-Compatible API

On InfluxDB 3 Core/Enterprise, the `/api/v2/write` endpoint accepts line protocol through the compatibility API. Example:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=telemetry&precision=ns" \
  --header "Authorization: Bearer $DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @telemetry_autogen.lp
~~~

`bucket` in the compatibility endpoint maps to the database name in InfluxDB 3. On Clustered, replace host/port with the cluster endpoint and use a token created by `influxctl`. You can use `/write?db=...` if keeping v1-compatible clients. For new workloads, prefer the native v3 write API; during migration, pick the compatibility endpoint matching your tooling.

InfluxDB 3 compatibility endpoints have specific behavior: `/api/v2/write` and `/write` are all-or-nothing per batch; if one line is invalid, the entire batch may be rejected. Split into batches, inspect errors, and fix schemas before retrying.

### 10.4. InfluxDB 3 Schema Limits

Before exporting, resolve:
- Tag keys and field keys sharing the same name within a measurement.
- Measurements exceeding the target product's column limit.
- Field type conflicts.
- Measurement/table and tag names violating naming policies.
- Queries depending on renamed tags.

Current migration documentation lists 200 columns for Cloud Serverless and 250 default columns for Clustered/Cloud Dedicated. For Core/Enterprise, verify your actual release/configuration. Do not apply one Cloud service's limits across every edition.

## 11. InfluxDB OSS 2.x to InfluxDB 3

### 11.1. Self-Hosted OSS v2 to Core/Enterprise

Use `influxd inspect export-lp` to export by bucket ID and engine path:

~~~bash
influxd inspect export-lp \
  --bucket-id "$BUCKET_ID" \
  --engine-path /var/lib/influxdbv2/engine \
  --start 2025-01-01T00:00:00Z \
  --end 2025-02-01T00:00:00Z \
  --compress \
  --output-path telemetry_jan.lp.gzip
~~~

Then import into the v3 database using `/api/v2/write` or `/api/v3/write_lp` depending on target and client. With the v2 compatibility API, set `precision=ns` when files contain nanoseconds. Slice history into time windows and keep a manifest to retry individual slices.

### 11.2. Cloud TSM to Cloud Serverless

Cloud TSM is a TSM source; Cloud Serverless is a v3 target. Documentation recommends querying the source with Flux in time batches and writing to the target bucket. A migration task can:
1. Read the next batch range from metadata.
2. Query the source bucket over that range.
3. Write results to the destination bucket.
4. Record metadata for the completed batch.
5. Repeat until `migration.stop`.

Illustrative single-batch snippet:

~~~flux
from(bucket: "legacy_telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> to(
        host: "https://cloud2.influxdata.com",
        org: "target-org",
        bucket: "telemetry",
        token: secrets.get(key: "INFLUXDB_SERVERLESS_TOKEN"),
    )
~~~

This illustrates a single batch. Production migrations require tasks tracking metadata/progress so the next batch starts cleanly from the watermark, handles empty batches, and supports retries. Do not re-run the same batch with changed source data without defining overwrite policies.

Cloud TSM documentation recommends a 5-minute task interval because quotas/rate limits reset on a 5-minute cycle. Batch intervals must be sized by data density and response size; overly large batches can hit quotas or query timeouts. Protect target tokens using the source secret store rather than embedding raw tokens inside Flux scripts.

### 11.3. Cloud TSM to Cloud Dedicated

Cloud Dedicated also uses the v3 storage engine, though it is a distinct target product from Serverless. Migration docs describe querying the TSM source in time batches and writing to the Dedicated database. Verify Dedicated schema limits, quotas/rate limits, region, auth, and retention before running.

Do not copy a task configured for Serverless directly to Dedicated without updating destination URL, organization/database, token, and schema policy. Cloud Dedicated does not support Flux as an application query language; Flux tasks on the TSM source serve strictly as a data extraction/push tool during migration.

### 11.4. API Compatibility Does Not Replace Data Migration

InfluxDB 3 offers:
- `/write`: v1-compatible write endpoint.
- `/api/v2/write`: v2-compatible write endpoint.
- `/query`: v1-compatible InfluxQL query API.

These endpoints let legacy client libraries and apps continue sending/reading data via compatible APIs. They do not automatically copy history, users, tokens, buckets, dashboards, or tasks from old instances. Migrating historical data still requires export/import or batched query-and-write.

## 12. Migrating Queries, Tasks, and Operational Components

### 12.1. InfluxQL

InfluxDB 1.x and 2.x can use InfluxQL. InfluxDB 3 continues supporting InfluxQL through the compatibility API, though you must check specific functions, retention policy syntax, and DBRP mappings.

Do not assume complex InfluxQL queries behave identically across engines. Run a regression suite against the target and compare outputs.

### 12.2. Flux

InfluxDB OSS 2.x uses Flux for queries, tasks, and certain alerting workflows. Flux is currently in maintenance mode; InfluxDB 3 does not officially support Flux across v3 products. Some Flux queries might execute in limited compatibility contexts, but they should not be considered supported or optimized.

If the target is v3:
- Convert dashboard queries to SQL or InfluxQL.
- Rewrite Flux tasks as SQL queries, scheduled jobs, or Processing Engine workflows supported by your edition.
- Rewrite alert/check, notification, and downsampling logic.
- Check aggregates, window boundaries, null handling, and timezones.

### 12.3. Continuous Queries and Downsampling

In v1, continuous queries (CQs) can generate downsampled data per retention policy. Moving to v2, convert CQs to tasks per docs. Moving to v3, redesign using processing/scheduling mechanisms supported by the target.

Do not copy only raw data and forget existing aggregated data. If downstream dashboards read downsampled measurements, migrate that data or recompute from raw data and verify results.

### 12.4. Telegraf, Clients, and Dashboards

- Update URL/port, token, bucket/database, and output plugins for the target.
- Check timestamp precision and gzip settings.
- Recreate datasources and dashboards.
- Update task schedules, alert routes, and notification endpoints.
- Grant least-privilege permissions to service accounts.
- Confirm apps no longer write to the source after cutover.

Compatibility APIs cut down write/query code changes, but do not guarantee every dashboard, Flux function, auth flow, or control-plane resource is compatible.

## 13. Low-Downtime Migration Strategies

### 13.1. Full Load and Delta Load

A common workflow:

1. Pick watermark `T0`.
2. Export/import all history up to `T0`.
3. During import, keep source receiving writes or dual-write to target.
4. Load the delta after `T0`.
5. Reconcile counts/time ranges and queries.
6. Stop writes to source at `T1`.
7. Load final delta up to `T1`.
8. Cut over applications to target.
9. Keep source read-only during the rollback window.

If dual-write is not feasible, schedule a maintenance window, stop producers, complete export/import, verify, and then resume producers on the target.

### 13.2. Idempotency and Duplicates

When retrying batches:
- Keep timestamp, measurement, and tag set identical.
- Keep field values identical when rewriting existing points.
- Maintain a manifest by file/time range and import status.
- Never let two jobs write the same series key/timestamp with different data.
- If corrections/upserts exist, establish which source is authoritative and replay order.

A re-run import batch may not inflate point counts, yet can still overwrite corrected values on the target. Idempotency on point key does not guarantee idempotency of business state.

### 13.3. Rollback

Keep the legacy source until:
- Target passes smoke tests and real traffic.
- Critical dashboards, alerts, and applications are running.
- Post-cutover data is queryable.
- Target has its own verified backup.

If rollback is required, define how data created while the target was active will be returned to the source. Never flip traffic back to source while abandoning writes that exist only on target.

## 14. Verifying Data Post-Import

### 14.1. Compare Identical Scopes

Reconcile by:
- Measurement/table.
- Representative and critical fields.
- Tag filters.
- UTC start/end.
- Source watermark and target watermark.

Do not compare live source totals against a target exported at an older cutoff.

### 14.2. Verify Counts and Time Coverage

- Count field values per measurement.
- Choose a representative field always present on every point if estimating point count in TSM.
- Count per hour/day and per critical tag.
- Compare earliest/latest timestamps.
- Check for interior gaps, not just first/last timestamps.

In InfluxDB 3 SQL, `COUNT(*)` counts table rows; in TSM, `COUNT(field)` counts field values. Do not compare two different metrics and conclude data was lost.

### 14.3. Compare Aggregates and Samples

Run:
- `MIN`, `MAX`, `MEAN`, `SUM` where fields permit.
- Queries per site/sensor/host.
- Sample records at start, middle, and end.
- Actual dashboard/API queries.
- Queries using real service account tokens.

If counts match yet aggregates differ, check type conversions, duplicate points, tag mappings, and overwrites.

### 14.4. Verify Target Metadata

- Target bucket/database and retention are accurate.
- Measurement/table and column schemas are complete.
- Tokens have accurate read/write permissions.
- DBRP mappings are accurate if v1 clients remain.
- Telegraf outputs and client URLs are updated.
- Tasks, dashboards, alerts, and scheduled jobs are recreated.

## 15. Hands-On Example: Migrating InfluxDB 1.x to InfluxDB 2.x

### 15.1. Source and Goal

Source:
- InfluxDB OSS 1.8.
- Database `factory`.
- Retention policies `autogen` and `archive_1y`.
- Measurements `temperature`, `pressure`.
- Existing clients use InfluxQL.

Target:
- InfluxDB OSS 2.10.
- Create buckets `factory/autogen` and `factory/archive_1y`.
- Preserve v1 client querying via DBRP mappings.

### 15.2. Export Each DBRP

~~~bash
influx_inspect export \
  -lponly \
  -database factory \
  -retention autogen \
  -out factory_autogen.lp

influx_inspect export \
  -lponly \
  -database factory \
  -retention archive_1y \
  -out factory_archive_1y.lp
~~~

Record checksums, sizes, and line counts of each file. Keep original export files immutable for retries.

### 15.3. Create Buckets and Import

~~~bash
influx bucket create --name factory/autogen
influx bucket create --name factory/archive_1y

influx write \
  --bucket factory/autogen \
  --file factory_autogen.lp

influx write \
  --bucket factory/archive_1y \
  --file factory_archive_1y.lp
~~~

After creating buckets, retrieve bucket IDs and create DBRP mappings for v1 clients:

~~~bash
influx v1 dbrp create \
  --db factory \
  --rp autogen \
  --bucket-id "$AUTOGEN_BUCKET_ID" \
  --default

influx v1 dbrp create \
  --db factory \
  --rp archive_1y \
  --bucket-id "$ARCHIVE_BUCKET_ID"
~~~

### 15.4. Verification and Cutover

- Query each bucket with Flux.
- Run InfluxQL queries through DBRP mappings.
- Compare counts and timestamps per measurement.
- Test dashboards and alerts.
- Cut over Telegraf/clients to v2 endpoints.
- Keep the 1.8 instance read-only during the rollback window.

If targeting InfluxDB 3 instead of v2, do not use `influx bucket create` or v2 DBRP mappings as in this example. Create v3 databases/tokens and use compatibility or native v3 write APIs per target guidelines.

## 16. Common Errors and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Import returns type conflict | A field has multiple types in source | Standardize types before export or split measurements |
| Data lands in wrong year | Timestamp precision mismatch | Verify `ns`/`us`/`ms`/`s` and set precision explicitly |
| Import succeeds but old queries return empty | Wrong bucket/database or DBRP mapping | Check mappings and target queries |
| Missing measurements | Exported only one DB/RP or one bucket | Compare against inventory and export missing scopes |
| Data outside expected retention vanishes | Target retention shorter than source | Adjust retention before import or store in separate database |
| Cloud import hits 429/too many requests | Large batches or rate limits | Shrink batch interval, apply rate limit, and retry with backoff |
| Cloud task times out | Batch query too long or data too dense | Reduce time range per batch; check query timeouts |
| v3 rejects an LP batch | One bad schema line fails all-or-nothing batch | Split batches, inspect offending line, fix schema, retry |
| v3 reports duplicate tag/field name | Colliding column names in TSM source | Rename tag or field prior to import |
| v3 rejects measurement with too many columns | Exceeds target product limit | Split field groups into multiple measurements |
| Flux queries/tasks fail on v3 | Flux is not officially supported | Rewrite in SQL/InfluxQL and target-supported workflows |
| Counts match yet values differ | Overwrites, retries, or type casts | Compare sample points, field types, and write order |
| 2.x tokens fail post-upgrade | Token hashing or auth mapping | Save needed plaintext tokens before upgrade; issue new tokens/authorizations |
| Export file overwritten by subsequent run | Multiple exports share the same output path | Use separate files per DB/RP/time window |
| Clustered administration fails with v2 CLI | Wrong admin tool used | Use `influxctl` and Clustered-supported APIs |

## 17. Pre-, During-, and Post-Migration Checklist

### Pre-Migration

- [ ] Confirmed source/target product, edition, version, and storage engine.
- [ ] Selected in-place upgrade or export/import.
- [ ] Prepared source backup and rollback plan.
- [ ] Inventoried databases/buckets, retentions, measurements, tags, fields, and time ranges.
- [ ] Checked schema conflicts and target column limits.
- [ ] Confirmed timestamp precision and UTC boundaries.
- [ ] Built DB/RP → bucket/database mapping.
- [ ] Inventoried CQs, Flux tasks, Kapacitor, dashboards, alerts, tokens, and clients.
- [ ] Estimated export size, batch sizes, network, and quotas.
- [ ] Created target databases/buckets, retentions, and tokens.

### During Migration

- [ ] Exported in small scopes with manifests.
- [ ] Recorded checksums, sizes, and status of each file/batch.
- [ ] Imported to the exact target buckets/databases.
- [ ] Applied rate limits and retry/backoff where needed.
- [ ] Monitored write errors, rejected lines, quotas, and backlogs.
- [ ] Maintained watermarks and prevented uncontrolled overlap.
- [ ] Documented all schema transformations applied.

### Post-Migration

- [ ] Counts and time coverage match at cutoff.
- [ ] Aggregates and sample records validated.
- [ ] Application queries and dashboards operational.
- [ ] Retention, tasks, alerts, and auth reconfigured.
- [ ] Telegraf/clients writing to right targets.
- [ ] Cut over and monitored live errors.
- [ ] Obtained sign-off report and owner approval.
- [ ] Retained legacy source for the approved rollback window.

## 18. Self-Check Exercises

### Exercise 1 — Backup or Export?

Why is backup/restore not always the right way to migrate data between v1, v2, and v3?

**Answer:** Backup/restore depends on product formats and compatibility matrices. Line protocol export/import transfers point data across generations; metadata and configs must still be handled separately.

### Exercise 2 — DBRP

How many buckets does a v1 database with three retention policies need if preserving identical data scopes in v2?

**Answer:** Typically three buckets, one bucket per database/retention policy pair.

### Exercise 3 — `influxd upgrade`

What does `influxd upgrade` do when moving from v1 to v2?

**Answer:** Copies v1 databases and retention policies into v2 buckets while generating v2 configuration according to compatibility options.

### Exercise 4 — `-lponly`

Why pass `-lponly` when exporting v1 data to import into another system?

**Answer:** So the file contains only line protocol without InfluxQL DDL/DML context. Target databases, retentions, and configurations are created separately.

### Exercise 5 — v2 Export

Which tool exports an InfluxDB OSS 2.x bucket to line protocol?

**Answer:** `influxd inspect export-lp`, using bucket ID and engine path.

### Exercise 6 — Cloud Batches

Why should Cloud TSM to Serverless query/write in time batches?

**Answer:** Entire datasets can exceed quotas or rate limits. Time batching allows controlling payload size, retries, and progress.

### Exercise 7 — v3 Schemas

What two schema conditions must be checked before moving TSM to v3?

**Answer:** No colliding tag and field names; column count per measurement does not exceed the target product's limit.

### Exercise 8 — Flux

Can existing Flux tasks be expected to run automatically on every InfluxDB 3 product?

**Answer:** No. Flux is not officially supported on v3 products; queries/tasks must be migrated to SQL, InfluxQL, or target-supported workflows.

### Exercise 9 — Timestamps

An export file contains nanosecond timestamps yet the import API sets `precision=s`. What is the risk?

**Answer:** Timestamps are misinterpreted as seconds, causing massive time shifts.

### Exercise 10 — Import Retries

Why can re-running a line protocol file overwrite existing values?

**Answer:** Points with the same measurement, tag set, and timestamp can merge/overwrite field values. Retries are safe only if payloads do not alter authoritative values.

### Exercise 11 — Cutover

Why is a final delta load needed before switching applications?

**Answer:** To transfer writes occurring after the initial watermark, preventing the target from missing the latest data.

### Exercise 12 — Rollback

Once applications have written to the target, what must be done before rolling back to the source?

**Answer:** Identify and transfer/reconcile target-only writes; otherwise rollback loses post-cutover data.

## 19. Key Takeaways

- In-place upgrade, backup/restore, and export/import are distinct operations.
- InfluxDB 1.x can upgrade in-place to OSS 2.x using `influxd upgrade`; manual migration uses `influx_inspect export -lponly` and `influx write`.
- Each v1 database/retention policy pair typically needs a separate bucket in v2 to preserve retention scope.
- InfluxDB OSS 2.x exports buckets with `influxd inspect export-lp`; Cloud TSM generally requires batched query-and-write.
- Line protocol preserves point data; it does not automatically migrate tokens, dashboards, tasks, CQs, or retention metadata.
- InfluxDB 3 supports v1/v2 compatibility write APIs, though those APIs do not migrate history automatically.
- Check for duplicate tag/field names, column limits, and field types before writing to v3.
- Cloud Serverless has a 200-column limit; Clustered/Cloud Dedicated have a 250-column default limit per current migration documentation.
- Flux is not officially supported on InfluxDB 3; plan conversion of queries/tasks to SQL or InfluxQL.
- Always track timestamp precision, UTC windows, watermarks, manifests, and checksums.
- Cut over only after data, queries, auth, dashboards, tasks, and apps are verified; retain the source for the approved rollback window.

## Official References

1. [InfluxDB OSS v1 — Influx Inspect and influx_inspect export](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/)
2. [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/)
3. [InfluxDB OSS v2 — influxd upgrade command reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/upgrade/)
4. [InfluxDB OSS v2 — Migrate data and export/import buckets](https://docs.influxdata.com/influxdb/v2/migrate-data/)
5. [InfluxDB Cloud TSM — Upgrade from InfluxDB OSS 2.x to Cloud](https://docs.influxdata.com/influxdb/cloud/upgrade/v2-to-cloud/)
6. [InfluxDB 3 Core — Migrate from InfluxDB v1 or v2 and compatibility APIs](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/)
7. [InfluxDB 3 Core — Compatibility APIs and client libraries for line protocol writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
8. [InfluxDB 3 Clustered — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/clustered/guides/migrate-data/migrate-1x-to-clustered/)
9. [InfluxDB Cloud Serverless — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/migrate-1x-to-serverless/)
10. [InfluxDB Cloud Serverless — Migrate data from TSM](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/migrate-tsm-to-serverless/)
11. [InfluxDB Cloud Serverless — Migration overview and schema restrictions](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/migrate-data/)
12. [InfluxDB Cloud Dedicated — Migrate data from Cloud TSM](https://docs.influxdata.com/influxdb3/cloud-dedicated/guides/migrate-data/migrate-tsm-to-cloud-dedicated/)
13. [InfluxDB 3 — Which InfluxDB 3 product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/)
14. [InfluxDB 3 Core — Write API and timestamp precision](https://docs.influxdata.com/influxdb3/core/write-data/)

*Commands and limits correspond to their respective product/version documentation. `influxd upgrade` is the v1→v2 conversion path; do not use it as a v1/v2→v3 upgrade command. Migrating between TSM and v3 uses export/import or batched query-and-write. Cloud Serverless schema limits (200 columns) differ from Clustered/Cloud Dedicated (250 default columns); verify documentation for your exact edition/release. Article pending STEP 6 NEW technical Content QA review.*
