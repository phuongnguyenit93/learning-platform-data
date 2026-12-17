# Controlled Upgrades, Compatibility Checks, and Rollback Planning

> **Chapter: Deployment and Scaling.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. It establishes a safe InfluxDB upgrade workflow: identifying exact versions and deployment types, verifying application/data compatibility, backing up and test-restoring, rolling out in stages, verifying post-upgrade health, and preparing rollback plans. It distinguishes in-generation upgrades from migrations across InfluxDB 1.x, 2.x, and 3.x because the two carry very different risk profiles.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish binary upgrades, data migrations, edition changes, and storage engine changes.
2. Build an inventory of versions, editions, topologies, data paths, metadata paths, and configurations.
3. Read release notes and identify changes affecting data, APIs, queries, security, and operations.
4. Prepare consistent backups and test restores before modifying production.
5. Execute upgrades for InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core per official guidance.
6. Understand key compatibility milestones in InfluxDB 1.11, 2.9/2.10, 3.10, 3.11, and 3.12.
7. Distinguish upgrading InfluxDB 1.x to 2.x via migration tooling from standard binary replacements.
8. Distinguish migrating workloads to InfluxDB 3 from in-place upgrades.
9. Sequence rolling upgrades for InfluxDB 3 Enterprise clusters.
10. Define go/no-go gates and post-upgrade functional verification.
11. Design rollbacks grounded in backups, metadata/catalogs, and older-binary compatibility.
12. Evaluate RPO, RTO, and data written during the upgrade/rollback window.

## 2. Upgrades, Migrations, and Rollbacks Are Three Distinct Activities

Before planning, standardize terminology.

| Activity | Primary Change | Example |
|---|---|---|
| Patch/minor upgrade | Replacing binary within the same release line | InfluxDB 2.9.x to 2.10.x |
| Major/version-boundary upgrade | Replacing binary and potentially altering metadata schema or catalog | InfluxDB 3.9 to 3.10 |
| Data migration | Converting data models, resources, or data to another generation | v1 databases/retention policies to v2 buckets |
| Edition upgrade | Moving from Core to Enterprise or OSS to a commercial edition | InfluxDB 3 Core to 3 Enterprise |
| Storage-engine migration | Converting persisted storage data formats | Parquet to upgraded storage engine in Enterprise v3 |
| Rollback | Returning to pre-change state via a compatible procedure | Restoring backup/catalog and running old binary |

Never assume "reinstalling the old binary" constitutes a rollback. Older binaries may fail to read metadata, catalogs, or file formats upgraded by the new binary. Several migration steps are one-way; rolling back requires restoring both data and compatible metadata from pre-change backups.

### 2.1. In-Place Upgrades Within the Same Generation

For example, upgrading InfluxDB OSS 2.8 to 2.10 stays within the v2 line. Usually the workflow stops the service cleanly, swaps the binary or image, restarts, and verifies. However, the metadata store may migrate on first startup of the new binary. Always review release notes and downgrade constraints before letting a new binary open a production data directory.

### 2.2. Migrations Across Generations

Upgrading from InfluxDB 1.x to 2.x is not a simple binary swap. InfluxDB 1.x uses databases and retention policies; InfluxDB 2.x uses organizations and buckets. The `influxd upgrade` utility converts resources and data under a dedicated migration procedure.

Similarly, moving from InfluxDB 2.x to InfluxDB 3 is a workload migration project: inspect schemas, query languages, APIs, retention, tasks, dashboards, and applications. InfluxDB 3 provides partial v1/v2 API compatibility, yet Flux is not officially supported on InfluxDB 3; Flux queries must be rewritten to SQL or InfluxQL.

### 2.3. Rollback Must Be Designed Up Front

A rollback plan must answer:

- Can the old binary read data files and metadata after the upgrade?
- Must BoltDB, catalogs, or checkpoints be restored?
- Must the entire data directory be restored, or only metadata?
- Will data written after the upgrade be preserved, replayed, or accepted as lost?
- Who holds authority to trigger rollback and under what criteria?
- How long does restoration and traffic cutover take?

If these questions remain unanswered, the change is not production-ready.

## 3. Documenting Current State Before Any Change

Do not start by downloading the new binary. Build an inventory to know precisely what is running today.

### 3.1. Version and Edition Information

For InfluxDB 1.x/2.x:

```bash
influxd version
```

For InfluxDB 3 Core/Enterprise:

```bash
influxdb3 --version
```

In containerized environments, run the version command inside the live production container. Never rely solely on image tags in manifests, as running containers may still use an older digest.

Record:

- Full version and build.
- OSS vs. Enterprise.
- OS, CPU architecture, and installation method.
- Package, binary, Docker image, Helm chart, or managed service.
- Node count and each node's role/mode.
- Active storage engine/index type.
- Data, metadata, WAL, catalog, and plugin paths.
- Config files, environment variables, and secrets.
- Connected client libraries, Telegraf, Grafana, Kapacitor, Chronograf, and automation.

### 3.2. Capturing Active Runtime Configuration

Do not save only the config file. Settings may also come from environment variables, CLI flags, Docker Compose, systemd units, Kubernetes ConfigMaps/Secrets, or Helm values.

