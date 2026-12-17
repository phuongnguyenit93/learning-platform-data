# Operating a Single Node via OS Service or Container

> **Chapter:** Deployment and Scaling  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — understand how to organize and query time-series data in InfluxDB for metrics, sensors, and events; distinguish tags, fields, timestamps, InfluxDB generations, and appropriate query languages; practice collection with Telegraf, data retention, alerting, and operational optimization.

## 1. Objectives and Scope

A single-node deployment runs one InfluxDB process on one server or one container. That machine is responsible for handling requests, authentication, metadata management, WAL/buffer writes, data storage, and query serving. Systemd services and containers are merely two ways to package, start, and manage the same process; they do not automatically create data replicas or failover capabilities.

This topic focuses on deploying and operating a single node of InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core, or InfluxDB 3 Enterprise. Different generations have different storage engines, config paths, ports, and administrative tools. Do not use a single unit file, volume layout, or startup command across all versions.

After this lesson, operators will be able to:

- choose package/systemd or Docker/Compose based on host requirements;
- identify the exact data directory, config, WAL, metadata, and plugin directory;
- start, stop, check health, inspect logs, and update configurations;
- preserve data across container removal or image replacement;
- prepare backups, upgrades, rollbacks, and single-node recovery;
- recognize single-node limits when HA is required or load exceeds machine capacity.

## 2. Choosing a Deployment Method

| Runtime Approach | Best Suited When | Key Aspects to Manage |
| --- | --- | --- |
| Package + systemd | Stable Linux server where OS service manager and logs are desired | Package repository, config path, service account permissions, systemd unit |
| Self-managed binary + custom systemd unit | Environment requires control over binaries or custom layouts | Maintaining unit files, user/group, sandboxing, upgrades, and checksums |
| Docker `run` | Experimentation, labs, or a simple single host | Image tags, volumes, restart policies, port bindings, secrets |
| Docker Compose | Declarative file-based management of configs, volumes, secrets, and lifecycle | Compose project, secret files, image pinning, and volume lifecycle |

For InfluxDB 3 Core/Enterprise on Linux production systems, DEB/RPM packages are recommended because they include systemd sandboxing. If using Docker, operators must configure container hardening, volume permissions, and network exposure themselves. <sup>[1], [2]</sup>

### 2.1. A Single Node Is Not an HA Cluster

A container with a restart policy is still a single process on a single host. If the host, disk, or sole object store fails, the process has nowhere else to fail over to. InfluxDB 3 Enterprise can run a single process with `mode = "all"`, but a single-node configuration provides no redundancy. For InfluxDB Enterprise v1, documentation also warns that a single-node cluster has no redundancy and is unsuitable when production requires HA. <sup>[3], [4]</sup>

If the goal is post-incident recovery, independent backups and a restore runbook are required. If the goal is continued service when a host fails, you must design a multi-node architecture or use an appropriate managed service; adding containers on the same host does not resolve the failure domain.

## 3. Pre-Installation Preflight

### 3.1. Identify the Exact Product and Version

Record at minimum:

- generation and edition: InfluxDB 1 OSS/Enterprise, InfluxDB OSS 2.x, InfluxDB 3 Core/Enterprise;
- exact version, CPU architecture, and OS;
- storage engine, config file, and data directory;
- API port, TLS/auth mode, service user, and node ID;
- backup destination, free capacity, and restore drill schedule.

Pin packages/images to a tested version. Tags like `influxdb:2` or `influxdb:3-core` can change across releases; production should use specific patch tags and planned upgrades. For InfluxDB 3 Enterprise, the `3-enterprise` image tracks the latest 3.x branch; documentation provides patch tags such as `3.12.3-enterprise`. <sup>[1], [5]</sup>

### 3.2. Prepare Host and Storage

- Use a dedicated volume/partition for data when controlling capacity, IOPS, and backups.
- Ensure the filesystem has enough space for data, WAL, compaction/snapshots, and growth.
- Synchronize host clocks with NTP; skewed timestamps corrupt event ordering and retention windows.
- Set data directory ownership to match the service account or image UID/GID.
- Restrict read permissions on configuration files, licenses, and secrets; do not commit tokens/passwords into Compose files.
- Open only required API ports in the firewall; enable RPC/Graphite or plugin ports only when actually used.

Common default ports: InfluxDB 1.x/2.x use TCP `8086`; InfluxDB 3 Core/Enterprise use HTTP API port `8181`. InfluxDB 1.x also uses `8088` for RPC backup/restore; Graphite `2003` is only needed when that input is enabled. <sup>[6]</sup>

### 3.3. Define Storage Boundaries

Container images are replaceable; data volumes must exist independently of containers. Never store the sole copy of data in the container's writable layer. Never mount the same data directory into two InfluxDB processes concurrently. Before restoring, stop the process and confirm the exact node/data path.

