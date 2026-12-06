# Assessing Connectivity Loss, Capacity Exhaustion, and Storage Errors

An API may report "database unavailable," yet users could be experiencing at least three very different incidents: **the network path to data is broken**, **storage space or resource limits are exhausted**, or **the storage subsystem can no longer read/write reliably**. These situations can cascade: a stalled replication slot retains WAL and fills the filesystem; the database rejects writes; application connection pools back up; customers ultimately see timeouts. Misdiagnosing this as a network glitch and raising retries can exhaust more connections and disk. Deleting WAL files to "free up space" can destroy data recoverability.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to detect and classify impact by service journey, organize Incident Command, locate bottlenecks, mitigate safely, protect intact data, verify recovery, handle emergency communication, write blameless postmortems, refine runbooks, and run drills.

> **Principle:** "Cannot connect" **does not prove data was lost**. "Disk full" **does not authorize arbitrary file deletion**. "Pod Running" or "database responding again" **does not prove durable writes, accurate data, or cleared backlogs**. Separate symptoms across applications, networks, data services, filesystems/volumes, and storage hardware, then select authorized and verifiable actions.

SEV levels, thresholds, service names, observation commands, and scenarios in this lesson are **for training only**, not approved production policies or execution instructions. Any changes to write paths, data deletion, disk resizing, DB restarts, failovers, restores, or permissions must follow your runbooks, authority, security requirements, and change-management processes.

## 1. Looking from Users Down to the Storage Layer

### 1.1. Path of a Data Transaction

```mermaid
flowchart TD
    U["User / Client"] --> G["Gateway / Load Balancer"]
    G --> A["Application / Connection pool"]
    A --> N["DNS / Network / TLS / Auth"]
    N --> P["DB endpoint / Proxy"]
    P --> DB["Database Engine"]
    DB --> FS["Filesystem / Volume / Tablespace"]
    FS --> ST["Block Storage / Device / Cloud"]
    DB --> WAL["WAL / Transaction Log"]
    WAL --> REP["Standby / CDC / Backup"]
    DB --> Q["Outbox / Queue / Search / Warehouse"]
```

A low-level fault can surface across many higher layers. For instance, slow writes caused by fsync or I/O errors hold transactions open longer, exhausting connection pools and causing gateway timeouts. Tweaking gateway configs cannot fix the root fault.

### 1.2. Classifying by Failure Point

| Category | Possible Fault Points | Symptoms | What Cannot Yet Be Concluded |
|---|---|---|---|
| **Connectivity loss** | DNS, routing, network, TLS, proxy, auth, DB listener | Connection refused, connect timeout, reset, handshake error | Dataset is lost or disk failed |
| **Connection exhaustion** | App pools, proxy/server session limits | Rising pending acquires, pool timeouts, too many clients | Network is broken or DB storage is full |
| **Capacity exhaustion** | Filesystem bytes, volumes, tablespaces, WAL, temp, object quotas | `ENOSPC`, "No space left", allocation errors, write rejections | Entire DB is unreadable or data is gone |
| **Inode/quota exhaustion** | Inodes, per-user/project quotas, container ephemeral storage | Cannot create new files despite free GBs, quota exceeded | Physical disk ran out of bytes |
| **Storage errors** | Block devices, filesystems, cloud volumes, controllers, object stores | `EIO`, read-only remount, fsync error, timeouts, corruption | Fixable by deleting files or restarting |
| **Replica / secondary read path** | Standbys, caches, read models, CDC | Stale reads, unseen writes, replica lag | Source-ACKed writes vanished |

Apply **multiple labels when needed**: a full primary disk plus growing standby replication lag can simultaneously break write availability and degrade freshness.

### 1.3. Four Impact Dimensions Always to Check

- **Availability:** do user reads/writes on the serving path finish on time?
- **Durability/completeness:** do committed writes remain durable and recoverable?
- **Correctness:** does read/written data obey invariants, states, tenants, and business relationships?
- **Freshness:** are replicas, caches, CDC pipelines, and reports fresh enough for users?

Never substitute a single metric like `DB up`, `disk_used_percent`, or `pod Ready` for all four questions.

## 2. Initial Triage: Framing Time and Consequences

### 2.1. Describing the Incident in User Journey Terms

A useful description:

> "Since 10:12 ICT, 14% of order-creation requests for tenant group A have timed out. Requests stall while waiting to connect to the database. On the primary, the transaction-log filesystem is nearing its limit; we do not yet know whether timed-out requests committed."

This beats "DB is dead" because it separates **consequence**, **signal**, and **unknowns**.

During initial triage, capture:

1. **Journey and deadlines:** checkout, transfers, authentication, reporting, inventory updates, event ingestion.
2. **Reads vs. writes:** do reads still work? Are writes rejected outright or timing out post-commit?
3. **Scope:** tenants, regions, shards, AZs, app versions, endpoints, transaction types.
4. **Timeline:** first failure, peak impact, latest known good, and nearby changes.
5. **Telemetry quality:** are signals updating, with adequate sample counts and coverage?
6. **Data risk:** ACKed commits, pending transactions, unverified backups/replicas, and RPO?
7. **Secondary paths:** queues, CDC, WAL retention, payment partners, emails, billing, or active jobs.
8. **Authorized roles:** IC, service owner, DBA, storage/SRE, network, business/security as needed.

### 2.2. Incident Milestones Can Diverge

Illustrative timeline:

| Milestone | Assumed Time | Meaning |
|---|---|---|
| Storage at 92% | 10:02 | Early warning signal; not necessarily impacting users yet |
| Abnormal WAL growth | 10:07 | Possibly tied to replication slots or transaction load |
| First failed write | 10:12 | Evidence that availability is impacted |
| Client timeouts | 10:13 | User-facing consequences emerge |
| IC engaged | 10:15 | Incident coordination begins |
| Authorized pause of secondary batch | 10:18 | Mitigation does not mean disk is safe yet |
| Verified new writes succeed | 10:26 | Must still reconcile pending work and durability past this time |

**When 5xx stops does not mark the end of data harm.** Earlier timed-out transactions may have committed, and downstream backlogs may still be climbing.

## 3. Distinguishing Connectivity Errors by Failure Stage

### 3.1. Connect, Authenticate, Acquire, and Execute Are Distinct

