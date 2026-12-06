# Monitoring Disk Usage with `docker system df`

## 1. The Problem: Why Measure Docker Engine Disk Usage Instead of Looking Only at the Disk?

A Docker host can run dozens of applications across multiple Compose projects, continuously build images with BuildKit, create and remove containers, write data to volumes, and generate logs. Over time, an operator notices the partition holding Docker grow from 45% to 91%. Reacting immediately with `docker system prune -a --volumes` risks deleting still-needed resources or **business data**. Looking only at `docker image ls` and summing the `SIZE` column can **double-count shared image layers** and distort capacity forecasts.

`docker system df` provides a **summary of disk usage across Docker Engine resource groups**: images, containers, local volumes, and build cache. It is the starting point for answering:

1. How much space does Docker account for in each group?
2. Which group is growing rapidly and needs detailed investigation?
3. How much space is marked **RECLAIMABLE**, and why is that figure not a promise of "safe deletion"?
4. How many images/containers/volumes are **ACTIVE**, and how does that affect reclaimability?
5. Which images share layers, which containers have large writable layers, and which volumes require owners and backups?
6. Does disk fullness fall within Docker's reported figures, or are logs, bind mounts, daemon metadata, and OS data also involved?
7. After a controlled cleanup action, how do **metrics and applications** change?

This lesson belongs to the **Docker Engine Operations** chapter in module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: spanning Docker Engine, images/containers, networks/volumes, Dockerfiles and BuildKit, resource controls, supply-chain security, and operational troubleshooting. The focus here is not memorizing a garbage-collection command, but **interpreting metrics accurately, investigating with evidence, and protecting data before acting**.

### 1.1. After This Lesson, You Will Be Able To

- Use `docker system df` and `docker system df -v` to read metrics by storage layer.
- Interpret `TOTAL`, `ACTIVE`, `SIZE`, `RECLAIMABLE`, and percentages, recognizing them as a **point-in-time snapshot**.
- Distinguish shared/unique image sizes, container writable layers, named/anonymous/local volumes, and BuildKit cache.
- Cross-check Docker-reported disk usage against the Docker host's filesystem/VM capacity without double-counting.
- Design a small lab creating data in a container layer and a named volume, verified with read-only CLI commands.
- Record snapshots and trends, identifying causes of disk growth in CI/CD and Compose environments.
- Plan approved reclamation while preserving rollback images, backup-worthy data, and useful caches.
- Distinguish shortages of **bytes**, shortages of **inodes**, log growth, build cache growth, and differences caused by remote Docker contexts.
- Write runbooks and pre/post-cleanup checklists to reduce production risk.

> **Practice scope:** Docker CLI/Engine on Linux containers; Docker Desktop, rootless Docker, the containerd image store, and Buildx builders may alter certain fields and accounting behavior. Lab commands use an authorized Docker daemon without assuming every version returns the exact same format. The author did not execute Docker commands while writing the lesson. **Do not run prune or delete production volumes just to test examples.**

## 2. What Information Does `docker system df` Provide?

Basic syntax:

```bash
docker system df

# View per-resource details:
docker system df --verbose

# Short form:
docker system df -v
```

The command queries the **Docker daemon in the currently selected context**, not necessarily the drive of the laptop running the terminal. Typically Docker returns a table like (these are **hypothetical figures**, not real measurements):

```text
TYPE            TOTAL     ACTIVE    SIZE       RECLAIMABLE
Images          24        11        18.40GB    7.10GB (38%)
Containers      39        18        1.30GB     420MB (32%)
Local Volumes   31        21        16.20GB    5.20GB (32%)
Build Cache     87        0         9.40GB     8.50GB
```

This table must never be read as "Docker can safely delete 7.10 + 0.42 + 5.20 + 8.50 GB." The columns are **accounting metrics and reclaim estimates based on Engine-tracked usage relationships**; Docker has no awareness of business value, rollback points, or data retention contracts.

### 2.1. Main Columns

| Column | Practical meaning | Important caveats |
| --- | --- | --- |
| `TYPE` | Resource group: Images, Containers, Local Volumes, Build Cache | Does not represent the entire OS disk |
| `TOTAL` | Number of objects Engine tracks in the group | Not a size; many objects do not necessarily mean high disk usage |
| `ACTIVE` | Number of objects considered in-use/referenced per Engine rules | Does not mean the object carries live traffic, nor that inactive objects are worthless |
| `SIZE` | Space Engine attributes to the group under current storage logic | Affected by sharing, metadata, storage-driver/platform differences |
| `RECLAIMABLE` | Estimated space reclaimable from resources deemed unused | **Not** a list of objects safe to delete; does not guarantee exact bytes freed |
| `(%)` | Percentage of reclaimable space relative to reported size | Not host `% disk free` and never replaces backup policies |

Some Docker versions format Build Cache or percentages differently; detailed output and `--format` options vary by version. **Read meanings according to the exact Engine in use** and never hard-code column positions when building collectors.

### 2.2. `ACTIVE` Reflects Reference State, Not Busyness

For example:

- An image still referenced by a container—even a **stopped container**—can be counted as active under image usage accounting.
- A volume referenced by a container may count as active even when that container is paused; conversely, a volume **with no referencing container** may hold database backups or recovery data.
- Build cache has usage and reclaim conditions distinct from "running services." A cache record can speed up upcoming builds even if untouched recently.
- A stopped container may hold writable layers and logs needed for incident investigation; never equate stopped with worthless.

From `TOTAL=31, ACTIVE=21` under Local Volumes, you only know the Engine classifies 10 volumes as inactive by current references; you **cannot** conclude those 10 volumes are safe to delete.

### 2.3. Select the Right Docker Engine Before Drawing Conclusions

```bash
docker context show
docker context ls
docker version
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker system df
```

- `docker context show` shows the active CLI context.
- `docker version` separates CLI from Engine API/runtime version.
- `docker info` fetches details from the **daemon**, including Docker Root Dir when supported.
- A remote Docker context reports space on a **remote server**; `df -h` run on your laptop will not measure the same filesystem.
- With Docker Desktop, the Engine usually runs inside a Linux VM/disk image; Docker Root Dir sits **inside the VM**, not necessarily as a direct directory on the Windows/macOS host.

**Rule:** Before comparing two measurements, record the context/daemon identity. Never compare Engine A's `docker system df` yesterday with Engine B's today and call it a growth rate.

### 2.4. A Snapshot, Not Real-Time Telemetry and Not a Disk Bill

`docker system df` observes state **at the moment of invocation**. While builds, pulls, log writes, or volume rotations happen, values can change between runs. Furthermore, physical host disk consumption also depends on:

- CoW, filesystem metadata, block allocations, sparse files, compression/deduplication.
- Log files stored by Docker daemon/containers and log rotation behavior.
- Bind mount sources or data living outside Docker-managed storage.
- Docker daemon metadata, containerd state, registry caches, OS, and other applications.
- Different BuildKit drivers, caches in other builders, and remote builders.
- Virtual/allocated file size of the Docker Desktop VM.

Therefore, **never equate the sum of `SIZE` rows with the host's `df -h`**. Use them to **narrow the direction of investigation**, then measure the real filesystem on the exact daemon host via OS monitoring tools.

## 3. Reading `-v`: From Summary Table to Individual Objects

When `Images` grows or `Local Volumes` consumes large amounts of space, the next step is:

```bash
docker system df -v
```

On many Engine versions, verbose output includes tables for Images, Containers, Local Volumes, and Build Cache. **Format-illustration example** (values are not measurements from a specific Docker host):

```text
Images space usage:
REPOSITORY   TAG   IMAGE ID     SIZE      SHARED SIZE   UNIQUE SIZE   CONTAINERS
my-api       1.2   0a1b...      1.10GB    800MB         300MB         2
my-api       1.3   9c2d...      1.18GB    820MB         360MB         1

Containers space usage:
CONTAINER ID   IMAGE       SIZE     NAMES
aabb...        my-api:1.2  240MB    api-old
ccdd...        my-api:1.3  9MB      api-new

Local Volumes space usage:
VOLUME NAME    LINKS   SIZE
app-data       1       5.60GB
old-backup     0       8.10GB
```

Columns depend on Engine version, driver, and terminal width. Some builders/Engines provide a separate Build Cache table with record metadata. If `-v` omits needed details, use dedicated commands `docker image ls`, `docker container ls -a`, `docker volume ls`, `docker builder du`, or `docker buildx du` where supported.

