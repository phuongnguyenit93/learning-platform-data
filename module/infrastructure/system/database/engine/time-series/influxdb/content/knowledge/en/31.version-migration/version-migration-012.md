# Rollback Conditions and Handling Post-Cutover Data During Transition

Rolling back an InfluxDB upgrade means returning writes, queries, and operations to a known consistent state. Simply pointing client URLs back to the legacy server completes only the routing portion. If data was written into InfluxDB 2.x after cutover, the legacy InfluxDB 1.x instance will not automatically contain those points. Unless new writes are captured and replayed, rolling back can lose metrics, sensor readings, or events generated during the transition window.

This lesson focuses on migrating InfluxDB 1.x to InfluxDB OSS 2.10, a release with automated and manual upgrade workflows covered by InfluxData documentation. The principles of checkpoints, watermarks, event journals, and reconciliation also apply to other time-series upgrades, though commands and recovery capabilities must always be verified for the exact target version.

## 1. Distinguishing Rollback, Restore, and Downgrade

These three concepts address three different problems:

| Concept | Goal | Example in InfluxDB |
|---|---|---|
| Rollback | Return service to the version and operational config active prior to cutover | Switch clients and collectors from 2.10 back to 1.x, then sync newly generated data points |
| Restore | Recover data or metadata from a backup | Restore a pre-upgrade copy of the 1.x data directory or run `influx restore` for a 2.x system |
| Downgrade | Lower software or schema version via a supported procedure | `influxd downgrade` from InfluxDB 2.10 back to an earlier 2.x release |

There is no general downgrade command to turn an InfluxDB 2.x data store back into an InfluxDB 1.x store. InfluxDB OSS 2.x documentation describes `influxd downgrade` as lowering the metadata schema between 2.x versions. InfluxDB does not guarantee a metadata store upgraded by a newer release can be opened by an older binary without running the proper downgrade procedure. Therefore, never start a 1.x binary against a data directory upgraded to 2.x layout, and never treat `influxd downgrade` as a path back to 1.x.

In an automated 1.x to 2.10 upgrade, `influxd upgrade` performs an in-place conversion: reading 1.x config, migrating metadata and storage paths, writing data and WAL into buckets, creating DBRP mappings, and migrating eligible user records. Upon startup, 2.10 also rebuilds the TSI index. This changes storage and metadata layouts, not merely binaries. Upgrade instructions require stopping InfluxDB 1.x and copying the data directory prior to running the upgrade command.

In a manual upgrade, data is typically exported from 1.x as line protocol per database/retention policy (DBRP) pair, then written into corresponding buckets in 2.10. This lets you keep the 1.x server as a comparison source or standby during testing, provided write paths and cutoff timestamps are tightly controlled.

## 2. States to Distinguish During Transition

Clearly identify which system is the authoritative data source at each stage:

| Stage | Authoritative source | Where are new writes going? | Can you revert to 1.x by changing endpoints alone? |
|---|---|---|---|
| Pre-migration | InfluxDB 1.x | 1.x | Yes, because 1.x remains the live system |
| Copying data, pre-cutover | InfluxDB 1.x | 1.x; 2.x only receives migration copies | Yes, though the 2.x test copy must be wiped or refreshed if data diverges |
| Cutover with writes frozen | 1.x checkpoint and verified final copy | Paused or queued at ingest source | Yes, if no 2.x-exclusive writes occurred |
| Post-cutover, 2.x-only writes | InfluxDB 2.x | 2.x | Only if a journal exists to replay, or data loss is accepted |
| Dual-write phase | Event journal or sequenced ingest source | Both 1.x and 2.x | Conditionally; requires checking per-target write ACKs and reconciling |
| Rollback completed | InfluxDB 1.x after replay and verification | 1.x | Yes; keep 2.x isolated for investigation |

Do not treat both systems as authoritative simultaneously without arbitration rules. If both sides receive differing values for the same point, outcomes depend on replay order and point identity keys.

### Timestamps and Watermarks

Name key milestones prior to transition:

- **T_backup:** timestamp when a consistent InfluxDB 1.x checkpoint was taken.
- **T0:** final timestamp of data verified completely present on 2.x before opening production writes.
- **T1:** final timestamp of data generated on 2.x when deciding to roll back.
- **Event watermark:** last sequence number or ID successfully processed in the ingest journal.

Timestamps partition data chronologically, but sequences or event IDs from the producer are more reliable when proving zero events were missed. Multiple events can share a timestamp; sender clocks can also drift. If the system lacks sequences, combine UTC timestamps, source identifiers, and an overlap window for reconciliation while acknowledging this is not an exactly-once guarantee.

## 3. Conditions That Trigger Rollback

Rollback must rely on criteria agreed upon before cutover. Do not wait until users report empty dashboards to establish thresholds.

| Check area | Signals warranting rollback consideration | Evidence to collect |
|---|---|---|
| Data integrity | Missing DBRPs/buckets, lost critical measurements/fields/tags; point counts off beyond threshold | Reconciliation by bucket, measurement, tag, time window, and point count |
| Write path | Telegraf, apps, or gateways continuously failing writes; queues growing unchecked; rejected points | HTTP statuses, agent logs, retry queues, success/failure counts |
| Queries | InfluxQL/Flux queries return wrong time spans, missing groups, or values differing from legacy system | Baseline query suite, sample outputs, quantified deltas |
| Performance | Write/read latency, CPU, RAM, or disk exceeds agreed SLOs | Monitoring dashboards, logs, response times, backlog growth rate |
| Security and permissions | Clients fail authentication, wrong bucket permissions, or misissued tokens | Test results per credential type and audit logs |
| Operational jobs | Tasks replacing CQs, alerts, dashboards, or downstream integrations fail | Task statuses, alert runs, schedules, end-to-end test results |
| Recoverability | Checkpoint unverifiable, post-T0 writes unlocated, or replay broken | Test restore results, event journals, reconciliation reports |

An operational threshold must state concrete numbers and observation windows—such as maximum write error rate, p95 latency, allowed backlog duration, point-count discrepancy, and maximum recovery time. No single value fits every system; server metrics, industrial sensors, and business events carry different tolerances for data loss.

### Roll back or fix forward on 2.x?

Choose rollback when impact is broad, root cause cannot be isolated within the allowed recovery window, or data correctness is compromised and a tested 1.x recovery path exists. Choose fix-forward on 2.x when impact is localized, all data is safely persisted, mappings/permissions/queries can be repaired without altering storage structures, and operations can remediate within the allowed window.

Do not roll back merely over one broken dashboard if the cause is clearly datasource config or query syntax. Conversely, never cling to 2.x if ingestion is dropping data without a replayable source. Decisions must factor in both RPO (maximum acceptable data loss) and RTO (maximum acceptable service recovery time).

## 4. Creating a 1.x Checkpoint Usable for Rollback

Checkpoints are the foundation of rollback. A copy stored on the same disk as the upgraded server is not a reliable recovery plan; keep an isolated copy with proper access controls and verified restore testing.

### 4.1. Freezing Data Before Backing Up

1. List all databases, retention policies, durations, configurations, and data, meta, and WAL paths.
2. Stop or pause write sources such as Telegraf, applications, gateways, and historical loaders.
3. Wait for ingest queues to drain or record exact counts of remaining queued events.
4. Gracefully stop the InfluxDB 1.x service to create a consistent boundary.
5. Copy the entire 1.x data directory and config to an independent location; record binary version, ownership, size, and checksums.
6. Keep the copy immutable throughout the rollback window. Never run a 2.x binary against this copy.

Example on Linux with default data directory inside the service account's home:

~~~sh
# Stop ingestion first, then stop InfluxDB 1.x
sudo systemctl stop influxdb

# Copy the entire default data directory of the service account
cp -a ~/.influxdb ~/.influxdb_pre_migration

# Separately back up config if stored outside the data directory
cp -a /etc/influxdb/influxdb.conf /backup/influxdb-1x.conf
~~~

