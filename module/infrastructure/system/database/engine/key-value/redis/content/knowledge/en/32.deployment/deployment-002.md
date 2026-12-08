# Persistent Volumes, File Permissions, and Container Lifecycle in Redis Deployment

Redis running in a container is still a stateful data processing system. A Redis image can start and return `PONG` immediately, yet after removing and recreating the container, newly written keys can vanish if the persistence directory resides only on the **container's ephemeral writable layer**. Conversely, mounting a volume at `/data` is not enough if Redis writes RDB/AOF files to another directory, the container user lacks permissions to create files, storage fills up, or the pod is stopped before data is persisted.

Three operational questions must therefore be answered simultaneously:

1. **Persistent volumes:** which bytes survive independently of the container/pod lifecycle, where do RDB/AOF files actually reside, and which failure domain does the volume belong to?
2. **File permissions:** which UID/GID does the Redis process run under, does it have permissions to read/write/replace files in the data directory, and who else can access data stored on disk?
3. **Container lifecycle:** during start, restart, SIGTERM, rolling update, node drain, or OOM kill, how does Redis load and persist data, and does the Java application handle the interruption window properly?

This lesson belongs to the **Deployment** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Examples relate to Redis String, Hash, Set, Sorted Set, Streams, TTL, RDB/AOF, cache, replication, Sentinel, Redis Cluster, Java clients, and performance monitoring. Practice instructions are strictly for an **isolated test environment**; arbitrarily stopping production Redis, deleting PVCs, formatting disks, or exposing data ports to the Internet is not permitted.

**Learning objectives**

- Distinguish between container image, writable layer, bind mount, Docker named volume, Kubernetes PersistentVolume/PersistentVolumeClaim, and independent backups.
- Configure `dir`, `dbfilename`, `appendonly`, AOF directory, and mount paths to match how Redis stores data.
- Explain `Permission denied` errors, UID/GID mismatches, `fsGroup`, read-only mounts, disk/inode exhaustion, and their effects on write commands.
- Design Docker Compose and Kubernetes StatefulSet manifests with appropriate volumes, security contexts, lifecycles, and probes.
- Distinguish controlled stop/restart from process crashes, SIGKILL, or node loss; identify limitations of AOF `everysec` and RDB snapshots.
- Verify after restart using **keys/values, types, TTLs, files, and persistence metrics**, not only `PING`.
- Establish runbooks for backup/restore, volume migration, version upgrades, monitoring, and startup failure troubleshooting.

## 1. Why Containers Do Not Automatically Provide Data Durability

A container consists of a read-only image and a writable filesystem layer for the container's lifecycle. Redis can execute `SET` normally even when `/data` resides on this writable layer. However:

- **Restarting the same container** usually preserves the existing writable layer.
- **Removing and recreating a new container** usually loses the previous container's writable layer.
- **Recreating a pod** in Kubernetes creates a new container; the prior container's ephemeral filesystem is not a guaranteed recovery source.
- **Named volumes/PVCs** can outlive container deletion, though this still depends on mounts, storage lifecycle, and deletion policies.
- **Replicas and backups** remain necessary depending on RPO/RTO; a persistent volume does not equal a copy outside disk failure.

```mermaid
flowchart TD
    IMG["Redis container image (read-only)"] --> CTR["Container runtime"]
    CTR --> RW["Writable layer for container lifecycle"]
    CTR --> M["Volume mount /data"]
    RW --> E["Lost when container is removed/recreated"]
    M --> V["Docker named volume or Kubernetes PVC"]
    V --> P["Data survives container replacement, if storage is retained"]
    P --> B["Independent backups and restore tests still needed"]
```

**Note:** "Restart preserves data" in this context refers only to the filesystem layer if it still exists. Redis must still **have persisted the data**: with `appendonly no` and an untaken RDB snapshot, a key just written via `SET` can be lost after a stop even if the volume remains intact.

### 1.1. Two Independent Axes: Storage Lifecycle and Persistence Timing

| Situation | Does the volume remain? | Has Redis saved the latest changes? | Possible outcome |
| --- | --- | --- | --- |
| Container restart, no volume attached | Writable layer may remain | Yes/no depending on config | May reload, but not guaranteed across replacement |
| Container replacement, no volume attached | Old writable layer not kept | Even if files existed in old layer | New container does not see old data |
| Container replacement, with named volume | Usually yes, unless volume is deleted | Yes | Reloads RDB/AOF from volume |
| Container replacement, with named volume | Yes | No | Unpersisted keys are still lost |
| Node/physical disk fails, PVC in same failure domain | May be lost/unavailable | May have been written | Needs HA/backups in another failure domain |
| Both primary and replica receive valid protocol key delete | Volume remains | Deletion may have persisted | Cannot recover old keys using the volume alone |

### 1.2. Volumes Keep Bytes, Not Business Guarantees

A valid `dump.rdb` file can still hold **erroneously written state**. An AOF on a volume can still record a protocol-valid yet regrettable `DEL` command. To roll back to a pre-incident state, you need **independent backups with recovery points and retention**.

## 2. How Does Redis Store Data on Disk?

Redis serves its dataset primarily from RAM. Persistence writes state/operations to storage so it can be reloaded after a restart per configuration. Two main mechanism families:

- **RDB (Redis Database snapshot):** saves a point-in-time snapshot of the dataset; triggered via `save` schedule or `BGSAVE`. A write occurring after a snapshot may not yet be in the RDB.
- **AOF (Append Only File):** logs mutating dataset operations for recovery. Sync speed to storage depends on `appendfsync` and OS/storage behavior.
- Both can be enabled together. When AOF is enabled and valid, Redis typically prioritizes loading AOF to recover data according to the corresponding persistence design; verify against actual version and logs.

### 2.1. Core Parameters

```conf
# Illustrative configuration, do not treat directly as production configuration.
dir /data
dbfilename dump.rdb

appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
appendfsync everysec

# Snapshot thresholds by time and change count, example.
save 900 1
save 300 10
save 60 10000
```

Meanings:

| Parameter | Question |
| --- | --- |
| `dir /data` | Relative to which directory does Redis write persistence data? |
| `dbfilename` | What is the name of the RDB snapshot? |
| `appendonly yes` | Is AOF enabled? |
| `appendfilename` | Base name for AOF depending on Redis mechanism/version |
| `appenddirname` | Directory holding AOF parts in versions supporting multi-part AOF |
| `appendfsync everysec` | Redis attempts to sync AOF roughly every second, subject to crash/storage caveats |
| `save ...` | RDB snapshot schedule conditions; does not mean a snapshot runs after every SET |

**Compatibility:** exact names/semantics, especially `appenddirname` and multi-part AOF handling, depend on the Redis version. Implementation examples should check `redis-server --version` and `redis-cli CONFIG GET ...` on a **pinned** image.

### 2.2. The Mounted Directory Must Match `dir`

If you mount a volume at `/data` but configure:

```conf
dir /var/lib/redis
```

then snapshots/AOF may live in `/var/lib/redis` — **not retained in the `/data` volume** unless separately mounted. The deployment then looks like it has persistent storage while data goes elsewhere.

Check at runtime:

```bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appenddirname
redis-cli INFO persistence
```

Some managed Redis/ACLs disallow `CONFIG GET`. Use permitted configuration views and logs instead of escalating privileges to inspect.

## 3. Distinguishing Docker Named Volumes, Bind Mounts, and tmpfs

| Storage option | Example | When appropriate | Risks |
| --- | --- | --- | --- |
| **Named volume** | `redis-data:/data` | Container data that must persist across container replacement | Easy to delete accidentally with `docker compose down -v` or `docker volume rm` |
| **Bind mount** | `./redis-data:/data` | Need explicit host path, external backup/management workflow | UID/GID/SELinux permissions, wrong path, host file permissions |
| **tmpfs** | RAM mount at path | Ephemeral scratch/temp data needing no durability | Lost on restart/power loss; never use for RDB/AOF needing retention |
| **Container writable layer** | No mount | Throwaway labs, self-rebuilding cache, no recovery needed | Lost when container is removed/recreated |
| **Kubernetes PVC** | `volumeClaimTemplates` / `persistentVolumeClaim` | Stateful pods needing persistence across rescheduling | ReclaimPolicy, zone affinity, access modes, provisioning risks |

### 3.1. What Advantages Do Named Volumes Have?