### 3.1. Do Not Mechanically Add `IMAGE SIZE` Rows

Two image versions often share base layers (OS libraries, language runtimes). Adding `1.10GB + 1.18GB = 2.28GB` from the example table and claiming Docker needs exactly 2.28 GB physically can **double-count** shared layers.

`SHARED SIZE`/`UNIQUE SIZE` help identify sharing. However, calculated sizes depend on the snapshotter/storage driver and how the Engine defines sharing; do not sum all unique sizes expecting an exact match to Docker Root Dir. Build cache may also reference/share layer data.

### 3.2. A Small Container `SIZE` Does Not Mean the App Uses Little Disk

A container showing `SIZE=9MB` in the Containers section usually refers to the **container writable layer**, not the sum of image + mounted volumes + all logs + backups.

If a database writes 20 GB into a named volume, the container's writable layer can stay near 0 while real storage grows large. If an app writes logs to stdout under an unbounded logging driver, the host filesystem can fill up even though container `SIZE` stays small. Read **Containers**, **Local Volumes**, and log driver settings together.

### 3.3. A Volume with `LINKS=0` Is Not Necessarily Trash

`LINKS` in the volumes table typically represents the number of containers linked/referencing the volume (not file counts or database connections). If `old-backup` shows `LINKS=0`, Docker has no idea it might be a backup copy reserved for next month's restore drill.

Marking a volume as "no referencing containers" is a **signal for owner review**, not an instruction to delete. Verify:

- Real volume name, labels, project, and owner.
- Whether it holds live data, backups, migration artifacts, or test data.
- Whether non-Docker applications use the backing storage.
- Backup/restore and retention policies.
- Whether an upcoming deployment/rollback needs this volume again.

### 3.4. Detailed Output Is Not Always a Stable Machine-Readable Table

Docker may provide `docker system df --format` with templates depending on version. Before automating:

```bash
docker system df --help
docker system df -v
```

Never parse with `cut -d' '` or fixed column offsets and feed that into deletion commands. Units (`kB/MB/GB`), column counts, whitespace, and `%` signs can change. For machine-readable metrics, use output formats/API fields supported by your Engine version with a verified schema; collectors should store **timestamp, daemon identity, units, and version**.

## 4. Images: Understanding Shared Layers, Tags, Dangling, and Reclamation

### 4.1. An Image Is Metadata/Layers; a Tag Is Only a Reference Name

`docker image ls` or `docker images` lists image references. One image can have multiple tags; changing tags does not necessarily create new layers. Two image versions can also share base layers. When you pull `node:22-alpine` and build multiple Node apps from that base, shared layers reduce physical storage compared to storing full duplicates per tag.

**Read-only** commands:

```bash
docker image ls
docker image ls -a
docker system df -v
docker image inspect --format '{{.Id}}' IMAGE_NAME
```

`IMAGE_NAME` is a real image reference; do not run placeholders verbatim. `image ls -a` reveals images hidden by default filters/UI formatting depending on version.

### 4.2. Dangling Images Are Not Automatically "Worthless"

An image listed as `<none>:<none>` is commonly called *dangling* when it no longer has a tag referencing it under Docker rules. It may come from repeated builds, intermediate layers, an image retained by an old container, or an artifact kept by operators for rollback.

```bash
docker image ls --filter dangling=true
docker container ls -a
```

Crucially, if a **stopped container** was created from that image ID, removing tags/layers may not free bytes as hoped. Never delete stopped containers in production just to make an image "reclaimable" without confirming the value of their logs/data/rollback role.

### 4.3. Virtual Size, Shared Size, and Unique Size

Consider images A and B:

```text
base layers:      300 MiB (shared)
image A changes:   40 MiB
image B changes:   80 MiB
--------------------------------
individual view:  A=340 MiB, B=380 MiB
logical unique:   A~40 MiB, B~80 MiB
shared storage layers: ~420 MiB
```

This is a **simplified** model, not an exact formula for every snapshotter/host. Image metadata, compression/dedup, manifest configs, and BuildKit caches can cause Engine numbers to differ from this example. The key rule is **never add image reference sizes as if they were four completely independent files**.

### 4.4. When Can an Image Be Removed?

Before considering removing an image, check:

1. Does any **running or stopped** container reference the image ID?
2. Is the image a release kept for rollback, canary, or offline recovery?
3. Does the registry have a trusted copy and do you have permission to re-pull?
4. Is the base image/pinned digest needed for upcoming builds?
5. If multiple tags point to the same image ID, will removing one tag actually free bytes?
6. Is the host air-gapped, on a slow/rate-limited link, or in a production disaster recovery role?

`RECLAIMABLE` never answers these questions. If removal proceeds after approval, re-measure disk and test applications; never promise to free the exact reported `UNIQUE SIZE`.

### 4.5. A Large Image Does Not Mean a Large Writable Layer

A 1.2 GB image can back a container that writes only a few KiB to its writable layer. Conversely, a 50 MB image can run an app writing tens of GiB to `/tmp` or database files in the writable layer if volumes are missing. Separate:

- **Image size**: artifact/layers required by the container.
- **Writable layer**: filesystem changes tied to the container instance.
- **Volumes**: data mounted outside the writable layer.
- **Logs/cache**: separate storage locations and accounting rules.

Never try to solve a volume growing from user data by shrinking a Dockerfile image before identifying the root cause.

## 5. Containers: Measuring Writable Layers Without Missing Logs

### 5.1. What Is the Writable Layer?

A container normally has a dedicated writable layer on top of read-only image layers (copy-on-write). When an app creates/modifies files on paths belonging to the writable filesystem, data grows in that layer. When the container is **removed and recreated**, data residing only in the old writable layer is not preserved; persistent data must move to managed volumes/object storage.

Check existing containers:

```bash
docker container ls
docker container ls -a
docker system df -v
```

A stopped container still retains its writable layer. If it contains critical unmigrated files, removing the container can destroy that data simultaneously.

### 5.2. Inspecting a Specific Writable Layer

On Docker Engine/CLI versions supporting size calculation:

```bash
docker container inspect --size \
  --format 'name={{.Name}} size_rw={{.SizeRw}} size_rootfs={{.SizeRootFs}}' \
  CONTAINER_ID
```

- `SizeRw`: estimated bytes in the container's writable layer.
- `SizeRootFs`: combined image + writable filesystem view size per inspect.
- `CONTAINER_ID` must be replaced with a real ID from `docker container ls -a`.
- Size fields may be unavailable or expensive to compute depending on driver/runtime; if a field is blank, record **unavailable** rather than guessing from image size.

Never take `SizeRootFs` and add the image's `SIZE` for the same container: you would double-count image data already included in `SizeRootFs`.

### 5.3. Logs Can Fill the Disk Without `docker system df` Fully Explaining Why

Apps write continuously to stdout/stderr. The Docker logging driver captures logs; storage paths may sit inside Docker Root Dir, the journal, or an external logging service depending on the driver. Log size **is not necessarily reflected in the container's writable layer**.

```bash
docker info --format '{{.LoggingDriver}}'

docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' CONTAINER_ID
```

Where the system permits Docker's `local` driver and rotation, a sample Compose configuration:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

The image is a placeholder; do not run directly. Other logging drivers (`json-file`, `journald`, remote syslog, or `none`) have distinct retention/reading behaviors. Changing log driver/options usually requires recreating the container to take effect; verify compatibility with `docker logs`, collectors, and compliance retention.

### 5.4. Rapid Writable Layer Growth Is Often an Architectural Signal

If a service generates dumps or temporary files under `/var/tmp` or `/app/output` without lifecycle management, every run can grow the layer. Ask:

- Are the files business data that must be retained? If so, move them to volumes/storage with backups.
- Are they reconstructible cache? If so, design appropriate quotas/expiry/tmpfs.
- Are files created per request or per worker? Is there a memory/disk leak bug?
- Are logs being written to files inside the container instead of stdout/stderr?
- Has a long-lived container accumulated files because it is never rotated/cleaned?

**Never default to deleting the container** before checking whether files in its layer hold valuable state needing recovery. A rebuild/recreate can wipe unbacked data from the app, causing a worse outage than the disk alert.