These paths are examples. If the 1.x config uses custom `data-dir`, `wal-dir`, or `meta-dir`, copy all of those directories while preserving ownership. In containerized deployments, snapshot or copy all persistent volumes and save image tags, environment variables, mounts, and compose/orchestrator manifests.

The automated 1.x to 2.10 upgrade guide likewise requires stopping 1.x and backing up the data directory before running `influxd upgrade`. That forms the basis for restoring the prior state if upgrading or post-upgrade verification fails.

### 4.2. Do Not Confuse Logical Backups with Consistent Storage Copies

InfluxDB 1.x provides `influxd backup` and `influxd restore`, yet documentation notes backups omit WAL files and in-memory cached data. Consequently, do not assume a backup taken while ingest is active captures every recently acknowledged write. For pre-in-place-upgrade checkpoints, stopping writes, stopping the service, and copying the full data directory is the procedure illustrated in the 2.10 upgrade guide.

Key points about 1.x backup/restore:

- Portable backup is the format used for InfluxDB OSS 1.5–1.13 and Enterprise per v1 docs; legacy backups only work with OSS 1.x.
- Restore source and target must share the same version or supported minor version range per documentation.
- Online restore is not an incremental restore. The tool normally refuses to restore into an existing database; a fresh target database or appropriate restore workflow is required.
- Time-bounded backups still package whole shards. If a shard contains any point in the requested range, the entire shard can be included, meaning restored data may contain points outside the requested timestamp span.

Thus, never treat a 1.x backup as an exact per-point delta file, and never use a 1.x backup to restore directly into 2.x. When moving data across generations, use the line protocol export/import workflow per upgrade documentation.

### 4.3. Backing Up the 2.x System Separately

Once 2.x is running, take a separate 2.x backup to support 2.x recovery or post-incident analysis. Example:

~~~sh
influx backup /backup/influxdb-2x-post-cutover -t "$INFLUX_OPERATOR_TOKEN"
~~~

A 2.10 backup is incompatible with InfluxDB prior to 2.0. It does not replace the 1.x checkpoint and cannot roll back to 1.x. From InfluxDB OSS 2.9.0 onward, token hashing is enabled by default; backups may not contain plaintext operator tokens. For full restores, save required tokens prior to initial startup and pass `--operator-token` per the matching CLI version documentation.

## 5. Preserving New Data During the Migration Window

Two common strategies exist. Pick one clear strategy and document it in the runbook; never switch strategies ad hoc mid-incident.

### 5.1. Write Freeze and Replay from Journal

This is the easiest strategy to control when a brief cutover freeze is acceptable:

1. Pause data producers or route them into a durable queue.
2. Wait for in-flight requests to finish; record the final watermark.
3. Lock the 1.x checkpoint and complete the final export.
4. Load data into 2.x buckets, verify point counts and queries.
5. Switch collector/client endpoints and credentials to 2.x.
6. Resume writers. Queues drain events into 2.x while keeping copies long enough to replay if rolling back.

Critically, the queue must survive restarts and must not drop events just because one destination acknowledged delivery if policy requires rollback capability. Store per-destination acknowledgment states or retain events until the rollback window expires.

### 5.2. Controlled Dual-Write

For a short window, identical events can be sent to both InfluxDB 1.x and 2.x. This lets 1.x continue receiving live data while validating 2.x, though it does not create an atomic transaction across two servers.

Route dispatch through a broker or an application-layer transactional outbox:

- Each event has a stable ID, source, measurement, tag set, field set, original timestamp, and precision.
- The dispatcher sends events to each target independently and stores separate success/failure status.
- One target failing must neither lose the event nor mark it completed for both targets.
- Use backoff retries, rate limits, and a dead-letter queue for unprocessable events.
- End dual-write only after reconciliation succeeds and the rollback window closes.

Flow diagram:

~~~mermaid
flowchart TD
    A["Application / Telegraf"] --> B["Broker or transactional outbox"]
    B --> C["Event dispatcher"]
    C --> D["InfluxDB 1.x"]
    C --> E["InfluxDB 2.10"]
    D --> F["Per-target ACK status"]
    E --> F
    F --> G{"Both targets confirmed?"}
    G -->|No| B
    G -->|Yes| H["Retain event until rollback window ends"]
