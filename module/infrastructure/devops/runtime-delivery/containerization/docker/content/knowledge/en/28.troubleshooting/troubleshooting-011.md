# Host Disk Exhaustion and How to Identify Space Consumers

## 1. When a Docker Host Reports Disk Full: Do Not Delete Before Knowing Who Owns the Data

A Docker host running APIs, databases, and build jobs suddenly encounters `no space left on device` errors. New deployments fail, PostgreSQL cannot write WAL, the application cannot create temporary files, BuildKit cannot export image layers, and the logging system continuously reports errors. The operator checks `docker images` and notices many old images, so they consider running:

```bash
# DO NOT run reflexively before verifying scope and data.
docker system prune -a --volumes
```

This is a **dangerous** choice: the command can remove containers, images, caches, networks, and volumes according to Docker Engine conditions. A volume not currently referenced by any container may still contain **database backups, data from a paused service, or data needed for recovery**. Mistakenly pruning it can turn a disk-space incident into a data-loss incident.

To handle this properly, three questions must be answered:

1. **Which filesystem is actually out of space?** The root filesystem, the partition containing Docker data-root, a bind mount, the filesystem holding logs, a temporary directory, or a Docker Desktop VM disk?
2. **Which objects are occupying space?** Image layers, writable layers, named volumes, application data, container logs, BuildKit cache, OS journals, files deleted while still held open by a process, or another source?
3. **What can be freed without losing critical state?** Build cache that is no longer needed, rebuildable artifacts, expired logs, verified stopped containers, or data with an owner requiring retention/backup?

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, covering Docker Engine, images/containers, networks, volumes, Dockerfile, BuildKit, Compose, resources, supply-chain security, and safe operations.

After this lesson, you will be able to:

- Distinguish **block capacity exhaustion**, **inode exhaustion**, **quota limits**, and **storage errors** that share similar symptoms.
- Use `df`, `du`, `docker info`, `docker system df -v`, `docker ps --size`, `docker volume inspect`, and `docker inspect` appropriately.
- Read **shared layers / unique layers / reclaimable** figures without double-counting or misunderstanding reclaimability.
- Investigate Docker container logs, BuildKit cache, named volumes, bind mounts, container writable layers, and host logs.
- Understand why `du` can report less than `df` due to unlinked files with open file descriptors held by processes.
- Propose the **lowest-risk** space-freeing plan with backups, owners, and rollback.
- Practice creating small controlled data and logs, comparing observation tools **without trying to fill up the disk**.
- Configure logging rotation, image/cache retention, disk monitoring, alerts, and runbooks for real-world Docker environments.

## 2. Accurately Diagnosing "Disk Full": Bytes, Inodes, Quota, or I/O?

### 2.1 The `No space left on device` Message Is Not Enough to Localize the Issue

The `ENOSPC` error is commonly associated with lack of storage space, but you must check **the location and resource type**. A filesystem can have tens of GB free yet fail to create a new file because it is out of inodes. A container may hit its own storage limit even while the overall host has free space. A remote storage system may fail due to a quota/backend issue, while `df` on a mount does not reflect every constraint.

| Situation | Common Signal | Initial Check |
| --- | --- | --- |
| Filesystem out of blocks | `df -h` reports near 100% use | `df -hP`, mountpoint of the failing path |
| Filesystem out of inodes | Creating new files fails despite free GB | `df -iP`, directories with very many small files |
| Storage quota hit | Only a specific user/container/path is denied writes | Filesystem/storage driver/provider quota |
| Docker Desktop VM full | Docker reports out of disk despite free host space | Docker Desktop disk image usage/limits per version |
| Filesystem switched to read-only | Writes report `Read-only file system` | Kernel/filesystem logs, mount options, disk health |
| Disk I/O or backend error | `I/O error`, timeout | OS/storage health, dmesg, provider monitoring |
| Disk holding a bind mount is full | One service cannot write to its dedicated mount | `df` on the **actual host path** |
| Process holds a deleted file | `du` decreases but `df` remains full | `lsof +L1` or equivalent tool on the host |

**Do not automatically conclude that every write error inside a container is a Docker image layers issue.** Always tie the error to the specific path, mount, and filesystem.

### 2.2 Three Numbers That Are Not the Same

```text
Filesystem capacity: filesystem size or allocated quota
Used bytes: number of filesystem blocks accounted as used
Available bytes: number of blocks an authorized subject can use
```

On some filesystems, reserved blocks, snapshots, quotas, compression, CoW, and metadata accounting can cause `Used + Available` not to equal the total size simply. `df` and `du` measure **different things**: `df` relies on filesystem statistics, whereas `du` traverses accessible filesystem entries and sums the blocks used by files.

### 2.3 Inode Exhaustion Due to Millions of Small Files

A cache directory can hold millions of files of a few bytes each; `du` does not look very large, yet `df -i` is near 100%. Both Docker layer extraction and package managers need to allocate new inodes.

Linux command examples:

```bash
df -hP
df -iP
```

**Do not resolve this by randomly deleting files inside `overlay2` or `containerd`.** Identify the directory and application creating many files, then clean them up through the appropriate management mechanism or retention policy.

## 3. First Verify the Correct Engine, Host, and Partition

### 3.1 Docker CLI May Be Operating Against a Remote Daemon

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

- `docker context show` shows the selected context; also check relevant CLI environment variables such as `DOCKER_HOST` or `DOCKER_CONTEXT` depending on the situation.
- `docker version` verifies that the CLI/Server connection is active.
- `docker info --format` records the daemon name, Docker data-root, and storage driver for that Engine version.
- **Docker data-root is a path on the Docker daemon side**, not necessarily on the laptop filesystem running the CLI.
- With Docker Desktop, Docker Engine typically runs inside a VM; data-root is reported inside the VM, while the disk image is managed according to Desktop's mechanism.

If the context is production, record the **host ID, environment, Docker context, incident time, and responsible owner** before taking action.

### 3.2 Identify the Filesystem Containing the Failing Path

On the **Linux host running the Docker daemon** (not a different machine using a remote CLI):

```bash
df -hP /
df -iP /
```

If the Engine is rootful with the default data-root and the actual path exists, you can check:

```bash
df -hP /var/lib/docker
df -iP /var/lib/docker
```

**However, do not assume Docker always uses `/var/lib/docker`.** Docker Engine can set a different `data-root`, rootless mode uses a per-user path, or Docker Desktop stores data inside a VM. Obtain the actual value from `docker info` and inspect **on the right daemon host**.

### 3.3 Do Not Forget Other Mounts

Applications may write to:

- `/var/log` on a separate partition;
- `/data/postgres` as a bind mount to another disk;
- `/mnt/uploads` on NFS/cloud volume;
- `/tmp` or a build workspace on the root filesystem;
- Docker data-root and containerd storage on different paths depending on Engine/version.

You must run `df` **on the real path the application writes to**, not just `df /`. A container can report out of disk because a bind mount is full even when Docker data-root has plenty of space.

### 3.4 Safe Initial-Stage Commands

```bash
# Read-only information gathering; does not clean up any objects yet.
docker system df -v
docker ps -a --size
docker volume ls
docker compose ls
```

These commands build a Docker-level picture, but **do not replace host-level `df`/`du`**. Access to Docker Engine is sensitive; never expose the Docker socket to an untrusted PR job just to run these commands.

## 4. Map of Space-Consuming Sources Inside and Outside Docker

### 4.1 Investigation Flow Diagram