## 4. Package and Systemd Installation on Linux

### 4.1. InfluxDB 1.x OSS

On Ubuntu/Debian, after adding the InfluxData repository and verifying package keys per official documentation:

```bash
sudo apt-get update
sudo apt-get install influxdb
sudo systemctl unmask influxdb.service
sudo systemctl enable influxdb.service
sudo systemctl start influxdb.service

sudo systemctl status influxdb.service
sudo journalctl --unit influxdb.service -n 100 --no-pager
```

The package creates the `influxdb` service. Default config is `/etc/influxdb/influxdb.conf`; TSM data, WAL, and metastore typically live under `/var/lib/influxdb/data`, `/var/lib/influxdb/wal`, and `/var/lib/influxdb/meta`. These paths can be customized via `[data].dir`, `[data].wal-dir`, and `[meta].dir`. <sup>[6], [7]</sup>

### 4.2. InfluxDB OSS 2.x

The Linux package installs the `influxd` server and creates `influxdb.service`. The `influx` CLI is packaged separately, so install it as well if terminal operations are needed. After adding the repository and verifying the package:

```bash
sudo apt-get update
sudo apt-get install influxdb2

sudo systemctl enable influxdb
sudo systemctl start influxdb
sudo systemctl status influxdb
sudo journalctl --unit influxdb -n 100 --no-pager
```

With the 2.10 package, default config is at `/etc/influxdb/config.toml`; the engine path is `/var/lib/influxdb/engine`, BoltDB metadata is `/var/lib/influxdb/influxd.bolt`, SQLite is `/var/lib/influxdb/influxd.sqlite`, and configs are at `/var/lib/influxdb/configs`. Do not mount only the TSM directory: BoltDB/SQLite/configs also contain state required by the instance. <sup>[8], [9]</sup>

### 4.3. InfluxDB 3 Core

DEB/RPM packages install the binary, TOML config, and systemd unit. Default configuration:

```text
/etc/influxdb3/influxdb3-core.conf

object-store = "file"
data-dir = "/var/lib/influxdb3/data"
plugin-dir = "/var/lib/influxdb3/plugins"
node-id = "primary-node"
```

The `influxdb3-core` unit is enabled upon package installation but not started so administrators can configure it first. After verifying config and directory permissions:

```bash
sudo systemctl start influxdb3-core
sudo systemctl status influxdb3-core
systemctl is-enabled influxdb3-core
systemctl is-active influxdb3-core
sudo journalctl --unit influxdb3-core -n 200 --no-pager
```

To apply TOML changes, restart the service; `influxdb3 serve` does not reload configuration in place. Production DEB/RPM units include sandboxing; full sandboxing requires systemd 248 or newer (e.g., Debian 12+, RHEL 9+, Ubuntu 22.04+). On older systems, journald may log `Unknown lvalue` and the service runs with partial protections. <sup>[1], [10], [16]</sup>

### 4.4. InfluxDB 3 Enterprise

The Enterprise package uses `/etc/influxdb3/influxdb3-enterprise.conf`, defaulting to `object-store = "file"`, `data-dir = "/var/lib/influxdb3/data"`, `plugin-dir = "/var/lib/influxdb3/plugins"`, `node-id = "primary-node"`, `cluster-id = "primary-cluster"`, and `mode = "all"`. The systemd unit is enabled on install but not started so administrators can configure it first. Enterprise requires a valid license before the server operates:

```bash
sudoedit /etc/influxdb3/influxdb3-enterprise.conf
sudo systemctl start influxdb3-enterprise
sudo systemctl status influxdb3-enterprise
sudo journalctl --unit influxdb3-enterprise -n 200 --no-pager
```

Do not copy a Core config to Enterprise while omitting `cluster-id`, `mode`, and license settings. When using a commercial license, configure the license file path with minimal read permissions for the service account; never leave the license file world-readable. <sup>[2], [11]</sup>

## 5. Running with Docker and Docker Compose

### 5.1. InfluxDB 1.x OSS with Docker

The example below uses a specific patch image and mounts the entire data directory:

```bash
docker volume create influxdb1-data

docker run -d \
  --name influxdb1 \
  --restart unless-stopped \
  --publish 127.0.0.1:8086:8086 \
  --mount type=volume,source=influxdb1-data,target=/var/lib/influxdb \
  influxdb:1.13.2
```

The InfluxDB 1.x image runs as user `influxdb` with UID/GID `1500:1500`. If using a bind mount, the host directory must grant write access to that UID/GID; otherwise, the process may start and exit with permission denied. Config files can be mounted read-only at `/etc/influxdb/influxdb.conf`. <sup>[12]</sup>