| Category | Examples to Record |
|---|---|
| Storage | data directory, WAL path, object store, bucket, catalog |
| Network | bind address, HTTP port, TLS, proxy |
| Authentication | users, tokens, roles, auth mode |
| Query | timeout, concurrency, query language, limits |
| Retention | database, retention policy, bucket, retention duration |
| Processing | continuous queries, tasks, Kapacitor tasks, Processing Engine plugins |
| Cluster | node ID, cluster ID, node mode, replication/consistency |
| Observability | health checks, metrics, logs, alert thresholds |

Store the inventory alongside the change record in secure configuration management. Never record plaintext tokens or passwords in change documents.

### 3.3. Identifying Data and Metadata Paths

A frequent mistake is backing up the wrong directory or backing up data files while omitting metadata.

- InfluxDB 1.x: metadata and shard data use separate structures; verify data/meta directories and back up with the proper utility.
- InfluxDB 2.x: verify engine path, BoltDB metadata path, configs, and token inventory.
- InfluxDB 3 Core/Enterprise: identify object-store prefixes, data directories, catalog snapshots/logs, and plugin directories.

Never guess catalog paths purely from the latest release docs. Especially in InfluxDB 3, catalog backup locations depend on the source version.

## 4. Compatibility Matrix to Verify

A server binary may start cleanly yet break applications if APIs, query languages, auth, or clients changed.

| Area | Verification Question |
|---|---|
| Data format | Can the new binary read current TSM/Parquet/catalog files? |
| Metadata schema | Are there BoltDB, SQLite, or catalog migrations? |
| Query language | Are InfluxQL, Flux, or SQL supported on the target? |
| HTTP API | Did endpoints, response shapes, status codes, or auth change? |
| Client libraries | Do installed client versions support the target server? |
| Telegraf | Are output plugins, TLS, tokens, and line protocol compatible? |
| Grafana | Are datasource plugins, query editors, and auth modes compatible? |
| Kapacitor/Chronograf | Are v1 integrations still needed post-migration? |
| Tasks/CQs | Do continuous queries, Flux tasks, or Processing Engine plugins need conversion? |
| Security | Did token hashing, TLS, mTLS, RBAC, or secret rotation change? |
| Metrics/logs | Did metric names, labels, health endpoints, or log formats change? |
| Deployment | Are systemd, Docker, Helm, StatefulSets, and termination timeouts compatible? |

### 4.1. Query Language Is a Critical Compatibility Gate

| Generation | Common Query Languages |
|---|---|
| InfluxDB 1.x | InfluxQL; some versions/editions support Flux when enabled |
| InfluxDB 2.x | Flux and InfluxQL |
| InfluxDB 3 Core/Enterprise | SQL and InfluxQL; Flux is not officially supported |

If dashboards or services depend on Flux, migrating to v3 requires cataloging queries to convert and validating results prior to cutover. v1/v2 compatibility APIs let you reuse certain client/write endpoints; they do not make Flux a supported query engine on v3.

### 4.2. Distinguishing API Compatibility from Full Compatibility

InfluxDB 3 supports:

- `/write` for certain v1 clients.
- `/api/v2/write` for v2 clients.
- `/query` for the v1 InfluxQL HTTP API.

These endpoints ease staged client transitions. You must still verify query languages, resource mappings, authentication, schema constraints, and every feature applications rely upon.

## 5. Standard Pre-Production Upgrade Workflow

### Step 1 — Lock Source, Target, and Upgrade Path

Document precisely:

- Source version.
- Target version.
- Edition and topology.
- Officially supported upgrade path.
- Mandatory intermediate versions if any.
- Metadata/data format change boundaries.
- New features that break compatibility with older binaries.

Never skip across multiple major/minor boundaries in one jump if docs require stepping incrementally.

### Step 2 — Read Release Notes and Upgrade Guides

Read release notes for every release between source and target. Look specifically for:

- Breaking changes.
- Data/catalog/metadata migrations.
- Deprecated or renamed options.
- Changed default values.
- Query/API/auth behavior changes.
- Storage engine and file formats.
- Cluster mixed-version compatibility.
- Downgrade/rollback limitations.

Incorporate workload-impacting items into the change plan. Do not skim only Features; major risks often hide in Bug fixes, Breaking changes, or Upgrade notes.

### Step 3 — Back Up and Test Restore

Pre-upgrade backups must include all data and metadata required to restore the source version.

- InfluxDB 1.x: use `influxd backup -portable` for portable backups on supported versions; save configs outside backups.
- InfluxDB 2.x: use the v2 backup/restore procedure; preserve engine data, metadata stores, configs, and required tokens.
- InfluxDB 3: back up object-store data/catalog per version guidance; across one-way catalog migrations, catalog backups are mandatory checkpoints.

Never treat a non-zero-byte backup file as proof of restorability. Test restoring into an isolated environment running the exact source version and verify queries.

### Step 4 — Rehearse in Staging

Staging should closely match production in:

- Version and edition.
- OS/CPU architecture.
- Storage engine and configuration.
- Representative dataset size.
- Clients, Telegraf, dashboards, and tasks.
- Cluster topology where applicable.

Run the upgrade against a restored backup or staging dataset. Record shutdown, startup, metadata migration, compaction/recovery, and query warm-up durations.

### Step 5 — Set Go/No-Go Criteria

