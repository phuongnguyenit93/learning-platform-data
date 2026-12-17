# Drilling Server Loss, Disk Loss, and Object Storage Access Loss

> **Chapter:** Backup and Recovery  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing and executing disaster recovery drills across three failure domains: an InfluxDB server goes down permanently, a storage device fails, and InfluxDB 3 Core loses permissions/connectivity to object storage. Content distinguishes InfluxDB OSS 1.13, OSS 2.x, and InfluxDB 3 Core; never treat HA, infrastructure snapshots, or object versioning as substitutes for independent backups.

## 1. Why Drill by Failure Domain?

A backup plan only proves data copies exist. Disaster recovery (DR) drills must prove the operations team can restore the service within committed time limits and data-loss tolerances.

The three incidents in this lesson start from different root failures:

1. **Server loss:** process, OS, VM, or host becomes unusable. Data volumes and object stores may remain intact.
2. **Disk loss:** the device holding metadata, engine data, WAL, or local object storage fails. Determine precisely which components were lost and which copies survive.
3. **Object storage access loss:** buckets/objects still exist, yet InfluxDB cannot read/write due to credentials, IAM, endpoints, DNS, TLS, KMS, or policies. This is an access-path outage, not automatically data loss.

Reacting to the wrong failure domain can worsen the incident. For instance, if S3 merely rejects credentials, restoring an old backup into a different bucket creates a second data branch and complicates cutover. If a disk fails and an operator replaces only the host and boots with an empty data path, they might accidentally spawn an empty instance and let applications write to it.

Drill objectives:

- Pinpoint the point of failure and affected data scope.
- Choose the right recovery path: reuse healthy storage, restore a backup, or reinstate access permissions.
- Measure actual Recovery Point Objective (RPO) and Recovery Time Objective (RTO).
- Recover metadata, data, permissions, and ingest/query flows.
- Prove no two writers simultaneously control one state and production clients do not connect to the wrong environment.
- Record evidence, gaps, and remediation action items.

## 2. RPO, RTO, and Completion Criteria

### 2.1. Two Metrics to Measure

**RPO (Recovery Point Objective)** is the maximum data loss window, measured from incident timestamp to the newest recoverable recovery point.

**RTO (Recovery Time Objective)** is the maximum time for the service to return to operational readiness. Agree on start and end points of measurement. For example, RTO can span from incident confirmation until queries and ingest pass verification—not merely until the process turns `running`.

Illustrative internal targets:

| Metric | Illustrative Target | How Measured |
|---|---:|---|
| Critical telemetry RPO | 15 minutes | Difference between last pre-incident event timestamp and last post-recovery point |
| Lab service RTO | 60 minutes | From drill start until service, queries, writes, and test dashboards all pass |
| Metadata RPO | Per latest metadata backup | Verify buckets/databases, tasks, users/tokens, and configs |
| Object-store access RTO | 30 minutes | From access revocation until canary read/write and queries recover |

These figures are examples for structuring exercises. Each system must set targets based on ingest rate, backup duration, data volume, business requirements, and operational team capacity.

### 2.2. Do Not Equate Backup Time with Recovery Point

Recovery points vary by generation:

- **InfluxDB OSS 1.x:** backup commands skip the WAL and data still in the in-memory cache. Points not yet flushed to shards/TSM may be missing from backups.
- **InfluxDB OSS 2.x:** CLI backup copies time-series data and metadata into a file set. Record backup completion time and validate via real restore tests; never infer RPO solely from cron schedules.
- **InfluxDB 3 Core:** recovery succeeds at a consistent point matching the newest snapshot in the backup. Writes after that snapshot may be absent if the corresponding WAL was later deleted.

Therefore, backup manifests must record timestamp, version, backup type, size, checksums if available, and resource scope. Never report RPO as the schedule interval without checking the recovery point after restore.

### 2.3. PASS Criteria for a Drill

A drill PASSES only when:

- The exact target failure domain was simulated.
- Surviving backups/storage were identified and verified.
- The recovered instance runs the exact compatible version and configuration.
- Databases/buckets, metadata, retention, and access permissions are accurate.
- Representative queries return data at selected timestamps.
- Test writes succeed against the right environment.
- Telegraf/applications/dashboards point to the right endpoint.
- Actual RPO and RTO are measured with evidence.
- No two writers or two endpoints simultaneously receive production traffic.
- Incident log, conclusion, and action items are documented.

## 3. Component Map by InfluxDB Generation

### 3.1. InfluxDB OSS 1.x

An OSS 1.x installation typically has three data areas to protect:

| Component | Role | Typical Config |
|---|---|---|
| Meta directory | Databases, retention policies, shard metadata, and metadata state | `[meta].dir` |
| Data directory | TSM files and flushed shard data | `[data].dir` |
| WAL directory | Write-ahead log for writes not yet snapshotted to TSM | `[data].wal-dir` |

InfluxDB OSS 1.13 does not support clustering. If cluster-level HA is required, InfluxData documentation directs users to InfluxDB Enterprise. With OSS, prepare backups, replacement hosts, and restore runbooks.

The `influxd backup` command does not copy WAL files or data in the in-memory cache. Hence portable backups are not byte-for-byte copies of all active write state. Inspect separate meta/data/WAL configurations and backup recoverability against committed RPO.

### 3.2. InfluxDB OSS 2.x

An OSS 2.x installation typically has:

| Component | Role |
|---|---|
| Engine path / data | TSM files and time-series data |
| Engine path / wal | WAL files |
| Bolt path | Metadata store |
| SQLite path | Metadata/configuration store in applicable releases |
| Configs | CLI/server configuration |
| External secrets | Plaintext tokens, TLS, environment variables, service configs |