```mermaid
flowchart TD
    INCIDENT["ENOSPC / disk alert"] --> FS{"Which filesystem is full?"}
    FS -->|"Docker data-root"| DOCKER["docker system df -v + host du"]
    FS -->|"Bind mount / data disk"| BIND["Inspect mount + app data policy"]
    FS -->|"Host logs / tmp"| HOST["journalctl, du /var/log, temp"]
    FS -->|"Docker Desktop"| DESKTOP["Disk image / VM quota"]
    FS -->|"Inodes / quota"| QUOTA["df -i / filesystem quotas"]
    DOCKER --> TYPE{"Largest object category?"}
    TYPE -->|"Images / layers"| IMAGE["Check references / shared layers"]
    TYPE -->|"Containers"| RW["Writable layer and logs"]
    TYPE -->|"Volumes"| VOL["DB, uploads, backup / owner"]
    TYPE -->|"Build cache"| CACHE["BuildKit builders / retention"]
    IMAGE --> REVIEW["Review ownership and impact"]
    RW --> REVIEW
    VOL --> REVIEW
    CACHE --> REVIEW
    BIND --> REVIEW
    HOST --> REVIEW
    DESKTOP --> REVIEW
    QUOTA --> REVIEW
    REVIEW --> ACTION["Reduce load, clean up safely, or expand storage"]
    ACTION --> VERIFY["df + Docker inventory + app/DB health"]
```

### 4.2 Quick Localization Table

| Object | Examples | Inspection Tool | Risk If Deleted Incorrectly |
| --- | --- | --- | --- |
| **Images/layers** | Old app images, base layers | `docker system df -v`, `docker image ls` | Loss of rollback artifacts/local cache; requires re-pull |
| **Container writable layer** | Files created in `/tmp`, unmounted `/app/data` | `docker ps -a --size`, `docker diff` | Loss of data stored only inside the container |
| **Container logs** | JSON logs, local driver | `docker inspect` LogConfig/LogPath; host usage | Loss of investigation/audit evidence, logging disruption |
| **Named volumes** | PostgreSQL, Redis persistence, user uploads | `docker system df -v`, `docker volume inspect` | **Loss of business data** |
| **Bind mounts** | `/srv/uploads`, `/data/db` | `docker inspect .Mounts` + host `du` | **Loss of data outside Docker data-root** |
| **BuildKit cache** | Layers/records from build jobs | `docker buildx du`, `docker system df` | Slower subsequent builds, need to re-download dependencies |
| **Daemon/OS logs** | journald, `/var/log` | `journalctl --disk-usage`, `du` | Loss of evidence/audit trail if cleaned improperly |
| **Temporary/CI artifacts** | Test reports, archives, uploads | `du` in the specific workspace | Loss of artifacts/backups |
| **Deleted but open files** | Unlinked log with open FD | `lsof +L1` | Blocks not reclaimed until the FD is closed |
| **Filesystem metadata/snapshots** | CoW snapshots, quotas | Filesystem/provider tools | May break snapshots or the recovery chain |

### 4.3 One Root Cause Can Span Multiple Layers

For example, an application logs an error on every request:

- Each request writes to stdout/stderr.
- The Docker logging driver writes container logs in its managed area.
- A collector also ships logs to the host journal or a bind-mounted file.
- A backup system keeps additional copies of logs.
- A build pipeline may generate logs/artifacts on another disk.

Seeing a large Docker `containers` directory alone **does not prove** it is the sole source. Always compare usage by filesystem, owner, and data path.

## 5. Investigating on the Host with `df` and `du` Without Disrupting State

### 5.1 Start with Filesystem Capacity

On the target Linux host:

```bash
df -hP
df -iP
```

Pay attention to the `Mounted on` column. If `/` is nearly full while `/data` has plenty of space, cleaning data in `/data` may **not** help the root filesystem. If inodes on a partition are exhausted, adding more GB without addressing inodes may still leave the root cause unresolved.

### 5.2 Use `du` Level by Level

On Linux with GNU coreutils:

```bash
sudo du -xhd1 /var 2>/dev/null
sudo du -xhd1 /var/lib 2>/dev/null
sudo du -xhd1 /var/log 2>/dev/null
```

Explanation:

- `-d1` lists only one subdirectory level.
- `-h` displays human-readable units.
- `-x` stays on one filesystem; useful when measuring a specific mount.
- `sudo` may be required to inspect daemon directories.
- `2>/dev/null` hides permission warnings in **quick-read examples**; during serious investigations, **do not ignore** permission errors that cause incomplete measurements.

The `/var/lib/docker` path in examples is not automatically valid on every host. Replace it with the verified actual DockerRootDir. On hosts with nested NFS/overlay mounts, `-x` may **skip** data on separate mounts; this behavior is necessary to avoid double-counting, but you must also proactively measure each relevant mount.

### 5.3 Why Not Scan Unboundedly from `/`?

`sudo du -ah / | sort -h` can be very slow on a production host, traverse bind mounts, NFS, virtual filesystems, and mounted snapshots, generate heavy I/O, and expose sensitive data. During a disk-full incident, an unscoped scan can also increase load and degrade system responsiveness.

Prioritize:

1. Use `df` to identify the full **mountpoint**.
2. Pick 1–2 top-level directories belonging to that mount.
3. Run `du -xhd1` level by level.
4. Cross-check with the corresponding Docker/database tools.
5. **Only drill down into paths owned by that service.**

### 5.4 When `du` Is Smaller Than `df`

Common reasons:

- A process still holds an open deleted/unlinked file, so the directory entry disappears while blocks remain held.
- Reserved blocks or filesystem metadata.
- Snapshots/CoW or differences in how the storage backend reports space.
- `du` lacked permissions, was constrained by `-x`, or skipped a mount.
- Hardlinks/shared layers, sparse/compressed data, or overlay mounts causing accounting differences.

On a Linux host with `lsof`:

```bash
sudo lsof +L1
```

This helps find files with a link count below 1 that are still held open by a process. **Do not delete more files to "test"**; an unlinked file is only fully freed when the process closes its file descriptor or exits according to OS semantics. Identify the process owner before performing a graceful restart/rotation, especially for databases and logging daemons.

## 6. Reading `docker system df -v` Correctly

### 6.1 What Objects Does It Summarize?

```bash
docker system df
docker system df -v
```

Depending on the Engine and image store, groups typically include **Images**, **Containers**, **Local Volumes**, and **Build Cache**. The `-v` mode reveals details for images/containers/volumes and sharing or reclaimability as calculated by the Engine.

Illustrative example output, **not measurements from a real machine**:

```text
TYPE            TOTAL   ACTIVE   SIZE      RECLAIMABLE
Images          14      5        4.8GB     1.7GB
Containers      9       6        400MB     120MB
Local Volumes   12      8        21GB      3GB
Build Cache     58      0        8GB       8GB
```

These example numbers **must not be summed mechanically to determine actual total disk usage**. Docker uses shared layers, references, and reclaimability calculations that differ from filesystem-level `df`.

### 6.2 `Reclaimable` Is Not a Safe-to-Delete Promise

An object is marked reclaimable when Docker sees no active reference according to its criteria. However:

- An image not currently used by any container may still be a rollback artifact or needed by an offline job.
- A stopped container may hold writable-layer data/logs needed for an incident or audit.
- An unused named volume may contain a paused database, a backup, or state required for restore.
- Build cache may be needed by other pipelines for fast builds or reproducibility under restricted networks.

Therefore, **reclaimable is a metadata-based space hint**, not a business decision that deletion is safe.

### 6.3 Why Is Image Size Easily Double-Counted?

Multiple images share common base layers. For example, three API images may share the same Ubuntu/Python base. If you sum the size displayed for each image, you count shared layers multiple times.

Verbose mode in `docker system df` helps inspect **shared size and unique size** as supported by the tool. Deleting an image tag does not guarantee that all GB shown for that image will be freed: layers still referenced by other images/containers remain on disk.

### 6.4 What Does Not Appear Completely in `docker system df`?

Do not treat this output as a complete host inventory:

- Bind mounts holding data outside Docker data-root.
- OS journals, host applications, CI workspaces, and backups outside Docker.
- Log files and metadata that may not be fully reflected in Docker's size groups.
- Objects managed differently by plugins/volume drivers/containerd or snapshot backends.
- Deleted-open files or filesystem reserved blocks.

