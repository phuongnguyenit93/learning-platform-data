# Impact of the Writable Layer, Volumes, and Logging on Disk Usage

A container runs for several weeks and suddenly the machine reports `No space left on device`. The operator checks the image: only a few hundred MiB. They delete and recreate the container, freeing disk space temporarily—yet soon it fills up again. Another time, deleting the container helps nothing because the data lives in a **named volume**; or `docker ps --size` reports a tiny writable layer while a `json-file` log file has grown to many GiB.

That is why **Docker disk resource usage must be analyzed by storage area**. Image layers, the container writable layer, named volumes, bind mounts, logging drivers, and BuildKit cache each have distinct lifecycles, measurement tools, and cleanup methods. No single "container size" metric accurately represents all of them.

This lesson belongs to the **Resource Limits** chapter of the Docker module. It connects images/layers, persistent storage, logging, BuildKit/Buildx, and Docker Engine operations so you can **classify, measure, bound, and troubleshoot disk-full risks without accidentally deleting data you need to keep**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish data stored in **image layers**, **writable layer**, **named/anonymous volumes**, **bind mounts**, **tmpfs**, **container logs**, and **build cache**.
2. Explain **copy-on-write (CoW)**, `copy-up`, `whiteout`, and why modifying or deleting files in the writable layer can consume unexpected disk space.
3. Understand why writing into a volume or bind mount is not counted as writable-layer usage, even though both are filesystem writes from inside the container.
4. Distinguish logs written to `stdout/stderr` managed by a logging driver from log files written directly by the application to the filesystem.
5. Use `docker ps --size`, `docker inspect --size`, `docker system df -v`, `docker volume inspect`, `docker logs`, and `docker buildx du` for their intended purposes.
6. Configure logging driver limits/rotation, understand writable-layer quota scope, and recognize volume quota limitations.
7. Practice writing data to three separate locations, measuring them, and observing their lifecycles after removing the container.
8. Diagnose `ENOSPC`, inode exhaustion, or full Docker Desktop virtual disks without recklessly running destructive prune commands.

## 1. A Container Consumes Disk Space in Multiple Places

From inside a container, an application only sees paths like `/app`, `/data`, or `/var/log`. From Docker Engine's perspective, however, that data may belong to completely different subsystems:

```mermaid
flowchart TD
    H["Docker host / Docker Desktop VM"] --> I["Image layers: shared, read-only"]
    H --> W["Container writable layer"]
    H --> V["Named/anonymous volumes"]
    H --> B["Bind mounts: host paths"]
    H --> L["Logging driver / log storage"]
    H --> C["BuildKit / Buildx cache"]
    H --> T["Tmpfs: temporary data in memory"]
    I --> R["Container root filesystem"]
    W --> R
    V --> M["Mounted at /data"]
    B --> M2["Mounted at /workspace"]
    T --> M3["Mounted at /run/tmp"]
```

| Data Category | Where It Comes From | Survives Container Removal? | Primary Inspection Tools |
| --- | --- | --- | --- |
| **Image layers** | `docker pull`, `docker build`, base images, and build layers | Usually yes while image remains stored/referenced | `docker image ls`, `docker system df -v` |
| **Container writable layer** | Creating/modifying/deleting files at unmounted paths | **No**; discarded when container is removed | `docker ps --size`, `docker inspect --size` |
| **Named volume** | Attached volume for independent data persistence | **Yes** until the volume itself is removed | `docker volume ls/inspect`, `docker system df -v` where driver supports it |
| **Anonymous volume** | Volume without an explicit name, from image `VOLUME` or runtime | Depends on removal flags/policies; easily becomes orphaned data | `docker volume ls` and `docker inspect .Mounts` |
| **Bind mount** | File/directory on the **host running the daemon** | **Yes**, because data resides outside the container | `docker inspect .Mounts`, host disk utilities |
| **Container `stdout/stderr` logs** | Logging driver capturing process output | Usually tied to container lifecycle for file-based logging; varies by driver/backend | `docker logs`, `docker inspect .LogPath`, and driver config |
| **App-written log files** | `/var/log/app.log`, `/data/logs`, etc. | Depends on whether path sits in writable layer, volume, or bind mount | Check mount paths, `du`, and app policy |
| **Build cache** | BuildKit, Buildx, layer/cache records | Independent lifecycle from runtime containers | `docker buildx du`, `docker system df` |
| **Tmpfs** | Docker `--tmpfs` or `--mount type=tmpfs` | **Not persistent** | Mounts, memory metrics; not treated as normal disk storage |

Note that soft hyphens can occasionally render in "writable" on some displays; the technical term remains **writable container layer**.

**Three misconceptions that commonly cause accidental data loss:**

- Removing a **container** frees its writable layer and container-bound log files, yet **does not delete named volumes**.
- Removing an **image** does not automatically delete business data stored inside volumes.
- Pruning **build cache** frees build space, yet does not stop a growing runtime log file from filling the disk.

## 2. Image Layers and Writable Layer: Visible Data Is Not Exclusively Owned

Docker images are stored as immutable layers shared across multiple images and containers. When a container starts under a layered storage driver (such as OverlayFS/`overlay2` on Linux), Docker presents a unified root filesystem view:

```text
Image base layer       ┐
Image dependency layer │  Lower layers: read-only
Image application      ┘
Container upper layer     Upper layer: container's private writes
                       ↓
Merged filesystem visible to processes inside the container
```