On Linux packages, paths typically reside under `/var/lib/influxdb` and `/etc/influxdb`; containers and Windows differ in layout. Always read the real instance config before swapping disks or building a new host.

Use `influx backup` and `influx restore` to protect data alongside metadata. Never mix an engine path from one time with Bolt/SQLite metadata from another. With full restore, key-value metadata such as tokens, users, and dashboards are replaced by the backup.

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. Hashed plaintext tokens cannot be extracted from backup files; store tokens/operator tokens off-host per secret policy. Full restores of hashed-token backups require `--operator-token` and `influx` CLI v2.8.0+.

### 3.3. InfluxDB 3 Core

InfluxDB 3 Core stores data and metadata in object storage. Key node-state components include:

| Relative Object Path by NODE_ID | Role |
|---|---|
| `_catalog_checkpoint` | Catalog state checkpoint |
| `catalog/` | Catalog log |
| `wal/` | WAL holding written data |
| `dbs/` | Parquet files by database/table/time |
| `snapshots/` | Snapshots/manifests linked to Parquet files |
| `table-snapshots/` | Temporary per-table snapshots, regenerated on restart and optional for routine backups |

InfluxDB 3 Core has no built-in backup/restore commands like the 2.x CLI. Backup/restore uses object-storage or filesystem tools to copy objects in the documented order.

Recommended backup order: `snapshots` → `dbs` → `wal` → `catalog` → `_catalog_checkpoint`.

Restore order: `_catalog_checkpoint` → `catalog` → `wal` → `dbs` → `snapshots`.

Core restore overwrites target state. Stop the node before recovering and operate only on a verified target object store/prefix. Never run two independent processes sharing one `NODE_ID` and the same state namespace.

### 3.4. Distinguishing Host Loss from Storage Loss

| Scenario | Where Data Might Survive | First Action |
|---|---|---|
| 1.x/2.x host failed, data volume intact | Data/meta/WAL volumes | Stand up new host and attach volumes properly, or restore per runbook |
| 1.x/2.x host failed along with data disk | Independent backup | Restore onto a new host and storage |
| Core host failed, S3/Blob/GCS intact | Object store holding node state | Stand up new host with exact `NODE_ID` and object-store config |
| Core host failed, local file object store on that disk | No independent data source without backup | Restore from backup on separate storage |
| Core cannot reach S3 yet objects intact | Primary object store | Restore permissions/network/endpoint; do not restore immediately |
| Core object store deleted or compromised | Independent backup / versioned objects | Recover to a clean target bucket/prefix |

## 4. Preparing Before a Drill

### 4.1. Compiling Inventory and Dependency Map

Record before drill day:

- Exact InfluxDB edition and version.
- OS, service/container name, and start/stop method.
- Hostname, IP, port, DNS, and load balancer.
- Meta/data/WAL/engine paths or object-store provider, bucket, region, and `NODE_ID`.
- Backup schedule, backup destination, encryption, and checksums.
- Credentials, IAM roles/policies, KMS keys, and recovery-authorized personnel.
- Telegraf outputs, writer apps, dashboard datasources, and alert routes.
- Critical queries/measurements/tables with verification timestamps.
- Approved RPO/RTO and cutover decision-maker.

Never put tokens, access keys, or secrets in manifests. Record secret reference names or vault paths, never secret values.

### 4.2. Preparing the Recovery Kit

Store the recovery kit off the host that might fail:

1. Verified backup and checksums/manifest.
2. Exact-version installer or image.
3. Secret-stripped configuration files plus secret-injection instructions.
4. systemd units, Docker Compose, or deployment manifests.
5. Data volume mount and permission instructions.
6. DNS names, ports, and endpoint details.
7. Admin tokens/credentials stored in a secret manager.
8. Verification query scripts and known test data.
9. Troubleshooting runbooks and escalation contacts.

For Core on S3, prepare IAM roles/permissions and bucket inspection procedures independent of the host. Prefer IAM roles or workload identities over long-lived access keys when supported by the platform.

### 4.3. Pre-Incident Baseline

Capture samples before starting:

- Newest timestamps of several critical measurements/tables.
- Database/bucket counts, retentions, and resource metadata.
- Representative queries with expected results.
- Average and peak ingest rates.
- Data/WAL sizes or object-store usage.
- Latest backup and completion duration.
- Service status, readiness, and recent errors.

Baselines distinguish incident data loss from data that was never ingested.

## 5. Scenario A — Loss of the InfluxDB Server

### 5.1. Situation and Signals

For example, a physical host or VM fails to boot while off-host storage remains intact.

Common signals:

- Health endpoint unresponsive.
- Service monitor reports host unreachable.
- Dashboards show no new points from any source.
- Telegraf output buffers or retries climb.
- DNS/ports may still point to the old IP.

Determine whether the host is completely lost or only the service crashed. If only the service failed, restarting/recovering the service can be faster than restoring a backup.

### 5.2. General Runbook

1. Confirm affected host/service and blast radius.
2. Fence the old host: ensure no zombie process continues writing while standing up a replacement.
3. Verify data volumes or object store remain accessible.
4. Decide between standing up a new host over existing storage vs. restoring a backup.
5. Install the exact version and configure paths/endpoints.
6. Restore permissions, secrets, TLS, and service configs.
7. Start the sole instance permitted to write.
8. Run health, query, and write tests.
9. Switch DNS/load balancer/clients after verification.
10. Measure RPO/RTO and save incident evidence.

Never switch DNS or re-enable production Telegraf before confirming the new endpoint is not an empty instance.

### 5.3. InfluxDB OSS 1.13

If meta/data/WAL volumes survive:

