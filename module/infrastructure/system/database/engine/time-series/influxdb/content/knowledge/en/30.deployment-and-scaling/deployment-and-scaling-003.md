# Persistent Volumes, File Permissions, and Safe Restarts

> **Chapter:** Deployment and Scaling  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Ensuring InfluxDB data and metadata persist across restarts, container recreations, or pod reschedules; granting proper read/write permissions to the process; and stopping/restarting without losing WAL data or creating unintended node identities. This lesson distinguishes InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise.

## 1. Why Volumes and File Permissions Determine Data Durability

InfluxDB writes data to storage areas with distinct roles: the WAL holds recent writes, engine files store persisted data, and the metadata store holds databases, buckets, users, tasks, tables, or nodes depending on the generation. If a container writes only to its writable layer, data can vanish when the container is removed and recreated. If a volume is mounted but the process lacks write permissions, the server may fail to start, fail to create new shards/files, or halt during WAL flushes.

A durable deployment must satisfy all of the following simultaneously:

1. **Correct paths:** volumes must be mounted to the exact directories used by the InfluxDB configuration.
2. **Complete data scope:** persist all data, WAL, and required metadata/config for the running version.
3. **Correct process identity:** the user/group running InfluxDB has execute/traverse permissions on parent directories, read access to existing files, and create/modify/delete permissions inside data directories.
4. **Proper lifecycle handling:** containers/pods/services receive sufficient time for graceful shutdown before being force-killed.
5. **Consistent identity:** when restarting the same node, preserve its node ID, cluster ID, and corresponding object-store configuration.

Persistent volumes do not replace backups. Volumes protect data across container or host process replacements; independent backups protect against accidental deletion, storage corruption, operational mistakes, and disasters.

## 2. Storage Layouts Across InfluxDB Generations

Never use a single volume layout across all versions. InfluxDB 1.x and 2.x use TSM on a filesystem; InfluxDB 3 organizes data via an object store and can use the local filesystem as an object store.

| Version | Core Components | Common Linux Paths |
| --- | --- | --- |
| InfluxDB 1.x OSS | TSM data, WAL, metastore | /var/lib/influxdb/data, /var/lib/influxdb/wal, /var/lib/influxdb/meta |
| InfluxDB 2.x package | Engine data/WAL, BoltDB, SQLite | /var/lib/influxdb/engine, /var/lib/influxdb/influxd.bolt, /var/lib/influxdb/influxd.sqlite |
| InfluxDB 2.x Docker Hub | Engine data/WAL, BoltDB, SQLite | /var/lib/influxdb2/engine, /var/lib/influxdb2/influxd.bolt, /var/lib/influxdb2/influxd.sqlite |
| InfluxDB 3 Core/Enterprise with file object store | Object files, catalog, and WAL inside data directory; separate plugin directory | Typically /var/lib/influxdb3/data and /var/lib/influxdb3/plugins |
| InfluxDB 3 Core/Enterprise with S3/GCS/Azure | Time-series objects and catalog in object storage; plugin directory depends on deployment | Bucket/container stores persisted data; data-dir is for file object store |

### 2.1. InfluxDB 1.x: TSM, WAL, and Metastore

InfluxDB 1.x OSS uses three primary areas:

- [data].dir: TSM files and shard data. Linux package default is /var/lib/influxdb/data.
- [data].wal-dir: Write-Ahead Log. Default is /var/lib/influxdb/wal.
- [meta].dir: metastore, containing databases, retention policies, shards, users, and continuous queries. Default is /var/lib/influxdb/meta.

If you change storage locations, update both the configuration and volume mounts. Mounting only data while omitting wal or meta can cause the system to boot with incomplete state or lose recent writes.

Configuration example:

~~~toml
[meta]
  dir = "/srv/influxdb/meta"

[data]
  dir = "/srv/influxdb/data"
  wal-dir = "/srv/influxdb/wal"
~~~