```text
Client request
  -> DNS resolution
  -> TCP/network route
  -> TLS negotiation
  -> authentication/authorization
  -> borrow connection from app/proxy pool
  -> send SQL/command
  -> wait for query/transaction
  -> receive result/commit acknowledgement
```

Systems measure slightly different sequences: pool acquisition can precede opening a new connection; proxies may use session pooling, transaction pooling, or multiplexing. What matters is **instrumentation defining exact measurement boundaries**.

| Symptom | Likely Layer | Independent Verification |
|---|---|---|
| `name resolution failed` or wrong resolution in one region | DNS, resolver caches, endpoint failover | Regional DNS records, TTLs, resolver telemetry |
| `connection refused` | Listener/proxy not accepting, firewall reject, wrong endpoint | Actual endpoint, listener health, network policy, and ports |
| `connect timeout` | Routing, firewall drops, network partition, saturation, or accept queue full | Policy-compliant traceroute, TCP telemetry, network flows, server logs |
| `TLS handshake error` | Certificates, trust chains, TLS versions, clock skew | Cert validity, client/server versions, handshake logs |
| `authentication failed` | Secrets/credentials, permissions, expired tokens, auth backend | Auth audits, rotation timelines—never leak secrets |
| `pool acquire timeout` | Long-held connections, leaks, pool caps, proxy/DB limits | Active/idle/pending counts, hold time, connection budget |
| `statement timeout` | Slow queries, locks/I/O, or DB congestion | Query/wait events, execution vs. lock wait |
| `connection reset after commit attempt` | Network/proxy/DB closed connection after command may have committed | Transaction IDs/idempotency keys, server audits, reconciliation |

**Never replace "connect timeout" with "DB down."** The database may still serve other clients while only one network path is broken.

### 3.2. Single-Point Testing Traps

- Connecting successfully from a bastion does not prove **application pods in another region** can connect.
- Successful DNS resolution does not prove **TLS, auth, or SQL** works.
- An open TCP port does not prove **transactions can commit**.
- `SELECT 1` succeeding does not prove write tablespaces have free space.
- Reading from a replica does not prove the primary can write.
- A green continuous health check does not mean user-facing connection pools aren't exhausted.

End-to-end checks should originate from the **affected network path, role, tenant, permissions, and business operation**, using policy-approved test data.

## 4. Connection Pool Exhaustion Can Look Exactly Like Network Failure

### 4.1. Three Places Connections Run Out

| Layer | Limit | How to Measure |
|---|---|---|
| **Application pool** | Simultaneous connections one process/pod may borrow | `active/borrowed`, `idle`, `pending`, acquisition waits, hold times |
| **Connection proxy** | Client sessions, server sessions, proxy wait queues | Proxy pool/client/server metrics and wait queues |
| **DB server** | Session/process/connection limits, reserved slots | Sessions per app, connection-creation errors, resource budget |

A DB may have plenty of spare slots while apps starve due to **long holds** or leaks. Conversely, raising pools across 20 pods can exhaust actual server slots.

### 4.2. Theoretical Ceiling Example

```text
20 pods x 18 connections/pod = 360 potential app connections

DB max_connections = 300 (assumed)
Plus other services + admin/reserved connections
=> App ceiling > server budget if all pools open simultaneously
```

This is a **theoretical ceiling**, not active open count. With PgBouncer or proxies, server sessions differ from client connections depending on pool mode. Never blindly raise `max_connections`: every session costs memory/resources, and added concurrency can worsen lock or I/O contention.

### 4.3. How to Verify

1. Measure acquisition waits and pending counts on **failing pods specifically**, not just deployment averages.
2. Compare borrowed/idle counts against actual DB sessions and proxy telemetry.
3. Check for transactions stuck on locks or storage I/O holding connections open.
4. Check retry storms, autoscales, independent pools in jobs/batches, and connection leaks.
5. Distinguish a borrowed app connection appearing **`idle` on the DB** from one actually free in the app.
6. Adjust pools, concurrency, or admission controls only after assessing impact with authorized owners.

Pool saturation is often a **downstream symptom of disk write latency**. Ignoring DB storage while shrinking acquire timeouts only makes apps fail faster.

## 5. "Out of Space" Is Not Just One Percentage Metric

### 5.1. Distinguishing Resource Limits

| Resource | Shortage Example | Symptom |
|---|---|---|
| **Filesystem bytes** | Data/WAL/log volume near 100% | Cannot allocate blocks; `ENOSPC` |
| **Inodes** | Millions of tiny files exhaust inodes despite free bytes | Cannot create new files or directory entries |
| **User/project quota** | User/pod/namespace hits configured cap | `EDQUOT` / quota exceeded despite free filesystem space |
| **Container ephemeral storage** | Local logs/tmp/layers exceed cap | Evictions, crashes, write failures, node pressure |
| **Persistent volume / PVC capacity** | DB volume out of free blocks | DB write failures, PVC pressure |
| **Tablespace** | One tablespace full while others have space | Only tables/indexes on that tablespace fail |
| **WAL / transaction logs** | WAL retained by stalled slots/replicas/backups | WAL filesystem fills; commits may fail |
| **Temp / sort spills** | Large queries spill temp files to constrained mount | Queries fail/abort without data volume being full |
| **Backup/snapshot retention** | Snapshots, local backups, or archives accumulate | Free capacity drops; recoverability hinges on retention |
| **Object storage quotas/limits** | Bucket/account caps, request throttles, incomplete multiparts | Uploads/writes rejected or throttled; errors vary by provider |
| **Thin-provisioned storage** | Guest sees free space while backend pool runs dry | I/O or write failures invisible to guest `df` |

**Never treat the shell's current filesystem as representative of the database.** Data, WAL, temp, logs, backups, and persistent volumes often sit on separate mounts and devices.

### 5.2. Logical vs. Physical Capacity Differences

- `df -h` shows per-mount filesystem capacity, not whether the backend storage pool has physical blocks left.
- `df -i` inspects inodes, not cloud-provider quotas.
- `du` sums reachable directory space under current permissions; it can diverge from `df` due to unlinked-yet-open file handles, snapshots, filesystem metadata, or reserved blocks.
- Database statistics report logical object sizes, **not free space across mounts**.
- A Kubernetes PVC showing a requested size does not prove the node filesystem resized, the backend is healthy, or object quotas remain.

If `df` shows nearly full while `du` cannot explain it, **never delete files at random**. Engage storage/DB owners to check open handles, mounts, snapshots, and backend accounting.

