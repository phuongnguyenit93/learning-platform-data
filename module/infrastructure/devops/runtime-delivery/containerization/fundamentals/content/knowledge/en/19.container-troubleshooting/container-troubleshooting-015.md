# Disk Space Exhaustion from Images, Build Cache, Writable Layers, or Logs

A Docker host can run out of disk space even while every container reports `running`. Space may be consumed by images and shared layers, build cache, container writable layers, volumes, logs, or other files inside the Docker data-root. Simply deleting a few files inside a container often fails to solve the problem because the real data lives in another layer or the host filesystem has exhausted inodes.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study images, layers, runtimes, filesystems, and container lifecycles. This lesson explains how to identify which filesystem is full, trace Docker disk usage, distinguish storage areas, clean up safely by risk level, and set limits so the incident does not recur.

## 1. Identifying Symptoms and Scope

Common signs:

- Docker builds or pulls fail with `no space left on device`.
- Containers fail to write files, logs, or temporary data.
- Applications report database write errors, upload failures, or file creation errors.
- The Docker daemon cannot create new containers.
- Logs grow rapidly while the filesystem holding Docker data-root nears 100%.
- One tool reports free bytes, yet file creation still fails due to inode exhaustion.
- Docker Desktop warns its virtual disk image is nearly full even though the host drive has free space.

Failures can occur on different filesystems. Examples:

| Exhausted Area | Possible Consequence |
|---|---|
| Filesystem holding Docker data-root | Pull, build, container creation, or layer writes fail |
| Filesystem holding a bind mount | App fails to write mounted data |
| Filesystem holding a named volume | Database or app fails to write persistent data |
| Filesystem holding host logs/journal | Logging pipeline and system services fail |
| Inode table | Cannot create new files despite free byte capacity |
| Docker Desktop virtual disk | Containers cannot write even though host disk has free space |

Never start by deleting images or volumes blindly. First identify the full filesystem and what kind of data occupies it.

## 2. Checking Host Filesystem Space and Inodes

On a Linux host:

~~~bash
df -hT
df -i
~~~

- `df -hT` displays capacity, used, available, and filesystem type.
- `df -i` displays inode utilization.

If a filesystem shows plenty of free bytes yet inodes are at 100%, applications still hit `No space left on device` when creating new files. This usually points to huge numbers of small files, caches, or fragmented log files.

Check mount points:

~~~bash
findmnt
~~~

Identify which filesystem backs Docker's data directory. Never assume Docker always stores data at `/var/lib/docker`; location varies with `data-root`, rootless mode, or platform settings.

Print Docker data-root:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

Verify whether the Docker daemon still responds to queries. When a filesystem nears full capacity, Docker commands can lag or fail; you can still rely on `df` and OS utilities to inspect the host.

## 3. Distinguishing Docker Data-Root from Application Data Directories

Docker Engine stores image metadata, container metadata, writable layers, volumes, and runtime state under daemon-managed locations. On Linux, Docker's default data-root is often `/var/lib/docker`, though never rely blindly on defaults. Some Docker Engine setups use the `containerd` image store, placing image content and snapshots under `containerd`'s root (commonly `/var/lib/containerd`); in that case, not all image storage sits under Docker's data-root.

Applications can also write to:

- The container's writable layer.
- Docker-managed named volumes.
- Bind mounts pointing to host directories.
- External filesystems or storage services.

Inspect a container's mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

`Source` reveals the host path for bind mounts or volume mounts. If app data sits on a bind mount, space may be consumed on a different host filesystem than Docker data-root.

Never conclude Docker images filled the disk just because the filesystem containing Docker is full. Check images, caches, layers, logs, volumes, and non-Docker host data.

## 4. Using `docker system df` to Measure Docker Usage

Summary command:

~~~bash
docker system df
~~~

Detailed breakdown:

~~~bash
docker system df -v
~~~

Output typically groups usage into:

| Category | Contents |
|---|---|
| Images | Images and image layers |
| Containers | Container writable layers |
| Local Volumes | Docker-managed volumes |
| Build Cache | Build-process caches |

