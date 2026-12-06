# Choosing Storage Mechanisms by Lifecycle, Performance, and Portability Requirements

## 1. The Right Question Is Not "Which Mount Is Fastest?"

In Docker, an application can write data to the container's **writable layer**, a **named volume**, a **bind mount**, **`tmpfs`**, or a storage system external to the host. These mechanisms are not interchangeable across all scenarios.

For example, an API system might simultaneously need:

- Source code and configuration edited by developers directly on the host machine.
- A database whose data must survive image upgrades and container replacements.
- A temporary file-processing scratch area needing fast I/O that can vanish when the container stops.
- Uploaded files that must remain available when moving the service to another host.
- Secrets that must never be baked into images or written into public directories.

Using a bind mount for everything tightly couples the system to host paths. Using tmpfs for a database loses data when the container exits. Using only a `local` named volume and then migrating to another machine leaves the data behind—it **does not follow automatically**. Writing every file into the writable layer means deleting the container deletes that writable-layer data.

Therefore, choose along **three primary axes**:

1. **Lifecycle:** how long must the data survive—within one process, one container, across container recreations, or across host failures?
2. **Performance:** what I/O characteristics matter—latency, IOPS, throughput, capacity, file count, consistency, or RAM limits?
3. **Portability:** is the data used on one host, planned to move across hosts, or accessed simultaneously by multiple nodes?

At the same time, inspect **security, permissions, backups, and recovery capability**. No single mount type is optimal for every requirement.

```mermaid
flowchart TD
    A["App data requiring writes"] --> B{"Must survive container removal?"}
    B -->|"No"| C{"Latency-sensitive and small enough for RAM?"}
    C -->|"Yes"| T["tmpfs with size and memory limits"]
    C -->|"No"| W["Writable layer or managed scratch area"]
    B -->|"Yes"| D{"Needs host moves or multi-node sharing?"}
    D -->|"No"| E{"Let Docker manage the storage area?"}
    E -->|"Yes"| V["Named volume + backup"]
    E -->|"No"| M["Bind mount + host path management"]
    D -->|"Yes"| F["Backup/restore, replication, remote/shared storage"]
```

This diagram is a **starting point for selection**, not an absolute rule: a small database still needs consistency even on a single host; tmpfs can use swap; and remote filesystems are only safe if the application supports the corresponding sharing semantics.

## 2. Five Places Data Can Live

### 2.1. Container Writable Layer

When running an image, Docker adds a writable filesystem layer above the read-only image layers. When an app writes to a path not covered by a mount, data goes to the container's writable layer.

```bash
docker run --rm alpine:3.20 sh -c \
  'echo ephemeral > /tmp/test.txt; cat /tmp/test.txt'
```

In that run, `/tmp/test.txt` belongs solely to that container. Because `--rm` is set, the container is removed when the command ends, and the writable-layer data is gone too. If you **only stop and restart the same container**, the writable layer normally persists; distinguish `docker stop/start` from `docker rm` and creating a new container.

Suitable for small transient changes not needing long-term retention. Never use the writable layer as primary storage for databases or recoverable user uploads.

### 2.2. Named Volume

A named volume is a storage resource managed by Docker Engine / a volume driver:

```bash
docker volume create lab-persistent
docker run --rm \
  --mount type=volume,source=lab-persistent,target=/data \
  alpine:3.20 \
  sh -c 'echo durable > /data/note.txt'
```

The container was removed, yet the named volume normally persists. When creating a new container mounting the same volume on the **same Docker Engine**, the app continues reading the file.

The default `local` driver is tied to a single Docker host's backend; it **does not automatically replicate** to another host. Surviving `docker rm` does not equal backups, high availability, or distributed storage.

### 2.3. Bind Mount

A bind mount attaches a **specific file or directory on the Docker daemon host** into the container:

```bash
# Linux example, assuming the directory already exists on the daemon host:
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/data \
  alpine:3.20 ls -la /data
```

This fits viewing/editing source code during development, passing host-managed configs into containers, or integrating with directories outside Docker. However, the container depends directly on the **existence, permissions, and contents** of that host path.

On Docker Desktop, the Docker Engine for Linux containers normally runs inside a VM with file sharing to the Windows/macOS host. With a **remote Docker context**, `/srv/app-data` is a path on the **machine running the daemon**, not the machine typing the Docker command.

### 2.4. `tmpfs` Mount

Tmpfs is a temporary Linux filesystem backed by memory and kernel memory management:

```bash
docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'printf "temp\n" > /run/work/message.txt; cat /run/work/message.txt'
```