## 6. Local Volumes: `RECLAIMABLE` Does Not Know Business Data Value

### 6.1. Why Are Volumes More Sensitive Than Re-Downloadable Caches?

Docker volumes store data independently of the container writable layer. A volume can store:

- Database data files, WALs, object indices.
- User-uploaded files, runtime-generated documents.
- Migration data or checkpoints between runs.
- Repository caches, registry storage, rollback artifacts.
- Periodic/offline backups awaiting restore verification.

If a container is deleted, **named volumes generally persist** until an explicit volume deletion occurs. Hence a named volume with no referencing container may be essential or may be forgotten. Docker Engine does not know business owners or retention contracts and cannot decide safely on its own.

### 6.2. Inventory Volumes Without Altering Data

```bash
docker volume ls
docker system df -v

# Replace VOLUME_NAME with a real volume authorized for inspection:
docker volume inspect VOLUME_NAME
```

`docker volume inspect` reports driver, scope, mountpoint, labels, and version-dependent options. Seeing a `local` driver mountpoint under Docker Root Dir **does not mean** you should go into that directory and delete files directly. Docker may use userns/rootless, snapshotters, namespaces, and distinct mount ownership.

**Do not** run `du -sh /var/lib/docker/volumes/*` on an arbitrary host and treat it as the universal official measurement across all storage drivers. It can miss remote volumes, misrepresent VM/rootless setups, or exceed filesystem permissions. Prefer `docker system df -v` and managed storage observability; inspect the host directly only when authorized and when you understand the driver.

### 6.3. `Local Volumes` Does Not Cover Every Data Source

A Compose service may use:

```yaml
services:
  db:
    image: example/db:1.0
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/db

  web:
    image: example/web:1.0
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads

volumes:
  db-data:
```

This is a **structural example**; images are placeholders. `db-data` is a named local volume (when using the default local driver). `./uploads` is a **bind mount** pointing to the host filesystem. If `./uploads` occupies 80 GB, do not expect `docker system df` to report it under `Local Volumes`. Network volumes and remote plugins also have distinct accounting semantics.

Therefore, total filesystem usage on a Docker host can climb sharply even when the `Local Volumes` table grows only slightly. Classify **Docker-managed volumes**, **bind mount paths**, **remote storage**, and **non-Docker filesystems** separately.

### 6.4. `LINKS=0` Does Not Mean Nobody Needs the Volume

A volume may have zero referencing containers because:

- The Compose project was normally `down`ed for maintenance.
- A database is waiting to be restored from a snapshot.
- A backup volume is held under a 30/90-day retention policy.
- A stack changed project name, creating a new volume while the old one was kept for investigation.
- A one-off job exited and its container was removed.

To confirm whether any container still references it:

```bash
docker container ls -a
docker volume inspect VOLUME_NAME
```

Some Docker versions support specific filters when listing containers/volumes; prefer inspecting container names/mounts directly rather than trusting an untested filter expression. Even a volume used by zero Docker containers **can still be retained** under non-Docker policies.

### 6.5. Volume Names, Labels, and Docker Compose Projects

Compose normally generates physical names in the form `<project>_<volume>` unless overridden by `name:` or `external:`. Thus `db-data` in YAML may appear as `checkout_db-data` on the Engine.

```bash
docker compose ls
docker volume ls
docker volume inspect VOLUME_NAME
```

If the project name changes, a new volume may be created while the old one stays around. This scenario both increases `docker system df` usage and tricks the app into thinking it "lost data." **Never delete the old volume** before confirming backups/migrations and ensuring the app points to the right storage.

### 6.6. Mandatory Questions Before Reclaiming a Volume

| Question | Minimum evidence |
| --- | --- |
| Who owns the volume? | Labels, Compose project, application/team inventory |
| Does it contain irreplaceable data? | Business data, backup policy, restore tests |
| Is the volume currently referenced? | `LINKS`, container inspect, workflow schedules |
| Did the volume name change during deployment? | Project history, deployment records |
| Do other volumes share the underlying storage? | Driver/documentation, storage owner |
| Are rollback/recovery paths available? | Restore plan, retention, runbook |
| Who approves deletion and when? | Change ticket, owner, maintenance window |

**Operational rule:** For volumes, `RECLAIMABLE` means **Docker believes there are no matching references to keep it under its own rules**, not authorization to delete enterprise data.

## 7. Build Cache: Why Do CI and BuildKit Make Disk Grow?

### 7.1. Build Cache Is Separate from Running Images

BuildKit retains intermediate layer results, source snapshots, metadata, cache records, and content to accelerate subsequent builds. When you edit `src`, BuildKit can reuse `RUN npm ci` if the lockfile is unchanged. Cache can grow with:

- Many commits, branches, Pull Requests, or release channels.
- Multiple `--platform` targets: `linux/amd64`, `linux/arm64`, etc.
- Multiple build targets, toolchains, dependencies, and Dockerfiles.
- Build steps producing temporary artifacts and compiler caches.
- Named Buildx builders or builder containers keeping separate state.
- Missing retention/GC rules or CI jobs creating new builders.

A Docker host with few runtime containers can still fill up from build cache. Conversely, a production node that only pulls prebuilt images may have almost no BuildKit cache yet large local volumes.

### 7.2. Start from the Summary and the Specific Builder

```bash
docker system df
docker system df -v

# Depending on Docker CLI/Engine support:
docker builder du

# View defined Buildx builders:
docker buildx ls

# View cache usage of the selected builder, when supported:
docker buildx du
```

**Important:** Buildx can use builder drivers like `docker`, `docker-container`, `remote`, or `kubernetes`. Cache for a **named `docker-container` builder** may sit in its own builder volume/container; cache on a remote builder is not necessarily fully reflected in the queried Engine's `docker system df`. Hence when Buildx/CI builds use multiple builders, **check which builder is selected** and where its cache lives.

Do not assume `docker system df` showing Build Cache = 0 means every build cache in your CI pipeline is zero.

### 7.3. `ACTIVE`, Cache Age, and `RECLAIMABLE`

Build cache has future value: an entry unused recently may enable a fast rebuild during an incident; a large entry may also be easily regenerated on the next build. Evaluate:

- Which branches/build targets use the cache?
- Is the cache still referenced or protected by the builder's GC policy?
- Build frequency, network bandwidth, latency, and re-pull/rebuild costs.
- Does it retain cache for platforms/releases needed for rollback?
- Is remote cache export/import configured per policy?
- Are active build jobs currently running?

Clearing cache generally **does not delete source code in Git or registry images**, yet can slow down subsequent builds substantially, spike bandwidth/CPU, and—in non-reproducible workflows—expose build errors previously masked by cache. Never do this during peak CI hours without assessing impact.

### 7.4. Docker Build Cache Differs from App Cache and Registry Storage

| Source of disk growth | Shown in `docker system df`? | Investigation path |
| --- | --- | --- |
| Image layers on daemon | Usually under Images | `docker system df -v`, image/container refs |
| Container writable layer | Usually under Containers | `docker container inspect --size` |
| Named local volume | Usually under Local Volumes per driver | `docker volume inspect`, owner |
| Builder cache using Docker-integrated storage | Usually under Build Cache per builder/driver | `docker builder du`, `buildx du` |
| Remote/Kubernetes Buildx cache | Not necessarily | Builder host/cluster metrics |
| App cache in bind mount `./cache` | Should not be assumed counted in Local Volumes | Host filesystem usage/owner |
| Remote container registry storage | Not local daemon images | Registry storage metrics |
| Docker logs/journald/external logs | Not guaranteed fully visible in `system df` rows | Logging driver/rotation/host disk |
| Docker Desktop VM disk allocation | Not directly a row in the table | Desktop VM/disk image metrics |

This is a **diagnostic classification table**, not a guarantee for every Engine version/driver.

### 7.5. GC Policies Matter More Than Ad-Hoc Pruning

BuildKit/Buildx have garbage collection (GC) and prune options; configuration depends on builder driver and version. In CI pipelines, prefer:

1. **Max storage/keep storage** and age/usage rules per policy.
2. Builder lifecycle: long-lived builders with GC, ephemeral builders with managed cleanup.
3. Cache export/import balanced for build speed and supply-chain security.
4. Alerts based on actual builder usage and free space on the filesystem storing cache.
5. Never letting multiple jobs prune a shared builder while another build actively uses cache.