When the application reads `/app/config.json` from the image, reading **does not copy that file into the writable layer**.

When the application creates a new file `/tmp/output.txt` at a path not masked by a volume, bind mount, or tmpfs, that file is written into the writable layer.

### Copy-on-Write and Copy-Up

Suppose an image contains a 200 MiB file `/app/data.bin` in a read-only layer. The container modifies a few bytes in that file. Under typical OverlayFS behavior, writing to a lower-layer file can trigger a **copy-up of the entire file to the upper layer before modification**.

Consequence: **editing a tiny slice can grow the writable layer dramatically** relative to the few bytes the application changed.

```mermaid
flowchart LR
    F["Image layer: /app/data.bin (200 MiB)"] -->|"Read"| R["No copy needed"]
    F -->|"Write to lower-layer file"| U["Copy-up to upper layer"]
    U --> M["Modify contents"]
    M --> S["Writable layer grows in size"]
```

Actual growth depends on the storage driver, filesystem, optimizations, and write mode. Do not treat this as a rigid formula that "every write doubles 200 MiB"; however, it explains why **updating databases or large files inside the writable layer is rarely good long-term storage design**.

### Whiteouts: Deleting a File Does Not Free Bytes in Image Layers

If `/app/old-artifact.tar` already sits in an image layer and you run:

```bash
rm /app/old-artifact.tar
```

from inside the container, the upper layer records a **whiteout** hiding the lower-layer file. The file disappears from the container's view, yet bytes in the immutable image layer are not freed.

Similarly, in a Dockerfile:

```dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/big.bin bs=1M count=100
RUN rm /big.bin
```

The layer containing `/big.bin` created in the earlier step still bloats the image even though the next layer deletes it from the final view. To keep images small, avoid adding unneeded files in the first place, clean temporary files **within the same `RUN`** instruction where appropriate, or use **multi-stage builds** to copy only required artifacts.

**Note:** these examples describe layered filesystems conceptually; exact storage details, metadata, layer counts, and accounting can differ by driver, BuildKit, and Docker Engine image store.

## 3. What Causes the Writable Layer to Bloat?

Write patterns that commonly bloat the writable layer:

1. User uploads saved in `/app/uploads` with no mounted volume.
2. Databases or message queues storing state in default container directories.
3. Application logs written directly to `/var/log/app.log` instead of `stdout/stderr` or a managed volume.
4. Package-manager, compiler, thumbnail, inference, or temporary extraction caches.
5. Image-provided files modified frequently by the app, triggering copy-up.
6. Deleted files still held open by an active process; blocks cannot be freed until the file descriptor closes.
7. Huge numbers of small files **exhausting inodes** even while GiB usage looks modest.

### The Writable Layer Is Not Suitable for All Data

The writable layer works well for minor temporary container files, yet:

- Its lifecycle is tightly coupled to the container.
- Write performance can be affected by union filesystem / copy-up behavior.
- It grows unbounded if business data is written without rotation or retention.
- Data vanishes when the container is deleted and recreated unless backed up externally.

Data requiring durability belongs in **named volumes, bind mounts, or dedicated external storage services** per your architecture. Purely temporary scratch data may fit `tmpfs` if memory bounds and sensitivity align.

### Removing vs. Stopping a Container

`docker stop CONTAINER` halts the process while preserving the container and its writable layer. `docker rm CONTAINER` deletes the container and its writable layer. If started with `--rm`, Docker automatically removes the container when the process exits per runtime rules.

Never assume `docker restart` or rebuilding an image clears the writable layer: an existing container keeps its old writable layer until recreated or removed.

## 4. Named Volumes: Outside the Writable Layer, Still Consuming Disk

A named volume:

```bash
docker volume create app-data
docker run -d --name app \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sleep 3600
```

is managed by Docker independently of the container's root filesystem writable layer. When the app writes `/data/report.bin`, that data resides in the **volume** (managed by the volume driver), not in the container's writable layer.

Benefits:

- Preserves data across container replacement/recreation.
- Decouples application lifecycle from data lifecycle.
- Avoids layered copy-up penalties when writing inside the volume.
- Can be attached to multiple containers when app-level consistency and permissions permit.

**However, volumes are not free storage**: DB files, indexes, WALs, backups, caches, and logs inside a volume still consume space on the storage backend.

### An Existing Volume Is Not Reset on Image Upgrade

If an old container wrote 20 GiB into a volume and you remove the container and launch a new image with the same volume, those 20 GiB remain. They may still be actively used by the app, or be stale files needing separate retention/migration.

When an empty volume is mounted over an image directory containing files, Docker may populate the volume from the image on initial creation by default. A non-empty volume masks whatever sits underneath that mount path in the image. Thus upgrading an image does not automatically clean up stale files inside a volume.

### Named vs. Anonymous Volumes

- **Named volumes:** explicit names like `app-data`, easy to reference across container recreations.
- **Anonymous volumes:** random names/IDs generated by Docker; can linger orphaned after container removal if not removed alongside the container or cleaned by orchestration.

Run `docker inspect CONTAINER --format '{{json .Mounts}}'` to see exactly what mounts are attached. In Compose, `docker compose down -v` can delete declared volumes and their data. Never pass `-v` during cleanup if your goal is keeping database data.

### Does Docker Enforce a Default Size Quota on Volumes?

