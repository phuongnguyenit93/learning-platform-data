# Service Ports, Data Paths, and Persistent Storage Configuration

> **Chapter: Installation and Tools — InfluxDB.** This lesson belongs to module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, for systems storing metrics, sensor measurements, and time-ordered events. Before bringing Telegraf, dashboards, InfluxQL/Flux/SQL queries, retention, or alerting into service, three foundational questions must be answered: **which port does the service listen on; where does data actually reside; and can it recover after a restart, container recreation, or disk failure?** The answers depend heavily on whether you run **InfluxDB 1.x OSS, 2.x OSS, or 3 Core**.

## 1. Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish **HTTP API ports**, **version-specific backup/RPC ports**, process **bind** addresses, and Docker host **publish** ports; avoid confusing Telegraf/Grafana ports with InfluxDB ports.
2. Identify storage paths for **metadata, TSM shards, and WAL** in InfluxDB 1.x and 2.x; distinguish them from **object store, catalog, WAL, Parquet, and node ID** in InfluxDB 3 Core.
3. Build minimal configurations for bare-metal/host services and Docker Compose, specifying which volumes must persist, which filesystem permissions are needed, and which config values must remain stable.
4. Verify **HTTP readiness, successful writes, accurate timestamp readbacks, and survival across restart/recreation** — without using container “Up” status alone as proof.
5. Explain the differences between **persistent volumes**, **backups**, **recovery**, **high availability**, and **retention**; select corresponding operational and monitoring procedures.
6. Configure Telegraf to point at the right InfluxDB service by version, permissions, and write path; recognize port, token, data path, schema, and retention errors.

## 2. End-to-End Deployment Model

Suppose a factory has MQTT sensors, applications, and multiple servers. Telegraf collects telemetry and writes it to InfluxDB. Dashboards read it to plot trends; alerting jobs query data or use an appropriate alerting engine.

```mermaid
flowchart LR
    S["Sensors / MQTT"] --> T["Telegraf / collector"]
    H["Host metrics / application"] --> T
    T -->|"HTTP write API"| I["InfluxDB server"]
    I -->|"Query API"| D["Dashboard / alerts"]
    I -->|"File / object store"| P[("Persistent storage")]
    P -->|"Separate backup/snapshot"| B[("Independent backup")]
```

The path involves **two types of connectivity** and **two types of storage**:

- **Network:** Telegraf and dashboards connect to the server's IP/DNS + port + HTTP/HTTPS protocol. A Docker container may listen on a different port internally than the one published on the host.
- **Storage:** the server writes to a directory or object store **outside the process/container lifecycle**; in Docker, mounting the right directory and maintaining write permissions determine whether data survives container replacement.

For example, Telegraf is configured with `http://localhost:8086` while running in a separate container. Here, `localhost` is the **Telegraf** container, not the InfluxDB container. When on the same Docker Compose network, use the **service name** such as `http://influxdb2:8086`. This is a classic networking error even when storage is completely correct.

## 3. Service Port and Storage Matrix by Version

| Product Family | Default HTTP API | API Characteristics | Primary Persistent Storage | Tools / Administration |
|---|---|---|---|---|
| **InfluxDB 1.x OSS** | **8086/TCP** | `/write`, `/query`, InfluxQL | `meta`, `data` (TSM), `wal` directories | `influxd`, `influx`, `influxdb.conf`; backup/RPC typically on 8088/TCP |
| **InfluxDB 2.x OSS** | **8086/TCP** | `/api/v2/write`, `/api/v2/query`, Flux; compatible InfluxQL via mapping | TSM/WAL engine + Bolt metadata + SQLite metadata under data root | `influxd`, `influx`, UI/CLI/API managing orgs, buckets, and tokens |
| **InfluxDB 3 Core** | **8181/TCP** | Native `/api/v3/write_lp`, `/api/v3/query_sql`; accepts some v1/v2 write/query APIs; **no Flux** | `file` object store at `--data-dir`, or S3/GCS/Azure; includes catalog/WAL/Parquet | `influxdb3` CLI, v3 API, Core tokens and databases |

**Do not infer a fixed port or path from the name “InfluxDB” alone.** Cloud/Enterprise, reverse proxies, Kubernetes Services, Docker host mappings, and newer versions can alter externally visible endpoints. This lesson describes **InfluxDB OSS 1.x, OSS 2.x, and 3 Core**, and does not represent every cloud product bearing “InfluxDB 3.”

### 3.1. Secondary Ports in 1.x

InfluxDB 1.x OSS also uses port **8088/TCP** for backup/restore RPC (defaulting to `127.0.0.1:8088`). This port is **separate** from HTTP `8086`, is not a normal query endpoint, and should not be exposed to the Internet.

Several optional ingestion protocols such as Graphite (typically 2003), OpenTSDB (4242), UDP listener (8089), and Collectd (25826) are **disabled by default**. Enable them only when required by the workload and corresponding config, while restricting allowed source addresses.

**Grafana's default 3000/TCP is Grafana's port, not InfluxDB's.** Telegraf can listen for MQTT, StatsD, or Prometheus on plugin-specific ports; those ports do not change the InfluxDB server's HTTP API.