~~~

InfluxDB 2.10 documentation includes an example of Telegraf writing the same stream to multiple outputs when continuing to use Kapacitor alongside 2.10. Fan-out at the collector layer can be applied, provided retries, buffers, and single-output failures are thoroughly tested. A multi-output config does not automatically create an exactly-once transaction across two InfluxDB instances.

### 5.3. Data Required Inside the Event Journal

A replayable event record should contain at minimum:

| Field | Why needed |
|---|---|
| `event_id` or `sequence` | Track how far events were sent, retried, or acknowledged |
| `source` and ingest time | Distinguish origin; aid tracing and reconciliation |
| Original timestamp and precision | Preserve true measurement time; avoid creating points at replay time |
| `measurement` and full tag set | Preserve exact series identity key |
| Field set with data types | Prevent float/integer/string/boolean type shifts |
| Legacy DBRP and target bucket | Route cleanly back to 1.x or forward to 2.x |
| Per-target ACK state | Avoid marking complete while one side is missing data |
| Schema or serializer version | Know whether field/tag transforms are needed when schemas differ |

Do not record only timestamp and measured value. Dropping tags, renaming measurements, or rounding timestamps during replay can write data into a different series or overwrite older points.

## 6. Duplicate Point Semantics and Safe Replay Conditions

InfluxDB identifies a point by measurement, tag set, and timestamp. When rewriting a point sharing those three components, InfluxDB merges old and new field sets; for colliding field keys, the value from the newer write is used.

Example:

~~~text
# Existing point
temperature,device_id=sensor-17,site=plant-a value=21.4,quality=1i 1765000000000000000

# Replayed event with same measurement, tag set, and timestamp
temperature,device_id=sensor-17,site=plant-a value=21.4 1765000000000000000

# Result: quality field remains; value is written with new value
temperature,device_id=sensor-17,site=plant-a value=21.4,quality=1i 1765000000000000000
~~~

This behavior helps retries when payloads are unchanged. However, never conclude that every replay is harmless:

- Replaying an older event after a newer correction event was written can overwrite colliding fields with stale values.
- Omitting timestamps makes the server use current time, creating points at replay time instead of measurement time.
- Declaring wrong precision shifts timestamps by orders of magnitude.
- Changing even one tag makes InfluxDB treat it as a different series; dropping tags can merge points into the wrong series.
- Changing field types across writes can cause schema-conflict rejections.

Therefore, replays must preserve original payloads, timestamps, and event ordering. If the source supports historical corrections, enforce versioning or event ordering so older events cannot overwrite newer revisions.

### Example Replaying an Event in Line Protocol

~~~text
cpu,host=node-07,region=ap-southeast-1 usage_idle=91.2,usage_user=6.4 1765000000000000000
~~~

The trailing timestamp is Unix nanoseconds. When writing via CLI or HTTP API, declare matching precision. Never convert nanosecond timestamps to seconds without updating the precision parameter.

## 7. Replaying Data from 2.x Back to 1.x During Rollback

The best replay source is the event journal or broker because it holds raw events with sequences and ACK statuses. Without a journal, you can extract data persisted in 2.x as line protocol and import it into 1.x, provided you understand the method's limitations.

### 7.1. Identifying the Exact Data Slice to Replay

1. Stop or lock new writes to 2.x to fix the end milestone T1.
2. Identify T0 as the last point where 2.x data was fully reconciled with the 1.x checkpoint.
3. List buckets receiving writes after T0 and their DBRP mappings back to legacy database/RP pairs.
4. Slice data by bucket, measurement, and time range; do not export full history when only the delta is needed.
5. Record point counts, min/max timestamps, and verification stats before transferring.

If event sequences exist, prefer extracting the sequence range not yet confirmed on 1.x. If only timestamps exist, use a controlled overlap window and reconcile duplicates post-replay. Do not use deployment time as a watermark if ingest queues still held unconsumed older events.

### 7.2. Exporting a 2.x Bucket to Line Protocol

