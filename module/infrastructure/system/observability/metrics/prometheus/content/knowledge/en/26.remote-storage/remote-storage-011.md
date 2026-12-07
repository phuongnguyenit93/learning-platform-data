# Distinguishing `remote_write` From Full Backups or Syncing Two Prometheus Servers

An operations team configures **`remote_write`** from Prometheus A to an endpoint on server B and concludes: "We now have a full backup; if A crashes, B will seamlessly take over with zero metric loss." That bundles **three distinct assumptions**, none of which is guaranteed by a **`remote_write`** block alone.

**`remote_write`** forwards collected time series data to a protocol-compatible receiver. **TSDB backup** produces a recoverable restore point retained, copied, and verified via drills. **High availability (HA)** deploys independent Prometheus instances or a backend supporting replicas/failover so monitoring survives faults. These mechanisms complement one another, **never replace one another**.

This lesson belongs to the **Remote Storage** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The module spans pull scraping, service discovery and relabeling, PromQL queries, recording/alerting rules, local TSDB storage, Grafana integration, and performance/cardinality management. Here we dive into the boundary between **outbound metric streaming**, **restore completeness**, **query continuity across two Prometheus servers**, and verifying RPO/RTO in practice.

**Learning Objectives**

1. Trace the **`scrape → local TSDB/WAL → remote_write queue/shards → receiver`** path and pinpoint where data loss can happen.
2. Contrast **`remote_write`**, **snapshots/backups**, **two HA Prometheus servers scraping identical targets**, **`remote_read`**, **federation**, and **agent mode**.
3. Explain why `remote_write` traffic **does not include full local TSDB files, WALs, Prometheus configs, rule files, alert state, or dashboards**.
4. Understand retries/backoff, queue backpressure, WAL retention horizon, sample loss after prolonged outages, selective forwarding, and protocol compatibility.
5. Design **`external_labels`** and replica labels so two senders neither collide nor double-count series.
6. Combine **local HA + long-term remote storage + verified backups** tailored to actual RPO/RTO requirements.
7. Diagnose scenarios involving a crashed Prometheus, slow receiver, empty remote dashboards, receiver rejections, or truncated WALs.
8. Use self-metrics, PromQL, labs, and checklists to prove what is genuinely protected—never equating **HTTP 2xx**, **remote backlog = 0**, or **`up = 1`** with a complete backup.

## 1. Three Different Questions: Forwarding Data, Recovery, and HA

### 1.1. "I Want Historical Metrics Stored Centrally"

Need: multiple local Prometheus instances push samples to a shared backend for long-term querying when local retention is shorter than reporting needs.

Solution: **`remote_write`** from each Prometheus server to a remote storage system owning independent **reception, retention, query APIs, scalability, and data protection policies**. It solves post-ingestion metric shipping without cloning local TSDB directories.

### 1.2. "I Want to Recover a Failed Prometheus Server"

Need: restore local state at a point in time, preserve configurations, and operate under a repeatable, tested recovery plan.

Solution: **proper TSDB snapshots/backups**, paired with separate backups for configuration files, rule files, certificates/secrets, and deployment manifests per policy. You need copies **outside the failed node/volume**, checksum integrity checks, retention policies, restore drills, and plans for samples newer than the snapshot.

Enabling `remote_write` alone never provides restorable backup files capable of reconstructing an identical local TSDB directory on A.

### 1.3. "I Want Alerts to Keep Firing When A Goes Down"

Need: keep scraping, querying, and alerting intact even if a single Prometheus node fails.

Typical HA solution: **A and B run independently, scrape the same targets, evaluate the required rules, and ship alerts to an HA Alertmanager cluster**. Users also need query routing/Grafana failover or backend HA deduplication so queries fail over cleanly when A dies.

**`remote_write` A → B** does not turn B into an HA Prometheus replica of A. If B only receives pushed samples, B lacks A's scrape schedules, rule definitions, and alert evaluation state.

### 1.4. Up-Front Comparison Table

| Property | `remote_write` to Receiver | TSDB Snapshot / Backup | Two Independent HA Prometheus Servers |
|---|---|---|---|
| Primary goal | Forward samples to an external store | Create a recoverable data restore point | Preserve scraping/querying/alerting if one node dies |
| Data transferred | Time series samples and labels; optional metadata/exemplars/histograms | Snapshot dataset at snapshot time, then copied offsite | Two independent scrape/ingest/rule streams |
| Automatically copies all local TSDB files | **No** | **Yes**, via proper snapshot + copy | **No** |
| Automatically copies configs / rule files | **No** | **No**, must back up separately | **No**, must deploy/configure both |
| Automatically syncs WAL / snapshots between A & B | **No** | Backup is a point-in-time checkpoint, not continuous sync | **No**, each node owns its own WAL |
| Queries forwarded data? | Depends on receiver / query backend | Only once restored/mounted into a compatible server | Yes, on any healthy instance |
| Zero sample loss guaranteed over long outages | **No** | Depends on backup cadence & integrity | Not absolute; HA shrinks gaps while both scrape |
| Queryable during an outage on A | Yes if an independent remote backend ingested it | Not automatically; requires restore first | Yes via B if B stays healthy and routing fails over |
| Alerting continues when A dies | **Not automatically** | **Not automatically** | Yes if B evaluates rules and Alertmanager is HA |
| Off-node recovery copy exists | Only if remote backend enforces proper durability | Yes once copied off the primary node/volume | B holds its own scrapes, not a full backup of A |
| Characteristic data loss modes | Backlog/WAL truncation, write relabel drops, receiver rejections | Window after last snapshot, corrupt/incomplete backups | Windows where both scrapers fail, label divergence |

**Strong data protection combines multiple columns** rather than picking one and declaring every objective solved.

### 1.5. Three-Path Architecture Diagram

~~~mermaid
flowchart TB
  Targets["Targets / Exporters"] --> A["Prometheus A: scrape + rules + TSDB A"]
  Targets --> B["Prometheus B: scrape + rules + TSDB B"]
  A -->|"remote_write samples"| RW["Remote receiver / long-term metrics backend"]
  B -->|"remote_write samples"| RW
  A -->|"TSDB snapshot, copy offsite"| Backup["Backup repository and restore drills"]
  B -->|"TSDB snapshot, copy offsite (if needed)"| Backup
  A --> Alerts["Alertmanager HA"]
  B --> Alerts
  RW --> Query["Grafana / query frontend + HA dedup where supported"]
  A -. "Local query/failover" .-> Query
  B -. "Local query/failover" .-> Query
~~~

The **`remote_write`** arrows represent sample forwarding over time—not continuous WAL/block streaming or bidirectional filesystem replication.

### 1.6. Statements to Separate Correctly

- "The receiver holds roughly the same metrics as A up to recently" → **possibly true**, subject to completeness, lag, and labels.
- "The receiver holds all of A's local TSDB blocks, WAL, Head, and configs" → **false; never implied by `remote_write`**.
- "B automatically scrapes and alerts when A dies" → **true only if B was explicitly provisioned to do so**.
- "A died yet the remote backend can still query ingested history" → **often true**, depending on backend availability/durability.
- "Enabling `remote_write` makes it impossible for A to lose data" → **false**; both sender and receiver still have failure windows.
- "We have backups" → must be proven with **backup artifacts, integrity checksums, an isolated failure-domain copy, and a tested restore drill**.

## 2. Local TSDB, Head, and WAL Are Not an Infinite Backup Queue

### 2.1. Path of a Sample Into Prometheus

~~~mermaid
flowchart LR
  E["Exporter /metrics"] --> S["Scrape + relabel / parse"]
  S --> WAL["Local WAL + TSDB head"]
  WAL --> BL["TSDB compacted blocks"]
  WAL --> RE["Remote write WAL reader"]
  RE --> Q["Queue shards + retry"]
  Q --> R["Remote receiver"]
~~~

Both local TSDB persistence and `remote_write` branch off ingestion, yet **the remote receiver never receives a byte-for-byte copy of WAL files or blocks**.

### 2.2. High-Level Local TSDB Layout

A local data directory typically looks like:

~~~text
data/
  01...ULID-block/
    chunks/
    index
    meta.json
    tombstones
  chunks_head/
  wal/
  wbl/               # if applicable for version/data type
  snapshots/         # created via TSDB snapshot API
~~~

- **Head** holds active incoming samples protected by the WAL.
- **WAL** replays the Head after restarts/crashes within retained WAL bounds.
- **Blocks** store compacted historical time windows.
- **Index/tombstones** support lookups and deletions.
- **Snapshots** capture consistent point-in-time views for backup copying.

A `remote_write` receiver stores forwarded samples in its own format; **it does not mirror this directory layout** from the sender.

### 2.3. Why Isn't the WAL a Long-Term Backup?

The WAL protects recent ingestion and feeds the `remote_write` WAL reader. Prometheus rotates, checkpoints, and truncates the WAL during TSDB compaction; data preserved inside older blocks **is not kept indefinitely in the WAL to replay arbitrarily weeks later**.

Prometheus remote write tuning docs explicitly warn about outages exceeding roughly **two hours**: unsent samples can be lost once WAL compaction/truncation advances past them. Treat this as an **operational planning boundary**, never an exact 7,200-second SLA guarantee across all workloads, versions, or agents.

### 2.4. Local Retention Does Not Extend the `remote_write` Queue Horizon

For instance:

~~~text
Local TSDB retention: 30 days
Remote receiver outage: 6 hours
Remote write WAL replay horizon: finite, roughly a few hours per docs
~~~

Never assume: "Prometheus still holds 30 days of raw history locally, so once the receiver recovers, `remote_write` will automatically backfill all 6 missing hours." Local TSDB retains data for local queries, whereas **standard `remote_write` does not re-scan 30-day blocks to heal old gaps**.

Filling historical gaps requires an approved backend import/backfill workflow validating timestamps, labels, duplicates, and bounds—never assume `remote_write` handles it automatically.

### 2.5. Data State Can Differ Between Both Tiers

At time T:

~~~text
A local query:    sample {instance="api-a"} at 12:00:00
Remote query:     newest sample at 11:58:30
Remote queue:     pending or lagging behind
~~~

That reflects **remote ingestion lag**: local A holds fresh samples while the remote backend trails slightly behind.

Conversely, once A drops blocks past local retention, the remote backend may still hold older ranges—enabling long-term reporting **without providing a direct restore snapshot for local A**.

### 2.6. Compaction and Retention Scope Differ

- **Local retention** dictates how long or how much disk local blocks keep.
- **Remote backend retention** is enforced independently by the backend.
- **`remote_write` queue/WAL horizon** limits how long unsent samples remain replayable.
- **Backup retention** determines which snapshot points remain restorable.