## 4. Bind, Host Port, Container Port, and Firewall

Consider this Docker configuration:

```yaml
services:
  influxdb2:
    image: influxdb:2
    ports:
      - "127.0.0.1:8086:8086"
```

The string `127.0.0.1:8086:8086` has three parts: **host address**, **host port**, **container port**. Only the host machine can connect via `localhost:8086` with this mapping; within the same Compose network, a Telegraf container uses `http://influxdb2:8086` without needing the host mapping.

Change the host port to avoid conflicts when testing 1.x and 2.x side by side:

```yaml
ports:
  - "127.0.0.1:18086:8086"
```

Commands running on the host then call `http://127.0.0.1:18086`, while containers on the same network still call `http://influxdb2:8086`. The configuration above **does not change the port InfluxDB listens on inside the container**.

### 4.1. Distinguishing Listen/Bind from Publish

- **Bind/listen** is the address where the process opens a socket within its own environment. Binding `127.0.0.1` inside a container accepts connections only from that container, which can break Docker host port forwarding. In Docker, the process typically needs to listen on `0.0.0.0` inside the container.
- **Publish** is Docker forwarding a port from the host to the container. Restrict publishing to `127.0.0.1` on the host during local development.
- **Firewall/reverse proxy/TLS** controls who can connect when access from other hosts is required; it does not replace tokens or authentication. With TLS at a proxy, Telegraf connects via `https://...` on the proxy port, while the server can continue listening on HTTP internally.

**InfluxDB 3 Core note:** by default the server listens on `0.0.0.0:8181`. Before the first admin token is created, the operator token creation endpoint may accept unauthenticated requests. When running directly on a host, use `--http-bind 127.0.0.1:8181`; when running in Docker, keep the container bind as needed and publish host `127.0.0.1:8181:8181`. Issue the operator token before considering external network exposure.

## 5. InfluxDB 1.x: Data Paths and Service Configuration

### 5.1. Three Directories You Cannot Omit

In a typical Linux package installation:

```text
/var/lib/influxdb/
├── meta/       # meta.db: databases, retention policies, users, shards...
├── data/       # TSM files organized by database/retention policy/shard
└── wal/        # write-ahead log for records not yet flushed
```

These paths are **common defaults on Linux**, not a guarantee that every Docker/macOS/Windows installation uses the exact same locations. Verify the configuration actually loaded.

| File/Directory | Contents | Consequence if Lost |
|---|---|---|
| `meta` | Metadata for databases, retention policies, users, shards, CQs | The server may lose the structural metadata needed to open existing data. |
| `data` | TSM shard files and associated indexes | Loss of historical data already flushed to disk. |
| `wal` | Write-ahead log for recovering recent writes not yet in TSM | Potential loss of recently acknowledged points not yet flushed. |

Therefore, **mounting only `data/` while omitting `wal/` and `meta/` is wrong**. In Docker, mount the **entire `/var/lib/influxdb`** so all three persist together.

### 5.2. Configuring `influxdb.conf` on a Linux Host

A v1 config excerpt illustrating the three paths and port:

```toml
# InfluxDB 1.x OSS, influxdb.conf file.
# Directories must be writable by the account running influxd.
[meta]
  dir = "/srv/influxdb1/meta"

[data]
  dir = "/srv/influxdb1/data"
  wal-dir = "/srv/influxdb1/wal"

[http]
  enabled = true
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
```

- `bind-address="127.0.0.1:8086"` suits local practice; Telegraf on another host **cannot** connect directly. Internal network deployments need an appropriate bind, firewall, and TLS.
- `auth-enabled=true` protects the HTTP API in this example; provision admin/user accounts properly during setup so you do not lock yourself out.
- Paths like `/srv/influxdb1/*` are **deliberate choices**, not automatically created or granted permissions by the snippet above. Ensure the real directories and ownership exist before starting.
- Do not use v1 statements like `CREATE RETENTION POLICY` to manage InfluxDB 2.x or 3 Core storage.

**v1 verification workflow:** check which config file the `influxd` process is using, inspect `meta.dir`, `data.dir`, `data.wal-dir`, and `http` bind; verify host disk free space and write permissions; then test ping and a write/query cycle.

### 5.3. Port 8088 Does Not Replace Backups

V1 supports `influxd backup` and `influxd restore` according to the v1 backup format/version. Illustrative example:

```bash
# InfluxDB 1.x: run on a host with influxd tools and proper permissions.
# /backup/influxdb1 sits on a separate backup storage target.
influxd backup -portable /backup/influxdb1
```

The default backup RPC port **8088** may be used by the utility; do not expose it to the Internet. Never run `cp -r` on an arbitrary `data/` directory while the service is actively writing and treat it as a consistent backup. Follow documented backup/restore procedures for the exact v1 version and rehearse recovery.

## 6. InfluxDB 2.x OSS: Engine, Bolt, SQLite, and Docker Volumes

### 6.1. Layout Based on the Docker Hub v2 Image

Following the **InfluxDB OSS 2.x Docker Hub** layout:

```text
/var/lib/influxdb2/
├── engine/
│   ├── data/             # TSM shards
│   └── wal/              # Write-ahead log
├── influxd.bolt          # Metadata (organizations, buckets, tokens, ...)
└── influxd.sqlite        # Additional metadata, e.g., notebooks/annotations

/etc/influxdb2/
├── configs               # CLI configuration, depending on setup method
└── influx-configs        # CLI config file in certain setup modes
```

**Two distinct roles:** `/var/lib/influxdb2` stores **server data and metadata**; `/etc/influxdb2` stores **CLI/initialization config for the image**. Mount both per Docker Hub guidelines so recreating the container preserves both data and tooling config.

Docker Hub paths differ from some host package installs and Quay.io images. Do not hardcode paths merely from prior 1.x experience. Key v2 server config options include:

| Component | v2 Flag / Env Var | Docker Hub Example |
|---|---|---|
| Engine storage | `--engine-path` / `INFLUXD_ENGINE_PATH` | `/var/lib/influxdb2/engine` |
| Bolt metadata | `--bolt-path` / `INFLUXD_BOLT_PATH` | `/var/lib/influxdb2/influxd.bolt` |
| SQLite metadata | `--sqlite-path` / `INFLUXD_SQLITE_PATH` | `/var/lib/influxdb2/influxd.sqlite` |
| HTTP bind | `--http-bind-address` / `INFLUXD_HTTP_BIND_ADDRESS` | `:8086` |

Do not mount only `engine/data` while dropping `engine/wal`, `influxd.bolt`, or `influxd.sqlite`. A common failure mode is the service prompting for **onboarding again** after container replacement because old metadata/buckets/tokens were not on a mounted volume.

### 6.2. Minimal Docker Compose for 2.x OSS

This example is solely for **InfluxDB 2.x OSS**, with no implicit bucket/org creation. On a local host, open `http://127.0.0.1:8086` in a browser to complete initial onboarding.

```yaml
# compose.yaml — run this v2 example independently; do not run v1 on the same host port simultaneously.
services:
  influxdb2:
    image: influxdb:2
    ports:
      - "127.0.0.1:8086:8086"
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2

volumes:
  influxdb2-data:
  influxdb2-config:
```

For exact production reproducibility, replace `influxdb:2` with a **tested specific patch tag**; avoid ambiguous `influxdb:latest` since the default branch on the registry can shift. `influxdb:2` here only identifies the major version branch.

Key points to remember:

- `docker compose up -d` starts the service and creates named volumes if absent.
- `docker compose stop`, `start`, and normal `down` **preserve** named volumes; recreating the container with the **same volume names** reattaches existing data.
- `docker compose down -v` **deletes** Compose-managed volumes in the project; use only when intentionally discarding test data. Even if a volume remains, changing the project name or volume name causes a new container to attach a **different** volume and look like data loss.
- Volumes are not backups. Copy backups to independent storage and verify restores.
- Secrets such as operator tokens must not be hardcoded in `compose.yaml`. For automated onboarding, use Compose secrets or env-file/secret stores per v2 documentation.

### 6.3. Retention and Backup Configuration Belong to v2, Not v1

InfluxDB 2.x stores metrics in **buckets** bound to an organization; each bucket has its own retention. The command below is illustrative **once the `influx` CLI has an appropriate token/permissions**:

```bash
# InfluxDB 2.x OSS: create a bucket with 7-day retention (168 hours).
influx bucket create \
  --org factory-org \
  --name sensors_raw \
  --retention 168h
```

Bucket `sensors_raw` in v2 is not a `/var/lib/influxdb2/sensors_raw` folder you can copy individually; internal storage is managed by the engine. Never move or delete shards directly to enforce retention—use administrative APIs/CLI.

V2 provides `influx backup` and `influx restore`. Back up server metadata and engine files using the proper tool; valid permissions and consistent snapshots are required. When restoring to a new instance, verify orgs, buckets, tokens, queries, and historical samples afterward rather than stopping at “the command exited with 0.”

## 7. InfluxDB 3 Core: Object Store and Node-ID-Scoped Paths

### 7.1. From TSM to Parquet/Object Store

InfluxDB 3 Core uses an **IOx/Parquet** architecture with catalog, WAL, and object-based storage. The storage target is selected with `--object-store`:

| Value | Storage Target | Persistence Capability |
|---|---|---|
| `file` | Local filesystem at `--data-dir` | **Can be persistent** if the directory resides on a properly mounted and backed-up disk/volume. |
| `s3` | AWS S3 / S3-compatible object store | Persistent per storage policy and SLA; requires bucket, credentials, and network access. |
| `google` | Google Cloud Storage | Requires bucket and appropriate service permissions. |
| `azure` | Azure Blob Storage | Requires account/container and credentials. |
| `memory` / `memory-throttled` | Stores objects in RAM | **Not suitable for preserving data after process exit**; use only for controlled experiments/benchmarks. |

**“Object store” does not necessarily mean cloud:** `--object-store file` stores objects on the local filesystem. In Core, metadata and WAL are stored **inside the object store itself**. Therefore, **backing up only the Parquet `dbs/` folder is incomplete**.