A typical local named volume **does not have a MiB/GiB quota automatically just for having a name**. It draws from underlying host storage and can fill the filesystem where Docker or the volume driver stores data.

To enforce limits, you may need:

- Quotas from the underlying filesystem, storage backend, or a supporting volume plugin.
- Application-level policies (upload caps, retention, WAL/log cleanup, database capacity planning).
- Placing volumes on dedicated filesystems with monitoring.
- Capacity and backup planning matched to deployment needs.

`docker run --memory` limits **RAM**, not volume disk size.

## 5. Bind Mounts: Host Data That May Be Excluded From Docker Disk Usage

A bind mount points directly to a file or directory on the **host running the Docker daemon**:

```bash
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/data \
  alpine:3.21 ls /data
```

`/srv/app-data` must exist on the Linux daemon host in this example; do not assume your laptop CLI shares that filesystem when using a remote Docker context or Docker Desktop VM.

A 5 GiB file written to `/data/big.bin` inside the container is actually a 5 GiB file in `/srv/app-data` on the host. Outputs of `docker ps --size` or `docker system df` **do not necessarily include it in the writable layer or Docker-managed local volumes**.

### Commonly Confused Cases

| Scenario | Where Is the Space Counted? |
| --- | --- |
| Container creates `/data/a.txt`, `/data` is a bind mount | Filesystem holding the source path on the Docker daemon host |
| Container creates `/data/a.txt`, `/data` is a named volume | Storage backend of that volume |
| Container creates `/data/a.txt`, no mount at `/data` | Container writable layer (unless under another mount) |
| Container writes `/run/cache.tmp`, `/run` is tmpfs | Tmpfs, primarily memory resources; non-persistent data |
| Container logs to `/data/logs/app.log`, `/data` is a volume | Volume; not a driver-managed container log file |
| Container prints logs to `stdout` | Logging driver per Engine/container configuration |

A volume or bind mount can live on a **different physical disk** from Docker's Root Dir. Always inspect the real backing filesystem using host/storage-backend tools.

### Docker Desktop and Virtual Disks

With Docker Desktop, images, containers, caches, and volumes typically live inside a **Linux VM disk image**. The virtual disk file size seen from macOS/Windows does not always match the "logical size" totals shown by the Docker CLI. Removing images or containers frees space **inside the VM's filesystem**, while reclaiming host disk space depends on Desktop version compaction/reclaim behavior.

Never browse into VM data directories to manually delete files to "force" space recovery; use Docker Desktop's supported management tools and ensure critical data is backed up.

## 6. Docker Logs: `stdout/stderr` Lifecycle vs. App Log Files

Docker collects container process output via a configured **logging driver**. Output written by an app like:

```sh
echo "request completed"
echo "warning: retry" >&2
```

to `stdout/stderr` can be captured by Docker, stored locally, or forwarded to an external backend depending on the driver. `docker logs` reads logs when supported by the logging driver.

Conversely, if an app writes directly:

```sh
echo "request completed" >> /var/log/my-app.log
```

that is a **regular file inside the filesystem**. It lands in the writable layer, a volume, or a bind mount depending on where `/var/log/my-app.log` resolves. Docker does not apply logging driver `--log-opt` settings to arbitrary files like this.

### Four Cases to Distinguish

| Where App Logs Go | Who Controls Retention? | Where Disk Space Is Used? |
| --- | --- | --- |
| `stdout/stderr` + `json-file` | Docker logging driver and rotation options | Log files under Docker daemon storage |
| `stdout/stderr` + `local` | Docker `local` logging driver (default rotation) and options | Docker daemon storage |
| `stdout/stderr` + `journald` or external driver | Journald/collector/backend and Engine dual-logging cache if enabled | Depends on backend; may be outside Docker Root Dir |
| File `/data/logs/app.log` | App/sidecar/`logrotate` or storage policy | Writable layer or volume/bind mount per path |

**Important:** logging drivers can ship logs to syslog, journald, fluentd, or external services. Using `docker logs` on some drivers has caveats or relies on dual-logging caches; do not assume one `docker logs` command always holds full log history.

### The `json-file` Driver and Unbounded Growth Risk

In many Docker Engine setups, the default driver is `json-file` for broad tooling compatibility. By default, `json-file` may **apply no size-based rotation limits** unless operators explicitly configure `max-size` and `max-file`.

For example, a service printing 100 KiB/s continuously to stdout generates roughly 8.64 GiB of raw log data per day, before metadata and JSON framing overhead. That is an **illustrative write rate**, not a hard rule across all drivers.

`docker ps --size` reports writable layer size, so **do not rely on it to conclude Docker-managed log files are small**. Accounting and storage paths vary by driver, Engine, and backend.

## 7. Configuring Rotation So Logs Do Not Fill the Disk

When using the `json-file` logging driver, cap file size and retained file count:

```bash
docker run --rm \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'echo "hello from stdout"'
```

Meaning:

- `max-size=10m`: size threshold per log file under the driver's mechanism.
- `max-file=3`: number of rotated log files retained when `max-size` is set.
- Older logs may be discarded per policy; this is **size-based retention**, not an immutable archive.

To pick the `local` driver, designed for efficient local log storage with default rotation:

```bash
docker run --rm \
  --log-driver local \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'echo "hello from local logger"'
```

Which driver to pick depends on query requirements, `docker logs` compatibility, centralized logging policies, and organizational tooling.

### Daemon Default Configuration

An example `daemon.json` snippet:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