If `docker system df` shows only a few GB while `df` reports the whole filesystem at 100%, **do not immediately conclude Docker is buggy**. Continue checking `du` on the right mount, journald, open-deleted files, inodes, and the storage backend.

## 7. Images and Layers: Finding Which Artifacts Can Be Freed

### 7.1 Listing Images and References

```bash
docker image ls
docker image ls -a
docker system df -v
```

Look for images from current deployments, build jobs, old images from previous releases, dangling layers/tags, and artifacts that can be re-pulled from a registry.

Do not believe that `docker image ls` showing `SIZE=1GB` means deleting that image will recover a full 1GB. Space may be shared with other images or still referenced by containers.

### 7.2 Which Containers Still Use Which Images?

```bash
docker ps -a --format \
  'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

The image name/reference here helps orient you, though it does not always match the deployed digest. For a specific container ID:

```bash
docker inspect \
  --format '{{.Image}}' \
  <verified-container-id>
```

`.Image` is the local image ID used by the container. Comparing against a registry manifest digest requires understanding **different identifier levels**; multi-platform image indexes can have their own digests.

### 7.3 Dangling vs. Unused Images

- A **dangling image** is generally an image without a direct tag/reference according to Docker's criteria.
- An **unused image** may still have a tag, but no container references it.
- An **active image** is referenced by a container, including stopped containers depending on the operation and deletion flags.

`docker image prune` by default targets dangling images; adding `-a` expands it to images not used by any container. In both cases, **review release/rollback policy**, because having no running container does not mean an image is no longer needed.

### 7.4 Prioritize Deleting Recreateable, Approved Artifacts

An image selection process:

1. Identify the image's owner and purpose.
2. Check container references and the rollback window.
3. Verify the registry still holds the signed/pull-allowed digest and that network/recovery credentials are available.
4. Determine the minimum releases that must remain cached locally.
5. After approval, remove **the exact verified image ID/tag**, avoiding vague wildcards.
6. Re-measure `df` and `docker system df`.

Never delete a base image needed to roll back an ongoing critical incident just because reclaimable numbers look high.

## 8. Writable Layer: Where Data "Accidentally" Lives

### 8.1 What Does `docker ps --size` Measure?

```bash
docker ps -a --size
```

Depending on Engine support, this displays **SIZE** and **virtual size** for containers. SIZE represents estimated writable layer usage; virtual size may include referenced image layers.

**Do not use this SIZE to infer named volume, bind mount, or log usage.** Those objects live in other storage layers. Virtual size also cannot be summed straight across containers because of shared image layers.

### 8.2 Signs That Data Is Being Written to the Wrong Place

An API container intended to be stateless whose writable layer grows by several GB daily may be:

- Writing uploads to `/app/uploads` without a mounted volume.
- Writing debug logs to `/tmp` or `/var/log/app.log`.
- Generating core dumps, heap dumps, or stack traces into the writable filesystem.
- Creating cache files under the app user's home directory.
- Downloading packages/assets at runtime instead of during image build.
- Writing queue processing results to local files without cleanup.

This is not just a cleanup problem; it may indicate **broken persistence design**. Deleting the container to reclaim space could destroy business data.

### 8.3 Using `docker diff` to See Changed Paths

For a verified container:

```bash
docker diff <verified-container-id>
```

The symbols are typically:

- `A`: path added.
- `C`: content/metadata changed.
- `D`: path deleted in the writable layer.

This shows **changed paths**, not total bytes per file. Filesystems mounted into the container (volumes/bind mounts) are also not measured as part of the standard writable layer.

If you need to inspect inside the container, you can run a read-only command as an appropriate user:

```bash
docker exec <verified-container-id> \
  sh -c 'du -h -d 1 /tmp 2>/dev/null'
```

**Note:** minimal images may lack `sh`/`du`; BusyBox and GNU `du` have different flags. `du` inside a container can also see data from mounted volumes or shared paths; do not treat it as a substitute for Engine-level writable layer measurement.

### 8.4 Do Not Modify the `overlay2` Directory Directly

Paths like `/var/lib/docker/overlay2` are storage driver internals. Layers, overlay mounts, and metadata cross-reference each other. **Do not run `rm -rf` on subdirectories here while Docker Engine manages them.** Doing so can corrupt active images/containers, break recovery, or leave inconsistent metadata.

To clean containers/images, use the **Docker Engine API/CLI** with approved IDs/owners. If the data-root is corrupted, follow a dedicated runbook for the storage driver/backend rather than deleting files by guesswork.

## 9. Volumes and Bind Mounts: The Riskiest Data Group to Clean

### 9.1 A Large Volume May Be Core Business Data

```bash
docker volume ls
docker volume inspect <verified-volume-name>
docker system df -v
```

A volume may store:

- PostgreSQL/MySQL database files.
- Redis persistence.
- Uploaded images/documents.
- Message queue data.
- CI artifacts and caches requiring retention.
- Temporarily stored backups.
- Data from a service **currently stopped for maintenance**.

A volume not mounted by any container right now may still be kept for **restore/rollback**. Docker has no awareness of the business policy governing that data.

### 9.2 Distinguishing Named, Anonymous, External, and Bind Mounts

| Data Type | Lifecycle | Where to Inspect | Key Considerations |
| --- | --- | --- | --- |
| Named volume | Referenced by name | `docker volume inspect` + owner | Often persists after `docker compose down` |
| Anonymous volume | Created by Docker with a random name | Container mounts/volume list | Easily loses reference, may be pruned by policy |
| External volume | Managed outside the Compose project | Provider/volume inspect | May be shared data; do not self-manage/delete |
| Bind mount | Path on the Docker daemon host | `docker inspect .Mounts` + host `df`/`du` | Can live outside data-root |
| Volume plugin/network storage | Separate backend | Plugin/provider tooling | `docker system df` may not cover it fully |

If Compose uses top-level `name:`, `-p`, or `volumes: ... name:`, the actual volume name may differ from examples. **Never guess a volume name and delete it.**

### 9.3 Identify a Container's Exact Mounts

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  <verified-container-id>
```

Fields like `Source`, `Destination`, `Type`, and `RW` help locate the data. The `Source` path is on the **Docker daemon host**, not necessarily the machine running the CLI.

If a database volume grows abnormally, use **database-native tools** to inspect WAL, binlogs, table bloat, backups, replication lag, and temporary files—never delete files inside the datadir manually.

### 9.4 Do Not Delete WAL, Redo, Binlogs, or Database Files to Free Space

Examples of actions **you must not take**:

```bash
# DO NOT run against database data.
rm -rf /var/lib/postgresql/data/pg_wal/*
rm -rf /var/lib/mysql/*
```

PostgreSQL WAL and MySQL binary/redo logs are vital for transaction recovery, crash recovery, and replication. Manual deletion can leave the DB inconsistent or unable to start.

The proper approach is:

1. Identify why WAL/binlogs are growing: long-running transactions, replication slots, lag, backup archiving, retention policy.
2. Assess the space needed for the DB to continue safely; **expanding the volume first** may be appropriate.
3. Apply **DB- and version-appropriate retention commands/settings** after verifying backups/replication.
4. Monitor DB state after intervention.
5. Never use Docker volume prune as a fix for a full database disk.

### 9.5 Bind Mounts Outside Docker Data-Root

Example:

```yaml
services:
  uploads:
    image: example/uploads:dev
    volumes:
      - type: bind
        source: /srv/uploads
        target: /app/uploads
```

`/srv/uploads` may reside on a separate filesystem. When it fills up, `docker system df` may not reflect it. You must run `df` and `du` on the **actual host** and understand what the application writes.

**Do not delete user uploads** to free disk space; apply retention, archiving, tiering, object storage, or storage expansion according to business policy.

## 10. Container Logs: Files Can Grow Even When Images and Volumes Are Small

### 10.1 Where Do Stdout/Stderr Go?