Size and reclaimable columns are estimates calculated by Docker. Image layers may be shared across multiple images; never sum individual image sizes as if all layers were independent. Nor does "reclaimable" automatically mean deleting an item is safe under your organization's deployment policy.

Inspect active images and containers:

~~~bash
docker image ls
docker ps -a --size
~~~

`docker ps -a --size` displays container writable-layer sizes and virtual sizes where supported by the CLI. Virtual size includes shared image layers, so never sum rows directly to compute physical disk consumption.

## 5. Understanding Storage Consumers

<table>
<tr><th>Source</th><th>Characteristics</th><th>How to Investigate</th></tr>
<tr><td>Images/layers</td><td>Pulled or built artifacts; layers may be shared</td><td><code>docker system df -v</code>, <code>docker image ls</code></td></tr>
<tr><td>Build cache</td><td>Intermediate BuildKit or builder layers/cache</td><td><code>docker buildx du</code>, <code>docker system df -v</code></td></tr>
<tr><td>Writable layer</td><td>Writes into container's own filesystem</td><td><code>docker ps -as</code>, <code>docker diff</code></td></tr>
<tr><td>Container logs</td><td><code>stdout</code>/<code>stderr</code> stored or forwarded by logging driver</td><td><code>docker inspect</code>, logging driver options</td></tr>
<tr><td>Volumes/bind mounts</td><td>Persistent data or mounted host directories</td><td><code>docker volume ls</code>, <code>docker inspect</code>, <code>du</code></td></tr>
</table>

A host can fill from several sources at once. Clearing cache without bounding logs often frees space only temporarily.

## 6. How Images and Layers Consume Space

Docker images are built from immutable layers. Multiple images—such as services sharing a common base image—share underlying layers. Docker stores only one copy of a shared layer in the storage backend when content and digest match.

Common reasons image storage grows:

- Pulling many versions or tags of the same application.
- Large base images or unnecessary packages.
- Builds generating numerous test images and stale tags.
- Missing or misconfigured multi-stage builds leaving toolchains in runtime images.
- Unreferenced old images never pruned.
- CI runners accumulating images across jobs.

List images:

~~~bash
docker image ls
docker system df -v
~~~

Inspect layer history for an image:

~~~bash
docker history --no-trunc payments-api:2.7.0
~~~

`docker history` reveals layers and build commands, though displayed sizes do not always equal physically reclaimable space because layers may be shared.

## 7. Pruning Images by Impact Level

Remove dangling images (typically untagged images):

~~~bash
docker image prune
~~~

Remove all images unreferenced by any container:

~~~bash
docker image prune -a
~~~

Before running `-a`, verify:

- Whether any image is kept for emergency rollbacks or deploys.
- Whether pipelines rely on local image caches.
- Whether the registry still holds the exact digest for re-pulling.
- Whether the host can reach the registry or operates offline.
- Whether re-pulling would strain network bandwidth or recovery time.

Docker normally protects images actively used by containers. However, an image with no current container reference may still be an intentionally staged rollback artifact.

Tags alone are not unique proof of a release. Record digests and release inventories before pruning old images.

## 8. Build Cache and BuildKit

Build cache lets Docker/BuildKit reuse outputs from unchanged build steps. Caching speeds builds yet can consume substantial space, especially on long-lived builders or multi-project CI runners.

Check cache usage:

~~~bash
docker system df -v
docker buildx du
~~~

`docker buildx du` inspects the active builder's cache. If multiple builders exist, verify the active builder context before cleaning:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Exact commands and output vary by Docker/Buildx version. Use `docker buildx du` for Buildx builders; `docker system df -v` gives Docker Engine's combined view. Check `docker buildx --help` on your environment.

## 9. Selectively Pruning Build Cache

Prune unused cache:

~~~bash
docker builder prune
~~~

Prune only cache older than a duration:

~~~bash
docker builder prune --filter until=168h
~~~