Do not use environment-variable auto-initialization for databases/admin users as a production bootstrap workflow; InfluxData documentation recommends that mechanism only for development/testing. In production, manage users, permissions, databases, and retention policies via a dedicated security runbook. <sup>[12]</sup>

### 5.2. InfluxDB OSS 2.x with Docker Compose and Secrets

InfluxDB 2.x must persist both its data path and config path. Use Compose secrets for the initial username, password, and operator token:

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    container_name: influxdb2
    restart: unless-stopped
    ports:
      - "127.0.0.1:8086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME_FILE: /run/secrets/influxdb2-user
      DOCKER_INFLUXDB_INIT_PASSWORD_FILE: /run/secrets/influxdb2-password
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN_FILE: /run/secrets/influxdb2-token
      DOCKER_INFLUXDB_INIT_ORG: ops
      DOCKER_INFLUXDB_INIT_BUCKET: metrics
    secrets:
      - influxdb2-user
      - influxdb2-password
      - influxdb2-token
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2

secrets:
  influxdb2-user:
    file: ./secrets/influxdb2-user
  influxdb2-password:
    file: ./secrets/influxdb2-password
  influxdb2-token:
    file: ./secrets/influxdb2-token

volumes:
  influxdb2-data:
  influxdb2-config:
```

Create the three secret files beforehand with restricted read permissions, then run:

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 100 influxdb2
```

Compose mounts secrets under `/run/secrets/...`; the image reads them during setup. Secrets prevent initial values from appearing directly in Compose environment/`docker inspect`, though anyone with filesystem access inside the container can still read mounted secrets. Secure the host, Docker daemon, and container administration access as well. <sup>[13]</sup>

### 5.3. InfluxDB 3 Core with Docker Compose

InfluxDB 3 stores data as Parquet in object storage. For a simple single node, a filesystem object store can be used; the volume must mount the exact `data-dir`. Separate the plugin directory from the data directory for independent backup, permissions, and upgrades:

```yaml
services:
  influxdb3-core:
    image: influxdb:3.12.3-core
    container_name: influxdb3-core
    restart: unless-stopped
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
      - ./influxdb3/core/data:/var/lib/influxdb3/data
      - ./influxdb3/core/plugins:/var/lib/influxdb3/plugins
```

Before running, create the directories and assign ownership to the image's UID/GID `1500:1500`:

```bash
mkdir -p ./influxdb3/core/data ./influxdb3/core/plugins
docker run --rm --user root \
  --volume "$PWD/influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins

docker compose up -d
docker compose ps
docker compose logs --tail 200 influxdb3-core
```

Keep `node-id` unchanged across restarts or container replacements sharing the same object store. `node-id` is part of the storage path; changing it can cause the process to look at a different storage prefix and appear as an empty database. Do not run `docker run` and Compose simultaneously against the same data directory. <sup>[14], [15]</sup>

### 5.4. InfluxDB 3 Enterprise in Containers

Enterprise uses a separate `influxdb:3-enterprise` image and requires `node-id`, `cluster-id`, and a valid license. The example below shows mounting a commercial license read-only:

```yaml
services:
  influxdb3-enterprise:
    image: influxdb:3.12.3-enterprise
    container_name: influxdb3-enterprise
    restart: unless-stopped
    ports:
      - "127.0.0.1:8181:8181"
    environment:
      INFLUXDB3_LICENSE_FILE: /run/secrets/influxdb3-license
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --cluster-id=cluster0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./influxdb3/enterprise/data:/var/lib/influxdb3/data
      - ./influxdb3/enterprise/plugins:/var/lib/influxdb3/plugins
      - ./secrets/license.jwt:/run/secrets/influxdb3-license:ro
```

Prepare volume permissions for UID/GID `1500:1500` just like Core. If activating a trial/home license rather than a commercial license, pass `--license-email` and `--license-type` (or their corresponding environment variables) to bypass the interactive prompt; that workflow does not replace a commercial license in production. <sup>[2], [11]</sup>

### 5.5. Ports and the InfluxDB 3 Token Bootstrap Window

Core and Enterprise listen on `0.0.0.0:8181` inside the container by default. Publishing `127.0.0.1:8181:8181` on the host restricts access to the local host during bootstrap. Create the operator/admin token before exposing the port to the network; before the first token exists, the admin token creation endpoint may accept unauthenticated requests. After creating the token, ensure authentication is active and expose only behind controlled networking/firewalls/TLS. <sup>[14], [15], [16]</sup>

## 6. Operating the Process Lifecycle

### 6.1. Operating with Systemd

Daily operations:

```bash
sudo systemctl status influxdb3-core
sudo systemctl start influxdb3-core
sudo systemctl stop influxdb3-core
sudo systemctl restart influxdb3-core
sudo systemctl enable influxdb3-core
sudo systemctl disable influxdb3-core

sudo journalctl --unit influxdb3-core -n 200 --no-pager
sudo journalctl --unit influxdb3-core -f
```