Corresponding environment variables include INFLUXDB_META_DIR, INFLUXDB_DATA_DIR, and INFLUXDB_DATA_WAL_DIR. Check runtime values before creating volumes; do not infer paths solely from the package name.

### 2.2. InfluxDB 2.x: Engine, BoltDB, and SQLite

InfluxDB 2.x still uses the TSM engine for time-series data. The engine path contains:

- engine/data/: TSM data, bucket, and shard files.
- engine/wal/: WAL files.
- influxd.bolt: key-value metadata storing administrative objects such as organizations, buckets, users, tokens, and tasks.
- influxd.sqlite: SQL metadata such as notebooks and annotations.
- configs/: CLI connection configurations; path may vary by installation method.

Linux package paths typically live under /var/lib/influxdb/. The Docker Hub image uses /var/lib/influxdb2/, differing from the package to keep v1 and v2 data separate during migrations. If you mount only engine/, the Bolt and SQLite files remain inside the container and are lost when the container is recreated.

When changing paths, verify engine-path, bolt-path, and sqlite-path in the configuration/CLI for your exact InfluxDB 2.x release. With Docker, mounting the entire /var/lib/influxdb2 data root is usually safer for preserving full state than mounting individual subdirectories.

### 2.3. InfluxDB 3 Core and Enterprise: Local File vs. Remote Object Store

InfluxDB 3 stores time-series data in Parquet format and uses object storage. There are two important deployment models:

- **File object store:** data persists on a local filesystem. data-dir is required and must reside on a persistent volume.
- **Remote object store:** uses S3/S3-compatible, Google Cloud Storage, or Azure Blob Storage. Data and catalog persist in the object store; there is no need to mount a local data directory to hold Parquet files as in the file object store.

memory and memory-throttled are non-persistent object stores that do not survive shutdown; use them only for development/testing. Never choose these modes when data must persist across restarts.

Core example using a local file object store:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

node-id is part of the storage path. Keep the same node ID when restarting against the same data directory or object store. Enterprise also has cluster-id; every node in a cluster shares the same cluster ID, while each process has a distinct node ID that remains stable across restarts.

## 3. Designing Persistent Volumes

### 3.1. General Rules

- Mount volumes to the exact configured paths; mounting to the wrong path can cause the server to initialize a fresh database inside the container filesystem.
- For TSM, place data and WAL on storage with appropriate durability and fsync semantics. If data/WAL are split across two volumes, both must be persisted.
- For InfluxDB 2.x, keep engine, BoltDB, and SQLite under the same backup/restore lifecycle.
- For InfluxDB 3 file object store, mount the directory passed to data-dir; mount the plugin directory separately if using plugins.
- Each process needs its own data directory. Never let two InfluxDB processes write to the same TSM engine directory or share the same file-object-store directory.
- Do not use emptyDir or the container writable layer for production data that must survive pod/container recreation.
- Verify mounts are read-write and have sufficient space/inodes before starting.

### 3.2. Docker Bind Mounts and Named Volumes

Bind mounts store data at a specific host path; named volumes are managed by Docker. Both can survive container removal unless explicitly deleted.

InfluxDB 1.x example:

~~~bash
mkdir -p ./influxdb1-data
sudo chown -R 1500:1500 ./influxdb1-data

docker run -d \
  --name influxdb1 \
  --restart unless-stopped \
  --publish 8086:8086 \
  --volume "$(pwd)/influxdb1-data:/var/lib/influxdb" \
  influxdb:1.13.2
~~~

The documented InfluxDB 1.x Docker image runs as user influxdb with UID/GID 1500:1500. The host directory must grant write permissions to that UID/GID. If using a different or custom image, verify the actual user rather than blindly applying these numbers.

InfluxDB 2.x Docker Hub example:

~~~bash
mkdir -p ./influxdb2-data

docker run -d \
  --name influxdb2 \
  --restart unless-stopped \
  --publish 8086:8086 \
  --volume "$(pwd)/influxdb2-data:/var/lib/influxdb2" \
  influxdb:2.10.1
~~~