For a specific Buildx builder:

~~~bash
docker buildx prune --filter until=168h
~~~

Prune commands usually prompt for confirmation. Pass `--force` only inside controlled automation with an explicit cache policy.

Clearing cache forces future builds to rerun steps, lengthening build times and dependency downloads. It does not delete source code or images referenced by containers, though it can slow pipelines.

Never wipe all cache across every builder on a shared host by default. Verify the builder and cache scope first.

## 10. Container Writable Layers

When a container runs, filesystem writes outside mounts normally land in its writable layer—for example:

- Temp files written into `/tmp`.
- Packages installed interactively inside a running container.
- Logs written to `/var/log` inside the container.
- App caches or uploads saved to an unmounted directory.

The writable layer is tied to the container's lifecycle and disappears when the container is removed. Long-lived data belongs on volumes or bind mounts.

View container sizes:

~~~bash
docker ps -as
~~~

View paths modified relative to the image:

~~~bash
docker diff api
~~~

`docker diff` displays:

- `A`: added path.
- `C`: changed path.
- `D`: deleted path.

`docker diff` does not report byte sizes per path. Use filesystem utilities inside the container or on host mounts to locate large directories.

## 11. Finding Large Files in the Writable Layer

If the image includes `du`:

~~~bash
docker exec api sh -c 'du -xhd1 / 2>/dev/null | sort -h'
~~~

Drill down into large directories:

~~~bash
docker exec api sh -c 'du -xhd1 /var 2>/dev/null | sort -h'
~~~

Minimal images may omit `sh`, `du`, and `sort`. Use image-compatible diagnostics or a dedicated debug container rather than installing utilities into production images for one-off checks.

Cross-reference with:

~~~bash
docker diff api
docker inspect --format '{{json .Mounts}}' api
~~~

If a large directory sits on a volume or bind mount, deleting the container will not free that space. Manage data on the corresponding volume or host filesystem.

## 12. Never Directly Delete Docker's Internal Storage Data

On Linux, storage drivers like `overlay2` store data under Docker data-root. Directories such as `overlay2`, `containers`, `image`, and `buildkit` are managed by Docker Engine.

Never run `rm -rf` inside Docker data-root while the daemon is active. Direct deletion can:

- Corrupt metadata or layer references.
- Leave images and containers inconsistent.
- Prevent the daemon from starting or deleting resources.
- Accidentally destroy kept volumes or logs.

To inspect the writable layer's host path, read metadata:

~~~bash
docker inspect --format '{{json .GraphDriver.Data}}' api
~~~

Fields in `GraphDriver.Data` vary by storage driver. Use them strictly for read-only investigation—never edit or delete contents directly. Use Docker CLI/API to manage resource lifecycles.

## 13. Container Logs Can Fill the Disk

When apps write continuously to `stdout`/`stderr`, the logging driver can store logs locally. With `json-file` without rotation configured, log files can grow without bound.

Check logging driver:

~~~bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

Locate the container log file path if supported by the driver:

~~~bash
docker inspect --format '{{.LogPath}}' api
~~~

`LogPath` may be empty for remote logging drivers or setups that do not write local files. Never assume all logs live at one fixed path.

If the app writes its own log files inside the container, `docker logs` does not manage them. Determine whether those log files sit in the writable layer, a volume, or a bind mount before taking action.

## 14. Configuring Log Rotation for `json-file`

With `json-file`, cap file size and count:

~~~bash
docker run -d --name api \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

This caps each log file at 10 MB and retains up to five rotated files per driver rotation rules.

Set daemon defaults on Linux Engine in `/etc/docker/daemon.json`:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5"
  }
}
~~~

Values inside `log-opts` must be strings. After updating daemon configuration, apply per host operational procedures. New defaults apply only to containers created afterward; existing containers must be recreated to adopt the new options.

Never manually edit or truncate Docker's internal log files while the daemon holds them open. Update logging driver config and recreate containers properly.

## 15. The `local` Driver and Remote Logging