| Criterion | PASS Condition |
|---|---|
| Backup | Backup complete, checksum valid, restore test passed |
| Compatibility | Critical clients/queries/APIs verified |
| Health | Server/nodes report healthy and ready |
| Data integrity | Measurements/tables, buckets, retention, and sample queries match |
| Write path | Telegraf/apps write cleanly without elevated errors |
| Query path | Dashboards/APIs return accurate results within latency thresholds |
| Alerts | Required alerts/tasks/continuous queries operate properly |
| Rollback | Old binary, compatible backup, designated owner, and timing verified |
| Operations | Logs, metrics, and dashboards remain observable |

If any mandatory gate fails, halt the change before touching production.

### Step 6 — Choose Change Window and Reduce Load

- Notify application/client owners.
- Pause heavy migration jobs or batch queries.
- Slow dashboard refresh rates to avoid request spikes.
- Shift ingest onto durable queues/buffers if necessary.
- Confirm spare disk/object-store space for migration, compaction, and WAL replay.
- Pick a low-traffic window with on-call engineering coverage.

### Step 7 — Clean Shutdown and Upgrade

Use the appropriate service manager/container/orchestrator. Wait for the process to stop cleanly and flush WALs before swapping binaries. Retain the old binary and captured configurations.

For systemd, verify `TimeoutStopSec` exceeds actual shutdown times. For Kubernetes, `terminationGracePeriodSeconds` must exceed observed WAL flush times; never let orchestrators send SIGKILL before shutdown finishes.

### Step 8 — Start, Verify, and Open Traffic

- Confirm the new version on the right nodes.
- Inspect migration/startup logs.
- Check health/readiness endpoints.
- In clusters, verify all nodes report the expected version and status.
- Run write/query smoke tests.
- Restore full traffic only once all go criteria pass.

## 6. Upgrading InfluxDB OSS 1.x

### 6.1. Upgrading Within the 1.x Line

OSS 1.11.x upgrade guidance instructs downloading and installing the target binary, then migrating customizations from the old config file into the new version's config file. Do not drop the old config file unchanged onto the new version without auditing renamed, removed, or added options.

Operational sequence:

1. Record version via `influxd version`.
2. Back up databases and metadata.
3. Back up `influxdb.conf`, environment variables, and service definitions.
4. Read target release notes.
5. Stop the service cleanly.
6. Install the new binary and migrate configuration.
7. Start up, inspect logs, and run representative queries.
8. Reopen client traffic only after verification.

### 6.2. Choosing inmem vs. TSI Index in 1.11.x

InfluxDB 1.11.x supports:

- `inmem`: in-memory index preserving legacy compatibility, suitable for small datasets where RAM is unconstrained.
- `tsi1`: Time Series Index, recommended for most production and high-cardinality datasets.

Upgrading the binary to 1.11.x does not automatically convert existing indexes to TSI. If migrating indexes, run a separate procedure after backing up:

1. Under `[data]`, set `index-version = "tsi1"` or environment variable `INFLUXDB_DATA_INDEX_VERSION=tsi1`.
2. Locate shard index directories under the data directory.
3. Remove old index directories per the official conversion guide.
4. Run `influx_inspect buildtsi` as the InfluxDB service user or ensure matching ownership/permissions.
5. Restart the service and monitor rebuild duration, RAM, query latency, and logs.

Never delete shard index directories just to "clean up space." That step belongs strictly to TSI conversion and requires backups, a change window, and a verification plan.

### 6.3. InfluxDB 1.x Downgrade Capabilities

OSS 1.x docs warn of compatibility-breaking changes between releases. For instance, downgrading from InfluxDB 1.3 or later to pre-1.3 versions is unsupported under standard downgrade workflows.

Therefore:

- Never plan rollbacks around simply reinstalling an older 1.x binary.
- Read release notes for both the source version and the target rollback version.
- Keep backups restorable by the target rollback version.
- When converting inmem to TSI, document index type and rebuild steps in the rollback plan.

For InfluxDB Enterprise clusters, follow the Enterprise upgrade guide and meta/data node sequencing; never apply standalone OSS runbooks to clusters.

## 7. Upgrading InfluxDB OSS 2.x

### 7.1. Minor Upgrades Within the 2.x Line

Example upgrading InfluxDB OSS 2.x to 2.10:

1. Record current version and configuration.
2. Back up the data engine and metadata store.
3. Verify clients, Flux scripts, tasks, APIs, and plugins.
4. Stop the service cleanly.
5. Install the pinned target binary/image.
6. Start up and watch migration logs.
7. Verify `/health`, `/ready`, writes, queries, tasks, and dashboards.

In Docker, pin exact tags like `influxdb:2.10.1` instead of floating tags. Preserve existing volume mounts and verified BoltDB/engine paths.

### 7.2. Token Hashing Starting in InfluxDB 2.9.0

This is a security compatibility change directly affecting rollbacks.

- InfluxDB 2.8.x supports token hashing, disabled by default.
- InfluxDB 2.9.0+ enables token hashing by default.
- When 2.9.0 boots with hashing enabled, legacy plaintext tokens are converted to hashes.
- Once converted, original token strings cannot be recovered from the metadata store.

Before the first 2.9.0 startup:

1. Export/record all plaintext tokens still needed, especially the operator token.
2. Audit secret stores, Telegraf, Grafana, automation, and backup restore scripts.
3. If downgrading to 2.7.x or older might be required, decide upfront whether to disable hashing before migration.
4. Document this decision in the change record.