Docker manages storage location and lifecycle independently from the container, allowing image/container replacement while keeping the data directory. However, the volume typically remains on **a single host/storage backend** and can be lost if the host/volume fails. It does not automatically provide cross-region copies, immutable versions, or verified restore capability.

### 3.2. Bind Mounts Require Checking the Host Path

```bash
mkdir -p ./redis-data
```

In Docker on Linux, you can use a bind mount:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/redis-data",dst=/data \
  redis:7.4 redis-server --dir /data --appendonly yes
```

This is illustrative POSIX shell syntax; on Windows PowerShell, macOS Docker Desktop, or remote Docker hosts, path/UID handling and mount sharing may differ. **Do not use `--rm` to test volume deletion**: it deletes the container without automatically deleting the host bind directory, though misconfiguring the path can still cause state loss.

### 3.3. Avoid Unintentionally Creating the Wrong Bind Directory

With short `-v /path:/data` syntax, Docker can create a host directory if the path does not exist; `--mount type=bind` usually surfaces missing-path errors earlier. In runbooks, verify exact path/case/host before starting instead of auto-creating an empty directory and concluding "Redis lost data."

## 4. Foundational Lab: Docker Named Volume and AOF

Run only on an **isolated** Docker host/VM you are authorized to manage, never attached to production Redis. In this example, dedicated container/volume names avoid collisions:

```bash
docker volume create redis-deploy-002-data

docker run -d --name redis-deploy-002 \
  -p 127.0.0.1:16379:6379 \
  --mount type=volume,src=redis-deploy-002-data,dst=/data \
  redis:7.4 redis-server \
    --dir /data \
    --appendonly yes \
    --appendfsync everysec \
    --save 900 1
```

`redis:7.4` is an illustrative lab image, **not necessarily the default latest Redis version**. In production, use an approved image version/digest from a trusted registry and verify compatibility.

### 4.1. Writing Diverse Data Types

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 SET lab:deploy:002:state READY
redis-cli -p 16379 HSET lab:deploy:002:cart count 3 amount 150000
redis-cli -p 16379 SADD lab:deploy:002:tags hot durable
redis-cli -p 16379 ZADD lab:deploy:002:scores 10 alice
redis-cli -p 16379 XADD lab:deploy:002:events '*' type CREATED id 42
redis-cli -p 16379 INFO persistence
```

These commands perform real writes against the **running lab Redis**, not read-only illustrations. Do not run them verbatim on production.

### 4.2. Verifying Redis Writes to the Mount

```bash
docker inspect redis-deploy-002
docker volume inspect redis-deploy-002-data
docker exec redis-deploy-002 redis-cli CONFIG GET dir
docker exec redis-deploy-002 redis-cli CONFIG GET appendonly
docker exec redis-deploy-002 redis-cli INFO persistence
```

There is no need to access Docker's internal host volume path directly to confirm the mount; mount metadata, config, and restart/recreate tests matter more.

### 4.3. Testing Container Replacement While Keeping the Volume

```bash
# Controlled stop, waiting for Redis to finish shutting down.
docker stop -t 60 redis-deploy-002
docker rm redis-deploy-002

# Create a new container with the SAME existing volume.
docker run -d --name redis-deploy-002 \
  -p 127.0.0.1:16379:6379 \
  --mount type=volume,src=redis-deploy-002-data,dst=/data \
  redis:7.4 redis-server \
    --dir /data --appendonly yes --appendfsync everysec --save 900 1

redis-cli -p 16379 GET lab:deploy:002:state
redis-cli -p 16379 HGETALL lab:deploy:002:cart
redis-cli -p 16379 XLEN lab:deploy:002:events
```

If `GET` returns `READY` and the structures remain intact, the lab proves **persistence files were created and can be reloaded by a new container with matching config**. One successful run does not prove RPO=0 across every crash type.

### 4.4. Do Not Delete the Named Volume When Cleaning Up the Container

```bash
docker stop -t 60 redis-deploy-002
docker rm redis-deploy-002
docker volume inspect redis-deploy-002-data
```

After removing the container, the volume can still exist. **Only when certain the lab data is no longer needed** should an authorized operator consider deleting the exact named volume. Never put `docker volume rm` or `docker compose down -v` into production reset runbooks.

## 5. RDB and AOF on Volumes: Two Different Stories

### 5.1. RDB Alone Can Lose Recent Writes

If a container is configured with `appendonly no` and periodic snapshots, a `SET` right before a crash may not yet be in the RDB. The volume remains intact, yet the latest RDB is older.

```text
12:00:00   RDB snapshot succeeds
12:03:00   SET order:42 PAID
12:03:01   Container killed/crashes before next BGSAVE
12:04:00   Redis restarts from 12:00 RDB
           -> write at 12:03 may not exist
```

Never claim "having a PVC means keys cannot be lost" without understanding persistence/RPO.

### 5.2. AOF `everysec` Is Not an fsync of Every Command

`appendfsync everysec` aims to sync the AOF roughly every second during normal operation. OS/storage crashes, fsync latency, and workload conditions can make the amount of unpersisted data differ from expectations. It is a **trade-off** between performance and data loss risk, not a zero-data-loss guarantee.

Common modes:

| Policy | Idea | Trade-off |
| --- | --- | --- |
| `appendfsync always` | Attempts fsync on every suitable write cycle | Higher I/O and latency cost; still does not replace general fault protection |
| `appendfsync everysec` | Periodic fsync | Common balance between throughput and durability |
| `appendfsync no` | Leaves flush timing largely to the OS | Higher risk of losing writes after a crash |

### 5.3. Multi-Part AOF Requires the Entire Consistent Set of Artifacts

Redis 7.x can use multiple AOF files (base, incremental, and manifest) under the AOF directory. A backup job that copies only `appendonly.aof` out of old habit **can miss data**. Never arbitrarily copy live files while Redis is writing/rewriting; create a consistent snapshot or use a verified backup procedure.

### 5.4. AOF Rewrite and RDB BGSAVE Need Headroom

`BGREWRITEAOF`/`BGSAVE` can use fork and copy-on-write, causing I/O spikes and temporarily increasing RSS/disk usage. A volume large enough for the current dataset may be insufficient for rewrites or temporary files. Monitor space, inodes, fsync, CPU, memory headroom, and backup upload speed.

## 6. File Permissions: UID/GID Is the Identity the Kernel Checks

The Redis server must have permissions to read/write the `dir` directory, create RDB/AOF files, and create/rename/replace files per workflow. Linux permissions rely not on **display usernames** but on **UID/GID and mode bits/ACLs/SELinux contexts**.

Example:

```text
Host directory:
  owner uid=1000, gid=1000
  mode=0700

Redis process in container:
  uid=999, gid=999 (ILLUSTRATIVE ONLY, not a fixed UID)

Result:
  Redis may be denied permission to write to /data
```

**Do not hardcode UID 999** from another image/tag. UIDs can change depending on the image, build, security context, or platform arbitrary-UID rules.

### 6.1. Checking Actual UID/GID

On a lab container with a shell/`id`:

```bash
docker exec redis-deploy-002 id
docker exec redis-deploy-002 redis-cli CONFIG GET dir
```

On an authorized Linux host:

```bash
ls -ldn ./redis-data
stat ./redis-data
```

If a minimal image lacks a shell/`id`, rely on securityContext, image metadata, and approved observability metrics; do not install extra tools directly into production images just to debug.

### 6.2. What Directory Permissions Does Redis Need?

Writing file contents alone is not enough. To create, rename, replace RDB/AOF files, and delete temp files, the process needs **appropriate permissions on parent and child directories**. File permissions may look right while a parent directory blocks traversal, resulting in `Permission denied`.

### 6.3. Do Not "Fix" Errors with `chmod 777`

```bash
# DO NOT use as a default measure:
chmod -R 777 ./redis-data
```

Overly broad permissions let other processes/users on the same host read or modify RDB/AOF files, which may contain PII and secrets. Fix the exact owner/group, mount options, `fsGroup`, SELinux labels, and least-privilege permissions after evaluating the OS/platform.

### 6.4. Read-Only Mounts Are Unsuitable for Persisted Data

If `/data` is mounted read-only while Redis has RDB/AOF enabled, writes to the in-memory dataset may temporarily succeed, yet persistence cannot create/replace files, or Redis triggers policies blocking writes when background saves fail. Distinguish **filesystem read-only** from a read-only Redis ACL user.