This space is useful for temporary files, intermediate results, and data not needing retention after the container exits. The data resides in neither image layers nor named volumes. When a new tmpfs is mounted in another container, old contents are gone.

**Never state categorically that "tmpfs never touches disk"**: Linux can push tmpfs pages to swap if swap is enabled; exact behavior depends on kernel/container configuration. Tmpfs **consumes memory**, which can cause memory pressure, OOMs, or write failures when limits are exceeded. It is not the default choice for durable data or secrets guaranteed never to hit disk.

### 2.5. External Off-Host Storage

For data to survive host loss or run on other nodes, you need solutions such as backup/restore, database replication, remote/shared volume drivers, managed block storage, or object storage via APIs.

This is not just "adding another `-v` flag": the backend must ensure **reachability from the new node, consistency, locking, quotas, security, acceptable latency, and recovery**. For instance, object storage is ideal for large uploads yet does not behave like an arbitrary POSIX filesystem unless the app is written for the corresponding API/semantics.

## 3. Quick Decision Table by Lifecycle and Portability

| Mechanism | Across `stop/start` of same container | Across container removal & recreate | Across host failure / migration | When to use |
|---|---|---|---|---|
| Writable layer | Usually remains | **No**, once old container is removed | Does not migrate automatically | Small container-scoped scratch data |
| `local` named volume | Remains | **Yes**, while volume is intact and reused by name | **Does not migrate automatically**; needs backup/restore or different backend | Stateful data/databases on a single host |
| Bind mount | Remains if host data remains | Yes, if recreated with same host path | Does not migrate automatically; must migrate host data or attach shared fs | Dev source code, config files, host-managed directories |
| Tmpfs | Only during active mount/container lifecycle; do not rely on restart | **No** | No | Temporary files, regenerable intermediate data |
| Properly configured shared/remote storage | Per backend | Per backend | Yes, if backend/mount is designed for node failover | Multi-node services or failover needs |

The "Yes" entries **do not mean data is safe from disk failure, accidental deletion, or corruption**. Named volumes can be deleted with `docker volume rm` or certain cleanup commands; bind mounts depend on the host filesystem's lifecycle. Backup and recovery remain separate responsibilities.

### 3.1. Performance Trade-Off Table

| Mechanism | Typical characteristics | Costs / limits to evaluate |
|---|---|---|
| Writable layer | Multi-layer filesystem; convenient and zero-config | Overlay/CoW can add write or copy-up overhead in certain workloads |
| `local` named volume | Accesses Docker-managed storage filesystem; suits sustained writes | Depends on disk type, filesystem, IOPS/quotas, snapshots, and host |
| Bind mount | Can perform direct host filesystem I/O on Linux | Docker Desktop can add file-sharing overhead; host permissions and paths |
| Tmpfs | Memory-backed access; can reduce latency and disk writes for temp data | RAM limits, swap, memory pressure, and non-persistence |
| Networked storage | Decouples data from container compute node | Latency, bandwidth, network availability, consistency, cost, backend limits |

You cannot assert universally that "bind mounts are always faster than volumes" or "tmpfs is always fastest for every workload." Outcomes depend on file counts, read/write patterns, random/sequential I/O, page cache, host OS, filesystem, Docker Desktop VM, cgroups, network, and how the application syncs data.

## 4. Lifecycles Must Be Described by Concrete Events

A requirement like "data must be persistent" is too vague to pick storage. Ask by specific event:

1. **App/process exits:** must the data stay?
2. **Container is stopped and started:** must the data stay?
3. **Container is removed and recreated:** must the data stay?
4. **Image or app version changes:** must data and schemas be upgraded?
5. **Docker Engine or host reboots:** must the data remain and remount?
6. **Host fails completely:** what are the RPO/RTO targets for the data?
7. **Application scales to more nodes:** does data need sharing, replication, or partitioning?

```mermaid
flowchart LR
    I["Image: read-only, app version"] --> C["Container: writable layer"]
    C -->|"rm"| X["Writable layer discarded"]
    C -->|"mount"| V["Named volume / bind host path"]
    V -->|"recreate on same host"| C2["New container reads existing data"]
    V -->|"move host"| M["Requires data migration plan"]
    C -->|"tmpfs"| T["Data lives only with temporary mount"]
```

**Note on `--rm`:** this flag removes the container upon exit. Volumes specified by name are normally not removed with the container. Anonymous volumes may be removed by Docker under `--rm` and corresponding lifecycle rules. Therefore, always use **named volumes** for data operators must find and manage explicitly.

## 5. Reading Mount Semantics and Data Locations Correctly

Two primary syntaxes on the Docker CLI:

```bash
docker run --mount type=volume,source=app-data,target=/data IMAGE
docker run --mount type=bind,source=/srv/app-data,target=/data IMAGE
docker run --mount type=tmpfs,target=/run/cache,tmpfs-size=67108864 IMAGE
```

| Attribute | `type=volume` | `type=bind` | `type=tmpfs` |
|---|---|---|---|
| `source` | Volume name or driver-specific source | Absolute host path / path accepted by daemon | No host source needed |
| `target` | Path inside container | Path inside container | Path inside container |
| Data management | Docker Engine / volume driver | Owner of host filesystem | Kernel/runtime, mount-scoped transient |
| Inspection | `docker volume ls/inspect` and `docker inspect` | `docker inspect` and host filesystem | `docker inspect`, runtime/mount config |
| Read-only access | Can use `readonly` | Can use `readonly` | Option-dependent; normally creates writable scratch space |

### 5.1. Short `-v` Syntax and Limitations

```bash
docker run --rm -v app-data:/data alpine:3.20 ls /data
docker run --rm -v /srv/app-data:/data:ro alpine:3.20 ls /data
```

In the first command, `app-data` is a volume name; in the second, `/srv/app-data` is a host path for a bind mount. The short `-v` syntax can **auto-create a missing host source directory** in certain bind mount cases, masking path typos. With `--mount type=bind`, the source must normally already exist, catching misconfigurations earlier.

For tmpfs, Docker offers `--tmpfs /run/cache:rw,size=64m` in supporting environments; `--mount type=tmpfs` is clearer when standardizing configuration readability.

### 5.2. Image Data Can Be Obscured by Mounts

Suppose an image contains `/app/default-config.yml`. If you bind-mount a host directory onto `/app`, the files at `/app` in the image **are obscured** while the container runs. A tmpfs mount can likewise obscure contents at the target path.

With a **new empty volume**, Docker can *populate* contents from the image's target directory into the volume on first mount unless disabled with `volume-nocopy`. When a volume already contains data, its contents obscure the image's target directory.

This matters when:

- Updating to a new image yet the application still reads old configuration from a volume.
- Bind-mounting an empty host directory and thinking files inside the image were deleted.
- Mounting tmpfs onto the exact directory holding required runtime files and hitting file-not-found errors.
- A Dockerfile declares `VOLUME` or Compose creates anonymous volumes unexpectedly.

Always verify **source**, **target**, and actual post-mount contents rather than just checking that `docker run` succeeded.

## 6. Performance: Look at the Workload, Not Just the Mount Name

### 6.1. Understanding Copy-on-Write Cost

With overlay/CoW storage drivers, the container writable layer relies on a layered filesystem. When modifying a file that exists only in a lower image layer, the runtime may have to perform a *copy-up* into the writable layer. This introduces overhead for certain write-heavy or metadata-heavy workloads.

Named volumes and bind mounts bypass the writable layer for mounted paths, making them better suited for sustained writes. However, they are still bounded by the **actual underlying filesystem and storage device**. Moving data into a volume does not turn a slow disk into an SSD.

### 6.2. Docker Desktop and Bind Mount Performance

When Linux containers run inside Docker Desktop on macOS/Windows, some bind mounts from host directories pass through a file-sharing layer between the host OS and the Linux VM. Workloads involving **thousands of small files and continuous metadata operations** can run slower than keeping the same file tree in a volume managed inside the Linux VM.

Node.js development example:

- Bind-mount source code so the host editor and container app see changes together.
- Put package install directories or high-file-count caches into a named volume where appropriate, instead of forcing all I/O across host file sharing.
- Verify hot reload / file watcher accuracy, permissions, and dev goals before optimizing.

This is a **measurement direction**, not a rigid rule across every Docker Desktop version or OS.

### 6.3. `tmpfs` Is Fast Because It Uses Memory, Yet Has Costs

Tmpfs can be an excellent fit for small temporary files written and deleted repeatedly. However:

- Data consumes **RAM / page cache** and can affect container memory accounting and limits.
- If capped by `tmpfs-size`, exceeding capacity raises `No space left on device`, even if the host disk still has free space.
- Under container or host memory pressure, OOMs or swapping may occur depending on configuration.
- Tmpfs is unsuitable for files that must survive container replacement.
- Writing to tmpfs does not guarantee secret data was never written to host swap or backups.

Example with an approximately 64 MiB cap:

```bash
docker run --rm \
  --memory 256m \
  --mount type=tmpfs,target=/run/cache,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'df -h /run/cache; mount | grep /run/cache'
```