To preserve downgrade compatibility to 2.7 or earlier, docs permit opting out via:

```bash
influxd --use-hashed-tokens=false
```

Or setting `INFLUXD_USE_HASHED_TOKENS=false`. Disabling hashing after tokens have already been hashed does not restore lost plaintext tokens.

Backups taken from instances with token hashing enabled do not store plaintext operator tokens. When running a full restore with CLI 2.8.0+, supply the saved operator token via `--operator-token`; without it, the CLI cannot authenticate post-restore requests.

If hashing ran and you downgrade to 2.7 or earlier, schema downgrade may delete hashed tokens. You will need to recreate tokens and update clients/secrets—do not assume a transparent rollback.

### 7.3. Downgrading Within the 2.x Line

InfluxDB 2.10 provides `influxd downgrade` to revert metadata schemas to older 2.x versions. Documentation example:

```bash
influxd downgrade 2.0
```

This command must be run using the new binary before installing the older binary. Afterward, install the older target version and start up.

BoltDB metadata stores are not guaranteed to be automatically backward-compatible. If an older binary opens metadata migrated to a newer schema, startup migration errors can occur. The downgrade command addresses metadata schemas within supported boundaries; it does not replace full backups or guarantee every data/API change is reversible.

When rolling back, prefer restoring the pre-upgrade backup to an isolated data path, verifying it, and cutting traffic over.

## 8. Moving from InfluxDB 1.x to 2.x Is a Migration

InfluxDB 1.x uses databases and retention policies; InfluxDB 2.x uses organizations and buckets. Use `influxd upgrade` per the migration guide rather than treating this as a minor binary upgrade.

Command pattern example:

```bash
influxd upgrade \
  --config-file /etc/influxdb/influxdb.conf \
  --engine-path /var/lib/influxdb2/engine \
  --bolt-path /var/lib/influxdb2/influxd.bolt \
  --org telemetry \
  --bucket primary
```

Replace paths and organization/bucket names with your actual settings. Before running:

- Take a full InfluxDB 1.x backup.
- Confirm which databases and retention policies must migrate.
- Define how databases/retention policies map to buckets.
- Audit continuous queries and how to convert them to tasks/Flux if needed.
- Review unsupported v1 options; the tool may flag options not migrated.
- Test the migration on a restored staging copy.
- Validate queries and applications post-migration.

Never delete or overwrite the original v1 instance immediately after migration. Keep the source isolated/read-only per plan until v2 data and workloads are verified.

## 9. InfluxDB 3 Core and Enterprise: Upgrades by Catalog/Data Format

InfluxDB 3 uses DataFusion and Parquet/object storage, introducing catalog boundaries that older binaries cannot read once migrated.

### 9.1. Verify Version and Release Notes

Run:

```bash
influxdb3 --version
```

Before upgrading, review release notes for every version from source to target. Pay close attention to catalog formats, feature levels, storage engines, query behavior, WALs, metrics, and node modes.

### 9.2. One-Way Boundary When Upgrading to 3.10

On first startup of InfluxDB 3.10, the server automatically migrates the on-disk catalog from format v2 to v3. Binaries 3.9.x and older cannot read the new catalog and cannot boot against it.

Pre-upgrade catalog backups must match the source version:

| Source Version | Catalog Paths to Back Up Before Upgrading to 3.10 |
|---|---|
| 3.4.0 and newer | `{prefix}/catalog/v2/logs/` and `{prefix}/catalog/v2/snapshot` |
| Prior to 3.4.0 | `{prefix}/catalogs/` and `{prefix}/_catalog_checkpoint` |

On 3.4.0+ clusters, leftover `catalogs/` and `_catalog_checkpoint` paths from older catalogs may remain; they are not valid rollback sources for the current catalog. Never pick backup paths based solely on which directories exist; follow the exact source version's guidance.

If the cluster already uses the upgraded storage engine, data written in `.pt` file format is also unreadable by 3.9.x binaries. Thus, beyond catalog backups, ensure compatibility plans for storage engine data and test full restores in isolation.

### 9.3. One-Way Boundary When Upgrading to 3.12

InfluxDB 3.12 adds a catalog record type unreadable by 3.11.x binaries. Once the feature level commits, 3.11.x binaries refuse to open the catalog.

- On a single node, the feature level commits on first startup of 3.12.
- On a cluster, the feature level commits once all running nodes are on 3.12.
- This applies even if workloads use none of the new features.

Before upgrading to 3.12, back up all of `{prefix}/catalog/`, including catalog snapshots and logs under `catalog/v3/`. Restoring the point-in-time catalog backup is mandatory to revert to 3.11.x.

Never begin the upgrade without a verified catalog backup and a rehearsed restore runbook.

### 9.4. Behavioral Changes to Review in 3.12

Beyond catalog compatibility, InfluxDB 3.12 alters defaults that can affect production:

| Change | Impact to Check |
|---|---|
| `--max-concurrent-queries` has a finite cap | Excess queries queue for slots instead of running immediately; p95 latency and queuing may change |
| `--wal-max-buffered-writes` is enforced | When WAL buffers fill, writes may return HTTP 429 until buffers drain |
| HTTP and gRPC request metrics separated | Dashboards summing the old combined metric families may read lower after upgrade |
| path/method_path labels use route templates | Panels filtering on literal URLs need updates |
| Upgraded storage engine enforces hard file-cache limits | Queries exceeding budget may error instead of using extra RAM |
| Nodes without query mode reject data queries | Routing endpoints must target query-enabled node modes |