### 7.2. Running Directly with Explicit Paths

An InfluxDB 3 Core example running on Linux/macOS with the binary installed:

```bash
# Prepare a directory writable by the process user.
mkdir -p "$HOME/.influxdb3/data"

# InfluxDB 3 Core: bind HTTP to loopback only until an admin token is created.
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir "$HOME/.influxdb3/data" \
  --http-bind 127.0.0.1:8181
```

**Meaning of each option:**

- `--node-id node0` identifies the node within the object store; it is **part of the actual storage path**. Reuse the exact same node ID when restarting with existing data; when multiple nodes share an object store, each must have a unique ID per product architecture.
- `--object-store file` uses the filesystem, avoiding `memory` if persistence across restarts is needed.
- `--data-dir` specifies the **root directory**; the server writes under `<node-id>/`. Changing the node ID across runs makes the server look like a brand-new node, hiding old data.
- `--http-bind` restricts the HTTP bind address; InfluxDB 3 Core defaults to `0.0.0.0:8181` if omitted.

Do not rely on parameterless quick-start in production because default node IDs and directories may be auto-generated from the hostname. Especially in containers, hostnames/container IDs can change across recreations. Always configure a **fixed node ID**.

### 7.3. Actual Core Directory Layout

With `--data-dir /var/lib/influxdb3/data` and `--node-id node0`, the filesystem object store looks similar to:

```text
/var/lib/influxdb3/data/
└── node0/
    ├── _catalog_checkpoint    # catalog checkpoint
    ├── catalog/               # catalog log
    ├── wal/                   # write-ahead log
    ├── snapshots/             # snapshots of persisted files
    ├── dbs/
    │   └── <database>/
    │       └── <table>/
    │           └── <date>/    # Parquet files by table and time
    └── table-snapshots/       # can be regenerated on restart
```

This layout is for **identifying storage and backup components**, not a public API for manual file editing. Some files/folders may not appear until writes begin or may vary slightly by version.

InfluxDB 3 Core also supports `--plugin-dir` for processing-engine plugins/scripts. When using Docker and plugins, **mount a separate plugin directory** so code/config is not lost on container replacement. Plugin code is deployment configuration, not a replacement for catalog/WAL/Parquet.

### 7.4. Docker Compose with Persistent Mounts for Core

**POSIX Bash/Linux** example; on Windows with Docker Desktop, use a bind-mount host folder shared with Docker and verify container ACLs/permissions. First, create and grant write ownership matching the UID/GID used by the Core image (currently `1500:1500` in official docs):

```bash
mkdir -p ./persist/influxdb3/data ./persist/influxdb3/plugins

# Run when directories are owned by another user/root and Core cannot write.
# Use a temporary container to chown only the mounted area, avoiding host-wide permission changes.
docker run --rm --user root \
  --volume "$PWD/persist/influxdb3:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
```

Compose file (**for Core**, not v2):

```yaml
services:
  influxdb3-core:
    image: influxdb:3-core
    ports:
      - "127.0.0.1:8181:8181"
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - type: bind
        source: ./persist/influxdb3/data
        target: /var/lib/influxdb3/data
      - type: bind
        source: ./persist/influxdb3/plugins
        target: /var/lib/influxdb3/plugins
```

After saving Compose, run `docker compose up -d`. For production, **pin a specific patch release tag** (e.g., a team-verified release tag) and manage upgrades on a schedule; the `3-core` tag floats to the newest release and can change behavior on subsequent pulls.

**Checks before starting:**

1. Host directory `./persist/influxdb3/data` is a **real folder on persistent storage**, not on a `tmpfs` or auto-cleaned directory.
2. The container UID/GID can **write** to both `data` and `plugins`.
3. `node0` is **fixed**. Do not change it to `node-$(hostname)` during recreation if keeping existing data.
4. Only **one compatible Core process** accesses the same node prefix/data; never run two containers concurrently writing to the same directory to “achieve HA.”
5. Keep the host port on loopback until the operator token is created and security is verified.

### 7.5. Initializing the Initial Admin Token

With the Compose container running, in another terminal:

```bash
# Run on the host inside the directory containing compose.yaml.
# Create the first operator token; store the token in a secret store.
docker compose exec influxdb3-core influxdb3 create token --admin
```

The token is printed only at creation and must be stored securely. Core enforces authentication for the HTTP API/CLI by default. You can then create a database using the CLI and corresponding admin token:

```bash
# Example running on host with influxdb3 CLI and INFLUXDB3_AUTH_TOKEN set in shell.
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token "${INFLUXDB3_AUTH_TOKEN}" \
  sensors
```

If the CLI is only inside the container, use `docker compose exec` and pass the token securely according to your tooling. **Do not embed the admin token in the Compose file or repository.** For automated deployments, Core documentation supports generating an **offline admin token file** before startup; this closes the initial unauthenticated window.

## 8. V1, V2, and V3 Cannot Share Raw Data Directories

This is a dangerous upgrade trap: all three are called InfluxDB, but their **storage formats and metadata differ**:

```text
InfluxDB 1.x: meta/ + data(TSM)/ + wal/
          |
          | Documented migration/export/import
          v
InfluxDB 2.x: engine(TSM,WAL)/ + influxd.bolt + influxd.sqlite
          |
          | Migration/export/import or data pipeline via API
          v
InfluxDB 3 Core: object store + catalog + WAL + Parquet + node-id
```

**Never** bind-mount v1's `/var/lib/influxdb` into v2's `/var/lib/influxdb2` expecting the server to read the schema. Also **never** point InfluxDB 3 Core's `--data-dir` at a legacy TSM engine folder. Core's v1/v2-compatible write APIs describe only part of the **ingestion protocol**, not shared on-disk file compatibility.

If migrating:

1. Take a full backup and test restoring the source system before making changes.
2. Standardize mapping from **database/RP** (v1) → **organization/bucket** (v2) → **database** (3 Core).
3. Determine the target query language: InfluxQL, Flux, or SQL. Core **does not support Flux**; dashboards must be converted.
4. Use supported migration/export/import tools or a write pipeline targeting the new system with accurate timestamps/precision.
5. Validate every measurement/table, tags, fields, ingestion latency, point counts, and samples across time ranges.
6. Switch primary queries/Telegraf/alerts to the new target only after storage and readback are confirmed.

## 9. Distinguishing Four Commonly Confused Operational Concepts

| Concept | Function | Does Not Guarantee |
|---|---|---|
| **Persistent storage** (volume/disk/object store) | Data survives process/container restarts or recreation when configured properly. | Recovery from accidental deletion, ransomware, volume corruption, or logic errors. |
| **Backup** | Independent point-in-time copy created via a consistent procedure. | Zero loss of data newer than the backup (RPO = 0); instant service availability. |
| **High availability (HA)** | Reduces downtime when a component fails within a supported architecture. | A substitute for backups or protection against logical data deletion. |
| **Retention** | Deletes/expires aged data per policy to manage capacity. | Recovery of expired data; retention is not a backup. |

A volume carrying data across restarts is **persistence**. A snapshot/backup file stored on the very same disk can be lost along with that disk; backups belong in a **separate failure domain**. HA cannot be achieved by letting two containers write to the same directory.

### 9.1. RPO and RTO in Time-Series Systems

- **RPO (Recovery Point Objective):** how much time-window of data loss is acceptable? For example, a 15-minute RPO requires backups/replication and durability meeting that target.
- **RTO (Recovery Time Objective):** how long can the system be unavailable? This depends on provisioning the server, restoring data, restoring auth, and bringing dashboards back.
- A metrics platform might tolerate minute/hour RPOs, whereas control-plane sensor telemetry or business events have stricter needs. Distinguish data that can be **replayed from collectors/queues** from unrecoverable data.

### 9.2. Backups by Generation

**InfluxDB 1.x:** use the matching 1.x `influxd backup`/`restore` utility, covering metadata and databases; verify the backup RPC port and permissions.

**InfluxDB 2.x:** use `influx backup`/`influx restore` per v2 documentation, backing up both data and required metadata; pay attention to tokens/permissions, since bucket/org metadata is not derived from folder names.

**InfluxDB 3 Core:** per current documentation, **there is no equivalent built-in backup/restore command**. You must copy the object store consistently: snapshots, `dbs`, WAL, catalog, and checkpoints in the **recommended order**, ideally during downtime/low load or via a suitable storage snapshot. On restore, follow the reverse order, preserve the exact `node-id`, and check read/write permissions; data newer than the snapshot may not be in the recovery point. Do not copy only `dbs/` while omitting catalog/WAL. Core's `table-snapshots/` folder can be regenerated on restart and documentation does not require backing it up.

Regardless of automation, perform **restore drills** in a separate environment and verify actual values; the mere existence of a backup file does not prove usability.

## 10. Practical Verification: An Open Port Is Not Enough, Write and Read Back

The tests below use assumed targets:

- InfluxDB 1.x: `http://127.0.0.1:8086`, database `observability`.
- InfluxDB 2.x OSS: `http://127.0.0.1:8086`, org `factory-org`, bucket `sensors`, issued token.
- InfluxDB 3 Core: `http://127.0.0.1:8181`, database `sensors`, Core token.

**These are three independent environments; do not run v1 and v2 concurrently on host port 8086.** `curl` commands use Bash/Linux/macOS syntax; on PowerShell, use `curl.exe` instead of the `curl` alias and adapt line continuations and environment variables.

### 10.1. Health/Version Check by Version

```bash
# InfluxDB 1.x: HTTP API on 8086.
curl -i "http://127.0.0.1:8086/ping"

# InfluxDB 2.x OSS: health endpoint on 8086.
curl -i "http://127.0.0.1:8086/health"

# InfluxDB 3 Core: /ping requires token by default, use GET.
curl -i -X GET "http://127.0.0.1:8181/ping" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}"
```

**Understanding the output:**