Docker includes a `local` logging driver designed for efficient storage with built-in default rotation. You can also specify explicit options:

~~~bash
docker run -d --name api \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

Remote logging drivers—such as `journald`, `syslog`, Fluentd, or cloud log agents—offload logs outside Docker data-root. However, remote backends can still fill up or drop data; manage retention, buffering, and retries at the destination.

With some remote drivers, Docker maintains a dual-logging cache to support `docker logs`. Exact behavior depends on driver and configuration; never treat local caches as long-term archives.

Once logs ship to a backend, manage queries and retention there, checking permissions, networking, TLS, and storage costs.

## 16. `journald` and Host Service Logs

On Linux hosts, `journald` may store Docker daemon and container logs if configured as the logging driver. Journal disk usage grows independently of Docker `json-file` logs.

Check:

~~~bash
journalctl --disk-usage
~~~

Review journal retention and size caps per your distro/systemd config. Vacuum journals by age or size using systemd tools:

~~~bash
sudo journalctl --vacuum-time=7d
~~~

Or:

~~~bash
sudo journalctl --vacuum-size=1G
~~~

Vacuum deletes older journal entries per the chosen criteria; verify retention and audit policies before running. Never delete journal files manually while `journald` is running.

## 17. Volumes and Bind Mounts Can Also Fill Disks

Volumes store data meant to outlive container recreations. Databases, file uploads, and persistent queues can grow volume usage significantly.

List volumes:

~~~bash
docker volume ls
docker system df -v
~~~

Inspect container mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' database
~~~

For local-driver volumes, inspect the volume to find its mountpoint:

~~~bash
docker volume inspect database-data
~~~

Mountpoints usually sit inside Docker data-root, though exact paths depend on driver. With bind mounts, data lives at the host source path.

Never delete a volume to reclaim space before identifying its data and backups. A volume may hold the system's only database copy.

## 18. Why Deleting Files Inside a Container Does Not Always Reclaim Space

Image layers are immutable. If a file is created in an earlier image layer and deleted in a later layer, bytes from the earlier layer still exist in image storage. The unified filesystem shows the file deleted, yet the underlying artifact bytes remain.