This underscores why post-upgrade testing must verify client retries, alerts, query concurrency, and monitoring dashboards—not just server startup.

### 9.5. Storage Engine Upgrades Are a Separate Migration

In InfluxDB 3 Enterprise, the upgraded storage engine is the default for new clusters in current releases. Older Parquet clusters stay on Parquet until running the storage engine upgrade procedure with `--upgrade-pacha-tree`.

Distinguish:

- Binary upgrades to a new version.
- Catalog format migrations.
- Storage engine conversion from Parquet to the upgraded storage engine.

These are distinct changes with different risks and rollback criteria. Never include `--upgrade-pacha-tree` in routine upgrade commands unless the change plan explicitly covers storage migration. Once the catalog enters upgraded/migrating mode, the cluster must continue running the upgraded storage engine per persisted mode; you cannot revert simply by swapping binaries or dropping the flag.


## 10. Rolling Upgrades for InfluxDB 3 Enterprise Clusters

### 10.1. From 3.10 Onward: Node Ordering

When upgrading from 3.10+, documentation recommends upgrading nodes that read another node's output before nodes that write it:

1. Query nodes.
2. Process nodes.
3. Compactor nodes.
4. Ingest nodes.

Within each mode, upgrade one node at a time so peers continue serving. If a node runs ingest combined with query or process, it both reads and writes files; upgrade combined nodes sequentially together or stop them together if release notes announce file-format changes.

### 10.2. From 3.9 or Older to 3.10+: Not Rolling

This is a special boundary. Upgrading to 3.10 migrates the catalog, and 3.9 and older binaries cannot read the new catalog.

Procedure:

1. Back up catalog and data per source guidance.
2. Stop all cluster nodes.
3. Install the target version across all nodes.
4. Preserve cluster IDs and node IDs.
5. Start the cluster following the release's upgrade runbook.
6. Verify all nodes and the catalog before opening traffic.

Never upgrade one node while leaving older nodes running once the catalog migrates. That is not a safe rolling upgrade path.

### 10.3. Helm and StatefulSets

The InfluxDB 3 Enterprise Helm chart shares a single chart-wide image tag while running modes in separate StatefulSets. A plain `helm upgrade` can roll out all modes simultaneously without enforcing the recommended order.

Use `updateStrategy.rollingUpdate.partition` to hold downstream StatefulSets back, then advance each mode in order. Wait for rollout completion and health in each tier before advancing to the next.

Key rules:

- Use StatefulSets for stable pod identity.
- Preserve existing node IDs across restarts.
- Never run `influxdb3 remove node` in upgrade playbooks; removal deletes catalog entries and object-store files.
- Set `terminationGracePeriodSeconds` higher than actual shutdown/WAL flush times.
- With systemd, set `TimeoutStopSec` high enough; docs illustrate `300` seconds, though you should measure under real workload.
- Verify each node is healthy before upgrading the next.

### 10.4. Helm Rollback Does Not Undo Catalog Migrations

`helm rollback` only reverts image tags and release configuration. It does not reverse catalog migrations already performed by the new binary. If the catalog moved to a format unreadable by the older binary, rolled-back pods may crash-loop.

To roll back across a one-way catalog boundary, restore catalog objects from pre-upgrade backups and restore compatible data/storage states. Never treat `helm rollback` as a catalog recovery plan.

## 11. Upgrading InfluxDB 3 Core to Enterprise

InfluxDB 3 Core and Enterprise share compatible data/plugins; documentation allows upgrading without data migration. However, this is an edition transition with catalog modifications.

Before upgrading:

1. Back up the data directory.
2. Record `--data-dir`, `--object-store`, `--plugin-dir`, and startup flags.
3. Record tokens, plugins, triggers, and service configs.
4. Install Enterprise per official instructions using your prepared data/config.
5. Verify catalogs, plugins, and queries after upgrading.

**Downgrading from Enterprise back to Core is unsupported.** Enterprise introduces catalog changes incompatible with Core. Returning to Core requires restoring a backup created prior to the edition upgrade. Never reinstall the Core binary over a data directory migrated by Enterprise.

## 12. Migrating from InfluxDB 2.x to InfluxDB 3

Never attempt to "upgrade in place" from v2 to v3 by swapping binaries. This is a data/workload migration requiring separate evaluation.

### 12.1. Validate the Reason for Migrating

InfluxDB 2 OSS remains appropriate if workloads rely on Flux and current v2 capabilities. Move to v3 only for concrete requirements such as SQL, object storage, v3 cardinality handling, Processing Engine, or Enterprise multi-node HA.

Never migrate merely because a newer major version exists.

### 12.2. Audit Queries and APIs

- Rewrite Flux scripts to SQL or InfluxQL; Flux is not officially supported on InfluxDB 3.
- Verify `/api/v2/write` if reusing v2 write clients.
- Check database/bucket mappings and authentication.
- Confirm schemas, tag/field naming, and retention behavior.
- Test query outputs, timezones, null/missing values, and aggregation semantics.

### 12.3. Phased Migration

Safe sequence:

1. Inventory organizations, buckets, tokens, tasks, and queries.
2. Back up source data.
3. Provision the InfluxDB 3 target and schemas.
4. Test migrating a small dataset.
5. Compare record counts, time ranges, tags/fields, and query results.
6. Migrate workloads by application group.
7. Keep the old source running during reconciliation.
8. Cut over clients after confirming writes and queries.
9. Keep a fallback plan to revert endpoints and replay incremental data.

Compatibility APIs reduce client code churn, but do not automatically migrate tasks, dashboards, authorization, or query languages.

## 13. Rollback Plans by Generation

Rollback plans must specify exact triggers, backup sources, and operational steps.

| Source / Target | Primary Risk | Rollback Requirement |
|---|---|---|
| InfluxDB 1.x minor | Config/index changes; unsupported downgrade boundaries | Compatible backup restore; read release notes; from 1.3+ cannot downgrade pre-1.3 per docs |
| InfluxDB 1.11 inmem → TSI | Shard index directories rebuilt | Keep backups and know how to revert index type; binary swap alone fails |
| InfluxDB 2.x minor | BoltDB metadata schema migration | Run `influxd downgrade` where supported or restore full pre-upgrade backup |
| InfluxDB 2.9 token hashing | Plaintext tokens lost; downgrade <=2.7 may wipe tokens | Record tokens before hashing; if already hashed, prepare to reissue tokens |
| InfluxDB 3.10 | Catalog v2 → v3; binaries <=3.9 cannot read new catalog | Back up catalog at exact source paths and restore compatible storage artifacts |
| InfluxDB 3.12 | Feature-level records unreadable by 3.11 | Back up entire catalog pre-upgrade; restore catalog to revert |
| InfluxDB 3 Core → Enterprise | Enterprise catalog incompatible with Core | Restore pre-edition-upgrade backup |
| InfluxDB 3 Enterprise storage-engine upgrade | File formats and persisted storage mode altered | Tested data/catalog backup and rollback procedure; binary downgrade alone fails |

### 13.1. General Rollback Procedure

When triggering rollback:

1. Stop or drain write traffic to the new instance.
2. Record the cutover timestamp and post-upgrade writes.
3. Preserve logs, metrics, and broken data directories/object-store state for investigation.
4. Isolate the new instance to stop further writes.
5. Restore the pre-upgrade backup to an isolated target or fresh data path.
6. Install the source binary/edition compatible with the backup.
7. Restore version-matched metadata/catalog/checkpoints.
8. Start on an isolated network and verify health, data, queries, and auth.
9. Decide how to replay writes captured after the backup timestamp.
10. Switch clients/load balancers back to the restored endpoint.
11. Monitor write errors, query latency, data gaps, and alerts.

Never run two instances accepting writes for the same workload simultaneously without anti-split-brain controls and reconciliation. If post-cutover writes cannot be replayed, report the exact RPO impact clearly.

### 13.2. Rollback Is Not "Copying Old Files Over New Files"

Never copy individual TSM, Parquet, BoltDB, or catalog files onto a live instance. Metadata and data files must belong to the same consistent snapshot/version. Follow official restore procedures against proper data paths while preserving the failed state for post-mortem if restore hits errors.

## 14. Controlled Upgrade Runbook

Use this template as a change plan for a single node or cluster after substituting version-specific steps.

### Pre-Change

- [ ] Identified source/target versions, edition, and topology.
- [ ] Read release notes and upgrade guides.
- [ ] Identified catalog/metadata/storage migrations.
- [ ] Verified backups and restore tests.
- [ ] Saved configurations, secrets, tokens, and startup flags.
- [ ] Audited clients, Telegraf, Grafana, Kapacitor, tasks, and queries.
- [ ] Rehearsed in staging.
- [ ] Defined SLOs, go/no-go gates, and rollback owner.
- [ ] Announced change window and prepared traffic draining.

### During Change

- [ ] Recorded final pre-upgrade version.
- [ ] Drained or buffered writes.
- [ ] Stopped cleanly and waited for WAL flushes.
- [ ] Installed pinned target binary/image.
- [ ] Preserved exact data paths, metadata paths, node IDs, and cluster IDs.
- [ ] Started in supported sequence.
- [ ] Monitored startup logs and migration progress.
- [ ] Verified health/readiness endpoints.
- [ ] Passed write/query smoke tests.
- [ ] Reopened traffic only after all gates PASS.

### Post-Change

- [ ] Confirmed version across all nodes.
- [ ] Verified databases/buckets, retention, and schemas.
- [ ] Verified representative queries and fresh data.
- [ ] Verified tokens/auth/TLS.
- [ ] Verified Telegraf writes and tasks/alerts.
- [ ] Checked metrics/logging dashboards.
- [ ] Compared p95/p99 latency, ingest rates, and error rates.
- [ ] Monitored compaction/WAL/object storage.
- [ ] Retained pre-upgrade backups through the full rollback window.
- [ ] Documented outcomes and closed change.

## 15. Practical Walkthrough: Upgrading InfluxDB 2.8 to 2.10

Suppose a server runs InfluxDB OSS 2.8 with Flux tasks and Telegraf, and operations plans to upgrade to 2.10.

### 15.1. Pre-Upgrade Assessment

- Record version and engine/BoltDB paths.
- Take a full backup and test restoring to staging.
- Audit Flux scripts, tasks, and client libraries.
- Inventory plaintext tokens that must be retained.
- Decide whether downgrading to 2.7 or earlier must stay possible.