- `Connection refused`/timeout: wrong bind, wrong publish, firewall, stopped container, or wrong host DNS.
- `401/403`: network connectivity works, but **credentials/permissions** are invalid; do not try to fix by opening more ports.
- HTTP returning “healthy” does not prove the engine can write to disk/object store or that data survives restarts.
- For **InfluxDB 3 Core**, `/ping` uses **GET** and includes version info in the response; do not use `HEAD /ping` and conclude the server is broken because Core may return `404` for HEAD.

### 10.2. Writing a Point with a Fixed Timestamp

Example data is sensor `sensor_id=s01` measuring 28.4°C at `2026-12-01T10:00:00Z`, Unix epoch **1796119200 seconds**.

**V1 OSS** (database must exist beforehand, auth configured per system):

```bash
curl -i -X POST \
  "http://127.0.0.1:8086/write?db=observability&precision=s" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

**V2 OSS** (bucket/org and token ready):

```bash
curl -i -X POST \
  "http://127.0.0.1:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUXDB2_TOKEN}" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

**V3 Core** (Core database/token ready):

```bash
curl -i -X POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --data-binary 'sensor_temp,site=hcm,sensor_id=s01 value_c=28.4 1796119200'
```

In v1/v2, seconds precision is `precision=s`; native v3 Core uses `precision=second`. Choosing the wrong precision can place data near 1970 or trigger timestamp errors. Never infer “HTTP 204 write success” means points are visible in the current dashboard window.

### 10.3. Reading the Point Back in the Exact Time Range

**InfluxQL v1** (on database `observability`):

```sql
SELECT "value_c" FROM "sensor_temp"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:01:00Z'
  AND "sensor_id" = 's01'
```

**Flux v2** (on bucket `sensors`):

```flux
from(bucket: "sensors")
  |> range(start: 2026-12-01T09:59:00Z, stop: 2026-12-01T10:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "sensor_temp" and
    r._field == "value_c" and
    r.sensor_id == "s01"
  )
```

**SQL v3 Core**:

```sql
SELECT time, site, sensor_id, value_c
FROM sensor_temp
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:01:00Z'
  AND sensor_id = 's01'
ORDER BY time
```

Run the query via the matching generation's API/CLI. **Do not** send Flux to InfluxDB 3 Core. At minimum, results should show `28.4` at `2026-12-01T10:00:00Z` in the designated database/bucket. Because the point uses a fixed historical date, querying `now() - 15m` on another day **will not find** it; overly short retention can also evict the point. In production tests, pick a current timestamp or a historical window within retention, and never conclude a write failed when only the query window was wrong.

### 10.4. Verifying Persistence Across Restart and Recreation

1. Write a test point with a **re-queryable** timestamp/tag and record the query output.
2. Inspect volumes/bind mounts and node ID: run `docker compose config` alongside `docker inspect` to confirm host/container paths and write permissions.
3. **Restart the service** per system procedure; re-run the same query with the fixed time window. PASS if the point persists and metadata (bucket/database, permissions) remains intact.
4. **Recreate the container** using the exact same volumes and config (without deleting volumes); re-run the query and check dashboards/Telegraf.
5. Perform a **restore from backup** in a separate environment and run the same query. Only this proves backups work if primary storage fails.

If testing with data older than the configured retention, data may disappear even when volumes work properly. Pick a timestamp inside retention, or use a test database/bucket with a suitable policy.

## 11. Connecting Telegraf with the Right Port and Version

Telegraf chooses its HTTP URL **based on where Telegraf runs**, not where a user's browser runs. For a standalone agent on a Docker network:

| Where Does Telegraf Run? | Target InfluxDB | Typical URL |
|---|---|---|
| Directly on the same host | 2.x, host-published 8086 | `http://127.0.0.1:8086` |
| Inside the same Compose network | `influxdb2` service | `http://influxdb2:8086` |
| Directly on the same host | 3 Core, host-published 8181 | `http://127.0.0.1:8181` |
| Inside the same Compose network | `influxdb3-core` service | `http://influxdb3-core:8181` |
| Another host via proxy/TLS | any | `https://influx.example.internal` (actual proxy port, auth, and DNS) |

### 11.1. InfluxDB 2.x OSS with Telegraf

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "${INFLUXDB2_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

If running Telegraf **on the host** instead of in a container on the same network, change `urls` to the host-published URL. `token` needs write permission to the bucket, not necessarily full admin rights. `inputs.cpu` emits CPU metrics; to store MQTT sensors, replace/add `mqtt_consumer` and an appropriate timestamp/schema parser.

### 11.2. InfluxDB 3 Core with Telegraf Native v3

```toml
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3-core:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "sensors"
```

`outputs.influxdb_v3` is supported in recent Telegraf releases (1.38+). Core also exposes v1/v2-compatible write endpoints, though that **does not** make v2 organizations/buckets or Flux queries the native admin resources or query language of Core. For older agents, pick a compatible output plugin/API per official docs and test write/readback.

### 11.3. Detecting Network Errors vs. Storage Errors

- Telegraf logs `connect: connection refused`: inspect DNS/port/publish/bind and container network.
- Telegraf logs `401/403`: inspect token and permission scope.
- Telegraf logs `400`: inspect line protocol, database/bucket, timestamp precision, field types, and batching behavior.
- HTTP write succeeds but query is empty: check **write target, time range, retention, query language, and read token** before concluding data was lost.
- Data existed before restart but vanished after recreation: compare **volume mounts, host paths, Compose project name, `--node-id`, server version, and filesystem ownership**.