- Provision a new host and install the exact InfluxDB version.
- Stop the service before attaching volumes.
- Mount exact meta, data, and WAL directories.
- Check ownership/permissions and filesystem mounts.
- Restore bind-address, authentication, and logging configs.
- Start the service, inspect logs, and run InfluxQL checks.

If both host and data disk are lost, restore portable backup:

~~~bash
# Run on the recovery host with the exact InfluxDB 1.x version.
influxd restore -portable /backup/influxdb1/2026-12-07/
~~~

Portable restore is an online operation: target `influxd` must be running and should match source version or fall within the documented compatibility window. Check RPC bind address/port and never run restore while the target points to production data/meta paths.

If restoring one database under a new name for verification:

~~~bash
influxd restore -portable \
  -db production_metrics \
  -newdb drtest_production_metrics \
  /backup/influxdb1/2026-12-07/
~~~

Portable restore requires the target database not to exist yet, or using a new name. If retention policies collide, resolve with `-newrp` per restore docs. Never use offline legacy restore as a harmless test: offline legacy restore can overwrite target data.

Check metadata and data:

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "production_metrics";
SHOW SHARDS;
SELECT COUNT("value") FROM "cpu" WHERE time > now() - 1h;
~~~

RPO note: InfluxDB 1.13 backups skip WAL and in-memory cache. Record the latest queryable timestamp after restore; never assume every write accepted right before power loss exists in the backup.

### 5.4. InfluxDB OSS 2.x

If engine/Bolt/SQLite volumes survive:

- Stand up a new host with the same version.
- Stop the service before mounting volumes.
- Mount exact engine path, Bolt path, and SQLite path.
- Restore config, TLS, service units, and secret references.
- Check permissions and filesystem capacity.
- Start a single instance and verify logs/readiness.

If storage is lost, use the CLI backup set:

~~~bash
# Routine backup on source, with protected operator/root token.
influx backup /backup/influxdb2/2026-12-07 \
  --host http://127.0.0.1:8086 \
  --token "$INFLUX_OPERATOR_TOKEN"
~~~

On the fresh server set up per full-restore instructions:

~~~bash
influx setup \
  --host http://127.0.0.1:8086 \
  --username restore-admin \
  --password "$RESTORE_ADMIN_PASSWORD" \
  --org operations \
  --bucket bootstrap \
  --token "$SOURCE_ADMIN_TOKEN"
~~~

~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  /backup/influxdb2/2026-12-07/
~~~

Full restore replaces time-series data and key-value metadata such as tokens, users, and dashboards. For backups from OSS 2.9.0+ with token hashing, supply the operator token via `--operator-token` and use `influx` CLI v2.8.0+:

~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  --operator-token "$SOURCE_OPERATOR_TOKEN" \
  /backup/influxdb2/2026-12-07/
~~~

Keep admin/operator tokens off-host. If the sole copy of the token lived on the lost server, you may lack credentials to complete a full restore. Post-restore, verify tokens, users, organizations, buckets, retention, tasks, and dashboards.

If restore fails, InfluxDB 2.x may preserve old data in a `tmp` directory under the engine path for recovery. Follow the exact documentation for recovering from a failed restore; never delete or rename temporary files arbitrarily.

### 5.5. InfluxDB 3 Core with Remote Object Storage

If the compute host fails while S3/MinIO/Azure/GCS survives, data and metadata remain in object storage. Usually there is no need to re-copy all Parquet/WAL objects just because the host was replaced.

Workflow:

1. Fence the old host so no zombie process keeps writing.
2. Provision a new host and install the exact InfluxDB 3 Core version.
3. Restore object-store configs, region/endpoint, and IAM permissions.
4. Use the exact `NODE_ID` tied to the state in object storage.
5. Verify bucket and prefix exist and are readable.
6. Start a single new process with that node identity.
7. Inspect startup logs, catalog, WAL replay, databases/tables, and queries.
8. Run a write test to a test database if policy permits.
9. Cut over clients after verification.

Example using environment variables, avoiding passing access keys directly on the command line:

~~~bash
export INFLUXDB3_NODE_ID="node-a"
export INFLUXDB3_OBJECT_STORE="s3"
export INFLUXDB3_BUCKET="influxdb3-prod"
export AWS_DEFAULT_REGION="ap-southeast-1"

# Credentials should come from IAM role / workload identity.
influxdb3 serve
~~~

Never invent a new `NODE_ID` to bypass startup errors if the goal is recovering old node state. `NODE_ID` is the catalog/WAL/snapshot namespace; changing IDs causes the instance to see an empty or different state.

If Core uses a local-file object store and the disk holding that directory fails, that is true storage loss rather than compute-only loss. Switch to the independent object-store backup restore runbook in Section 7.

## 6. Scenario B — Disk or Filesystem Loss

### 6.1. Triaging Before Swapping Disks

Not every disk error requires restoring the entire database. Distinguish:

- OS disk failed while data volumes survive.
- Data/engine disk failed.
- WAL disk failed.
- Metadata disk failed.
- Filesystem went read-only or mis-mounted.
- Disk still online with I/O errors or corruption.
- Local object-store disk of InfluxDB 3 Core failed.

Before repairing filesystems or running repair tools, preserve evidence and snapshot/clone readable devices if possible. Avoid running delete, format, or overwriting restore commands against unverified volumes.

### 6.2. InfluxDB 1.x: Data, Meta, and WAL

InfluxDB 1.x supports separate `data` and `WAL` directories. Check the active config file rather than relying on default paths.