Never collapse these four independent limits into a single `retention=30d` box on diagrams.

## 3. What Does `remote_write` Actually Do—and Not Do?

### 3.1. Sample Delivery Flow

Prometheus **scrapes** targets via pull, processes labels, and writes samples into local TSDB/WAL. When **`remote_write`** is configured, each destination spawns its own **WAL reader, shard queues, batching, and HTTP sender** to ship ingested samples outward.

~~~mermaid
flowchart LR
  T["Scrape targets"] --> P["Prometheus local TSDB + WAL"]
  P --> F["external_labels and write_relabel_configs"]
  F --> W["WAL reader / per-destination queue"]
  W --> A["Shard 1"]
  W --> B["Shard 2"]
  W --> C["Shard n"]
  A --> R["Receiver HTTP remote write"]
  B --> R
  C --> R
~~~

This simplified flow underscores a core rule: **`external_labels` apply to external communication, and `write_relabel_configs` filter/rewrite right before sending**. Never treat conceptual diagrams as exact internal function-call guarantees across every version.

### 3.2. What Data Does Remote Write Carry?

At minimum, **samples with timestamps, values, and label sets**. Depending on version, protocol, and settings, it can carry **metric metadata, exemplars, and native histograms**. Remote Write 2.0 improves handling for metadata, start/created timestamps, and native histograms where supported on both sides.

**What it does NOT carry**: target discovery inventory, `prometheus.yml`, rule files, Alertmanager routing/silences, Grafana dashboards, notification states, TSDB block files, WAL segments, SSH/TLS secrets, or deployment manifests.

### 3.3. It Is Not a Bidirectional Storage Sync Protocol

Sender A and receiver R do not form a "primary A + standby B sharing exact TSDB blocks" cluster. Remote Write **pushes batches forward in time**; it has no built-in mechanism to:

- Replicate TSDB directories across compaction cycles.
- Sync bidirectional TSDB state between two active nodes.
- Mirror configs, rules, or alerts across two Prometheus instances.
- Coordinate targets so each endpoint is scraped exactly once.
- Automatically backfill gaps exceeding the WAL horizon.
- Automatically fail Grafana or alerts over to the receiver if A dies.

Calling `remote_write` "metric sample replication" is fine when describing **data propagation**, but never elevate it to **full-state database replication or HA Prometheus failover**.

### 3.4. Remote Write Is Not Remote Read

| Component | Direction | Purpose |
|---|---|---|
| **`remote_write`** | Prometheus sender → receiver | Push samples to long-term storage |
| **`remote_read`** | Querying Prometheus → Remote Read server | Fetch raw samples back via a separate protocol |
| **`/api/v1/query`** | HTTP client → query engine | Evaluate PromQL on a query-capable backend |
| **`/api/v1/write`** | Receiver listener → ingest | Ingest samples (not read/query) |
| **`/api/v1/admin/tsdb/snapshot`** | Admin client → local Prometheus | Create TSDB snapshots for backup |

**Enabling `remote_write` does not make local Prometheus query the remote backend automatically.** Querying remote history requires pointing Grafana/clients to the backend Query API (or configuring `remote_read`, which still is not a TSDB restore command).

### 3.5. Multiple Destinations Do Not Form Quorum Writes

~~~yaml
remote_write:
  - url: "https://metrics-primary.example.net/api/v1/push"
    name: "primary"
  - url: "https://metrics-secondary.example.net/api/v1/push"
    name: "secondary"
~~~

This is an **illustrative topology**—paths differ per vendor. Each destination owns an independent queue and retry state; one healthy destination never proves the sibling received everything.

Prometheus does not implement distributed two-phase commits across endpoints. Monitor lag, errors, retention, and cost separately per destination.

### 3.6. Selective Forwarding via Write Relabeling

~~~yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/write"
    name: "central"
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

This forwards **only series carrying `environment=production`** (evaluated after `external_labels`).

Consequently, the receiver **lacks staging data** despite anyone casually calling it a "complete metric mirror." Any `remote_write` filtered by `write_relabel_configs` clearly fails the criteria for a full local TSDB backup.

### 3.7. Historical Data Before Enabling `remote_write`

Suppose A already holds 30 days of metrics and you add `remote_write` today:

~~~text
A prior to today: local TSDB holds 30 days
A after enabling: remote_write streams newly read WAL records
Remote backend:   does NOT automatically receive the prior 30 days
~~~

Never claim the backend "cloned 30 days of history" simply by adding `remote_write`. Historical backfills require separate backend-supported tools and testing.

### 3.8. What Is the Receiver Responsible For?

The receiving endpoint handles **authentication, tenant enforcement, duplicate/out-of-order rules, retention, and durable storage** per the backend's own guarantees.

Prometheus itself can accept writes via **`--web.enable-remote-write-receiver`** at **`/api/v1/write`**, yet Prometheus docs stress this **is not an efficient replacement for pull scraping at scale**. Having `/api/v1/write` open on Prometheus B never turns B into a distributed HA/long-term remote storage backend.

### 3.9. Frequent Misconceptions

- **Local A succeeds, R returns empty:** could be write relabeling, lag, missing labels, auth, or receiver rejections—does not imply A is broken.
- **R holds older history deleted from A:** useful for long-term queries, yet still neither backs up A's TSDB files nor its configs.
- **R holds metrics matching A while A dies:** R can serve historical queries without scraping new samples or firing A's alerts.
- **Both A and B `remote_write` the same metrics:** requires HA dedup/replica labels; local TSDBs on A and B remain unsynced.
- **B holds samples pushed from A:** does not mean B runs A's recording/alerting rules or shares A's alert state.

## 4. WAL, Remote-Write Queues, and Catch-Up Limits

### 4.1. One Dedicated Queue per Remote Endpoint

~~~text
Prometheus local WAL
  |
  v
Remote-write WAL reader
  +--> shard queue 1 --> HTTP batch --> Receiver
  +--> shard queue 2 --> HTTP batch --> Receiver
  +--> shard queue N --> HTTP batch --> Receiver
~~~

Prometheus reads samples from the local WAL, hashes series across shard queues, transmits batches over HTTP, and retries recoverable failures with backoff. Shards scale dynamically within configured bounds per destination.

This is a **sample-shipping pipeline**, neither a byte-for-byte TSDB copy nor an unbounded disk spool. Unsent samples remain bounded by the WAL replay horizon and drain throughput.

### 4.2. Lifecycle States of a Single Sample

~~~text
SCRAPED -> INGESTED_LOCAL -> WAL_AVAILABLE
  -> READ_FOR_REMOTE -> QUEUED -> HTTP_SENT
  -> HTTP_ACCEPTED -> RECEIVER_INGESTED
  -> RECEIVER_QUERYABLE/DURABLE (backend-dependent)
~~~

Being **scraped** does not guarantee arrival remotely; **HTTP send success** does not guarantee downstream replication, indexing, or long-term durability.

### 4.3. Retryable vs. Permanent Failures

| Status | Typical Behavior | Operational Impact |
|---|---|---|
| **HTTP 2xx** | Treated as protocol success | Verify receiver durability/query visibility separately |
| **HTTP 5xx** | Retry with exponential backoff | Transient receiver failure; backlog may grow |
| **HTTP 429** | Retry depends on sender config/protocol | Receiver rate-limiting; check `Retry-After` and quotas |
| **HTTP 4xx other than 429** | Generally not retried | Bad auth/schema/tenant; samples may be dropped permanently |
| **Timeout / TLS / network** | Retry per implementation | Backlog risk; avoid overly aggressive retry intervals |

**Never claim every error retries until eventual success.** For example, an expired auth token returns HTTP 401—even though local TSDB keeps data intact, the WAL can age out before the token gets rotated.

### 4.4. Short Receiver Outage Timeline

Suppose the receiver goes down for 30 minutes:

~~~text
12:00  Receiver unreachable
12:01  Sender retries; queue pending builds
12:20  Highest sent timestamp stays near 12:00
12:30  Receiver recovers
12:35  Remote write resumes shipping both fresh and queued samples
12:45  Backlog drains completely if receiver capacity suffices
~~~

Provided the needed WAL records persist and the receiver absorbs burst catch-up throughput, delayed samples **can recover**. Recovery at 12:30 does not make every sample immediately queryable at 12:30—track **catch-up time** and data completeness afterward.

### 4.5. Six-Hour Receiver Outage Timeline

~~~text
00:00  Remote endpoint stops accepting writes
00:00–02:00 A keeps scraping, ingesting locally, and retrying
02:00+ Local WAL may checkpoint/truncate older records
06:00  Endpoint comes back online
06:00+ Sender resumes from remaining WAL tail—does NOT re-read old blocks
~~~

Remote write tuning documentation warns of potential **loss of unsent samples after roughly two hours of outage** due to WAL compaction/truncation. Again, treat that as a **design boundary**, not a 7,200-second guarantee.

Even while local Prometheus A holds 30 days of TSDB blocks, standard `remote_write` **will not scan compacted blocks** to heal multi-hour gaps—use backend-supported backfill tools where available.

### 4.6. Data Loss Can Happen Even While the Receiver Is Online

- `write_relabel_configs` intentionally drops subsets of series.
- Receiver rejects batches for auth, quotas, schemas, or out-of-order/duplicate conflicts.
- Sender `sample_age_limit` drops samples exceeding the age threshold.
- Sender disk fills up, WAL corrupts, or series churn stalls the sender.
- Backend applies short retention, aggressive compaction, or downsampling.
- Target scrape itself failed—no raw samples existed to send.
- Asynchronous backend ingest/indexing delays query visibility.
- Restarts/reconfigs during high backlogs or clock skew.

Having 365-day backend retention **does not guarantee every sample across those 365 days actually arrived**.

### 4.7. Enlarging Queues Does Not Extend Durability Indefinitely

Example settings:

~~~yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/write"
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 50
~~~

In-memory queue usage scales roughly with:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

plus the **series ID → labelset** cache, which grows substantially under high cardinality/churn. Cranking `capacity` to millions can OOM Prometheus without extending WAL disk retention or receiver ingest capacity.

### 4.8. Catch-Up Throughput Must Exceed New Ingest Rate

Example calculation:

~~~text
New ingest rate = 100,000 samples/s
Backlog = 60,000,000 samples
Receiver sustainable ingest = 150,000 samples/s
Spare catch-up capacity = 50,000 samples/s
Ideal minimum drain time = 60,000,000 / 50,000 = 1,200 s = 20 minutes
~~~

This is an **idealized model** excluding retries, partial batches, WAL overhead, and changing traffic. If receiver capacity is 90,000/s against 100,000/s ingest, backlogs **never drain on their own**.

### 4.9. Multiple Destinations Do Not Provide Atomic Transactions