This is a **sample configuration snippet**, not an instruction to overwrite your Engine config blindly. In real operations, administrators must merge with existing daemon config, verify driver support, reload/restart cleanly, and schedule maintenance to avoid disruption.

**All values inside `log-opts` in JSON must be strings.** Changing the daemon's default logging driver/options **does not retroactively apply to existing containers**; containers generally must be recreated to pick up the new logging config.

### Checking Current Configuration

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect CONTAINER \
  --format '{{json .HostConfig.LogConfig}}'

docker inspect CONTAINER \
  --format '{{.LogPath}}'
```

`LogPath` is most useful for diagnosing file-based drivers when the Engine exposes a path; it may be empty or incomplete for other drivers. On Docker Desktop, the path resolves inside the Linux VM, not directly on macOS/Windows.

**Never manually edit, delete, or truncate a log file actively held by a Docker logging driver.** The driver manages the file and rotation; manual tampering can cause lost logs, stale file descriptors, or runtime errors. Configure rotation/retention and recreate containers safely instead.

## 8. Self-Contained Practice: One Container, Three Write Locations

This experiment uses **Alpine**, one named volume, and one temporary container with custom log rotation. Data created is tiny: roughly **64 KiB** in the writable layer, **128 KiB** in the volume, and 20 stdout lines.

Requirements: Docker Engine/Desktop running Linux containers, permission to pull `alpine:3.21` if needed. Verify names `disk-lab` and `disk-lab-data` are **not already used by another project**. If taken, rename them across all commands—never delete resources outside the lab.

### 8.1. Inspect Context Before Running

```bash
docker context show
docker info --format 'root={{.DockerRootDir}} logging={{.LoggingDriver}}'

docker ps -a --filter name=disk-lab
docker volume ls --filter name=disk-lab-data
```

Capture current disk baseline:

```bash
docker system df
docker system df -v
```

These are read-only observations. They do not prune data or modify Docker objects.

### 8.2. Create the Named Volume and Lab Container

```bash
docker volume create disk-lab-data

docker run -d --name disk-lab \
  --mount type=volume,source=disk-lab-data,target=/data \
  --log-driver json-file \
  --log-opt max-size=1m \
  --log-opt max-file=2 \
  alpine:3.21 sh -c '
    mkdir -p /work
    dd if=/dev/zero of=/work/writable.bin bs=1024 count=64 2>/dev/null
    dd if=/dev/zero of=/data/persistent.bin bs=1024 count=128 2>/dev/null
    n=1
    while [ "$n" -le 20 ]; do
      echo "log-line=$n"
      n=$((n+1))
    done
    sleep 600
  '
```

The three writes land in different places:

- `/work/writable.bin` goes to the **writable layer** because `/work` has no mount.
- `/data/persistent.bin` goes to the **named volume** `disk-lab-data`.
- `echo "log-line=..."` writes to **stdout**, managed by Docker's `json-file` logging driver.

The `--log-opt` flags configure rotation on the lab container directly without editing daemon config. Twenty log lines will not hit the 1 MiB threshold, so **do not expect to see file rotation triggered in this run**.

### 8.3. Verify Files Inside the Container

```bash
docker exec disk-lab sh -c '
  ls -lh /work/writable.bin /data/persistent.bin
  du -sh /work /data
'

docker logs --tail 25 disk-lab
```

You will see two files of roughly 64 KiB and 128 KiB logical size, plus the `log-line=...` entries.

`du` inside the container measures block usage for **paths in the visible filesystem** without distinguishing writable layer vs. volume vs. bind mount on its own; combine it with **mount metadata** to classify accurately.

Physical disk allocation can differ from logical KiB due to filesystem block size, metadata, CoW, compression, or backend allocation behavior.

### 8.4. Measure by Layer via Docker Engine

```bash
docker ps --size --filter name=disk-lab

docker inspect --size disk-lab \
  --format 'rw_bytes={{.SizeRw}} rootfs_virtual_bytes={{.SizeRootFs}}'

docker inspect disk-lab \
  --format '{{json .Mounts}}'

docker inspect disk-lab \
  --format '{{json .HostConfig.LogConfig}}'

docker inspect disk-lab \
  --format 'log_path={{.LogPath}}'

docker system df -v
```

Conceptual expectations:

- Writable layer size reflects `/work/writable.bin` and other upper-layer writes, **excluding the 128 KiB volume**.
- Volume `disk-lab-data` appears as a separate object listed under local volumes in `docker system df -v`.
- Logs managed by `json-file` are inspected via `docker logs`/`LogConfig`/`LogPath`, **not assumed to be fully included in `SizeRw`**.
- `SizeRootFs` or "virtual size" combines image layers plus the writable layer; **do not add it per container**, since lower layers are shared.

### 8.5. Remove the Container, Verify the Volume Persists

```bash
docker rm -f disk-lab

docker volume ls --filter name=disk-lab-data
docker volume inspect disk-lab-data
```

Now the writable layer and container-scoped log file managed by Docker are gone, yet the volume remains.

Verify data persists using a fresh container:

```bash
docker run --rm \
  --mount type=volume,source=disk-lab-data,target=/data \
  alpine:3.21 sh -c '
    ls -lh /data/persistent.bin
    test -s /data/persistent.bin && echo VOLUME_DATA_PERSISTED
  '