Containerized applications typically write logs to stdout/stderr. The Docker logging driver receives and handles them; storage location depends on the driver:

- `json-file` can write JSON log files managed by the daemon.
- `local` stores logs in a driver-specific format with supported rotation mechanisms.
- `journald` forwards logs to the host journal.
- `syslog` or remote logging drivers have their own shipping mechanisms; local buffering/dual-logging may still occur depending on configuration.

Not every container uses the same driver. The daemon's default driver can be overridden per service or per container.

### 10.2 Inspecting the Driver and Log Path

For a verified container ID:

```bash
docker inspect \
  --format '{{.HostConfig.LogConfig.Type}}' \
  <verified-container-id>

docker inspect \
  --format '{{json .HostConfig.LogConfig.Config}}' \
  <verified-container-id>

docker inspect \
  --format '{{.LogPath}}' \
  <verified-container-id>
```

`.LogPath` is only meaningful when the driver stores a file path in a way Docker exposes; it may be empty or inapplicable for certain drivers. Do not assume all container logs live at `/var/lib/docker/containers/<id>/<id>-json.log`.

When you need sample logs:

```bash
docker logs --since 1h --tail 100 <verified-container-id>
```

Do not paste full production container logs into public tickets if they contain credentials, personal data, or internal information. Use time/tail limits and an approved redaction procedure.

### 10.3 Use the Log Path Only for Investigation, Do Not Edit Manually

If the driver is `json-file`, log files can consume significant space. However, those files are **managed by the Docker daemon**. Do not routinely `rm`, `truncate`, or modify log files under DockerRootDir as a default cleanup step: it can corrupt state, destroy forensic evidence, or break log reading.

Address the **root cause of excessive logging**, implement log rotation/retention, and perform controlled recreation. During emergency space exhaustion, operating directly on an open log file requires a runbook validated for that **specific driver/Engine version**, not an arbitrary command copied from the Internet.

### 10.4 Limiting Logs Per Service in Compose

Example:

```yaml
services:
  api:
    image: example/api:dev
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Meaning:

- Selects the `local` logging driver for the service when supported by the Engine environment.
- `max-size` limits the size per file/rotation unit according to the driver.
- `max-file` limits the number of rotated files kept.
- Values depend on driver/Engine version; verify `docker info`, `docker compose config --quiet`, and driver documentation before deploying.
- This is a **configuration example**, not a guarantee that logs can never exceed an exact byte count across every backend.

This setting must be applied to **new or recreated containers** via the proper workflow; merely editing YAML and running `docker compose restart` will not necessarily change the logging driver/config of an already created container.

### 10.5 Default Daemon Logging Policy

An example `daemon.json` on a managed Linux Engine:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

This is a **reference example**, not an instruction to overwrite `daemon.json` on a live host. Changing daemon configuration can affect all new workloads; verify driver support, service overrides, restart/rolling maintenance windows, log retention, and administrative permissions.

**Important:** changing the daemon's default logging driver **does not automatically alter existing containers**. You must recreate containers that should adopt the new policy, after evaluating downtime and logs that must be preserved.

### 10.6 Log Storms and Loop Symptoms

A continuously restarting or looping container can log the same exception thousands of times:

```text
connect ECONNREFUSED db:5432
retrying in 0ms
connect ECONNREFUSED db:5432
...
```

Proper handling typically involves:

1. Identifying the error loop and failing dependency.
2. Reducing log verbosity and configuring exponential backoff/circuit breakers appropriately.
3. Setting up log rotation and a central logging policy.
4. Distinguishing container logs from application logs written **directly to mounted files**; the two paths can fill two different locations.
5. Monitoring disk usage after the fix, rather than merely deleting old log files.

**Never turn off logging completely as a long-term fix**, as you lose auditability and diagnostics.

## 11. BuildKit Cache and Builder Storage

### 11.1 Why Do Build Hosts Fill Up Rapidly?

A CI/BuildKit host may build across many branches, architectures, and tags:

- Dockerfile layers per variant.
- BuildKit cache records.
- Compiler/package manager caches.
- Intermediate build stages/artifacts.
- Multi-platform build outputs.
- Remote/local cache import/export copies depending on pipelines.
- Source/build contexts and test artifacts outside Docker.

When multiple projects share a builder, build cache can grow large even when very few containers are running.

### 11.2 Tools to Inspect Cache

```bash
docker system df -v
docker buildx ls
docker buildx du
```

`docker buildx du` reports build cache disk usage for the selected builder in supported Buildx versions. Visibility and scope depend on the driver/builder; do not assume it always equals all BuildKit bytes on the host or remote cache registry.

With multiple builders:

```bash
docker buildx du --builder <verified-builder-name>
```

`<verified-builder-name>` is a placeholder. Know which job/team owns a builder before deciding to prune it.

### 11.3 Reclaimable Cache Does Not Mean Ownerless Cache

Build cache may not be actively used by any container, yet:

- A release pipeline may need offline rebuild capability.
- The cache prevents re-downloading gigabytes of dependencies.
- An in-flight build may need records when a workflow resumes.
- A shared builder may serve multiple teams.
- Remote cache differs from local cache, so local pruning may not reduce total quota usage.

Base retention decisions on **age, owner, build activity, rebuildability, and size**, not solely on the Reclaimable column.

### 11.4 Scoped Pruning After Review

Reference syntax example:

```bash
# Do not run on a shared builder before verifying ownership.
docker builder prune --filter "until=168h"
```

With a verified Buildx builder:

```bash
docker buildx prune --builder <verified-builder-name> \
  --filter "until=168h"
```

Prune commands **actually delete** cache records matching the criteria and CLI version and may prompt for confirmation; they are not dry-runs. The `until` filter relies on the tool's age/metadata policy and **knows nothing about your release rollback or backup policies**. Before deleting, inventory usage and ensure no critical builds are running.

### 11.5 Do Not Clean BuildKit Directories with `rm -rf`

Cache structures under DockerRootDir or the containerd snapshotter are managed by Engine/BuildKit. Manually deleting directories can produce inconsistent metadata. Use Docker/Buildx interfaces matching the builder/driver, or a specialized vendor-verified procedure.

## 12. Easily Overlooked Sources Outside `docker system df`

### 12.1 Journald and Host Logs

On a Linux host using systemd/journald:

```bash
journalctl --disk-usage
sudo du -xhd1 /var/log 2>/dev/null
```

Journald has its own retention, quota, and vacuum mechanisms. Before adjusting them, evaluate audit requirements, incident forensics, permissions, and storage. **Do not delete the journal directory directly** or set retention to 0 reflexively.

Beyond the journal, logs also come from host agents, reverse proxies, non-containerized databases, monitoring tools, and CI runners.

### 12.2 Docker Desktop and Developer Machines

On Docker Desktop, images, containers, volumes, and cache can reside inside a **VM disk image** (a large file on the host). Numbers reported inside Docker Engine and the host disk image size can differ due to sparse allocation, discard/trim behavior, and Desktop's storage management.

To investigate:

1. Check Docker Desktop settings/resources/disk usage for your installed version.
2. Run `docker system df -v` against Desktop's Engine.
3. Check free space on the host filesystem holding the VM disk image.
4. Do not manually delete the disk image file or edit VM internals while needed data remains inside.
5. Use official reclaim/cleanup features if supported and backed up.

**Do not copy Linux host `sudo du /var/lib/docker` instructions verbatim onto macOS/Windows Desktop** and assume the results mean the same thing.

### 12.3 Deleted-Open Files

A log may have been removed from its directory by an `rm` script while an application/daemon still holds an open file descriptor. `du` no longer sees the file, while `df` still counts its blocks.

On Linux:

```bash
sudo lsof +L1
```

If detected, identify the process, owner, service, and file type. A proper **graceful restart/log rotation** can release blocks once the FD closes. **Do not indiscriminately kill databases or the Docker daemon** during a disk incident; evaluate impact, downtime, WAL/recovery, and HA.

### 12.4 Filesystem Snapshots/Quotas/Metadata

Filesystems such as ZFS, Btrfs, LVM thin provisioning, or cloud block volumes may use snapshots, CoW, or quotas that cause different measurements. A snapshot still references blocks of deleted files, so `du` on the active directory drops without reclaiming all disk space.

Use filesystem/provider-specific tools when needed, respecting owners and retention policies. **Never delete the sole recovery snapshot just to free a few GB.**

### 12.5 CI Workspaces and Artifacts Outside DockerRootDir

Build runners can store source checkouts, test reports, package caches, container exports, downloaded files, coverage reports, core dumps, and backup files directly on the host filesystem. These files lie outside Docker's inventory.

If `docker system df` is small, inspect the right workspace/temporary directories by ownership rather than running `docker system prune` to solve non-Docker data growth.

## 13. Rescue Runbook: From Read-Only Triage to Lowest-Risk Action

### 13.1 Phase 0 — Keep the System from Degrading Further

When a filesystem approaches 100%:

- Confirm severity: are applications failing writes, is the database still operating, are backups running?
- Identify an owner and priority; prevent multiple people from running uncoordinated cleanups simultaneously.
- If a log storm or build queue continues growing, consider **throttling write sources** or pausing non-critical jobs per runbook.
- Prioritize **expanding capacity** when databases/stateful workloads risk corruption if disk runs out.
- Protect backups, forensic logs, and crash evidence before deleting anything.
- Record the timestamp and initial metrics: filesystem, used/free, inodes, top consumers.

### 13.2 Phase 1 — Gather Non-Destructive Evidence

On a Linux host running the local Engine:

```bash
# Host status
df -hP
df -iP