For InfluxDB OSS 2.x using TSM, `influxd inspect export-lp` exports bucket data to line protocol. It requires bucket ID and engine path, and can filter by start/end times:

~~~sh
influxd inspect export-lp \
  --bucket-id BUCKET_ID \
  --engine-path /var/lib/influxdb2/engine \
  --start 2026-12-01T00:00:00Z \
  --end 2026-12-02T00:00:00Z \
  --output-path rollback-delta.lp
~~~

Engine path and bucket ID must come from the actual server. This tool extracts on-disk TSM data; do not treat it as a real-time change data capture log. For a consistent extraction, operate on a snapshot or stopped engine directory per version operational guidance. Writes still sitting in external queues must be pulled from those queues.

### 7.3. Routing Line Protocol Files into Legacy DB/RP

Line protocol exported from a bucket does not automatically carry InfluxDB 1.x database and retention policy context. Cross-check DBRP mappings to map each bucket back to its database/RP. Each import file can include a DML context header:

~~~text
# DML
# CONTEXT-DATABASE: metrics
# CONTEXT-RETENTION-POLICY: autogen

cpu,host=node-07 usage_idle=91.2,usage_user=6.4 1765000000000000000
~~~

Ensure target databases and retention policies already exist with durations covering the replayed timestamps, then import via the InfluxDB 1.x CLI:

~~~sh
influx -import -path=rollback-delta.lp -precision=ns
~~~

If the file uses another timestamp unit, substitute `ns` with the matching precision. You can use `-pps` to rate-limit imports; for large files, split into manageable batches and capture import output to catch failed inserts. The 1.x `influx -import` CLI reads database/RP from the DML context inside the file.

### 7.4. Constraints to Resolve Before Importing

- **Retention policy:** points older than the RP retention duration can be rejected or dropped. Ensure target RPs have adequate durations before replaying.
- **Field types:** a field previously float that became integer or string in newer data can trigger schema conflicts. Validate types before writing.
- **Tags and measurements:** verify schema mapping between buckets and legacy DB/RPs; changing tags creates new series and alters query outputs.
- **Timestamps:** preserve original timestamps and precision; never let the server assign ingest time.
- **Duplicates:** replaying identical points merges field sets; verify colliding field values and event ordering.
- **Unflushed data:** `export-lp` targets on-disk TSM data. Do not assume exports contain every recently received write if items remain in queues, WAL, or buffers; pull those from journals/queues or take a proper snapshot.
- **Task-generated data:** if 2.x tasks created downsampled/derived data, decide whether to import derived data or import raw only and re-run legacy Continuous Queries. Doing both can duplicate or double-aggregate results.

## 8. Post-Cutover Rollback Runbook

The following runbook assumes an immutable 1.x checkpoint and a tested event journal or delta-extraction procedure.

### Before Making the Decision

- Record errors, start time, affected dashboards, logs, and relevant request IDs.
- Confirm triggered rollback criteria; notify operators and data owners per internal procedures.
- Snapshot 2.x state, preserve logs, and take a 2.x backup for root-cause investigation.
- Lock T0, T1, and final event watermark; record bucket IDs and DBRP mappings.

### Executing Rollback

1. **Stop writes to 2.x.** Pause collectors/clients or route ingest into a durable queue. Wait for in-flight requests to finish and record watermark T1.
2. **Isolate 2.x.** Block production writers to prevent split-brain authoritative sources after switching endpoints. Preserve 2.x logs and storage for analysis.
3. **Restore 1.x.** Use the verified checkpoint copy. If the automated upgrade modified the original data directory, restore to a clean path with the proper 1.x binary/config.
4. **Verify 1.x before replay.** Check version, databases, retention policies, durations, users/privileges, measurements, and a baseline query suite.
5. **Replay missing delta.** Extract events from T0 to T1 from the journal; if using `export-lp`, map each bucket back to DB/RP, inspect files, and import with exact precision.
6. **Reconcile.** Compare sequences/event IDs, point counts per measurement and time window, boundary timestamps, sample values, field types, and query outputs.
7. **Switch endpoints back to 1.x.** Update clients, Telegraf, gateways, dashboards, and dependent services. Reopen ingest only after write probes and read probes pass.
8. **Monitor post-rollback.** Watch write errors, queue lag, disk usage, retention, dashboards, and alerts. Keep 2.x isolated until investigation concludes.