Two `remote_write` destinations maintain **independent queues and error counters**. Receiver A staying healthy never proves receiver B is caught up. Worse, both share the sender's scrape/WAL fate—losing the sender before transmission loses data on both.

There is no two-phase commit or quorum guarantee across multiple `remote_write` URLs.

### 4.10. Checklist Before Concluding "Remote Has Everything"

- Confirm targets scraped cleanly and local samples exist.
- Verify `external_labels` and `write_relabel_configs`.
- Check pending, lag, retries, permanent failures, and drops per destination.
- Verify backlogs actually drained rather than trusting HTTP 200 health checks.
- Query the target backend/tenant at **matching timestamps and labels**.
- Check historical gaps, retention enforcement, and receiver rejections.
- Document how WAL-horizon overruns and backfills are handled.

**`pending=0` is not a clean backup certificate**: samples may have been dropped, relabeled out, or truncated earlier.

## 5. TSDB Backup Is a Recoverable Checkpoint Workflow

### 5.1. Backup Serves a Different Goal From `remote_write`

**Backup** preserves a consistent dataset recoverable after disk or node loss. **`remote_write`** streams samples to another metrics system for centralized querying or long-term storage.

Even a rock-solid metrics backend does not give you **TSDB snapshots mountable directly back onto server A**, nor does `remote_write` back up `prometheus.yml`, rule files, secrets, Alertmanager/Grafana configs, or alert states.

### 5.2. Never Hot-Copy a Live TSDB Directory Arbitrarily

Local TSDB continuously writes to Head/WAL, compacts blocks, and updates indexes/tombstones. Copying files under live writes yields inconsistent states or corruption during restore.

Prometheus **recommends using the snapshot API** for backups. Copying only completed blocks while excluding `wal/`, `chunks_head/`, and `wbl/` improves consistency at the cost of **losing recent uncompacted data**—never label that a zero-loss backup up to the current second.

### 5.3. Snapshot Admin API

Enable the admin API at startup:

~~~text
--web.enable-admin-api
~~~

Endpoint:

~~~text
POST /api/v1/admin/tsdb/snapshot
~~~

Example (**run only in an authorized lab**, never execute blindly):

~~~bash
curl -sS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Illustrative response:

~~~json
{
  "status": "success",
  "data": {
    "name": "20250101T120000Z-example"
  }
}
~~~

Snapshots land under `storage.tsdb.path/snapshots/<name>` (the timestamp name above is an illustration).

**The Admin API is disabled by default because it exposes destructive/sensitive powers.** Never expose it to the public Internet or grant access to read-only viewers; enforce network restrictions, authn/authz, TLS, and auditing.

### 5.4. How `skip_head` Affects RPO

~~~text
POST /api/v1/admin/tsdb/snapshot?skip_head=true
~~~

With **`skip_head=true`**, recent uncompacted Head samples can be omitted, leaving the restore point **older than the snapshot timestamp**.

Whenever RPO demands data right up to backup time, test Head coverage and verify newest queryable timestamps after restoring rather than trusting `status=success` alone.

### 5.5. On-Disk Snapshots Are Not Offsite Backups

If snapshots sit on the same PVC/volume as Prometheus A, losing that volume destroys both primary data and every snapshot. Proper backups **copy snapshots off-domain**, complete with manifests, checksums, encryption, retention, and immutability/rotation policies.

Having a snapshot folder on local disk only proves **local snapshot creation worked**, never DR readiness.

### 5.6. Artifacts Excluded From a TSDB Snapshot

| Item | Included in TSDB Snapshot? | How to Protect |
|---|---|---|
| TSDB blocks/Head covered by snapshot | Yes | Copy offsite and run restore drills |
| `prometheus.yml` and scrape configs | No | IaC / separate config backup |
| Recording & alerting rule files | No | Version control / separate backup |
| File SD / discovery files | No | Separate backup |
| TLS / auth credentials & secrets | No | Secret manager & secure backup |
| Alertmanager routes / silences / state | No | Alertmanager HA / dedicated backup |
| Grafana dashboards & datasources | No | Provisioning / export / DB backup |
| Deployment manifests / PVCs / DNS | No | IaC / DR runbook |
| Remote backend storage & settings | No | Dedicated backend DR policies |

**Full Prometheus TSDB backup** differs from **full observability platform backup**—define exact boundaries in sign-off docs.

### 5.7. Backup & Restore Drill Procedure

1. Record Prometheus version, TSDB path, retention, and backup UTC timestamp.
2. Trigger snapshot with authorized admin credentials; log `skip_head` setting.
3. Verify snapshot files exist and transfer them offsite.
4. Store checksums, byte size, timestamps, access controls, and retention metadata.
5. Back up configs, rules, and manifests separately.
6. Provision an **isolated non-production** restore host with a clean data directory.
7. Stop the target Prometheus process before copying snapshot data into the TSDB path.
8. Never mix WAL/blocks across unrelated instances or overwrite a running database.
9. Start the restored instance and query multiple historical and recent timestamps to verify completeness.
10. Record restore duration, observed gaps, errors, and action items; repeat on schedule.

### 5.8. Snapshot RPO and RTO

**RPO**: acceptable data-loss window measured backward from a failure. **RTO**: target duration to restore service functionality.

Hypothetical scenario:

~~~text
Offsite snapshot schedule: every 6 hours
Last successful snapshot: 06:00
Primary volume lost: 11:50
Post-snapshot window at risk: 5 hours 50 minutes
Measured lab restore time: 45 minutes
~~~

Relying solely on snapshots puts actual RPO near **5h 50m** and RTO at **45m**. **Having 30-second `remote_write` lag does not turn snapshot RPO into 30 seconds.**

### 5.9. Keep Distinct Retention Tiers Separate

~~~text
Local TSDB retention: 15d
Remote metrics backend retention: 365d
Backup snapshots retained: 90d
Remote-write replay: bounded WAL horizon
~~~

All four can coexist cleanly: 365 days on the remote backend does not restore a local TSDB directory directly, and 90-day offsite snapshots do not let local Prometheus query offsite backups live.

### 5.10. Track Backup Health Independently of `remote_write`

Track operational checkpoints such as:

~~~text
last_successful_snapshot
last_successful_offsite_copy
backup_integrity_checksum
last_successful_restore_drill
restore_duration
last_restored_sample_timestamp
~~~

These are **custom design indicators**, not built-in Prometheus metrics. If snapshot uploads or restore drills fail while `remote_write` keeps humming, status remains **BACKUP_INCOMPLETE**.

## 6. Two HA Prometheus Instances: Shared Scraping, Separate Local TSDBs

### 6.1. HA Starts With Two Independent Scrapers

In an HA pair A and B:

~~~mermaid
flowchart LR
  T["Targets / Exporters"] --> A["Prometheus A<br>scrape + rules + TSDB A"]
  T --> B["Prometheus B<br>scrape + rules + TSDB B"]
  A -->|"remote_write: replica=a"| R["Remote metrics backend"]
  B -->|"remote_write: replica=b"| R
  R --> D["Query layer: HA dedup where supported"]
  D --> G["Grafana"]
  A --> M["Alertmanager HA"]
  B --> M
~~~

**A and B do not replicate WALs or blocks to one another.** They generate **two independent observation streams** of the same targets, allowing B to continue scraping if A crashes—provided B has independent networking, permissions, service discovery, and headroom.

### 6.2. Why Identical HA Scrapers Do Not Hold Bit-for-Bit Identical Data

Even with identical YAML configs:

- Scrape cycles skew by seconds between nodes.
- Transient network blips fail one scrape on A while succeeding on B.
- Service discovery refreshes diverge slightly.
- Recording rules evaluate at different timestamps.
- Head/WAL compaction runs independently on each host.
- Local retention or disk failures may diverge.
- Remote-write lag to the receiver differs per replica.

**HA provides operational redundancy and survival**, not deterministic bit-for-bit TSDB synchronization.

### 6.3. Role of `external_labels` in the Remote Backend

Example **Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"
          - "checkout-b.example.net:9100"

remote_write:
  - name: metrics-central
    url: "https://metrics.example.net/api/v1/write"
~~~

**Prometheus B** configures identical targets, rules, and remote endpoints, changing only the replica label:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-b

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"
          - "checkout-b.example.net:9100"

remote_write:
  - name: metrics-central
    url: "https://metrics.example.net/api/v1/write"
~~~

Treat hostnames and URLs as examples. True HA also requires deploying **rule files, Alertmanager targets, TLS/auth, and compute resources** consistently onto B via config management/IaC.

### 6.4. Meaning of Each Label

| Label | A | B | Purpose |
|---|---|---|---|
| **cluster** | `production-vn` | `production-vn` | Identifies the shared logical cluster |
| **replica** | `prometheus-a` | `prometheus-b` | Distinguishes the two HA observers |
| **job** | `checkout` | `checkout` | Scrape job identifier |
| **instance** | `checkout-a...` | `checkout-a...` | Identical target scraped by both |
| **service** | From target | From target | Business dimension if present |

**`external_labels`** attach during external interactions (when not already set on the series) and **do not automatically appear on every local PromQL query**. For instance, querying locally on A:

~~~promql
up{replica="prometheus-a"}
~~~

often returns empty because `replica` is attached on outbound `remote_write`, missing from raw local `up`—even though the label exists remotely.

### 6.5. Never Blindly Double-Count Metrics From Two Replicas

Suppose both scrape the same target:

~~~text
remote: {job="checkout",instance="checkout-a",replica="prometheus-a"} 100 req/s
remote: {job="checkout",instance="checkout-a",replica="prometheus-b"} 100 req/s
~~~

Running:

~~~promql
sum without(replica) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

When both Counter streams exist without ingest or query-time deduplication, `sum without(replica)` adds both replicas together to yield **~200 req/s**—**double counting**.

**Dropping `replica` via PromQL aggregation is not deduplication.** Proper deduplication selects or merges observations cleanly via backend semantics, rather than summing away the distinguishing label.

### 6.6. HA Deduplication Belongs to the Backend/Query Layer—Not `remote_write`

Systems such as Thanos or Mimir support HA deduplication keyed on cluster/replica/tenant labels with specific rules.

Verify:

- Does the backend support deduplication, and where is it enabled?
- Do replica and cluster label names match backend expectations?
- How are tenant isolation and HA cluster groups scoped?
- Is deduplication enabled on the Query API serving dashboards and reports?
- Do recording rules evaluate **before or after** deduplication?
- When one replica lags or drops scrapes, how does selection behave?
- Was historical data ingested prior to label alignment deduplicated?

Without deduplication, both streams remain separate series requiring explicit query hygiene rather than blind sums.

### 6.7. Alert Deduplication vs. Metric Deduplication Are Separate