## 7. File Permissions Do Not Replace Backup Security

Even if Redis runs under a non-root UID and `/data` has minimal permissions, parties with access to the host, CSI backend, snapshot store, or backup account can still read the files.

- Redis RDB/AOF files can contain sensitive keys/values.
- Client TLS does not automatically encrypt files on a volume.
- PVC snapshots can produce dataset copies outside Redis ACLs.
- Backup jobs need dedicated IAM/secrets and restricted delete/restore rights.
- Internal Redis users are not the same principals authorized at the cloud storage layer.

Protect **network paths, file storage, volume snapshots, backup artifacts, and operator permissions** as separate trust boundaries.

## 8. Running Non-Root and Rootless Containers

Running the Redis process as non-root reduces the risk of certain runtime incidents. However, this only works when the image, mounts, and writable directories **are all compatible with the chosen UID/GID**.

### 8.1. Permissions with Docker Bind Mounts

A typical scenario:

1. An admin creates `/srv/redis-data` on the host owned by root with mode 0700.
2. The Redis process in the container runs under a non-root UID.
3. It bind-mounts into `/data`.
4. Redis starts up but cannot write AOF/RDB files.

The proper fix is determining the workload's UID/GID, delegating directory ownership in a controlled way, testing on staging, and applying the principle of least privilege. Never change ownership of **all** of `/srv` or mount shared volumes holding other applications' data.

### 8.2. Rootless Docker Differs from a Non-Root Redis Process

**Rootless Docker** changes the privilege model of the daemon/container runtime. A **non-root Redis process** restricts the UID inside the container. Both choices are related yet not identical; host UID mapping and mount capabilities can differ. Test on the exact target runtime environment.

### 8.3. `readOnlyRootFilesystem` and `/data`

In Kubernetes, `readOnlyRootFilesystem: true` can be used when the image/config does not need to write to the root filesystem, while mounting `/data` writable and providing other writable paths if Redis/entrypoint needs them. Never enable the flag without testing:

- Does Redis create temp/rewrite files outside `/data`?
- Are TLS/ACL configs/secrets on read-only mounts?
- Does an entrypoint script try to change ownership at container start?
- Do logs go to stdout/stderr or attempt to write into a non-writable directory?

## 9. Docker Compose: Preserving Volumes Across Container Recreation

A Compose lab template can make the data dir, AOF, and lifecycle explicit:

```yaml
services:
  redis:
    image: redis:7.4
    container_name: redis-deploy-002-compose
    command:
      - redis-server
      - --dir
      - /data
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
      - --save
      - "900"
      - "1"
    ports:
      - "127.0.0.1:16379:6379"
    volumes:
      - redis_deploy_data:/data
    stop_grace_period: 60s
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 10s
      timeout: 3s
      retries: 5

volumes:
  redis_deploy_data:
```

**This is a lab sample, not a complete production deployment**: it lacks TLS/ACL, network segmentation, quotas, or monitoring, and `redis-cli PING` is only a basic health check.

### 9.1. Easily Confused Compose Command Behaviors

| Operation | Common effect |
| --- | --- |
| `docker compose up -d` | Starts service; may recreate container if config/image changed |
| `docker compose restart redis` | Restarts service container; typically preserves named volumes |
| `docker compose stop redis` | Stops container, retaining associated resources |
| `docker compose down` | Removes project containers/networks; typically keeps named volumes |
| `docker compose down -v` | **Can delete project named volumes** and cause data loss |
| `docker volume rm ...` | Deletes specified volume if allowed; destructive data operation |

In all cases, inspect the **actual** Compose project/volume names so you do not mix up data. Never run `down -v` as a routine cleanup habit in production.

### 9.2. Swapping Images Is Not Equivalent to a Backup

A Compose file specifying `image: redis:7.4` may be updated to another image during deployment. The volume remains, yet **data/RDB/AOF compatibility, modules, ACLs, config, and Java clients** must be tested beforehand. Rolling back to an old binary does not automatically guarantee it can read a newer persistence format.

## 10. Path During Controlled Container Shutdown

In container environments, the runtime typically sends **SIGTERM** to PID 1, waits for the grace period, and may then send **SIGKILL** if the process has not exited.

```mermaid
sequenceDiagram
    participant O as Orchestrator/Docker
    participant R as Redis process (PID 1)
    participant F as Persistent volume
    participant C as Java client
    O->>R: SIGTERM
    Note over R: Redis performs shutdown per config/state
    R->>F: Finishes relevant persistence work if possible
    R-->>O: Process exit
    O-->>C: Endpoint stops accepting commands
    Note over C: Reconnect/backoff/topology refresh
```

**Distinguish clearly:** Redis may attempt to complete persistence tasks during normal shutdown depending on configuration, yet **cannot guarantee** all writes/backups are safe if the grace period expires, the disk fails, or SIGKILL arrives. Measure how long Redis needs to shut down on your real dataset instead of assuming 10 seconds is always enough.

### 10.1. PID 1 Must Receive the Signal

Incorrect shell-form entrypoints can leave the shell as PID 1 without forwarding signals properly. Prefer exec-form commands or an entrypoint using `exec redis-server ...` so Redis receives SIGTERM.

### 10.2. When Is Redis Killed Before Flushing?

- Grace period is too short.
- Background persistence is taking long and disk I/O is saturated.
- Process/container is OOM-killed.
- Host/container runtime loses power or crashes.
- Volume/network storage becomes unresponsive.
- Shutdown/persistence configuration intentionally skips snapshots.

**The grace period is a shutdown time budget**, not an RPO=0 guarantee.

### 10.3. Java May See an `UNKNOWN` Outcome

If Java sends `INCR`/`XADD` and the connection drops while Redis is shutting down, a client receiving no reply **does not know whether the command executed**. Do not blindly retry operations with side effects; use idempotency/operation IDs and reconciliation.

## 11. SIGKILL, OOM Kill, and Container Crashes Differ from Graceful Stops

| Scenario | Valid shutdown signal/procedure? | Risks |
| --- | --- | --- |
| Docker stop with sufficient grace period | Possibly | Must verify Redis exited and persistence completed |
| Kubernetes Pod termination with grace period | Possibly | Endpoint draining, preStop, and PID 1 must coordinate |
| `kill -9` / SIGKILL | No | Only previously persisted data remains |
| Container killed by kernel OOM killer | Not guaranteed | Loses un-fsynced changes, service disruption |
| Node/VM power loss | No | Depends on fsync, storage, and RPO |
| Volume detached / IO error | Even normal stop may fail | RDB/AOF cannot be written or restart fails |

### 11.1. Docker Stop Timeout Should Not Be Chosen Arbitrarily

With large Redis datasets, varying RDB/AOF settings, and different disk speeds, graceful shutdown duration varies significantly. Set timeouts based on **measured shutdown times in staging**, rather than copying a number by gut feel.

### 11.2. Do Not Try to Rescue Data by Deleting and Recreating the Container

When Redis hits AOF corruption or `Permission denied`, deleting the container and spinning up a new one with an empty volume can hide the root cause and destroy recovery options. Before acting, capture metadata/logs and preserve the volume/backups per runbook.

## 12. Health Checks: `PING` Is Not Enough for Readiness

`PING` returning `PONG` signals that the Redis process/protocol is responsive. However, the application may still not be ready:

- The node is a replica and the service requires writes.
- The replica has not finished syncing or lag exceeds budget.
- Redis Cluster lacks slot coverage or clients have not updated topology.
- Redis is loading its dataset, or required modules/functions/indexes are not ready.
- The application's ACL user lacks permissions for needed commands/keys.
- Redis accepts connections, yet writes fail with OOM or persistence errors.

### 12.1. Liveness, Startup, and Readiness

| Probe | Purpose | What not to do |
| --- | --- | --- |
| Startup probe | Give Redis time to load large RDB/AOF before liveness acts | Restart repeatedly while recovery needs time |
| Liveness probe | Detect severely stuck processes | Run CPU-heavy or dataset-mutating commands |
| Readiness probe | Receive traffic only when role/data/sync/topology match | Rely solely on PONG for critical write services |

### 12.2. TCP Probes Are Even Weaker Than Authenticated Redis `PING`