Mount the /var/lib/influxdb2 root to preserve engine/, influxd.bolt, and influxd.sqlite. Do not assume the v2 image UID/GID matches v1 or v3; verify the user of your pinned image and set permissions accordingly.

### 3.3. Docker InfluxDB 3 Core with File Object Store

InfluxDB 3 Docker images run by default as a non-root user with UID/GID 1500:1500. Create host directories and set permissions before starting the container:

~~~bash
mkdir -p "$HOME/.influxdb3/core/data" \
  "$HOME/.influxdb3/core/plugins"

docker run --rm --user root \
  --volume "$HOME/.influxdb3/core:/var/lib/influxdb3" \
  --entrypoint chown \
  influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
~~~

Start the server with two separate mounts:

~~~bash
docker run -d \
  --name influxdb3-core \
  --restart unless-stopped \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/.influxdb3/core/data:/var/lib/influxdb3/data" \
  --volume "$HOME/.influxdb3/core/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3.12.3-core \
  influxdb3 serve \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

The example pins image 3.12.3-core to prevent pulling a newer image from changing the version unexpectedly. Choose a patch version tested in your organization's environment. If using a remote object store instead of file, substitute the provider's object-store options and do not mount a local data volume to hold Parquet files.

Never run two containers simultaneously against the same data directory. Compose and the Docker CLI are alternative launch methods, not two processes that can share one volume.

### 3.4. Docker Compose

Compose example for InfluxDB 3 Core:

~~~yaml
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
      - ./data:/var/lib/influxdb3/data
      - ./plugins:/var/lib/influxdb3/plugins
    stop_grace_period: 5m
~~~

Before running docker compose up, create ./data and ./plugins, then assign 1500:1500 ownership as shown in the Docker preparation step above. stop_grace_period must exceed the measured shutdown time; 5 minutes is only a starting example, not a substitute for observing actual WAL and flush durations.

### 3.5. Kubernetes PersistentVolumeClaim

In Kubernetes, use a StatefulSet and PersistentVolumeClaim so each instance keeps dedicated storage that persists across pod recreations. emptyDir lives only for the pod's lifecycle and is unsuitable for durable data.

Principles:

- Each InfluxDB 1.x/2.x instance gets a PVC for its entire data root or all configured data/WAL/metadata paths.
- InfluxDB 3 uses a PVC for data-dir when using the file object store; remote object stores use a bucket/container for data persistence.
- Use StatefulSet volumeClaimTemplates so each ordinal gets its own PVC.
- Set runAsUser, runAsGroup, or fsGroup to match the actual image UID/GID and CSI driver behavior.
- If using an initContainer to adjust ownership, run it only against that pod's PVC; verify the storage class supports chown/POSIX permissions.
- Do not assume fsGroup recursively fixes ownership on every CSI driver. Test the actual volume plugin behavior.

Skeleton StatefulSet example for a single InfluxDB 3 file object store node:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: influxdb3-core
spec:
  serviceName: influxdb3-core
  replicas: 1
  selector:
    matchLabels:
      app: influxdb3-core
  template:
    metadata:
      labels:
        app: influxdb3-core
    spec:
      terminationGracePeriodSeconds: 300
      containers:
        - name: influxdb3
          image: influxdb:3.12.3-core
          args:
            - influxdb3
            - serve
            - --node-id=node0
            - --object-store=file
            - --data-dir=/var/lib/influxdb3/data
          volumeMounts:
            - name: data
              mountPath: /var/lib/influxdb3/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 100Gi
~~~

This is an illustrative single-replica skeleton, omitting real-world Services, Secrets, tokens, TLS, resource requests/limits, and storage classes. node0 must stay consistent across pod restarts; in a multi-replica StatefulSet, derive unique node IDs from the ordinal/pod name rather than sharing one node ID across pods.

## 4. File Permissions on Linux, Containers, and Windows

### 4.1. Required Permissions

The InfluxDB process needs:

- Execute (`x`) permission on all parent directories to traverse to the data path.
- Read permission on existing files when reopening TSM, WAL, metadata, or catalogs.
- Write and create permissions in data/WAL/metadata directories.
- Rename/unlink permissions when the engine snapshots, compacts, or rotates files.
- Write permission on the plugin directory if the processing engine needs to install/update plugins.

Grant permissions only to the required service account or group. Never use chmod 777 to work around permission errors; it exposes data to all users and masks the root cause.

### 4.2. InfluxDB 1.x Package

The Linux package creates the influxdb user/group. Directory modes listed in the file-system layout documentation serve as a baseline:

| Directory | Reference Mode | Purpose |
| --- | --- | --- |
| /var/lib/influxdb/ | 755 | Root directory |
| data/ | 755 | TSM files |
| meta/ | 755 | Metastore |
| wal/ | 700 | WAL, accessible only to service account |

Ownership must belong to the user/group running influxd, typically influxdb:influxdb for package installs. Example creating custom directories:

~~~bash
sudo install -d -o influxdb -g influxdb -m 0755 /srv/influxdb/data
sudo install -d -o influxdb -g influxdb -m 0755 /srv/influxdb/meta
sudo install -d -o influxdb -g influxdb -m 0700 /srv/influxdb/wal

sudo -u influxdb test -r /srv/influxdb/data
sudo -u influxdb test -w /srv/influxdb/data
sudo -u influxdb test -w /srv/influxdb/meta
sudo -u influxdb test -w /srv/influxdb/wal
~~~

These modes are v1 layout baselines and do not replace internal security policies. When using custom filesystem paths, grant access to the exact account running the service.

### 4.3. InfluxDB 2.x

InfluxDB 2.x recommends that the data directory not be world-readable. Installation guides recommend umask 0027 so newly created files do not grant read access to all users; for example, the home data directory uses mode 0750.

Example:

~~~bash
chmod 0750 "$HOME/.influxdbv2"
~~~

When running via systemd, configure umask in a service override if appropriate:

~~~ini
[Service]
UMask=0027
~~~

Do not change ownership to an arbitrary user if the systemd service runs under a different account. Inspect the unit and running process before making changes:

~~~bash
systemctl show influxdb -p User -p Group -p UMask
ps -o pid,user,group,args -C influxd
~~~

### 4.4. InfluxDB 3 Docker Image

Core and Enterprise Docker images run as a non-root user with UID/GID 1500:1500. Set permissions on data and plugin directories before starting the container. Never run the database as root just to avoid permission issues.

If a volume was copied from a host or older image, inspect ownership across the entire data root. Only run chown -R while the container is stopped and against the exact target volume; on large datasets, this operation can take a long time and generate heavy I/O. Never run recursive chown on a volume actively being written by the server.

### 4.5. InfluxDB 3 Package and Systemd Sandboxing

DEB/RPM installs of InfluxDB 3 Core/Enterprise ship with systemd units featuring security sandboxing. Default Linux configurations place the data directory under /var/lib/influxdb3/ and the plugin directory under /var/lib/influxdb3/plugins.

Before changing paths:

~~~bash
systemctl cat influxdb3-core
systemctl show influxdb3-core
~~~

Inspect user/group, environment, ReadWritePaths, filesystem restrictions, and writable allowed paths. Moving data-dir or plugin-dir outside sandbox-permitted paths can cause write denials even when UNIX ownership is correct. Update the unit override per the hardening guide for your installed version; do not disable the entire sandbox just to bypass a path error.

### 4.6. Windows ACLs

On Windows, grant Modify permissions to the Windows service account on the data, WAL, and metadata directories. A service's USERPROFILE path may differ from an interactive login user's; for production services, use absolute data paths and verify the account in the service's Log On tab.

Example granting Modify to a verified service account:

~~~powershell
icacls "D:\InfluxDB\data" /grant "HOST\svc-influxdb:(OI)(CI)M"
icacls "D:\InfluxDB\wal" /grant "HOST\svc-influxdb:(OI)(CI)M"
icacls "D:\InfluxDB\meta" /grant "HOST\svc-influxdb:(OI)(CI)M"
~~~