## 6. Why WAL, Replication Slots, and Temp Files Trigger Incidents

### 6.1. WAL Is a Recovery Mechanism, Not Routine Application Logs

In WAL-based databases, durable logs support crash recovery and replication. WAL grows rapidly when:

- Writes, updates, deletes, or bulk imports spike.
- A replica or CDC subscriber lags or disconnects.
- An unconsumed replication slot prevents WAL recycling.
- Archiving or backup processes fail, blocking WAL reclamation.
- Long-running transactions or snapshots hold back cleanup and maintenance.
- Batches/migrations rewrite many indexes or tables.

When the WAL filesystem fills, **commits and safe restarts are endangered**. **Never manually delete WAL files inside the data directory** or alter checkpoints/slots for "quick relief" without a runbook and DBA sign-off on durability/RPO impact.

### 6.2. Propagation Chain Diagram

```mermaid
flowchart TD
    A["Replica / CDC consumer stalls"] --> B["WAL retention / slot holds logs"]
    B --> C["WAL filesystem free space drops"]
    C --> D["DB write/fsync fails or slows"]
    D --> E["Transactions hold connections / roll back"]
    E --> F["App pool pending & timeouts climb"]
    F --> G["Client retries amplify load"]
    G --> H["User harm and risk of lost/duplicate ops"]
    B --> I["Requires RPO, replication, retention review"]
```

This path is **not a universal law for every DB**, yet it is a classic mechanism to watch for. Tuning connection pools alone masks mounting disk pressure.

### 6.3. Temp Files and Query Spills

Large sorts or hashes spill temporary files when memory or plans fall short. If a dedicated temp filesystem fills:

- Queries fail even though source data tables remain intact.
- Batches/reports break, creating backlogs.
- Retrying heavy queries compounds the exhaustion.
- Heavy I/O can starve live transactions sharing the device.

You may **defer reports or throttle concurrency under authority** to stop growth, but never manually delete DB-managed temp files. Have owners confirm file lifecycles and post-failure cleanup.

### 6.4. Inodes and Quotas: Free GBs Are Insufficient

A filesystem at 40% byte usage can still run out of inodes if millions of small files exist. A namespace can hit project quotas despite abundant physical storage. Check **bytes, inodes, quotas, and exact data placement**—each has distinct limits, permissions, and expansion procedures.

## 7. I/O and Filesystem Errors: Preserve Evidence Instead of Retrying Blindly

### 7.1. Storage Errors Carry Different Meanings

| Symptom | Possible Interpretation | Required Steps Before Fixing |
|---|---|---|
| `ENOSPC` / "No space left" | Out of blocks, inodes, or corresponding limits | Identify exact mount/quota and growth source |
| `EDQUOT` | Quota exceeded | Check quota policy, namespace/project/user |
| `EIO` / I/O error | Hardware, filesystem, backend, or I/O path fault | Preserve evidence, check volume health and data integrity |
| Unexpected **read-only** filesystem | System self-protected after error or config changed | Determine root cause; never remount RW without checks |
| Spiking I/O latency/timeouts | Storage throttling, overloaded backend, or network storage | Inspect latency, queue depth, IOPS/throughput, error trends |
| Checksum/page corruption | Potential physical data damage; verify against source of truth | Engage DBA/storage owner; check verified snapshots/backups |
| Volume detached/unmounted | PVC/device/attach controller or topology fault | Check volume state and multi-writer risks |
| Object store errors/throttles | Quotas, rate limits, auth, endpoints, or backend faults | Separate 403/429/5xx, retry policies, object states |

**Never assume adding retries for I/O errors is safe.** For writes, verify whether transactions committed; for object uploads, partial multipart uploads or object versions may exist depending on provider semantics.

### 7.2. Being Able to Read Does Not Prove Durable Writes Work

A database may serve `SELECT`s from cache or warm pages while `fsync`/WAL writes fail. Availability checks must test **read and write paths separately**; production write checks should run only via **pre-designed synthetic transactions** with approved privileges and cleanup. Never insert ad-hoc "test" records into real tables and manually delete them later.

### 7.3. Distinguishing Corruption from Unavailability

- **Unreadable due to I/O timeouts** does not prove on-disk data is corrupted.
- **Verified checksum mismatches or page corruption** are physical integrity evidence requiring DBA handling.
- **Readable replicas** do not prove replicas hold every ACKed commit.
- **Existing backups** do not prove backups are consistent or restorable.
- **Green disk health** from a cloud provider can coexist with app errors due to quotas, mounts, or connections.

When corruption is suspected, prioritize preserving usable copies, logs, and replicas; never run "online" filesystem repairs or overwrite devices without an owner-approved plan.

## 8. OS and Kubernetes Evidence: Read-Only Observation

### 8.1. Observational Linux Commands

These commands illustrate what questions to ask; **never assume Windows, containers, or cloud environments expose all of them**. Run only within access permissions and runbooks, preferring monitoring platform snapshots when commands add load.

```bash
# View mounted filesystems and space without deleting data
df -h
df -i

# View block devices/volumes as supported by host
lsblk

# View mounts and filesystem types
mount
```

**How to read:** identify the **exact mounts for data, WAL, temp, logs, snapshots, and backups**. Free bytes in `df -h` paired with 100% in `df -i` explains file-creation failures. Inside containers, pod mounts differ from node mounts; guest filesystem stats never substitute for cloud backend capacity.

If `iostat` and permissions are available, inspect device read/write throughput, queues, and wait times; **never equate one fixed `await` threshold with failure**, as SSD, local, and network volumes differ.

### 8.2. Read-Only Kubernetes Observation

```bash
# Use only on authorized clusters and namespaces
kubectl get pods -n <namespace>
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get events -n <namespace>
```

Replace placeholders with authorized values and never edit PVCs ad hoc. Commands require RBAC privileges, and `Bound` status does not prove the node filesystem resized, the app mounted it properly, or the storage backend is error-free.

Platform signals to inspect:

- Actual PVC/volume capacity and resize state.
- Events: mount/attach failures, node disk pressure, evictions, write errors.
- Container restarts and ephemeral storage usage.
- Storage-class/volume topology and multi-attach errors.
- Per-volume latency, IOPS, throughput, and throttling.
- Readiness/liveness and app logs **alone cannot prove durable write capability**.