Substitute the unit name matching your edition/version: `influxdb`, `influxdb3-core`, or `influxdb3-enterprise`. `enable` configures automatic startup at boot; `start` only starts it immediately. When modifying configs, validate syntax and file permissions before restarting. Do not edit packaged units directly in `/lib/systemd/system` or `/usr/lib/systemd/system`; use drop-in overrides via `systemctl edit <unit>` so site-specific changes persist across package upgrades. <sup>[1], [2]</sup>

### 6.2. Operating with Docker

```bash
docker ps --filter name=influxdb
docker inspect influxdb3-core
docker logs --tail 200 influxdb3-core
docker logs --follow influxdb3-core
docker restart influxdb3-core
docker stop influxdb3-core
docker start influxdb3-core

docker compose ps
docker compose logs --tail 200 influxdb3-core
docker compose restart influxdb3-core
```

Docker logs capture stdout/stderr from `influxd`/`influxdb3`. Use an appropriate restart policy (`unless-stopped` or platform policy), but do not let a restart loop mask configuration or permission errors. Inspect the initial logs after a failed restart and verify exit codes, mounts, user, and disk before retrying repeatedly.

### 6.3. Applying Configuration Changes

| Generation | Common Config Source | How to Apply |
| --- | --- | --- |
| 1.x package | `/etc/influxdb/influxdb.conf` | Restart `influxdb` |
| 2.x package | `/etc/influxdb/config.toml` | Restart `influxdb` |
| 3 Core package | `/etc/influxdb3/influxdb3-core.conf` | Restart `influxdb3-core` |
| 3 Enterprise package | `/etc/influxdb3/influxdb3-enterprise.conf` | Restart `influxdb3-enterprise` |
| Docker/Compose | command, environment, mounted config/secrets in Compose | Recreate container after backing up config; do not merely restart if image/command/mounts changed |

Do not arbitrarily change `data-dir`, `object-store`, `node-id`, `cluster-id`, or engine paths. These values identify the data location opened by the process; altering them can cause the process to start against an empty or incompatible store.

## 7. Health Checks and Post-Startup Verification

A service showing `active (running)` only indicates that the process is alive. You must also verify API responsiveness, authentication, storage, and read/write capability.

### 7.1. Endpoints by Generation

| Generation | Endpoint | Expected Result |
| --- | --- | --- |
| InfluxDB 1.x | `GET /ping` on `8086` | HTTP `204`; headers may include version |
| InfluxDB 2.x | `GET /health` on `8086` | HTTP `200` and JSON with `status: pass`; `503` indicates unhealthy |
| InfluxDB 2.x | `GET /ready` on `8086` | Readiness during startup; pair with health/readiness probes |
| InfluxDB 3 Core/Enterprise | `GET /api/v1/health` on `8181` | `OK` when service is active; health endpoint requires a token by default |

Examples:

```bash
# InfluxDB 1.x
curl -i http://127.0.0.1:8086/ping

# InfluxDB 2.x
curl -sS http://127.0.0.1:8086/health
curl -sS http://127.0.0.1:8086/ready

# InfluxDB 3 Core / Enterprise
curl -sS http://127.0.0.1:8181/api/v1/health \
  --header "Authorization: Bearer $INFLUX_TOKEN"
```

InfluxDB 2.x `/health` can return check details; starting in 2.10, `health-auth-mode` and `hardening-enabled` restrict details for callers without operator permissions. The InfluxDB 3 Core health endpoint requires authentication by default. Do not disable authentication just to make health checks work; provision an appropriate token or probe via an internal monitoring layer. <sup>[17], [18], [19]</sup>

### 7.2. Verifying Reads and Writes

Once the service is healthy:

1. Confirm the exact version via `influxd version`, `influxdb3 --version`, `/ping`, or `/health`.
2. Test token/authorization with a read-only request.
3. Write a test point into a dedicated database/bucket with a short retention policy.
4. Query back the test point and verify its timestamp.
5. Confirm Telegraf/clients reconnect after restart.
6. Check logs for permission, WAL, compaction, object-store, or license errors.

A health endpoint does not prove that every write, query, and backup path works. Run a scoped synthetic write/read test to verify the end-to-end path from API to storage.

## 8. Persistent Data and Filesystem Permissions