# Docker context
docker context show
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'

# Objects managed by Docker
docker system df -v
docker ps -a --size
docker volume ls
docker buildx ls
```

If the Engine is remote, Docker CLI commands target the remote daemon; `df`/`du` run on your laptop do not inspect the remote host. You need proper access to the target host or provider metrics tooling.

### 13.3 Phase 2 — Branch by Consumer Category

```mermaid
flowchart TD
    DF["df/df -i identifies full mount"] --> DROOT{"Is Docker data-root on this mount?"}
    DROOT -->|"No"| NON["Check bind mounts, host logs, CI workspace, quota"]
    DROOT -->|"Yes"| SDF["docker system df -v"]
    SDF --> IM{"Which group is largest?"}
    IM -->|"Build cache"| BC["Inspect buildx du + owner + retention"]
    IM -->|"Images"| IMG["Compare image refs, shared layers, rollback"]
    IM -->|"Containers"| CONT["Writable layer, docker diff, log driver"]
    IM -->|"Volumes"| VOL["DB/backup/uploads and actual mounts"]
    IM -->|"Mismatch with df"| EXTRA["Host du, journald, deleted-open files"]
    BC --> REVIEW["Verify impact and cleanup authorization"]
    IMG --> REVIEW
    CONT --> REVIEW
    VOL --> REVIEW
    EXTRA --> REVIEW
    NON --> REVIEW
    REVIEW --> FIX["Smallest cleanup / capacity expansion"]
    FIX --> POST["Re-measure + app/DB validation"]
```

### 13.4 Phase 3 — Propose a Reviewable Cleanup

Before deleting any object, record a checklist entry:

```text
Incident: <id>
Host / Docker context: <verified>
Filesystem: <mountpoint>
Current usage: <df bytes/inodes>
Candidate object: <type + exact ID/name>
Owner: <person/team>
Last use / references: <evidence>
Data classification: <ephemeral | cached | persistent | backup>
Restore path: <registry | backup | rebuild | none>
Expected gain: <estimated, not guaranteed>
Risk: <service impact / data loss / audit impact>
Approver: <name>
Rollback/Recovery: <tested approach>
```

This is a **documentation template**, not data from a specific system. If the restore path is `none` for a volume holding important data, **do not delete it to free disk space**.

### 13.5 Phase 4 — Controlled Action

Prioritize by risk and effectiveness:

1. Pause non-essential **data-generating sources** if permitted: build jobs, log storms, export jobs.
2. Expand disk/storage capacity for stateful services when possible and per runbook.
3. Delete **non-sensitive/rebuildable** artifacts with confirmed owners, such as build cache past retention.
4. Clean **approved** images/stopped containers after checking references and rollback requirements.
5. Reduce log volume via **logging driver or provider retention/rotation mechanisms**, without crudely modifying metadata.
6. Move/archive application data per policy; never delete uploads/DB files manually.
7. Re-measure `df`, inodes, and Docker groups; record actual bytes recovered.

### 13.6 Phase 5 — Verify Without Breaking Applications

- Do PostgreSQL/MySQL start and process transactions normally?
- Are APIs/workers free of file-write or logging errors?
- Are volumes still mounted properly with unchanged UID/GID/ACLs?
- Are required rollback release images still intact?
- Do backup/restore jobs still run without losing their catalog?
- Were audit logs preserved and do updated policies prevent recurrence?
- Are free disk/inodes stable after 30–60 minutes of observation (or per SLO) rather than climbing back up?
- Can capacity planning and remediation tickets be updated with actual measurements?

A prune command returning exit code 0 **does not prove the incident is resolved**.

## 14. Cleanup Decision Table: Safe, Conditional, and Avoid

| Object | Typical Handling | When Appropriate? | Risks to Watch |
| --- | --- | --- | --- |
| Unneeded build cache | Filtered `docker builder prune`/`docker buildx prune` | Builder/owner/retention are clear | Shared cache, slower builds |
| Dangling images | `docker image prune` | Artifacts reviewed and not needed | Rollback/forensic artifacts |
| Unused tagged images | `docker image prune -a` | Confirmed re-pullable/rebuildable and past rollback window | Removing more images than intended |
| Stopped containers | `docker container prune` or `docker rm <ID>` | No needed data/logs remain; owner agrees | Writable data/logs, audit trail |
| Unused volumes | **Do not prune reflexively** | Only after verifying owner, backup, and scope | **Loss of databases/uploads/backups** |
| Application logs | Log rotation/retention policy | Audit preserved, active incident evidence intact | Loss of diagnostics |
| OS journal | Controlled journald retention | Policy exists, log collector active | Loss of audit/incident evidence |
| Database WAL/binlog | DB-native tools/retention | DB backups/replication verified | **Database corruption or lost PITR** |
| Bind-mounted uploads | Archiving/tiering/migration | Approved per data/retention policy | **Loss of user data** |
| Docker data-root internals | **Do not delete directly** | Only via specialized vendor/support procedure | Metadata corruption, downtime |
| Filesystem snapshots | Provider snapshot retention | Multiple recovery points and clear policy | Loss of restore capability |

### 14.1 The "Clean Everything" Command Is an Exception, Not a Recommendation

```bash
# Do not use by default in production.
docker system prune -a --volumes
```

Deletion scope depends on Docker Engine version and flags. Crucially, the command is **very broad**, touching objects Docker considers unused by metadata; that is completely different from lacking business value.

If you need to reclaim a specific object, target **the exact ID/name with the specific CLI managing that object**. Never use an Engine-wide command to solve a single-service incident.

## 15. Lab A — Identifying a Small Named Volume and Container Logs in an Isolated Project

**Goal:** create a volume with 2 MiB of dummy data and a container printing a few log lines, then compare `docker system df`, `docker ps --size`, `docker inspect`, and `df` to see **where space actually lives**. The lab **does not try to fill the disk**, contains no personal data, and deletes no volumes from other projects.

**Prerequisites:** Docker Engine Linux containers, Docker Compose CLI plugin, ability to pull `busybox:1.36`; permission to create containers/volumes on an **authorized lab Engine**; a few tens of MB free. Host steps assume POSIX shell/Linux. If project `disk-triage-lab-011` or the planned volume already exists, pick a distinct lab name before proceeding; **do not delete colliding resources**.

### 15.1 Structure and Compose File

```text
disk-triage-lab-011/
└── compose.yaml
```

Create `compose.yaml`:

```yaml
name: disk-triage-lab-011