Both Prometheus instances evaluate alert rules independently and forward alerts to **Alertmanager**, which groups and deduplicates identical alert labelsets.

Because A and B attach differing `replica` `external_labels`, outbound alerts differ unless stripped cleanly. Use **`alert_relabel_configs`** to drop `replica` on the alerting path only:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager-a.example.net:9093"
            - "alertmanager-b.example.net:9093"
~~~

Always verify alert deduplication in staging. **`alert_relabel_configs`** runs **after `external_labels`** and drops `replica` solely from alerts, preserving both HA replica streams cleanly on `remote_write`.

### 6.8. What Happens When A Uses `remote_write` Into B While B Scrapes

If B acts simultaneously as a **receiver** and a **scraper** for overlapping targets:

- A's samples arrive at B via `/api/v1/write`.
- B scrapes its own local samples.
- Labelsets diverge (`replica`/`cluster`) or collide with duplicate/out-of-order conflicts.
- Both instances run independent rule evaluations if B carries rules.
- B absorbs combined local + remote write load.
- No configs or rule files mirror across `remote_write`.

Never call `A → remote_write → B` an "active-standby HA pair" without purpose-built failover, deduplication, storage, alerting, and query routing.

### 6.9. Eliminate Shared Failure Domains

Running HA instances A and B on the same physical host, shared storage volume, or single availability zone causes correlated outages. Plan for:

- Separate failure zones/nodes.
- Independent service discovery and DNS paths.
- Sized CPU, RAM, storage, and retention headroom.
- Redundant Alertmanager clusters and Grafana query routing.
- Resilient network paths to remote receivers.
- Consistent configs/rules synchronized via IaC.
- Out-of-band monitoring watching the monitoring stack itself.

HA is real only against failure modes it has been proven to survive.

### 6.10. Local Query Failover Is Not Automatic

If Grafana hardcodes:

~~~text
http://prometheus-a:9090
~~~

then losing A blacks out dashboards even while B runs fine. Implement **explicit query routing/failover or a centralized query backend**. Even a simple reverse-proxy load balancer fails to reconcile divergent scrape timestamps or deduplicate series on its own.

Test HA end to end: **target → B scrape → query → alert → notification**, never stopping at "process B is running."

## 7. Features Frequently Confused With Prometheus Synchronization

### 7.1. `remote_read` Does Not Restore a Local TSDB

**`remote_read`** pulls raw samples across a Remote Read API. It is a **query transport**, not a tool for copying blocks or WALs back to local disk.

Configuring `remote_read` lets Prometheus query external archives at runtime, yet:

- Never restores lost local TSDB files.
- Never syncs scrape configs or rule definitions.
- Depends on network latency and `required_matchers`.
- Follows dedicated `external_labels` matching semantics.
- Never substitutes for offline snapshot/restore.

### 7.2. Federation Scrapes Selective Metrics Over Another Endpoint

Prometheus Federation hits:

~~~text
/federate
~~~

letting a higher-level Prometheus **scrape selected series** from another Prometheus. Federation aggregates across tiers without copying TSDB/WAL internals or guaranteeing backup RPO/RTO. Keep `match[]` tight and preserve identity labels; if source A dies, federating from A halts too.

### 7.3. Agent Mode Differs From Server Mode

**Prometheus Agent Mode** specializes in scraping and forwarding via `remote_write`:

- Retains full scrape, service discovery, and relabeling pipelines.
- Uses an optimized WAL specifically for outbound shipping.
- Exposes zero local querying, recording rules, or alerting rules.
- Buffers only bounded temporary queues, not long-term TSDB blocks.
- Relies entirely on remote backends for querying afterward.

Never deploy Agent Mode expecting a "standby Prometheus" capable of local alerting or queries—Agent Mode suits centralized shipping footprints, **not backups or local HA**.

### 7.4. Object-Storage Block Shipping Differs From `remote_write`

Architectures like Thanos upload **completed TSDB blocks** to object storage for querying/deduplication by dedicated components. That is a **different storage architecture** from WAL-driven `remote_write`.

Account for compaction/upload delays, retention lifecycles, sidecars, and query layers rather than equating block shipping RPO/RTO with `remote_write`—and remember block shipping still omits configs, rules, and Alertmanager state.

### 7.5. Backend Storage Replicas Are Not Scraper Replicas

A remote backend replicating blocks 3× protects **samples it already received**. If your single Prometheus sender dies before scraping a target, none of those 3 storage replicas can conjure missing scrapes.

Conversely, two HA Prometheus scrapers maintain scrape coverage even if one node dies, while an un-replicated remote receiver remains its own single point of failure. **Scraper HA and storage replication mitigate completely different risks.**

### 7.6. Boundary of Bidirectional Setup

No simple snippet such as:

~~~yaml
remote_write:
  - url: "http://prometheus-b:9090/api/v1/write"
remote_read:
  - url: "http://prometheus-b:9090/api/v1/read"
~~~

turns A and B into a strongly consistent, quorum-replicated distributed TSDB with consensus and automatic failover. Remote Read and Write merely move samples—they do not implement distributed cluster coordination.

Explicitly document which components own scraping, labels, rules, querying, retention, durable storage, and backups.

## 8. Monitoring the `remote_write` Pipeline With Self-Metrics

### 8.1. Never Monitor Only Receiver HTTP 200

A healthy receiver HTTP check does not confirm every sender is caught up. Monitor **pending backlog, highest sent timestamps, retries, permanent failures, dropped samples, shard counts, and throughput** per destination.

Names below reflect common modern Prometheus metrics, though versions/agents vary—verify against `/metrics` on your running binary before alerting.

### 8.2. Key Metrics

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| **`prometheus_remote_storage_samples_pending`** | Samples waiting inside shard queues | Excludes backlog blocked upstream in the WAL |
| **`prometheus_remote_storage_samples_total`** | Samples recorded as sent | Does not guarantee all raw series shipped |
| **`prometheus_remote_storage_samples_in_total`** | Samples entering the `remote_write` pipeline | Shaped by relabeling and Prometheus version |
| **`prometheus_remote_storage_samples_failed_total`** | Samples failed non-recoverably | Alert on counter increases |
| **`prometheus_remote_storage_samples_dropped_total`** | Samples dropped in the `remote_write` path | Check `reason` (policy vs. WAL/ref issues) |
| **`prometheus_remote_storage_samples_retried_total`** (or version alias) | Samples retried on transient failures | Indicates retries, not guaranteed loss |
| **`prometheus_remote_storage_queue_highest_timestamp_seconds`** | Highest timestamp enqueued | May start at 0 before first sample |
| **`prometheus_remote_storage_queue_highest_sent_timestamp_seconds`** | Highest timestamp confirmed sent | Does not guarantee backend query visibility |
| **`prometheus_remote_storage_shards`** | Currently active shards | Concurrency indicator |
| **`prometheus_remote_storage_shards_desired`** | Shards desired by autoscaler | Compare against `shards_max` |
| **`prometheus_remote_storage_sent_batch_duration_seconds`** | Batch send latency histogram | Evaluate cleanly via `rate` + `histogram_quantile` |

Older releases expose **`retried_samples_total`** instead of **`samples_retried_total`**. Verify metric existence first rather than assuming zero failures from a typoed metric name.

### 8.3. Pending Backlog

~~~promql
prometheus_remote_storage_samples_pending
~~~

Steady growth points to a slow receiver, auth/429/5xx rejections, network drops, full shards, or sender CPU/RAM saturation.

**`pending=0` never proves zero historical loss**: samples could have been relabeled out, permanently rejected, or truncated from the WAL earlier.

### 8.4. Comparing Queue Timestamps

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Large positive deltas indicate enqueued samples sit far ahead of confirmed sends. This measures **sample timestamp progress lag**, not backup RPO or receiver durability.

When no samples arrive yet, gauges can sit at 0; if scraping stops completely, both freeze. Pair with scrape target health checks so dead inputs aren't misread.

### 8.5. Alert Differently on Failed/Dropped vs. Retries

~~~promql
increase(prometheus_remote_storage_samples_failed_total[15m])
~~~

~~~promql
increase(prometheus_remote_storage_samples_dropped_total[15m])
~~~

These track events **ordinary HTTP retries will not automatically heal**. Brief retry bursts often self-resolve, so alert using **pending, lag, send throughput, and permanent failure/drop trends** instead of paging on every transient retry.

### 8.6. Per-Destination Throughput

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

A destination dropping toward 0 while local ingestion stays high warrants immediate triage. Never sum `samples_total` across two endpoints and call it "unique target samples," since both destinations may receive the same series.

### 8.7. Illustrative Lab Alert Rules

~~~yaml
groups:
  - name: remote-write-health
    rules:
      - alert: PrometheusRemoteWriteQueueGrowing
        expr: |
          prometheus_remote_storage_samples_pending > 50000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High Remote Write pending backlog"
      - alert: PrometheusRemoteWritePermanentFailures
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Non-recoverable Remote Write send failures"
~~~

**Thresholds here are purely illustrative**—tune to your sample rate, queue capacity, lag budget, and destination identity. Remember that if Prometheus A dies, A's self-metrics vanish too; monitor A externally from B or an independent observer.

### 8.8. End-to-End Data Completeness Checks

Completeness verification must extend beyond self-metrics:

1. Local A scraped the sample at T.
2. Sample survived `external_labels` and `write_relabel_configs`.
3. Queue drained without truncation or permanent drops.
4. Receiver ingested the sample and serves it via query with the right labels.
5. HA deduplication prevents double counting.
6. Backend retention and durability meet policy.
7. Any missing slice can be attributed cleanly to scrape, WAL, relabeling, or receiver faults.

Never proclaim full backup or zero-loss durability based on a single counter.

## 9. Incident Scenarios: Separating What Continues Working From What Fails

### 9.1. A Dies While Independent Scraper B Lives

Setup:

~~~text
A = Prometheus replica a
B = Prometheus replica b, scraping identical targets and rules
R = remote backend receiving both A and B
AM = Alertmanager HA
~~~

When A dies:

- A stops scraping; unprotected Head/WAL data on A is lost if A's disk dies.
- **B keeps scraping independently** as long as B's network, discovery, and resources hold.
- B continues shipping samples to R while R stays healthy.
- An HA-deduplicating query layer seamlessly pulls from B.
- B continues evaluating rules and alerts if rules were deployed there.
- Alertmanager keeps firing notifications.
- **Local TSDB A is NOT automatically rebuilt from B.**

Recovering A's historical local TSDB requires an offsite snapshot restore or migration workflow—never `remote_write`.

### 9.2. A Dies When Only `remote_write` A → Receiver R Exists

Without an independent scraper B:

- R can continue serving **historical queries** for already-ingested metrics.
- R cannot scrape fresh samples from exporters itself.
- Rule evaluations exclusive to A stop completely.
- Recent samples queued only in A's WAL may be lost forever.
- Grafana needs a datasource pointing to R to query history; dashboards pointing solely at A go dark.
- Rebuilding A completely requires separate config, rule, deployment, and backup artifacts.

That marks the sharp line between **remote metric retention** and **high-availability collection/alerting**.

### 9.3. Receiver R Outage Lasting 30 Minutes

While local A/B stay healthy, WAL remains intact, and R offers spare drain throughput, catching up can heal the gap. Remember:

- Queues still need time to drain.
- Verify sample timestamps inside R afterward.
- Query RTO depends on R itself.
- Local queries and alerts on server-mode A/B continue uninterrupted.
- Receiving HTTP 200 right after R recovers does not prove history is caught up yet.

### 9.4. Receiver R Outage Lasting Six Hours

Timeline:

~~~text
00:00–06:00: R refuses/misses writes
Local A:     retains full 6 hours inside local TSDB
Local B:     retains independent observations
Remote R:    likely misses windows due to WAL truncation
06:00+:      sender resumes from surviving WAL tail
~~~

Never assert R automatically heals all 6 missing hours just because local A retains them. Evaluate backend backfill procedures, duplicate controls, labels, and ranges.

### 9.5. Complete Loss of Disk A

Local snapshots on the same disk disappear too; offsite snapshots allow restoring up to the last snapshot point.

HA scraper B keeps monitoring live while A recovers, and R preserves received history—yet **B's local samples, R's remote metrics, and A's older snapshot do not automatically merge into one consistent local TSDB** without explicit migration tooling.

### 9.6. Receiver Returns 2xx Yet Grafana Shows Missing Metrics

Check common causes:

- `write_relabel_configs` dropped the metric or environment.
- Grafana queried the wrong tenant, backend, cluster, or replica labels.
- R hasn't indexed or made recent samples query-visible yet.
- Historical range predates enabling `remote_write`.
- Protocol/message or native histogram incompatibility.
- Remote retention already pruned older slices.
- Sender suffered permanent write rejections.
- Recording rule metric never existed in the first place.

Verify labels, timestamps, receiver errors, backlogs, and raw queries before assuming applications stopped emitting the metric.

### 9.7. Duplicate Alerts Despite Working Remote Metric Deduplication

Metric dedup lives in the remote backend/query tier. If A and B attach differing **`replica`** labels to outbound alerts, Alertmanager treats them as two distinct alerts. Strip `replica` with **`alert_relabel_configs`** and confirm Alertmanager grouping/dedup.

Remote storage deduplicating metrics **never alters alert labels leaving Prometheus**.

### 9.8. Remote Aggregations Double-Counting Requests

Both A and B scrape the same targets and `remote_write` identical Counters without backend deduplication:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

doubles traffic. Wrapping it in **`without(replica)`** still sums both streams together. Configure proper backend/query HA deduplication or write explicit single-source queries.

### 9.9. Broken `remote_write` Auth for Multiple Hours

Receiver rejects batches with 401/403 for six hours. Fixing the token later only replays whatever tail remains in the WAL. Audit gaps and backfill explicitly—never mark an incident "fully resolved" solely because error counters drop back to zero.

### 9.10. Incident Outcome Matrix

| Scenario | Local Query | Remote History | Continuous Scraping | Snapshot Restore |
|---|---|---|---|---|
| R down briefly; A/B healthy | Works on A/B | Temporarily stale/gapped | Continues on A/B | Not directly needed |
| A dies; B healthy | Works on B | Continues via B | Continues via B | Needed to restore TSDB A |
| A dies; no B | Down on A | Preserves ingested past | Halts without another scraper | Needed to recover A |
| Disk A lost; offsite backup exists | Down on A initially | Depends on R | B if deployed | Restores up to backup time |
| Both senders die | No new samples | Historical only | Halts completely | Backups don't scrape |
| Receiver receives under wrong tenant | Local looks fine | Wrong destination tenant | Continues | Does not fix tenanting |

### 9.11. Six Questions Before Closing an Incident

1. Were samples **scraped/ingested** at the source at time T?
2. Did the sender **successfully deliver** them to the target endpoint?
3. Can the receiver **query** them back with exact labels and timestamps?
4. Is an **independent HA scraper** still operating?
5. Did **rules, Alertmanager, and Grafana** fail over cleanly?
6. Is there an **offsite restore-tested snapshot** meeting RPO/RTO?

Until all six are answered clearly, never claim "`remote_write` gives us full backups and HA."

## 10. Safe, Protocol-Compatible `remote_write` Configuration

### 10.1. Baseline Config With Clear Labels and Queue Settings

Illustrative sender config (**not copy-paste production config**):

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"

remote_write:
  - name: central-metrics
    url: "https://metrics.example.net/api/v1/write"
    remote_timeout: 30s
    queue_config:
      min_shards: 1
      max_shards: 20
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

**Values are illustrative only.** Paths vary by backend (`/api/v1/write`, `/api/v1/push`, etc.), and production deployments require TLS, authentication, tenant headers, and secret references—never commit plaintext tokens.

### 10.2. Distinct Roles of Queue Parameters

| Parameter | Effect | Risk if Raised Unboundedly |
|---|---|---|
| **`capacity`** | Per-shard RAM buffer | High memory consumption without extending WAL horizon |
| **`max_samples_per_send`** | Max samples per HTTP batch | Oversized payloads triggering rejections or timeouts |
| **`min_shards`** | Minimum parallel shards | Idle overhead at low ingest |
| **`max_shards`** | Max concurrent shards | RAM, network, and receiver overload |
| **`batch_send_deadline`** | Max wait before flushing partial batch | Latency vs. efficiency trade-off |
| **`min_backoff` / `max_backoff`** | Retry delay bounds | Too short causes retry storms; too long adds lag |
| **`sample_age_limit`** | Drops samples older than threshold | Intentionally discards aged backlog |
| **`remote_timeout`** | HTTP request timeout | Must match network and receiver SLOs |

Tune based on **measurements** (pending, lag, throughput, batch duration, shard counts), changing one variable at a time rather than cranking `max_shards` blindly against a throttled receiver.

### 10.3. Remote Write 1.0 vs. 2.0

Current docs specify two Protobuf messages:

~~~text
prometheus.WriteRequest         # Remote Write 1.0
io.prometheus.write.v2.Request  # Remote Write 2.0
~~~

Remote Write 1.0 is standardized and broadly supported. Remote Write 2.0 optimizes payload representation and natively carries **metadata, start/created timestamps, and native histograms**, though the 2.0 specification remains **experimental**—confirm **exact sender/receiver versions and interoperability** before enabling.

### 10.4. Choosing `protobuf_message` Deliberately

Only enable v2 after verifying backend support:

~~~yaml
remote_write:
  - name: metrics-v2
    url: "https://metrics-v2.example.net/api/v1/write"
    protobuf_message: io.prometheus.write.v2.Request
~~~

Per current Prometheus configuration docs, v2 sends native histograms and metadata using v2 semantics (making `send_native_histograms` a no-op), whereas v1 requires dedicated flags/extensions.

Never switch `protobuf_message` to v2 against a v1-only receiver in production—permanent rejections or silent drops past the WAL horizon can occur.

### 10.5. Remote Write Does Not Archive All Artifact Classes

| Artifact | Remote Write 1.0 | Remote Write 2.0 | Full Backup? |
|---|---|---|---|
| Float samples / labels / timestamps | Yes | Yes | No |
| Metric metadata | Implementation/config dependent | Built into v2 design | No |
| Exemplars | Support/flag dependent | Supported in v2 | No |
| Native histograms | Extension/flag dependent | Supported in v2 | No |
| Counter start/created timestamps | Not guaranteed across v1 | Built-in v2 support | No |
| TSDB blocks / WAL segment files | No | No | No |
| `prometheus.yml`, rules, alert state | No | No | No |

Protocol upgrades enrich **telemetry payloads** without turning Remote Write into filesystem or configuration replication.

### 10.6. Receiver Compatibility Pre-Flight Checklist

1. Confirm whether the receiver supports v1 or v2 specifically.
2. Document custom paths, auth headers, and tenant IDs.
3. Verify support levels for metadata, exemplars, and native histograms.
4. Identify out-of-order, duplicate, and sample-age constraints.
5. Check max batch sizes, payload limits, timeouts, and rate quotas.
6. Confirm 429/5xx responses align with sender retry behavior.
7. Confirm timestamps and labels retain exact semantics.
8. Verify HA deduplication / replica-label expectations.
9. Check retention, query API, and backend backup rules.
10. Prove end-to-end ingestion and querying with canary metrics before cutover.

An open HTTP endpoint does not guarantee production-grade remote storage readiness.

### 10.7. Security Cannot Be Neglected Just Because It Is "Push"

- Mandate HTTPS/TLS with CA/certificate validation.
- Store auth secrets in protected files/secret stores.
- Isolate permissions per tenant/sender instead of sharing broad tokens.
- Restrict egress/ingress and proxy retry policies.
- Scrub PII and raw user identifiers from labels.
- Ensure logs and query inspectors never leak headers or bearer tokens.
- Alert on certificate and token expiration before 401/403 outages pass the WAL horizon.

Remote Write exposes internal topology and operational metrics—protect it like production data.

### 10.8. New Configs Do Not Backfill Old Local History

Adding `remote_write` today starts reading the active WAL going forward **without populating 30 days of prior history**. Plan historical migrations explicitly using backend-supported import tools while preserving exact series labels and duplicate guards.

Never copy raw TSDB files from sender A into receiver R indiscriminately—storage engines differ and re-ingesting overlapping ranges triggers conflicts.

### 10.9. Questions to Ask Before Tuning Queues

When remote lag grows, check:

- Is the receiver returning 429/5xx or timing out?
- Are network links or TLS handshakes bottlenecked?
- Does the sender have spare CPU and RAM?
- What do `shards`, `shards_desired`, and `shards_max` show?
- How long has pending been climbing, and is the WAL reader blocked?
- Are tenant ingest quotas throttling traffic?
- Is high-cardinality label churn inflating the series cache?
- Can R sustain catch-up throughput above normal scrape rates?
- Are `write_relabel_configs` pruning unneeded series properly?
- Are HA scrapers protecting visibility if the primary sender stalls?

When the receiver is overloaded, raising `max_shards` on the sender **worsens overload**.

## 11. Designing HA, Long-Term Storage, and Backup Together

### 11.1. Architect Around Failure Scenarios, Not Component Count

Map every required failure scenario first:

| Failure Scenario to Survive | Primary Protection | Acceptance Criterion |
|---|---|---|
| Process crash on A for a few minutes | A restarts and replays local WAL/Head | Local query/scrape recovers within RTO |
| Loss of node / volume A | HA scraper B + offsite snapshot of A | Zero monitoring blind spot; TSDB A restored within RPO |
| Brief remote endpoint outage | Local A/B + WAL retries (or 2nd destination) | Backlog drains cleanly inside WAL horizon |
| Remote outage past WAL horizon | Dedicated backfill/import or redundant architecture | Honest accounting—never claim auto-healing |
| Entire zone hosting both A & B lost | Cross-zone scrapers + offsite backups | Surviving domain maintains visibility |
| Query backend fails | Backend HA / query routing failover | Dashboards/queries meet availability SLO |
| Alertmanager instance dies | Clustered Alertmanager HA | Notifications continue deduplicated |
| Configs / rules deleted | Git / IaC / config backups | Rule evaluation restored identically |
| Local TSDB corruption | Verified snapshot + tested restore drill | Restored history passes query validation |

**No single feature handles every row of this table.**

### 11.2. Three-Layer Defense Architecture

~~~mermaid
flowchart TB
  App["Services / exporters"] --> PA["Prometheus A - zone 1"]
  App --> PB["Prometheus B - zone 2"]
  PA -->|"samples + replica=a"| RW["Remote metrics backend / HA dedup"]
  PB -->|"samples + replica=b"| RW
  PA --> AM["Alertmanager HA"]
  PB --> AM
  PA --> BA["TSDB snapshot / offsite backup"]
  PB --> BB["TSDB snapshot / offsite backup (if required)"]
  Cfg["IaC: configs, rules, secrets refs"] --> PA
  Cfg --> PB
  Cfg --> Rec["Restore process"]
  BA --> Rec
  BB --> Rec
  RW --> Q["Grafana / query layer"]
  PA -. "fallback local query" .-> Q
  PB -. "fallback local query" .-> Q
~~~

Three defensive layers:

1. **Scrape HA**: A and B independently scrape targets and evaluate rules.
2. **Remote metrics backend**: durable long-term storage/querying with HA dedup.
3. **Backup/restore**: offsite TSDB snapshots + configs/rules + tested drills.

### 11.3. Assign RPO Targets per Data Class

Illustrative organizational targets:

~~~text
Critical alerts:           monitoring blind spot < 2 minutes
Local TSDB DR:             max data loss 1 hour
Long-term remote metrics:  typical lag < 1 minute
Dashboard querying:        99.9% availability
Config/rule restore:       30 minutes
~~~

These are **example targets** requiring stakeholder review—never verified merely by checking `remote_write_samples_total`.

For critical alerts, actually test that **when A dies, B fires alerts**, rather than watching remote storage counters.

### 11.4. RTO Varies by Capability

- **Remote historical queries** stay online if R survives.
- **Local A queries** wait on A recovery or query failover.
- **Scraping** continues via B if HA is deployed.
- **Rule evaluation** continues only if B carries identical rules.
- **Snapshot restores** take time proportional to data size and I/O.
- **Alert routing** relies on Alertmanager cluster health.

A blanket claim like "Prometheus RTO = 5 minutes" is meaningless without specifying which capability is being restored.

### 11.5. Never Conflate RPO With Freshness

**Remote freshness/lag**: delay between source scrape and receiver availability.

**Backup RPO**: maximum unrecoverable gap upon primary loss under snapshot schedules.

**Monitoring availability RTO**: elapsed time until scraping/querying/alerting resumes.

All three can diverge:

~~~text
Current remote lag = 20 seconds
Last offsite snapshot = 6 hours ago
HA scraper B alive and alerting cleanly
~~~

None contradict each other—just never claim backup RPO is 20 seconds or local restore RTO is 20 seconds.

### 11.6. With a Durable Receiver, Can You Skip Local Backups?

That is a **deliberate policy trade-off**, not an automatic rule. If recovering local TSDB on A isn't required because R satisfies all historical needs, skipping per-node TSDB backups may be reasonable—**provided configs, rules, alert setups, and R's own backups/DR still meet RPO/RTO**.

Verify explicitly:

- Does R provide durable, replicated, backed-up storage meeting SLA?
- Do independent HA scrapers minimize sample gaps?
- How are outages exceeding WAL replay handled?
- Does R cover retention, access control, and export/restore needs?
- What works if R itself goes down?
- Do compliance rules require local TSDB restore points?

Never skip backups solely because "`remote_write` is enabled" when policy demands local TSDB recovery.

### 11.7. End-to-End Architecture Verification

A controlled DR exercise proves:

1. A and B scrape identical targets and never double-count after dedup.
2. B continues querying and alerting when A is isolated.
3. R keeps receiving fresh samples from B.
4. Alertmanager deduplicates notifications cleanly despite `replica` differences.
5. R drains queued backlogs cleanly after short outages.
6. Runbooks detect gaps and invoke backfills when outages exceed WAL limits.
7. Offsite snapshots from A restore cleanly into isolated environments.
8. Configs/rules match backed-up versions after restore.
9. Grafana fails over cleanly during an outage on A.
10. Actual measured RPO/RTO values and follow-up actions are logged.

Never run destructive isolation or disk-wipe tests on production outside approved maintenance; rehearse faults safely in staging/lab.

## 12. Scenario Lab: Match Each Failure to the Right Control

### 12.1. Scope and Safety

These scenario exercises use pre-defined hypothetical telemetry. **Do not crash production Prometheus nodes, wipe disks, or block production `remote_write` links.** In an authorized sandbox, inspect self-metrics, run queries, and simulate non-destructive faults under supervision.

Goal: never answer "`remote_write` handles it" until you have proven **scrape continuity, forwarding, remote querying, local restore, and alerting**.

### 12.2. Baseline Lab Scenario Data

~~~text
A: Prometheus-a, zone 1
B: Prometheus-b, zone 2
Scrape: both A and B scrape checkout every 15s
Remote R: ingests from both A and B
HA labels: cluster="production-vn", replica="a" or "b"
Local retention: 15 days
Remote retention: 365 days
TSDB snapshot A: taken & copied offsite every 6 hours
Alertmanager: HA, dedup verified after alert_relabel_configs
~~~

Hypothetical multi-component topology for analysis, not a live cluster inventory.

### 12.3. Case A — Only `remote_write` A → R Exists, No B

**Event:** Disk A dies completely at 12:00 while R stays up.

**Question:** What can R handle—and what can it NOT handle?

**Answer:** R keeps historical metrics ingested before 12:00 queryable. R cannot scrape new samples after 12:00, cannot evaluate A's alert rules, and lacks A's local config/WAL/TSDB snapshot to restore A. Unshipped tail samples in A's WAL are lost. Recovery requires rebuilding A from backup/IaC plus adding an HA scraper B for continuity.

### 12.4. Case B — Two Independent HA Scrapers

**Event:** A dies completely at 12:00 while B continues scraping the same targets.

**Expected Answer:** B keeps ingesting, querying, and firing alerts (if configured with rules/network). R keeps receiving B's stream. Verify remote HA deduplication and Grafana failover routing—never assume B's local TSDB is byte-for-byte identical to A's.

### 12.5. Case C — Double-Counted Metrics Across Two Replicas

The `checkout` target handles:

~~~text
replica=a: 100 requests/s
replica=b: 100 requests/s
~~~

Backend R lacks HA deduplication and a dashboard runs:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Answer:** Returns ~**200 requests/s** instead of the real 100/s. Enable backend/query-layer deduplication—`sum without(replica)` still sums both streams together.

### 12.6. Case D — 45-Minute Remote Outage

Timeline:

~~~text
12:00 R stops accepting writes
12:45 R recovers
12:50 Pending backlog begins draining fast
13:05 R catches up to live sample timestamps
~~~

As long as A/B retained WAL records and R handled catch-up load, **completeness can recover**. Never declare recovery finished at 12:45; inspect `queue_highest_timestamp` vs. `highest_sent`, permanent failures, and R queries spanning 12:00–12:45.

### 12.7. Case E — Six-Hour Remote Outage

Local retention on A is 15 days while R goes offline for 6 hours. Does R automatically backfill all 6 hours once back online?

**Answer:** **Not guaranteed.** The `remote_write` WAL replay horizon is finite (docs warn of risks past ~2 hours). Even though A's local TSDB blocks hold all 6 hours, standard `remote_write` does not scan historical blocks. Verify exact gaps and apply backend-supported backfill tools or record policy-approved data loss.

### 12.8. Case F — Computing Catch-Up Throughput

Given:

~~~text
New ingest demand: 100,000 samples/s
Receiver sustainable max: 150,000 samples/s
Pending backlog: 60,000,000 samples
Ideal spare capacity: 50,000 samples/s
~~~

Calculation:

~~~text
Time to drain = 60,000,000 / 50,000
              = 1,200 seconds
              = 20 minutes
~~~

Idealized minimum assuming steady rates and no further errors. At 90,000 samples/s capacity against 100,000/s ingest, backlog grows forever.

### 12.9. Case G — Timestamp Lag Check

Given:

~~~text
queue_highest_timestamp_seconds      = 1735732800
queue_highest_sent_timestamp_seconds = 1735732755
~~~

Lag:

~~~text
1735732800 - 1735732755 = 45 seconds
~~~

This indicates **~45 s sender queue timestamp lag**, not 45-second backup RPO. Watch for zero/empty gauges when queues initialize or stop.

### 12.10. Case H — Six-Hour Snapshot Schedule

Given:

~~~text
Last offsite snapshot A: 06:00
Disk A failed: 11:50
Restore duration: 45 minutes
~~~

Outcome:

- Window at risk of loss in snapshot-only recovery: **5h 50m**.
- Illustrative restore RTO: **45 minutes**.
- R holding more recent remote samples **does not magically patch A's local restore**.
- HA scraper B continues monitoring live without repairing A's older snapshot.

This cleanly separates **RPO**, **RTO**, **remote lag**, and **HA availability**.

### 12.11. Case I — `skip_head=true`

**Event:** Snapshot API returned 2xx, yet the operator passed `skip_head=true`.

**Answer:** Recent samples sitting solely in uncompacted Head memory/WAL may be missing from the snapshot. Query restored timestamps near snapshot time and reconcile with RPO rather than trusting HTTP 2xx alone.

### 12.12. Case J — Server B Only Enables `--web.enable-remote-write-receiver`

**Event:** B enables `--web.enable-remote-write-receiver` and A pushes samples to B, while B has no scrape targets or alert rules deployed.

**Answer:** B is not an HA scraper. If A dies, B retains only previously pushed history without scraping targets or evaluating A's rules—and Prometheus docs explicitly advise against using this receiver for large-scale push ingestion.