## 12. Common Operational Errors and Remediation

| Symptom | Likely Cause to Check | Verification Action |
|---|---|---|
| After container replacement, v2 UI asks for setup again | Different named volume, missing `/var/lib/influxdb2`, or Bolt/SQLite metadata not preserved | Compare old/new volume mounts; inspect data root and backups. |
| InfluxDB 1.x has TSM files on disk but no databases | Missing `meta` directory or mismatched metadata | Restore metadata+data+WAL per v1 procedure; never manually create DBs and drop TSM files in. |
| Core runs but “does not see” old DB | `--data-dir` changed or `--node-id` changed | Check `<node_id>/` prefix in object store; restore original ID and permissions. |
| Core `Permission denied` error | Host bind mount blocks container UID/GID writes | Fix ownership/ACLs on the exact mount folder; do not relax permissions host-wide. |
| Core uses `--object-store memory` | Data lives only in RAM, wiped on process exit | Switch to `file` or a persistent object store. |
| Container Up, Telegraf times out | Wrong bind/publish/firewall or `localhost` inside container | Verify host vs. container DNS and ports. |
| Out of disk space | WAL, TSM/Parquet, compaction, snapshots, local backups filling disk | Monitor capacity/inodes, retention, compaction schedule, and remote backups. |
| Write succeeds but dashboard shows nothing | Wrong timestamp unit, query outside retention, wrong database/bucket | Query with a fixed time range and verify schema/precision. |
| Core `/ping` HEAD returns 404 | Core endpoint expects GET/POST, not HEAD | Test `GET /ping` with auth. |
| After Core restore only older data remains | Snapshot/WAL/catalog backup inconsistent or different effective RPO | Check restore logs, backup ordering, and restore to a consistent snapshot. |

### 12.1. Essential Monitoring

Configure alerts at minimum on:

- **Storage:** disk bytes/free, inodes, read/write latency, filesystem or object-store errors; abnormal growth from retries or retention issues.
- **WAL/engine:** flush/compaction latency, write errors, backlog and retry counts, ingest rate.
- **Network:** HTTP latency, 4xx/5xx error rate, timeouts, TLS/token expiration, service health state.
- **Data freshness:** age of newest sample per sensor/host/service, lag between event time and ingestion time.
- **Backup:** timestamp of last valid backup, backup size, scheduled restore test results, actual RPO.
- **Queries:** slow or failing queries, empty panels, alerts not updating after restarts.

Across releases, internal metrics and monitoring endpoints may change. Consult the product-specific docs; never assume identical monitoring endpoints across v1, v2, Core, and Cloud.

## 13. Practice Exercises with Solutions

### Exercise 1 — Port Mapping

A v2 Compose file has:

```yaml
services:
  influxdb2:
    ports:
      - "127.0.0.1:18086:8086"
```

**Question:** Which URL does Telegraf running on the **host** use? Which URL does Telegraf running **inside the Compose network** use? Does InfluxDB's port inside the container change to 18086?

**Solution:** on the host, `http://127.0.0.1:18086`; inside the Compose network, `http://influxdb2:8086`; the server/container port **remains 8086**, as host port is only a mapping. If containerized Telegraf uses `localhost:18086`, it calls itself and fails.

### Exercise 2 — Choosing Volumes for v2

A team mounts only:

```yaml
volumes:
  - ./storage:/var/lib/influxdb2/engine/data
```

**Question:** Is persistent storage adequately protected?

**Solution:** **Insufficient**. Bolt/SQLite metadata and the engine WAL lie outside this mount. Mount the **entire `/var/lib/influxdb2`** (and CLI config at `/etc/influxdb2` when using the Docker Hub image) to preserve consistency across container recreation. Even with full mounts, independent backups are still required.

### Exercise 3 — Core “Losing Data” After Changing Node ID

Initially InfluxDB 3 Core ran:

```bash
influxdb3 serve --node-id node0 --object-store file --data-dir /srv/influx3
```

After a restart it was changed to `--node-id node1` and the server no longer saw the old databases.

**Solution:** old data lives under `/srv/influx3/node0/`, whereas the new server reads `node1/`. Inspect files/paths read-only, then restart with the **matching node ID** and original volume; do not manually move scattered catalog/WAL files. Creating a new instance requires an explicit migration/restore plan.

### Exercise 4 — How Does a Volume Differ from a Backup?

A team stores Core on a bind mount `/data/influx3`, and nightly runs `cp` on only the Parquet `dbs/` directory into another folder **on the same disk**.

**Solution:** the bind mount provides persistence across restarts, yet the copy can be lost with the same disk; moreover, copying only `dbs/` omits **catalog/WAL/snapshots/checkpoint** and can be inconsistent. Follow Core backup docs with the exact object ordering, store backups in a separate failure domain, and periodically test restores on a separate node.

### Exercise 5 — Testing the Right Window