```

Expected output: `VOLUME_DATA_PERSISTED`. The old container's `/work/writable.bin` does not carry over into the new container.

### 8.6. Clean Up the Lab Volume After Verification

**Run only after confirming `disk-lab-data` belongs solely to this lab and holds nothing to keep:**

```bash
docker volume rm disk-lab-data
```

This operation **permanently deletes volume data**, unlike `docker rm`. Never run `docker volume prune` or `docker system prune --volumes` just to wrap up an exercise.

## 9. Measuring Space: Pick the Right Tool for Each Source

No single Docker command reports every byte across images, logs, bind mounts, volume drivers, and external logging backends in all configurations.

| Tool | What It Reports | What It Does Not Guarantee |
| --- | --- | --- |
| `docker system df` | Engine-level disk usage for images, containers, local volumes, and build cache | Does not measure all bind mounts, external logs, or every backend |
| `docker system df -v` | Detailed breakdown of images/containers/volumes/cache | Does not replace `du`/`df` on the host |
| `docker ps --size` | Writable layer size and virtual size as reported by the Engine | Excludes volumes, bind mounts, and logs |
| `docker inspect --size` | `SizeRw` and `SizeRootFs` when supported by the Engine | Not a physical disk report for the whole host |
| `docker volume inspect NAME` | Driver, mountpoint, and volume metadata | Does not always report written data size |
| `docker inspect CONTAINER .Mounts` | Mount types, sources, destinations, RW flags | Does not measure file sizes inside mounts |
| `docker inspect CONTAINER .LogPath` | Log file path when provided by the driver | Not every driver produces a local log file |
| `docker logs --tail 100` | Recent readable log lines | `--tail` **does not limit stored log size** |
| `docker buildx du` | Cache usage of the currently selected builder | Does not measure runtime data in volumes |
| `df -h` on Linux host | Filesystem capacity and free space | Does not pinpoint which Docker object filled it |
| `df -i` on Linux host | Remaining free inodes | Separate from bytes; inodes can exhaust before bytes |
| `du -sh PATH` on host | Block usage under a directory tree | Can be affected by permissions, over-mounts, hardlinks/sparse files |

### Example Check on a Linux Daemon Host

```bash
docker info --format '{{.DockerRootDir}}'

docker system df -v

df -h
df -i
```

After identifying the exact Docker Root Dir, you can measure space **on the host running the daemon** with OS admin tools—but **never manually delete or edit files inside Docker Engine's storage directory**.

Modern Docker Engine setups may use different image stores (Docker-managed vs. containerd-based); exact paths vary by version/config. On Desktop, the daemon's filesystem resides inside the Linux VM, so macOS/Windows host commands cannot inspect those paths directly.

### Why "Virtual" Sizes Cannot Be Summed Directly

Suppose three containers share an 800 MiB image and each writes 20 MiB to its writable layer. A listing may show a "virtual size" of ~820 MiB **per container**, yet three separate 800 MiB copies are not stored on disk.

Immutable image layers are **shared**. To identify reclaimable space, inspect **shared/unique/reclaimable** metrics where provided by the Engine and check which references still hold images or cache.

## 10. Build Cache and Unused Images: Storage Outside Runtime Containers

Repeated Dockerfile builds accumulate:

- New image layers.
- Intermediate stages and build cache records.
- BuildKit cache mounts such as npm cache or Go build cache.
- Exported artifacts, OCI tarballs, and registry images.
- Unexcluded files in the build context (missing from `.dockerignore`), inflating `COPY` steps and cache.

Inspect:

```bash
docker system df -v

docker buildx ls
docker buildx du
```

`docker buildx du` reflects **the cache of the selected builder**. A separate `docker-container` builder maintains its own cache apart from the default builder, and fresh CI runners may keep separate caches. Pruning build cache frees space at the cost of slower subsequent builds.

### Shrinking an Image Will Not Shrink a Growing Volume

Suppose PostgreSQL stores 50 GiB inside a named volume. Shrinking the runtime image from 800 MiB to 300 MiB **will not shrink the 50 GiB database**. You need data retention, vacuum/compaction, or appropriately sized storage tailored to the database while preserving consistency.

Conversely, if space is mostly consumed by stale BuildKit cache, evaluate cache pruning policies **for that specific builder** without touching database volumes.

## 11. Setting Resource Limits: What Actually Limits Disk?

Several Docker flags are frequently misunderstood:

| Mechanism / Flag | What It Limits | What It Does Not Limit |
| --- | --- | --- |
| `--memory=512m` | Container memory via cgroups where supported | **Not** a 512 MiB volume/log limit |
| `--cpus=2` | CPU usage quota | Does not cap disk growth rate |
| `--pids-limit` | Process/task count via cgroups where supported | Not a file or inode quota |
| `--device-read-bps`/`--device-write-bps` | Device I/O rate where supported | Does not cap total GiB stored on a filesystem |
| `--log-opt max-size` + `max-file` | Driver-managed log rotation/retention | Does not limit log files the app writes into a volume |
| `--storage-opt size=...` | Can cap the container writable layer **only with supporting storage drivers/filesystems** | Does not cap named volumes, bind mounts, or external log backends |
| Filesystem quota / volume driver quota | Caps a dataset/filesystem/volume per backend | Not universally provided out of the box by `docker run` |
| Tmpfs size | Caps that tmpfs mount's size | Does not turn tmpfs into persistent disk |

### `--storage-opt size` Is Not Universal

Docker offers a container storage-size option in specific environments, such as:

```bash
docker run --storage-opt size=2G IMAGE ...
```

**Do not blindly apply that command on every host.** Support depends on the storage driver, backing filesystem, and quota setup. For `overlay2`, size limits typically require XFS with project quotas (`pquota`/`prjquota`). On Docker Desktop, rootless setups, or other drivers, the option may be unavailable or behave differently.

Even when supported, it targets the **writable layer**, not named volumes, bind mounts, or external logging drivers.

**Rule:** to cap uploaded files inside `/data` on a volume, manage the volume/backend and application-level quotas directly; do not rely solely on `--storage-opt`.

## 12. Docker Compose: Persistent Volumes and Log Rotation

The Compose example below separates data paths and configures a logging driver:

```yaml
services:
  app:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        mkdir -p /data
        echo "service started" >> /data/events.log
        echo "application ready"
        sleep 3600
    volumes:
      - app-data:/data
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  app-data:
```

Analysis:

- `/data/events.log` is a **file inside a volume**, so it is **not** governed by the logging driver's `max-size`/`max-file` limits.
- `echo "application ready"` prints to stdout, which the `local` driver captures and rotates per configuration.
- Named volume `app-data` persists across container recreations unless explicitly deleted.
- `logging.options` values are YAML strings in this example; validate with `docker compose config` before running.

Verification commands in a lab environment:

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose logs --tail 20
docker compose exec app ls -lh /data/events.log
```