An open TCP socket **does not** prove TLS/ACL/Redis commands work. If K8s probes only check TCP, treat that as basic connectivity; combine it with separate monitoring/driver readiness when stronger guarantees are required.

## 13. Disk Capacity, Inodes, and fsync Latency

Persistent volumes have capacity and inode/file limits. Redis can fail to write snapshots/AOF when:

- **Disk full:** `No space left on device`.
- **Inodes exhausted:** free bytes remain, yet no new files can be created.
- **Read-only filesystem:** storage backend remounted read-only or mounted incorrectly.
- **Permission denied:** wrong UID/GID/mode/SELinux.
- **Slow disk I/O:** `fsync` or rewrites spike latency.
- **PVC detached:** volume cannot mount after node failover.
- **Quota/project limits:** limits lower than total device capacity.

### 13.1. Redis Indicators When Persistence Fails

```bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO stats
```

Watch version-appropriate fields such as `rdb_last_bgsave_status`, `aof_last_write_status`, `aof_last_bgrewrite_status`, `aof_rewrite_in_progress`, and Redis logs.

### 13.2. `stop-writes-on-bgsave-error`

Redis has the `stop-writes-on-bgsave-error` setting governing **rejecting writes that modify the dataset** when RDB snapshots fail under applicable conditions. This prevents the system from continuing to accept writes without expected durability, though it does not apply identically across all AOF/RDB configurations.

Do not disable this option just to make APIs report success again while the disk is failing without evaluating data-loss consequences. Fix the persistence root cause and restore monitoring/backups.

## 14. Container Memory Cgroups and `maxmemory` Need Headroom

Docker/Kubernetes can set container-level RAM limits; Redis has engine-level `maxmemory`. The two limits **are not the same**.

```text
Container memory limit  : e.g., 1 GiB
Redis maxmemory         : e.g., 650 MiB
Remaining margin        : runtime, fragmentation, clients,
                          replication buffers, fork/COW, system
```

These numbers are illustrative only, **not a recommended default ratio**. Headroom must reflect dataset, snapshot frequency, write rate, client buffers, modules, kernel/cgroup metrics, and load tests.

### 14.1. Redis Eviction Cannot Save Against Every Kind of OOM

`allkeys-lru` can reclaim keys under `maxmemory` pressure, yet it does not eliminate **all RSS/process allocations**. Redis can still be killed by the OOM killer while applying its eviction policy—for example due to copy-on-write, buffers, or other memory pressure.

### 14.2. Measure Per-Node Memory in Cluster

A Redis Cluster may have large total RAM, yet a single hot primary can still OOM. Storage/PVCs and memory limits are also **per pod/node**, not pooled to save one shard automatically. Resharding requires planning; you cannot simply shift slots to recover once a node can no longer write without evaluating topology.

## 15. Volume Lifecycle Differs from Container Lifecycle

```mermaid
flowchart TD
    CREATE["Create volume / PVC"] --> ATTACH["Mount to container/pod"]
    ATTACH --> RUN["Redis runs, saves persistence"]
    RUN --> STOP["Container stops/recreates"]
    STOP --> KEEP{"Is volume retained?"}
    KEEP -->|"Yes"| ATTACH
    KEEP -->|"No"| LOSS["Data on volume may be lost"]
    RUN --> BK["Independent snapshot backup"]
    BK --> STORE["Storage / retention / restore test"]
    STORE --> RECV["Recover if volume is lost/corrupted"]
```

### 15.1. Operations Have Different Effects

- `docker restart`: affects the process/container; does not implicitly delete named volumes.
- `docker rm`: removes the container; does not implicitly delete named volumes.
- `docker volume rm`: deletes the volume and its data when permitted.
- `docker compose down -v`: can delete named volumes defined by the project.
- Deleting a Kubernetes Pod: does not implicitly delete independently managed PVCs.
- Deleting a Kubernetes PVC: may lead to **deleting the PV/storage** depending on reclaim policy and storage provider.
- Changing StorageClass/volume type: does not automatically migrate old data to a new volume.

### 15.2. Resource Names Matter Greatly

Compose project names and StatefulSet ordinals/names determine which volume/PVC gets mounted. A deployment can accidentally start Redis with a **fresh empty volume** after renaming a resource, even though the old volume still sits elsewhere. Before upgrading/renaming, record exact identities and mappings.

## 16. Foundations for Kubernetes: PV, PVC, StorageClass

Kubernetes has these layers:

| Concept | Role | Notes |
| --- | --- | --- |
| `PersistentVolume` (PV) | Object representing storage resource | Has capacity, access mode, reclaim policy, node affinity |
| `PersistentVolumeClaim` (PVC) | Workload storage request | Binds to a PV or provisions via StorageClass |
| `StorageClass` | Describes provisioning/storage policy | Performance, zone, expansion, reclaim defaults vary by provider |
| CSI driver | Storage backend integration | Must test mount, snapshot, resize, and permissions |
| `volumeClaimTemplates` | Creates separate PVC per StatefulSet ordinal | Naming and retention policy matter |
| `VolumeSnapshot` | Snapshot via CSI API when supported | Does not guarantee application consistency/independent backup alone |

### 16.1. `ReadWriteOnce` Does Not Always Mean Strictly One Pod

`ReadWriteOnce` (RWO) normally restricts read-write mounting to a single **node**, not always guaranteeing strictly one pod uses the volume. `ReadWriteOncePod` (when supported) has stronger single-pod exclusivity semantics. Evaluate your CSI driver/version and Redis deployment to prevent **two Redis processes from mutating the same data directory**.

### 16.2. PV `reclaimPolicy` and PVC Retention Are Two Layers

- `persistentVolumeReclaimPolicy` such as `Delete` or `Retain` governs the backend volume's fate after a PVC is deleted/released.
- StatefulSets can define `persistentVolumeClaimRetentionPolicy` depending on Kubernetes version, governing template PVC deletion when the StatefulSet is deleted or scaled down.
- A `Retain` policy does not preserve data if an admin deletes the backend disk directly.

Do not assume "using a StatefulSet means PVCs are never deleted." Verify policies **in the real environment**.

## 17. StatefulSet Instead of Deployment When Redis Needs Stable Identity

A standalone Redis with a PVC can still run via a carefully designed Deployment, yet StatefulSet is usually preferable when you need:

- Stable pod names by ordinal.
- Each pod/ordinal having its own PVC.
- Ordered creation/deletion suited to stateful topologies.
- DNS/service discovery bindings per node.
- Controlled volume attach/detach workflows during rescheduling.

```text
redis-0 --> data-redis-0 (dedicated PVC)
redis-1 --> data-redis-1 (dedicated PVC)
redis-2 --> data-redis-2 (dedicated PVC)
```

**Do not assume three pods in a StatefulSet mean Redis replication is active.** Redis replication, Sentinel, Cluster slot ownership, ACL/TLS, and readiness must be configured separately. Do not just raise `replicas: 3` and have three processes share one directory or treat them as a cluster.

## 18. Why Not Share One Writable PVC Across Multiple Redis Primaries?

If Redis A and Redis B both write `dump.rdb`/AOF in the same directory, temp files, manifests, and rename operations will collide. Redis is **not** designed as a shared-disk database where two primaries coordinate over one RWX data directory.

```text
WRONG:
  Pod redis-A ---> RWX PVC /data <--- Pod redis-B
  (both redis-server processes write the same persistence files)

CORRECT IN PRINCIPLE:
  Pod redis-A ---> PVC-A /data
  Pod redis-B ---> PVC-B /data
  Redis replication/Cluster protocol manages copying/consistency
```

If multiple replicas are needed, each Redis process must have independent storage per topology and replication protocol; never share one PVC to "save" storage.

## 19. Sample ConfigMap, Service, and StatefulSet with PVC

The example below illustrates **one standalone Redis** running with its own PVC and configuration from a ConfigMap. Do not deploy this verbatim to production: it omits TLS/NetworkPolicy, external secret management, backup policies, HA, and business readiness probes.

**Prerequisites:** the namespace exists; a default StorageClass supporting PVCs exists; a Secret named `redis-deploy-002-acl` with key `users.acl` has been securely created; image/UID/GID and mount permissions have been verified on a test cluster.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-deploy-002-config
data:
  redis.conf: |
    port 6379
    bind 0.0.0.0
    protected-mode yes
    dir /data
    dbfilename dump.rdb
    appendonly yes
    appendfsync everysec
    save 900 1
    aclfile /run/redis-acl/users.acl