Replace HOST\svc-influxdb with the actual account. (OI)(CI) propagates inherited permissions to files and subdirectories; apply it only to the intended data roots.

## 5. Verifying Mounts and Permissions Before Startup

### 5.1. Verify Paths

On Linux:

~~~bash
findmnt /srv/influxdb
df -h /srv/influxdb
df -i /srv/influxdb
namei -l /srv/influxdb/data
stat -c '%U:%G %a %n' /srv/influxdb /srv/influxdb/data
~~~

With Docker:

~~~bash
docker inspect influxdb3-core --format '{{json .Mounts}}'
docker inspect influxdb3-core --format '{{.Config.User}}'
~~~

With Kubernetes:

~~~bash
kubectl get pod -o wide
kubectl describe pod influxdb3-core-0
kubectl get pvc
kubectl describe pvc data-influxdb3-core-0
~~~

Confirm the host path/PVC is mounted at the right location rather than an unintended empty directory. A bind mount onto a path that already contains data inside an image hides the image's contents at that path; verify mount sources before starting.

### 5.2. Test Permissions Under the Exact Process Identity

v1 package example:

~~~bash
sudo -u influxdb test -r /var/lib/influxdb/data
sudo -u influxdb test -w /var/lib/influxdb/data
sudo -u influxdb test -w /var/lib/influxdb/wal
~~~

Container example:

~~~bash
docker run --rm --user 1500:1500 \
  --volume "$HOME/.influxdb3/core/data:/data" \
  --entrypoint sh influxdb:3.12.3-core \
  -c 'test -r /data && test -w /data'
~~~

If the command exits non-zero, resolve ownership, mode, ACLs, read-only mounts, or storage policies before starting the server. Do not test as root and assume the service user also has write access.

### 5.3. Verify No Two Processes Use the Same Data Path

Only one process may write to a local data directory/TSM engine directory at a time. Before starting a new container or switching services:

~~~bash
pgrep -a influxd
docker ps --filter name=influx
~~~

If an old process is still running, identify which service/container owns it and stop it gracefully. Never start a new instance against the same volume for a quick test.

## 6. Safe Restarts by Version

### 6.1. InfluxDB 1.x and 2.x

For single-node TSM, use the service manager or send a standard shutdown signal so the process completes stopping. Never delete WAL, data, or metadata files while the service is running.

Linux package example:

```bash
# InfluxDB 1.x and InfluxDB 2.x package service
sudo systemctl stop influxdb
sudo systemctl status influxdb
```

Wait for the service to stop completely and logs to confirm a clean shutdown before swapping binaries, moving volumes, or adjusting paths. After making changes, restart and verify logs, health, buckets/databases, and queries. Official InfluxDB 2.x upgrade docs also require initiating a shutdown and waiting for a clean shutdown before upgrading the binary.

### 6.2. InfluxDB 3 Core

SIGTERM, SIGINT, or Ctrl-C initiates a graceful shutdown. Core:

1. Stops accepting new writes.
2. Flushes the WAL buffer to object storage.
3. Waits for in-progress snapshots to complete.
4. Marks the node stopped in the catalog.

Acknowledged writes are preserved in the WAL; on restart, WAL replay recovers writes not yet included in a snapshot. When restarting, use the exact same node-id, object store, and corresponding data directory/bucket.

With systemd packages:

~~~bash
sudo systemctl stop influxdb3-core
sudo systemctl status influxdb3-core
sudo journalctl --unit influxdb3-core -n 100 --no-pager

sudo systemctl start influxdb3-core
sudo systemctl status influxdb3-core
sudo journalctl --unit influxdb3-core -n 100 --no-pager
~~~

Core lacks Enterprise node-management commands. Use the service manager or graceful signals; never use kill -9 or docker kill.