### 8.3. Commands Never to Improvise Mid-Incident

Never run actions like these hastily just to turn dashboards green:

- Deleting files in the **database data directory, WAL, journal, or checkpoints**.
- Deleting backups, snapshots, audit logs, replication slots, or DLQs without analysis and approval.
- Running `fsck` or filesystem repair on a mounted, active read-write device.
- Formatting/reinitializing, force-attaching a volume to two writers, or remounting read-write during I/O errors.
- Mass-restarting or failing over before verifying durability, leader fencing, and RPO.
- Raising disk quotas/pools beyond authority or triggering resource contention.
- Skipping retries, offsets, or ACKed events to shrink backlog metrics.

Every production change requires a consequence analysis, approval, and verification plan. Even observational commands must **bound load, frequency, and sensitive data exposure**.

## 9. PostgreSQL: Read Queries to Locate Impact

### 9.1. Scope and Limitations

These PostgreSQL `SELECT` examples assume matching columns and **valid monitoring privileges**. They are not universal scripts across versions or managed services. `pg_stat_activity` and `pg_replication_slots` may require elevated roles. Point-in-time snapshots **do not show trends** and do not prove data correctness.

### 9.2. Inspecting Waiting Sessions and Transactions

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC
LIMIT 50;
```

To inspect long transactions holding connections:

```sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 50;
```

Do not conclude the disk is full just because sessions wait on I/O; nor conclude network failure simply because sessions disappear. Correlate app acquire latency, DB logs, filesystem/volume metrics, and infra events over the same window.

### 9.3. Measuring Logical Database Size

```sql
SELECT
    current_database() AS database_name,
    pg_database_size(current_database()) AS database_bytes,
    pg_size_pretty(pg_database_size(current_database())) AS database_size;
```

Logical DB size **is not filesystem free space**. It can exclude WAL, archives, backups, temp files, and other volumes. When the DB is unreachable, never force this query; inspect storage/managed-service telemetry instead.

### 9.4. Detecting Slots Risking WAL Retention

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

- `restart_lsn` indicates the oldest WAL the primary may need to keep for that slot.
- `confirmed_flush_lsn` applies to logical slots and may be NULL for physical slots.
- `active=false` is just a snapshot; inspect progress history, dependent consumers, and retention.
- An unadvancing slot retains WAL, yet **never drop slots arbitrarily** to free space—it can break CDC/replication continuity.

### 9.5. Seeing Which Standbys Receive WAL from Primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Disconnected standbys may **vanish** from results. `replay_lag` can be NULL when idle; **never read NULL as 0**. WAL progress lag **does not prove orders replicated accurately in business terms**.

### 9.6. Correlating DB Metrics with Storage and Users

Compare within the same window:

| Source | Signals | Follow-Up Verification |
|---|---|---|
| App traces | Connect/acquire/query/commit waits | Which stage is truly bottlenecked? |
| DB sessions | Wait events, transaction age, session counts | Locks/I/O, held connections, or capacity limits? |
| DB/storage logs | `fsync`/write/`ENOSPC`/`EIO` | Which mount/volume; new or recurring errors? |
| Filesystem/volume | Free bytes/inodes/quotas, latency/I/O errors | Growing/shrinking; sufficient backend capacity? |
| WAL/replication | Slot progress, backlogs, receiver health | RPO risk, WAL retention, or stale replicas? |
| Business SLIs | Committed transactions, accurate reads, user impact | Has recovery actually occurred? |

## 10. Calculating Time-to-Full Instead of Watching "% Used" Alone

### 10.1. Time-Aware Capacity Calculation

Suppose a 500 GiB WAL filesystem has 35 GiB free; WAL is generated at 2 GiB/min while archived/recycled at 1 GiB/min under current conditions:

```text
net_growth_rate = produced_per_minute - reclaimed_per_minute
                = 2 GiB/min - 1 GiB/min = 1 GiB/min

approx_time_to_full = free_space / net_growth_rate
                    = 35 GiB / 1 GiB/min = 35 minutes
```

This is a **steady-state estimate**, not an exact forecast or guarantee of when disk hits zero. Workload surges, archival failures, retention changes, or filesystem reserved blocks can shorten it sharply. If net growth rate is non-positive, "time to full" does not apply.

### 10.2. Metrics to Watch in Parallel

- **Free space actually allocatable** by the DB on the target mount, not total capacity.
- **Growth rate** and **reclamation rate** over stable windows, separating batches/peaks.
- **Available inodes** and remaining quotas.
- **Retained WAL bytes** held by consumers/slots/archivers, plus backlog trends.
- **Volume expansion lead time** and approved provider/storage-class limits.
- **Recovery headroom:** restarts, checkpoints, repairs, compactions, or replays may require extra space.
- **Freshness of logs/metrics:** a dashboard stalling during log-ingest failure can hide the final cliff.

Never wait for 100% filesystem usage before escalating; action priority hinges on **consequence, irreversibility, and time-to-full**.

## 11. Decision Tree: Separating Connectivity, Capacity, and I/O Errors

```mermaid
flowchart TD
    A["Users report DB/storage unavailable or slow"] --> B["Identify read/write journeys, tenants, regions, commit uncertainty"]
    B --> C{"Errors before SQL reaches DB?"}
    C -->|"Yes / suspected"| D["Check DNS, TCP, TLS, Auth, Pool/proxy, DB listener"]
    C -->|"No / unclear"| E["Check DB waits, filesystems, volumes, WAL, I/O errors"]
    D --> F{"Pool acquire or DB slots exhausted?"}
    F -->|"Yes"| G["Separate leaks, long transactions, retries, connection budget"]
    F -->|"No"| H["Verify network/auth/DNS/endpoints along exact client path"]
    E --> I{"ENOSPC/EDQUOT or bytes/inodes/quota at limit?"}
    I -->|"Yes"| J["Pinpoint mount, WAL/temp/log/PVC, growth source; preserve evidence"]
    I -->|"No"| K{"EIO/read-only/abnormal latency?"}
    K -->|"Yes"| L["Engage DBA/storage owner; protect data and check integrity"]
    K -->|"No"| M["Inspect locks/CPU/IO, replicas, or secondary paths"]
    G --> N["IC selects smallest authorized mitigation"]
    H --> N
    J --> N
    L --> N
    M --> N
    N --> O["Verify no new harm, user journeys, WAL, integrity, backlogs"]
    O --> P{"Recovery gates met?"}
    P -->|"No"| B
    P -->|"Yes / residual owned"| Q["Monitoring/resolved per policy, postmortem"]