### 12.13. Case K — Two Ways Teams Claim "We Have Backups"

Team 1 saves TSDB snapshots on disk A itself; Team 2 copies snapshots offsite, tests restores, and backs up configs/rules separately.

**Answer:** Team 2 holds genuine DR evidence. Team 1 loses snapshots alongside disk A and has never verified restore integrity or config/rule recovery.

### 12.14. Read-Only Queries in an Authorized Lab

Inspect sender queues:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

And compare a concrete metric locally vs. on R:

~~~promql
up{job="checkout"}
~~~

Account for `replica`/`cluster` `external_labels` added on R and apply HA deduplication rules appropriately.

### 12.15. Lab Report Template

~~~text
CASE:
  Failure scenario:
  A scrape/query/alert status:
  B scrape/query/alert status:
  Remote sender queue/retry/lag:
  Receiver query time-range completeness:
  External label/HA dedup config:
  Last successful offsite snapshot:
  Restore test outcome:
  Actual or expected RPO:
  Actual or expected RTO:
  Gaps and non-goals:
  Required corrective actions:
~~~

Completion requires matching **each failure mode to its true protective mechanism**—never mistaking "metric exists in remote storage" for complete backup or HA.

## 13. Verification Exercises With Answers

### 13.1. Exercise 1 — Defining `remote_write`

**Question:** Does `remote_write` create a full TSDB snapshot including WAL, blocks, and `prometheus.yml`?

**Answer:** No. It streams time series samples plus optional metadata/exemplars/histograms per protocol/config. TSDB snapshots, configs, and rule files are separate artifacts needing separate backup workflows.

### 13.2. Exercise 2 — Do Two Prometheus Instances Sync Storage?

**Question:** Both A and B configure `remote_write` to backend R. Are their local WALs/blocks synced byte for byte?

**Answer:** No. Each server keeps independent local TSDB/WAL storage with slightly different scrape timestamps. Backend R ingests and optionally deduplicates both streams without syncing blocks backward between A and B.

### 13.3. Exercise 3 — Live Receiver, Dead Scraper

**Question:** Single scraper A dies while receiver R stays up. Will R continue collecting fresh samples?

**Answer:** No, unless another scraper/sender pushes them. R only serves historical queries for previously ingested data; continuous collection requires HA scrapers/agents.

### 13.4. Exercise 4 — Same-Volume Backups

**Question:** The snapshot API created `data/snapshots/...` locally, uncopied offsite, and the disk fails completely. Is the backup safe?

**Answer:** No. Snapshots sharing the same failure domain die with the disk. Copy offsite with integrity checks and run restore drills.

### 13.5. Exercise 5 — `skip_head=true`

**Question:** Can `skip_head=true` omit the newest samples from a snapshot?

**Answer:** Yes. Uncompacted Head data may be skipped; always verify restored timestamps against RPO rather than trusting HTTP 200 status.

### 13.6. Exercise 6 — Restored TSDB Won't Scrape or Alert

**Question:** After restoring a TSDB snapshot cleanly, Prometheus neither scrapes nor evaluates alerts. Why?

**Answer:** TSDB snapshots exclude `prometheus.yml`, rule files, file discovery configs, secrets, and deployment specs—those must be backed up and restored separately.

### 13.7. Exercise 7 — Local Retention Longer Than WAL Horizon

**Question:** Local retention is 30d while the remote receiver fails for 6h. Once recovered, will `remote_write` automatically backfill all 6h from compacted TSDB blocks?

**Answer:** Not guaranteed; `remote_write` reads a finite WAL horizon (tuning docs warn of data loss past ~2 hours). Historical gaps require separate backend-supported backfills.

### 13.8. Exercise 8 — Backlog Catch-Up Math

**Question:** Sender generates 100,000 samples/s, receiver absorbs max 150,000/s, and backlog sits at 60M samples. What is the ideal drain time?

**Answer:** `60,000,000 / (150,000 − 100,000)` = **1,200 s = 20 minutes** (idealized). At 90,000/s capacity against 100,000/s ingest, backlog never drains.

### 13.9. Exercise 9 — Pending Equals Zero

**Question:** `prometheus_remote_storage_samples_pending=0`. Can you declare all historical samples safely stored remotely?

**Answer:** No. Samples may have been relabeled out, rejected permanently, truncated from WAL, routed to the wrong tenant, or expired by remote retention.

### 13.10. Exercise 10 — Timestamp Lag

**Question:** Highest queued timestamp = 1,735,732,800; highest sent = 1,735,732,755. What is the lag, and is it your backup RPO?

**Answer:** **45 seconds** of sender queue progress lag—not snapshot backup RPO or proof of receiver query readiness.

### 13.11. Exercise 11 — Sustained HTTP 401

**Question:** Receiver returns 401 for 6 hours. Will the sender retry forever and send everything once the token is fixed?

**Answer:** No. Non-429 4xx errors do not normally retry like 5xx; batches may drop permanently and WAL truncation still applies. Alert on permanent errors early, fix auth, assess gaps, and backfill if needed.

### 13.12. Exercise 12 — Raising Queue Capacity 100×

**Question:** Does raising `queue_config.capacity` 100× turn `remote_write` into an infinite durable backup?

**Answer:** No. Memory queues and WAL bounds remain finite; huge capacities risk OOMing Prometheus and hurting scraping without expanding receiver throughput.

### 13.13. Exercise 13 — Write Relabel Dropping Staging

**Question:** `write_relabel_configs` keeps only `environment=production`, leaving staging absent remotely. Is the backend losing data?

**Answer:** No—that is **intentional filtering** by the sender. Never claim the receiver is a full backup of local TSDB while filtering outbound traffic.

### 13.14. Exercise 14 — Late `remote_write` Enablement

**Question:** A holds 30 days locally before enabling `remote_write` today. Does the receiver automatically receive the past 30 days?

**Answer:** No. `remote_write` streams the live WAL rather than scanning compacted blocks; backfill separately if needed.

### 13.15. Exercise 15 — Two Replicas Double-Counting

**Question:** A and B both scrape `checkout=100 req/s` and push with distinct `replica` labels to a non-dedup backend. What does `sum(rate(...))` return?

**Answer:** Roughly **200 req/s**, summing both replicas. `sum without(replica)` still doubles it—implement proper HA dedup or explicit source selection.

### 13.16. Exercise 16 — `external_labels` in Local Queries

**Question:** `external_labels.replica="a"` is set on A. Will local `up{replica="a"}` always return data?

**Answer:** No. External labels apply on outbound integration, not inside local raw TSDB series unless already present on the target.

### 13.17. Exercise 17 — Duplicate Alerts From Two Replicas

**Question:** R deduplicates metrics cleanly, yet Alertmanager dispatches duplicate notifications per service. Did remote metric dedup break?

**Answer:** Not necessarily. Alertmanager deduplicates on alert labels independently of remote storage metric dedup; strip differentiating `replica` labels with `alert_relabel_configs` and check Alertmanager grouping.

### 13.18. Exercise 18 — B Only Receives Samples

**Question:** B enables `--web.enable-remote-write-receiver` for A without any scrape configs or rule files. If A dies, does B fire A's alerts?

**Answer:** No. Receiving samples does not turn B into an HA scraper or rule evaluator; deploy scrapes, rules, Alertmanager targets, and query failover separately.

### 13.19. Exercise 19 — Is `remote_read` Restore?

**Question:** Does pointing `remote_read` at R pull all remote TSDB blocks back onto local A?

**Answer:** No. Remote Read fetches raw samples on demand for queries without restoring disk blocks, configs, or rules.

### 13.20. Exercise 20 — Agent Mode

**Question:** Prometheus Agent Mode scrapes and pushes cleanly. Can you query 30-day local history and evaluate alert rules on it like server mode?

**Answer:** No. Agent Mode trades local TSDB querying and rule/alert evaluation for lightweight scraping and forwarding.

### 13.21. Exercise 21 — Remote Write 2.0 Protobuf

**Question:** Switching `protobuf_message` to `io.prometheus.write.v2.Request` turns `remote_write` into a full backup?

**Answer:** No. V2 improves sample/metadata/histogram transport when supported on both sides, without backing up WALs, blocks, configs, or alert states.

### 13.22. Exercise 22 — Snapshot Schedule vs. RPO

**Question:** Last offsite snapshot at 06:00, disk dies at 11:50, restore takes 45 minutes. Identify the snapshot-only exposure window and restore duration.

**Answer:** At-risk exposure window = **5 hours 50 minutes**; restore duration = **45 minutes**. Remote write lag does not change snapshot-only RPO.

### 13.23. Exercise 23 — Querying When A Dies

**Question:** B keeps scraping fine while Grafana hardcodes Prometheus A's URL, so dashboards blank out when A dies. Does HA fail?

**Answer:** B's scraping survived, yet **query failover was omitted**. Test full paths—datasources, query routing, and Alertmanager—not just whether process B runs.

### 13.24. Exercise 24 — Three Storage Replicas on Receiver

**Question:** R maintains 3× storage replication, while A is the sole scraper. If A dies before scraping an error spike, can R's 3 replicas recreate it?

**Answer:** No. Storage replication protects **ingested samples**—you still need redundant scrapers to avoid collection gaps.

### 13.25. Exercise 25 — Meeting a Specific Recovery Requirement

**Question:** Requirement: "If disk A dies, restore local TSDB and alert rules on A within 1 hour." Does `remote_write` A→R alone meet this?

**Answer:** No. You need offsite snapshots meeting RPO, backed-up configs/rules, tested restore drills under a 1-hour RTO, plus ideally HA peer B keeping alerts active during recovery.

### 13.26. Exercise 26 — Long-Term Historical Reporting Only

**Question:** Local TSDB restores aren't needed per agent, yet 365-day metric queries are mandatory. Does `remote_write` into a durable 365-day backend fit?

**Answer:** Yes as part of the design **provided** receiver capacity, durability, retention, query SLAs, scraper HA, config backups, and gap/backfill handling are all verified—never promise `remote_write` alone guarantees 365 flawless days.

### 13.27. Passing Criteria

Mastery requires demonstrating:

- **`remote_write`** ships samples rather than cloning TSDBs/configs.
- **Snapshots** require offsite copies and restore drills.
- **HA A/B** deploy independent scrapers without auto-syncing local DBs.
- Queues/WAL provide bounded retries, not infinite backup.
- Backup RPO, remote freshness, and monitoring RTO are distinct metrics.
- Metric HA dedup and alert dedup operate independently.
- Receivers serve stored history without fabricating new scrapes or running A's rules.
- Everything is verified from targets through queries, alerts, and restores.

## 14. Implementation and Acceptance Checklist