Because upgrading from 2.8 to 2.10 crosses 2.9 token hashing, decide on token hashing before booting any version with hashing enabled by default. To preserve downgrade to <=2.7, keep hashing disabled prior to migration; if enabling hashing, plan to reissue tokens if reverting to <=2.7.

### 15.2. Executing the Upgrade

Docker example with pinned image:

```yaml
services:
  influxdb:
    image: influxdb:2.10.1
    volumes:
      - influxdb-data:/var/lib/influxdb2
```

Keep existing volume mounts and all environment/config settings intact. Stop the container cleanly, update the image tag, start up, and inspect migration logs.

### 15.3. Verification

- `/health` and `/ready` return expected status codes.
- Telegraf writes new metrics cleanly.
- Flux tasks execute successfully.
- Dashboards read historical and new data accurately.
- Application tokens continue authenticating.
- Backup/restore test succeeds on the target version.

### 15.4. If Rollback Is Needed

If the metadata schema already migrated, run the supported downgrade command using the new binary before swapping back to the old binary, or restore the full pre-upgrade backup. If token hashing ran and the rollback target is <=2.7, reissue tokens and update clients—do not expect old plaintext tokens to reappear.

## 16. Practical Walkthrough: Upgrading InfluxDB 3 Enterprise 3.11 to 3.12

Suppose a cluster runs query, process, compactor, and ingest nodes. This upgrade crosses a catalog feature-level boundary.

### 16.1. Pre-Upgrade

1. Confirm version on every node.
2. Read 3.12 release notes.
3. Back up the entire catalog under `{prefix}/catalog/`, including snapshots and logs in `catalog/v3/`.
4. Back up data/object-store state per DR policy.
5. Baseline current query concurrency, WAL buffers, HTTP/gRPC metrics, and labels.
6. Verify node modes, node IDs, and cluster ID.
7. Validate rollback by test-restoring backups in staging.

### 16.2. Rolling Upgrade from 3.10 Onward

Sequence:

1. Query nodes.
2. Process nodes.
3. Compactor nodes.
4. Ingest nodes.

Upgrade one node per group, wait for it to report healthy, and verify it re-registers with its original node ID before advancing. With Helm, step StatefulSet partitions to enforce the exact order; never run a plain helm upgrade if it updates every mode at once.

### 16.3. Post-Upgrade Verification

- All nodes report 3.12 and running status.
- Catalog feature level committed.
- Queries and ingest operate cleanly.
- Clients handle HTTP 429 if WAL buffer caps are hit.
- Dashboards updated for new query concurrency and metric labels.
- Query latency/queues and write rates stay within thresholds.
- Processing Engine plugins and compaction run as configured.

### 16.4. Rollback Conditions

Once the 3.12 catalog feature level commits, 3.11 binaries cannot open the catalog. A Helm image tag rollback alone will fail. Reverting to 3.11 requires restoring the pre-upgrade catalog backup and compatible data state. Never treat a 3.11 rollback as viable without a verified catalog backup.

## 17. Common Upgrade Failures

| Symptom | Cause | Resolution |
|---|---|---|
| Old binary refuses to start after upgrade | Metadata/catalog migrated to newer schema | Restore compatible metadata/catalog backup |
| InfluxDB 1.11 startup slows dramatically | TSI index rebuild or wrong permissions | Inspect buildtsi, shard indexes, and ownership |
| Clients lose tokens after v2 downgrade | Token hashing and schema downgrade | Reissue tokens and update secret stores/clients |
| Flux queries fail on v3 | Flux is not officially supported | Rewrite queries to SQL or InfluxQL |
| 1.x databases/RPs missing as expected in v2 | Bucket migration mapping or unsupported options | Check `influxd upgrade` logs and mappings |
| v3.10 old nodes crash after new node starts | One-way catalog migration completed | Upgrade all nodes using stop-all/start-all sequence |
| v3 cluster node fails to re-register | Node ID changed on restart | Pin stable node IDs via StatefulSets |
| Long WAL replay | Node received SIGKILL before WAL flush | Raise termination grace / TimeoutStopSec |
| Helm rollback still crash-loops | Image tag reverted while catalog did not | Restore matching catalog backup |
| Dashboard metrics drop after v3.12 | HTTP/gRPC metric families separated | Update PromQL queries/dashboards and labels |
| Writes return 429 after v3.12 | WAL buffer limit now enforced | Check backpressure, buffer drain, and client retries |
| Queries wait longer after v3.12 | max-concurrent-queries now has finite default | Benchmark and tune concurrency for workload |

## 18. Final Production Checklist

### Compatibility

- [ ] Identified exact source and target versions.
- [ ] Read release notes for all intermediate and target releases.
- [ ] Checked data formats, metadata schemas, and catalog migrations.
- [ ] Checked APIs, query languages, clients, and Telegraf.
- [ ] Checked tokens, auth, TLS, roles, and secrets.
- [ ] Checked tasks, CQs, Kapacitor, and Processing Engine plugins.
- [ ] Identified default changes and metrics/alert impacts.

### Backup and Rollback