Since InfluxDB 3.10.6, --shutdown-timeout sets the wait limit for draining active connections during shutdown; the default is 30s. This is a connection drain timeout, distinct from the time systemd/Kubernetes gives the process to complete shutdown. Size both according to workload and observed shutdown durations; do not confuse TimeoutStopSec with --shutdown-timeout.

### 6.3. InfluxDB 3 Enterprise: Restart and Decommission Are Different Operations

To restart a node in place, send SIGTERM, SIGINT, or Ctrl-C. The node stops accepting writes, flushes the WAL buffer to object storage, waits for running snapshots, and transitions to stopped. When restarting, keep the same node ID so the existing instance ID is reused.

Do not call influxdb3 remove node during routine restarts, rolling upgrades, or reschedules. Removal deletes the node's catalog entry and object-store files.

Permanently decommissioning a node follows a different sequence:

1. Run influxdb3 stop node --node-id NODE_ID against the active cluster.
2. Wait for the node to reach stopped status; the command waits up to 5 minutes by default unless overridden.
3. Verify the node state.
4. Only then run influxdb3 remove node --node-id NODE_ID.

stop node drains the WAL tail and writes a final snapshot. Do not kill the process first and then call stop node; a dead process cannot drain remaining WAL data. For routine restarts, send a graceful signal and preserve the node ID.

### 6.4. Docker Stop Timeout

docker stop sends a stop signal to the process and force-kills the container after the timeout expires. Set a wait duration long enough for WAL flushes and snapshots:

~~~bash
docker stop --time 300 influxdb3-core
docker inspect influxdb3-core --format '{{.State.Status}}'
docker start influxdb3-core
docker logs --tail 100 influxdb3-core
~~~

300 seconds is an example; measure actual shutdown duration. Never use docker kill for routine restarts because it bypasses graceful shutdown. When using Compose, configure stop_grace_period rather than relying on the default timeout.

### 6.5. Kubernetes and StatefulSets

Kubernetes sends SIGTERM, waits terminationGracePeriodSeconds, and then sends SIGKILL. The 30-second default may be insufficient if the WAL is large or a snapshot is running. Set the grace period higher than observed shutdown time; for example:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 300
~~~

For Enterprise clusters:

- Use a StatefulSet for stable pod names and map pod names to node-id.
- Do not use a Deployment with randomized pod names for nodes requiring stable identity.
- Use PodDisruptionBudgets to limit simultaneous voluntary disruptions; with the Enterprise chart, configure per node mode and verify behavior when replica count is one.
- Roll each node/mode in the tested deployment order; wait for the old node to stop cleanly and the new node to be running before proceeding.
- Never place influxdb3 remove node in a preStop hook or routine rollout.

After pods start, keep PVCs, node IDs, and object-store configurations intact. If new PVCs or new node IDs appear on every rollout, check the StatefulSet, volumeClaimTemplates, and how node IDs are generated.

## 7. Controlled Restart Procedure

Use this procedure for configuration changes, patch updates, host reboots, or container replacements:

1. **Record state:** document version, edition, engine, service/container name, node ID, cluster ID, data path, and object-store config.
2. **Confirm persistence:** check volumes/PVCs or remote object store; verify production data is not on writable layers/emptyDir.
3. **Verify permissions:** check UID/GID, owner, mode, ACLs, and read-write mounts under the exact service identity.
4. **Check resources:** confirm available disk space/inodes and absence of filesystem errors.
5. **Drain/reduce load:** if possible, shift ingest/query traffic or announce maintenance so clients retry/backoff cleanly.
6. **Stop gracefully:** use systemd stop, docker stop with a proper timeout, or an adequately sized Kubernetes termination grace period.
7. **Wait for process exit:** monitor service/container/pod state and logs; do not proceed while still flushing or restart-looping.
8. **Apply change:** edit configs or image tags while the process is stopped. Never change node ID, cluster ID, or mount paths outside a planned migration.
9. **Start up:** start the process with the same storage identity and approved version.
10. **Verify:** check logs, readiness/health, WAL replay, databases/tables, historical queries, and new writes.
11. **Restore traffic:** return traffic only after the node is ready and expected data is queryable.
12. **Document:** log the version, stop duration, replay duration, error logs, and verification results.