Unoptimized Dockerfile example:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y build-essential
RUN apt-get purge -y build-essential && rm -rf /var/lib/apt/lists/*
~~~

Earlier layers still retain installed packages and downloaded data. Combine install and cache cleanup in the same layer:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*
~~~

When build tools are needed only during compilation, use multi-stage builds so toolchains never enter the runtime image:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Adjust versions and toolchains for your project. The goal is shipping only required runtime artifacts in the final image.

## 19. Handling Deleted Files Still Held Open by Processes

On Linux, if a process holds a file open and its directory entry is unlinked, disk blocks are not reclaimed until the process closes the last file descriptor.

Find unlinked yet still-open files:

~~~bash
sudo lsof +L1
~~~

If a large unlinked log file appears, identify the owning process/container and trigger log rotation/reopen or a controlled restart. Never kill processes or restart databases just to free disk without evaluating impact.

This commonly happens with misconfigured log rotation, apps still writing to unlinked files, or host services holding old files open.

## 20. Safe Cleanup Workflow

Execute in order:

1. Identify the full filesystem with `df -hT` and `df -i`.
2. Locate Docker data-root via `docker info`.
3. Get an overview with `docker system df -v`.
4. Identify the primary consumer: images, build cache, writable layers, logs, volumes, or bind mounts.
5. Note resources needed for rollback, offline recovery, and app data.
6. Prune stale cache or dangling images first if they can be rebuilt or re-pulled.
7. Address log growth via rotation/retention and proper backends.
8. Remove stopped containers only after confirming writable-layer data is unneeded.
9. Re-check disk space and inodes after each cleanup group.
10. Set alerts and capacity policies to catch growth early next time.

Never run broad prune commands without inspecting the resource list and blast radius first.

## 21. Prune Commands and Their Blast Radius

| Command | Impact | Notes |
|---|---|---|
| `docker image prune` | Removes dangling images | Verify needed images first |
| `docker image prune -a` | Removes all unreferenced images | May require re-pulling rollback images |
| `docker container prune` | Removes stopped containers | Container writable layers are lost |
| `docker builder prune` | Removes unused build cache | Subsequent builds may run slower |
| `docker buildx prune` | Prunes active builder cache | Verify the targeted builder |
| `docker network prune` | Removes unused networks | Check automated network dependencies |
| `docker volume prune` | Removes unused volumes per version/flag rules | Risk of losing persistent data |
| `docker system prune` | Cleans multiple unused resource classes | Review confirmation and scope carefully |

`docker system prune` is not a universal cure for every disk-full error. It does not remove active data, bind-mount files, non-Docker host logs, or referenced volumes.

Never pass `--volumes` casually. A volume holding application data may have no active container momentarily yet remain critical for recovery. Back up and confirm ownership before removing any volume.

## 22. Reclaiming Space by Scenario

**Large build cache**

~~~bash
docker buildx du
docker buildx prune --filter until=168h
~~~

**Unused old images**

~~~bash
docker image ls
docker image prune -a
~~~

Run prune only after confirming images can be re-pulled and are not needed for rollback or offline operation.

**Stopped containers holding large writable layers**

~~~bash
docker ps -a --size
docker diff <container>
~~~

Inspect data before removing:

~~~bash
docker rm <stopped-container>
~~~

Remove only if writable-layer contents are disposable. If needed, copy/export or migrate to a volume with backups first.

**Rapidly growing Docker logs**

Inspect driver/options and apply rotation for new containers or perform controlled recreation. For `json-file`, set `max-size` and `max-file`; for `journald`/remote drivers, manage retention at the backend.

**Large volumes or bind mounts**

Check application data, retention, backups, and owners. Clean up via database/object-store/application maintenance procedures rather than using Docker prune as a substitute for data management.

## 23. Docker Compose Logging and Resource Configuration

Compose configures logging per service:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"

  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Check resolved config:

~~~bash
docker compose config
~~~

Apply updated logging config:

~~~bash
docker compose up -d --force-recreate api worker
~~~

Containers must be recreated to pick up new logging options. Before recreating, confirm graceful shutdown and ensure persistent data lives in volumes or bind mounts.

Compose does not enforce quotas across all disk usage types. To cap app storage, use volume quotas or underlying filesystem quotas and monitor usage.

## 24. Docker Desktop and Virtual Disks

Docker Desktop typically stores Linux container data inside a Desktop-managed virtual disk. Available space inside the Linux guest can differ from the virtual disk image file size on the Windows/macOS host.

After deleting images or caches inside the Linux VM:

- The guest filesystem gains free blocks.
- The host virtual disk file may not shrink immediately.
- Reclaim/compaction behavior depends on Docker Desktop version, backend, and virtual disk format.

Check Docker Desktop disk usage in Desktop's settings/diagnostics UI for your version. Use Desktop-supported disk management/compaction tools; never manually delete or edit virtual disk files while Docker Desktop is running.

## 25. Inode Exhaustion Despite Free Bytes

If `df -h` shows free bytes yet file creation fails, check:

~~~bash
df -i
~~~

Find directories packed with small files:

~~~bash
sudo du --inodes -x -d 3 /var 2>/dev/null | sort -n
~~~

Exact `du` flags vary by version. On filesystems with millions of files, inode scans consume heavy time and I/O; schedule during maintenance windows on busy hosts.

Common culprits:

- Object-per-file caches.
- Log spools or queues generating thousands of tiny segments.
- Apps creating temporary files without cleanup.
- Build or package caches with heavy metadata.
- Upload directories lacking retention policies.

Resolving inode exhaustion requires deleting or consolidating files per data policy. Expanding byte capacity does not necessarily add inodes if the filesystem uses a fixed inode table.

## 26. Monitoring Usage and Setting Alert Thresholds

Monitor at least:

- Byte usage percentage of the filesystem holding Docker data-root.
- Inode usage percentage.
- Total image size and stale image count.
- Build cache size per builder.
- Container writable-layer sizes.
- Log growth rate and retention.
- Volume and bind-mount usage.
- Count of disk-related pull/build failures.

Alert well before hitting 100%. Thresholds depend on growth rate and remediation lead time: a host growing tens of GB per hour requires an earlier alert than one growing a few MB per day.

Periodically capture snapshots:

~~~bash
df -hT
df -i
docker system df -v
docker buildx du
docker ps -as
~~~

Store snapshots over time to spot growth trends rather than reacting only after disk exhaustion.

## 27. Troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `docker pull` or build reports no space | Docker data-root or build cache full | `df -hT`, `docker system df -v`, `docker buildx du` |
| `docker system df` looks low yet host disk is full | Bind mounts, host logs, journal, or non-Docker files | Check host filesystems with `du`, mounts, and journals |
| Container size grows continuously | Writable layer or app writing unbounded files | `docker ps -as`, `docker diff`, `du` |
| Abnormally huge log files | Missing rotation or app logging to custom file | Inspect logging driver, `LogPath`, and app log paths |
| Deleted images yet disk barely drops | Shared layers or space held by cache/logs/volumes | Review `docker system df -v` across all categories |
| Deleted file yet space not freed | Process holds open file descriptor | `lsof +L1` |
| Free bytes remain yet cannot create files | Inodes exhausted | `df -i` |
| Builds slow down after pruning | Build cache cleared | Review cache retention and builder setup |
| Docker Desktop disk image stays large | Virtual disk not compacted/reclaimed | Check Desktop disk management tools |
| Database volume consumes large space | Growing tables, WAL, backups, or retention | Use DB admin tools and backup policies |

## 28. Disk-Full Incident Response Checklist

- [ ] Identified full filesystem with `df -hT` and `df -i`.
- [ ] Identified actual Docker data-root.
- [ ] Measured images, containers, volumes, and build cache via `docker system df -v`.
- [ ] Inspected builder cache via `docker buildx du`.
- [ ] Inspected writable layers via `docker ps -as` and `docker diff`.
- [ ] Checked log driver, rotation, `LogPath`, and backend retention.
- [ ] Checked bind mounts and volumes on their host filesystems.
- [ ] Checked for unlinked open files if space was not reclaimed.
- [ ] Avoided direct deletion inside Docker internal storage directories.
- [ ] Avoided pruning volumes before verifying backups and data ownership.
- [ ] Cleaned one resource group at a time and re-measured afterward.
- [ ] Verified `docker build`/`pull`/`create` work again.
- [ ] Configured alerts for bytes, inodes, and log/cache growth rates.

## 29. Key Takeaways

- Disk exhaustion can be byte exhaustion or inode exhaustion; always check both `df -hT` and `df -i`.
- Docker data-root is not guaranteed to be at the default path; confirm via `docker info`.
- `docker system df -v` categorizes images, containers, volumes, and build cache.
- Image layers can be shared; displayed size does not equal physically reclaimable space.
- Build cache speeds builds yet needs builder/CI retention policies.
- Writable layers belong to containers; persistent data belongs on volumes or bind mounts.
- `docker diff` lists changed paths without measuring path sizes.
- Docker logs depend on the logging driver; configure rotation and retention for your backend.
- Never manually delete files inside daemon-managed Docker data-root.
- Pruning images, caches, or containers can impact rollbacks or build speed; pruning volumes risks permanent data loss.
- Unlinked files still held open by processes continue consuming disk space.
- Docker Desktop virtual disks may not shrink immediately after pruning.
- Monitor space, inodes, and growth rates to intervene well before 100%.

Disk exhaustion must be resolved based on the actual consumer. Separating images/layers, build cache, writable layers, logs, and volumes enables cleaning the right target safely, protecting vital data, and establishing rotation and retention so Docker hosts stay healthy.