---
apiVersion: v1
kind: Service
metadata:
  name: redis-deploy-002-headless
spec:
  clusterIP: None
  selector:
    app: redis-deploy-002
  ports:
    - name: redis
      port: 6379
      targetPort: redis
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis-deploy-002
spec:
  serviceName: redis-deploy-002-headless
  replicas: 1
  selector:
    matchLabels:
      app: redis-deploy-002
  template:
    metadata:
      labels:
        app: redis-deploy-002
    spec:
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: redis
          image: redis:7.4
          command: ["redis-server"]
          args: ["/etc/redis/redis.conf"]
          ports:
            - name: redis
              containerPort: 6379
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            tcpSocket:
              port: redis
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            tcpSocket:
              port: redis
            periodSeconds: 5
          livenessProbe:
            tcpSocket:
              port: redis
            periodSeconds: 10
          volumeMounts:
            - name: data
              mountPath: /data
            - name: config
              mountPath: /etc/redis
              readOnly: true
            - name: acl
              mountPath: /run/redis-acl
              readOnly: true
            - name: temp
              mountPath: /tmp
      volumes:
        - name: config
          configMap:
            name: redis-deploy-002-config
        - name: acl
          secret:
            secretName: redis-deploy-002-acl
        - name: temp
          emptyDir: {}
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 8Gi
```

### 19.1. This Is a Structural Example, Not How to Expose Redis Publicly

`bind 0.0.0.0` lets Redis listen inside the pod's network namespace so the Service can reach it. It **does not control who can reach the Service**. You must add Kubernetes NetworkPolicies restricting source pods/namespaces, use TLS/mTLS per architecture, valid Redis ACLs, and service account RBAC. Never expose NodePort/LoadBalancer for the Redis data port to the Internet.

### 19.2. The `users.acl` Secret Must Be Managed Separately

ACL format (illustrative only, **contains no real passwords**):

```text
user default off
user app on >REPLACE_WITH_STRONG_SECRET ~cache:* +ping +get +set +del +expire
```

In real environments, credentials must be generated/stored via a secret manager or Kubernetes Secret per organizational policy, never placed in plaintext inside ConfigMaps or Git repositories. Running `ACL SAVE` when the ACL file is mounted read-only is inappropriate; update ACLs through Secret/config management and controlled rollouts.

### 19.3. Why Choose TCP Probes in This Example?

To keep the manifest concise and avoid embedding secrets into probe scripts, the template uses TCP sockets. This checks only the **listener**; it does not prove Redis authenticated successfully, is primary, can write, or has valid data. For production, build readiness/observability matching ACL/TLS and Redis mode, avoiding printing passwords in `exec` args or process lists.

### 19.4. Why Might `securityContext` Not Work Immediately?

UID `10001` is only an example; the chosen Redis image may have different entrypoint/path behaviors. `fsGroup`/`fsGroupChangePolicy` also depend on the CSI driver and mount semantics; new PVCs or volumes with pre-existing files can encounter ownership mismatches. **Test startup and RDB/AOF creation** before deploying. With CSI drivers that do not adjust ownership as desired, provision volumes with matching UID/GID or use an authorized init job rather than enabling root permanently.

### 19.5. Version Updates and PVC Retention

The sample does not define `persistentVolumeClaimRetentionPolicy`; actual retention behavior must be checked against your Kubernetes version, StatefulSet/policy, and PV reclaimPolicy. In operations, pin image digests, specify explicit StorageClasses, and record PVC/PV/zone mappings before rolling updates.

## 20. `fsGroup`, Supplemental Groups, and CSI Drivers

A common deployment error:

```text
StatefulSet pod starts with uid=10001
PVC mounted at /data has owner root:root mode 0700
Redis: Can't open /data/appendonlydir/... Permission denied
```

### 20.1. What Does `fsGroup` Do?

In Kubernetes, `fsGroup` specifies the group used for pod filesystem access on supported volumes/drivers. Kubernetes or CSI can adjust volume group ownership so container processes can access it. However:

- Not all volume types/CSIs handle ownership management identically.
- Scanning/chown/chgrp across volumes with many files can slow down startup.
- `fsGroupChangePolicy: OnRootMismatch` can skip extra work when root directory permissions match, yet does not fix deep nested files if state is inconsistent.
- `runAsUser` sets the process UID; `runAsGroup` sets the primary GID; `fsGroup` serves a different role.
- Drivers may apply their own `fsGroupPolicy` or mount-group mechanisms.

### 20.2. How to Diagnose

In an authorized lab pod:

```bash
kubectl describe pod redis-deploy-002-0
kubectl get pvc
kubectl get pv
kubectl logs redis-deploy-002-0
```

If the image includes utilities:

```bash
kubectl exec redis-deploy-002-0 -- id
kubectl exec redis-deploy-002-0 -- ls -ldn /data
```

These are **observational** commands and may be restricted by RBAC or minimal pod images. If `kubectl exec` cannot run shell/`id`, use an authorized debug pod or staging job; never run blanket chmod/chown across production volumes.

### 20.3. What Risks Do Root `initContainer` Chowns Carry?

Some deployments use a privileged root init container to change mount ownership before Redis starts. If a volume is huge, recursive ownership changes take a long time, increase load, and introduce privilege risks; Pod Security Admission may also forbid root. Prefer **provisioning proper permissions from the start**, testing CSI behavior, and using migration/init jobs only with approval.

## 21. PVC Exists Yet the Pod Fails to Run

Having a PVC is not enough for a successful mount. Distinguish these states:

| Signal | Likely cause |
| --- | --- |
| `PVC Pending` | StorageClass/provisioner/capacity/zone binding unmet |
| `Pod Pending` | Scheduler cannot find a node matching volume/node affinity/resource requests |
| Prolonged `ContainerCreating` | Mount attach/detach, volume permissions, CSI driver |
| `CrashLoopBackOff` | Redis startup failed: config/ACL/path/persistence/format/permissions |
| `Multi-Attach error` | Volume still attached to another node or detach incomplete |
| `Read-only file system` | Backend mount or wrong option, snapshot mounted read-only |
| `No space left on device` | Disk bytes/inodes/quota exhausted |
| Slow startup | Redis loading large AOF/RDB or adjusting ownership |

### 21.1. Volume Zone Affinity

A block volume provisioned in availability zone A may not attach to a node in zone B. StatefulSets involve node/pod scheduling and storage affinity; do not assume Kubernetes can move a volume to any arbitrary node/zone.

### 21.2. Force-Deleting Pods Does Not Fix Storage Errors

`kubectl delete pod --force --grace-period=0` can bypass proper termination and lead to two nodes believing their process still owns the volume if storage/cluster is partitioned. Never use it as a first step when a PVC fails to attach; confirm the old node has genuinely stopped writing, ensure fencing, and follow the storage runbook.

## 22. Redis Primary/Replica in Kubernetes: Storage Must Be Isolated

An HA topology with primary and replicas typically requires each Redis process to have its own independent data directory/PVC:

```mermaid
flowchart TD
    APP["Java services"] --> P["Redis primary / PVC-P"]
    P -->|"Redis replication protocol"| R1["Replica 1 / PVC-R1"]
    P -->|"Redis replication protocol"| R2["Replica 2 / PVC-R2"]
    S["Sentinel or Cluster control plane"] --> P
    S --> R1
    S --> R2
    R1 -->|"Creates verified RDB"| BK["Independent backup store"]
