# Organizing Backups, Monitoring, Log Rotation, and Disk Capacity Checks

## 1. A Single Host Is Still a System That Must Be Operated

Docker Compose can stand up an API, database, network, volumes, environment variables, and healthchecks on a **single server** using one set of YAML files. Yet a succeeding `docker compose up -d` only proves initial creation/startup completed; it does not prove the stack will preserve data after an incident, keep enough disk space after a month, or alert someone when the database stops serving.

Consider a common operational failure:

1. API and PostgreSQL run on one host with Compose; PostgreSQL uses named volume `db_data`.
2. Container stdout/stderr logs grow steadily. The app also writes its own log files to a bind mount.
3. A backup job generates large dump files **on the exact same disk** as the database, with no retention/cleanup policy.
4. Disk fills up. PostgreSQL struggles to write WAL, the API hits connection errors, and healthchecks turn `unhealthy`.
5. The on-call operator runs `docker compose restart` or `down --volumes` out of habit, potentially making things worse.
6. When recovery is needed, the team discovers dump files are missing, unreadable, or were never restore-tested.

The problem here is not just Compose syntax. It is the **lifecycle management of data and state in a single-host deployment**.

The lesson **"Organizing Backups, Monitoring, Log Rotation, and Disk Capacity Checks"** belongs to the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; creating reproducible dev/integration test stacks; and handling dependencies, secrets, persistent data, and runtime incidents. Within this scope, you will design four interconnected operational capabilities:

| Capability | Question to Answer | Minimum Evidence |
| --- | --- | --- |
| **Backups and restore** | If host/volume is lost, what data recovers, and to what point in time? | Independent copy, schedule, checksum/verification, restore drill |
| **Monitoring and alerting** | When containers run yet the app fails, who detects it and what do they do? | Health, logs, metrics, alerts, runbooks, designated owners |
| **Log rotation** | Will growing logs fill the disk? Is diagnostic evidence still preserved? | Logging driver, size/retention caps, long-term log store |
| **Capacity checks** | How much room remains across disks, inodes, volumes, build cache, and dumps? | `df`/`du`/`docker system df`, growth forecast, action thresholds |

**Learning outcomes:**

1. Classify data living in images, container writable layers, named volumes, bind mounts, Docker logs, and backup destinations.
2. Select an appropriate PostgreSQL backup strategy, distinguishing logical dumps, physical backups/snapshots, and WAL/PITR.
3. Perform a `pg_dump -Fc` and **actually restore it into another Compose project**, verifying with SQL.
4. Explain RPO, RTO, data consistency, retention, encryption, off-host copies, and periodic restore testing.
5. Inspect `docker compose ps -a`, `logs`, `stats`, health state, and events; understand limits of restart policies.
6. Configure `logging.driver: local` with `max-size`/`max-file` to cap per-container stdout/stderr logs.
7. Investigate disk bytes/inodes, Docker Root Dir, volumes, log files, images/build cache, and backup artifacts without deleting data indiscriminately.
8. Design backup schedules, alerts, failed-backup alerts, and runbooks for nearly full disks or unhealthy services.
9. Build a single-host Compose operational checklist distinguishing production standards from disposable lab practices.

> **Safety note:** The lab creates two experimental Compose projects—one source project and one restore project. Never run against production databases, never use real passwords, and never run `down --volumes` or `docker volume prune` to "free space" before verifying data ownership and provenance.

## 2. Four Operational Pillars Must Support One Another

```mermaid
flowchart TD
    A["Single-host Docker Compose stack"] --> B["Persistent data"]
    A --> C["Containers + health + logs"]
    A --> D["Images + writable layers + volumes"]
    B --> E["Consistent backups"]
    E --> F["Controlled off-host copies"]
    F --> G["Restore drills + RPO/RTO"]
    C --> H["Metrics + alerts"]
    C --> I["Log rotation + retention"]
    D --> J["Disk/inode capacity"]
    I --> J
    E --> J
    H --> K["Runbooks and incident response"]
    J --> K
    G --> K
```

Never implement each pillar in isolation:

- Backups create new data on disk; failing to budget **both temporary files and final archives** can starve the database of disk space.
- Log rotation caps one file category, yet **does not** clean named volumes, PostgreSQL WAL, or backup dumps.
- A `healthy` container does not prove backups remain usable.
- A dump file "existing" does not prove restore succeeds or meets RTO.
- Restart policies can revive processes after exits, yet **cannot replace alerts** or cure full disks.
- If backups live solely on the failing host, they can be lost **together** with the original data.

### 2.1. "Single-Host" Shares Common Failure Points

| Single-Host Risk | Potential Impact | Appropriate Mitigation |
| --- | --- | --- |
| Disk/VM failure | Loss of database, image cache, local backups, and logs | Off-host backups, restore drills, host rebuild plan |
| Disk/inodes full | DB fails writes; container/log/build errors | Capacity monitoring, retention, headroom, runbook response |
| Power loss / reboot | All services interrupt together | Appropriate restart policies, ordering/health checks, recovery tests |
| Database corruption | Volume survives yet data is invalid | Verified backups, PITR where needed, restore tests |
| Config/secret errors | Services run in wrong environment or fail DB auth | `config` preflight, secret lifecycle, smoke tests |
| Accidental deletion | Lost tables/rows/volumes | Least privilege, off-host backups, verify before cleanup |
| Log explosion | Host runs out of space and loses telemetry | Rotation + aggregation + log-rate/disk alerts |
| Host compromise | Data and local backups wiped/altered together | Off-host copies with independent permissions/retention, encryption |

Compose is not a multi-node high-availability system. One host remains a **single point of failure**; backups and monitoring enable recovery and response rather than guaranteeing zero downtime.

## 3. Before Backing Up: Know Where Data Lives

### 3.1. State Classification Table

| Location | Example | Survives `up --force-recreate`? | Needs Backup? |
| --- | --- | --- | --- |
| Image layers | Code, binaries, default configs | Images stay pullable if registry/artifact exists | Keep Git, Dockerfiles, image digests/artifacts |
| Container writable layer | Files written to `/app`, `/tmp` unmounted | **Unreliable** across recreations; normally lost | Never use for state requiring backups |
| Named volume | `db_data:/var/lib/postgresql/data` | Usually kept unless volume is deleted | **Yes**, when holding critical DB/state |
| Bind mount | `./uploads:/srv/uploads` | Host files follow host lifecycle | Yes, when holding user data |
| Tmpfs | `type: tmpfs` at `/run/app` | No; ephemeral data | No, if designed as scratch |
| Docker stdout/stderr logs | Stored/shipped by logging driver | Depends on driver, container lifecycle, retention | Ship to log store if long history is required |
| Host backup file | `/srv/backups/appdb-....dump` | May stay, yet shares host failure domain | Transfer copies off-host |
| Secrets/configs | Secret files, env sources, host/secret-manager configs | Depends on source and provisioning | Need re-provisioning and versioning; never expose secrets |

**Never** treat named volumes as backups. Volumes are **live operational storage** subject to bugs, `down --volumes`, filesystem corruption, or bad mutations. Backups must be independent copies capable of restoration.

### 3.2. Read-Only Commands to Locate Data on the Docker Host

```bash
# List only volumes belonging to a specific project
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab

# Inspect actual mount sources of a container
cid="$(docker compose -p ops-demo-lab ps -q db)"
docker inspect --format '{{json .Mounts}}' "$cid"

# View final Compose model without creating containers
docker compose -p ops-demo-lab -f compose.yaml config
```

`ops-demo-lab` is the project name used **in the lab**, not a production name. In real environments, substitute the exact project name and avoid printing raw `config` if it holds sensitive environments or secrets.

Read `.Mounts` carefully, including `Type`, `Source`, `Destination`, and `RW`. Volume names change when `-p` changes. Never assume from a container mount target path alone that it maps to the true production volume.

### 3.3. What Every Runbook Must Document

For each Compose app on a host:

- Repository/commit/Compose files and exact `-f` order, `--env-file`, profiles, `-p`, and Docker context.
- Docker images/digests and schema migration versions.
- Named volumes, bind mounts, host paths, and underlying filesystems/disks.
- Where secrets live and **how to re-provision them** when building a new host (never paste passwords into public docs).
- Every stateful component: DBs, object uploads, queues, brokers, certificates, custom app files.
- Backup jobs, schedules, backup locations, retention, alert recipients, and restore procedures.

Backing up PostgreSQL while forgetting uploaded files, media, or encryption keys needed to read records can make restoration **fail to rebuild a usable system**.

## 4. Choosing a Backup Strategy Based on RPO and RTO

### 4.1. Two Mandatory Targets to Define

**RPO (Recovery Point Objective)** is the maximum acceptable data loss window on recovery: e.g., an RPO of 1 hour means the organization cannot tolerate recovering to a point older than 1 hour within the defined scenario.

**RTO (Recovery Time Objective)** is the target time to restore service to an acceptable level after an incident.

Illustrative study examples:

| Workload | Illustrative Target RPO | Illustrative Target RTO | Approach to Consider |
| --- | --- | --- | --- |
| Fake dev database | 24 hours | 4 hours | Daily logical dump + periodic restore test |
| Low-churn internal app | 4 hours | 2 hours | Multiple dumps/day, off-host, rehearsed restore |
| Orders needing minimal lost transactions | 5 minutes or less | 30 minutes | Physical backup + WAL archiving/PITR, separate HA/DR |
| Critical file uploads | Per product policy | Per data volume | Object storage backup/versioning aligned with DB consistency |

These numbers are **not** universal standards. If real workloads cannot accept such loss/downtime, single-host Compose may be insufficient and require HA, replication, and offsite recovery.

### 4.2. PostgreSQL Backup Methods Are Not Equivalent