A team writes a point with epoch seconds `1796119200` to Core using `precision=second`, receiving HTTP success. A dashboard queries `now() - 15 minutes` on another day and shows empty. Is the volume broken?

**Solution:** **Cannot conclude that.** `1796119200` is **2026-12-01T10:00:00Z**. Query a window containing that timestamp and check retention/database; only then test restart/recreation. This illustrates why timestamp, schema, and HTTP write success must be separated from persistence.

### Exercise 6 — Designing a Sensor System to Survive Outages

Requirements: 500 sensors reporting every 10 seconds; the system must survive container restarts, 30-minute network outages, and a one-day host downtime, while keeping 30 days queryable.

**Suggested solution:**

1. Choose InfluxDB 2.x OSS or 3 Core per operational workflow; place persistent host binds/volumes or object storage, set raw retention to at least 30 days, and plan backfill capacity.
2. Configure Telegraf/gateways with adequate buffering and retries; preserve **measurement timestamps** when replaying after outages, and monitor queues and write permissions.
3. Schedule backups matching desired RPO/RTO; do not rely solely on a single host disk.
4. Configure **no-data/freshness** alerts separately from threshold temperature alerts.
5. Drill restarts, recreations, restores, and network drops; verify late-arriving data and ensure dashboards do not fabricate synthetic zero values.

## 14. Operational Handover Checklist

- [ ] Recorded **exact product and version** (InfluxDB 1.x, 2.x OSS, or 3 Core); image tags pinned for stable environments.
- [ ] Verified HTTP API port, bind address, host mapping, service DNS, firewall, and TLS.
- [ ] Published only necessary ports; specifically protected the initial 3 Core operator token setup window.
- [ ] Verified **actual storage paths**: 1.x `meta/data/wal`; 2.x `engine/Bolt/SQLite`; 3 Core `object store + node-id`.
- [ ] Mounted the right data areas before production writes; confirmed container user write permissions.
- [ ] Kept Core `--node-id`, `--data-dir`, and Compose project/volume names fixed.
- [ ] Avoided `memory` object store in Core when persistence across restarts is needed.
- [ ] Wrote/read back a point with an explicit timestamp, querying the right database and language.
- [ ] Tested both restart **and recreation** of containers without deleting volumes; tested restore from an independent backup.
- [ ] Granted least-privilege Telegraf permissions and verified URLs based on where the agent runs.
- [ ] Monitored storage capacity, write/flush/compaction errors, data freshness, queries, and backups.
- [ ] Verified retention and late-data replay before enabling alerts/rollups.

## 15. Key Takeaways

Port **8086** typically belongs to InfluxDB **1.x/2.x OSS**, while **8181** is the default HTTP port of **InfluxDB 3 Core**. Yet port numbers only establish connectivity; **data durability depends on where the server actually stores metadata, WAL, and engine files/objects**. For v1, safeguard `meta/data/wal`; for v2, `engine + influxd.bolt + influxd.sqlite`; for Core, durable object storage, stable node-ID prefix, and consistent catalog/WAL/Parquet.

**A deployment is ready only after passing all three test layers:** **reachable over the network**, **accepting writes and returning accurate queries**, and **recoverable after failures**. Persistent volumes carry data across restarts, while backups and restore drills prove recoverability when storage fails.

## Official InfluxData Documentation

1. InfluxDB 1.x — *Ports*, HTTP 8086 and backup RPC 8088: https://docs.influxdata.com/influxdb/v1/administration/ports/
2. InfluxDB 1.x — *Configuration*, `meta.dir`, `data.dir`, `wal-dir`: https://docs.influxdata.com/influxdb/v1/administration/config/
3. InfluxDB 1.x — *Backup and restore*: https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/
4. InfluxDB 2.x OSS — *File system layout*, Engine/Bolt/SQLite: https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/
5. InfluxDB 2.x OSS — *Configure InfluxDB*, bind/engine/metadata paths: https://docs.influxdata.com/influxdb/v2/reference/config-options/
6. InfluxDB 2.x OSS — *Install using Docker Compose*: https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/
7. InfluxDB 2.x OSS — *Backup and restore*: https://docs.influxdata.com/influxdb/v2/admin/backup-restore/
8. InfluxDB 3 Core — *Set up*, node-id, file/object store, Docker paths, port, and token bootstrap: https://docs.influxdata.com/influxdb3/core/get-started/setup/
9. InfluxDB 3 Core — *Configuration options*, `--data-dir`, `--node-id`, `--http-bind`: https://docs.influxdata.com/influxdb3/core/reference/config-options/
10. InfluxDB 3 Core — *Admin tokens*: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/
11. InfluxDB 3 Core — *Server information*, `/ping`, `/health`: https://docs.influxdata.com/influxdb3/core/api/server-information/
12. InfluxDB 3 Core — *Back up and restore*, object store layout and copy order: https://docs.influxdata.com/influxdb3/core/admin/backup-restore/
13. InfluxDB 3 Core — *Install and Docker tags*: https://docs.influxdata.com/influxdb3/core/install/
14. InfluxDB 3 Core — *Telegraf*, v1/v2 compatibility and v3 native: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