```

PVC-P, PVC-R1, and PVC-R2 can use the same storage platform, yet must be **distinct volumes** with separate ownership/snapshot rules. Spread across failure domains if HA is required, and monitor replication lag and storage performance.

### 22.1. Volumes Do Not Turn Standalone into Sentinel/Cluster

Kubernetes attempts to restart pods per its controller, yet does not elect a new Redis primary according to Redis semantics. Automatic failover requires Redis Sentinel/Cluster or an operator/managed service with proper topology. A standalone Redis with one PVC may take minutes to reattach on another node; that is **restart/recovery**, not replication HA.

### 22.2. Replicas on the Same Storage Platform Are Not Backups

If an application writes bad data or deletes keys, those changes replicate to all replicas. Replica PVCs do not retain older recovery points. Backups need **point-in-time snapshots stored outside the failure domain, retention, and restore tests**.

### 22.3. Sentinel Also Needs Config/Writable Path Management

Sentinel maintains state/config and rewrites its config file during operation. Do not blindly mount Sentinel configuration read-only if your version/architecture requires it to persist state. Separate **Redis dataset persistence** from **Sentinel config state**, protecting both without sharing the primary's data directory.

## 23. Redis Cluster: Per-Node PVCs and Hash Slots

Redis Cluster has multiple primaries, each holding a subset of hash slots. Storage must align with **node identity, dataset shard, and slot ownership**.

- Never copy a PVC snapshot from node A onto node B and run both with the same Redis Cluster node identity.
- Never start two Redis processes against the same node/appendonly directory.
- Migrations/resharding require checking source/destination memory/disk and replica backlogs.
- If PVC A is lost, shard B's backup does not contain shard A's data.
- Per-node PVC snapshots occur at slightly different times: they are not automatically a **global consistent snapshot**.
- Cluster backups require all shards, a topology manifest, and a dedicated restore scenario.

### 23.1. Do Not "Scale Replicas" by Sharing One Volume

When Redis Cluster node ID/slot config is stored on a shared volume mounted across multiple pods, nodes will clash over identity/topology, data, and persistence files. The right design is **one PVC per ordinal**, letting Redis replication/Cluster protocol manage data across them.

### 23.2. Checks After Storage Migration

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 INFO replication
```

The port is illustrative. Verify slot coverage, primary/replica relationships, Redis node identities, healthy AOF/RDB status, and Java client routing; do not just check that pods are Ready.

## 24. Backups and `VolumeSnapshot`: Two Different Recovery Methods

A PVC/block volume snapshot is a **storage-level snapshot**; consistency of the Redis dataset depends on the driver, filesystem, Redis state, and coordination at capture time. A Redis RDB is a **logical Redis artifact** produced by Redis itself.

| Mechanism | Default guarantee | Additional checks |
| --- | --- | --- |
| RDB via `BGSAVE` | Dataset snapshot of the Redis process when `BGSAVE` finishes | Copy off-node, checksum, metadata, restore |
| AOF files | Redis persistence log per configuration | Multi-part manifest/fsync/rewrite consistency |
| Kubernetes `VolumeSnapshot` | Storage snapshot via CSI | Application consistency, volume availability, portability, restore drill |
| Copying live `/data` | File copy at time of copy | Can lack consistency; not inherently safe |
| Immutable/offsite backup | Recovery point outside chosen failure domain | Credentials, retention, checksum, restore, and RPO/RTO |

### 24.1. Why Is `VolumeSnapshot` Not Yet an Independent Backup?

A `VolumeSnapshot` may reside on the same storage backend/region or share deletion permissions. If the backend fails or an account is compromised, snapshots can be lost too. To survive **host/AZ/region/account-wide failures**, design proper isolation and verify recoverability.

### 24.2. Restoring Is Not Always Copying RDB Into a Running Instance

Do not swap `dump.rdb`/AOF beneath a live writing Redis process expecting it to reload safely on the fly. Standard practice is provisioning an **isolated** instance, stopping Redis cleanly, restoring valid files to the configured path, starting up, and verifying data before cutover.

### 24.3. Redis ACLs Do Not Protect Backup Files

Anyone authorized to read PVC snapshots or object storage can read Redis contents without a Redis ACL `GET` grant. Protect volumes/snapshots/backups with separate IAM, encryption, network controls, and auditing.

## 25. Lifecycle When Upgrading the Redis Image

Rolling upgrades for stateful Redis workloads must consider:

1. Select the target Redis version and verify compatibility with RDB/AOF, modules/functions, config/ACL, and Java clients.
2. Create an independent verified/restorable backup artifact before changing the image.
3. Record PVC/PV mappings, Redis node identities, topology, and failure domains.
4. Check memory/disk headroom during AOF rewrites, RDB loads, and resyncs.
5. Design upgrade order for standalone, Sentinel, or Cluster mode.
6. Measure time-to-ready, replication lag, error rates, p99, and failover behavior.
7. Never attach two Redis processes to one data dir to "reduce downtime."
8. Keep a rollback plan grounded in **backup/version compatibility**, not just pinning the old image tag.

### 25.1. Binary Downgrades Might Not Read Newer Files

If a newer Redis image writes a persistence format or module/data structure unsupported by the older binary, "reverting the image tag" **does not guarantee recovery**. Test restore/rollback in staging with representative data beforehand.

### 25.2. Do Not Modify Running Containers In-Place

A running container is not where manual config edits should persist. Use declarative configs, image digests, and controlled replacement workflows. Every change to configs/Secrets/ACLs must have clear rollout and rollback steps.

## 26. Java Lettuce/Jedis: Reconnecting Does Not Equal Durability

A Java service may reconnect to a new Redis quickly while cache/state data still differs from before:

- If Redis loaded an older RDB, recent keys may be missing.
- If the AOF lost its tail after a crash, ACKed writes may not be persisted.
- If a lagging replica was promoted, Redis roles changed and recent writes may be missing.
- If old data is incompatible with a new serializer, `GET` may return bytes that fail application deserialization.
- If Redis Cluster node addresses/slot mappings changed, the client must refresh topology.

### 26.1. Do Not Blindly Retry Operations with Side Effects

```java
// Java pseudocode: do not assume a command did not run just because of a timeout.
try {
    incrementStockReservationCounter();
} catch (RedisConnectionException ex) {
    // Outcome may be UNKNOWN if the command was already sent.
    // Record operation ID and reconcile before retrying.
    markOperationForReconciliation();
}
```

`RedisConnectionException` here is an illustrative Lettuce/API name; exact exceptions depend on client/version. The goal is separating **confirmed errors** from **unknown outcomes** after disconnection.

### 26.2. Application Probes Must Measure Actual Business Health

A Java/HTTP probe can:

- Check Redis connectivity/auth/TLS.
- Verify proper primary/Cluster slot routing for writes.
- Measure cache hit/miss, serialization, and Redis command p95/p99.
- Check replica read lag/consistency policy if reading from replicas.
- Monitor health of Stream consumers/groups and pending tasks.

`PING=PONG` proves only part of the picture. Do not write health probes that insert keys every second in production without proper lifecycle/TTL/cleanup.

## 27. Minimum Metrics for Persistent Redis Containers

| Category | Metric/signal | What it investigates |
| --- | --- | --- |
| Container | Restarts, termination reason, exit code, `OOMKilled` | Why did Redis exit? |
| Volume | PVC bound, mount errors, attach/detach latency | Is storage available? |
| Filesystem | Capacity used/free, inode usage, fs errors | Are disk/inodes nearly full? |
| I/O | fsync latency, disk IOPS/latency, throttling | Is persistence causing tail latency? |
| Redis persistence | `rdb_last_bgsave_status`, `aof_last_write_status` | Are RDB/AOF failing? |
| Redis memory | `used_memory`, `used_memory_rss`, `maxmemory` | Does RAM/cgroup have headroom for COW? |
| Redis replication | Link/lag/offset, full sync | Are replicas keeping up and ready for failover? |
| Redis availability | Client connections/timeouts/reconnects | Can Java serve requests? |
| Backup | Last verified artifact, restore drill time, RPO | Can we recover if the volume is lost? |
| Security | ACL/TLS failures, volume/snapshot IAM changes | Were unauthorized changes made? |

### 27.1. Alert on Outcomes, Not Isolated Signals

`PVC Bound` does not prove Redis finished loading AOF. `rdb_last_bgsave_status=ok` does not prove a copy exists off-node. `container restart count=0` does not prove data is being backed up.

Actionable alerts combine signals like **persistence error + rejected writes + disk headroom**, or **replication link down + missing recoverable backup**.

### 27.2. Read Logs Within Security Boundaries

Redis logs can contain config paths, client names, addresses, command details, and sometimes key-related metadata. Never dump ACL secrets, TLS keys, or entire `/data` contents into logging systems lacking proper access controls.

## 28. Runbook: Redis Startup Fails Due to `Permission denied`

**Symptom:** Pod loops in `CrashLoopBackOff`; logs mention `/data/appendonlydir`, `dump.rdb`, or failure to open/rename files.