`--memory` and `tmpfs-size` do not replace each other: one caps the container's memory budget (per kernel/cgroup), and the other caps the mount's capacity. These numbers are illustrative and must be tuned against real workloads.

### 6.4. Meaningful Performance Testing

Do not run `dd` once and draw conclusions. A proper test should record:

| Question | Metrics to capture |
|---|---|
| What files does the app read/write? | File sizes, file counts, random vs. sequential I/O |
| Where is I/O bottlenecked? | Throughput, IOPS, p95/p99 latency, CPU, memory, filesystem |
| Does data require `fsync`/durability? | Disk sync latency and crash behavior |
| Where does the system run? | Native Linux, Docker Desktop VM, remote host, network storage |
| Is there concurrent load? | Reader/writer counts, lock contention, consistency |
| What are the resource limits? | Disk quotas, `tmpfs-size`, memory limits, network bandwidth |

With dedicated benchmarking tools like `fio` or realistic business tests, standardize datasets, iteration counts, and cache state, and never run destructive tests against production data volumes. **Workload measurements decide storage choices**, not a single generic benchmark.

## 7. Practice: Comparing Lifecycles of the Three Mount Types and Writable Layer

This self-contained lab uses `alpine:3.20`, needs no Dockerfile, and touches no real data. Commands target a **POSIX shell on Linux/macOS with a local Docker Engine**; for PowerShell, Docker Desktop, or remote daemons, adjust directory creation and bind path syntax.

Prepare inside a practice directory holding no production data:

```bash
mkdir -p storage-lab-host
docker volume create storage-lab-volume
docker volume inspect storage-lab-volume
```

If `storage-lab-volume` already exists and holds data of unknown ownership, **stop the lab and pick a new name** rather than deleting or overwriting it.

### 7.1. Writable Layer: Scoped to One Container

```bash
docker run --rm alpine:3.20 \
  sh -c 'printf "layer-only\n" > /tmp/layer-note.txt; cat /tmp/layer-note.txt'

docker run --rm alpine:3.20 \
  sh -c 'test ! -e /tmp/layer-note.txt && echo "new container: file absent"'
```

The first container is removed upon completion; the second starts with a fresh writable layer, so `layer-note.txt` is absent. If you **stop and restart the same unremoved container**, writable-layer data can persist. The experiment proves only that writable-layer data **does not automatically carry over to a new container**.

### 7.2. Named Volume: Data Survives Container Removal

```bash
docker run --rm \
  --mount type=volume,source=storage-lab-volume,target=/data \
  alpine:3.20 \
  sh -c 'printf "volume-record\n" > /data/note.txt'

docker run --rm \
  --mount type=volume,source=storage-lab-volume,target=/data,readonly \
  alpine:3.20 \
  cat /data/note.txt
```

Expected output from the second read is `volume-record`. Docker created a **new container** while attaching the same named volume. Do not use `docker image ls` to look for this data: it belongs to the volume, not image layers.

### 7.3. Bind Mount: Data Resides in a Host Directory

```bash
# source is an actual path on the Docker daemon host.
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-host,target=/work" \
  alpine:3.20 \
  sh -c 'printf "host-record\n" > /work/note.txt'

cat storage-lab-host/note.txt
```

On Linux with a local Engine and suitable permissions, the host file contains `host-record`. With Docker Desktop, the directory must be shared/permitted for mounting; with a remote daemon, the CLI's `$(pwd)` may **not exist on the daemon machine**, causing failure or mounting the wrong source. Pick a valid path on the **host actually running the Docker daemon** when using a remote context.

Bind mounts let both host and container access files, while also enabling the container to **modify host data** if mounted writable. When only reading is required, use `readonly`.

### 7.4. `tmpfs`: Data Does Not Carry Into a New Container

```bash
docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'printf "transient\n" > /run/work/note.txt; cat /run/work/note.txt'

docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'test ! -e /run/work/note.txt && echo "new tmpfs: file absent"'
```

The second run creates a distinct tmpfs mount without the prior container's file. If the app needs data after restarts or recreates, tmpfs is the wrong option.

### 7.5. Comparing Outcomes and Inspecting `Mounts`

| Write target | Does a new container automatically see old data? | Where it resides |
|---|---|---|
| `/tmp/layer-note.txt` in writable layer | No | Old removed container's writable layer |
| `/data/note.txt` on named volume | Yes, when reattaching the same volume | Docker Engine backend |
| `/work/note.txt` on bind mount | Yes, when reattaching the same host path | Host directory |
| `/run/work/note.txt` on tmpfs | No | Ended container's tmpfs mount |

To see what Docker actually attached to a container, start a temporary running lab container:

```bash
docker run -d --name storage-lab-inspect \
  --mount type=volume,source=storage-lab-volume,target=/data \
  --mount "type=bind,source=$(pwd)/storage-lab-host,target=/host-data,readonly" \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 sleep 600

docker inspect storage-lab-inspect --format '{{json .Mounts}}'
docker inspect storage-lab-inspect --format '{{json .HostConfig}}'
docker volume inspect storage-lab-volume

docker stop storage-lab-inspect
docker rm storage-lab-inspect
```

`.Mounts` shows the mounts reported by the daemon, specifically Type/Source/Destination/RW for volumes and bind mounts. Depending on declaration style and Engine version, tmpfs config may live in `HostConfig` or appropriate mount metadata. `docker volume inspect` **returns metadata only for Docker volumes**, not a list of bind or tmpfs mounts.

### 7.6. Lab Cleanup Without Losing Real Data

After confirming this is indeed the test volume and no containers reference it:

```bash
docker volume inspect storage-lab-volume
docker ps -a --filter volume=storage-lab-volume

# Permanently destroys data inside the named volume:
docker volume rm storage-lab-volume
```

The `storage-lab-host` directory and `note.txt` are **host data**; `docker volume rm` does not delete them. Only delete them manually after verifying paths, ownership, and contents. Never include `docker volume prune`, `docker system prune`, or recursive deletions in default cleanup steps on machines that might hold important data.

## 8. Docker Compose: Combining Multiple Mechanisms in One Service

Example of an app needing persistent business data, host-supplied config, and a temporary cache:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
    tmpfs:
      - /run/cache:size=64m

volumes:
  app_data:
    labels:
      purpose: "persistent"
```

This is a mount configuration example, not a full application using those paths. Before running, `./config` must exist and hold valid content. Compose resolves `./config` relative to the project/Compose file rules; for remote deployments, ensure the daemon host can access the real path.

Breakdown:

- `app_data` is a named volume managed by Compose under the project name unless configured otherwise; suited for data that must persist across container recreations.
- `./config` is a read-only bind mount for reading host-managed configuration; requires preparing the host directory and permissions.
- `/run/cache` is a size-bounded tmpfs; data can be discarded when the container is replaced.

Regarding lifecycle, `docker compose down` normally **retains declared named volumes**; `docker compose down --volumes` can remove project volumes. Bind mounts remain host data and tmpfs does not persist long-term. Never run `down --volumes` on a project with real data without checking backups and retention first.

### 8.1. A Compose Pattern for Development Environments

```yaml
services:
  web:
    image: node:24-alpine
    working_dir: /workspace
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
      - type: volume
        source: deps_cache
        target: /workspace/node_modules

volumes:
  deps_cache:
```

`./src` supports hot reload and editing source on the host; `deps_cache` keeps dependencies separate from the host file tree when the workload benefits. If the project must sync actual dependency contents, include a package install / lockfile check step inside the container environment; **an empty volume does not install Node modules by itself**. This example has no active workload and only illustrates mount separation.

## 9. Security: Host Paths, Secrets, and Privileges

### 9.1. Bind Mounts Can Grant Permission to Modify the Host

If a container has write access and you mount a sensitive host directory, processes in the container can modify the provided files. Mounting `/var/run/docker.sock` can additionally grant container processes control over the Docker daemon, typically amounting to very high privileges on the host. **Never mount the Docker socket into untrusted applications.**

Principles:

- Mount **only required paths**; never mount `/` or directories holding out-of-scope data.
- Use `readonly` for code and configs that do not need modification.
- Run apps under least-privilege users; consider user namespaces/rootless mode, SELinux/AppArmor, and restricted capabilities.
- Never blindly add `--privileged` to resolve permission errors.
- Separate access to storage, secrets, and the Docker daemon.

A `readonly` bind mount limits writing **through that mount**; it does not prove host data is safe from every other container or actor with access.

### 9.2. `tmpfs` Can Aid Transient Data Protection Yet Does Not Replace a Secret Manager

Tmpfs suits intermediate data you do not want persisted in images or volumes. However:

- Linux may swap tmpfs pages depending on configuration; do not treat tmpfs as an absolute guarantee that "secrets never hit disk."
- Contents in tmpfs can still be read by authorized processes or administrators while the container runs.
- `docker inspect`, logs, or command-line arguments can still leak secrets if values are passed unsafely.
- Secrets should be delivered via secret management systems with clear ACLs, rotation, auditing, and lifecycles; tmpfs can only be part of the design.

With BuildKit, `RUN --mount=type=secret` is a **build-time secret** mechanism, distinct from runtime tmpfs mounts on running containers. Do not conflate the two concepts.

### 9.3. UID/GID Permissions and Host Differences

Data in bind mounts and named volumes carries UID/GID and permissions. A container running `USER 10001:10001` may fail to write to a volume created by root or an unpermitted host directory:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,source=storage-lab-volume,target=/data \
  alpine:3.20 sh -c 'id; ls -ldn /data'
```