| Generation | Components to Protect | Typical Linux Package Paths |
| --- | --- | --- |
| 1.x | TSM data, WAL, metastore | `/var/lib/influxdb/data`, `/var/lib/influxdb/wal`, `/var/lib/influxdb/meta` |
| 2.x | TSM engine data/WAL, BoltDB, SQLite, configs | `/var/lib/influxdb/engine`, `/var/lib/influxdb/influxd.bolt`, `/var/lib/influxdb/influxd.sqlite`, `/var/lib/influxdb/configs` |
| 3 Core | Object-store files, catalog, WAL, Parquet snapshots, plugins | `/var/lib/influxdb3/data`, `/var/lib/influxdb3/plugins` |
| 3 Enterprise | Object-store files, catalog, WAL, Parquet snapshots, plugins, license/config | `/var/lib/influxdb3/data`, `/var/lib/influxdb3/plugins`, `/etc/influxdb3` |

In 1.x, TSM data, WAL, and metastore can be configured separately; backing up only one directory will be incomplete. In 2.x, BoltDB holds users/dashboards/tasks and SQLite holds notebooks/annotations; metadata files must be protected alongside engine data. In 3.x, `data-dir` serves as the filesystem object store if `object-store=file` is chosen; when using S3/Azure/GCS, data resides in the bucket/container and requires object-store backups and policies. <sup>[7], [9], [20]</sup>

### 8.1. Avoiding Data Loss During Container Replacement

- Keep the same named volume or bind mount across every recreate.
- Do not run `docker compose down -v` when preserving data; `-v` deletes Compose-managed named volumes.
- Do not mount an empty directory over a data path containing existing data without verifying source/target.
- Do not change `node-id` or `cluster-id` when continuing to use the same object store.
- Do not allow two containers to mount the same data directory read-write simultaneously.
- Do not manually delete WAL, catalog, BoltDB, or TSM/Parquet files to "free up space."
- With bind mounts, verify host path ownership/permissions; for InfluxDB 3 images, the default UID/GID is `1500:1500`.

### 8.2. Capacity and Filesystem Hygiene

Monitor free disk space, inodes, I/O latency, WAL growth, compaction/snapshots, and data growth rates. Set alerts before filesystems fill; the database can stop accepting writes or fail to complete flushes when volumes run out of space. Never place WAL on temporary filesystems or ephemeral container layers. Leave space for backup staging if backups are generated on the same host.

## 9. Single-Node Backup and Restore

Backups must cover both data and the metadata needed to reopen the instance. Before choosing commands, verify the exact generation, edition, and storage engine; backup commands are not interchangeable across 1.x, 2.x, and 3.x.

### 9.1. InfluxDB 1.x OSS

InfluxDB 1.x provides `influxd backup` and `influxd restore`. Use the portable format when backing up/restoring across compatible hosts or operating systems:

```bash
# Back up one database
influxd backup -portable -db metrics /backup/influxdb1

# Portable restore connects to RPC endpoint 8088; keep target InfluxDB running
influxd restore -portable -db metrics /backup/influxdb1
```

This is an illustrative example; verify the exact `influxd` flags and back up all metadata/databases needed for recovery. Portable backup/restore uses the RPC endpoint (port 8088 by default) and requires the target service to be running; legacy restore is a separate procedure that can run offline per version docs. v1 portable backups do not include the WAL or in-memory cache; schedule backups after writes flush or during maintenance windows to meet RPO. Store backups outside the active data directory and test restoring to an isolated host/volume before considering a backup valid. <sup>[21]</sup>

### 9.2. InfluxDB OSS 2.x

Use the `influx backup` CLI to create backups and `influx restore` to recover. Backups must be retained alongside required configuration, organization/bucket details, and appropriate tokens:

```bash
# Create backup using the separately installed CLI
influx backup /backup/influxdb2 -t "$INFLUX_TOKEN"

# Restore to target instance per runbook full/bucket selection
influx restore --full --operator-token "$RESTORE_TOKEN" /backup/influxdb2
```

Verify syntax with `influx backup --help` and `influx restore --help` for your installed CLI version; the CLI is versioned independently from the server. The `--operator-token` flag in the example applies to full restores from backups with token hashing (InfluxDB OSS 2.9.0+) and requires influx CLI 2.8.0 or later; older versions may have different token requirements. When restoring, avoid accidentally overwriting existing buckets/organizations. InfluxDB 2.9.0 enables token hashing by default; when upgrading from 2.8.x or earlier, capture any needed plaintext tokens before starting the upgrade because original token strings cannot be recovered from hashes. <sup>[22], [23]</sup>

### 9.3. InfluxDB 3 Core with Filesystem Object Store

InfluxDB 3 Core has no built-in backup/restore command for manual object-store workflows. Data and metadata reside under the node prefix in the object store. With `object-store=file`, the node directory typically contains:

| Component | Contents |
| --- | --- |
| `<node-id>/_catalog_checkpoint` | Catalog checkpoint |
| `<node-id>/catalog/` | Catalog log |
| `<node-id>/wal/` | Write-ahead log |
| `<node-id>/snapshots/` | Snapshot files |
| `<node-id>/dbs/<db>/<table>/<date>/` | Parquet files |
| `<node-id>/table-snapshots/` | Table snapshots that can be regenerated on restart |