1. Record namespace/pod/ordinal/image digest/securityContext.
2. Identify attached PVC/PV and container mount path.
3. Inspect Redis config `dir`/`appenddirname`, logs, and file/parent directory permissions.
4. Verify process UID/GID, `fsGroup`, CSI behavior, and SELinux/AppArmor if present.
5. Choose how to fix **exact owner/group** permissions on the volume under change control; never `chmod -R 777`.
6. If the volume is read-only, investigate the storage/backend before remounting or writing.
7. Start a canary/staging instance with identical config, verifying Redis creates new AOF/RDB files.
8. Verify file/persistence metrics and data readback after rollout.
9. Preserve the volume/copy if artifact corruption is suspected; never delete the PVC just to make the pod look Ready.

**Do not:** switch to an `emptyDir` to silence the error and declare production recovered; Redis may simply be running with an **empty dataset**.

## 29. Runbook: Container Restarts Yet Data Is Lost

**Symptom:** Redis returns Ready/PONG, yet critical keys/Streams are gone.

1. Distinguish **same-container restart**, **recreate**, and **Pod rescheduling**.
2. Inspect actual mounts: is the right named volume/PVC attached, and does `CONFIG GET dir` match?
3. Check image/version/config persistence settings: `appendonly`, RDB `save`, and startup logs.
4. Check volume mappings before/after: were Compose project/StatefulSet/PVC names changed?
5. Check which RDB/AOF Redis loaded, and whether errors/corruption triggered fallbacks.
6. Assess whether writes had actually persisted before SIGTERM/SIGKILL/host failure.
7. Check TTL expiration/eviction and whether keys were legitimately removed via `DEL` by the app.
8. If recovery is required, identify a backup recovery point and restore into an isolated instance.
9. Reconcile Java/DB/Streams and choose rebuild/selective restore or approved full recovery.
10. Add regression tests for container recreation and alerts for missing backups/mount drift.

### 29.1. Do Not Use `PING` as Proof Data Returned

A brand-new empty Redis still returns PONG. Tests must include `TYPE`, `GET`, `HGETALL`, `XLEN`, or designed sample queries checked against business expectations.

## 30. Runbook: Disk Full or AOF Rewrite Failure

1. Read pod/volume events, `INFO persistence`, and logs.
2. Determine whether exhaustion is **bytes**, **inodes**, quotas, or backend I/O errors.
3. Inspect sizes of AOF base/incremental/manifest and temporary/rewrite files; never manually delete files while Redis uses them.
4. Assess whether Redis is rejecting writes due to RDB/AOF errors and the SLA impact.
5. Identify why the dataset grew: key cardinality, missing TTLs, Streams retention, large payloads, client buffers.
6. If the StorageClass supports expansion, plan PVC expansion while monitoring filesystem resize and capacity; do not assume all backends resize online.
7. If dataset reduction is needed, delete only **authorized namespaces with a rebuild plan**—never run `FLUSHALL` to free disk.
8. If persistence is corrupt, preserve artifacts/logs and use a version-compatible recovery procedure.
9. Verify `INFO persistence`, write success, replication, and backup resumption afterward.

### 30.1. Redis AOF Rewrite Can Require Extra Disk

Even when the current AOF is smaller than capacity, rewrites create temporary/base files and raise disk usage while running. Capacity must account for peak rewrite space and any local backup retention.

## 31. Runbook: PVC Fails to Attach After Node Failure

1. Read `kubectl describe pod`/`pvc` and CSI events; identify old/new nodes and zone affinity.
2. Confirm the old node has genuinely stopped writing and no Redis process still holds the volume.
3. Check RWO/`ReadWriteOncePod` access modes and attach controller/driver status.
4. Never force-detach/delete when there is risk of **two writers**.
5. If the volume cannot cross zones, use HA replica failover or restore from backup rather than forcing the scheduler.
6. Bring up Redis on a permitted volume and verify persistence files, version, and ownership.
7. Verify roles/slots/replication before opening Java traffic.
8. Record when the service actually becomes ready to measure RTO, not when Pod Scheduled occurs.

## 32. Runbook: Rolling Update Stuck at Startup

- Did the container crash because the image can no longer read prior-version RDB/AOF files?
- Did `/data` move to another path, starting Redis with an empty dataset?
- Is `fsGroup` taking too long changing permissions?
- Does the startup probe lack enough budget to load a large AOF?
- Did the ACL Secret/ConfigMap fail to mount or have invalid syntax?
- Is RAM insufficient to load the dataset or handle copy-on-write?
- Is the PVC in a zone with no eligible nodes?
- Are Redis Sentinel/Cluster roles/topology unready?
- Are Java clients holding stale endpoints or old TLS certs?

**Procedure:** gather state/evidence, pause rollout via controller mechanisms, preserve data, test compatible image/config against the volume in staging, establish a recovery checkpoint, and proceed only when data/HA probes pass. Never delete the StatefulSet/PVC just to force a rollout through.

## 33. Decision Matrix: Which Data Needs Volumes and Backups?

| Scenario | Persistent volume | Replica/HA | Independent backup |
| --- | --- | --- | --- |
| Temporary cache, fast rebuild | Optional | Per latency/availability SLO | Cache backup may be unnecessary |
| Expensive cache warmup, large dataset | Useful for warm-start | Per requirements | Consider backup/restore to cut rebuild cost |
| Auth sessions | Weigh TTL and security rules | Usually needs HA | Avoid blindly resurrecting old sessions |
| Rate limiter/idempotency | Needs correctness-appropriate durability | May be needed | Reconciliation source matters more than backup alone |
| Business Redis Streams | Needs clear retention/persistence | Needs HA per RTO | Yes, if events cannot be rebuilt |
| Critical inventory/state | Persistence with defined RPO | Appropriate HA | Versioned backups + transactional source of truth |
| Multi-shard Redis Cluster | Dedicated PVC per shard/node | Replicas per topology | Back up all shards and manifest |
| Stateless local-only test cache | Container layer suffices | No | No, if data loss is acceptable |

**There is no universal rule that "Redis must always have a PVC,"** nor "having a PVC eliminates backups." Base decisions on **RPO, RTO, rebuildability, data value, and failure domains**.

## 34. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Container restart always deletes data." | Restarting the same container can keep the writable layer; replacement differs |
| "The Docker image holds the latest dataset." | Images mainly hold binaries/configs, not runtime writes |
| "A named volume is a backup." | Volumes can be lost/corrupted; backups need independent recovery points |
| "Mounting `/data` guarantees Redis writes there." | Must verify `dir` and actual AOF directory |
| "Saving RDB/AOF to disk means every write is durable." | Depends on snapshot/fsync/crash model |
| "`appendfsync everysec` guarantees at most 1 second of data loss." | Crashes/storage stalls can yield different outcomes |
| "Copying one AOF file while Redis runs is enough." | Multi-part AOF and rewrites require consistent backups |
| "`chmod 777` is a good fix for `Permission denied`." | Exposes files/data; fix owner, group, CSI, and mount properly |
| "UID 999 applies to every Redis image." | UID/GID depends on image/version/runtime |
| "`fsGroup` fixes all filesystem permissions automatically." | Depends on driver and volume state |
| "`ReadWriteOnce` strictly means one pod." | Semantics are usually per-node; see `ReadWriteOncePod` |
| "Two Redis pods can share one RWX PVC for writes." | Unsafe if sharing a data directory |
| "A 3-replica StatefulSet is a Redis Cluster." | Redis replication/slot protocols must be configured separately |
| "`PVC Bound` means Redis finished loading data." | Bound only means the storage claim attached |
| "Pod Ready via TCP probe means Redis primary accepts writes." | TCP does not verify role/ACL/dataset |
| "Having a volume removes the need for graceful shutdown." | Un-fsynced/unsnapshotted writes still exist |
| "`SIGKILL` equals `SIGTERM`." | `SIGKILL` skips process cleanup |
| "Container CPU/RAM limits equal `maxmemory`." | Cgroup and Redis memory accounting differ |
| "Eviction prevents all container OOMs." | Fork/COW and buffers still consume RAM |
| "`docker compose down -v` only cleans containers." | Can delete named volume data |
| "Deleting a Kubernetes Pod deletes its PVC." | Not by default; depends on lifecycle and policies |
| "Deleting a PVC is just deleting a harmless Kubernetes object." | PV reclaim policy may delete backend storage |
| "PV reclaim `Retain` means offsite backups exist." | `Retain` does not create recovery points outside the backend |
| "`VolumeSnapshot` is always application-consistent." | Depends on CSI and Redis coordination |
| "A replica with its own PVC is a backup." | Erroneous deletes/writes replicate too |
| "For a 3-primary Cluster, backing up 1 PVC covers all data." | Need all shards and manifest |
| "Image rollback reads any newer AOF/RDB format." | Must test downgrade compatibility |
| "Redis `PONG` means restore succeeded." | Must check keys/values, TTL, Streams, and app |
| "Setting `maxmemory` equal to container limit is safe." | Leaves no headroom for RSS/overhead/COW |
| "Enabling `readOnlyRootFilesystem` means `/data` must be read-only." | Separate writable volumes can still mount at `/data` |