| Method | What It Protects | Consistency and Recovery | Notes |
| --- | --- | --- | --- |
| Logical `pg_dump` of one DB | Schema and data of selected DB | Transactionally consistent snapshot of that DB at dump time; SQL/`pg_restore` | Omits cluster globals/roles/other DBs; needs extensions/roles/configs |
| `pg_dumpall` | Entire cluster logically, including globals with right flags | Can restore multiple DBs and roles; needs matching procedure | Lacks continuous physical backup / PITR semantics |
| Physical base backup (`pg_basebackup` / compatible tool) | Cluster files per supported PostgreSQL method | Combined with WAL and verified restore steps | Requires WAL/recovery setup, storage, and version compatibility |
| Safe filesystem snapshot | Files on volume/filesystem | Consistent only with DB-aware quiescing/WAL procedures | Live `cp -r` of `PGDATA` is normally **not** a reliable backup |
| WAL archiving / PITR | Changes after base backup | Can recover to a specific timestamp given intact WAL chain | Many moving parts; monitor archive lag and rehearse restores |

**This lab chooses `pg_dump -Fc`** because it is easy to inspect and restores cleanly into a PostgreSQL cluster **with a different project and named volume**. It suits logical drills, not replacing PITR for systems demanding very low RPO.

### 4.3. Why Never Copy a Live Database Directory?

PostgreSQL coordinates shared buffers, transaction logs/WAL, checkpoints, and concurrently mutating files. An arbitrary copy:

```bash
cp -r /var/lib/docker/volumes/... /somewhere
```

while the DB writes can yield inconsistent files or miss required WAL segments. Furthermore, Docker Root Dir paths and host permissions vary across native Linux, rootless Docker, Docker Desktop, and remote daemons.

**Never use raw file copies as a production backup strategy** without following PostgreSQL-documented physical backup/snapshot workflows and testing recovery.

### 4.4. Backups Must Live Outside the Same Failure Domain

If the source volume and `/srv/backups` share the same disk/VM, backups **do not survive** losing the host. Production designs need:

- Consistent snapshots/dumps created where permissions and capacity exist.
- Off-host replication/transfer to an independent storage/failure domain.
- Encryption in transit/at rest and controlled key/permission management.
- Retention/versioning and, where appropriate, immutable/offline copies against accidental deletion or ransomware.
- Non-empty/checksum validation **plus** restore drills.
- Monitoring of backup **age**, success/failure, abnormal size drops, and RPO lag.

The "3-2-1" rule (multiple copies, multiple media types, at least one offsite) is a helpful reference; real policies must align with RPO/RTO, data classification, security, and budget. Checksums alone do not guarantee data restores cleanly.

## 5. Backups Do Not End When the Command Exits 0

### 5.1. "Dump Created" Differs from "Recoverable"

A backup job can exit 0 yet still fail you:

- Dumped an empty database due to wrong `-p` or DB name.
- Omitted roles, privileges, extensions, or configs needed by the app.
- Archive truncated/corrupted during transfer or disk filled afterward.
- Local file exists, yet retention or off-host transfer failed.
- Backup is stale relative to RPO.
- Restore needs an incompatible PostgreSQL/client version or several times the archive's disk space.
- Schema restores cleanly, yet corresponding object storage files are missing.

Therefore, workflows must include **restore drills into an isolated environment**, checking schemas, row counts, integrity, and application smoke tests.

### 5.2. Minimum Verification Checklist per Backup

| Check | Why Needed? |
| --- | --- |
| Right database/project/source | Avoids dumping the wrong DB or volume |
| Command exit 0 | Confirms tool saw no error during creation |
| Reasonable file size | Catches empty/abnormal files, though insufficient alone |
| Archive readable (`pg_restore -l`) | Validates archive header and catalog, still insufficient alone |
| Checksum | Detects corruption/alteration relative to source checksum |
| Off-host copy succeeded | Protects against host/disk failure domain |
| Retention applied properly | Maintains recovery points aligned with RPO and compliance |
| Restore drill succeeded | Proves archive restores schemas and data cleanly |
| SQL/application checks | Proves restored data is meaningful |
| Measured recovery duration | Tests feasibility against RTO |

**Limitation:** `pg_dump` takes a consistent logical snapshot of **one database**; it does not atomically snapshot file uploads or external state outside PostgreSQL. When systems split metadata in DB and binary files outside, design an application-wide consistency boundary.

### 5.3. Security and Least Privilege

- Backups hold real data, potentially including personal data, stored API keys, or sensitive hashes.
- Backup files require strict read permissions, encryption/retention, auditing, and secure off-host transfer.
- Backup accounts need least privilege for reading required data; do not default to superuser in production just because the lab uses it.
- Users/automation with Docker daemon access hold very broad rights; never share sockets/credentials carelessly.
- Restores must run in isolated environments to avoid sending real emails, webhooks, or side effects from restored records.

**The lab uses a broad-privilege database user for simplicity with the official PostgreSQL init; production must create scoped backup/restore roles and enforce least privilege.**

## 6. Monitoring Compose by Layers, Not Just Counting Running Containers

### 6.1. Container State, Health State, and Business State

| Layer | Common Signals | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Docker Engine | Daemon/API reachable | Can manage containers | Application is serving traffic |
| Container state | `running`/`exited`/`restarting` | Process/container lifecycle state | Database or API is ready |
| Healthcheck | `starting`/`healthy`/`unhealthy` | Probe passed/failed | All business flows work |
| Resource metrics | CPU, memory, I/O, disk, inodes | Current usage and trends | Data is safely backed up |
| Application metrics | Error rate, latency, queues, pools | Service quality | Recovery meets RPO |
| Backup metrics | Last success, file age, restore checks | Backup/recovery test status | Host will never fail |

**A `running` yet `unhealthy` container is a completely valid state.** `healthcheck` is not a restart manager; Docker Compose/Docker Engine **does not automatically restart containers solely because health transitions to `unhealthy`** the way specialized orchestrators might.

### 6.2. Host Observation Commands

```bash
# Status including stopped containers
docker compose -p ops-demo-lab ps -a

# Recent logs with timestamps
docker compose -p ops-demo-lab logs --timestamps --tail=100 db web

# Live log stream during investigation
docker compose -p ops-demo-lab logs --follow --tail=50 db web

# Point-in-time resource usage, if Compose version supports it
docker compose -p ops-demo-lab stats --no-stream

# Project events stream on supporting Docker/Compose versions
docker compose -p ops-demo-lab events
```

`logs --follow` and `events` stream continuously until stopped with Ctrl+C. They do **not** replace persistent history/alerting once the terminal closes.

### 6.3. Healthcheck Metadata

Bash/zsh:

```bash
cid="$(docker compose -p ops-demo-lab ps -q db)"

docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.FailingStreak}}{{end}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

`.State.Health.Log` records recent probes with `Start`, `End`, `ExitCode`, and `Output`. This history is **short and tied to the container ID**; recreation erases it for the new container. For multi-week investigations, ship health events/logs/metrics outside the container.

### 6.4. Alerts Should Factor in Both Duration and Impact

Examples:

- `db` remains `unhealthy` **continuously** past a threshold alongside connection error rates.
- `web` restart count climbs repeatedly or containers exit outside maintenance windows.
- Free disk drops low and growth trends indicate exhaustion before the next maintenance cycle.
- No successful backup occurred within the RPO-aligned threshold.
- Latest dump is abnormally small, or checksum/restore checks failed.
- API error rate/latency breaches SLO even while containers stay healthy.

Good alerts define **severity**, **recipients**, **runbook link**, **resolution criteria**, and noise suppression. Never copy example thresholds directly into production without measuring real workloads.

### 6.5. Restart Policies Are Not Monitoring

`restart: unless-stopped` is useful for restarting containers after process exits or certain daemon/host restarts per policy. However:

- It does not replace healthchecks or repair corrupted data.
- It cannot fix full disks, bad credentials, or incompatible schemas.
- It does not guarantee post-reboot startup order matches `docker compose up` health dependencies; apps still need reconnect/retry logic.
- Crash loops generate logs that can fill disks even faster without rotation.

Monitoring must detect **real failures** and drive clear runbooks rather than enabling restart policies and forgetting about the stack.

## 7. Log Rotation: Don't Let One Container's Stdout Consume the Host

### 7.1. Docker Logs, App File Logs, and Database WAL Are Three Different Things

| Type | Where Does It Live? | Does `logging.max-size` Manage It? |
| --- | --- | --- |
| Container stdout/stderr | Held/shipped by Docker logging driver | **Yes**, with supporting drivers and options |
| `/var/log/app.log` inside container/volume | Writable layer or app mount | **No**; needs separate app/logrotate handling |
| PostgreSQL WAL | Inside PGDATA/volume or configured path | **No**; managed by DB/WAL archive/retention |
| Dump files `/srv/backups/*.dump` | Host, backup volume, or remote storage | **No**; needs separate backup retention policy |
| Host journal/system logs | journald/syslog or log agent | Governed by host config, not Compose service logging options |

Good `logging` configuration is not a license to skip disk checks. It bounds only **one data stream into the filesystem**.

### 7.2. Declaring a Logging Driver in Compose

Common configuration on Docker Engines supporting the `local` driver:

```yaml
services:
  web:
    image: example/web:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

Meaning:

- `driver: "local"` uses Docker's local logging driver built with rotation support.
- `max-size: "10m"` caps log file size per file for that container per driver behavior.
- `max-file: "3"` caps the maximum number of rotated files retained.
- Option values must be YAML strings to prevent type-parsing errors.

This is an **approximate cap per container**, not a strict 30 MiB quota for the whole Compose project. With dozens of containers and other log/file categories, total disk usage can be much higher. Drivers may compress or add metadata, so never treat simple multiplication as exact disk bytes.

### 7.3. The `json-file` Driver and Operational Differences

Another common setup:

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

`json-file` supports rotation when configured with appropriate options; `local` is generally recommended for local retention with predictable disk bounds. When organizations use `journald`, `syslog`, `fluentd`, or central logging agents, retention/rotation belongs to **those respective drivers and backends**.

Never blindly copy `max-size`/`max-file` to every driver without verifying driver support. Also do not assume all drivers support reading full history identically via `docker compose logs`.

### 7.4. Editing Logging Options Takes Effect Only on Recreated Containers

After editing `logging` in Compose YAML:

```bash
docker compose -p ops-demo-lab -f compose.yaml config
```

validates the model. Running containers **keep using the old logging driver/options** until recreated via Compose.

Verify at runtime:

```bash
cid="$(docker compose -p ops-demo-lab ps -q web)"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$cid"
```

`docker compose restart web` does not apply new log drivers or options to an existing container. Run `up` with the exact files/env/project to recreate when needed, accounting for brief interruption.

### 7.5. Rotation Saves Space, Not Long-Term Log History

Rotation overwrites/deletes old logs at the cap. For incident forensics or compliance audits, ship structured events to a central log store/collector with proper retention, access control, and alerts.

Practical pattern:

1. Apps write to **stdout/stderr**; never write unbounded local files inside containers.
2. Docker `local` driver keeps a short local buffer for host diagnostics.
3. A log collector ships needed logs off-host with buffering, retries, and redaction policies.
4. Alert if log volume spikes abnormally or the collector stops shipping.
5. Never print secrets, SQL containing PII, or data dumps to stdout.

When `docker compose down` deletes containers, their old Engine-managed logs can disappear too. For investigations, **collect logs before cleanup** or rely on central log shipping.

### 7.6. Never Manually Alter Log Files Managed by the Docker Driver

Avoid "quick fixes" like:

```text
sudo rm /var/lib/docker/containers/<id>/*-json.log
sudo truncate -s 0 /var/lib/docker/containers/<id>/*-json.log
```

This is an **anti-pattern—never run it**. Docker Root Dir may differ; deleting/truncating open daemon-managed files destroys evidence and causes unpredictable behavior. Use driver rotation, central shipping, log-rate reduction, and approved maintenance procedures.

## 8. Capacity: Disk Bytes, Inodes, and Docker Resources

### 8.1. Check the Host Filesystem First

On the actual Linux host running Docker Engine:

```bash
df -h
df -i
```

- `df -h`: bytes used/available per filesystem.
- `df -i`: inode availability; millions of tiny files can prevent creating new files **even with free bytes remaining**.
- Different mount paths can sit on separate filesystems; never check only `/` and assume `/var/lib/docker` has space.

With Docker Desktop or remote Docker Engines, running `df` on your laptop **does not necessarily inspect** the VM/host filesystem holding Docker volumes. Check inside the actual host/VM or via Docker Engine tools.

### 8.2. How Much Space Is Docker Consuming?

```bash
docker system df
docker system df -v
docker info --format '{{.DockerRootDir}}'
```

`docker system df` breaks down images, containers, local volumes, and build cache per Engine accounting. The "reclaimable" column is only a technical estimate of potentially cleanable Docker objects; it is **not permission to delete data**.

`DockerRootDir` shows where the Engine stores its files. Never poke around or manually delete internal directories there to "free space quickly," especially around production DB volumes.

### 8.3. Inspect Specific Source Volumes and Backup Directories

```bash
# Select only volumes belonging to the specific project
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab

# Once actual volume name is confirmed, inspect its metadata
docker volume inspect ops-demo-lab_db_data

# If backup files live under the lab directory on Linux host
du -sh ./backups
```

`ops-demo-lab_db_data` is the expected project-prefixed name in this lab; never hard-code it across unrelated stacks. Read the volume list returned by the Engine before calling `inspect`.

With many storage drivers, `docker volume inspect` reports mountpoint/driver details without computing exact application byte usage. When exact measurements are needed, use authorized filesystem/volume tools without reading/writing directly into live PGDATA improperly.

### 8.4. Sources of Storage Growth

| Growth Source | Examples | Controls |
| --- | --- | --- |
| PostgreSQL tables/indexes | Data/indexes growing with transactions | Capacity planning, partitioning/retention aligned with business rules |
| PostgreSQL WAL/archives | WAL growth from heavy writes, replication slots, failed archiving | DB metrics, WAL/archive lag alerts, proper policies; **never delete WAL manually** |
| Docker stdout logs | Request logs, stack traces, crash loops | Driver rotation, sampling, central collector |
| App file logs | Writes to bind mounts / named volumes | App logrotate/retention or switch to stdout |
| Backup dumps | Multiple daily/hourly snapshots | Off-host transfer, retention, size checks, deduplication |
| Images/layers | Accumulated release tags, pulls/builds | Inventory, prune only approved unreferenced objects |
| Build cache | CI builds on the same host | Cache policies, scheduled maintenance after measurement |
| Container writable layers | Temp/downloads accidentally written inside containers | Use tmpfs/volumes appropriately, audit runtime writes |
| Inodes | Millions of small cache/log files | Monitor `df -i`, fix source generating small files |

### 8.5. Set Alert Thresholds Tied to Growth Rate

Illustrative example, **not universal thresholds for every host**:

| Level | Reference Condition | Action |
| --- | --- | --- |
| Watch | Disk 70% and steadily rising | Identify growth source, forecast 7 days ahead |
| Warning | Disk 80% or below operational headroom | Check backup/log/DB capacity, prepare expansion |
| Critical | Disk 90% or below space needed for one WAL/backup cycle | Page on-call, slow non-essential writes, expand/clean approved sources |
| Incident | Disk/inodes 100%, DB write failures or failed backups | Incident response, protect data before any cleanup |

On a 10 GiB disk, 10% free may not even hold one backup or PostgreSQL WAL burst; on multi-TiB disks, percentages can hide steep absolute growth. Alert on **free bytes**, **free inodes**, **growth rate**, and **projected time to exhaustion**.

## 9. Short Runbook for Nearly Full Disks: Gather Evidence Before Cleaning

**Never** start with `docker system prune --volumes` or `docker compose down --volumes`. Those commands can wipe critical data or needed rollback artifacts.

Safer workflow:

1. Confirm the exact Docker context/host and blast radius: app errors, DB WAL/IO errors, active backups, free bytes/inodes.
2. Capture read-only snapshots: `df -h`, `df -i`, `docker system df -v`, `docker compose ps -a`, `logs --tail`, `docker volume ls`.
3. Identify which filesystem is full and **which data category** grew: DB volume, backup dumps, app file logs, stdout driver logs, build cache, images, or temp files.
4. For databases, check backup/WAL/replication slots; **never** manually delete PostgreSQL `pg_wal` or alter PGDATA ownership indiscriminately.
5. For backups, verify off-host copies and retention before removing older local files; never delete the sole remaining recoverable copy.
6. For logs, dial down noisy logging or enforce rotation/collectors properly; never delete open driver-managed log files directly.
7. For unused cache/images, verify ownership and policy; clean only explicitly approved resources.
8. If headroom is insufficient or workload grows fast, expand storage or throttle workloads per playbook before exhaustion; monitor afterward.
9. Post-incident, refine alerts, retention, forecasts, and restore readiness to prevent recurrence.

**Invariable principle:** Freeing disk space requires evidence of which resource is safe to remove. Never run a blanket cleanup command against a PostgreSQL volume or app data without verification.

## 10. End-to-End Lab: Web + PostgreSQL on a Single Docker Host

This lab has two goals: **operate** a Compose stack with log rotation and healthchecks; and **restore** PostgreSQL data from a dump into a completely independent second stack. Files are minimal, contain no real data, and require no cloud services.

### 10.1. What the Lab Will Create

```text
Test Docker Engine
│
├── Compose project: ops-demo-lab
│   ├── web: Python HTTP port 8000
│   │   ├── host 127.0.0.1:18087 -> container 8000
│   │   └── logging driver local, 10m x 3
│   ├── db: PostgreSQL 16
│   │   ├── volume ops-demo-lab_db_data (standard)
│   │   ├── db_password Compose secret
│   │   └── healthcheck pg_isready
│   └── network ops-demo-lab_default (standard)
│
└── Compose project: ops-restore-lab
    ├── db: PostgreSQL 16, no host port published
    ├── volume ops-restore-lab_db_data (standard)
    └── data restored from ops-demo-lab's backup
```

Project `ops-restore-lab` is a **restore test**, not a live replica receiving transactions. Using a different `-p` creates distinct default-named volumes and networks. We omit global `container_name`, `volumes.name`, and external volumes.

### 10.2. Safety Prerequisites Before Running

- Working Docker Engine; Docker Compose V2 supporting `up --wait`, `exec -T`, and `cp`.
- Ability to pull `python:3.12-alpine` and `postgres:16-alpine`.
- Permission to create containers, volumes, and bind loopback port `18087` on the **test Docker host**.
- `docker context show` points to the test Engine; if pointing to production or an unauthorized remote host, **do not** run the lab.
- Project names `ops-demo-lab` and `ops-restore-lab` do not collide with any critical resources. If they exist, pick different lab names and replace them **consistently in every command**.
- Sufficient disk space for two small PostgreSQL clusters, images, dump files, and temporary copies.
- Never run `down --volumes` on any project without confirming no data must be kept.

### 10.3. File Structure

In a new directory `compose-backup-ops-lab/`:

```text
compose-backup-ops-lab/
├── compose.yaml
├── .gitignore
├── env/
│   └── lab.env
├── secrets/
│   └── db-password.txt            # Do not commit
└── backups/                       # Dumps created during lab
```

In bash/zsh:

```bash
mkdir -p env secrets backups
```

In PowerShell, create directories via File Explorer or `New-Item -ItemType Directory`. Code blocks using trailing `\` for line continuation use bash/zsh syntax, **not** PowerShell 5.1; in PowerShell, place commands on a single line.

`.gitignore` file:

```gitignore
secrets/
backups/
*.dump
*.sha256
```

`.gitignore` does not encrypt data. If secrets or dumps are accidentally committed, scrub Git history per policy and consider credential rotation/access audits; adding `.gitignore` later does not purge exposed history.

### 10.4. Env File Used Only to Select the Secret Source

Create `env/lab.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/db-password.txt
```

`--env-file env/lab.env` passes `DB_PASSWORD_FILE` **for Compose path interpolation**. It does not automatically inject the entire file into every container's environment. Distinguish it from `services.db.environment` and Compose `secrets` below.

Create a fake password used strictly for the local lab:

```bash
printf '%s\n' 'lab-only-password-change-me' > secrets/db-password.txt
chmod 600 secrets/db-password.txt
```

On Windows, save a single-line UTF-8 file in a text editor and set appropriate ACLs. In real systems, credentials must come from a secret store/runner with appropriate permissions rather than hard-coding sample values into production.

## 11. Complete `compose.yaml` File for the Lab

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demoapp
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U demo -d demoapp"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
    restart: unless-stopped

  web:
    image: python:3.12-alpine
    environment:
      LAB_ENV: backup-ops-lab
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body):
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/healthz":
                    try:
                        with socket.create_connection(("db", 5432), timeout=2):
                            pass
                    except OSError:
                        self.reply(503, b"db-unavailable\n")
                        return
                    self.reply(200, b"healthy\n")
                elif self.path == "/":
                    label = os.environ.get("LAB_ENV", "unset")
                    self.reply(200, ("lab=" + label + "\n").encode("utf-8"))
                else:
                    self.reply(404, b"not-found\n")

            def log_message(self, fmt, *args):
                print("web-access " + (fmt % args), flush=True)

        print("web starting", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp
    ports:
      - "127.0.0.1:18087:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
    restart: unless-stopped

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

**This model directly covers the lesson's four operational topics:**

| Component | Design | What to Observe |
| --- | --- | --- |
| `db` | PostgreSQL 16, persistent named volume | SQL data, volume disk usage, backup/restore |
| `web` | Python HTTP with stdout access logs | `docker compose logs`, healthcheck |
| `logging` | `local`, `max-size=10m`, `max-file=3` on both services | Runtime LogConfig, host log cap |
| `restart` | `unless-stopped` | Distinguish restart policy from unhealthy |
| `depends_on` | Web waits for DB health during Compose startup | Does not replace post-reboot reconnect logic |
| `secrets` | PostgreSQL reads password file at `/run/secrets` | Source path, permissions, secret lifecycle |
| `read_only`/`tmpfs` | Web RO rootfs, `/tmp` scratch only | Prevents business file writes to container layer |
| `ports` | Only `127.0.0.1:18087` on host | Prevents exposing database or web across all interfaces |

**Intentional limitations:**

- API only opens a TCP check to DB, not business SQL queries. PostgreSQL still requires SQL-level verification.
- `postgres:16-alpine` and `python:3.12-alpine` are convenient lab tags; production should pin approved digests/versions and update per policy.
- `web`'s `read_only: true` does not affect `db`'s named volume; DB must be able to write to its storage.
- `logging` governs only Docker-captured stdout/stderr logs; it does not rotate `pg_wal` or dump files.
- `restart: unless-stopped` does not cause Docker to restart a container marked `unhealthy` solely due to healthchecks.

### 11.1. Validate the Model Before Starting

```bash
docker context show
docker compose version

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml config --quiet

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml config
```

Expected:

1. Exactly `db` and `web` services, with `db` not publishing port 5432 to the host.
2. `db.volumes` mounts named volume `db_data` at `/var/lib/postgresql/data`.
3. `web.ports` publishes only host `127.0.0.1:18087`.
4. Both services have `logging.driver=local`, `max-size=10m`, and `max-file=3`.
5. `db` gets secret `db_password` pointing to host file `secrets/db-password.txt`.
6. No external/global volume names, `container_name`, or uncontrolled host data bind mounts.

If `DB_PASSWORD_FILE` is exported in your shell, it can override `env/lab.env`. Inspect the final model while **never printing secrets or sensitive values** to public logs.

## 12. Lab A — Start, Create Data, and Observe State

### 12.1. Run Only After Preflight

Confirm you target the test Docker host and the project name holds no real resources:

```bash
docker ps -a --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

If a project with this name already exists with unknown ownership, **stop** and do not delete it. Pick a fresh lab project name instead.

Start:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  up -d --wait --wait-timeout 120 db web

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -a
```

Compose creates the network, named volume, and containers. `--wait` waits for running/healthy per healthcheck, not replacing SQL/integration tests. If image pull fails, disk is full, or secrets cannot be read, inspect error messages and `logs` before editing the model.

### 12.2. Check HTTP and Logs

```bash
curl -fsS http://127.0.0.1:18087/healthz
curl -fsS http://127.0.0.1:18087/
curl -fsS http://127.0.0.1:18087/

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --timestamps --tail=30 web
```

Expected HTTP output:

```text
healthy
lab=backup-ops-lab
```

In web logs, you will see `web-access ...` lines printed by Python to stdout. Docker's logging driver captures them; no `/var/log/web.log` file is created inside `web`'s rootfs.

In PowerShell, `curl` may be an alias; use `curl.exe -fsS http://127.0.0.1:18087/`. If Docker context targets a remote VM, `127.0.0.1` belongs to the Docker host, not necessarily the CLI laptop.

### 12.3. Create a Table and Data Marker

Run **only against the lab project's DB**:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE IF NOT EXISTS lab_note (id integer PRIMARY KEY, note text NOT NULL);"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_note (id, note) VALUES (1, 'before-backup') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

Expect one row `id=1, note=before-backup`. `ON CONFLICT` updates the marker if the table already existed in the lab, without **resetting other volume data**. For a clean drill from scratch, use a new disposable project/volume instead of wiping clusters carelessly.

### 12.4. Inspect the Actual Data Source

```bash
cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q db)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

Locate the mount with `Destination=/var/lib/postgresql/data` and `Type=volume`; source/volume must belong to project `ops-demo-lab`. This is the **live running** data source, not a backup.

## 13. Lab B — Create a Logical Backup and Verify the Dump

### 13.1. Why Use `-Fc` Archive Format?

`pg_dump -Fc` creates a logical backup in **custom archive format**, read via `pg_restore`. It captures schema and data of the selected database as a single consistent snapshot. Custom archives allow listing objects and flexible restore options compared to plain SQL.

It does **not** automatically include server-level roles/globals, other databases, uploaded files, secret stores, or WAL/PITR. Those components require separate strategies.

### 13.2. Windows PowerShell 5.1-Safe Method: Dump Inside Container, Then Copy

For a very small lab database, this avoids **binary stdout redirection in PowerShell 5.1**, which can corrupt byte streams:

```bash
# 1. Create small archive inside the test DB container
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc -f /tmp/demoapp-lab.dump

# 2. Copy archive to backups directory on the CLI machine
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  cp db:/tmp/demoapp-lab.dump ./backups/demoapp-lab.dump

# 3. Delete the TEMPORARY file in the lab container /tmp ONLY after copy succeeds
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db rm -f /tmp/demoapp-lab.dump
```

**Important rules:**

- After step (1), verify `pg_dump` exited 0; after step (2), confirm `cp` succeeded and the host file actually exists and is non-empty. **Do not run step (3) if copying failed**, preserving diagnostic access.
- `/tmp/demoapp-lab.dump` sits inside the DB container's writable layer using Engine disk; this method is appropriate **only for tiny lab dumps**. In production with large backups, never write archives into container writable layers where they can fill Docker Root Dir.
- `./backups/demoapp-lab.dump` on the CLI host is still only a **local** copy, not off-host disaster recovery.
- Dump files can contain sensitive data; restrict permissions and never commit them.

On Linux/macOS:

```bash
test -s backups/demoapp-lab.dump
chmod 600 backups/demoapp-lab.dump
sha256sum backups/demoapp-lab.dump
```

On Windows PowerShell:

```powershell
Get-Item .\backups\demoapp-lab.dump
Get-FileHash .\backups\demoapp-lab.dump -Algorithm SHA256
```

PowerShell 5.1 needs proper file ACLs; `Get-FileHash` computes only a checksum and **does not prove restore succeeds**. When transferring archives to another storage target, compare the **destination checksum** against the source checksum.

### 13.3. Alternative for Linux/macOS: Stream Archive Directly to Host

With bash/zsh and sufficient host disk space:

```bash
umask 077

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc \
  > backups/demoapp-stream.dump

test -s backups/demoapp-stream.dump
```

`-T` disables TTY allocation so terminal control bytes do not corrupt the binary dump. This avoids storing a large temporary dump in the DB container's writable layer. However, **it still writes to the filesystem of the machine running the shell**, requiring disk headroom, exit-code checks, checksum verification, and off-host copying.

Never use this redirection syntax in **Windows PowerShell 5.1** for binary archives; PowerShell 5.1 can re-encode native command stdout, corrupting the dump. Use in-container `pg_dump -f` + `docker compose cp` for the lab, or a properly binary-safe backup tool.

### 13.4. Compare Source Contents Before Restoring

After creating the backup, insert a **new** row into the source database:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_note (id, note) VALUES (2, 'after-backup') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

The source database now holds `id=1` and `id=2`, whereas the archive **was taken before `id=2` existed**. When restoring the archive into a fresh cluster, you expect only `id=1`—a clear demonstration of a **recovery point**.

## 14. Lab C — Restore into a Completely Separate Compose Project

### 14.1. Do Not Overwrite the Source

**Do not** run `pg_restore` against `ops-demo-lab` in this lesson. The source project holds live lab data, while `ops-restore-lab` is the clean recovery target.

First verify the target project name holds no existing resources:

```bash
docker ps -a --filter label=com.docker.compose.project=ops-restore-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

If projects/volumes already exist with unclear origin, **stop**. Pick another restore project name, update all commands below, and verify again; never run `down --volumes` to clear room.

### 14.2. Create the Target Cluster Running Only PostgreSQL

Use the **same Compose file with a different project name**:

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml config --quiet

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  up -d --wait --wait-timeout 120 db
```

`up ... db` creates only `db` and its dependencies; `web` is not started. The target PostgreSQL uses a new named volume, normally `ops-restore-lab_db_data`. Because port 5432 is not published to the host, both projects run side by side cleanly on the test Docker Engine.

### 14.3. Copy Archive into the Restore Container

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  cp ./backups/demoapp-lab.dump db:/tmp/demoapp-lab.dump

# docker cp may create container files owned by root with different permissions.
# Fix permissions ONLY on the TEMPORARY dump file inside the LAB restore container.
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u root db \
  sh -c 'chown postgres:postgres /tmp/demoapp-lab.dump && chmod 600 /tmp/demoapp-lab.dump'
```

Never `chmod 777` a backup file. In real systems, dumps contain sensitive data; the PostgreSQL user inside the restore container must read the archive, while no other users need access.

### 14.4. Inspect the Archive Catalog

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_restore -l /tmp/demoapp-lab.dump
```

`pg_restore -l` lists archive objects; it detects corrupted/invalid archives, yet **still does not replace a full restore test**.

### 14.5. Restore into the Empty Database and Verify Data

The `demoapp` database in the new restore project was created fresh by the official PostgreSQL image during cluster init. It is empty of **application schemas**; never restore blindly into a database holding unknown existing tables/data.

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_restore -U demo -d demoapp \
  --no-owner --exit-on-error \
  /tmp/demoapp-lab.dump

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

Expected output:

```text
 id |     note
----+---------------
  1 | before-backup
```

At this moment, the source project also has `id=2, after-backup`, while the restore project **lacks** that row. This illustrates **data loss after the recovery point**, not a restore bug.

Verify explicitly:

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "SELECT COUNT(*) AS restored_rows FROM lab_note;"
```

Expect `restored_rows=1`. For real databases, check multiple tables, constraints, extensions, roles, migrations, consistency with uploaded files, and application smoke tests rather than a single demo row.

### 14.6. What Did the Lab Prove?

- A custom archive can be copied, catalog-verified, and restored into a fresh PostgreSQL cluster.
- Separating project names gives source and target distinct named volumes **when no global/external volume names are used**.
- Backups represent a point in time: writes occurring after the backup are absent on restore.
- This logical dump/restore test **does not** validate full production recovery: cluster globals, external file storage, networking, auth, backup encryption, off-host transport, PITR, and RTO must all be tested separately.

### 14.7. Never Let Restore Drills Cause Real Side Effects

For real applications, a restore project should:

- Run on an isolated network without published ports or unnecessary egress.
- Never connect to production payment gateways, email/SMS providers, queues, or real webhooks.
- Mask/anonymize sensitive data per policy where required.
- Never reuse production secrets without explicit approval.
- Stay isolated and be cleaned up per retention once evidence is captured.

**Restoring is not just running SQL; it is proving a system can come back to life safely within controlled boundaries.**

## 15. Lab D — Verify Active Runtime Log Rotation

### 15.1. Read Logger Configuration from Running Containers

Bash/zsh:

```bash
web_id="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q web)"

db_id="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q db)"

docker inspect --format '{{json .HostConfig.LogConfig}}' "$web_id"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$db_id"
```

PowerShell:

```powershell
$webId = docker compose -p ops-demo-lab --env-file env/lab.env -f compose.yaml ps -q web
$dbId = docker compose -p ops-demo-lab --env-file env/lab.env -f compose.yaml ps -q db
docker inspect --format '{{json .HostConfig.LogConfig}}' $webId
docker inspect --format '{{json .HostConfig.LogConfig}}' $dbId
```

Compare `Type=local` and `max-size`/`max-file` options against the Compose model. If runtime still differs from YAML, containers may not have been recreated or `up` used a different file set.

### 15.2. Observe Log Lines Without Intentionally Filling Logs

```bash
curl -fsS http://127.0.0.1:18087/
curl -fsS http://127.0.0.1:18087/healthz

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  logs --timestamps --tail=30 web
```

You do not need to generate hundreds of MB of logs to test rotation bounds; you have verified both the model and runtime logger options. If load/performance testing is truly needed, run on an isolated test host with disk/memory quotas and monitoring—never try to trigger disk full on an active host.

### 15.3. What `logging` Does Not Solve

If an app writes its own `/var/log/app.log`, or PostgreSQL WAL grows rapidly, they are **not truncated by `local.max-size`**. When disk fills despite configured log rotation, find the true growing category rather than bumping `max-file` assuming the issue is solved.

## 16. Lab E — Inspect Capacity Without Deleting Resources

### 16.1. On the Test Docker Engine

```bash
docker system df
docker system df -v
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

Expected:

- Two projects with independent DB volumes.
- `python:3.12-alpine`/`postgres:16-alpine` images in use on the host.
- Docker Root Dir holds images, containers, volume data, and build cache per Engine layout.

Never assume "reclaimable" bytes are harmless to wipe. In the lab, resources created by both projects are still needed for testing/restore verification.

### 16.2. Inspect Backup Files

In bash/Linux/macOS:

```bash
du -sh backups
ls -lh backups
df -h .
df -i .
```

In PowerShell, inspect file sizes with:

```powershell
Get-ChildItem .\backups | Select-Object Name, Length
```

Host filesystem commands measure **the machine running the CLI**, which may not be where Docker volumes live if the daemon is remote. For production backups, track **dump creation space**, **staging space**, **off-host storage**, and **database disk** separately.

### 16.3. Estimating Headroom for a Backup Cycle

Illustrative example:

| Component | Expected Space |
| --- | ---: |
| Current database + WAL | 25 GiB |
| Estimated custom-format dump | 6 GiB |
| Temp + final dump if copied on the same host | Potentially +12 GiB at peak |
| Other logs/caches | 2 GiB |
| Growth/maintenance headroom | Must budget additionally |

Never take `pg_dump` sizes from a different database as exact predictions, since compression ratios, data types, indexes, and workloads vary. Streaming backups directly to off-host storage or a separate filesystem lowers peak local usage, though it requires verifying network throughput, interruption handling, and completion integrity.

### 16.4. Never Verify "Disk Full" by Creating Giant Files

Capacity lessons require **observation and forecasting**, not running `dd` to fill a disk with dummy files. On multi-container hosts, intentionally filling a filesystem can halt writes across the entire stack and database.

If you ever rehearse ENOSPC incidents, run exclusively inside an isolated VM/volume sandbox with quotas and an approved reset plan—never on a shared Docker Root Dir.

## 17. Organizing Backup Schedules and Retention in Practice

### 17.1. Backup Jobs Must Run Outside the Request Lifecycle

Never make an API run `pg_dump` inside an HTTP request handler. On a single host, backup schedules are typically triggered by a **host scheduler** (cron, systemd timer, or CI orchestrator) or a dedicated backup service, without hacking database entrypoints into manual backup loops.

A minimal job must:

1. Target the exact project, Compose files, and context.
2. Ensure no concurrent backup is writing to the same destination.
3. Verify database health and backup user permissions.
4. Write the archive to a restricted-permission temporary file.
5. Verify exit status, size, format, and checksum.
6. Transfer off-host and verify the destination copy.
7. Mark **backup successful** only once all policy-required steps pass.
8. Emit metrics/alerts; enforce retention only after eligible copies exist.

### 17.2. Linux Host Script Template for Safer Local Dumps

The snippet below is a **skeleton for Linux hosts with bash, `flock`, and `sha256sum`**. It creates only a **local archive** without off-host transfer or restore verification. Never install in production cron until adapting all paths/owners and adding proper permissions, encryption, monitoring, and retention.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# Example paths; MUST be adjusted to authorized workspace/host paths.
stack_dir=/srv/compose-backup-ops-lab
backup_dir=/srv/backup-staging
project=ops-demo-lab

cd "$stack_dir"
mkdir -p "$backup_dir"

# Prevent two backup runs from overwriting each other.
exec 9>"$backup_dir/.backup.lock"
if ! flock -n 9; then
  echo "BACKUP_SKIPPED: another backup is running" >&2
  exit 75
fi

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
partial="$(mktemp "$backup_dir/.demoapp-$stamp.XXXXXX.partial")"
archive="$backup_dir/demoapp-$stamp.dump"

cleanup() {
  status=$?
  rm -f -- "$partial"
  exit "$status"
}
trap cleanup EXIT

if [ -e "$archive" ]; then
  echo "BACKUP_FAIL: archive name already exists" >&2
  exit 1
fi

docker compose -p "$project" \
  --env-file env/lab.env -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc > "$partial"

test -s "$partial"
mv -- "$partial" "$archive"
sha256sum "$archive" > "$archive.sha256"

echo "LOCAL_BACKUP_CREATED: $archive"
echo "OFFHOST_TRANSFER_AND_RESTORE_VERIFICATION_STILL_REQUIRED"
```

**Reading the script:**

- `set -Eeuo pipefail` halts on errors; redirects binary `pg_dump` output directly from the container via `-T` into a host file in `backup_dir`.
- `umask 077` restricts permissions on new files. Backups still need filesystem and transport security controls.
- `flock -n 9` prevents overlapping runs; alert when a run is skipped due to locking rather than counting skipped runs as successful backups.
- `mktemp` creates an unpredictable temp file; `mv` promotes it to the final archive name only after dumping finishes and size is non-empty.
- `trap` cleans up temp files on failure; it **never** deletes finished archives or the DB named volume.
- `sha256sum` writes the archive checksum. After off-host transfer, compare destination checksum against source; checksums alone do not verify logical restore.
- The script **does not** prune old dumps, decrypt/rotate passwords, or push files off-host. Those steps need dedicated tested tooling/policies.
- `/srv/compose-backup-ops-lab` and `/srv/backup-staging` are hypothetical paths, not pre-created or verified paths on your host.

**Host caveat:** This script must run on a machine with Docker CLI access to the Engine, writing the backup onto **the script runner's filesystem**. With a remote Docker context, backup traffic crosses the daemon/container connection; evaluate throughput, transport security, and daemon access rights.

### 17.3. Cron/systemd Timers and Job Monitoring

Illustrative cron line once the script is placed on a host:

```cron
15 2 * * * /usr/local/sbin/backup-demoapp.sh >> /var/log/backup-demoapp-job.log 2>&1
```

This means the job **is invoked** daily at 02:15 in the scheduler's timezone, **not** that the backup succeeded. Ensure:

- PATH, Docker context, Engine access, and working directory are explicitly configured.
- Alerts fire on non-zero exit status, stale last-success timestamp, archive age, or failed off-host transfer.
- Log rotation/retention exists **for the backup job's own log** if redirected to `/var/log`.
- Long-running jobs holding locks are handled cleanly when the next schedule arrives.
- Timezone, DST, and cadence match RPO.

Systemd timers integrate natively with journald, exit codes, and `OnFailure` units per host policy. Never run both cron and a systemd timer for **the exact same backup** without locking and clear ownership.

### 17.4. Retention Is Not Blindly "Delete Everything Older Than N Days"

An example retention policy might keep:

- Most recent daily backup for 7 days.
- Weekly backups for 4 weeks.
- Monthly backups for 3–12 months.
- Off-host copies with independent permissions/retention aligned with legal and data-classification rules.

These numbers are examples only. Never run automated `find ... -delete` without verifying the target filesystem, filename patterns, confirmed off-host copies, confirmed usability of the latest backup, and protection against touching unrelated directories.

Pay special attention to the **last known-restorable backup**: never delete it solely because its timestamp aged out if all newer jobs failed.

## 18. Single-Host Monitoring and Alerting Framework

### 18.1. Never Turn a `logs -f` Terminal into Your Monitoring System

Leaving a terminal open on `docker compose logs --follow` helps live debugging, yet disconnects, closes, or goes unwatched. Production needs proper collectors, metrics backends, and alerting.

A minimal four-layer design:

| Layer | Metrics/Events | Required Alerts |
| --- | --- | --- |
| Host | Free disk, free inodes, CPU, RAM, I/O, Docker daemon | Disk forecast, read-only filesystem, daemon unreachable |
| Containers | Up/running, restarts, health, memory/CPU | Prolonged exited/restart-loop/unhealthy states |
| App/DB | HTTP errors/latency, DB connections, WAL/archive, query errors | SLO breach, DB unavailable, WAL buildup |
| Backup/restore | Last success time, RPO lag, off-host transfer, last restore drill | Backup failed/stale, abnormal archive size, restore check failed |

Dashboards can use your organization's existing metrics/logging stack (Prometheus/exporters, Grafana, log collectors, cloud monitoring, etc.). Compose manages containers; **it does not configure end-to-end alerting automatically**.

### 18.2. Define Alerts with Clear Owners

Example:

```text
ALERT: Database backup stale
  Condition: No successful local+offhost backup in > 26 hours
  Scope: demoapp stack, single host
  Recipients: primary + backup on-call
  First steps: check scheduler/job exit status, disk, secrets, DB health
  Forbidden: deleting volumes or the sole remaining backup to free space
  Resolution: verified new backup with checksum/off-host copy and restore check
```

"26 hours" fits only a daily backup example with grace slack; if RPO is 1 hour, that alert is far too slow. Tune alerts to fire before backup age breaches RPO or before disk headroom runs out.

### 18.3. PostgreSQL-Specific Metrics Worth Watching

For persistent databases:

- Database size and table/index growth rates.
- Free disk on filesystems holding `PGDATA`, WAL, and backup staging.
- Active connections, long-running transactions, locks.
- WAL generation/archiving failures and replication slot lag (if used).
- Checkpoint activity, error logs, timeouts.
- Backup age, backup duration, and restore rehearsal outcomes.

Never rely solely on `pg_isready`: it can report accepting connections while the app still fails querying missing tables or corrupted data.

### 18.4. Alerts Must Have Blast-Radius Containment Plans

Under disk pressure or DB errors, the first question is not "should we try restarting?" but:

1. Are writes failing and risking corruption?
2. Which data can still be preserved/recovered?
3. Should non-essential workloads pause to slow disk growth?
4. Is expanding storage or cleaning **approved** artifacts the lowest-risk step?
5. After fixing, how are data integrity and application behavior verified?

A good runbook's **"do not do"** list is just as important as its commands.

## 19. Capacity Planning for Databases, Logs, and Backups on One Host

### 19.1. Required Space Is More Than Current Database Size

A rough capacity budget should include:

```text
Total host space required
  = database (tables + indexes)
  + WAL / temporary DB operations
  + app data and other volumes
  + container logs and file logs
  + images / build cache / writable layers
  + backup staging and temp files
  + headroom for growth, restore/migrations, and incidents
```

Never sum two volumes on separate filesystems blindly; calculate **headroom per filesystem** and data path. If PostgreSQL `PGDATA` and backup staging share `/var`, both compete for the same partition. If backups stream to another mount, that destination still needs adequate space.

### 19.2. Simple Forecasting Formula

If a filesystem currently has $F$ GiB available, grows on average $g$ GiB/day, and requires safety headroom $H$ GiB:

$$
T_{\text{days}} \approx \frac{F-H}{g}
$$

This is a **linear estimate**, valid only when `g > 0` and growth is roughly linear. Illustrative example: 60 GiB free, 20 GiB reserved headroom, growing at 4 GiB/day leaves roughly **10 days** before hitting headroom. However, batch jobs, full backups, and WAL spikes can suddenly consume many GiB; combine baseline growth with peak headroom.

Do not wait until forecasts show 1 day left to alert if expanding disks, verifying backups, or scheduling DB maintenance takes multiple days.

### 19.3. Free Disk Bytes Are Not the Only Resource

- **Inodes:** millions of tiny files can exhaust inodes before bytes run out.
- **RAM:** tmpfs and page cache create memory pressure; never move every log file into tmpfs just to "save disk."
- **I/O throughput:** heavy backup reads compete with database I/O; schedule off-peak if RPO permits.
- **Network throughput:** off-host transfers need reliable bandwidth, retries, and resume/verify logic.
- **CPU:** backup compression, TLS, and log collectors consume CPU.
- **Restore targets:** restoring can need **more disk space** than a compressed custom dump because indexes and database files expand.

A dashboard showing "Disk 50% used" does not prove RTO is achievable if a restore takes 3 hours against a 30-minute target.

### 19.4. Growth and Retention Policies Need Owners

| Data | Primary Owner | Rules to Define |
| --- | --- | --- |
| PostgreSQL DB/WAL | DBA or application owner | Growth, partitioning, vacuuming, WAL monitoring, backups |
| Docker stdout logs | Platform/DevOps | Driver, max-size/max-file, central log retention |
| App logs in volumes | Application owner | App/host rotation, storage path, access, retention |
| Backup dumps | Backup/operations owner | Off-host storage, encryption, retention, restore cadence |
| Images/build cache | Platform/CI owner | Allowlist/age/policy cleanup without touching data volumes |
| Host storage | Host/infra owner | Capacity planning, alerts, disk upgrades, incident actions |

Never run a single root-privileged cleanup job across every category merely because they all "use disk."

## 20. Incident Runbooks for Four Scenarios

### 20.1. Scenario A: PostgreSQL `unhealthy`

**Signals:** `docker compose ps -a` shows DB running/unhealthy; API may return 503.

**Initial investigation:**

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -a

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --tail=100 db

cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml ps -q db)"
docker inspect --format '{{json .State.Health}}' "$cid"
```

**Triage questions:**

- Is the DB process running or exited? What is `ExitCode`?
- Is `pg_isready` failing because DB is still starting, connection refused, wrong credentials, or wrong network?
- Do logs show `No space left on device`, data directory permission errors, WAL/checkpoint issues, or incompatible database files?
- Is the filesystem holding PGDATA or its inodes exhausted?
- Does the volume mount source match the right project?

**Do not do:** delete `pg_wal`, recursively `chown` PGDATA carelessly, delete the volume, change major image tags randomly, or increase retries to mask failures. If data corruption is suspected, preserve the current state and follow specialized DB recovery/backup procedures.

### 20.2. Scenario B: `web` Restarting Continuously

**Signals:** Restart count climbs, logs repeat startup entries, API returns intermittent errors.

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --timestamps --tail=100 web

cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml ps -q web)"

docker inspect --format '{{.RestartCount}}' "$cid"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

Distinguish code/config/secret bugs, post-reboot unready DB, OOM, disk exhaustion, and healthchecks. In Compose, `restart: unless-stopped` does not mean "restart on unhealthy"; if restart count increases, check process exits and daemon events.

When containers recreate frequently, local log/health history vanishes with old IDs; rely on external long-term telemetry and deployment records.

### 20.3. Scenario C: Stale Backup

**Signals:** Last successful backup exceeded the RPO-aligned threshold.

**Action order:**

1. Verify whether cron/timer/CI actually executed and check its exit status.
2. Verify Docker context, project, database name, and backup user.
3. Check host disk/inodes, backup directory, temp space, and remote storage quotas.
4. Check off-host connectivity, encryption keys, and expired permissions/credentials.
5. If local dump succeeded yet transfer failed, **do not** mark the backup successful under an off-host policy.
6. If dump size looks abnormal, verify archive/restore; never auto-delete the previous valid backup.
7. Once a valid new backup exists, update last-success metrics and address root cause.

**Do not do:** automatically delete the **sole** remaining valid old backup just because newer jobs failed or newer empty files exist.

### 20.4. Scenario D: Disk/Inodes Nearly Full

**Signals:** Disk at 90%, DB WAL growing rapidly, `docker system df` shows large image/volume usage.

```bash
# On the Linux Docker host, not another laptop
df -h
df -i
docker system df -v
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

**Triage order:**

- If PGDATA/WAL dominates: investigate DB growth, replication/archiving, long transactions; never alter raw files manually.
- If backup dumps dominate: verify off-host copies/retention, offload storage, or clean **only explicitly approved** old archives.
- If stdout logs dominate: inspect `LogConfig`, log rate, and rotation; never delete open driver-managed files.
- If build cache/images dominate: inventory, verify unused resources, then run approved cleanups.
- If inodes are exhausted: locate which directory generates millions of tiny files rather than trying to fix it with raw byte expansion.

After restoring headroom, review alerts and capacity plans. Never free just 1 GiB temporarily when the workload grows 5 GiB/day.

## 21. Symptom-Based Troubleshooting Table

| Symptom | Likely Cause | Checks and Actions |
| --- | --- | --- |
| `docker compose up` passes yet API errors | Container running while app/DB not ready | `ps`, health, `logs`, SQL/HTTP smoke tests |
| DB healthy yet SQL reports missing tables | `pg_isready` does not check schemas | Migration/seed/schema tests, volume source |
| Backup dump is 0 bytes | `pg_dump` failed, redirection created empty file | Exit code, stderr, DB auth, disk; never publish empty file |
| `pg_restore` says invalid archive | File corrupted, wrong binary copy/redirection | Checksum, `pg_restore -l`, inspect export/copy method |
| Binary dump corrupted in PowerShell 5.1 | Native stdout redirection re-encoded bytes | Dump via `-f` inside container then `docker compose cp`, or binary-safe tool |
| Restore reports relation already exists | Target DB already holds schema | Use a fresh restore DB/project; never delete source |
| Restored DB lacks roles/privileges | Single-DB `pg_dump` excludes globals | Back up/restore roles/grants/extensions per plan |
| Restored app lacks uploaded files | Uploads live outside PostgreSQL | Back up object storage/bind volumes aligned with consistency boundary |
| Restore succeeds yet newer records missing | Backup predates later transactions | Compare against recovery point/RPO; evaluate PITR if needed |
| Large backup fills disk | Temp archive written to container layer / local disk | Stream or target dedicated storage with reserved headroom |
| `docker compose logs` lacks old history | Rotation, removed container, or non-local driver | Central log store/retention; capture logs before cleanup |
| Container logs grow unbounded | `json-file` missing rotation or extreme log rate | Configure driver/options, recreate safely, reduce log noise |
| `logging.max-size` set yet DB disk fills | PostgreSQL WAL/volume outside stdout logging | Inspect volume/DB metrics; never delete WAL |
| `local` driver options did not apply | Container not recreated after YAML edit | `config`, `inspect HostConfig.LogConfig`, `up` with exact model |
| `restart` fails to clear `unhealthy` | Healthcheck does not auto-trigger restart | Diagnose app/DB, alerts, runbook |
| `RestartCount` climbs sharply | Process crashes / daemon events | Logs, `ExitCode`, OOM, disk, configs |
| `df -h` shows space yet file creation fails | Inodes exhausted or permissions | `df -i`, source of small files, quotas/ACLs |
| `docker system df` reports large reclaimable | Unreferenced images/cache/volumes counted | Inventory owners; avoid pruning unverified data |
| Source and restore share the same DB | Matching `-p` or global volume `name` | `config`/`inspect .Mounts`, isolate projects/volumes |
| Host backup lost with host failure | Copy shared host failure domain | Encrypted off-host copies and restore drills |
| Secret file changed yet DB keeps old password | PostgreSQL cluster already initialized | Run SQL password rotation separately; never reset volume |
| Cron job runs yet creates no new files | PATH/context, lock, working dir, permissions | Job logs/exit status, lock state, and environment |
| Host log file too huge | App file logging bypasses Docker driver | App log rotation / central shipping; don't confuse with `LogConfig` |
| Out of space pulling/building images | Docker Root Dir / cache / storage pressure | `docker system df -v`, capacity, controlled cache cleanup |
| Checksum matches yet restore fails | Checksum only checks bytes didn't drift | SQL/app restore drills; verify versions/roles |

### 21.1. Investigate the Exact Failing Layer

```text
Stack fails to create  -> Compose config/Engine/ports/mounts/secrets
Container exited       -> process exit code/logs/restarts/OOM
Container unhealthy    -> health probe + service readiness
App returns biz error  -> application metrics, SQL/schema, dependencies
Backup stale/failed    -> scheduler, storage, tool exit, off-host status
Disk full              -> filesystem bytes + inodes + growth source
Restore fails          -> archive integrity + target schema/roles/version
```

Never mix layers by "tweaking healthcheck to turn green" while the DB cannot write WAL.

## 22. Thought Exercises and Review Questions

### Question 1. Is a Named Volume a Backup?

A DB runs with `volumes: ["db_data:/var/lib/postgresql/data"]`. The team assumes data is safe because it persists across container recreations. True or false?

**Suggested answer:** False. A volume is live operational storage; it does not protect against host/disk loss, logical corruption, or accidental deletion. Independent off-host copies and restore drills are required.

### Question 2. Two Backups on One Drive

A team keeps 30 dumps in `/srv/backups`, on the same disk as PostgreSQL. The host loses that disk. What strategy change is required?

**Answer:** Off-host backups in an independent failure domain with encryption, retention, and restore tests; two directories on one disk are not disaster recovery.

### Question 3. Backup Succeeds Yet Misses RPO

The job runs every 24 hours while the system allows at most 1 hour of data loss. Can increasing retention from 7 to 30 days meet the goal?

**Answer:** No. Retention does not shrink the gap between recovery points. Change backup cadence/method, consider WAL/PITR, and alert in alignment with RPO.

### Question 4. Restore Drill Shows 1 Row While Source Has 2

After taking a dump, the source inserts `id=2`. Restoring into a new project yields only `id=1`. Is this data loss from a corrupted backup?

**Answer:** Not necessarily. The backup reflects the moment it was created; transactions committed afterward are absent from that dump. That is the recovery-point boundary RPO must account for.

### Question 5. Why Not `cp -r` PGDATA While DB Writes?

An on-call engineer wants to quickly copy an active named volume without `pg_dump` or a physical backup tool. What is the risk?

**Answer:** Copying concurrently mutating files yields inconsistent snapshots or missing WAL, breaking recovery guarantees. Use logical dumps or verified database-aware physical backup/snapshot tools.

### Question 6. Is `pg_dump` Enough to Restore a Whole System?

Restoring `demoapp`'s archive succeeds, yet the API fails login because roles and external object storage are missing.

**Answer:** No. A single-database dump omits cluster globals/roles and external uploads/secrets/configs. Runbooks must inventory all dependencies and test the application post-restore.

### Question 7. Does `healthy` Mean Backups Are Fresh?

PostgreSQL stayed healthy for a month while zero backup jobs succeeded. Can the system be considered protected?

**Answer:** No. Healthchecks measure current readiness; backup freshness, off-host copies, and restore checks are separate signals requiring dedicated monitoring.

### Question 8. Does a Healthcheck Restart Containers?

Service `web` turns unhealthy while its process stays alive. Does `restart: unless-stopped` auto-restart based on health state?

**Answer:** Not under default Docker Engine/Compose behavior. Restart policies handle lifecycle/exit policies, while healthchecks report status. Alerts and explicit remediation are required.

### Question 9. Does `logging.max-size` Cap PostgreSQL WAL?

DB sets `logging.driver: local` and `max-size: "10m"`, yet the disk holding `pg_wal` keeps growing. Is Compose logging broken?

**Answer:** No. WAL is PostgreSQL data inside a volume, not stdout/stderr logs rotated by Docker's logging driver. Investigate DB WAL, archiving, and replication slots.

### Question 10. Is Log Rotation Log Archival?

A team keeps `max-file: "3"` and replaces containers every deploy; now they need to investigate last week's incident. Are the logs guaranteed to exist?

**Answer:** No. Rotation and container lifecycles cap local history; central log stores/retention and pre-cleanup capture are needed.

### Question 11. Bytes Available Yet App Cannot Write Files

`df -h` shows 20 GiB free, yet the DB reports it cannot create files. What else must you check?

**Answer:** `df -i` for inodes, quotas, read-only mounts, permissions, whether you checked the right mount/daemon host, and logs. Free bytes alone are insufficient.

### Question 12. Can We Run `docker system prune --volumes` Quickly?

`docker system df` reports many "reclaimable" bytes and the host is nearly full. Should you delete all unused volumes?

**Answer:** No. Volumes "not attached to running containers" may hold valuable backups or data awaiting restore. Inventory ownership and retention, deleting only explicitly approved resources.

### Question 13. Two Restore Projects Sharing a Volume?

You run `-p ops-restore-lab`, yet YAML sets `volumes.db_data.name: global_postgres_data`. Is it still isolated from the source?

**Answer:** Not guaranteed. Global volume names override project prefixes; both projects could point to the same volume. Check effective config and inspect mounts before restoring.

### Question 14. Why Does PowerShell 5.1 Binary Redirection Fail?

You ran `docker compose exec -T db pg_dump -Fc > db.dump` in Windows PowerShell 5.1, and `pg_restore` rejects the archive. Why?

**Answer:** PowerShell 5.1 native stdout redirection can re-encode binary byte streams. Use in-container `pg_dump -f` + `docker compose cp` for labs, or binary-safe pipeline/backup tools.

### Question 15. How Much Free Space Does Each Backup Require?

A 6 GiB dump is written to a temp file on the same filesystem, then copied into the final file on that same filesystem before deleting the temp file. Is 6 GiB free enough?

**Answer:** Unlikely; at peak you may need space for both temp and final copies (around 12 GiB excluding overhead) plus DB WAL/app headroom. Streaming or atomic renames on the same filesystem reduce peak usage where suitable.

### Question 16. Backup File Exists Yet Off-Host Transfer Failed

The local dump exited 0 with a valid checksum, yet remote upload failed. Should the dashboard mark the backup complete?

**Answer:** If policy requires an off-host copy, **no**. Track local dumps and off-host validated backups separately; mark success only when the full strategy completes.

### Question 17. Before Pruning Old Backups

The last three backups failed, while a 5-day-old backup restored cleanly. A retention job wants to purge all files older than 3 days. Should it run?

**Answer:** No. That may be the sole remaining recoverable copy. Retention must guard against backup failures, missing off-host copies, and minimum recoverable count—not just file age.

### Question 18. Why Monitor Before Disk Actually Fills?

Disk is 70% full, growing 5 GiB/day, and provisioning extra storage takes 3 days. What should you do?

**Answer:** Forecast days to threshold, configure alerts/headroom earlier than lead time, find the growth source, and initiate capacity changes. Never wait for 100% full to start an incident.

### Question 19. New Container Still Has Old Log Options?

You edited YAML logger settings and ran `docker compose restart web`, yet `inspect` still shows old driver/options. Why?

**Answer:** Restart does not recreate the container to apply updated `HostConfig` logging. Run `up` with the right config/project/files and verify runtime within an approved maintenance plan.

### Question 20. Should Backups and Restore Drills Share One Project?

Someone wants to run `pg_restore` straight into the source DB for a "quick test." Why is this dangerous?

**Answer:** It can overwrite/conflict with live schemas and data. Restore drills require a separate cluster/volume/project, isolated networks/secrets, and zero production side effects.

## 23. Single-Host Compose Operations Checklist

### 23.1. Data and Backups

- [ ] I know which services hold persistent data: named volumes, bind mounts, external storage.
- [ ] I verified Docker context, project name, exact volume sources/targets, and data owners.
- [ ] Database data/WAL live on proper storage, never inside tmpfs or uncontrolled writable layers.
- [ ] Workload RPO/RTO are defined and matched against backup cadence and restore times.
- [ ] I distinguish single-DB logical dumps from physical backups, cluster globals, and WAL/PITR.
- [ ] Backup jobs verify exit codes, file sizes, integrity/catalog/checksums, and timestamps.
- [ ] At least one eligible backup copy resides **outside the host's failure domain**.
- [ ] Backup files have encryption/permissions, rotation/retention, and separate access controls.
- [ ] Periodic restore drills run in isolated environments with SQL and app assertions.
- [ ] Roles, extensions, migrations, secrets, and non-DB file uploads have recovery plans.
- [ ] Backup success metrics track both off-host transfer and restore verification per policy.
- [ ] When backups fail, retention never deletes the last known-recoverable copy.

### 23.2. Logs and Observability

- [ ] Apps write structured logs to stdout/stderr or manage file logging under explicit policies.
- [ ] Compose `logging.driver`/`max-size`/`max-file` are tuned and verified via runtime inspect.
- [ ] Log rotation is never confused with long-term retention, DB WAL, or backup files.
- [ ] Central logs/metrics exist for investigations, not just interactive `logs -f`.
- [ ] Meaningful healthchecks, timeouts, and business-level probes are in place.
- [ ] I never equate `running` with `healthy`, or `healthy` with fresh backups.
- [ ] Alerts exist for down containers, restart loops, prolonged unhealthy states, and API/DB SLOs.
- [ ] Alerts exist for last backup success, off-host transfers, and restore rehearsal results.
- [ ] Every alert defines an owner, severity, runbook, response time, and resolution criteria.
- [ ] Restart policies are properly understood; never expect `unhealthy` to trigger auto-restart.

### 23.3. Capacity and Safe Cleanup

- [ ] I measure free disk **on the true Docker Engine host**, never mistaking the CLI laptop.
- [ ] I monitor both bytes and inodes, growth rates, volume usage, and WAL.
- [ ] I know the filesystems behind Docker Root Dir, volume mounts, backup staging, and off-host storage.
- [ ] I budget peak disk usage across dump creation, copying, and restores/migrations.
- [ ] Images/build cache are inventoried and pruned per policy, never unconditionally.
- [ ] I never directly delete files managed by Docker logging drivers.
- [ ] I never manually delete PostgreSQL WAL, raw PGDATA, or arbitrarily alter DB volume ownership.
- [ ] I understand `down` vs. `down --volumes`; delete disposable volumes only when authorized.
- [ ] I capture logs, inspects, checksums, and recovery evidence before cleanup.
- [ ] Capacity forecasts and alert thresholds provide enough lead time to expand storage.

### 23.4. Deployment and Recovery

- [ ] `docker compose config --quiet` passes with the exact `-f`, `-p`, `--env-file`, and context.
- [ ] Secrets, DB/image versions, networks/ports/volumes are verified before rollouts.
- [ ] Boot/host-reboot, DB readiness, API reconnect, and rollback plans exist.
- [ ] I never run `restart` expecting to apply new config/image/logging settings.
- [ ] Restores target a separate cluster/project/volume without overwriting production databases.
- [ ] Restore tests are isolated from production email/payments/webhooks/queues.
- [ ] I can explain the chosen recovery point and which data after it is lost.
- [ ] The team has rehearsed disk-full and stale-backup runbooks without destroying data.

## 24. Scoped Lab Cleanup While Preserving Investigation Evidence

### 24.1. Capture Evidence Before Stopping

From `compose-backup-ops-lab`:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml \
  ps -a

docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml \
  logs --timestamps --tail=50 db web

docker compose -p ops-restore-lab \
  --env-file env/lab.env -f compose.yaml \
  ps -a

docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

To document the restore, archive SQL test results, exit codes, and checksums/catalogs in a secure study location. Never store secret files in artifacts or upload dumps containing real data to public systems.

### 24.2. Stop Source and Restore Projects Without Auto-Deleting Named Volumes

Only after confirming both projects are **lab projects you own**:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml down

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml down
```

By default, `down` removes containers and networks while **preserving named volumes**. Dump files in `backups/` on your filesystem are also untouched by `down`.

If you want to purge disposable lab data afterward:

1. Verify each volume's project label and confirm it is not shared with another stack.
2. Confirm backup/restore evidence is no longer required by policy.
3. Run only approved scoped deletions with proper authorization.

Never include a bare `down --volumes` cleanup command in default cleanup instructions before verifying data ownership. That safety constraint is intentional in this lesson.

### 24.3. What the Lab Proved

| Evidence | Conclusion |
| --- | --- |
| `docker compose config` shows named volume, secret, health, logger | Deployment model includes four vital operational constructs |
| `up --wait` and `/healthz` pass | API can open TCP to DB at probe time |
| `pg_dump -Fc` creates archive and `pg_restore -l` reads it | Archive has valid format and readable catalog |
| Restore into `ops-restore-lab` succeeds | Real logical recovery into an isolated volume works |
| Restore contains only pre-backup rows | Demonstrates recovery point and absence of post-backup writes |
| `inspect HostConfig.LogConfig` shows `local` and options | Runtime enforces log rotation settings |
| `docker system df`/`df`/`du` show separate capacity layers | Distinguishes Docker-managed resources from host backup space |
| `down` preserves named volumes | Container cleanup does not mean wiping databases |

The lab **did not prove** full host recovery after disk/VM loss, off-host storage durability, real-workload RPO/RTO, or PITR capability. Those must be built and verified separately in appropriate environments.

## 25. Summary: Backups, Monitoring, Logs, and Capacity Form One Operational Loop

A single-host Compose deployment can only be considered operated under control when the team can answer four questions:

1. **If data is lost today, which backup do we restore from, to what point in time, and have we tested restoring it?**
2. **If a container stops serving or a backup fails, who finds out before users report errors?**
3. **If logs surge, do we have local caps and an archival store for history?**
4. **If disk/inodes keep climbing, how long do we have to expand or safely clean the right resource without losing data?**

**Remember:** Named volumes preserve state across container recreations, **not as backups**. `pg_dump` creates logical recovery points, yet requires **restore drills, off-host copies, RPO/RTO alignment, and secret controls**. `healthcheck` and `restart` assist observation and lifecycles, not replacing monitoring and alerting. `logging.driver: local` with `max-size`/`max-file` caps stdout/stderr logs—it does **not** rotate PostgreSQL WAL, app file logs, or dump archives. `docker system df`, `df -h`, `df -i`, and volume inspection pinpoint true disk consumers; **never use prune or `down --volumes` as a knee-jerk debugging reflex**. Because a single host is a single failure domain, real systems combine off-host backups, monitoring, log retention, capacity forecasts, and rehearsed runbooks so they can recover when machines or data fail.