Never restore a 1.x backup over a database holding newer data without assessing impact. 1.x restore is not an incremental merge; when loading deltas, use line protocol or a dedicated tested workflow.

### When No Journal Exists or Delta Cannot Be Reconstructed

If 2.x accepted production writes without a journal, dual-write, or replayable upstream source, the 1.x checkpoint lacks recent data. Zero-loss rollback cannot be promised. Practical options are:

1. Continue serving on 2.x and fix forward if preserving newly written data is mandatory.
2. Revert to 1.x accepting an RPO approved by system owners, documenting the exact missing time range and data types.
3. Use `export-lp` or query pipelines to extract readable data from 2.x, then perform a controlled import into 1.x; check WAL/buffers, retention, and schemas before certifying completeness.

Never declare rollback successful solely because the 1.x service started and endpoints return HTTP 200. Success also requires transition-window data to satisfy RPO, clients writing to the right target, and business queries returning valid results.

## 9. Verifying Consistency After Replay

Reconciliation should run across multiple levels, from high-level totals down to individual points:

| Level | Check | Detects |
|---|---|---|
| Ingest source | Start/end sequences, received event counts, per-target ACKs | Dropped events or undrained queues |
| Bucket/database | Point counts per measurement and time span | Missing or excess data by scope |
| Series | Tag sets, series counts, field keys | Lost tags, altered schemas, unintended series |
| Timestamp | Min/max, gaps, precision, timezone | Precision mismatch, clock skew, missing windows |
| Values | Min, max, mean, count, and sample points | Wrong types, overwrites, bad conversions |
| Applications | Dashboards, alerts, API queries, tasks/CQs | Data exists yet apps fail to consume properly |

For metrics, compare counts per minute or five-minute window. For sensors, verify sensor IDs and measurement instants. For business events, prefer event IDs or sequences over raw point counts because multiple events can share a timestamp.

Counting alone does not prove value correctness. For example, both systems can hold 10,000 points while a field was overwritten or a tag changed, altering groupings. Sample points at the start, middle, and end of the replay span, plus boundary values and previously retried events.

### Conditions to Close the Rollback Window

Close the rollback window only when:

- The stability observation period defined by the platform team has elapsed.
- Zero unacknowledged backlogs remain on write targets.
- Data, query, alert, and dashboard reconciliations meet acceptance criteria.
- A fresh 2.x backup exists and restore capability has been verified.
- System owners sign off on retiring the 1.x replay path.

After that point, reverting to 1.x in the future requires launching a separate reverse-migration project with new checkpoints, mappings, and data testing. Do not assume an old snapshot remains viable weeks after cutover.

## 10. Common Rollback Pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| 1.x fails to start on 2.x data directory | Metadata and storage were upgraded; 1.x binary cannot read new format | Restore pre-migration 1.x directory copy and use matching 1.x binary/config |
| Endpoints reverted to 1.x yet dashboards lack recent points | Points after T0 exist only in 2.x | Replay event journal or export delta from 2.x |
| Import throws field type conflict | Field in same measurement has inconsistent types | Inspect schema, normalize payloads, and import in controlled batches |
| Some points dropped due to retention | Timestamps older than target RP retention duration | Verify RP and retention duration before replaying |
| Counts match yet dashboards still diverge | Differing tags, groups, fields, or aggregation windows | Compare series keys, timestamps, and business queries |
| Replay produces wrong values | Older event written after newer correction overwrote colliding field | Replay in order or apply source version/sequence rules |
| Replay creates unintended points | Timestamps omitted or wrong precision | Preserve original timestamps and declare exact precision |
| 2.x restore reports bucket already exists | `influx restore` does not overwrite existing buckets directly | Use `--new-bucket` or a tested bucket replacement workflow |
| Rollback breaks alert schedules | Tasks/CQs and alert configs across generations are not equivalent | Retain 1.x configs, CQs, Kapacitor, and runbooks prior to cutover |