```

This is a **guiding tree**, not mutually exclusive branches. A failing disk can simultaneously trigger query timeouts and connection pool exhaustion. Maintain a list of **observed / suspected / unknown** items and update it as evidence arrives.

## 12. Choosing Safe Mitigations by Incident Type

### 12.1. Containment Matrix

| Branch | Authorized Runbook Actions | Risks / Trade-offs |
|---|---|---|
| DNS/route/proxy failure | Verify endpoints, failover routes, or failback per design | DNS caches, stale sessions, split-brain if misrouted |
| Auth/TLS failure | Restore credentials/certs/configs from trusted source per policy | Never disable TLS/auth as a "quick fix"; security risk |
| Pool saturation | Cap concurrency/retries, fix leaks/long transactions, controlled routing | Cuts throughput; raises timeouts if capped wrongly |
| Filesystem filling from batch | Defer/pause non-critical space-consuming sources | Backlogs and business deadlines; watch still-running jobs |
| WAL retention/slots | Coordinate with DBA/CDC owner to fix consumers and valid WAL retention | Dropping slots / skipping offsets risks losing data recovery |
| Temp/logs consuming space | Identify sources, apply policy retention/rotation, throttle heavy queries | Never delete DB-managed temp/WAL; snapshot evidence first |
| PVC/volume low capacity | Evaluate approved resize and backend limits | Resizing won't fix corruption; filesystem expand needs its own step |
| I/O errors / degraded storage | Protect good copies, check replicas/backups, shift load per plan | Failover risks dropping ACKed commits; continued writes worsen damage |
| Object store quota/throttle | Throttle requests, backoff with jitter, handle quotas with owner | Retention/multipart states, retry/idempotency, deadlines |
| Recovery workload adds pressure | Throttle secondary load; pick safe repair windows | Overly broad pauses cut availability; align with business |

**Containment may intentionally degrade the service** to protect correctness or data. Log scope, approver, timestamp, and customer impact.

### 12.2. "Adding Disk Space" Is Not Full Recovery

A successful resize may let the DB write again, yet:

- Earlier transactions rolled back or left partial state.
- WAL archiving or replication remains stuck; the disk will fill again in an hour.
- Pre-error inputs may be missing or duplicated by retries.
- Replicas/CDC still lag; dashboards remain stale.
- Paused secondary batches await processing.
- The filesystem or storage backend retains residual I/O errors.

Therefore **measure post-resize growth rates**, address root causes, reconcile transactions, and verify business SLIs.

### 12.3. Restart/Failover Is Not a Cure-All Button

- Restarting the DB causes extra disruption and erases in-flight context if evidence wasn't captured.
- Failing over to an async standby missing WAL can **lose ACKed writes**.
- Old cluster leaders must be fenced properly to prevent **dual writers**.
- Failover won't fix shared quotas or misconfigurations across nodes.
- Read-only/degraded mode helps contain harm but does not restore write availability.

Execute only under **tested plans, authority, and verified RPO/RTO**—never merely to turn health checks green.

## 13. Preserving Data, Transactions, and Recoverability

### 13.1. On Client Timeouts, Commit State May Be Unknown

Suppose:

1. Client sends `CreatePayment` with `payment_intent_id=P-801`.
2. DB commits successfully, yet the network resets before the response returns.
3. Client sees a timeout and retries.
4. Without proper idempotency, the retry creates a duplicate transaction.

Alternatively, the request failed **pre-commit** and needs reprocessing. Both look identical to the client yet require opposite actions.

For sensitive operations, reconcile **transaction IDs, idempotency keys, source logs, outboxes, and partner states** before bulk retries/replays. Never assume "all timed-out requests rolled back" or "all timed-out requests committed."

### 13.2. RPO, RTO, and Consistency

- **RPO** is the maximum acceptable time-window of data loss; compare **ACKed commits** against recovery copies.
- **RTO** is the defined target time to restore service functionality, potentially including data correctness.
- **Backup present** differs from **backup restorable**: run test restores per procedure and verify consistency points.
- **Replica connected** differs from **replica caught up**: receive, flush, and replay are distinct milestones.
- **Data restored** differs from **user journey recovered** if indexes, caches, queues, or partners remain wrong/stale.

For instance, the standby replayed up to 10:10 while the primary ACKed writes until 10:12 before failing. Promoting the standby risks missing writes in that gap if logs cannot be replayed; never rely on wall-clock subtraction alone as exact proof of lost transactions.

### 13.3. What to Preserve Before Intervening

- Incident ID, timeline, and known-good / first-failure / last-bad-commit markers.
- Snapshots of app, network, DB, storage, and volume health logs/metrics with sample counts.
- Transaction IDs, commit markers, WAL/CDC positions, and queue checkpoints.
- Inventory of primaries, replicas, volumes, mounts, topology, and leases/epochs.
- Backup, snapshot, retention, and restore-test status.
- Confirmed missing/corrupted objects/tables/tenants and suspect scope.
- Decisions to stop jobs, reroute, resize, fail over, or restore, plus approvers.
- Actions affecting user data, billing, or access permissions.

Sensitive evidence belongs in access-controlled repositories; never paste DB dumps, tokens, or user lists into broad channels.

## 14. Incident Commander: Organizing Authorized Workstreams

### 14.1. Role Assignment

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Impact, provisional severity, priorities, approvers, update cadence, resource decisions |
| **Application/Service On-call** | Request tracing, pools, retries/idempotency, user experience, and app rollback if appropriate |
| **DBA/Data Owner** | WAL/transactions, primary/standbys, durability, DB state, backup/restore, data-fix authority |
| **Storage/Infrastructure SRE** | Filesystems/mounts, PVCs, volumes, quotas, I/O errors, capacity, authorized backend ops |
| **Network/Platform Owner** | DNS/TCP/TLS/proxies/routing, endpoints, and regional impact |
| **Impact/Observability Lead** | SLIs, denominators, timelines, telemetry coverage, breakdowns, confidence levels |
| **Business/Security Owner** | Financial/permission/partner impact, deadlines, sensitive-action approvals |
| **Comms/Scribe** | Timeline, decisions, notifications, evidence, and handoffs |

The IC does not automatically hold privilege to resize disks, kill sessions, or promote replicas. Engineers with CLI access likewise lack unilateral authority to **alter data states or disrupt region-wide operations**.

### 14.2. Separating Emergency Containment from Data-Altering Recovery

Authorized **containment** may include pausing a bad batch or throttling retries to protect systems. **Recovery operations** like DB restores, dropping slots, deleting snapshots, remounting, failing over, or merging data require appropriate technical, business, and security gates.

If a primary approver misses the harm-prevention window, escalate via **secondary/backup/emergency policy**. Break-glass applies only when **conditions, scope, and operators are pre-authorized**, audited, and reviewed post-incident.

### 14.3. What to Log in Bridge Decisions

- Choice: throttle concurrency, pause job, expand volume, reroute reads, or keep observing?
- Evidence: why the action addresses the root cause or risk?
- Side effects: which users are rejected, and how do WAL/queues/replicas shift?
- Commit state: are there unverified ACKed writes?
- Approver and operator per authority.
- Success criteria and rollback / re-escalation triggers.
- Next checkpoint, including **telemetry freshness**.

## 15. Eight Real-World Comparison Scenarios

### Scenario A — Regional DNS Failure While Database Is Healthy

**Observation:** Region A APIs cannot resolve the DB endpoint; Region B writes normally. Primary DB health and storage look fine.

**Classification:** **Regional connectivity loss**, no evidence of data loss.

**Checks:** DNS from the affected client runtime, resolver caches/TTLs, routing, and config-change timestamps. Never test only from a bastion.

**Mitigation:** Network/platform owner restores configs/endpoints per authority; never restore the DB over a DNS bug.

**Verification:** Region A read/write journeys succeed; earlier timed-out requests reconciled if commits were possible.

### Scenario B — Pool Full Because One Transaction Holds Connections

**Observation:** 16/16 pool connections borrowed, pending acquires climb; DB has free server slots while a group of requests waits on locks or storage I/O.

**Classification:** **App pool exhaustion**, likely downstream of locks/I/O; do not default to network failure.

**Checks:** Borrow/hold times, DB wait events, transaction ages, retry storms, and cross-pod connection budgets.

**Mitigation:** Throttle load/retries properly and resolve the long-holding transaction with its owner; never just raise pool size.

**Verification:** Acquire waits drop, journeys pass, and zero duplicate transactions stem from retries.

### Scenario C — WAL Full Due to Stalled Logical Replication Slot

**Observation:** Primary WAL filesystem climbs from 88% to 99%; a logical consumer stalled while its slot keeps retaining WAL. Writes fail with `ENOSPC`.

**Classification:** **Capacity exhaustion breaking write availability**, with CDC freshness/durability risks; not proof all data was lost.

**Checks:** Mounts, free bytes/inodes, slot states, consumer health, WAL generation rate, and retention headroom.

**Mitigation:** DBA + CDC owner throttle WAL generation or safely restore consumer progress, weighing capacity per policy; **never delete `pg_wal` or drop slots arbitrarily**.

**Verification:** Free space stabilizes, WAL retention stops growing uncontrollably, write commits pass, and CDC reconciles all events.

### Scenario D — Free GBs Remain Yet Inodes Exhausted

**Observation:** Volume shows 300 GiB free, yet the app cannot create small files; `df -i` shows 100% inode usage.

**Classification:** **Inode exhaustion**, not raw byte exhaustion.

**Checks:** Exact filesystem/mount, inode trends, jobs creating millions of files, quotas, and reducible file producers.

**Mitigation:** Pause non-critical file-creating sources under authority; apply owner-approved cleanup/retention while preserving evidence and avoiding DB-managed files.

**Verification:** Inodes available, create/write paths succeed, no duplicate files or lost jobs post-retry.

### Scenario E — Container Ephemeral Storage Full While DB PVC Has Space

**Observation:** Node evictions spike because apps write logs to local disk; the DB PVC has ample space. App restarts trigger connection resets.

**Classification:** **App-layer ephemeral storage pressure**, indirectly breaking DB connectivity.

**Checks:** Container ephemeral usage, pod events, volume mounts, log rotation, and actual PVC capacity.

**Mitigation:** Platform owner caps log growth/retention and fixes rotation/capacity per policy; never resize the DB PVC needlessly.

**Verification:** Pods stabilize, connection errors drop, user journeys pass, and audit/logs remain intact without reckless deletion.

### Scenario F — Filesystem Remounted Read-Only After I/O Errors

**Observation:** DB logs I/O errors and the mount switches read-only; cached `SELECT`s may still work while writes fail.

**Classification:** **Storage fault requiring integrity investigation**, breaking write availability with data risk.

**Checks:** Device/volume health, filesystem events, DB durability logs, primary/replicas, backups, and ACKed commits.

**Mitigation:** DBA/storage owner protect good copies and logs, evaluating failover/restore under authority. Never force read-write remounts or online filesystem repairs without a plan.

**Verification:** Storage healthy, reads/writes valid, data integrity reconciled, and actual RPO logged.

### Scenario G — Object Storage Throttling Creates Ingest Backlog

**Observation:** File-upload API hits quota/rate limits or 5xx from object storage; upload queues grow while DB metadata keeps updating.

**Classification:** Potentially **incomplete object persistence** while DB metadata committed, risking completeness—not proof objects are lost.

**Checks:** Provider error classes, contract object versions/ETags, multipart states, request rates, retries/idempotency, and backlog retention.

**Mitigation:** Cap concurrency, apply backoff with jitter, coordinate quotas with service owners; never mark metadata "saved" before storage confirms success per semantics.

**Verification:** Objects complete with accurate hashes/sizes as required, metadata consistent, zero duplicates/missing items, and backlog draining.

### Scenario H — Failover During Connectivity Loss When Standby Lacks Commits

**Observation:** Primary drops off network; standby looks healthy and promotable yet trails by several commits. One ACKed commit is a critical payment.

**Classification:** **Unavailability + failover durability risk**; tiny byte/second lag does not ensure tiny consequences.

**Checks:** Timelines/epochs, receive/flush/replay, commit semantics, transaction IDs, missing-WAL recovery options, and old-primary fencing.

**Mitigation:** Decide failover with proper authority and RPO weighing—never just "switch primary to clear alerts." Preserve logs/branches holding valid writes.

**Verification:** Single valid writer, ACKed commits reconciled or gaps addressed via approved plan, accurate data and user journeys.

## 16. Communication Templates Avoiding Unsubstantiated Claims

### 16.1. Phrasing Table

| Avoid Claiming | Evidence-Based Phrasing |
|---|---|
| "Database lost data" on network timeout | "Database connectivity is interrupted; reconciling status of acknowledged transactions" |
| "Errors resolved" right after expanding disk | "Available storage increased; monitoring WAL growth and verifying new write transactions" |
| "Disk completely dead" from one `EIO` | "Detected I/O errors on storage path; determining scope and data integrity" |
| "No data loss because replica exists" | "Replica holds candidate data; checking replication progress and ACKed commits before concluding RPO" |
| "No risk left because DB returns SELECT 1" | "Basic read connection succeeded; still verifying write paths, business correctness, and backlogs" |
| "WAL is huge so just delete it" | "WAL is being retained; DBA identifying retention source and preserving replayability" |
| "All timed-out requests failed" | "Some timed-out requests may have committed; reconciling via transaction IDs / idempotency keys" |

### 16.2. Internal Update Template

> **10:24 ICT — Order data incident — Mitigating**
>
> **Confirmed:** Since 10:12, order write errors rose in Region A. Primary transaction-log filesystem is nearly full; the reporting consumer's replication slot shows no recent progress.
>
> **Investigating:** Whether timed-out transactions committed; which consumers depend on WAL retention; whether backend volumes or replicas are impacted.
>
> **Mitigation:** Throttled non-critical batches under authority and capped retries; DBA and storage owner assessing capacity/slots without deleting WAL. Reads remain partially available.
>
> **Data state:** Full safety or loss not yet concluded. Data owner reconciling transaction IDs in the 10:12–10:24 window.
>
> **Next update:** After verifying stable headroom, end-to-end writes, and consumer progress.

For customers, state **which journeys are disrupted**, whether business-approved retry guidance applies, and **the next update time**. Never share internal storage paths, secrets, customer info, or unverified causes broadly.

## 17. Illustrative Incident Record and Runbook

### 17.1. YAML Recording All Three Signal Types and Authorities

Learning sample only—**not a production schema**:

```yaml
incident_id: INC-STORAGE-CONNECTIVITY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  current_severity: "Per organization policy"
  provisional: true
  confidence: medium
  peak_severity: "Logged upon assessment"
  data_loss_status: unknown