Commands like `docker builder prune` or `docker buildx prune` **delete cache** and are not part of this lesson's read-only lab. Use them only after selecting the right builder, checking `--help` for your version, assessing impact, and obtaining owner approval. **Never prune the whole daemon just because Build Cache looks large.**

## 8. Docker Root Dir, Docker Desktop, Remote Engines, and Filesystem Metrics

### 8.1. Docker Root Dir Lives on the Daemon Host, Not Always `/var/lib/docker`

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker info --format '{{.Driver}}'
docker info --format '{{.LoggingDriver}}'
docker system df
```

- Traditional rootful Docker Engine on Linux usually stores data under Docker Root Dir such as `/var/lib/docker`, though this can be customized.
- Rootless Docker may use paths under the operating account's home directory and user namespaces.
- Docker Desktop typically runs a Linux VM/disk image; disk observed on the macOS/Windows host follows different accounting from the internal daemon.
- Storage drivers like `overlay2` or containerd-based image stores calculate/store snapshots differently.
- Remote Docker contexts return metrics from the remote daemon, not the client machine.

Therefore, never write automation assuming "every Docker machine uses `/var/lib/docker` and can be `du`-checked directly."

### 8.2. Comparing Against Host Filesystem Capacity

On the **Linux daemon host itself** (not your laptop if the daemon is remote), OS tools can inspect:

```bash
# Measure with OS tools on the daemon host; do not run on production without authorization.
df -h
df -i
```

- `df -h`: total capacity/used/available by filesystem mount.
- `df -i`: inode counts; a filesystem can report "No space left on device" from **inode exhaustion** even with bytes still available.
- `docker system df`: groups Docker resources; does not replace the two checks above.
- The filesystem backing Docker Root Dir may be shared with systemd journal, applications, and other filesystems.

Running `df -h` on a **client laptop** connected to a remote daemon **cannot be compared directly** against the server's `docker system df`. On Docker Desktop, check VM disk allocation telemetry/settings to understand host disk consumption.

### 8.3. Why Does `df -h` Not Rise by the Exact `RECLAIMABLE` Amount After Deleting Images?

There are several reasons:

- Shared layers are still referenced by other images, containers, or caches.
- Engine sizes are logical/snapshotter figures; filesystem blocks/metadata measure differently.
- Running processes/log writers continue writing data during cleanup.
- Sparse files/VM disk images may not shrink physical host file size immediately after freeing data inside the VM.
- Overlay/snapshot layers, reserved filesystem blocks, and background GC are not yet finished.
- An unlinked file/mount still has an open file descriptor held by a process, preventing immediate block release (must be investigated with authorized host tools).
- The alert monitors a different mount than Docker Root Dir.

Therefore, evaluate reclamation by recording **baseline**, **action**, **Docker result**, **host filesystem result**, and **application status**—never by matching a single `RECLAIMABLE` number.

### 8.4. Observation Scope Limits

`docker system df` is **not**:

- A CPU/RAM statistics tool; use `docker stats` and runtime metrics for other resources.
- A sensitive-data scanner for volumes; it cannot tell which files hold PII.
- Proof that backups are restorable.
- A vulnerability/SBOM/provenance audit for images.
- A remote registry or cloud object storage analyzer.
- A 24/7 monitoring or automated alerting system.
- A cleanup tool; **`df` is a measurement**, it deletes nothing.

In multi-Engine infrastructure, collect metrics per **individual daemon** and aggregate by environment labels; never let one context stand in for the whole cluster.

## 9. Safe Lab: Create Small Data in a Writable Layer and a Named Volume

The lab objective is to demonstrate: **one container can grow its writable layer and a volume separately**, without image layers growing correspondingly. Use small test data, clear resource names, and no `prune`.

### 9.1. Prerequisites and Safety Boundaries

- Use only an authorized dev/lab Docker host with enough free space (a few tens of MiB plus the Alpine image).
- Ensure `df-lab-container` and `df-lab-data` **do not exist yet**; if they do, **do not overwrite**—pick different lab names and substitute consistently.
- Never run this lab on a production Engine or reuse a real workload's volume name.
- Ability to pull `alpine:3.21` from an approved registry.
- Commands below create only `16 MiB` in a named volume and `8 MiB` in the container writable layer.
- Never use `--privileged`, host bind mounts, the Docker socket, or bulk delete commands.
- Actual figures depend on CoW/compression/block accounting; expect **trends**, not exact MiB-for-MiB matches.

### 9.2. Capture the Engine Baseline Before Testing

```bash
docker context show
docker system df
docker system df -v

# Ensure no name collisions.
docker container ls -a --filter name=df-lab-container
docker volume ls --filter name=df-lab-data
```

If those names already hold data, stop and pick different names rather than running `docker container rm -f` or `docker volume rm -f`. Save the baseline with timestamp and context, as other jobs on the host might build during the lab.

### 9.3. Create the Named Volume and Test Container

```bash
docker volume create df-lab-data

docker run \
  --name df-lab-container \
  --label lesson.docker.df=lab \
  --mount type=volume,src=df-lab-data,dst=/data \
  alpine:3.21 \
  sh -c '
    dd if=/dev/zero of=/data/volume.bin bs=1M count=16
    dd if=/dev/zero of=/tmp/writable.bin bs=1M count=8
    du -h /data/volume.bin /tmp/writable.bin
  '
```

Explanation:

- `docker volume create` creates a Docker-managed named volume.
- `--mount type=volume,src=df-lab-data,dst=/data` attaches the volume at `/data`.
- `/data/volume.bin` sits on the **named volume**, not in the container writable layer.
- `/tmp/writable.bin` is not under any mount in this example, so it resides in the container's **writable layer**.
- `dd` creates zero-byte files of roughly 16 MiB and 8 MiB depending on environment; CoW/compression and filesystem accounting may alter reported sizes.
- The container **exits** when done yet stays present because `--rm` is omitted; this is intentional so we can inspect its writable layer and volume references.

**Note:** If `dd` fails on permissions/space or the image is unavailable, do not increase `count` larger to "force a difference." Check quotas/available space and keep the host safe. There is no need to create multi-GiB files for this lesson.

### 9.4. Read Results After the Container Exits

```bash
docker container ls -a --filter name=df-lab-container
docker volume inspect df-lab-data
docker system df
docker system df -v

docker container inspect --size \
  --format 'size_rw={{.SizeRw}} size_rootfs={{.SizeRootFs}}' \
  df-lab-container
```

Expected **data relationships**:

| Object | Lab file | Docker section typically reflecting it |
| --- | --- | --- |
| Image `alpine:3.21` | Pulled image layers | Images |
| Container `df-lab-container` | `/tmp/writable.bin` (8 MiB) | Containers/writable layer |
| Volume `df-lab-data` | `/data/volume.bin` (16 MiB) | Local Volumes if local driver/accounting supports it |
| Build Cache | No Dockerfile build in this lab | Unchanged by lab, though background host jobs may vary it |

Even though the container exited, the volume remains **referenced by the container object** until the container is removed, so `ACTIVE`/`LINKS` may reflect that relationship even when no process is running. Verify with `docker volume inspect` and `docker container inspect`.

### 9.5. Demonstrating Changes After Removing the Container While Keeping the Volume

Apply only to **the exact lab container created**, after collecting evidence; the command below deletes the container, so verify the name carefully:

```bash
# Remove only the exited lab container; no -f, no prune:
docker container rm df-lab-container

# The volume remains, as it was not deleted above:
docker volume inspect df-lab-data
docker system df
docker system df -v
```

When the container object is removed, its writable layer (and `/tmp/writable.bin`) disappears per lifecycle. Named volume `df-lab-data` still persists along with `/data/volume.bin`. At this point the volume may show `LINKS=0`/inactive, yet its data has not been deleted.

**Key learning point:** `RECLAIMABLE` for local volumes can increase after removing the container, even though the volume still holds **intentionally created data**. Docker cannot tell whether that data is important.

### 9.6. Verify Volume Data Persists Using a Read-Only Container

If environment policy permits creating a second lab container:

```bash
docker run --rm \
  --mount type=volume,src=df-lab-data,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'ls -lh /data/volume.bin && du -h /data/volume.bin'