When stopping:

```bash
docker compose down
```

Plain `down` preserves named volumes. **`docker compose down -v` can delete declared named volumes along with their data; never run it in production merely to clear containers or logs.**

### Do Not Confuse Compose `logging` With App Configuration

If an app manages its own log files, configure rotation/retention in the **app itself or a log collector**. Docker Compose `logging` does not redirect `/data/events.log` to stdout, nor does it prune log directories inside volumes.

In multi-service systems, plan log volumes, upload retention, database logs, and Docker's logging backend as distinct disk budgets.

## 13. When the Disk Fills Up: Investigating Without Deleting Needed Data

When a host hits `No space left on device`, classify risks **before running cleanup commands**. A reckless prune can wipe images needed for rollback, CI build caches, or unbacked-up volume data.

```mermaid
flowchart TD
    A["ENOSPC / high disk usage"] --> B["Run df -h and df -i on daemon host"]
    B --> C["docker system df -v and docker ps --size"]
    C --> D{"Largest space consumer?"}
    D -->|"Logs"| E["Inspect LogConfig/LogPath, rotation, collector"]
    D -->|"Volume / bind"| F["Identify business data, backups, retention"]
    D -->|"Writable layer"| G["Check wrong write path or copy-up"]
    D -->|"Image / build cache"| H["Evaluate unused images/cache"]
    E --> I["Set limits and data-reduction plan"]
    F --> I
    G --> I
    H --> I
    I --> J["Clean selectively; monitor free bytes/inodes"]
```

### Step 1 – Identify Whether Bytes or Inodes Ran Out

On the Linux daemon host:

```bash
df -h
df -i
```

If disk bytes remain free yet inodes hit 0, there are likely vast numbers of small files. Tightening size-based log limits will not fix an app generating endless tiny files inside a volume.

On Docker Desktop, also inspect **Desktop's virtual disk limit/usage** and host OS free space. The Docker daemon inside the VM can run out of virtual disk space even when the host SSD has plenty of room.

### Step 2 – Classify Docker Sources

```bash
docker system df -v
docker ps --size
docker volume ls
docker buildx du
```

These totals will not sum neatly to `df -h` because filesystems hold non-Docker files, while bind mounts, external log backends, and virtual disks use separate accounting.

### Step 3 – Find Containers With Abnormal Logs or Writes

```bash
docker ps -a

docker inspect CONTAINER \
  --format 'log={{json .HostConfig.LogConfig}} path={{.LogPath}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

On a running container with shell tools:

```bash
docker exec CONTAINER sh -c '
  du -sh /tmp /var/log /data 2>/dev/null || true