impact:
  journey: create_order
  region: A
  affected_tenants: "Reconciling"
  eligible_requests_window: "10:12-10:24 ICT"
  write_failures_confirmed: true
  acked_transactions_reconciled: false
  read_path_status: partially_available

connectivity:
  dns_checked_from_affected_runtime: pending
  tcp_tls_auth_state: under_review
  app_pool_acquisition_wait: elevated
  db_server_connection_limit: unknown

storage:
  primary_volume: "DB WAL filesystem"
  free_bytes: "Per fresh metric"
  free_inodes: "Checking"
  quota_status: "Checking"
  backend_io_health: "Checking"
  filesystem_read_only: unknown
  wal_growth_trend: increasing
  wal_retention_cause: "Suspected inactive CDC slot"
  replica_progress: under_review

containment:
  source_of_risky_growth: "Batch/slot under investigation"
  approved_action: "Throttled non-critical batch load"
  executed_by: authorized-oncall
  approval_ref: "Decision-D019"
  audit_preserved: true
  manual_wal_deletion: prohibited
  next_review: "Once fresh capacity and CDC figures arrive"

response_roles:
  incident_commander: ic-oncall
  database_owner: db-oncall
  storage_owner: storage-oncall
  application_owner: orders-oncall
  data_owner: orders-data-owner
  communications_owner: comms-oncall