## 11. Rehearsing Before Production Cutover

A rollback plan is trustworthy only after rehearsing in an environment matching production scale and configuration. Rehearsal should cover:

1. Create a test dataset spanning multiple databases, RPs, tags, field types, and timestamps.
2. Create a 1.x checkpoint, run the upgrade or migration to 2.10, and record completion time.
3. Generate new events after T0, including identical-timestamp/series events, retries, multi-field events, and late arrivals.
4. Simulate one output failing during dual-write; verify events remain queued and are marked complete only per ACK policy.
5. Trigger rollback, restore 1.x, replay the delta, and measure actual RTO.
6. Compare event IDs, point counts, tag sets, field types, timestamps, and query results.
7. Test failure scenarios—missing checkpoint, missing event journal, or corrupted import file—to confirm the runbook halts safely without falsely reporting success.

Record write freeze duration, backup size, export/import throughput, replayed event count, error rate, achieved RPO, and achieved RTO. Use rehearsal metrics to size maintenance windows and queue retention capacity.

## 12. Operational Checklists

### Pre-Cutover

- [ ] Agreed on rollback criteria, RPO, RTO, and decision authority.
- [ ] Inventoried databases, RPs, buckets, retentions, measurements, and write sources.
- [ ] Paused ingest, drained queues, and recorded watermarks.
- [ ] Created an independent full copy of 1.x data/meta/WAL and configs.
- [ ] Verified the copy starts cleanly with the 1.x binary/config in staging.
- [ ] Prepared durable journal or dual-write and tested independent ACKs.
- [ ] Saved client, Telegraf, CQ, Kapacitor, dashboard, alert, and secret configs needed for 1.x.

### Post-Cutover

- [ ] Verified write/read probes on 2.x.
- [ ] Recorded T0 and kept post-T0 events replayable.
- [ ] Verified DBRP mappings, buckets, retentions, and permissions.
- [ ] Reconciled data and queries against test suite.
- [ ] Verified tasks, alerts, dashboards, and ingest protocols.
- [ ] Created standalone 2.x backup and stored operator token per version requirements.

### During Rollback

- [ ] Stopped writes to 2.x and locked T1/watermark.
- [ ] Isolated 2.x to prevent split-brain sources of truth.
- [ ] Restored exact 1.x checkpoint, never an upgraded directory.
- [ ] Mapped deltas per DB/RP, preserving timestamps and precision.
- [ ] Checked retention, field types, and duplicates prior to import.
- [ ] Replayed and reconciled data by event ID or time window.
- [ ] Reverted endpoints, verified permissions, and reopened ingest.
- [ ] Monitored post-rollback operations and retained evidence for investigation.

## References

- [Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — in-place upgrade steps, copying data directory before upgrading, migrating data/WAL to buckets, and compatibility limits.
- [Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — exporting line protocol per DBRP and writing into 2.10 buckets.
- [Back up and restore data in InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — backup formats, restore limitations, shard-level backups, and WAL/cache caveats.
- [Back up data in InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — 2.x backups and incompatibility with pre-2.0 InfluxDB.
- [Restore data in InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — restore, target buckets, and token hashing from 2.9.0.
- [Downgrade InfluxDB](https://docs.influxdata.com/influxdb/v2/install/upgrade/downgrade/) — downgrading metadata schema between 2.x releases and backward compatibility warnings.
- [influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/) — exporting TSM bucket data to line protocol by bucket ID and time range.
- [Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — point identity and field-merging rules on duplicate writes.
- [Using influx - InfluxDB 1.x CLI](https://docs.influxdata.com/influxdb/v1/tools/shell/) — importing line protocol, DML context, precision, and import rate limiting.

> Automated upgrade examples cover InfluxDB OSS 1.x to 2.10. Backup, restore, downgrade, and export operations depend on exact version, storage format, deployment paths, and configuration. Rehearse on a copy before executing this runbook in production.