```

This command only reads metadata of the created file with the volume mounted `readonly`. It modifies nothing in the volume and removes the **helper container** on exit via `--rm`. Behavior may differ under rootless/LSM policies or if Docker Engine needs to pull the image; do not escalate privileges just to read a file.

### 9.7. Controlled Cleanup, Never Bulk-Deleting Volumes by Default

After confirming the volume holds only test files and is authorized for removal:

```bash
docker volume inspect df-lab-data

# ONLY AFTER confirming this is the lab volume authorized for deletion:
docker volume rm df-lab-data
```

`docker volume rm` deletes **one specified named volume** with no automatic undo. If you want to keep the data for further practice or the volume has a different name, **do not run** the delete command. Never use `docker system prune`, `docker volume prune`, or `docker system prune --volumes` to clean up the lab.

Image `alpine:3.21` may remain in the local cache; **do not attempt to remove it** if other workloads on the Engine use it. Using an image in a lab does not grant permission to delete it from a shared daemon.

### 9.8. Interpreting Results After the Lab

Compare the three snapshots:

1. Before creating resources.
2. After the container exits while both container object and volume remain.
3. After removing the container while keeping the volume.

You may observe `Images` increase on initial pull, `Containers` increase from the writable layer, and `Local Volumes` increase from the data file. After removing the container, `Containers` decreases and the volume may become inactive/estimated reclaimable. Physical disk usage need not match the exact bytes written by `dd` due to filesystem/cache/snapshotter effects.

This experiment clarifies **accounting and lifecycle**; it is not an I/O benchmark, does not measure Docker memory usage, and does not prove you can safely delete all `RECLAIMABLE` space on a production Engine.

## 10. Turning `docker system df` into an Operational Time Series

A single `system df` table at 10:00 only answers "how is space currently categorized by the Engine?" To forecast **how long until the filesystem fills** or spot runaway BuildKit cache growth, collect a time series with clear timestamps and identities.

### 10.1. What Should Each Measurement Record Include?

| Group | Fields to record | Why? |
| --- | --- | --- |
| Identity | Docker context, daemon name/ID, Engine version | Avoid mixing multiple hosts/daemons |
| Timestamp | UTC timestamp, timezone, and sampling latency | Compare measurement intervals accurately |
| `docker system df` | `TOTAL`, `ACTIVE`, `SIZE`, `RECLAIMABLE` per `TYPE` | Track fluctuations across Docker resources |
| Image detail | Image IDs, references, shared/unique, referencing containers | Distinguish new releases vs. duplication |
| Container detail | Container IDs, stopped/running, writable layers | Detect processes writing data to the wrong layer |
| Volume detail | Volume names, links, owners, sizes per driver support | Track persistent data without auto-deleting volumes |
| Build detail | Builder identity/driver, cache usage, GC configuration | Separate Docker builder from Buildx/remote caches |
| OS disk | Filesystem capacity, available bytes, inode usage | Know true pressure on the disk holding Docker data |
| Logs | Logging driver, rotation, ingestion rate | Attribute log-driven disk growth |
| Workload | Build/rollout counts, image digests, app traffic | Correlate growth with business activity |

If you save `docker system df` output without host/context identity, a multi-daemon setup can produce a fake "100% disk drop" graph simply because a collector switched contexts.

### 10.2. Read-Only Manual Snapshot

On a Docker host/lab, record a checkpoint:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
docker context show
docker info --format 'daemon={{.Name}} root={{.DockerRootDir}}'
docker system df
docker system df -v
```

These commands are **observation-only** and delete nothing. In automation, prefer JSON/templates/API fields supported by your Docker version instead of parsing fixed-width table columns. Collectors must handle CLI errors, empty outputs, and slow execution when volume/image counts are very large.

On PowerShell or Windows terminals, `date -u` may not exist; use the shell's UTC clock instead. Always record explicit timestamps and timezones; **POSIX shell is not required**.

### 10.3. Scheduling Measurements and Alerting on Useful Signals

An **illustrative reference plan (not a mandatory standard)**:

- Collect daemon host disk capacity/available/inodes every few minutes via OS monitoring.
- Collect `docker system df` on a coarser interval, e.g., 15–60 minutes depending on object count and measurement cost.
- Run `system df -v` during detailed triage or approved windows; avoid running it every second across all hosts.
- Monitor Buildx builder cache where the data actually resides.
- Alert when free bytes drop below a **defined safety headroom**, growth rate spikes abnormally, or disk/inodes approach exhaustion.
- Correlate with build/rollout/logging events to explain why groups grew.

**An alert based solely on "high reclaimable" can miss the real target.** A disk with 70% free space and large reclaimable cache is not an incident; conversely, a disk with 1% free space and small reclaimable images is an urgent emergency if logs or volumes are growing.

### 10.4. Estimating Growth Rate and Time Remaining

Suppose on the same Docker daemon and filesystem, **illustrative** numbers show:

| Time | Available disk | Build Cache | Local Volumes |
| --- | --- | --- | --- |
| Monday 09:00 | 80 GiB | 8 GiB | 30 GiB |
| Tuesday 09:00 | 68 GiB | 14 GiB | 35 GiB |
| Wednesday 09:00 | 55 GiB | 20 GiB | 40 GiB |

Free space drops by about 12–13 GiB/day, while cache grows ~6 GiB/day and local volumes grow ~5 GiB/day. You can hypothesize that builds and application data are both contributing, though **correlation alone is not proof**.

With a safety reserve of 25 GiB, 55 GiB currently available, and an assumed depletion rate of 12 GiB/day, the estimated time before hitting reserve is:

\[
T_{\text{reserve}} \approx \frac{55-25}{12} = 2.5\ \text{days}.
\]

This is a **linear estimate** for prioritizing investigation, not an exact prediction: workloads, compression, filesystem behavior, and log rates change. In production, track peak growth rates and provision capacity well before hitting thresholds.

### 10.5. Dashboards Should Keep Independent Series

A well-designed dashboard separates:

1. **Disk available %/bytes** and inode usage of the real filesystem.
2. **Images size/reclaimable** from Docker Engine.
3. **Container writable layer size**.
4. **Local Volumes size**, if supported by the driver.
5. **Build Cache size**, per builder identity if using Buildx.
6. **Log volume/ingestion rate** and log store usage.
7. **Build count/deploy count** to correlate changes.

Never sum them all together as if they were non-overlapping sources. Docker accounting can share layers, external volumes, or builder caches that cannot be combined by simple addition.

### 10.6. Do Not Turn `docker system df -v` into an I/O-Heavy Disk Scan

On Engines with very large numbers of volumes/images, calculating detailed sizes can take significant time or disk I/O. Before polling aggressively:

- Check whether the Engine/builder is under load.
- Rate-limit verbose polling and avoid overlapping collectors.
- Enforce timeouts, bounded retries, and sensible schedules.
- On daemon timeout, record "metric unavailable" rather than 0 (to avoid false alerts).
- Never scan millions of files directly inside a mounted DB volume every minute.
- Gather host filesystem metrics from OS telemetry independently of Docker resource accounting.

## 11. Safe Disk Cleanup: Measure First, Approve Second

### 11.1. Triage Order When Disk Is Nearly Full

A risk-reducing decision flow:

```mermaid
flowchart TD
    Alert["Disk available drops / alert"] --> Scope["Confirm daemon context<br/>and real filesystem"]
    Scope --> Snapshot["Capture Docker df + OS disk<br/>logs/volumes/builder"]
    Snapshot --> Classify{"Which group grew?"}
    Classify -->|Images| Images["Check refs, stopped containers,<br/>rollback image digests"]
    Classify -->|Volumes| Vols["Verify owner, backups,<br/>retention, restore policy"]
    Classify -->|Build cache| Cache["Builder identity, active jobs,<br/>GC policy/impact"]
    Classify -->|Logs/other| Logs["Logging driver, rotation,<br/>host filesystem/inodes"]
    Images --> Approve{"Plan and approval<br/>in place?"}
    Vols --> Approve
    Cache --> Approve
    Logs --> Approve
    Approve -->|Not yet| Preserve["Preserve data<br/>gather evidence / reduce load safely"]
    Approve -->|Yes| Change["Selective reclaim<br/>under maintenance policy"]
    Change --> Verify["Re-measure + app healthy<br/>+ rollback intact"]
```