This command checks metadata only, assuming the lab volume still exists. Never use `chmod -R 777` or bulk-change ownership across host directories as a default fix; determine the application's UID/GID, rootless/userns mappings, and backend permissions before making controlled adjustments.

## 10. When Workloads Must Move to Another Host

This is the criterion most commonly overlooked when selecting mounts.

| Mechanism on Host A | What happens if you take the same image/Compose to Host B? | How to handle |
|---|---|---|
| Writable layer | New container lacks the old writable layer | Never store important data in the writable layer |
| Named volume with default `local` driver | Host B may create a volume with the same name **but different data** | Backup/restore, replication, or shared/remote driver |
| Bind mount `/srv/data` | Points to `/srv/data` **on B**, which may be missing or hold different data | Migrate files, provision host path and permissions, or switch to off-host storage |
| Tmpfs | Host B creates a new empty tmpfs | Design app to regenerate temporary data |
| Properly configured external/shared storage | Host B can access the same dataset **if** backend, permissions, mount, and consistency permit | Check attach/detach, locking, networking, failover, and backups |

**Do not confuse Docker images with mounted data.** `docker save`/`docker load` or pushing/pulling images via a registry does not carry named volume or bind mount contents along. Nor does `docker commit` save mounted volume contents into the committed image.

### 10.1. Moving a Named Volume via Controlled Archive Copy

General example for file data **where writes have stopped**—do not use on a live running database:

```bash
# On Host A, given volume app_data and a created backup-out directory.
docker run --rm \
  --mount type=volume,source=app_data,target=/from,readonly \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup" \
  alpine:3.20 \
  tar -cf /backup/app-data.tar -C /from .

sha256sum backup-out/app-data.tar
```

After transferring the archive over a trusted channel to Host B and verifying its checksum:

```bash
# On Host B: run only against a new, empty, writable volume.
docker volume create app_data
docker run --rm \
  --mount type=volume,source=app_data,target=/to \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup,readonly" \
  alpine:3.20 \
  tar -xf /backup/app-data.tar -C /to
```

Assumes `backup-out` exists and is properly shared with each host's daemon; never run against a volume that already contains data you must keep. Standard tar archives do not automatically cover all ACLs/xattrs, ownership mappings, or consistent database snapshots.

For PostgreSQL, MySQL, Redis, or services updating multiple files concurrently, prefer **application-native backup/replication** and test restores. Never run `tar` directly against a live database data directory assuming the copy is valid.

### 10.2. Migrating a Bind Mount

Bind mounts can be moved using host/file management mechanisms such as snapshots, rsync, or config services, provided you:

1. Confirm the exact `source` on Host A and target path on Host B.
2. Classify configs, immutable artifacts, user data, and secrets (each has its own workflow).
3. Quiesce writes or sync per application semantics; preserve required permissions, symlinks, and metadata.
4. Verify checksums and contents after transfer, not just path existence.
5. Start Container B, verify the bind mount targets the right `target`, and only then shift traffic.

Having `/srv/app-data` exist on both hosts **does not mean the data matches**. If the bind mount actually points to NFS or a network filesystem, understand the exact backend and its constraints before planning failover.

### 10.3. Sharing Data Across Multiple Writers

Multiple containers can mount the same named volume or bind path, yet **shared access does not automatically provide consistency**. Two database processes writing concurrently to one directory can corrupt data if the database does not support a multi-writer model. Shared storage still requires locking, fencing, leader election/replication, and application recovery policies.

## 11. Selection Matrix by Real-World Scenario