- [ ] Data and metadata backed up prior to upgrade.
- [ ] Backups checksum-verified and restore-tested in staging.
- [ ] Catalog backed up at exact source-version paths if using InfluxDB 3.
- [ ] Verified whether older binaries can read post-upgrade metadata/data formats.
- [ ] Assigned rollback owner and go/no-go triggers.
- [ ] Documented replay plan for writes arriving after backup timestamp.
- [ ] Not relying on helm rollback to undo catalog migrations.
- [ ] Pre-upgrade backups retained for the entire rollback window.

### Execution

- [ ] Scheduled change window and notified client owners.
- [ ] Write/query loads drained or buffered where required.
- [ ] Clean shutdown and WAL flush completed.
- [ ] Target image/binary pinned to exact version.
- [ ] Configs, volumes, node IDs, and cluster ID preserved.
- [ ] Cluster upgraded in the proper mode sequence.
- [ ] Health/readiness and smoke tests PASS.

### Post-Upgrade

- [ ] Exact version verified across all nodes.
- [ ] Historical and newly written data queryable.
- [ ] Telegraf/application writes succeed.
- [ ] Dashboards, tasks, and alerts functional.
- [ ] Latency, throughput, errors, and resource usage within bounds.
- [ ] Logs clear of migration/compatibility errors.
- [ ] Actual RPO/RTO and change outcome documented.

## 19. Version Scope and Key Compatibility Milestones

| Version / Milestone | Key Takeaway |
|---|---|
| InfluxDB 1.3+ | OSS docs warn against downgrading below 1.3 via normal downgrade steps |
| InfluxDB 1.11.x | Offers inmem and TSI; TSI recommended for high cardinality; conversion requires buildtsi |
| InfluxDB 2.8.x | Token hashing available, disabled by default |
| InfluxDB 2.9.0+ | Token hashing enabled by default; capture plaintext tokens before startup if needed |
| InfluxDB 2.10 | Minor upgrade from 2.x; metadata downgrade via influxd downgrade per guide |
| InfluxDB 1.x → 2.10 | Use influxd upgrade; migrates databases/RPs to buckets |
| InfluxDB 3.10 | Catalog v2→v3; binaries 3.9.x and older cannot read new catalog |
| InfluxDB 3.11+ | Upgraded storage engine default for new clusters; legacy Parquet clusters switch only via storage-engine upgrade |
| InfluxDB 3.12 | Catalog record/feature level incompatible with 3.11.x; back up catalog before upgrading |
| InfluxDB 3 Enterprise multi-node | Rolling upgrade depends on version; from 3.10+ upgrade query, process, compactor, ingest |

These milestones are boundaries explicitly documented by InfluxData; they do not replace the target release's compatibility matrix. Always verify exact patch/build versions and active configurations before upgrading production.

## 20. Conclusion

Safe InfluxDB upgrades start with inventory, release notes, a compatibility matrix, and restore-tested backups. Binary upgrades within one generation differ fundamentally from cross-generation migrations; edition changes and storage engine upgrades introduce their own one-way boundaries. Never treat reinstalling an old binary or running `helm rollback` as a complete rollback plan.

Pay special attention to TSI rebuilds in InfluxDB 1.11, default token hashing from InfluxDB 2.9, one-way catalog migration in InfluxDB 3.10, and the catalog feature level in 3.12. For Enterprise clusters, follow the exact rolling upgrade path and node ordering; when crossing catalog boundaries that disallow mixed versions, stop and upgrade all nodes together per procedure. Close a change only after verifying data, queries, writes, auth, dashboards, alerts, and rollback readiness.

## Official InfluxData References

1. InfluxDB OSS 1 — Upgrade to InfluxDB 1.11.x, config migration, TSI and downgrade limitations: https://docs.influxdata.com/influxdb/v1/administration/upgrading/
2. InfluxDB OSS 1 — Release notes and compatibility: https://docs.influxdata.com/influxdb/v1/about_the_project/release-notes/
3. InfluxDB OSS 2 — Upgrade InfluxDB and migration paths: https://docs.influxdata.com/influxdb/v2/install/upgrade/
4. InfluxDB OSS 2 — Upgrade from 2.x to 2.10: https://docs.influxdata.com/influxdb/v2/install/upgrade/v2-to-v2/
5. InfluxDB OSS 2 — influxd upgrade from v1 to v2: https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/upgrade/
6. InfluxDB OSS 2 — Downgrade and metadata schema procedure: https://docs.influxdata.com/influxdb/v2/upgrade/downgrade/
7. InfluxDB OSS 2 — API token hashing and downgrade considerations: https://docs.influxdata.com/influxdb/v2/admin/tokens/
8. InfluxDB 3 Core — Upgrade guide and catalog compatibility: https://docs.influxdata.com/influxdb3/core/admin/upgrade/
9. InfluxDB 3 Enterprise — Upgrade guide, mixed-version clusters and rolling upgrade order: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/
10. InfluxDB 3 Core — Release notes and catalog/storage-engine changes: https://docs.influxdata.com/influxdb3/core/release-notes/
11. InfluxDB 3 Enterprise — Release notes and storage engine upgrade: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
12. InfluxDB 3 Enterprise — Upgrade from Core and downgrade limitation: https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/
13. InfluxDB 3 — Product selection and migration decision guide: https://docs.influxdata.com/influxdb3/which-influxdb-3/
14. InfluxDB 3 Enterprise — Compatibility APIs for v1/v2 clients: https://docs.influxdata.com/influxdb3/enterprise/get-started/migrate-from-influxdb-v1-v2/