services:
  store:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/data
    restart: "no"

  logger:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        for i in 1 2 3 4 5; do
          echo "lab-log-message-$$i"
        done
        sleep 3600
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "2"
    restart: "no"

volumes:
  data: {}
```

In Compose YAML, `$$i` **escapes the `$` character during Compose interpolation**, so the shell inside the container receives and expands variable `i` at runtime. Writing `$i` directly in Compose YAML causes Compose to interpolate from CLI environment variables and produce incorrect output. The snippet above correctly uses `$$i`.

**Note:** `logger` writes only five log lines and sleeps; do not use a loop generating millions of lines or `dd` multi-GB files on an unquota'd host. The `local` driver has rotation configured in the lab to demonstrate controlled logging.

### 15.2 Preflight and Startup

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps -a
```

If a project with the same name already exists or the Docker context points to production/an unauthorized remote Engine, **stop the lab** and use an isolated environment. Do not blindly add `--remove-orphans` when sharing an environment.

### 15.3 Write a 2 MiB Fixture to the Volume

```bash
docker compose exec -T store sh -ec \
  'dd if=/dev/zero of=/data/fixture.bin bs=1M count=2 status=none'
```

This writes **approximately 2 MiB of meaningless data** to the named volume. BusyBox `dd` on some versions may not support `status=none`; if it reports an invalid option, use:

```bash
docker compose exec -T store sh -ec \
  'dd if=/dev/zero of=/data/fixture.bin bs=1M count=2'
```

The data resides in the `/data` volume mount, **not the container's writable layer**. Because the payload is all zeros, storage with sparse/compression/dedup support may report fewer than 2 MiB blocks used; verify against actual filesystem behavior rather than assuming disk bytes must increase by exactly 2 MiB.

### 15.4 Measure from Multiple Perspectives

```bash
docker system df -v
docker ps -a --size
docker volume ls
docker compose logs --tail=20 logger
```

From these, observe:

- `docker system df -v` shows local volume and image/cache details as supported by the Engine.
- `docker ps -a --size` measures writable layer/virtual size and **does not include named volume space** in SIZE.
- `docker compose logs` reads `logger`'s stdout/stderr, showing only five lines.
- `docker volume ls` displays the volume created by Compose per project/volume config, typically named `disk-triage-lab-011_data` if not overridden.

Inspect the container's mounts:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  "$(docker compose ps -q store)"
```

The output reveals type, actual source, and destination. Never guess a volume mountpoint by assembling `/var/lib/docker/volumes/<name>/_data` across all Engines.

### 15.5 Find the Container's Actual Log Driver

```bash
docker inspect \
  --format '{{.HostConfig.LogConfig.Type}}' \
  "$(docker compose ps -q logger)"

docker inspect \
  --format '{{json .HostConfig.LogConfig.Config}}' \
  "$(docker compose ps -q logger)"
```

Expected driver is `local` with the declared rotation options. Do not expect `docker ps --size` to report those five log lines as part of the writable layer.

### 15.6 Clean Up Containers While Keeping the Volume to Demonstrate Lifecycle

```bash
docker compose down
docker volume ls
```

`docker compose down` by default **does not delete named volumes**. Thus seeing `disk-triage-lab-011_data` remain illustrates that **"no running container" does not mean a volume is junk**.

If you want to remove the **isolated lab's** volume after verifying it holds no data worth keeping, confirm its exact name and ownership; only then consider `docker volume rm <verified-lab-volume-name>`. Never run `docker volume prune` Engine-wide to clean up a lab.

## 16. Lab B — Build Cache and Image Size Can Grow Differently

**Goal:** build two tiny demo images from the same base with two non-sensitive build arguments; observe cache and shared layers **without running prune** by default.

### 16.1 Create a Minimal Dockerfile

In a **separate lab directory**:

```text
disk-cache-lab-011/
├── Dockerfile
└── .dockerignore
```

`Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG LAB_REVISION=v1
RUN mkdir -p /opt/lab \
 && printf '%s\n' "$LAB_REVISION" > /opt/lab/revision.txt

CMD ["cat", "/opt/lab/revision.txt"]
```

`.dockerignore`:

```dockerignore
.git
.env
.env.*
secrets/
backups/
```

`LAB_REVISION` is strictly a non-sensitive experimental label; **never pass passwords/tokens via `--build-arg`**.

### 16.2 Build Two Variants

```bash
docker buildx version

docker buildx build \
  --build-arg LAB_REVISION=v1 \
  --tag disk-cache-lab-011:v1 \
  --load \
  .

docker buildx build \
  --build-arg LAB_REVISION=v2 \
  --tag disk-cache-lab-011:v2 \
  --load \
  .
```

In a supporting builder, both images share base layers and can share cache records. Total disk usage does not necessarily equal the sum of the two image tags' SIZEs.

### 16.3 Observe Images, Cache, and Containers

```bash
docker image ls disk-cache-lab-011
docker system df -v
docker buildx du