Back up during downtime or low load, following the documented recommended order:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Restoring requires stopping the server and restoring in this order:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Local backup example after verifying `DATA_DIR` and `NODE_ID`:

```bash
set -euo pipefail
NODE_ID="primary-node" # replace with the node-id from the active config
DATA_DIR="/var/lib/influxdb3/data"
sudo systemctl stop influxdb3-core
BACKUP_DIR="/backup/influxdb3-core-$(date +%Y%m%d-%H%M%S)"
NODE_DIR="$DATA_DIR/$NODE_ID"

sudo mkdir -p "$BACKUP_DIR"
sudo cp -a "$NODE_DIR/snapshots" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/dbs" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/wal" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/catalog" "$BACKUP_DIR/"
sudo cp -a "$NODE_DIR/_catalog_checkpoint" "$BACKUP_DIR/"
sudo systemctl start influxdb3-core
```

This example illustrates the copy order; in practice, declare verified paths/variables in your runbook and run under an account with read access to the object store. Never back up a `memory` object store; its data is not persisted. Restore overwrites target data, so verify node ID, backup date, and target path before running. <sup>[24]</sup>

### 9.4. InfluxDB 3 Enterprise

Enterprise backup/restore procedures depend on the storage engine:

- **Upgraded storage engine:** default for new clusters or clusters that have run the storage engine upgrade. Uses the built-in `influxdb3` CLI; commands must run against a compaction-enabled node (including `mode=all` nodes) and require an admin token/admin user.
- **Legacy Parquet engine:** clusters initialized on 3.10 or earlier that have not upgraded the storage engine must use the manual object-storage procedure. The Enterprise copy order differs from Core: compactor node directories, all nodes' snapshots/dbs/WAL, cluster catalog/checkpoint, and license files.

For the legacy Parquet engine, manual restore overwrites target data and requires stopping all nodes. The documented restore order is: (1) cluster catalog and checkpoint, (2) license files, (3) snapshots/dbs/WAL of all nodes, (4) compactor node directories. Verify the exact cluster ID, node IDs, and object store before restoring. <sup>[25]</sup>

Example on the upgraded engine:

```bash
# Create full backup
influxdb3 create backup --name base

# Backup runs asynchronously; wait for completed status
influxdb3 status backup --name base

# Point-in-time restore from backup
influxdb3 create restore --backup base
influxdb3 show restores
```

Backups only include data already persisted to object storage; writes still in the memory buffer not yet flushed to WAL may be absent. Keep the default `no_sync=false` if acknowledgement after WAL persistence is required. Restore is a point-in-time rollback, not an additive merge of data. <sup>[25]</sup>

### 9.5. Backup Acceptance Criteria

- Backups reside outside the active data directory/volume and have an independent copy.
- Version, edition, storage engine, node ID, cluster ID, timestamp, and retention are recorded.
- Checksums/manifests or object counts are verified to detect incomplete copies.
- Secrets, licenses, TLS keys, and configs required for restore are protected separately.
- Restore has been tested in an isolated environment, verifying databases/buckets, queries, and data near the backup timestamp.
- Actual RPO/RTO are documented; a successful copy job alone is not proof of a valid restore.

## 10. Single-Node Upgrades and Rollbacks

A single node typically requires downtime when replacing the binary/image. The standard workflow is to verify versions, back up, stop writes or announce a maintenance window, update the binary/image, preserve data paths, restart, and verify reads/writes. Never upgrade by changing an image tag to `latest` without reading release notes.

### 10.1. General Workflow

1. Record the current version/edition/storage engine and active configuration.
2. Read the release notes and upgrade guide for the exact generation.
3. Create a backup using the appropriate method from Section 9; verify the backup is readable.
4. Record the old image digest/package version and retain the old binary/image for rollback.
5. Stop the service or container per the maintenance window; never let two versions open the same data directory simultaneously.
6. Update the package or image tag; do not delete volumes.
7. Start up and monitor logs, health endpoints, disk, WAL/compaction, and license status.
8. Run synthetic writes/reads, reconcile data, and monitor client reconnects.
9. Close the maintenance window only after confirming monitoring, alerts, and backups work.

### 10.2. Package/Systemd

For updates within a supported branch, update the package from a pinned/controlled repository and restart the corresponding service. Verify versions before and after:

```bash
influxd version
influxdb3 --version

sudo systemctl restart influxdb
sudo systemctl status influxdb
```

Use only the version command matching the installed product. For InfluxDB 3, note one-way migration boundaries in your change plan:

- **Upgrade to 3.10:** first startup automatically upgrades the on-disk catalog format from v2 to v3; binaries 3.9.x and older cannot read the new catalog. Before upgrading, back up the catalog snapshot/log and `_catalog_checkpoint`; this is your rollback path to 3.9.x.
- **Upgrade to 3.12:** introduces a new catalog commit feature-level unreadable by 3.11.x binaries. Back up the entire catalog path (snapshots and logs in `catalog/v3/`) before upgrading; this is your rollback path to 3.11.x.

These changes apply even if new release features are unused. Once the catalog commits the new format/feature level, you cannot roll back simply by reverting the image tag; you must restore the compatible catalog backup and data per the runbook. <sup>[26], [27]</sup>

### 10.3. Docker/Compose

Because images are pinned to patch versions, update the tag in Compose after taking a backup, then run:

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 200 influxdb3-core
```

Preserve volumes, bind mounts, `node-id`, `cluster-id`, ports, and secrets. Never use `docker compose down -v` during upgrades. If the new version fails to start or data is unreadable, stop the container, keep the broken volume intact for investigation, and execute the rehearsed rollback runbook; never overwrite data with an old backup without confirming the RPO impact.

### 10.4. Generation-Specific Notes

- **InfluxDB 1.x:** verify config and data format compatibility for the target version; never run two `influxd` processes concurrently against the same data/WAL/meta directories.
- **InfluxDB 2.x:** server and CLI are versioned separately. Starting in 2.9.0, API token hashing is enabled by default; before upgrading from 2.8.x or older, securely record any needed plaintext tokens because hashed tokens cannot be reversed back to their original strings. <sup>[22], [23]</sup>
- **InfluxDB 3 Core/Enterprise:** check storage engine, catalog migrations, and release notes. Do not change the image and object-store configuration simultaneously without separate backups/rollbacks for each change. For Enterprise, ensure the license remains valid after changing images/hosts. When upgrading Core to Enterprise, back up the data directory first; downgrading from Enterprise back to Core is unsupported without restoring a pre-conversion backup. <sup>[27], [30]</sup>

## 11. Common Troubleshooting

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| systemd reports `failed` immediately at start | Invalid config syntax, port already in use, permission error, or full disk | Check `systemctl status`, `journalctl`, config, ports, and filesystem |
| Container restart loop | Wrong command, missing secret/license, volume permissions, or process exit | Check `docker logs`, `docker inspect`, exit code, and host path permissions |
| Container runs but database is empty | Volume mounted to wrong path or changed `node-id`/`data-dir` | Compare mounts, node ID, and object-store path; stop before fixing |
| HTTP 401 on 3.x health endpoint | Health endpoint requires authentication | Pass monitoring bearer token; do not disable authentication |
| HTTP 503 on 2.x `/health` | Instance unhealthy or startup checks failing | Inspect JSON checks and journal; check storage/config/dependencies |
| Permission denied in InfluxDB 3 Docker | Host path not owned by UID/GID `1500:1500` | Fix owner/group on both data and plugins directories |
| Enterprise fails to start | License missing, expired, or unreadable | Check license file, path, permissions, and cluster identity |
| Disk full / WAL growing continuously | Ingest exceeds flush/compaction capacity or volume too small | Reduce write concurrency, increase capacity/IOPS, and check compaction |
| Data unreadable after upgrade | Incompatible binary/storage engine/catalog or wrong volume | Stop process, preserve data path, consult upgrade guide, and restore compatible backup |
| Recent data missing after restore | Backup did not capture latest WAL/object state | Check backup timestamp, RPO, and copy order; verify manifest/object count |
| API port unreachable remotely | Host published loopback-only or blocked by firewall | Check port bindings, firewall, reverse proxy, and TLS after token bootstrap |

Never delete WAL, catalog, TSM, or Parquet files to troubleshoot issues. If unsure which files are safe, stop writes, snapshot/copy the volume per procedure, and investigate on the copy.

## 12. Scaling a Single Node and Operational Limits

### 12.1. Vertical Scaling

Before adding CPU/RAM, identify the bottleneck with metrics:

- Saturated CPU during ingest/query: inspect parsing, compression, query concurrency, and task workloads.
- Insufficient RAM/cache: inspect memory pressure, page cache, query fan-out, and cardinality.
- High disk latency/IOPS: measure write latency, WAL flushes, compaction/snapshots, and filesystem health.
- Rapid storage growth: review retention, downsampling/aggregation, and backup footprint.
- Slow network/object-store in InfluxDB 3: check backend request latency, throughput, retries, and consistency.

Place data/WAL on workload-appropriate storage and reserve headroom for compaction, snapshots, and backups. Do not just add CPU when the real bottleneck is disk or object storage.

### 12.2. When to Leave the Single-Node Model

Move to a multi-node architecture or managed service when you need:

- continued availability across host/zone failures;
- read replicas or isolated ingest/query workloads;
- horizontal scaling when one machine cannot handle throughput;
- zero-downtime maintenance/upgrades;
- RPO/RTO lower than single-node backup/restore can deliver.

InfluxDB 3 Core is a single-node option. InfluxDB 3 Enterprise can run single-node with `mode=all`; when scaling to a cluster, it requires a shared object store such as S3/MinIO, Azure Blob, or GCS. The `file` object store only supports a single node; never share the same `data-dir` across multiple nodes, even over a network filesystem. InfluxDB Enterprise v1 single-node provides no redundancy. Running multiple independent InfluxDB containers on one host does not create a replicated or failover cluster. <sup>[3], [28], [29]</sup>

### 12.3. Single-Node Handover Checklist

- [ ] Recorded product, edition, version, image digest/package version, and storage engine.
- [ ] Documented config path, data path, WAL/meta/object-store path, plugin path, and node/cluster ID.
- [ ] Confirmed service/container starts automatically after reboot.
- [ ] Verified service user/UID/GID and filesystem permissions.
- [ ] Restricted port exposure; TLS/auth enabled before allowing off-host client access.
- [ ] Health/readiness endpoints and synthetic write/read tests pass.
- [ ] Logs collected; alerts for disk, WAL, process restarts, health, and data freshness have owners.
- [ ] Independent backups verified with checksum/manifest and a successful restore drill.
- [ ] Upgrade/rollback procedure documented for the specific generation and image/package version.
- [ ] RPO/RTO and single-node limitations explicitly signed off.

### Official References

1. [Install InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/install/): packages, systemd sandbox, Docker image, and version pinning.
2. [Install InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/install/): DEB/RPM, TOML config, systemd unit, and license requirement.
3. [Install InfluxDB Enterprise v1 on a single server](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/single-server/): redundancy/scalability limitations of single-node Enterprise v1.
4. [Install InfluxDB Enterprise v1 meta nodes](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation/meta_node_installation/): single meta node and Enterprise v1 topology.
5. [InfluxDB Docker image tags](https://hub.docker.com/_/influxdb/tags): image tags and patch releases.
6. [Install InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/introduction/install/): packages, services, ports, and NTP.
7. [Configure InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/config/): data, WAL, meta, and service settings.
8. [Install InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/install/): Linux package and systemd service.
9. [InfluxDB OSS v2 file system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine, BoltDB, SQLite, and config paths.
10. [Install InfluxDB 3 Core — Linux DEB/RPM](https://docs.influxdata.com/influxdb3/core/install/): config path and `influxdb3-core` service unit.
11. [Manage your InfluxDB 3 Enterprise license](https://docs.influxdata.com/influxdb3/enterprise/admin/license/): license file, environment variables, and activation.
12. [Install and run InfluxDB using Docker — v1](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/): persistent volumes, UID/GID, and initialization.
13. [Install InfluxDB using Docker Compose — v2](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/): secrets, persistent volumes, and setup.
14. [Set up InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/setup/): object store, node ID, Docker Compose, and token bootstrap.
15. [Set up InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/get-started/setup/): Docker, persistent storage, and licensing.
16. [InfluxDB 3 Core security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox and filesystem permissions.
17. [InfluxDB OSS v2 health endpoint](https://docs.influxdata.com/influxdb/v2/api/health/): health/readiness responses.
18. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): health-auth-mode, hardening, and startup checks.
19. [InfluxDB 3 Core server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health endpoint and authentication.
20. [InfluxDB OSS v1 file system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): TSM, WAL, and metastore paths.
21. [InfluxDB 1.x backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy formats and `influxd` CLI.
22. [Back up data in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): `influx backup` and token requirements.
23. [Restore data in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): full restore and `--operator-token`.
24. [Back up and restore InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-store backup/restore order.
25. [Back up and restore InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine CLI and legacy Parquet procedure.
26. [Upgrade InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog migration and rollback constraints.
27. [Upgrade InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): version compatibility, catalog migration, and upgrade procedure.
28. [Create a multi-node InfluxDB 3 Enterprise cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/): shared object store, node modes, and HA topology.
29. [Configure InfluxDB 3 Enterprise cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): single-node `mode=all` and node roles.
30. [Upgrade from InfluxDB 3 Core to Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-from-core/): data directory, cluster ID, license, and downgrade limitation.

**Key takeaway:** A single node runs reliably when the process, configuration, data paths, secrets, health checks, and backups all have clear ownership. Package/systemd and Docker/Compose manage lifecycles differently, yet both require persistent storage, proper permissions, and tested backups/restores. When HA or horizontal scaling is needed, move to a supported cluster architecture rather than multiplying containers on the same host.