For Enterprise multi-node clusters, restart one node at a time and preserve sufficient quorum/capacity per cluster architecture. Never restart all ingest/query/compactor nodes simultaneously without an approved outage plan.

## 8. Troubleshooting Volumes and Permissions

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Data vanishes after container recreation | Volume not mounted; wrong path mounted; writable layer used | docker inspect mounts, data-dir config, check host directory |
| Service reports permission denied | Wrong owner/group, parent missing execute bit, read-only volume | ps, stat, namei -l, findmnt, test write as service user |
| InfluxDB 1.x cannot open series files | Files created manually as root while service runs as influxdb | Check owner under /var/lib/influxdb; fix ownership offline |
| InfluxDB 2.x missing buckets/users/tasks | Mounted only engine/, omitted BoltDB/SQLite | Check bolt-path, sqlite-path, and root mount |
| InfluxDB 3 container exits immediately | Host path not writable by UID/GID 1500; wrong data-dir | Check ownership, mount targets, and container logs |
| systemd reports permission error despite right owner | systemd sandbox blocks writes to new path | systemctl cat/show, inspect ReadWritePaths |
| Restart creates a new node in catalog | Node ID derived from changing hostname/pod name | Pin node-id, use StatefulSet stable identity |
| Pod receives SIGKILL during restart | Grace period shorter than WAL flush time | Increase terminationGracePeriodSeconds, check pod events/logs |
| Prolonged WAL replay | Large WAL tail or unclean prior shutdown | Wait for recovery to finish, check logs and storage latency; do not delete WAL |
| Data path empty after mount | Bind mount masks existing directory or points to wrong host source | Verify mount source/target before starting |

When fixing ownership on existing data, stop the service first. Never delete WAL or TSM files just to get the service to start; doing so can lose uncompacted writes. If storage is corrupted or WAL replay fails, preserve the data copy and follow the backup/recovery runbook for that engine.

## 9. Lab: Persistent Volumes and Graceful Restarts

This lab uses Docker and InfluxDB 3 Core with a file object store. Run it in a test environment.

### Step 1 — Create Persistent Directories

~~~bash
mkdir -p "$HOME/influx-lab/data" "$HOME/influx-lab/plugins"
docker run --rm --user root \
  --volume "$HOME/influx-lab:/var/lib/influxdb3" \
  --entrypoint chown influxdb:3-core \
  1500:1500 /var/lib/influxdb3/data /var/lib/influxdb3/plugins
~~~

### Step 2 — Start with a Fixed Node ID

~~~bash
docker run -d \
  --name influx-lab \
  --publish 127.0.0.1:8181:8181 \
  --volume "$HOME/influx-lab/data:/var/lib/influxdb3/data" \
  --volume "$HOME/influx-lab/plugins:/var/lib/influxdb3/plugins" \
  influxdb:3.12.3-core \
  influxdb3 serve \
  --node-id=lab-node \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data \
  --plugin-dir=/var/lib/influxdb3/plugins
~~~

Create an admin token per Core documentation before allowing access from other networks.

### Step 3 — Write Test Data

Create a database and write several points into a test table. Save a query confirming the data and latest timestamp.

### Step 4 — Inspect Volumes and Permissions

~~~bash
docker inspect influx-lab --format '{{json .Mounts}}'
docker inspect influx-lab --format '{{.Config.User}}'
ls -ld "$HOME/influx-lab" "$HOME/influx-lab/data"
~~~

Verify the server's data path matches the mount target and the process user has write permissions.

### Step 5 — Graceful Restart

~~~bash
docker stop --time 300 influx-lab
docker start influx-lab
docker logs --tail 100 influx-lab
~~~

Keep lab-node, mounts, and object-store configuration unchanged.

### Step 6 — Verify Data

Re-run the query from Step 3, verify historical data, and write an additional point. Confirm the node returns to active state without permission or recovery errors.