'
```

**Never blindly interpret `du -sh /data` as writable layer usage.** If `/data` is a volume, that usage belongs to the volume. Inspect mount metadata first.

### Step 4 – Pick the Lowest-Risk Action

| Identified Cause | Sensible Action | What to Avoid |
| --- | --- | --- |
| `json-file` logs growing too fast | Configure rotation, reduce noisy logs, recreate container when permitted | Manually truncating log files managed by the daemon |
| App logging into writable layer | Switch logs to stdout/collector or proper log-file policy | Simply restarting and calling it fixed |
| Database/volume growing | Apply retention/backup/compaction per app and capacity plan | Deleting volumes or DB files manually |
| Bind mount holding old uploads | Identify data owner and retention, back up, then clean selectively | Wiping the mounted directory just because `docker system df` ignores it |
| Obsolete build cache | Prune the specific builder per policy, accepting slower cold builds | Pruning everything without checking CI jobs |
| Unreferenced old images | Verify rollback needs, delete specific unused images | Deleting all images on a live host |
| Writable layer bloated by wrong path | Fix mount/path and migrate data before recreating | Running `docker rm -f` before backing up needed data |
| Desktop VM disk image bloated | Use Desktop-supported disk management/reclaim | Editing VM disk files while Docker runs |

**Step 5 – Verify the Outcome:** re-check `df -h`, `df -i`, `docker system df -v`, and affected logs/volumes; watch growth rates after fixing. Do not stop just because a few GiB were freed—an unfixed writer will fill the disk again.

## 14. Cleanup Commands: Distinguishing Blast Radius

| Command | Target Objects | Risk |
| --- | --- | --- |
| `docker rm CONTAINER` | Stopped container and its writable layer/logs | Loses data not stored outside the container |
| `docker rm -f CONTAINER` | Force-stops and removes container | Service disruption, risk of losing unflushed writes |
| `docker container prune` | Stopped containers matching filter | Deletes writable layers of stopped containers you might still need to inspect |
| `docker image prune` | Unused images matching filter | May delete local images needed for rollback |
| `docker builder prune` | Build cache of the matching builder backend | Slows future builds; may wipe CI cache |
| `docker buildx prune --builder NAME` | Cache of the specified Buildx builder | Must target the right builder and retention |
| `docker volume rm NAME` | One specified volume | **Permanent volume data loss** |
| `docker volume prune` | Unused volumes matching filter | May wipe unattached volumes holding needed data |
| `docker compose down` | Stops/removes project containers and networks per Compose rules | Service downtime; named volumes normally survive |
| `docker compose down -v` | Also removes Compose-managed/anonymous volumes | **Can destroy business data** |
| `docker system prune --volumes` | Broad sweep of unused resources including eligible volumes | Wide blast radius; easy to delete critical data |

In particular, **"no container currently attached" does not mean a volume is unneeded**. It may hold backups, data for a temporarily stopped service, or a dataset awaiting migration.

In production, always check inventory, ownership, release policy, backups, and rollback plans before deleting anything. Prefer targeted removal by explicit name/ID.

## 15. Disk Security and Supply Chain Considerations

Disk usage is not merely a capacity metric; it affects **system availability, data security, and forensics**.

- **Logs containing secrets:** stdout/stderr or volume log files may capture tokens, internal URLs, or PII. Rotation caps size, yet does not replace redaction, access control, encryption, and policy-compliant retention.
- **Volumes with sensitive data:** must never be wiped by an automated disk-cleanup script oblivious to data ownership.
- **Images and build cache:** may retain artifacts from earlier stages, including secrets leaked during builds. Only import/export cache from trusted sources and never bake secrets into layers.
- **Disk exhaustion as an availability risk:** uncontrolled uploads or log spam can fill disks, halting DB writes or service startups. Enforce quotas, rate limits, alerts, and input controls.
- **Isolate critical storage areas:** consider separate filesystems/volumes for DBs, logs, and build cache so one noisy source cannot starve the whole host.
- **Regular backups and restore drills:** images can be rebuilt, whereas business data in volumes needs tested recovery procedures and consistency checks.
- **Preserve logs for investigations:** keeping only two tiny log files may violate audit needs. Forward logs to controlled centralized storage rather than setting infinite `max-file`.
- **Least-privilege containers:** restrict writable paths; if an app only writes to `/data`, consider a read-only root filesystem paired with intentional data/tmpfs mounts.

### Read-Only Root Filesystem With Explicit Writable Paths

Example:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c '
    echo temporary > /tmp/note
    echo persistent >> /data/event.log
  '
```

This design stops the app from writing arbitrarily into the writable rootfs, yet **does not cap** the size of volume `app-data`. Nor does it prevent a process from filling tmpfs up to memory limits without proper resource policies.

## 16. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "A 200 MiB image means the container cannot use over 200 MiB of disk." | **False** | Writable layer, volumes, logs, and cache can easily exceed the image size |
| "Writing to a named volume increases `SizeRw` accordingly." | **False** | That data belongs to the volume, not the writable layer |
| "`docker ps --size` includes all log files and bind mounts." | **False** | It is not a comprehensive disk report |
| "Running `rm` on an image file inside a container shrinks the image." | **False** | Lower image layers are immutable; whiteouts merely hide files |
| "Editing one byte of an image file adds only one byte to the upper layer." | **False in many setups** | Copy-up may copy a large file into the writable layer |
| "`docker stop` cleans up the writable layer." | **False** | The container remains; removing the container deletes the writable layer |
| "Deleting a container deletes its named volume." | **False** | Named volumes have an independent lifecycle |
| "`--memory 512m` sets a 512 MiB limit on volumes." | **False** | Memory limits are not disk quotas |
| "`--storage-opt size` works on every driver." | **False** | Depends on storage driver, backing filesystem, and quota support |
| "`docker logs --tail 100` caps stored logs to 100 lines." | **False** | It only limits **how many lines are displayed** |
| "Docker's logging driver rotates `/data/app.log` written by the app." | **False** | Drivers only manage streams they capture (`stdout/stderr`) |
| "`log-opts` edited in `daemon.json` automatically apply to old containers." | **False** | Existing containers generally require recreation |
| "Tmpfs is a persistent disk solution." | **False** | It is a temporary filesystem backed by memory resources |
| "`docker volume prune` is safe whenever no container is attached." | **False** | Unattached volumes may still hold valuable data |
| "`docker system df` matches `df -h` on the Docker host." | **False** | Scopes differ and non-Docker files exist on the host |
| "Deleting images in Docker Desktop immediately shrinks the VM disk file." | **False** | Compaction/space reclamation depends on environment mechanics |

## 17. Self-Check Exercises and Questions