recovery_gates:
  network_and_pool_healthy: pending
  storage_headroom_stable: pending
  no_new_io_or_enospc_errors: pending
  acknowledged_transactions_reconciled: pending
  replica_and_cdc_safe: pending
  user_journey_read_write_pass: pending
  residual_work_has_owner: pending
```

`pending` and `unknown` labels are deliberate; never turn them into `false` or `0` when metrics are missing. Real records need timezone-aware timestamps, evidence IDs, sharing restrictions, and approvals.

### 17.2. Data-Gated Triage Pseudocode

```text
impact = assess_read_write_user_journeys()
evidence = collect_app_network_db_storage_and_replication_signals()

if app_connection_fails_before_sql:
    inspect_dns_tcp_tls_auth_pool_proxy_and_db_listener()

if pool_is_saturated:
    inspect_hold_time_long_transactions_retries_and_server_budget()

if space_or_quota_error_observed:
    identify_exact_mount_inode_quota_and_growth_sources()
    preserve_wal_audit_backups_and_replication_checkpoints()
    request_authorized_load_or_capacity_mitigation()

if io_error_or_unexpected_read_only_observed:
    involve_database_and_storage_owners()
    protect_known_good_copies_and_durability_evidence()
    do_not_force_remount_repair_or_failover_without_approval()

if failover_considered:
    verify_fencing_timeline_candidate_lag_and_rpo_tradeoffs()