### 14.1. Are Protection Goals Clearly Defined?

- [ ] Primary goals identified: **long-term querying**, **TSDB backup/restore**, **HA scraping/alerting**, or combinations?
- [ ] "Full backup" explicitly scopes **TSDB data** vs. **Prometheus configs/rules/Grafana/Alertmanager**?
- [ ] RPO/RTO broken down by capability and failure scenario instead of one generic number?
- [ ] Local retention, remote retention, freshness, and backup retention defined separately?
- [ ] Business owners signed off on acceptable outage gaps?
- [ ] Clear ownership assigned across local Prometheus, sender, receiver, query tier, backups, and Alertmanager?

### 14.2. Is `remote_write` Safely Configured?

- [ ] Sender scrapes targets cleanly and local metrics exist?
- [ ] Receiver URL/path/TLS/auth/tenant verified?
- [ ] `protobuf_message` matches receiver capabilities (v1 or v2)?
- [ ] Native histograms/exemplars/metadata verified end to end if enabled?
- [ ] Impact of `write_relabel_configs` (after `external_labels`) audited?
- [ ] Reporting metrics confirmed non-dropped; `sample_age_limit` checked against backlog policy?
- [ ] Destinations monitored individually via `remote_name`?
- [ ] Pending, queue lag, throughput, retries, permanent failures, and drops tracked?
- [ ] Early alerts trigger well before backlogs approach the WAL replay horizon?
- [ ] Team distinguishes local TSDB retention from WAL replay horizon?
- [ ] Gap/backfill procedures documented for prolonged outages instead of trusting auto-replay?
- [ ] Queues, shards, CPU/RAM, network, and receiver catch-up throughput sized?
- [ ] HTTP 2xx never treated as a full TSDB backup certificate?

### 14.3. Are HA Scrapers Genuinely Independent?

- [ ] Prometheus A and B placed across distinct failure domains without shared SPOFs?
- [ ] Both scrape identical targets independently into separate local TSDB/WALs?
- [ ] Scrape configs and rules managed consistently via IaC/version control?
- [ ] `external_labels` share `cluster` and differentiate `replica` per backend rules?
- [ ] Teams understand `external_labels` may not appear on raw local queries?
- [ ] Remote backend/query layer enforces **HA deduplication** on exact labels/tenant?
- [ ] Dashboards/aggregations avoid double-counting HA streams?
- [ ] Both A and B forward alerts to an HA Alertmanager cluster?
- [ ] `alert_relabel_configs` drops `replica` labels where needed for alert dedup?
- [ ] Verified B keeps scraping, querying, and alerting when A fails (not merely running)?
- [ ] Grafana/query layer fails over seamlessly if endpoint A dies?
- [ ] Out-of-band monitoring detects when either Prometheus instance vanishes?

### 14.4. Do Backups/Restores Have Concrete Evidence?

- [ ] TSDB snapshots taken via supported snapshot APIs?
- [ ] Admin API protected by auth/network controls and audited?
- [ ] `skip_head` setting chosen consciously against RPO?
- [ ] Snapshots **copied offsite**, never left solely on primary volumes?
- [ ] Checksums, manifests, version metadata, and retention recorded?
- [ ] Configs, rule files, service discovery, secrets, and deployment manifests backed up separately?
- [ ] Alertmanager and Grafana backed up per product requirements?
- [ ] Clean-directory, stopped-server restore procedure validated?
- [ ] Zero unsafe mixing of WAL/blocks across unrelated servers?
- [ ] Actual restore RTO measured in an isolated environment?
- [ ] Restored data queried across recent and historical timestamps validating Head coverage?
- [ ] Immutability/versioning applied where required for ransomware/deletion defense?
- [ ] Alerts watch stale snapshots, failed offsite uploads, or overdue restore drills?
- [ ] Local TSDB recovery stays distinct from remote backend recovery plans?

### 14.5. Incident Scenarios Verified

- [ ] Short 5xx/429 receiver fault: backlog builds and drains cleanly?
- [ ] 401/403 auth fault: permanent rejections caught and fixed well before WAL truncation?
- [ ] Multi-hour receiver outage: loss exposure documented and handled?
- [ ] Sender A crash/restart: local WAL replay and remote sender recovery clean?
- [ ] Disk/volume A lost: independent B keeps scraping and alerting?
- [ ] Both A and B network-partitioned: expected outage behavior documented?
- [ ] Remote query backend fails: local queries/alerts stay available?
- [ ] One Alertmanager node fails: notifications continue?
- [ ] Differing replica labels tested against both alert dedup and metric dedup?
- [ ] Receiver retention pruning verified against long-range business queries?
- [ ] Snapshot restore hits target RPO, RTO, and integrity?
- [ ] WAL-truncation historical gaps covered by gap detection and backfill policy?

### 14.6. Acceptance Sign-Off Template

~~~text
Service/module:
  OBSERVABILITY_METRICS_PROMETHEUS

Protection goals:
  Long-term query:
  Local TSDB restore:
  HA scrape/alert:
  Required RPO:
  Required RTO:

Data pipeline:
  Sender versions:
  Remote Write message versions:
  Receiver/backend versions:
  Endpoint/tenant scope:
  external_labels:
  write_relabel_configs:
  HA dedup config:

Evidence:
  A/B scrape and alert success:
  Remote pending/lag/failures:
  Remote query sample completeness:
  Alertmanager dedup check:
  Last offsite TSDB snapshot:
  Backup integrity:
  Restore drill and duration:
  Observed data gap:
  Known unsupported scenarios:

Decision:
  PASS / FAIL / CONDITIONAL
  Reviewer:
  Date/time in UTC:
  Follow-up actions:
~~~

Anything unproven stays marked **CONDITIONAL** or **NOT VERIFIED**—never claim "`remote_write` guarantees zero data loss."

## 15. Summary and Official References

### 15.1. Ten Rules to Remember

1. **`remote_write` forwards samples**—it does not clone local TSDB blocks, WALs, configs, or rules.
2. **A remote receiver is a data sink**, never automatically an HA Prometheus scraper.
3. **Local WAL has a finite replay horizon**; prolonged outages drop unsent remote samples even while local blocks remain intact.
4. **TSDB snapshots are restore checkpoints** requiring offsite copies, retention management, and restore drills.
5. **`skip_head=true`** can omit recent uncompacted data from snapshots.
6. **Two HA Prometheus servers scrape independently** without default bidirectional local DB synchronization.
7. **Metric HA dedup** happens in the backend/query tier; **alert dedup** happens in Alertmanager/alert labels.
8. **Remote read, federation, and Agent Mode** serve distinct goals—none replace snapshots or HA scrapers.
9. **Backup RPO, remote data freshness, and monitoring RTO** are three separate quantities.
10. **Base sign-off on restore drills, query reconciliation, and failover tests**—not a bare HTTP 200 or `pending=0`.

### 15.2. Quick Decision Table

| Goal | Choose Appropriate Mechanism | Do Not Confuse With |
|---|---|---|
| Long-term centralized metric history | `remote_write` + durable/queryable backend | Full TSDB backup |
| Restore local TSDB after disk loss | Snapshots + offsite copies + restore drills | Receiver still holding samples |
| Keep scraping if one Prometheus dies | Two independent Prometheus instances across failure domains | Two remote URLs on one sender |
| Keep alerts firing if one server dies | HA rule evaluation + Alertmanager HA | Remote storage alerting automatically |
| Avoid double-counting HA streams | Backend/query-layer HA dedup | `sum without(replica)` |
| Avoid duplicate A/B alerts | `alert_relabel_configs` + Alertmanager dedup | Remote metric deduplication |
| Query additional remote history | `remote_read` or direct backend query API | Restoring local WAL/blocks |
| Scrape & ship centrally with low footprint | Prometheus Agent Mode | Full local querying and alerting |
| Recover gaps after long outages | Gap detection + backend-supported backfill | Raising queue capacity post-incident |
| Meet DR / compliance mandates | Multi-artifact backups, RPO/RTO, restore drills | Simply enabling `remote_write` |

### 15.3. Official Prometheus Documentation

1. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shard queues, retries/backpressure, and prolonged-outage data loss risks.
2. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/WAL/blocks, snapshots, backup consistency, retention, and filesystems.
3. [Prometheus — HTTP API, TSDB snapshot](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot): Admin API flag, POST snapshot, `skip_head`, and snapshot directory.
4. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `write_relabel_configs`, `external_labels`, `queue_config`, `alert_relabel_configs`, and `remote_read`.
5. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): protocol, timestamps, labels, retries, and HTTP semantics.
6. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): v2 Protobuf, metadata, histograms, start timestamps, and compatibility prerequisites.
7. [Prometheus — Prometheus Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): optimized scrape/remote-write footprint and disabled local server features.
8. [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): raw sample retrieval, `external_labels` handling, and API caveats.
9. [Prometheus — Frequently asked questions](https://prometheus.io/docs/introduction/faq/): running HA Prometheus servers, remote deduplication, and Alertmanager deduplication.
10. [Prometheus — Architecture overview](https://prometheus.io/docs/introduction/overview/): pull scraping, local TSDB, rules, and Prometheus node independence.
11. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): selective metric scraping between Prometheus servers—not full TSDB sync.
12. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule evaluation and recorded series.
13. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, and alert labels.
14. [Prometheus — Alertmanager high availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA notifications and Alertmanager clustering.
15. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labelsets, time series identity, and timestamps.
16. [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): compatibility and Remote Write options.

### 15.4. Additional References

17. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, lookback, and staleness when checking gaps.
18. [Grafana Labs — Troubleshoot remote write issues](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/): backlog metrics, WAL watcher, highest sent timestamps, and retry analysis.
19. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): selecting the right datasource/query tier across local vs. remote validation.
20. [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations): contrasting Remote Write, Remote Read, receiver mode, and backends.

**Version note:** Remote Write 2.0, native histograms, metadata, self-metric names/labels, and queue flags evolve across sender/receiver releases. Remote Write 2.0 remains experimental in the specification—never enable it solely from example snippets. **Always match documentation and test results against your actual deployed release.**

**Conclusion:** **`remote_write` is a sample-forwarding stream**—not a complete TSDB backup and not a synchronization protocol between two Prometheus servers. To **retain long-term metrics**, deploy a durable receiver/backend while monitoring lag, retention, and gaps. To **recover from disk loss**, maintain offsite snapshots, backed-up configs/rules, and regular restore drills. To **survive node failures without blind spots**, operate two truly independent HA Prometheus scrapers with query failover, proper HA deduplication, and HA Alertmanager. Only when all **three separate goals** pass concrete verification can an operations team credibly commit to RPO, RTO, and monitoring availability targets.