## 35. Comprehensive Verification Lab

Use a **dedicated Redis lab** to answer these with evidence:

1. Create a named volume and AOF Redis, writing one `SET`, one `HSET`, and one `XADD`.
2. Inspect `CONFIG GET dir` and `INFO persistence` and match against container mounts.
3. Stop with `docker stop -t 60`, remove container (keep volume), recreate with the same volume.
4. Read back key, Hash fields, and Stream length; record what conditions preserved them.
5. Repeat with a container **without a volume**, remove/recreate: what differs?
6. Test bind mounting strictly on a lab host directory, recording UID/GID before fixing permissions.
7. Draft a mock StatefulSet YAML with PVC, `fsGroup`, and separated ConfigMap/Secret sources.
8. Explain why a TCP startup probe can PASS while the Java ACL user cannot write.
9. Propose RAM/disk headroom for RDB/AOF rewrites; list metrics to verify it.
10. Design an independent RDB backup and restore procedure into an isolated lab Redis without overwriting production.

**PASS criteria:** answers explicitly specify Redis version/image, mount paths, persistence mode, data before/after recreate, UID/GID, file/persistence status, and concrete recovery steps. Never run destructive failure tests on production to complete this.

## 36. Review Questions and Design Exercises

1. Compare container image, writable layer, and persistent volume by lifecycle.
2. Why can deleting and recreating a container lose data even though `docker restart` kept it?
3. How does `dir` differ from `dbfilename` and `appenddirname`?
4. Redis enables only RDB, runs `SET`, then gets `SIGKILL`: why can the key vanish despite the volume remaining?
5. How does `appendfsync everysec` differ from `appendfsync always` in risk and cost?
6. When copying AOF in Redis 7.x, why must manifest/base/incremental files be handled together?
7. Compare Docker named volumes, bind mounts, and tmpfs.
8. What risk arises when a host bind mount path does not exist?
9. Why must mount inspection and `CONFIG GET dir` be checked together?
10. What error results from UID/GID mismatch between host and Redis process?
11. Why do parent directory permissions matter when Redis renames RDB/AOF files?
12. What risks does `chmod -R 777` pose to backups and Redis data?
13. When does rootless Docker differ from `runAsNonRoot` in Kubernetes?
14. Under what conditions does `fsGroup` apply and what are its limits?
15. Why might `fsGroupChangePolicy: OnRootMismatch` not fix all inner permissions?
16. When can an init-container `chown` slow down startup?
17. Why can `readOnlyRootFilesystem` still be paired with a writable `/data`?
18. How does `docker compose down -v` differ from `docker compose down`?
19. How does a Redis container receive `SIGTERM` and why does PID 1 matter?
20. How do `SIGKILL` or node failures affect RPO?
21. Does a 60-second grace period guarantee Redis flushes every write?
22. What outcomes can a Java client observe if `XADD` times out during a restart?
23. Why does `PING` not prove AOF restored the full dataset?
24. How do startup, readiness, and liveness probes differ?
25. Does a passing TCP probe verify Redis TLS/ACL?
26. How does `maxmemory` differ from container/cgroup RAM limits?
27. Why can AOF rewrite/RDB `BGSAVE` push RSS or disk usage beyond expectations?
28. When a volume reports full yet `df -h` shows free space, what should you check regarding inodes/quotas?
29. How does `stop-writes-on-bgsave-error` behave when RDB fails?
30. What advantages does StatefulSet offer over Deployment for stateful Redis?
31. What are `volumeClaimTemplates` and ordinal PVCs used for?
32. Distinguish `ReadWriteOnce` from `ReadWriteOncePod`.
33. Why should you not attach the same RWX PVC to two Redis primaries?
34. How do PV `reclaimPolicy` values `Delete` and `Retain` differ?
35. Why can deleting a PVC destroy physical disks even without deleting the Pod?
36. How do StorageClass/CSI affect volume attachment, snapshots, and file permissions?
37. What happens if a Pod moves to another zone while its PVC remains in the old zone?
38. Are Redis Sentinel/Cluster created automatically just by setting `replicas: 3`?
39. Why is a replica with its own PVC still not a backup?
40. What backup data does Redis Cluster need across shards?
41. Does `VolumeSnapshot` guarantee Redis application consistency?
42. What RDB/AOF compatibility checks are needed before upgrading a Redis image?
43. Why is binary rollback not guaranteed to restore a dataset?
44. What should a runbook check on `CrashLoopBackOff` with `Permission denied`?
45. A pod is Ready yet keys vanished after rollout: list at least five hypotheses.
46. On PVC `Multi-Attach`, why should you not immediately force-detach/delete?
47. Design a dashboard covering disk, inodes, fsync latency, Redis persistence, and pod restarts.
48. Why must independent backups be isolated from the current host/storage account?
49. Design a migration plan from standalone Redis to StatefulSet with explicit RPO/RTO.
50. Define acceptance criteria to declare "container recreated yet Redis data properly restored."

## 37. Pre-Production Deployment Checklist

- [ ] Classified Redis data: rebuildable cache vs. non-losable state.
- [ ] Defined RPO/RTO for restarts, host loss, failover, and backup restore.
- [ ] `dir`, `appenddirname`, and `dbfilename` match the mounted directory.
- [ ] RDB/AOF settings and fsync policy tested under workload.
- [ ] Writable layer or `emptyDir` not used for mandatory durable data.
- [ ] Named volume/PVC identity managed consistently across recreate/upgrade.
- [ ] No writable data dir shared among multiple Redis processes.
- [ ] UID/GID/group/SELinux/CSI permissions verified in practice.
- [ ] Not relying on `chmod 777` to resolve mount permissions.
- [ ] Suitable startup/readiness/liveness probes with controlled timeouts.
- [ ] Graceful termination and PID 1 signaling tested on large datasets.
- [ ] `maxmemory` leaves headroom for Redis RSS, buffers, and fork/COW.
- [ ] PVC capacity, inodes, storage IOPS, and disk latency monitored/alerted.
- [ ] PV/PVC reclaim/retention policies reviewed and documented in runbooks.
- [ ] StatefulSet/PVC scheduling aligned with node/zone affinity and storage backend.
- [ ] Redis Sentinel/Cluster/replication configured explicitly, not inferred from replica count.
- [ ] TLS, ACL, Secrets, and network isolation enforced per security policy.
- [ ] Off-failure-domain backups and restore drills PASSED.
- [ ] Redis image/version and RDB/AOF compatibility verified before upgrade.
- [ ] Runbooks exist for missing volume, Permission denied, disk full, crash, and rollback.
- [ ] Post-recreate data verification tests cover keys/values/TTL/Streams and Java APIs.
- [ ] No `down -v`, PVC deletions, or force deletes in unapproved production cleanup automation.

**Takeaway:** A container is merely **a runtime environment for Redis**, not a unit guaranteeing data durability. Named volumes, bind mounts, or PVCs preserve **RDB/AOF files outside the container lifecycle**, yet are only useful when Redis actually writes to the right `dir`, holds proper UID/GID permissions, has disk/I/O headroom, and has persisted changes within allowed RPO. `fsGroup`, StatefulSets, and PV reclaim policies must be verified against your CSI/version; **each Redis node needs its own data directory**. Across SIGTERM, crashes, OOM kills, or rolling updates, plan for graceful shutdown, business-aligned startup/readiness, Java reconnects, and `UNKNOWN` outcomes. Volumes do not replace replicas/HA and never replace **independent backups with restore tests**. Deployment success is measured by **correctly reading back data after recreate/failover within acceptable recovery time**, not just Pod Running or Redis PONG.