| Scenario | Starting choice | Rationale | What must be added |
|---|---|---|---|
| Developer edits source and wants hot reload | **Bind mount** source from host | Editor and container see the same files | Permissions, file watchers, Docker Desktop performance |
| Host-managed read-only configuration | **Readonly bind mount** | Easy to audit and update config from host | Separate secret management, config rollout |
| Small temp files, processed frequently, regenerable | **Tmpfs** | Avoids disk writes for intermediate data | tmpfs/RAM limits, prevent secret leaks and OOMs |
| Large temporary cache expendable on container removal | Writable layer or temp volume per workload | No long-term durability required | Quotas, prevent image bloat and full disks |
| Database on a single host | **Named volume** or dedicated storage | Separates data from container lifecycle | Consistent backups, monitoring, recovery |
| Database needing failover to another host | **DB replication / managed storage** | Local volumes do not move across hosts automatically | RPO/RTO, fencing, consistency, runbooks |
| Uploads accessed from multiple replicas | **Object storage / shared service** if app supports it | Reduces dependency on a single host | IAM, consistency, retention, CDN if needed |
| Test suite needing clean scratch space per run | **Tmpfs** or writable layer | Destroyed along with test/container | RAM limits; do not use for reports that must be saved |
| Build artifacts exported back to host workspace | **Bind mount** or Buildx output exporter | Hands off files to host/CI | Permissions, checksums, paths, and caches |
| Data needing restore on a new host without HA | **Named volume + backup/restore** | Simple local management | Off-host backups, restore drills, downtime window |
| Multiple nodes reading immutable data | Suitable shared filesystem or object storage | Single shared source of truth | Caching, permissions, consistency |

These are **initial recommendations**, not benchmarked final decisions. Finalize choices by documenting RPO/RTO, throughput, IOPS, writer counts, capacity, and security boundaries for your specific service.

## 12. Decision Tree from the Architect's Questions

A short checklist aligning developers, DevOps, and operations:

1. **Can the data be completely regenerated?** If yes and small, consider tmpfs; if not, avoid tmpfs and the writable layer.
2. **Must it survive container recreation?** If yes, use a volume, bind mount, or off-host service.
3. **Who owns the data?** Docker Engine, host config, DB system, or storage platform? That dictates backups and permissions.
4. **Will it be reused on a new host?** If yes, you need a migration or replication mechanism; a matching volume/path name is not enough.
5. **Are there multiple concurrent writers?** If yes, enforce consistency/locking at the application or storage layer.
6. **Is the data sensitive?** If yes, inspect mount mode, permissions, disk encryption, swap, logs, and backups.
7. **Which resource constrains performance?** RAM, SSD, filesystem, host sharing, or network? Measure in the target environment.
8. **Has data restoration been tested?** Until tested, a durability plan cannot be considered reliable.

A well-architected system often combines mechanisms: **images hold application code, read-only bind mounts hold config, named volumes hold state, tmpfs holds scratch space, object storage holds user uploads, and DB replication protects transactional data**. You do not need to force every file class into a single mechanism.

## 13. Common Operational Pitfalls

| Symptom | Possible cause | What to check |
|---|---|---|
| Removing container loses data | Wrote to writable layer or tmpfs | Inspect `docker inspect .Mounts` and where the app writes |
| Named volume remains, yet new host sees no data | Local volume belongs to Engine A; B has its own volume | `docker context show`, `docker volume inspect` on each Engine; backup/restore |
| Used `-v`, yet sees a newly created empty host dir | Mistyped bind source; Docker auto-created host directory | Check source; use `--mount type=bind` to catch missing paths |
| Container misses files baked into the image | Bind/tmpfs/volume obscures the path | Check mount targets and source contents |
| Updated image, yet config file stays old | Named volume holds old version and obscures image content | Design migrations/config rollouts; do not expect copy-up to refresh existing volumes |
| Tmpfs reports `No space left on device` | Exceeded `tmpfs-size` | Check `df` in container and workload; do not raise size blindly |
| Container OOMs when using tmpfs | Temp data consumes memory/swap resources | Monitor memory, tmpfs usage, and cgroup limits |
| Bind mount slow on Docker Desktop | Host/VM file sharing or heavy metadata operations | Benchmark; move dependency caches into a volume if justified |
| `Permission denied` on volume | Wrong UID/GID/SELinux/mode/driver | Check owner, mount mode, namespaces, and policies |
| Container accidentally alters host files | Overly broad writable bind mount | Narrow paths, mount readonly, and drop privileges |
| `docker volume ls` misses bind/tmpfs data | Those two are not named volumes | Use `docker inspect CONTAINER` and inspect host/runtime |
| Multi-node app has divergent state | Each node uses local volumes or separate bind paths | Shared backend/replication and synchronization |
| Two instances writing concurrently corrupt data | Mistook a shared mount for multi-writer-safe storage | Design locking or single-writer/replication per software requirements |
| Tar backup of running database fails on restore | Inconsistent backup | Use database-native backups or coordinated snapshots |
| `docker compose down --volumes` wipes data | Deleted project volumes | Restore from backup if available; restrict privileges and review commands before running |

### 13.1. Diagnostic Observation Commands

```bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect storage-lab-volume

# Replace CONTAINER_NAME with an existing real container name/ID.
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
docker inspect CONTAINER_NAME --format '{{json .HostConfig}}'
docker inspect CONTAINER_NAME --format 'Status={{.State.Status}}'

docker system df -v
```