In production running low on space, use **service-stabilizing measures** as well (reducing log verbosity per policy, expanding disks, pausing build jobs with approval) rather than blindly deleting data. Never run destructive actions before verifying whether volume data needs recovery.

### 11.2. Distinguishing Cleanup Commands — To Understand Risk Scope Only

| Command or group | Typical scope of impact | Risks to review |
| --- | --- | --- |
| `docker image prune` | Untagged/unreferenced images per flags | Can delete older images needed for rollback or pull cache |
| `docker image prune -a` | Expands to all unused images per Docker references | Loses pulled artifacts needed for offline/recovery |
| `docker container prune` | Stopped containers per policy | Loses writable layers, logs/evidence, and container metadata |
| `docker builder prune` | Build cache of the associated builder | Slows CI builds; loses useful cache |
| `docker buildx prune` | Buildx builder cache for the selected builder | Easy to target wrong builder; can impact other pipelines |
| `docker network prune` | Unused networks per rules | Affects temporarily stopped stacks/deployments |
| `docker volume prune` | Unused local volumes per CLI/version filters | **Can delete business/backup data** |
| `docker system prune` | Multiple unused types: containers, networks, images/cache per flags | Broad scope; hard to preserve evidence/rollback |
| `docker system prune -a` | Expands scope to unused tagged images | Triggers re-pulls/cold starts; removes rollback images |
| `docker system prune --volumes` | Adds volume deletion per CLI/version semantics | **Risk of irreversible data loss**; avoid especially |

This table is for **recognizing consequences**, not a runbook to execute. Flags/filters and definitions of "unused" can differ by Docker version; check `--help` and documentation approved by your organization before acting. In particular, a volume considered unused by Docker does not mean it is safe to delete under data governance policies.

### 11.3. Why Avoid `-f`/`--force` Without Verification?

Some prune commands offer `--force` to skip interactive confirmation. This **does not make the command more accurate or safer**; it merely removes the operator's chance to catch an overly broad scope. For production, instead of putting `--force` into scripts, ensure you have:

1. Specific resource names/IDs confirmed by their owners.
2. A list of dependent containers/images/references.
3. Proven backups/restores or re-pull/rebuild paths.
4. Expected impact on CI builds and runtime workloads.
5. An approved maintenance window and rollback plan.
6. Post-change capacity and health verification.

If those facts are missing, the right response is **preserving state or legitimately expanding capacity while investigating**, never guessing a prune command.

### 11.4. Even Targeted Cleanup Can Impact Workloads

Even `docker container rm CONTAINER_NAME`, deleting **a single** container, can discard:

- A writable layer containing diagnostic clues.
- Uncollected container logs/metadata.
- The ability to restart a stopped instance for rollback.
- Mount references that shift a volume from active to reclaimable.
- Dependencies of test/recovery workflows.

Always confirm the target against the right Docker context and ownership before removing. For images, untagging does not necessarily free layers; for build cache, GC can affect build throughput. No delete operation is "obviously safe" based solely on `docker system df` output.

### 11.5. What Measurements Are Needed After Cleanup?

```bash
docker context show
docker system df
docker system df -v
docker container ls -a
```

On an authorized Docker host, also check OS disk bytes/inodes on the exact filesystem, logs, and application health. Compare:

- Before/after Engine figures and shared layer effects.
- Actual available disk, inode usage, and ongoing growth rate.
- Remaining images/containers/volumes/builders.
- Service up/healthy state, API smoke tests, latency/error rates, and backlogs.
- Rollback/re-pull/rebuild readiness if cache was reduced.
- Accessibility of critical volume data and intact backup policies.

If reclaimed bytes are lower than expected, **do not reflexively run a broader prune**. Return to checking layer inventory, builder drivers, logs, VM disk allocation, and filesystem usage.

## 12. Analyzing Six Common Disk Growth Scenarios

### 12.1. Scenario A — CI Builds Every Commit; Cache Grows Relentlessly

**Symptom:** `docker system df` shows Build Cache growing from 4 GB to 25 GB over several days. Containers and Local Volumes barely change.

**Hypothesis:** Multiple branches, targets, or platforms generate cache records; builder GC is misconfigured; or CI creates named builders retaining volumes. Investigate:

```bash
docker system df -v
docker buildx ls
docker buildx du
docker builder du
```

Do not assume the CI builder's cache lives inside the queried Docker Engine. Inspect the Buildx driver/selected builder, CI job logs, and Docker Root Dir. Tune GC/retention with the pipeline team to balance cache hit rate and disk headroom. Never run `builder prune -a` mid-build.

**Verification:** Cache stabilizes across build cycles, available disk stops dropping excessively, and post-change build times/cache hit rates remain acceptable.

### 12.2. Scenario B — Images Grow with Every Deploy While Containers Stay Steady

**Symptom:** Images `SIZE`/`RECLAIMABLE` grow while running service counts remain nearly constant.

**Hypothesis:** CI/CD pulls many tags/digests, old releases are kept, or base layers change. Investigate:

```bash
docker image ls -a
docker system df -v
docker container ls -a
```

Record image IDs, tags, shared/unique sizes, referencing containers, and the list of rollback images. **Do not** blindly delete all `<none>` or unused images if the host is air-gapped/offline or rollback runbooks depend on them.

**Verification:** Retention aligns with the required number of rollback releases, pull/recovery is tested, and host usage stabilizes. Removing one image tag may not free layers if another tag still references them.

### 12.3. Scenario C — Volume Grows Rapidly Despite Small Image Size

**Symptom:** `Local Volumes` climbs steadily while app binaries/images are small. A DB container uses named volume `db-data`.

**Hypothesis:** Organic business data growth, WAL/snapshots/backups retained too long, or the app writes cache to the wrong path. Investigate:

```bash
docker system df -v
docker volume ls
docker volume inspect VOLUME_NAME
```

Check ownership/retention/DB metrics and backup/restore status. **Never use `docker volume prune` to "clear junk"** in a DB environment. A volume showing `LINKS=0` may be a retained backup.

**Verification:** Capacity planning and cleanup occur **at the application/storage layer per policy** (e.g., backup/WAL retention, archival) without losing data. Docker does not decide which files inside a volume can be deleted.

### 12.4. Scenario D — Host Disk Is 95% Full Yet `docker system df` Is Small

**Symptom:** OS reports the filesystem hosting Docker is nearly full, yet the sum of `system df` rows looks modest.