docker run --rm disk-cache-lab-011:v1
docker run --rm disk-cache-lab-011:v2
```

Both `docker run` commands are expected to print `v1` and `v2`, respectively. `docker buildx du` figures depend on builder, driver, cache age, and other projects, so **there is no single standard number**.

If cache on a shared builder is used by multiple teams, do not prune it from the lab. **The real investigative skill is identifying cache owners and which records can be discarded without breaking release workflows.**

### 16.4 Clean Up Only the Demo Images

After confirming no containers still use these tags and both images belong solely to the lab:

```bash
docker image rm disk-cache-lab-011:v1
docker image rm disk-cache-lab-011:v2
```

Deleting tags does not guarantee BuildKit cache is gone or that recovered bytes equal total SIZE. If you still need the artifacts for testing, there is no need to delete them. Never run `docker builder prune -a` on a shared builder.

## 17. Specific Scenarios and Distinguishing Signals

### 17.1 Disk Full Yet `docker system df` Is Small

**Hypothesis:** bind mounts reside outside data-root, host logs/CI artifacts are large, processes hold unlinked open files, or filesystem quotas/snapshots apply. Procedure:

1. `df -hP` to select the right mount.
2. `docker info` to verify data-root.
3. `du -xhd1` on directories in the full mount.
4. `docker inspect .Mounts` for relevant services.
5. `journalctl --disk-usage` or `lsof +L1` as appropriate.
6. Only clean sources with confirmed owners and retention policies.

### 17.2 `/var/lib/docker/overlay2` Is Large

**Hypothesis:** image layers, container writable layers, and shared references. **Do not delete overlay2 directories directly.** Compare:

```bash
docker system df -v
docker ps -a --size
docker diff <verified-container-id>
```

`overlay2` data is managed by Engine; `du` may differ from Docker's reporting due to shared lower/upper mounts and driver accounting. Understand layer references before deleting images/containers.

### 17.3 `/var/lib/docker/containers` Is Large While `ps --size` Is Small

**Hypothesis:** container logs or metadata outside the writable layer. Check driver/LogPath via `docker inspect`, compare host filesystem metrics, look for a log storm, and switch to an appropriate rotation policy per driver. Never substitute `rm *-json.log` while the daemon runs.

### 17.4 Local Volumes Are Large and `Reclaimable` Is High

**Hypothesis:** stopped service databases, unmounted uploads/backups. Before any prune:

- Inspect names/mountpoints, Compose project/service owners.
- Confirm retention and backup/restore state.
- Halt cleanup if the volume holds needed data.
- Choose archiving/migration/expansion if data remains valuable.

**An inactive 50 GB volume may be far more critical to keep than an inactive 500 MB image.**

### 17.5 Build Cache Dominates a CI Runner

**Hypothesis:** too many per-branch builders/caches. Inspect `docker buildx ls`, `docker buildx du`, and job history, then design TTL/size policies per builder and avoid pruning during active builds. **Dedicated build workers** or isolated cache stores may be warranted.

### 17.6 `df -i` at 100% While `df -h` Shows Many GB Free

**Hypothesis:** millions of tiny files in caches/workspaces, mail queues, upload metadata, or an app writing each event to a separate file. Narrow down with `du` and appropriate inode/file-count tools in an approved path. Never delete database storage files or Docker internals arbitrarily.

### 17.7 `du` Dropped Yet `df` Has Not Decreased

**Hypothesis:** deleted-open files, filesystem snapshots, metadata/reserved blocks. Use `sudo lsof +L1` and filesystem-specific tools; perform a graceful restart on the specific owning process after evaluating impact. Do not restart the entire Docker Engine blindly, as it causes downtime across many services.

## 18. Common Errors and Remediation Table

| Symptom | Possible Cause | How to Verify | Remediation |
| --- | --- | --- | --- |
| `no space left on device` during `docker build` | Docker data-root/cache full | `df` on right mount, `docker system df -v`, `buildx du` | Owner-approved cache retention, expand disk |
| `docker pull` fails near 100% | Insufficient space to extract layers | `df`, image store, shared layers | Clean approved images or add storage |
| `docker logs` very large | Log storm, no rotation | LogConfig/LogPath and host usage | Fix root cause, rotate/retain per policy |
| Container SIZE small yet host full | Volumes, logs, or host data | `docker ps --size` + `du` + mounts | Clean the real source, not just containers |
| `docker system df` much lower than `df` | Bind mounts, journald, deleted-open files | `du`, `lsof +L1`, host paths | Investigate outside Docker inventory |
| DB cannot write WAL | Datadir volume full, replication retention | DB metrics + volume mount + `df` | Expand space, DB-aware retention/backup |
| `docker volume prune` about to delete old DB | Stopped DB, unused volume | Volume owner/backup catalog | **Do not prune**, archive/retain per policy |
| `docker image prune -a` frees very little | Shared layers, referenced images | `docker system df -v` | Do not expect reclaim equal to total SIZE |
| Deleting image tag does not shrink disk | Layers still referenced/cached | Image/container/cache inventory | Review references; do not delete backend files |
| `docker compose restart` fails to reduce log size | Restart keeps existing logging config/retention | `docker inspect LogConfig` | Controlled recreate applying driver config |
| `journald` log driver uses heavy disk | Host journal retention | `journalctl --disk-usage` | Tune journald policy while preserving audit |
| `docker info` shows unexpected root | Custom data-root, rootless, Desktop | `DockerRootDir`, Engine context | Investigate on the actual host/path |
| Mac/Windows has large disk image | Desktop VM disk allocation | Docker Desktop resource settings | Use official cleanup after backing up |
| `df` has free space yet file creation fails | Inodes/quota exhausted | `df -iP`, quota tools | Identify tiny-file producer and fix |
| Disk fills again minutes after cleanup | Write source unfixed | Growth rate, logs, DB/CI metrics | Address log storm/retention/capacity |
| `du` low, `df` still full | Unlinked open file/snapshot | `lsof +L1`, filesystem tools | Graceful close/restart on specific process |
| Data lost after `docker container prune` | Stopped container writable layer | Backups/owner/version history | Restore from backup if available; fix persistence |
| `rm -rf overlay2` breaks Docker | Storage driver metadata modified externally | Engine logs/storage health | Stop changes, use vendor/recovery runbook |
| Cache prune slows builds for hours | Multi-team cache wiped | Builder owner/job history | Cache retention and dedicated builders |
| Disk full from core dumps | Process crash writing huge files | Host/volume `du`, app crash logs | Fix crash, cap dumps per policy |
| `docker compose down -v` wipes DB | Command deletes project volumes | Backup/runbook | Never use for incident cleanup; restore data |
| Remote Docker host full, laptop has space | CLI/Engine hosts differ | `docker context show`, daemon name | Run host diagnostics on the daemon host |
| Registry/scan artifacts huge while Docker host small | Artifacts stored outside Engine | Registry/CI storage metrics | Clean via registry lifecycle and policy |
| Host space drops abnormally after backup | Backup archive saved on same filesystem | `du` backup directory + schedule | Move backups offsite, apply lifecycle/retention |
| Audit trail missing after cleaning logs | Central/audit logs not preserved | Incident logging policy | Protect logs, apply approved rotation |

### 18.1 Do Not Confuse Root Cause with Symptom

For example, a database fills up because a replication slot retains WAL:

- **Symptom:** filesystem holding PGDATA is full.
- **Largest object:** WAL files in the database volume.
- **Root cause:** consumer/replica not receiving data or misconfigured slot retention, depending on the DB.
- **Wrong action:** `rm -rf pg_wal/*`.
- **Right action:** investigate replication/backup via DB tools, preserve the recovery chain, fix consumer/retention, optionally add temporary disk space, re-verify the DB.

The same applies to a log storm: deleting logs while leaving the exception loop intact only postpones the incident.

## 19. Preventing Recurrence Through Design and Monitoring

### 19.1 Metrics to Monitor

| Metric | Meaning | Alerting Direction |
| --- | --- | --- |
| Filesystem used/available bytes | Actual usage on each mount | Early alerts on % and remaining bytes |
| Filesystem free inodes | Capacity to create new files | Alert when inodes approach exhaustion |
| Disk growth rate | Speed of space consumption | Forecast time-to-threshold |
| Docker image/cache usage | Build artifacts and layers | Detect continuously growing CI cache |
| Container writable size | App writing outside mounts | Alert on services expected to be stateless |
| Container log bytes/rate | Log storms or broken retention | Cap throughput and enforce rotation |
| Volume size by owner | DB/uploads/backup growth | Capacity planning and data policies |
| DB WAL/binlog metrics | Replication/backups/retention | Alert above normal baselines |
| Backup job success + restore drill | Recovery capability if cleanup fails | Do not just monitor whether a backup file exists |
| Host/Engine context inventory | Correct managed target | Prevent cleaning the wrong environment |

### 19.2 Set Thresholds Accounting for Growth Rate

An **80% warning, 90% critical** rule of thumb is often cited, yet it is **insufficient for every filesystem**. A 1 TB drive with 100 GB left may last days, whereas a 20 GB drive with 2 GB left can fill within minutes during a log storm.

Combine:

- **% used** and **absolute available bytes**.
- **Growth rate** to project time-to-full.
- Inode usage and quotas.
- Upcoming workloads: backups, image pulls/builds, DB WAL, index/migrations.
- Database SLOs and capacity expansion lead times.
- Distinct thresholds for production hosts, CI builders, and dev machines.

### 19.3 Layered Capacity Policies

- **Images:** use immutable release tags/digests, retention aligned to rollback windows.
- **BuildKit cache:** quotas/TTLs per builder and owner; avoid indiscriminate shared pruning.
- **Logs:** structured logging, verbosity limits, rotation, central collection, and retention.
- **Volumes:** inventory, data lifecycle, backups, growth alerts, avoiding anonymous state.
- **Databases:** WAL/binlog monitoring, backup/replication health, and capacity headroom.
- **Bind mounts:** clear owner and filesystem, valid retention/archiving.
- **CI workspaces:** clean temporary artifacts per job lifecycle with caps.
- **Host:** journald quota, filesystem health, snapshots, and offsite backups.

### 19.4 Security Controls During Investigation

Full `docker inspect` output can expose environment credentials, host mount paths, and command arguments. `docker logs` can contain tokens or user data. Never post raw output to public issues/chats.

For each command, print only **authorized fields**; operators must have proper authorization to view volumes/logs. Do not grant broad Docker Engine socket access to a custom monitoring script when read-only metrics from an approved exporter suffice.

### 19.5 Preserving Recoverability

Before major cleanup:

1. Verify existing backups exist and are restorable.
2. Record image digests/manifest versions needed for releases/rollbacks.
3. Identify named/external volumes and data that must remain.
4. Record the incident timeline and filesystem status.
5. Apply changes in small incremental steps.
6. Re-measure after each step instead of bulk deletion.
7. Monitor whether space climbs again and complete the root-cause fix.

## 20. Practical Operations Checklist

### Before Deep Investigation

- [ ] Confirm host/Engine context; distinguish rootless/Desktop/remote environments.
- [ ] Identify the full filesystem via `df -hP` and inodes via `df -iP`.
- [ ] Assign an incident owner, severity level, and assess database health.
- [ ] Do not run `docker system prune -a --volumes` reflexively.
- [ ] Do not manually delete `overlay2`, `containerd`, `volumes`, or database WAL directories.
- [ ] Preserve logs/audit trails for the active incident.
- [ ] Confirm actual data-root via `docker info`.
- [ ] Hold appropriate read/investigation access without bypassing production controls.

### When Localizing Objects

- [ ] Read `docker system df -v` without double-counting shared layers.
- [ ] Checked container writable sizes without confusing them with volumes/logs.
- [ ] Checked named volumes, anonymous/external volumes, and bind-mount host paths.
- [ ] Verified logging driver and rotation configuration.
- [ ] Checked BuildKit builders/cache if on a build/CI host.
- [ ] Cross-checked host `du`, journald, deleted-open files, and snapshots/quotas.
- [ ] Identified owners and data lifecycles of large objects.
- [ ] For DBs, used DB-aware tooling rather than deleting data files manually.
- [ ] Did not treat `Reclaimable` as a safe-to-delete list.
- [ ] Compiled exact object IDs/names before acting.

### After Remediation

- [ ] Executed the narrowest, approved action.
- [ ] Measured `df` and inodes before/after, recording actual bytes freed.
- [ ] Verified Docker/Compose apps remain healthy and able to write to storage.
- [ ] Verified database/WAL/replication/backups operate normally.
- [ ] Confirmed required named volumes/uploads and rollback images remain intact.
- [ ] Updated log rotation/cache retention on the right containers/builders.
- [ ] Confirmed no write source continues abnormal growth.
- [ ] Configured alerts for bytes, inodes, and disk growth rate.
- [ ] Recorded root cause in the incident record, not merely commands run.
- [ ] Established appropriate capacity planning and restore drills.

## 21. Self-Check Questions

1. **Does `no space left on device` always mean the root filesystem ran out of GB?** No. It can be caused by inodes, quotas, a different mount, or the storage backend.
2. **How do `df -h` and `df -i` differ?** One measures block capacity, the other measures inode count.
3. **What must you confirm first when a Docker host is full?** The exact Docker Engine/host and the filesystem containing the failing path.
4. **What does `docker info --format '{{.DockerRootDir}}'` show?** The configured data-root of the Docker daemon.
5. **Is DockerRootDir guaranteed to reside on the machine running the CLI?** No, if the Engine is remote or inside a Desktop VM.
6. **What is `docker system df -v` used for?** Viewing images, containers, local volumes, build cache, and Engine-reported details.
7. **Why shouldn't you sum the sizes of all images?** Layers can be shared and counted multiple times.
8. **Does `Reclaimable` mean all that data can be safely deleted?** No. It is a Docker metadata criterion and ignores business/backup policies.
9. **Does `docker ps --size` include named volumes?** Not in its writable-layer SIZE column.
10. **What can a growing container writable layer indicate?** The app is writing files/caches/logs outside mounts or creating uncleaned temporary artifacts.
11. **What does `docker diff` show?** Paths added, changed, or deleted in the writable layer as supported by the tool.
12. **Should you directly delete `/var/lib/docker/overlay2`?** No. Those are Engine-managed storage internals.
13. **Is an unmounted named volume definitely junk?** No. It may hold stateful/backup/rollback data.
14. **Which filesystem does a bind mount belong to on a remote Engine?** The host filesystem on the Docker daemon side.
15. **Why can `docker system df` be much smaller than `df`?** Because of host logs, bind mounts, deleted-open files, snapshots, or other sources.
16. **What does `sudo lsof +L1` help find?** Unlinked files still held open by processes.
17. **If `du` drops while `df` does not, should you keep deleting arbitrary files?** No. Check open FDs and snapshots.
18. **Which command shows a container's logging driver?** `docker inspect --format '{{.HostConfig.LogConfig.Type}}'` with the container ID.
19. **Why shouldn't you `rm` daemon-managed `*-json.log` files?** It can disrupt logging state and destroy evidence/log readability.
20. **Does editing `daemon.json` change the logging driver of running containers?** Not automatically; containers generally must be recreated with the new configuration.
21. **Does `docker compose restart` apply new YAML logging policies?** Do not assume so; perform a proper recreate.
22. **Can BuildKit cache grow large when no containers are running?** Yes. Build jobs create many cache records/layers.
23. **What is `docker buildx du` used for?** Checking builder cache disk usage as supported by the tool/driver.
24. **Why not prune a shared builder's cache without asking its owner?** It can break release builds or offline workflows for other teams.
25. **How does `docker image prune -a` differ from `docker image prune`?** `-a` expands deletion to images unused by any container, not only dangling ones.
26. **Is `docker volume prune` safer than deleting volumes by owner?** No. Unused volumes can still hold essential data.
27. **Why never delete PostgreSQL WAL to free space?** WAL is needed for crash recovery/replication/PITR; manual deletion can corrupt the DB.
28. **Why fix the log-producing source instead of just deleting logs?** Otherwise the disk will rapidly fill up again.
29. **Is `docker system prune -a --volumes` the right first step when disk is full?** No; its scope is very broad and risks data loss.
30. **Can inode exhaustion occur while total byte usage is low?** Yes, especially with excessive numbers of tiny files.
31. **Does deleting a large file free blocks immediately if a process still holds its FD?** Usually not; the FD must be closed per OS mechanics.
32. **Is the Docker Desktop VM disk image identical to a `/var/lib/docker` directory on the host?** No; VM/disk image management varies by platform.
33. **Does Lab A try to fill up the disk?** No; it writes only about 2 MiB of dummy data and five log lines.
34. **Why does Lab A retain the volume after `docker compose down`?** To demonstrate independent volume lifecycles and prevent accidental data loss.
35. **What does Lab B demonstrate about images?** Two image variants can share base layers/cache; total SIZE does not equal bytes recovered when deleting tags.
36. **After cleanup finishes, what defines success?** Disk/inodes remain stable, services/DBs are healthy, state and backups are intact, and the growth source is fixed.
37. **Why alert on growth rate rather than % used alone?** A disk can jump from safe to full very quickly during log or build spikes.
38. **Should raw `docker inspect` output be posted in public tickets?** No, it may expose credentials and internal details.
39. **What is the long-term solution for hosts running out of disk?** Accurate inventory, retention/quota/log-rotation policies, capacity planning, alerts, and tested backup/restore procedures.
40. **What is the key takeaway of this lesson?** **Locate the filesystem and owner first; remove only approved/rebuildable data rather than running Engine-wide prunes reflexively.**

**Key Takeaway:** When a Docker host reports disk full, **identify the exact filesystem and resource category before deleting anything**. Use `df -hP`/`df -iP` to distinguish blocks vs. inodes, `docker info` to locate the daemon data-root, `docker system df -v` to categorize images/containers/volumes/cache, and combine `docker ps --size`, `docker volume inspect`, `docker inspect`, `du`, `journalctl`, and `lsof +L1` as needed. **Logs and build cache differ from database/upload data**: clean them according to retention and ownership, but never delete volumes, WAL, or `overlay2` internals indiscriminately. Close an incident only when **disk space is stable, applications and data remain safe, the growth source is fixed**, and monitoring, backups, and runbooks are in place to prevent recurrence.