These commands are for **observation**; they do not alter data. `docker system df -v` may not fully reflect remote storage accessed via plugins or specialized backends. For tmpfs, inspect memory/mounts; for bind mounts, measure the host filesystem; for remote storage, use the provider's dedicated monitoring tools.

## 14. Runbook for Selecting and Migrating Storage Mechanisms

Suppose a team migrates a service from a single Docker host to two load-balanced hosts. Before copying files or editing Compose:

| Phase | Action required | Evidence |
|---|---|---|
| Discovery | List every container's mounts and where the app writes data | `docker inspect .Mounts`, volume/host paths |
| Classification | Tag persistent, ephemeral, secret, generated, and cache data | Data directory classification table |
| SLA definition | RPO/RTO, writer count, throughput, IOPS, target host/platform | Requirements signed off by service owner |
| Target selection | Local volume + backup, external storage, or app replication | Mount/backend/consistency design |
| Preparation | Permissions, capacity, image digests, dirs/mounts, networking | Verified mount and write tests in staging |
| Data sync | Consistent backup or application-level replication | Snapshot/backup IDs, checksums, replication lag |
| Validation | Startup, read/write, performance, recovery, logging | Smoke/integration tests and restore evidence |
| Cutover | Freeze writers, shift traffic, monitor errors | Change log, cutover timestamp, dashboards |
| Rollback/retention | Plan to protect post-cutover writes; do not delete source early | Rollback runbook and backup retention schedule |

**Guarantee a single source of truth for writable data.** If Host A and Host B both accept write requests into two unsynchronized local data copies, the system can split-brain; reverting merely via DNS changes is unsafe.

## 15. Self-Check Questions

1. When removing a container, how do data in the writable layer, a `local` named volume, a bind mount, and `tmpfs` differ?
2. Why can a named volume survive `docker rm` yet not automatically appear on another Docker host?
3. Does `docker run --mount type=bind` point to a path on the Docker CLI machine or the daemon machine? What changes with a remote context?
4. Why does naming a volume `mydata` on two hosts not create shared storage?
5. Can `tmpfs` use swap? Why is it not proof that "secrets can never touch disk"?
6. How does exceeding `tmpfs-size` differ from exceeding a container's `--memory` limit?
7. When are bind mounts preferable to named volumes during development? What can slow bind mounts down on Docker Desktop?
8. If you mount an empty host directory onto `/app`, what happens to `/app` files already inside the image?
9. If you mount a pre-populated named volume onto `/app`, does updating the image automatically update old files inside the volume?
10. A database server needs data to survive host failure: is a `local` volume alone enough? What design alternatives exist?
11. Why does letting multiple containers write to the same volume not guarantee consistency?
12. When backing up a volume with `tar`, why must writes be paused or a dedicated backup tool used if the data belongs to a database?
13. Can you use `docker volume ls` to find all bind mounts and tmpfs mounts of containers? Which command reveals a container's mount setup?
14. Before running `docker volume prune` or `docker compose down --volumes`, what must you verify?
15. When choosing storage for uploads, logs, caches, secrets, and databases, why shouldn't one mechanism be used for all of them?

### Reference Notes

- **Q1–4:** Writable layer follows the container; named volumes/binds retain data on their respective backends; tmpfs is temporary. Local names do not replicate; the daemon host determines bind paths.
- **Q5–7:** Tmpfs uses memory resources and can swap; mount capacity caps differ from overall memory budgets. Binds suit dev source code, yet require measuring file sharing.
- **Q8–9:** Mounts can obscure image files; new empty volumes populate on first attach, whereas pre-populated volumes do not automatically pull new image files.
- **Q10–12:** Local volumes do not automatically provide HA; backups, replication, or shared backends with right semantics are required. Multi-writer setups and hot backups require consistency.
- **Q13–15:** `docker inspect` reveals container mount configuration while `docker volume ls` lists only volumes; before deleting, verify ownership, backups, and scope; each data class warrants its own strategy.

**Conclusion:** Choosing between bind mounts, tmpfs, and named volumes should not rest on the shortest command syntax. Start from the **data lifecycle**, measure **real workload performance**, and define **cross-host migration and recovery**. Bind mounts connect directly to the host filesystem, tmpfs holds ephemeral data within RAM limits, named volumes decouple state from container lifecycles, and cross-host availability demands dedicated storage/replication solutions and runbooks. Properly classifying data and verifying backups, permissions, and access semantics makes Docker systems easier to develop, deploy, and operate safely.