**Hypothesis:** Container logs, journald, bind mounts, non-Docker files, Docker Desktop VM image, or a different mount. Investigate:

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker info --format '{{.LoggingDriver}}'
docker system df
```

On the daemon host itself, check disk/inode telemetry, log driver/rotation, the Docker Root Dir mount, and external/bind data. Never delete images/volumes reflexively when they may not be the source filling the disk.

**Verification:** OS filesystem available space increases or growth rate is controlled at the true source; Docker services keep running and required logs stay intact.

### 12.5. Scenario E — Docker Desktop Deleted Images Yet VM Disk File Stays Huge

**Symptom:** `docker system df` drops noticeably after valid reclamation inside the Desktop VM, yet Docker Desktop's disk file/footprint on Windows/macOS has not shrunk proportionally.

**Hypothesis:** Space inside the VM was freed, yet the VM's virtual disk image has not been compacted/reclaimed by the platform mechanism.

**Approach:** Verify `system df` and free space **inside the Engine VM** using Docker Desktop-supported tools; check your Docker Desktop version's disk image management policy. Never manually edit/delete the disk image file or run host filesystem utilities without official instructions and proper backups.

### 12.6. Scenario F — Engine Has Almost No Images Yet Reports Out of Inodes

**Symptom:** Builds/pulls fail with `no space left on device`; `df -h` still shows GB free, yet `df -i` is near 100% on the relevant filesystem.

**Hypothesis:** Too many tiny files in cache, logs, workspace bind mounts, or image/storage metadata. `docker system df` reports `SIZE` in bytes and does not directly show inode exhaustion.

**Approach:** Identify filesystem/inode consumers via host observability and workload owners. Do not run broad prunes just because reclaimable bytes look small. Locate the directory tree causing inode pressure and apply its proper cleanup policy before deleting.

## 13. Quick Diagnostic Table When `docker system df` Misleads

| Symptom | Common misinterpretation | Correct investigation |
| --- | --- | --- |
| `docker system df` shows `RECLAIMABLE=8GB` | "Running prune will safely free exactly 8 GB" | Check objects/refs/shared layers, backups/rollback, host disk, and policy |
| Images `TOTAL` is high | "Every image holds an independent copy of base layers" | `docker system df -v` shared/unique, tag/image IDs |
| `docker image ls` shows many `<none>` | "All of them are trash ready for immediate deletion" | Check container references, build/rollback artifacts, retention |
| Image `SIZE=1GB` while container `SIZE=10MB` | "The app uses only 10 MB of disk total" | Image layers + writable layer + volumes + logs |
| Container `exited` yet Docker still counts space | "Docker failed to free cache properly" | Stopped container's writable layer and metadata still exist |
| Local Volume has `LINKS=0` | "Nobody needs this data" | Volume owner, backups, retention, pending restore/project history |
| Volume is huge yet `docker container inspect --size` is tiny | "Container size metric is broken" | Data lives in a named volume, not the writable layer |
| Bind upload dir is 40 GB yet `Local Volumes` does not grow | "Docker isn't tracking writes" | Bind mounts live on the host filesystem, outside Local Volumes |
| Build Cache grows rapidly | "New images are getting huge" | `docker builder du`, `docker buildx ls/du`, selected builder/driver |
| `docker system df` Build Cache low, CI disk high | "There is no CI cache" | Cache sits in a Buildx `docker-container`/remote builder, workspace, or logs |
| Docker `SIZE` drops yet OS free space does not rise | "Cleanup command deleted the wrong thing" | Shared layers, VM disk allocation, open-but-deleted files, host logs, FS metadata |
| Disk full yet `Images RECLAIMABLE=0` | "Nothing left to investigate" | Volumes, writable layers, logs, bind mounts, inodes, other host data |
| `docker system df -v` runs slowly | "The Engine is broken" | Many local volumes, driver accounting, disk I/O pressure; reduce polling rate |
| `docker system df` changes after switching context | "Docker just deleted all data" | Compare daemon identity/context, Docker Desktop vs. remote host |
| Laptop `df -h` differs from Docker CLI figures | "Docker is reporting wrong numbers" | CLI connects to a remote Engine/VM on a different filesystem |
| `df -h` shows free space yet file creation fails | "Docker has an image bug" | `df -i`, filesystem quotas, read-only mounts, ownership, disk blocks |
| `docker image rm` on one tag frees no space | "Layers cannot be deleted" | Other tags, containers, shared layers, build cache references |
| Build time spikes sharply after cleanup | "Docker BuildKit suddenly got slow" | Cache was reclaimed, forcing dependency pulls/rebuilds; check GC policy |
| After changing Compose project, new volume grows | "App lost the old volume" | Project prefix, external volumes, mount targets, and migration history |
| Disk keeps growing after enabling log rotation | "Changing the driver had no effect" | Were containers recreated, are logs on another driver, or writing app log files? |
| `docker system df --format ...` errors | "Machine lacks Docker df" | `docker system df --help`, Engine/CLI version and supported syntax |
| Local volume size not displayed | "Volume has size zero" | Driver/accounting unsupported or unmeasurable; record as unknown |
| App rollback fails after image cleanup | "Re-pulling always recovers every release" | Registry digest availability, credentials, offline dependencies, policy |
| `docker volume prune` suggested during disk shortage | "Unused means no data worth keeping" | Block automated decision; review data owners and restore capability |

### 13.1. Diagnose Layer by Layer, Never from a Single Metric

A short production host workflow:

1. **Right Engine:** `docker context show`, daemon identity, Root Dir, Engine version.
2. **Right filesystem:** OS disk capacity, inode usage, and mount holding Docker data.
3. **Right group:** `docker system df` to see Images/Containers/Local Volumes/Build Cache.
4. **Right object:** `docker system df -v`, image/container/volume inspect, and Buildx builder identity.
5. **Right owner:** Compose project, labels, CI build pipeline, stateful data, and rollback plan.
6. **Right action:** Propose reclaim/retention changes based solely on proven root causes.
7. **Right post-fix evidence:** Docker df, OS disk, app health/SLO, backups, and rollback readiness.

If evidence is missing at steps 4–5, record **SAFE RESOURCES FOR DELETION NOT YET IDENTIFIED** instead of guessing.

### 13.2. Never Generate Automated Cleanup Actions from Text Parsing Alone

`docker system df -v` output is a report, not a deletion manifest. A script scanning for `LINKS=0` and running `docker volume rm` on every match can cause catastrophic data loss. Likewise, a script seeing `RECLAIMABLE > 50%` and invoking `system prune --volumes` confuses **capacity observation** with **authorization**.

If an organization automates cleanup, the system must enforce allowlisted resource types, labels/owners, retention cutoffs, locks/concurrency controls, backup validation, audit logs, rate limits, and recovery testing. Never treat a Docker metric as default permission to delete.

### 13.3. What Requires Escalation Instead of Cleanup?

- A business data volume growing unexpectedly with no confirmed owner or backup.
- Filesystem 99% full and the Docker daemon beginning to throw I/O errors.
- Space not recovered as expected after cleanup, signaling a possible filesystem/VM issue.
- Inode exhaustion alerts on a shared host without knowing which workload is responsible.
- Remote builder cache affecting multiple teams' CI/CD pipelines.
- Unarchived logs needed for an active incident or security investigation.
- Registries unable to guarantee old image digests can be re-pulled for rollback.

In these scenarios, prioritize incident response by severity, coordinate with infrastructure/storage/security/application owners, and preserve data.

## 14. Practice Exercises and Reflection Questions

### 14.1. Exercise A — Reading the Summary Table Without Deleting Anything

Given the **hypothetical** output:

```text
TYPE            TOTAL   ACTIVE    SIZE       RECLAIMABLE
Images          40      18        28.0GB     10.0GB (35%)
Containers      55      20        2.5GB      1.1GB (44%)
Local Volumes   62      37        45.0GB     17.0GB (37%)
Build Cache     130     0         15.0GB     13.0GB
```

**Task:** Identify which type is largest by `SIZE` and which has the largest absolute `RECLAIMABLE`; explain why you must **not** pick `Local Volumes` as the first deletion target merely because 17 GB is reclaimable. Choose read-only commands to investigate each type.

**Hint:** `Local Volumes` is largest by `SIZE` (45 GB) and absolute `RECLAIMABLE` (17 GB), yet may contain data that must be preserved; deletion decisions must rely on owners/backups. `Build Cache` is a candidate for GC investigation, yet requires checking the builder/CI jobs first.

### 14.2. Exercise B — Two Images Sharing Layers

Image A has 200 MiB shared base and 40 MiB unique. Image B has the same 200 MiB shared base and 70 MiB unique.

**Task:** Why does adding `A size 240 MiB + B size 270 MiB` double-count the base? Estimate the logical unique storage required for both images under the simplified model, then explain why actual numbers must still be read from Docker Engine rather than assumed to equal exact physical bytes.

**Hint:** Without other factors in the model, storage layers total roughly 200 + 40 + 70 = 310 MiB, not 510 MiB. Actual disk usage depends on the snapshotter, cache sharing, and filesystem accounting.

### 14.3. Exercise C — Independent Writable Layer and Volume

Using the lab from Section 9, record `docker system df` and `docker system df -v` before and after creating the container. Verify that the stopped container contains `/tmp/writable.bin` and volume `df-lab-data` holds `/data/volume.bin`.

**Task:** Explain the difference between files in the writable layer and in a named volume. After **removing only the lab container** while keeping the volume, how may `RECLAIMABLE`/`ACTIVE`/`LINKS` change? Why does keeping the volume preserve the 16 MiB of data?

Do not perform any cleanup on a shared Engine or if lab names do not match/collide with other resources.

### 14.4. Exercise D — OS Disk Grows While Docker `df` Barely Changes

A Linux daemon host reports 94% used in `df -h`, while Docker Images/Containers/Local Volumes/Build Cache totals remain fairly small and flat.

**Task:** List at least five space consumers that can sit outside the report or follow different accounting: Docker logs, journald, bind-mounted app data, non-Docker processes, filesystem metadata, open-but-deleted files, or another partition. Propose an investigation order **on the exact daemon host**, including `df -i`.

### 14.5. Exercise E — CI Buildx Cache Growing Across Branches

Docker Engine builds images for many PRs on a named builder, frequently targeting `linux/amd64` and `linux/arm64`. Build Cache rises while build duration stays low.

**Task:** When should you check `docker builder du` vs. `docker buildx ls`/`buildx du`? Why should you not run `buildx prune` while builds are active? Define retention criteria covering builder owner, cache age/size, target platforms, build SLA, and disk headroom.

### 14.6. Exercise F — Rollback Images and Mutable Tags

Production currently runs image digest `D2`. Tag `app:stable` previously pointed to `D1` and was re-pushed today pointing to `D2`. An operator plans to delete all unused images because `RECLAIMABLE` is high.

**Task:** Why might image `D1` still be needed for rollback even with zero running containers? Does a registry guarantee retaining `D1` by digest forever? Could `D1` be re-pulled in an offline environment? What release evidence should be stored?

### 14.7. Exercise G — Unmounted Volumes Under Retention

`docker system df -v` lists `migration-backup` with `LINKS=0`, size 12 GB. The data team confirms it must be retained for 30 days in case a migration needs recovery.

**Task:** Should this volume be classified as "considered unused by Docker" or "authorized for deletion"? Design labels/inventory, retention expiry, restore tests, and approvals to prevent accidental automated cleanup.

### 14.8. Exercise H — No CPU/Disk Monitoring from `docker system df`

One container suffers heavy CPU throttling despite a small image size; another writes 500 MB/min of logs. Both are checked in `docker system df`.

**Task:** Specify why the command cannot diagnose CPU throttling, and why logs can fill the disk without increasing the writable layer proportionally. List `docker stats`/cgroup telemetry, log driver/rotation, and application metrics to add.

### 14.9. Review Questions

1. Is `docker system df` a read operation or a resource deletion operation?
2. What are the four `TYPE` groups commonly displayed?
3. How does `TOTAL` differ from `SIZE`?
4. Does `ACTIVE` mean the container is receiving live requests?
5. Why can a volume with `LINKS=0` still contain business data?
6. Does `RECLAIMABLE` mean deleting everything is safe?
7. Is `RECLAIMABLE (35%)` the host's free disk percentage?
8. Why can summing `docker image ls` `SIZE` values double-count space?
9. What do `SHARED SIZE` and `UNIQUE SIZE` help identify?
10. Can different tags point to the same image ID?
11. Can a stopped container continue referencing an image and volume?
12. What does a writable layer hold, and how does it differ from image layers?
13. Why does a small `SizeRw` not prove an app uses little disk?
14. Which values does `docker container inspect --size` measure?
15. How do local volumes and bind mounts differ in management and Docker `df` reporting?
16. What extra information does `docker system df -v` provide over the summary table?
17. When using a Buildx `docker-container` or remote builder, where can cache be stored?
18. When are `docker builder du` and `docker buildx du` useful?
19. Why should Build Cache not be treated as useless data by default?
20. Does Docker Root Dir live on the CLI machine or the daemon host?
21. How can a Docker Desktop VM disk image change more slowly than logical reclamation?
22. Why do `df -h` and `docker system df` not necessarily sum to the same number?
23. Can inode exhaustion trigger "No space left on device" while free bytes remain?
24. Which command must be checked before comparing two snapshots to ensure the same daemon?
25. Why do log driver/rotation settings affect disk capacity forecasts?
26. After deleting a container while keeping a named volume, what happens to the data?
27. Why must you never run `docker volume prune` simply because `LINKS=0`?
28. What data must be recorded to evaluate trends and time remaining?
29. What conditions prevent image cleanup from freeing as much space as expected?
30. What evidence proves cleanup was both effective and preserved recovery capability?

## 15. Operational Checklist: Monitoring and Managing Disk Usage Within Scope

### 15.1. Before Reading Metrics

- [ ] Confirm Docker context, daemon name/identity, and Engine version.
- [ ] Know Docker Root Dir, the filesystem holding Engine data, and host/rootless/Desktop/remote variant.
- [ ] Record UTC timestamp and target environment (dev/staging/prod).
- [ ] Ensure you are not comparing numbers across two different daemons.
- [ ] Understand `docker system df` is only a **point-in-time snapshot**, not a monitoring time series.
- [ ] Have baseline/trends and free space/inode usage from host monitoring on the right machine.

### 15.2. When Analyzing `docker system df`

- [ ] Read all of Images, Containers, Local Volumes, and Build Cache.
- [ ] Never confuse `TOTAL` object count with disk size.
- [ ] Distinguish `ACTIVE` by reference relationships from application activity.
- [ ] Read `SIZE` and `RECLAIMABLE` per `TYPE`; never treat reclaimable as approved deletion.
- [ ] Use `docker system df -v` when object-level detail is needed.
- [ ] Distinguish shared/unique image layers, multiple tags, and dangling refs.
- [ ] Check stopped containers, writable layers, and uncollected logs/evidence.
- [ ] Verify volume name/links/owner/backups/retention—especially volumes with `LINKS=0`.
- [ ] Check BuildKit/Buildx builder identity, cache driver, and GC policy.
- [ ] Check logging driver/rotation and bind mounts/external storage when OS disk differs from Docker df.

### 15.3. Before Reclaiming Any Resource

- [ ] Confirm the exact Docker daemon/project/object IDs.
- [ ] Investigate why usage grew rather than reacting to a single percentage.
- [ ] Identify owner, purpose, and business value of the image/container/volume/cache.
- [ ] Confirm no critical running/stopped or uninventoried dependencies remain.
- [ ] Confirm rollback images have registry digests and verified re-pull capability.
- [ ] Confirm volume data is owner-approved with validated backups and restore/retention.
- [ ] Ensure build cache cleanup will not disrupt active CI jobs or unauthorized shared builders.
- [ ] Archive logs and metadata needed for incident investigation.
- [ ] Choose the narrowest deletion scope; avoid reflexive wide prune commands.
- [ ] Do not use `--force` to skip approval without review.
- [ ] Have a maintenance/rollback plan and change audit log.

### 15.4. After a Change or Cleanup

- [ ] Re-measure `docker system df`/`-v` on the same daemon.
- [ ] Re-measure available filesystem space/inodes and ongoing growth rate on the right host/VM.
- [ ] Avoid double-counting shared layers or equating logical sizes with physical bytes.
- [ ] Reconcile remaining containers/images/volumes/builders against inventory.
- [ ] Verify applications stay healthy, smoke tests pass, and SLOs/error rates are normal.
- [ ] Confirm database/user data and rollback artifacts remain intact per policy.
- [ ] Confirm pipeline cache hits/build times did not degrade unexpectedly.
- [ ] Confirm log pipelines/retention and security evidence remain intact.
- [ ] Update dashboards, thresholds/GC policies, and root-cause documentation.
- [ ] Save change record with timestamps, object IDs, before/after figures, and approver.

### 15.5. Investigation Decision Table

| First signal | Next step | What NOT to do right away |
| --- | --- | --- |
| Images `SIZE` grows | `docker system df -v`, image/container refs, rollback inventory | Delete all `<none>`/unused images |
| Containers `SIZE` grows | `docker container inspect --size`, app writes/logs | Delete containers holding evidence |
| Local Volumes `SIZE` grows | `docker volume inspect`, owner/data retention | `docker volume prune` |
| Build Cache `SIZE` grows | `docker buildx ls`/`du`, GC config, CI cadence | Prune shared builder during active builds |
| Free disk drops yet Docker df is low | Host filesystem/logs/binds/inodes/VM metrics | Guess and delete images/volumes |
| Docker Desktop VM file does not shrink | Desktop VM disk accounting & supported management | Manually delete VM disk image |
| Few bytes freed after cleanup | Shared layers, open files, FS metadata, and re-growth | Reflexively repeat broader prune |
| Alert clears after cleanup | App smoke tests + data/rollback verification | Declare complete from one `SIZE` table |

**Remember:** `docker system df` helps you **view disk consumption by Docker Engine resource group**, and `docker system df -v` drills down to individual objects. However, `SIZE` and `RECLAIMABLE` never replace data ownership, backup policies, or rollback readiness. Confirm the **right Docker daemon**, distinguish **image layers – container writable layers – local volumes – BuildKit cache – logs/bind mounts**, cross-check against **host filesystem capacity and inodes**, and reclaim only approved resources. **Measuring accurately and keeping data safe matter far more than a quick disk-cleanup command.**