| Lost Disk | Impact | Response |
|---|---|---|
| OS disk | Binary/config/service may be lost, data disks intact | Reinstall exact version, remount meta/data/WAL, and restore configs |
| Data disk | TSM/shard data lost or incomplete | Restore backup to clean target; do not create an empty DB with the same name and resume |
| Meta disk | Database/RP/shard metadata lost | Recover metadata and data from the same backup set; never splice stale meta with newer data |
| WAL disk | Un-flushed writes may be affected | Stop service, preserve remaining data/meta, and evaluate from backup; never delete broken WAL and assume completeness |

1.x backups exclude WAL and in-memory cache. If the WAL disk fails right before a backup/flush, some recent writes may be unrecoverable. RPO must reflect this boundary.

Example split-path configuration:

~~~toml
[meta]
  dir = "/var/lib/influxdb/meta"

[data]
  dir = "/var/lib/influxdb/data"
  wal-dir = "/var/lib/influxdb/wal"
~~~

After replacing the disk:

- Verify mount points match config.
- Verify filesystem and ownership.
- Prevent the service from initializing an empty data path if a mount is not ready.
- Start and verify `SHOW DATABASES`, `SHOW SHARDS`, and representative queries.
- If data/metadata are inconsistent, use supported backup/restore rather than splicing files manually.

### 6.3. InfluxDB 2.x: Engine Path and Metadata Files

In OSS 2.x, the engine path typically holds TSM data and WAL; Bolt/SQLite metadata files have separate paths. Losing a subset of paths can leave data and metadata out of sync.

If only the OS disk is lost while data volumes survive:

1. Rebuild the same version.
2. Stop the service.
3. Attach engine path, Bolt path, and SQLite path from the same snapshot/backup point.
4. Restore configs and secrets.
5. Verify permissions, mounts, and logs.
6. Start one instance.
7. Query representative buckets and verify tokens/users.

If engine or metadata disks are lost/corrupted, prefer restoring from a complete `influx backup` set onto a clean target. Never pair yesterday's engine data with a newer Bolt/SQLite file. A synchronized backup set is far more reliable than loose files grabbed across different timestamps.

Full restore command:

~~~bash
influx restore \
  --host http://127.0.0.1:8086 \
  --token "$SOURCE_ADMIN_TOKEN" \
  --full \
  /backup/influxdb2/2026-12-07/
~~~

If restore fails, preserve the `tmp` directory InfluxDB creates inside the engine path and follow recovery documentation. Never delete `tmp` before determining whether restore can resume or rollback to prior state is needed.

### 6.4. InfluxDB 3 Core: Local Disk Loss vs. Object Store Loss

Distinguish the object store type:

- **S3/MinIO/Azure/GCS:** remote object store holds state. If only the compute host's local disk fails, stand up a new host and reconnect to the same object store using the old `NODE_ID`.
- **File object store:** data resides in a local directory. If that disk fails without an independent backup, no readable source remains.
- **Memory object store:** does not persist across shutdowns; suitable for testing, not production data protection.

If a cache disk or auxiliary volume fails while the remote object store remains intact, do not immediately restore an old backup. Inspect configs and logs; replace the host/volume per deployment, reconnect object storage, and verify node state.

If a local-disk object store failed:

1. Stop the node.
2. Create a new filesystem/target.
3. Identify the newest independent object-store backup.
4. Restore in exact order: catalog checkpoint → catalog → WAL → dbs → snapshots.
5. Verify user/container permissions.
6. Start with the exact `NODE_ID`.
7. Verify recovery point and queries.

Never mix partial WAL from backup A with a catalog checkpoint from backup B. All objects must belong to one consistent backup set.

## 7. Scenario C — Object Storage Access Loss

### 7.1. Distinguishing Access Outage from Data Loss

InfluxDB 3 Core uses object storage as its data and metadata source. Loss of access can result from:

- Access keys rotated/revoked or expired.
- IAM role/service account policies detached.
- Bucket policy or organization policy changes.
- Wrong region or endpoint.
- DNS, routing, proxy, or TLS certificate failures.
- KMS key policies denying decryption of encrypted objects.
- S3-compatible endpoint failing required semantics.
- Bucket deleted, objects deleted, or object store compromised.

If the bucket and objects still exist, the first priority is restoring access. Never create a new bucket and boot the node with a new `NODE_ID`; doing so can start the node with an empty catalog while the real state remains in the old bucket.

### 7.2. Required Object Storage Semantics

InfluxDB 3 Core requires object storage to provide:

1. **Strong read-after-write:** `GET` immediately after a successful `PUT` must read the new object.
2. **Strong list-after-write:** `LIST` immediately after `PUT` must show the newly created key.
3. **Conditional PUT (PUT-if-not-exists):** concurrent creations of the same key must serialize, with only one succeeding.

S3 is the reference implementation Core is built and tested against. For MinIO or S3-compatible backends, verify these semantics per provider documentation and deployed version. A backend failing these guarantees can cause stale reads, node-state warnings, or catalog split-brain.

### 7.3. Checking S3 Permissions

InfluxDB 3 Core's S3 configuration docs list example permissions:

| Action | Resource | Purpose |
|---|---|---|
| `s3:GetBucketLocation` | Bucket ARN | Determine region |
| `s3:ListBucket` | Bucket ARN | List keys/objects |
| `s3:PutObject` | Bucket object ARN | Write objects |
| `s3:GetObject` | Bucket object ARN | Read objects |
| `s3:DeleteObject` | Bucket object ARN | Delete objects per lifecycle/cleanup |