reconcile_acked_transactions_and_business_side_effects()
verify_write_read_correctness_and_freshness_end_to_end()
review_severity_communication_and_next_decision_time()
```

This pseudocode executes no production changes. **Never substitute "error counts dropped" for "data is recovered and accurate."**

## 18. Recovery Gates: Verifying Data Can Be Trusted

### 18.1. Recovery Checklist Table

| Gate | Must Prove | Insufficient |
|---|---|---|
| **G1 — Connectivity** | Previously failing client runtimes connect/auth/pool to right source and route within thresholds | One telnet/bastion `SELECT 1` |
| **G2 — Capacity headroom** | Free bytes/inodes/quotas on right mounts have headroom; growth stays within processing capacity | One-time disk % drop post-resize |
| **G3 — Storage health** | Zero new I/O errors; backend/volumes stable over an adequate window | Pod Running or cloud volume "available" |
| **G4 — Durability** | Window-ACKed transactions reconciled; backups/replicas prove RPO | Backup file exists untested |
| **G5 — Data correctness** | Business invariants, keys/versions, states, and access permissions match | API 200 or `SELECT` succeeds |
| **G6 — Replication/freshness** | WAL/CDC/replicas/backlogs progress safely; consumers see fresh data | One lag metric at 0 |
| **G7 — User journeys** | End-to-end reads/writes for affected cohorts pass steadily | DB heartbeat green for a few minutes |
| **G8 — Handoff** | Pending transactions / long-term recovery items have owners, deadlines, and re-escalation triggers | Ticket auto-resolved |

An incident may be **contained** when destructive growth stops, yet **not recovered** while transactions remain unverified or volumes keep throwing `EIO`. Closing and handing off residual items must follow policy without hiding uncertainty.

### 18.2. Escalation and Downgrade Conditions

- **Escalate** upon confirmed loss of ACKed commits, I/O corruption, dual primary/replica failures, full disk halting critical writes, or multi-region/tenant spread.
- **Hold** if writes resume while correctness/durability remain unverified.
- **Move to monitoring / lower current impact** once user SLIs, storage health, backlogs, and data are verified within policy.
- **Re-escalate** if WAL climbs rapidly again, volume quotas near caps, `EIO` returns, retry storms spike, or lost/duplicate transactions appear.

The IC logs rationale, evidence, approvers, and **historical peak severity** if policy requires.

## 19. Blameless Postmortems and Drills

### 19.1. Six Tabletop Drills

**Exercise A — Regional Connect Timeouts.** Region A APIs cannot reach the DB; Region B works. Separate DNS/TLS/network/pools from storage, measure from affected pods, and plan timed-out request reconciliation.

**Exercise B — WAL Disk Nearly Full.** CDC subscriber stalled while replication slot retains growing WAL. Resist deleting WAL/slots, compute time-to-full, select containment, and verify RPO.

**Exercise C — Free GBs Yet Zero Inodes.** Filesystem shows 200 GiB free while file creation fails. Verify inodes/quotas/mounts and file-producing jobs instead of blindly resizing volumes.

**Exercise D — Read-Only Filesystem from EIO.** DB serves partial reads without commits; standby may lag commits. Preserve evidence, weigh failover fencing, and plan safe recovery.

**Exercise E — Resize Done Yet Retries Duplicate Transactions.** DB accepts writes again, and clients resend timed-out calls. Apply idempotency, transaction IDs, and payment reconciliation before unleashing retries.

**Exercise F — Object Quotas and Backlog.** Object uploads throttle while DB metadata marks "saved." Separate accepted/committed/visible, select safe retries, and reconcile metadata–object consistency.

Each team presents **user consequences, confirmed vs. unknown sets, fault layer, authority, evidentiary sources, mitigation, recovery gates, and stakeholder messaging**. Grade on reasoning and safety, not naming one Linux command.

### 19.2. Postmortem Questions

- Did alerts monitor **bytes, inodes, quotas, WAL retention, and growth rate** rather than `disk_used_percent` alone?
- Did responders know **exact mounts for data/WAL/temp/logs/backups** across containers and hosts?
- Why were connection timeouts labeled "DB down" before isolating DNS/TLS/pools?
- Did telemetry freshness prevent stalled dashboards from masking errors?
- Were guardrails/owners assigned for replication slots and backup archive failures?
- Were DB/storage health and write success measured end-to-end rather than heartbeats?
- Had RPO/failover/restores been drilled with ACKed-transaction reconciliation?
- Were retries/idempotency designed to survive lost responses post-commit?
- Did any emergency actions bypass approvals or accidentally delete evidence?
- Did responders lack resource clarity due to missing volume/owner inventories?
- Did handoffs specify backlogs, mounts, residual risks, and re-escalation thresholds?
- Did postmortem actions receive **owners, due dates, and acceptance criteria**?

Improvements may include per-volume/mount dashboards, inode/quota/WAL growth alerts, backup restore tests, replication slot retention alerts, pool tracing, I/O health checks, capacity forecasting, idempotency drills, evidence-preservation runbooks, and drill calendars. Focus on **system conditions and decision processes**, never blaming individuals who lacked tools or information.

## 20. Checklist for Connectivity, Capacity, and Storage Error Response

- [ ] Identified **user journeys, read/write impacts, tenants/regions, and timestamps**.
- [ ] Separated **DNS/TCP/TLS/auth/proxy/pool/DB queries** before calling it generic "connectivity loss."
- [ ] Verified from the **exact affected runtime**, not only bastions or health checks.
- [ ] Measured **app pool active/idle/pending/hold times** and DB/proxy connection budgets.
- [ ] Distinguished **filesystem bytes, inodes, quotas, PVCs, ephemeral storage, WAL, temp, and object storage**.
- [ ] Pinpointed the **exact mount, volume, tablespace, or bucket** failing.
- [ ] Tracked **free headroom and net growth rate**, not a single % used point.
- [ ] Checked **EIO, read-only filesystems, volume latency/IOPS, and backend health**.
- [ ] Checked whether **WAL/CDC/replication slots/backup retention** are holding logs.
- [ ] Never deleted **WAL, DB data, backups/snapshots, replication slots, or DLQs** without plans and authority.
- [ ] Avoided ad-hoc remounts, `fsck`, formatting, restarts, or failovers without durability and impact analysis.
- [ ] Preserved **audits, transaction IDs, WAL positions, snapshots, logs, and topology**.
- [ ] Checked **commit uncertainty** on timed-out transactions using idempotency/reconciliation before retrying.
- [ ] Recorded **confirmed/suspected/unknown**, telemetry freshness, and unchecked scope.
- [ ] Classified SEV by **consequences and recoverability**, not a single capacity metric.
- [ ] Assigned **IC, app, DB, storage, network, business/security, and comms** owners appropriately.
- [ ] Every containment/resize/failover has **approver, scope, risks, rollback, and verification evidence**.
- [ ] Post-mitigation verified **end-to-end reads/writes, stable free space, zero new EIO, accurate and complete data**.
- [ ] Reconciled **replication, CDC, queue backlogs, RPO, and pending transactions**.
- [ ] Communicated **confirmed facts, unknown risks, current impact, and next update time**.
- [ ] Assigned **owners/deadlines for residual work, re-escalation triggers**, blameless postmortem, and drills.

**Remember:** A connectivity error may be network, pool, or downstream of I/O; a disk with "free space" can still be out of inodes or quotas; a responsive DB may still lack transactions or hold WAL right back toward another full disk. Identify the **bottleneck, system of record, blast radius, action authority, and recovery evidence**, protect data/WAL before fixing, and declare recovery only when **users can read and write accurate, complete, and durable results**.