**Exercise 1 – Three write locations.** A container holds a 100 MiB file at `/tmp/cache.bin`, a 2 GiB file at `/data/db.bin` where `/data` is a named volume, and 1 GiB of stdout logs managed by `json-file`. Can `docker ps --size` show a 3.1 GiB total? Why?

**Exercise 2 – Copy-up.** An image contains a 500 MiB `/opt/model.bin`. A process inside the container edits the header of that file. Why might the writable layer grow substantially? What happens if the container deletes that file?

**Exercise 3 – Removing a container.** Container `db` stores primary data in named volume `db-data` yet keeps a private cache in the writable layer. After `docker rm -f db`, what data is expected to remain? What should you do if the cache also needs to persist?

**Exercise 4 – Log rotation.** An app prints 10 KiB/s continuously to stdout on a daemon using `json-file` with no `max-size`. After a few days the host nearly runs out of disk. Propose an appropriate logging config, retention policy, and monitoring setup.

**Exercise 5 – Application log file.** Compose sets `logging.driver=local` and `max-size=10m`, yet `/data/logs/app.log` inside a named volume grows to 20 GiB. Why didn't `max-size` stop this file? What would you change?

**Exercise 6 – Measurement mismatch.** `docker system df -v` reports small containers yet the Linux host filesystem is nearly full. Name at least five other sources to inspect beyond the writable layer.

**Exercise 7 – Quotas.** Why isn't `docker run --memory 256m` enough to cap a database volume at 5 GiB? Would `--storage-opt size=5G` cap that volume?

**Exercise 8 – Compose down.** Compare `docker compose down` and `docker compose down -v` when a project includes a database on a named volume. When can one command wipe irrecoverable data?

**Exercise 9 – Disk full despite free GiB.** `df -h` shows 20 GiB free, yet the app fails to create new files and `df -i` shows zero free inodes. What kind of workload causes this, and how should you investigate?

**Exercise 10 – Desktop disk.** After pruning, the Docker CLI reports reclaimable space dropped, yet Docker Desktop's disk image file on the host has not shrunk proportionally. Why doesn't this necessarily mean pruning failed?

**Exercise 11 – Security.** A team proposes disabling all logs to save disk while running `docker volume prune` nightly. Identify the operational risks and propose a safer design.

### Guided Answers

1. Do not expect that. `SizeRw` reflects the writable layer (~100 MiB plus overhead/metadata), excluding named volumes and logging drivers as one grand total.
2. Overlay-style CoW may copy-up the lower-layer file; deleting it in container view creates a whiteout without removing bytes from the image layer.
3. Named volume `db-data` survives; cache in the writable layer is lost unless backed up beforehand. Classify persistent data early and mount it separately.
4. Use `local` or `json-file` with `max-size`/`max-file`, recreate containers cleanly, ship to centralized logging, and alert on disk/retention; never manually truncate driver-managed files.
5. `logging` governs only driver-captured `stdout/stderr` streams; configure app-level log rotation, a collector, or switch app logging to stdout per requirements.
6. Named volumes, bind mounts, Docker logging drivers, BuildKit cache, images, containerd store, non-Docker host files, inodes, and Docker Desktop VM filesystems.
7. `--memory` limits RAM; `--storage-opt` (where supported) targets only the writable layer; volumes require backend quotas or app-level policies.
8. `down` normally keeps named volumes; `down -v` can delete volumes and data. Delete only with explicit confirmation, backups, and a proper plan.
9. Huge numbers of tiny files, log shards, or cache entries; check inodes per filesystem and directory before selective cleanup.
10. Reclaiming logical space inside the VM differs from shrinking the host's virtual disk-image blocks; Desktop compaction/reclaim mechanics apply.
11. Disabling logs blinds incident investigations, and `volume prune` can wipe databases/backups. Use rotation/retention, centralized logging, quotas, monitoring, and approved allowlists for cleanup.

## References

- [Docker Docs – Storage overview](https://docs.docker.com/engine/storage/): image layers, writable layer, and choosing volumes/bind mounts/tmpfs.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle and persistent data management.
- [Docker Docs – Configure logging drivers](https://docs.docker.com/engine/logging/configure/): default drivers, `local`, `json-file`, and log options.
- [Docker Docs – JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): `max-size`, `max-file`, and rotation.
- [Docker CLI – docker system df](https://docs.docker.com/reference/cli/docker/system/df/): Docker disk usage statistics.
- [Docker CLI – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting mounts, logs, and size fields where supported.

## Conclusion

**A container does not have one single "disk size."** Image layers are shared; the writable layer tracks container-private changes; volumes/bind mounts keep data outside the writable layer; `stdout/stderr` logs are handled by logging drivers; and BuildKit cache follows its own lifecycle. A tiny edit to an image file can trigger copy-up, while a database volume or log file can fill the disk even while `docker ps --size` shows a tiny container.

To manage disk properly, first **identify which storage subsystem the path the app writes to actually belongs to**, then pick the matching inspection tool: `docker inspect`, `docker system df -v`, `docker ps --size`, `docker volume inspect`, `docker logs`, and `df`/`du` on the corresponding host. Configure rotation for Docker logs, retention/quotas for business data, keep persistent data out of the writable layer, and monitor both bytes and inodes.

When freeing space, clean up verified objects explicitly and keep backups of needed data. Separating **container lifecycle, data, and logging** is the foundation for a stable, optimizable, and safe long-running Docker host.