Illustrative policy:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetBucketLocation", "s3:ListBucket"],
      "Resource": ["arn:aws:s3:::influxdb3-prod"]
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": ["arn:aws:s3:::influxdb3-prod/*"]
    }
  ]
}
~~~

This sample policy must be adapted to actual buckets, prefixes, roles, and security policies. If the bucket uses SSE-KMS, check permissions on the KMS key as well. In production, prefer IAM roles/instance profiles/workload identities over long-lived access keys.

### 7.4. Ordered Diagnostics

When Core logs object storage errors:

1. Verify whether the service is still running and which exact error logs report.
2. Check the effective cloud identity of the process/container.
3. Check credential expiration and role assumption.
4. Check region, bucket name, endpoint, and path-style/virtual-host settings if using S3-compatible storage.
5. Check DNS, routing, proxies, firewalls, and TLS chains.
6. Check bucket policies, IAM policies, and KMS permissions.
7. Test read/list/write against a separate canary prefix if verifying permissions.
8. Verify the production bucket and node namespace still exist.
9. Reinstate access on the same bucket/namespace and same `NODE_ID`.
10. Monitor logs, WAL flushes, queries, and writes once access recovers.

Never test `DeleteObject` permissions by deleting a real Parquet, WAL, or catalog object. If delete permission verification is needed, create a canary object under a dedicated test prefix and delete only that canary object.

Example checking identity and bucket listing via AWS CLI:

~~~bash
aws sts get-caller-identity
aws s3api head-bucket --bucket influxdb3-prod
aws s3 ls s3://influxdb3-prod/NODE_ID/
~~~

These commands check only basic access; they do not prove conditional PUT or consistency semantics. Never treat `aws s3 ls` success as complete validation for Core.

### 7.5. WAL Buffer and Write Backpressure in Core

By default, Core flushes the write buffer to WAL every second; writes awaiting WAL acknowledgement wait for persistence. `no_sync=true` allows earlier responses without waiting for WAL flushes, increasing data loss risk if the process or host fails before persistence. Never use this mode to work around an object-store outage.

Starting in InfluxDB 3.12, WAL buffered-write limits are enforced. When the buffer hits its cap, Core can return HTTP `429` indicating the WAL buffer is full and requesting a retry after a short delay. The current option name is `--wal-max-buffered-writes`; prior to 3.11 the legacy name was `--wal-max-write-buffer-size`.

During object storage access loss:

- Monitor write errors, WAL flushes, and object-store logs.
- Monitor `429` responses and client retries.
- Do not expand buffers unboundedly to mask access failures.
- Do not enable `no_sync` to bypass persistence errors.
- Throttle or pause producers per policy if backlogs threaten memory/capacity.
- Once access returns, verify WAL flushes and queryability before ramping load back up.

### 7.6. When Must Object Storage Be Restored?

Switch to restore only after confirming object state was actually lost, deleted, or corrupted; never restore merely because credentials were temporarily rejected.

InfluxDB 3 Core supports object-store versioning as a short-term safeguard. Documentation recommends considering a short window, typically 1–2 days, to recover a limited number of accidentally deleted/overwritten objects. Versioning does not replace periodic backups to a separate object store, especially if the primary store is compromised or many objects are deleted.

If restore is required:

1. Stop Core.
2. Select an independent backup and verify its manifest/checksums.
3. Prepare a clean or approved replacement target bucket/prefix.
4. Restore in order: checkpoint → catalog → WAL → dbs → snapshots.
5. Preserve exact `NODE_ID` layout.
6. Start the right node and verify recovery point.
7. Ensure old primary and new target never accept writes concurrently.

Example restoring from an S3 backup to a new target bucket. The node must be stopped; the destination bucket/prefix must be empty and verified. Never use `--delete` to wipe a production bucket:

~~~bash
NODE_ID="node-a"
BACKUP_BUCKET="influxdb3-backups"
BACKUP_PREFIX="drill-2026-12-07"
RESTORE_BUCKET="influxdb3-dr-restore"

 # 1. Restore catalog checkpoint first
aws s3 cp s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint s3://$RESTORE_BUCKET/$NODE_ID/_catalog_checkpoint

 # 2. Restore remaining components in exact order
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/ s3://$RESTORE_BUCKET/$NODE_ID/catalog/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/ s3://$RESTORE_BUCKET/$NODE_ID/wal/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/ s3://$RESTORE_BUCKET/$NODE_ID/dbs/
aws s3 sync s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/ s3://$RESTORE_BUCKET/$NODE_ID/snapshots/
~~~

Start Core with the same `NODE_ID` configured against the approved target bucket; verify catalog, WAL replay, and recovery point before allowing client writes. The commands above illustrate S3; for Azure Blob, GCS, MinIO, or local files, use the corresponding provider tools while maintaining the exact structure and restore order.

## 8. Three-Incident Drill Exercises

### 8.1. Scenario A — Compute Host Lost While Storage Survives

**Setup:** A lab environment with verified backups and separated volumes/object store.

**Fault injection:** Stop the lab VM or service and simulate an unbootable host. For Core on S3, leave the bucket online. For 1.x/2.x, keep data volumes intact if testing compute-only loss.

**Execution:**

- Record detection timestamp.
- Fence the old host.
- Build a new host with the exact version.
- Reattach volumes or configure Core to connect to the existing object store.
- Start exactly one instance.
- Run health, query, and write tests.
- Measure elapsed time until test clients succeed.

**PASS when:** historical data is readable, test ingest succeeds, metadata is accurate, and RPO/RTO meet targets.

### 8.2. Scenario B — Data Disk Lost

**Setup:** A lab VM with a dedicated data volume; verify backups live on separate storage.

**Fault injection:** Detach the lab volume or mount an unreadable test volume. Never pull physical drives or detach production volumes.

**Execution:**

- Identify affected meta/data/WAL or engine/Bolt/SQLite paths.
- Stop the service.
- Preserve any still-readable volumes.
- Provision a new volume.
- Restore the version-appropriate backup.
- Verify metadata and data.
- Document missing data relative to baseline.

**PASS when:** the instance runs on the new storage, query and write tests pass, and files from disparate timestamps are not mixed.

### 8.3. Scenario C — Object Storage Access Revoked

**Setup:** InfluxDB 3 Core lab using a test bucket and dedicated IAM role.

**Fault injection:** Temporarily revoke a required permission or apply a deny policy to the test role. Never alter production policies.

**Execution:**

- Confirm access errors in logs.
- Check role identity, endpoint, region, networking, and bucket policies.
- Restore permissions.
- Test read/list/write using a canary and check provider semantics.
- Confirm Core reads the catalog, flushes WAL, and serves queries.
- Confirm no other node shares the same `NODE_ID`.

**PASS when:** the original bucket and `NODE_ID` resume operation without unnecessary restore, pre-incident data remains queryable, and new writes are confirmed durable.

## 9. Recovery Decision Matrix

| Incident | Primary Storage Intact? | Priority Action | When to Restore Backup? |
|---|---|---|---|
| 1.x/2.x server lost, volumes intact | Yes | Stand up new host, mount exact volumes, restore configs | Volumes unusable or rebuild from backup needed |
| 1.x/2.x server and data disk lost | No | Restore CLI/portable backup onto clean host | Immediately upon verifying backup/version |
| Core compute host lost, S3 intact | Yes | Stand up new host, same `NODE_ID` and object-store config | Only if object state is corrupted/lost |
| Core local file store disk lost | No | Restore from independent object-store/file backup | When confirmed no usable local copy remains |
| Core credential/network outage | Yes, yet unreachable | Restore credentials/role/network on same namespace | Do not restore while objects remain intact |
| Core objects deleted/compromised | Untrusted | Use versioning or separate backup onto clean target | When exact object state cannot be recovered from primary |

## 10. Post-Recovery Verification

### 10.1. Checking Service and Storage

- Service/process runs the exact version.
- Health/readiness checks pass.
- Logs show no WAL, shard, catalog, permission, or object-storage errors.
- Data/meta/WAL paths are properly mounted.
- Object-store bucket, region, prefix, and `NODE_ID` match.
- Disk has sufficient free space; object store has proper permissions and consistency semantics.
- No zombie old process continues writing.

### 10.2. Checking Data and Metadata

Select at least three critical measurements/tables:

1. A continuously ingested metric.
2. A historical metric with long-running data.
3. A metric with critical tag cardinality or schema.

Verify:

- First/last timestamps.
- Data immediately before and after the recovery point.
- Sample values reconcilable with source logs.
- Databases/buckets, retention, and schemas.
- Users/tokens/authorizations.
- Critical tasks, dashboards, alerts, and datasources.

For InfluxDB 1.x, use InfluxQL and `SHOW SHARDS`. For InfluxDB 2.x, use CLI/API to inspect organizations/buckets and query with Flux/InfluxQL per config. For InfluxDB 3 Core, use SQL/APIs matching the active release.

### 10.3. Checking Ingest and Clients

- Run a test write to a dedicated measurement/database.
- Query back the newly written point.
- Verify timestamp precision and tags/fields.
- Start a Telegraf test agent with accurate token and URL.
- Confirm agent retry/buffer queues drop back to normal.
- Switch production clients only after confirming endpoint, permissions, and data.

### 10.4. Cutover and Closing the Incident

When switching to a new host:

1. Confirm the old host is fenced.
2. Designate one authoritative endpoint.
3. Update DNS/load balancers or service discovery.
4. Update client secrets/configs if needed.
5. Verify ingest and queries from one controlled real client.
6. Monitor errors, latency, WAL/buffers, and disk/object-store usage.
7. Record actual RPO/RTO and incident closure time.

Never bring back the old host sharing the same `NODE_ID`/volumes or production endpoint post-cutover without an explicit rejoin plan.

## 11. On-Call Summary Runbook

### On Server Loss

- [ ] Confirm service/host down.
- [ ] Fence old host.
- [ ] Verify whether volumes/object store remain intact.
- [ ] Choose storage remount vs. backup restore.
- [ ] Provision exact version/configs/credentials.
- [ ] Run query and write tests.
- [ ] Cut over clients and measure RTO/RPO.

### On Disk Loss

- [ ] Stop service.
- [ ] Record lost disks/paths.
- [ ] Preserve evidence and surviving healthy volumes.
- [ ] Assess metadata, engine, WAL, and object store.
- [ ] Restore synchronously from an appropriate backup.
- [ ] Check timestamps and data before/after the recovery point.
- [ ] Never splice states across multiple backup timestamps.

### On Object Storage Access Loss

- [ ] Do not create a new bucket/`NODE_ID`.
- [ ] Check IAM role, credentials, region, endpoint, DNS, TLS, and KMS.
- [ ] Test List/Get/Put/Delete per approved policy.
- [ ] Reinstate access on the same bucket/prefix.
- [ ] Watch WAL flushes and HTTP 429 on Core 3.12+.
- [ ] Query historical data and verify new writes.
- [ ] Restore only if object state is genuinely lost/corrupted.

## 12. Post-Drill Evidence and Reporting

Every drill must store a structured report:

| Field | Contents |
|---|---|
| Drill ID | Drill identifier |
| Scenario | Server loss / disk loss / object access loss |
| InfluxDB version | Exact edition and version |
| Start time | Simulation start timestamp |
| Detection time | Detection timestamp |
| Recovery start/end | Start and end timestamps of restore/failover |
| Backup ID | Backup used |
| Recovery point | Latest recoverable timestamp |
| RPO actual | Actual data loss window |
| RTO actual | Actual recovery duration |
| Validation | Queries, writes, metadata, permissions |
| Evidence | Logs, query outputs, checksums, screenshots |
| Result | PASS/FAIL/PARTIAL |
| Action items | Owner, due date, priority |

If RPO/RTO misses targets, create concrete action items: increase backup frequency, separate WAL/data disks, add infrastructure-layer storage replication, automate provisioning, move tokens off-host, or shorten IAM role provisioning time.

## 13. Common Mistakes During Drills

| Mistake | Why Dangerous | How to Avoid |
|---|---|---|
| Building new host without fencing old host | Two writers can write simultaneously | Fence before starting target |
| Attaching wrong data volume | Can open wrong DB or overwrite data | Verify volume ID, filesystem UUID, and mount |
| 1.x restore forgetting WAL/cache caveat | Actual RPO larger than expected | Measure recovery point after restore |
| 2.x full restore missing source admin/operator token | Restore may fail auth mid-way | Store secrets off-server and verify token hashing |
| Core using a new `NODE_ID` | May show empty state instead of historical data | Keep node identity matching object namespace |
| Core restore while node is running | State can be overwritten or corrupted | Stop node before copying objects |
| Core credential error triggers backup restore | Creates stale state and raises risk of losing recent writes | Fix access permissions first if objects remain intact |
| Checking only process running | Does not prove query/ingest works | Run query and write tests |
| Relying solely on object versioning | Insufficient when primary is compromised or many objects deleted | Schedule periodic backups to a separate bucket/account |
| Skipping KMS/DNS/region checks | Credentials may be valid yet objects remain unreadable | Verify the entire dependency path |

## 14. Exercises and Solutions

### Exercise 1 — Host Dead, Disks Intact

An InfluxDB 2.x host fails to boot, yet engine, Bolt, and SQLite volumes remain readable. What is the first course of action?

**Answer:** Fence the old host, build a new host with the exact version, stop the service, and attach the volumes and configs accurately. Restore a backup only if volumes are unusable or state is inconsistent.

### Exercise 2 — Loss of Disk Holding TSM

InfluxDB 1.13 loses its data disk while the meta disk survives. Should you create an empty data directory and start the server to preserve metadata?

**Answer:** Do not treat that as recovery. Preserve the meta disk and restore data from backup using a consistent workflow; verify databases/shards post-restore.

### Exercise 3 — WAL Disk Lost

A 1.x node places its WAL on a separate disk and that disk fails. Can you declare zero data loss because TSM data survives?

**Answer:** No. The WAL may hold writes not yet flushed to TSM. 1.x backups also skip WAL/cache, so measure the recovery point and document potential data loss.

### Exercise 4 — 1.x Backup Missing Newest Data

A portable backup completed yet lacks several final writes prior to host power loss. What is the most likely cause?

**Answer:** The backup utility skips the WAL and in-memory cache. Writes not yet flushed to shard data may be absent from the backup.

### Exercise 5 — InfluxDB 2.x Token Hashing

Full restore from an OSS 2.9+ backup lacks a plaintext operator token. What preparation is required?

**Answer:** Store the operator token in a secret manager prior to upgrading/backing up; use `influx` CLI v2.8.0+ and the `--operator-token` flag.

### Exercise 6 — Core Host Lost, S3 Intact

A Core node running on a VM is deleted, while the S3 bucket and objects remain untouched. Must all backups be copied into a new bucket?

**Answer:** Not necessarily. Build a new host using the exact `NODE_ID`, bucket, region, and credentials to reconnect to the existing object store; restore a backup only if object state was lost/corrupted.

### Exercise 7 — Core Local File Object Store

Core uses the `file` object store on the host's own data disk. That disk fails completely. Can host-only recovery be applied?

**Answer:** No. The data source was lost with the disk. Restore from an independent backup on separate storage.

### Exercise 8 — Revoked Credentials

Core logs report `AccessDenied`, yet an admin account can still list the bucket. Priority action?

**Answer:** Inspect the IAM role/credentials actually used by the Core process, bucket policies, and object-level permissions. Restore access on the same bucket/prefix; do not restore a backup yet.

### Exercise 9 — Wrong Region

S3 access keys are valid, yet Core cannot read a bucket in another region. What should be checked?

**Answer:** Check `AWS_DEFAULT_REGION`/`--aws-default-region`, bucket name, and endpoint. A mismatched default region can cause redirects or failed requests.

### Exercise 10 — WAL Buffer Full in Core 3.12

Object storage experiences prolonged access loss and Core returns HTTP 429. What does this mean?

**Answer:** Starting in 3.12, WAL buffered-write limits are enforced; once the buffer hits its cap, writes are temporarily rejected until flushes free capacity. Restore object access and retry in a controlled manner.

### Exercise 11 — Restoring Core While Node Runs

An operator copies catalog/WAL/Parquet into object storage while Core is still running. What is the risk?

**Answer:** Overwriting state while the process reads/writes can produce an inconsistent catalog/WAL/snapshot. Stop the right node before restoring.

### Exercise 12 — Using Versioning Instead of Backups

Primary S3 enables 1-day versioning, so operations drops periodic backups. Is this sound?

**Answer:** No. Versioning is a short-term safeguard for minor accidental updates/deletions; it does not replace independent backups when primary is compromised, corrupted, or suffers mass deletions.

### Exercise 13 — RPO Calculated from Cron

Backups run every 15 minutes. Can RPO always be declared as 15 minutes?

**Answer:** No. Verify the latest successful backup, actual recovery point, and WAL/cache/snapshot caveats of each generation.

### Exercise 14 — Process Running Yet Queries Error

After restore, the service reports `running` yet dashboard queries fail. Has the drill PASSED?

**Answer:** Not yet. Check readiness, catalog, permissions, datasources, databases/buckets, query language, and data within the time range.

### Exercise 15 — Two Nodes Sharing NODE_ID

An unfenced old host and a new host both start with the same `NODE_ID` on Core. What is the risk?

**Answer:** Two processes can mutate the same node namespace simultaneously; fence the old host and keep only one writer per node identity.

### Self-Check Questions

1. **What is RPO?** The maximum tolerable data loss window.
2. **What is RTO?** The maximum allowed time to restore service to defined criteria.
3. **What are the three failure domains in this lesson?** Host loss, disk loss, and object storage access loss.
4. **Does host loss mean data loss?** No; volumes/object stores may remain intact.
5. **Does InfluxDB OSS 1.13 support clustering?** No; cluster HA requires InfluxDB Enterprise.
6. **What are the three key paths of InfluxDB 1.x?** Meta, data, and WAL.
7. **Do 1.x backups copy WAL/cache?** No.
8. **Why can losing the WAL lose recent writes?** Writes un-flushed to TSM may still reside in the WAL.
9. **What does the InfluxDB 2.x engine path hold?** TSM data and WAL.
10. **What are the key 2.x metadata files?** Bolt and SQLite files along with related configs.
11. **What is the OSS 2.x backup command?** `influx backup`.
12. **What does 2.x full restore recover?** Time-series data and key-value metadata such as tokens, users, and dashboards.
13. **From which version is token hashing enabled by default?** OSS 2.9.0.
14. **What does full restore of a hashed-token backup require?** `influx` CLI v2.8.0+ and `--operator-token`.
15. **Where does InfluxDB 3 Core store data and metadata?** Object storage.
16. **Does Core have a built-in backup/restore CLI like 2.x?** No; it uses manual object-storage procedures.
17. **What is Core's backup order?** `snapshots`, `dbs`, `wal`, `catalog`, `catalog checkpoint`.
18. **What is Core's restore order?** `catalog checkpoint`, `catalog`, `WAL`, `dbs`, `snapshots`.
19. **What is the role of `NODE_ID`?** Namespaces node state inside object storage.
20. **If a Core host fails while S3 survives, how do you recover?** Stand up a new host and reconnect to the same bucket/`NODE_ID`.
21. **What if Core uses a local file object store on a failed disk?** Restore from an independent backup.
22. **What are the three mandatory object-store semantics?** Strong read-after-write, strong list-after-write, and conditional PUT.
23. **Why does a bad IAM policy break access even if the bucket exists?** The process lacks required list/get/put/delete object permissions.
24. **Why verify region and endpoint?** Requests may hit the wrong region or wrong S3-compatible endpoint.
25. **How do IAM roles beat long-lived access keys?** Fewer static secrets and platform-managed credential rotation.
26. **Does object versioning replace backups?** No.
27. **When does Core 3.12 return HTTP 429?** The WAL buffered-write limit reaches its cap and writes are temporarily rejected.
28. **Should `no_sync` be enabled to ride out an object-store outage?** No; it skips waiting for persistence and raises data-loss risk.
29. **Why avoid creating a new `NODE_ID` on a credential outage?** It can make the node see an empty state instead of the old data namespace.
30. **When must object storage be restored?** When object state is genuinely lost, deleted, or corrupted—not merely for temporary credential rejections.
31. **What are the prerequisites before restoring Core?** Stop the node, verify backup and target namespace, preserve object layout.
32. **Why not pair catalog from backup A with WAL from backup B?** Components must align consistently at the same recovery point.
33. **Why fence the old host?** Prevent two writers from writing simultaneously after failover.
34. **Is a `LIMIT 10` query enough to validate restore?** No; verify time ranges, metadata, schemas, and representative queries.
35. **When should DNS/clients be switched?** After queries, writes, metadata, and endpoints are verified.
36. **From where must RPO be measured?** From the newest actually recoverable data timestamp.
37. **When does RTO end?** Once the service meets defined query/ingest criteria, not just when the process runs.
38. **Is object-store access loss always data loss?** No; objects may be intact and merely lack permissions/connectivity.
39. **Why back up to a separate account/bucket?** Protects against primary compromise or accidental deletion.
40. **What evidence does a PASS drill require?** Backup ID, recovery point, query/write tests, logs, RPO/RTO, and isolation/cutover verification.

## 15. Official Reference Documentation

- [InfluxDB OSS 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/).
- [InfluxDB OSS 1.x — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/).
- [InfluxDB OSS 1.x — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/).
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/).
- [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/).
- [InfluxDB OSS 2.x — Token hashing](https://docs.influxdata.com/influxdb/v2/admin/tokens/token-hashing/).
- [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/).
- [InfluxDB 3 Core — Use Amazon S3 for object storage](https://docs.influxdata.com/influxdb3/core/object-storage/s3/).
- [InfluxDB 3 Core — Object storage requirements](https://docs.influxdata.com/influxdb3/core/object-storage/).
- [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — Write and WAL durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).

**Remember:** Host loss, disk loss, and object-store access loss are three distinct scenarios. When storage survives, prioritize recovering the host/volumes/credentials onto the same state; restore backups only when data is genuinely lost or corrupted. For 1.x, backups skip WAL/cache; for 2.x, protect both engine and metadata with CLI backups; for 3 Core, object storage is the primary data source and must retain exact `NODE_ID` and catalog/WAL/Parquet/snapshot structure. Close a drill only once queries, ingest, metadata, RPO, and RTO all have verified evidence.