### Step 7 — Controlled Volume Loss Test

Do not delete volumes containing real data. Start a second lab container without a volume mount, write test data, and delete/recreate the container to observe that data in the writable layer is not preserved. Compare with the first container using a bind mount.

### Step 8 — Report

Record image version, node ID, volume source/target, UID/GID, directory permissions, shutdown duration, restart duration, and query results before and after restart.

## 10. Production Checklist

- [ ] Identified exact generation: InfluxDB 1.x, 2.x, 3 Core, or 3 Enterprise.
- [ ] Documented all data, WAL, metadata, BoltDB, SQLite, plugin, and config paths requiring persistence.
- [ ] Docker/Kubernetes does not store production data in writable layers or emptyDir.
- [ ] Volumes/PVCs mount the exact paths configured on the server.
- [ ] InfluxDB 1.x persists data, wal, and meta.
- [ ] InfluxDB 2.x persists engine, influxd.bolt, and influxd.sqlite.
- [ ] InfluxDB 3 file object store uses a persistent data-dir; remote object store uses properly configured buckets/containers.
- [ ] Each process has its own data directory; no local engine directory is shared across processes.
- [ ] Service account/container UID/GID has read/write permissions; chmod 777 is never used.
- [ ] Verified parent directory traversal, ACLs, SELinux/AppArmor, and systemd sandboxing.
- [ ] Checked UID/GID 1500:1500 for v1 Docker images; assigned 1500:1500 ownership for v3 images.
- [ ] Restricted data directory permissions and configured proper umask for v2.
- [ ] Node ID and cluster ID remain stable across restarts.
- [ ] Docker stop timeout, systemd TimeoutStopSec, and Kubernetes grace periods exceed actual shutdown durations.
- [ ] Routine restarts use graceful signals/service managers; kill -9 or docker kill are never used.
- [ ] Enterprise decommissioning runs stop node, verifies stopped state, and only then runs remove node.
- [ ] Enterprise Kubernetes deployments use StatefulSets and appropriate disruption policies.
- [ ] Post-restart checks verify logs, WAL replay, health, historical queries, and new writes.
- [ ] Independent backups exist and restore drills have been rehearsed; volumes are not treated as backups.

## 11. Official Documentation for Verification

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): data.dir, wal-dir, meta.dir, and TSM settings.
2. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): data/WAL/metastore paths and directory permissions.
3. [InfluxDB 1 OSS — Docker installation](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/): persistent volumes and UID/GID 1500.
4. [InfluxDB 1 OSS — Troubleshoot systemd errors](https://docs.influxdata.com/influxdb/v1/troubleshooting/systemd/): service user and file ownership errors.
5. [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine, WAL, BoltDB, SQLite, and Docker/package paths.
6. [InfluxDB OSS 2.x — Install InfluxDB](https://docs.influxdata.com/influxdb/v2/install/): systemd service, umask, and data directory permissions.
7. [InfluxDB 3 Core — Set up InfluxDB](https://docs.influxdata.com/influxdb3/core/get-started/setup/): Docker volumes, UID/GID 1500, file/object store, and node ID.
8. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/): Linux config, systemd service, and sandboxing.
9. [InfluxDB 3 Core — Manage node lifecycle](https://docs.influxdata.com/influxdb3/core/admin/node-lifecycle/): graceful shutdown, WAL flush, node ID, and orchestrator timeouts.
10. [InfluxDB 3 Enterprise — Manage node lifecycle](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/): restart vs. removal, final snapshots, StatefulSets, and systemd timeouts.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): shutdown-timeout by version.

**Remember:** InfluxDB 1.x must persist data/WAL/metastore; 2.x must persist engine, BoltDB, and SQLite; 3.x must preserve the file object-store data directory or remote object store, along with node identity and required plugins/configs. Permissions must match the actual process user. Restart with graceful signals, allow sufficient time for WAL flushing, keep node IDs stable, and only decommission Enterprise nodes after executing stop/remove in the proper order.
