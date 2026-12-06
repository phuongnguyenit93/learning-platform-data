# Creating, Listing, and Inspecting Volumes with `docker volume`

## 1. Why Does Docker Need Volumes?

A container has a **writable filesystem layer** (*writable layer*) for changes produced during execution. If you remove the container, data stored only in this writable layer is normally removed with it. That does not work for databases, user-uploaded files, processed data that must be recoverable, or content that must be reused when upgrading application versions.

A **Docker volume** is a storage mechanism managed by Docker Engine that attaches a data region into a container's filesystem. With a **named volume**, data can continue to exist when the container using it is stopped, removed, and recreated, provided the volume is not deleted and the storage backend still holds the data.

Three foundational commands covered in this lesson:

- `docker volume create`: creates a volume with the required name, driver, and metadata/options.
- `docker volume ls`: lists and filters volumes managed by the current Docker Engine.
- `docker volume inspect`: views the configuration and metadata of one or more volumes, especially `Name`, `Driver`, `Mountpoint`, `Scope`, `Labels`, and `Options`.

```mermaid
flowchart LR
    E["Docker Engine"] --> V["Named volume: lab-notes-data"]
    A["Container A: /data"] -->|"Read/write"| V
    A -->|"docker rm"| R["Container A removed"]
    V -->|"Data still persists"| B["Container B: /data"]
    E -.->|"docker volume create / ls / inspect"| V
```

**Key point:** the lifecycle of a *named volume* is independent of the lifecycle of the container using it. However, a volume is still data that can be lost due to accidental deletion, disk failure, application bugs, or host failure. **A volume is not automatically a backup.**

## 2. Distinguishing Volumes, Bind Mounts, and Container Writable Layers

Before creating a volume, choose the right place to store the data.

| Storage type | Who manages the data location? | Lifecycle | When to use |
|---|---|---|---|
| **Container writable layer** | Docker runtime | Tied to the container; usually lost when the container is removed | Temporary files, changes that do not need to be kept |
| **Named volume** | Docker Engine and volume driver | Decoupled from container lifecycle | Application data, stateful services, content that must survive recreate |
| **Anonymous volume** | Docker Engine; auto-generated name | Can remain after container removal, but hard to manage and can be deleted by cleanup flags | Cases where the app needs a temporary mount or an image declares `VOLUME` |
| **Bind mount** | Specific path on the Docker daemon host | Follows the host file/directory | Source code in development, host-managed configs, integration with paths outside Docker |
| **tmpfs mount** (Linux) | Temporary memory of the container environment | Not persistent across the container lifecycle | Sensitive/temporary data that does not need to be written to regular disk |

Examples:

```bash
# Named volume: Docker manages where it is stored.
docker run --rm --mount type=volume,source=lab-notes-data,target=/data alpine:3.20 ls /data

# Bind mount: only use when the host path is appropriate and verified.
docker run --rm --mount type=bind,source=/srv/app-data,target=/data alpine:3.20 ls /data
```

Both commands can make `/data` appear inside the container, yet the **data sources** differ. With a bind mount, `/srv/app-data` belongs to the machine running the **Docker daemon** (which could be a remote host or Docker Desktop's Linux VM), not by default a path on the laptop where you type the Docker CLI command.

> Commands referencing `lab-notes-data` in this lesson assume the volume is created in the practice section. Do not use volume/directory names that collide with your organization's real data.

## 3. `docker volume create` Syntax

```text
docker volume create [OPTIONS] [VOLUME]
```

Create a named volume:

```bash
docker volume create lab-notes-data
```

On success, Docker prints the volume name. By default it uses the `local` driver unless another driver is specified. This command **only creates the volume**; it does not create a container or automatically mount the volume into an application.

Important options:

| Option | Meaning | Example |
|---|---|---|
| `--name` or final argument | Name to manage | `docker volume create --name lab-notes-data` |
| `--driver` or `-d` | Select volume driver | `docker volume create --driver local lab-notes-data` |
| `--label` | Attach key/value metadata for management and filtering | `--label project=learning` |
| `--opt` or `-o` | Driver-specific options | `--opt key=value`, only when you understand the driver |
| `--help` | View syntax supported by the current Docker CLI | `docker volume create --help` |

Example creating a volume with labels in a lab environment:

```bash
docker volume create \
  --driver local \
  --label project=docker-learning \
  --label purpose=practice \
  lab-notes-data
```

**Note on state:** if you already created `lab-notes-data` in the first command, rerunning `docker volume create` with the same name should not be assumed to update labels or driver as desired. Start with a fresh volume or check `docker volume inspect`. The hands-on steps below assume you choose **one of the two creation commands** and keep the volume name consistent.

### 3.1. Named Volumes and Anonymous Volumes

Two examples creating different reference types:

```bash
# Named volume specified by you and easy to identify.
docker volume create lab-notes-data

# Example creating an anonymous volume when running a container:
docker run --rm --mount type=volume,target=/data alpine:3.20 \
  sh -c 'echo "temporary" > /data/example.txt'
```

The second command omits `source`; Docker creates a volume with a random name. With `docker run --rm`, anonymous volumes attached to the container are normally cleaned up as well when the container exits. A named volume like `lab-notes-data` **is not deleted** just because the container using it has `--rm`.

For storage that needs long-term management, give the volume a clear name; avoid relying on auto-generated names or assuming anonymous volumes will always be preserved.

## 4. `docker volume ls`: Listing and Finding Volumes

Command:

```bash
docker volume ls
```

Illustrative sample output (not actual output from your running machine):

```text
DRIVER    VOLUME NAME
local     lab-notes-data
local     app-cache
local     6e7a...id...
```

`DRIVER` indicates the storage backend component Docker uses; `VOLUME NAME` is the management name. A long random string often suggests an anonymous volume, though **you should not conclude volume type or lifecycle solely from name length**.

### 4.1. Filtering by Driver and Label

```bash
docker volume ls --filter driver=local
docker volume ls --filter label=project=docker-learning
docker volume ls --filter label=purpose=practice
```

Filtering by label is useful when a machine runs multiple projects, CI jobs, or test environments. Labels provided at volume creation help operators tell which data belongs to which system. However, labels are creator-declared metadata—**not access control or a security policy**.

### 4.2. Finding Volumes Not Referenced by Containers

```bash
docker volume ls --filter dangling=true
docker volume ls --filter dangling=false
```

`dangling=true` finds volumes Docker considers **not referenced by any container** at check time. A "dangling" volume **does not mean worthless data**: it may contain data needed for recovery, a manual backup, or a volume prepared for future use. Do not run bulk deletions based solely on this filter.

### 4.3. Printing Compact Lists

```bash
docker volume ls --format '{{.Name}}'
docker volume ls --format 'Volume={{.Name}} Driver={{.Driver}}'
docker volume ls --quiet
```

`--quiet` or `-q` prints only volume names for use in shells/scripts. Avoid piping `docker volume ls -q` directly into a bulk removal command without a review step, especially on a shared machine.

## 5. `docker volume inspect`: Understanding Volume Metadata

Syntax:

```text
docker volume inspect [OPTIONS] VOLUME [VOLUME...]
```

Example:

```bash
docker volume inspect lab-notes-data
```

**Illustrative** JSON output:

```json
[
  {
    "CreatedAt": "2026-01-01T10:00:00Z",
    "Driver": "local",
    "Labels": {
      "project": "docker-learning",
      "purpose": "practice"
    },
    "Mountpoint": "/var/lib/docker/volumes/lab-notes-data/_data",
    "Name": "lab-notes-data",
    "Options": null,
    "Scope": "local"
  }
]
```

Actual timestamps, mount locations, and displayed structures may vary by Docker Engine, driver, OS, and daemon configuration. Do not use the example above to infer the data path on your machine.

| Field | Explanation | Practical note |
|---|---|---|
| `Name` | Volume name in Docker Engine | Value used in `--mount source=...` |
| `Driver` | Volume driver managing the volume | `local` is common; other drivers may use different backends/plugins |
| `Mountpoint` | Mount path/location reported by the daemon | May reside inside a VM or remote host; **do not edit directly** |
| `CreatedAt` | Volume creation time per Docker metadata | Does not tell how recent the files inside are |
| `Labels` | Management metadata of the volume | May be `null` or an empty object |
| `Options` | Options passed to the driver | Different drivers support different option sets |
| `Scope` | Scope declared by the driver, e.g., `local` | Not a guarantee that data is replicated to other hosts |

### 5.1. Extracting Only the Fields You Need

```bash
docker volume inspect lab-notes-data \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'

docker volume inspect lab-notes-data \
  --format 'Labels={{json .Labels}} Options={{json .Options}}'
```

`--format` uses Go templates. This is useful for reporting and automation without parsing full JSON with grep. When parsing programmatically, prefer structured fields/formats and guard against missing fields rather than relying on visual display formats.

### 5.2. Mountpoint Does Not Mean a Path You Should Edit Directly

On rootful Linux Docker Engine with the default `local` driver, `Mountpoint` typically looks like a path under Docker's internal data area. However:

- Docker Desktop may place data inside a Linux VM without exposing an equivalent path on the Windows/macOS host.
- Rootless Docker, remote daemons, or custom data-root configurations can have different paths.
- Volume driver plugins may use remote backends and different mount/management mechanisms.

**Do not use root privileges to manually edit files inside Docker's internal storage directory** just because you saw `Mountpoint`. To interact with files, prefer a controlled helper container mounting the volume. Direct edits can cause permission mismatches, data corruption, or conflicts with running writers.

## 6. Practice: Creating, Using, Listing, Inspecting, and Proving Data Persistence

This practice uses only the `alpine:3.20` image and requires no Dockerfile. Docker Engine must be running; the image will be pulled if not present locally. Commands use POSIX shell syntax (Linux/macOS); on PowerShell you can place Docker commands on one line and adjust quoting.

### 6.1. Step 1 — Create a Labeled Named Volume

Pick `lab-notes-data` **strictly for this lab**, avoiding collisions with real volumes:

```bash
docker volume create \
  --label project=docker-learning \
  --label purpose=practice \
  lab-notes-data
```

Check:

```bash
docker volume ls --filter label=project=docker-learning
docker volume inspect lab-notes-data
```

Expect the volume named `lab-notes-data` with driver `local`. At this point the volume exists in Docker Engine, **but does not yet contain application data files**.

### 6.2. Step 2 — Attach the Volume to a Container Writing a File

```bash
docker run --name lab-notes-writer \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 \
  sh -c 'printf "Ghi lan dau\n" > /data/notes.txt; cat /data/notes.txt'
```

Breakdown:

1. `--mount type=volume` specifies the mount type as a Docker volume.
2. `source=lab-notes-data` is the name of the created volume.
3. `target=/data` is the mount path **inside the container**.
4. The shell command writes `/data/notes.txt` to the volume rather than only to the container's writable layer.
5. The container stops after the shell exits, yet is not auto-removed because `--rm` is **not** used.

Check stdout if desired:

```bash
docker logs lab-notes-writer
docker ps -a --filter name=lab-notes-writer
```

Expected output includes `Ghi lan dau`, and the container is in exited state.

### 6.3. Step 3 — Cross-Check Container Mounts Against the Volume

`docker volume inspect` describes the volume; `docker container inspect` shows **which container mounts the volume and where**:

```bash
docker volume inspect lab-notes-data \
  --format 'Volume={{.Name}} Driver={{.Driver}}'

docker inspect lab-notes-writer \
  --format '{{json .Mounts}}'
```

In the container's `.Mounts`, look for fields like:

```json
{
  "Type": "volume",
  "Name": "lab-notes-data",
  "Source": "MOUNTPOINT_MANAGED_BY_DOCKER",
  "Destination": "/data",
  "Driver": "local",
  "RW": true
}
```

This is a **sample element** of the `Mounts` array, not the entire output. `Source` is the path/backend reported by the daemon; `Destination` is where the app sees the data inside the container. `RW=true` means the mount allows read/write at the mount level, though actual operations still depend on Unix permissions, SELinux/AppArmor, and other controls.

### 6.4. Step 4 — Remove the Container, Keep the Volume

```bash
docker rm lab-notes-writer
docker volume ls --filter name=lab-notes-data
docker volume inspect lab-notes-data --format '{{.Name}}'
```

Here `docker rm` deletes the **stopped container**, not the named volume. This proves they have independent lifecycles. If a container is running, stop it properly before removing it; never use `docker rm -f` on apps with real data just to run an experiment.

### 6.5. Step 5 — A New Container Reads the Old Data

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data,readonly \
  alpine:3.20 \
  cat /data/notes.txt
```

Expected output:

```text
Ghi lan dau
```

The new container reads the file because the volume still exists after the old container was deleted. `readonly` prevents accidental modifications during verification. The helper container uses `--rm` and auto-removes on exit; the named volume stays intact.

Try appending another line from a different container:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 \
  sh -c 'printf "Ghi lan hai\n" >> /data/notes.txt; cat /data/notes.txt'
```

The contents should now have two lines. These are **two separate container creations**, not two image builds; all operations used the same named volume.

### 6.6. Step 6 — Clean Up Only the Test Data

Once you are sure you no longer need `notes.txt`:

```bash
docker volume inspect lab-notes-data
docker volume rm lab-notes-data
```

`docker volume rm` deletes **the volume and driver-managed data**; this is an irreversible data-deletion action. Only perform it on clearly identified test volumes. If Docker reports the volume is in use, check which containers reference it—**including stopped containers**—instead of forcing deletion.

If you want to keep the lab results to continue studying, **do not run `docker volume rm`** and only read metadata via `inspect`.

## 7. `--mount` and `-v`: Two Ways to Attach a Volume to a Container

Docker supports two common syntaxes:

```bash
# Explicit form, easier to read and less likely to confuse with bind mounts.
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  alpine:3.20 ls -la /data

# Short form.
docker run --rm \
  -v lab-notes-data:/data \
  alpine:3.20 ls -la /data
```

With the name `lab-notes-data`, both examples attach the same named volume at `/data`. With `-v`, the part before `:` is the source and the part after is the path inside the container; if the source is an **absolute host path**, it instead creates a bind mount. `--mount type=volume` expresses intent more clearly for guides and automation.

### 7.1. Read-Only Access

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data,readonly \
  alpine:3.20 cat /data/notes.txt
```

This command assumes the volume already exists and holds the lab file. Short form: `-v lab-notes-data:/data:ro`. A **read-only mount** blocks writes through that container's mount, but does not prevent another container with a writable mount, or actions on the volume backend, from writing. It does not turn the volume into immutable storage.

### 7.2. Avoiding Source Path Confusion

```bash
# This is a VOLUME named mydata.
docker run --rm -v mydata:/data alpine:3.20 ls /data

# This is typically a BIND MOUNT of an absolute path on a Linux host.
docker run --rm -v /srv/mydata:/data alpine:3.20 ls /data
```

With Windows/macOS Docker Desktop or a remote daemon, host path syntax and sharing mechanisms may differ. Do not guess the volume from a `-v` string without checking `docker inspect CONTAINER --format '{{json .Mounts}}'`.

## 8. What Happens When Mounting a Volume Over a Directory That Already Has Data in the Image?

This is an important behavior when operating databases and applications that ship with default data.

Suppose an image contains `/app/default.txt`. When mounting **an empty volume** at `/app`, Docker normally **copies existing contents from the target directory in the image into the volume** before the application starts (Docker volume populate/copy-up behavior), unless configured not to copy.

```mermaid
flowchart TD
    I["Image: /app/default.txt"] --> M["Mount empty volume onto /app"]
    V["Empty volume"] --> M
    M --> C["Docker copies existing content into volume"]
    C --> R["Container sees /app/default.txt on the volume"]
    N["Volume already has data"] --> H["Mount onto /app"]
    H --> O["Image content at /app is obscured by the volume"]
```

Notes:

- If the volume **already has data**, the image content at the mount path is obscured while the container runs; do not expect a new image to automatically update all files inside the volume.
- If you use a **bind mount**, image data at the mount target is also obscured, yet there is no automatic copying of image contents into the host path like an empty named volume.
- With `--mount type=volume,...,volume-nocopy`, Docker skips copying image contents into an empty volume.

Syntax example:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/app,volume-nocopy \
  alpine:3.20 ls -la /app
```

Behavior depends on the actual state of the volume and target path contents; the example above illustrates the option rather than proving copy-up on Alpine, since `/app` does not necessarily have default data.

**Common mistake:** upgrading to a new application image while still mounting a volume holding an old configuration file at the same path; the app keeps reading the old version even though the Dockerfile changed. Design migrations/versioning for persistent data rather than expecting the mount to replace everything automatically.

## 9. Volume Drivers, Scope, and Host Boundaries

The default `local` driver manages data through Docker Engine on the host. A named volume created on Engine A **does not automatically appear on Engine B** just by having the same name. A different Docker context may connect to a different host where `docker volume ls` returns a separate list.

```bash
docker context show
docker info --format 'Name={{.Name}} DockerRootDir={{.DockerRootDir}}'
docker volume inspect lab-notes-data \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

Checking `DockerRootDir` helps identify which storage region Engine uses, though it should not be treated as a universal backup path for all volumes. Docker Desktop, rootless mode, or plugins may use different storage mechanisms.

Docker also supports **volume plugins/drivers** with off-host backends such as network storage or organization-managed storage services. When using these drivers:

- `--driver` and `--opt` options have meanings **defined by the specific driver's documentation and version**, not a universal parameter set.
- Data access permissions, cross-host sharing, snapshots, consistency, and availability depend on the backend—not guaranteed automatically by Docker.
- Do not infer that a volume with `Scope=global` allows every application to access it concurrently without risk. You must understand the semantics of the application, filesystem, and driver.

**Persistent data does not mean safe shared data:** two containers mounting the same volume in write mode can modify the same file simultaneously and cause race conditions or corruption. Databases require proper coordination/data access management; never attach the same data directory to multiple concurrent writer instances if the software does not support it.

## 10. Using Named Volumes in Docker Compose

Compose lets you declare project-level named volumes:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do date -u >> /data/heartbeat.log; sleep 30; done"]
    volumes:
      - app_data:/data

volumes:
  app_data:
    labels:
      purpose: "practice"
```

When running:

```bash
docker compose up -d
docker compose ps
docker volume ls
```

Compose usually prefixes the actual volume name with the **project name** (for example, `myproject_app_data`), unless you configure an explicit name. Therefore, when running `docker volume inspect`, use the actual name Compose created rather than assuming `app_data`.

Important points:

- Normal `docker compose down` stops/removes Compose-managed containers and networks while **keeping declared named volumes** so data persists on the next `up`.
- `docker compose down --volumes` or `-v` can remove declared named volumes along with related anonymous volumes; **do not run without backups and verified scope**.
- A volume declared with `external: true` is managed outside the Compose project; it normally must already exist, and Compose does not delete it like ordinary project volumes.
- Never run `docker compose down` in a user-facing production environment solely to verify theory.

Example when using an operations-managed volume with a fixed name:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "cat /data/notes.txt"]
    volumes:
      - existing_data:/data:ro

volumes:
  existing_data:
    external: true
    name: lab-notes-data
```

In this second example, `lab-notes-data` must already be created on Docker Engine and contain `notes.txt` if the app intends to read it. Compose does not treat `existing_data` as a host path.

## 11. Safe Cleanup With `docker volume rm` and `docker volume prune`

Distinguish three management operations:

| Command | Target | Risk |
|---|---|---|
| `docker volume ls` | List only | Does not delete data |
| `docker volume rm NAME` | Remove a **specific** volume | Data in that volume can be lost |
| `docker volume prune` | Remove volumes Docker considers unused, based on filters/version policy | Can delete significant data no longer referenced by containers |

For `docker volume prune`, default scope and handling of named/anonymous volumes can vary across Docker versions. **Always read `docker volume prune --help` on the current Engine/CLI**, inspect the list of affected volumes, and review confirmation prompts before running. Never treat `dangling=true` as an automatic "safe to delete" list.

Safe procedure for a known volume:

```bash
docker volume inspect lab-notes-data
docker ps -a --filter volume=lab-notes-data
docker volume ls --filter name=lab-notes-data

# Execute ONLY after confirming this is an unneeded lab volume.
docker volume rm lab-notes-data
```

If a stopped container still exists and references the volume, Docker may refuse `volume rm`; determine why the container still exists and handle its lifecycle properly. Avoid reflexively deleting data just to "free disk space" without checking the owner, backups, and recovery capability.

Commands like `docker system prune`, `docker volume prune`, and `docker compose down --volumes` can affect resources far beyond a single container. **Do not use them as default lab cleanup steps if the environment holds important data.**

## 12. Backup, Restore, and Volume Consistency

Volumes let data survive container replacement, but do not automatically protect against disk loss, human error, or corruption. For stateful services, **scheduled backups and restore testing** are required.

### 12.1. Backing Up Files via a Helper Container

POSIX shell example: create a tar archive of a test volume into a `backup-out` directory on the machine running Docker Engine, mounted as the write target. Only use on an authorized machine where the backup directory already exists and has sufficient disk space.

```bash
mkdir -p backup-out

docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backup-out",target=/backup \
  alpine:3.20 \
  tar -czf /backup/lab-notes-data.tar.gz -C /source .
```

This example uses a Linux/macOS POSIX shell with a local Docker Engine and an appropriately shared path. With PowerShell, a remote Docker context, or Docker Desktop, supplying the bind source path can differ; verify **source is a path accessible to the daemon**. Do not run directly against enterprise data without checking permissions and backup policies.

### 12.2. When Direct `tar` Is Not Enough

If the application is actively writing data, a tar archive can read different files at different moments, yielding an **inconsistent snapshot**. For databases, use database-supported approaches such as logical backups, coordinated snapshots, flush/quiesce, or storage-backend replication/snapshots.

Do not stop or delete production database containers without a maintenance and recovery plan. Backups need restore testing, retention, encryption, and proper access control. `docker volume inspect` only reports metadata; **it does not tell whether a backup exists or is restorable**.

## 13. Operations: Permissions, Resources, and Security

### 13.1. UID/GID and File Permissions

Containers see data through filesystem mounts. With the `local` driver on Linux, files carry UID/GID and mode at the filesystem layer. If a container runs as an unprivileged user without sufficient permissions, `Permission denied` can occur even when the volume is created and mounted correctly.

Example:

```bash
docker run --rm \
  --mount type=volume,source=lab-notes-data,target=/data \
  --user 10001:10001 \
  alpine:3.20 \
  sh -c 'id; ls -ld /data; ls -la /data'
```

This command only reads metadata. Permissions also depend on user namespaces/rootless mode, security policies, drivers, and specific file modes. If ownership changes are needed, perform them in a controlled manner after confirming the application's UID/GID and taking a backup; **do not run `chmod -R 777` as a default fix**.

### 13.2. Read-Only, Isolation, and Secrets

- Use `readonly` when a container only needs to read data, remembering that this is a **mount-level permission**, not immutable storage.
- Do not mount a volume containing sensitive data into untrusted containers; access to the Docker daemon is generally highly sensitive.
- Do not treat volumes as a secret manager. Clearly define encryption, access control, lifecycle, and rotation procedures for secrets.
- For volumes containing personal or business data, consider encryption at the application/storage tier, encrypted backups, auditing, and data deletion policies.

### 13.3. Capacity and Rapidly Growing Data

`docker volume ls` does not necessarily display each volume's size. You can use:

```bash
docker system df -v
docker volume inspect lab-notes-data
```

Results depend on the driver and Docker version. For volumes backed by remote backends/plugins, capacity and quotas may be managed by the storage service rather than fully summarized by Docker Engine. Set up monitoring, disk-full alerts, and retention policies for critical workloads; do not rely on `volume prune` to control application data.

## 14. Common Errors and How to Inspect Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| `docker volume inspect NAME` reports not found | Wrong name, not created, different Docker context/Engine, or Compose added a prefix | `docker context show`, `docker volume ls`, check actual name |
| `docker volume create` succeeded, yet app still loses data | App writes **outside the mount path** or uses a different volume | Check `docker inspect CONTAINER --format '{{json .Mounts}}'` and actual write path |
| Data remains after `docker rm` | It is a named volume kept separately | Expected behavior; remove volume only intentionally |
| `docker volume rm NAME` reports volume in use | A container, even stopped, still references the volume | `docker ps -a --filter volume=NAME`; handle container properly |
| `Permission denied` on write | UID/GID, mode, security policy, or driver denies it | Check user, permissions, mount `RW`, SELinux/AppArmor, and driver |
| New volume is empty or missing image files | Attached to a different path; used `volume-nocopy`; volume already had data | Check target/source and copy-up status |
| Modified image file, yet container still sees old file | Volume obscures content inside the image | Check `.Mounts`; design data migration/sync |
| Saw `Mountpoint`, but cannot find it on Windows/macOS | Docker Desktop uses a Linux VM or remote daemon | Access via helper container/driver, do not guess host path |
| Two hosts share same volume name, but data differs | `local` driver manages volumes per Engine | Need true shared storage and designed sync/replication |
| Volume filtered `dangling=true` is still critical | No container references it at check time | Identify owner, backup/retention, never auto-delete |
| New container fails writes or corrupts shared volume | Multiple writers without coordination | Use proper locking/storage or proper stateful service design |
| `docker compose down --volumes` caused data loss | Removed project's named volumes | Restore from backup if available; review lifecycle before acting |
| Volume driver/plugin unavailable | Plugin not installed, wrong options, network/backend error | Check driver, permissions, and external storage infrastructure |
| `docker system df -v` does not reflect remote storage | Backend is not measured directly by Docker Engine | Use driver/storage provider metrics |

### 14.1. Minimal Diagnostic Command Set

```bash
# 1. Confirm the right daemon and volume list.
docker context show
docker volume ls

# 2. Read volume metadata without modifying data.
docker volume inspect lab-notes-data

# 3. Find containers referencing the volume.
docker ps -a --filter volume=lab-notes-data

# 4. For a known container, inspect source/destination/mode.
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'

# 5. Observe storage overview.
docker system df -v
```

`docker inspect CONTAINER_NAME` requires replacing the placeholder with the actual container name/ID. `docker volume inspect` **does not automatically list every container using the volume**; combine it with `docker ps -a --filter volume=...` or container metadata. Distinguish between *volume does not exist*, *container mounted the wrong path*, and *application lacks write permissions*.

## 15. Self-Check Questions

1. Why can a file written in a container's writable layer disappear when removing the container, whereas a file on a named volume persists?
2. Does `docker volume create lab-notes-data` automatically create a container or mount the volume into a running application?
3. What specific needs do `docker volume create`, `docker volume ls`, and `docker volume inspect` each address?
4. How do `Driver`, `Mountpoint`, and `Scope` differ in inspect output? Why might `Mountpoint` not be a path directly accessible on your laptop?
5. Does `docker volume ls --filter dangling=true` prove every volume in the list is safe to delete?
6. Why did `docker rm lab-notes-writer` not destroy the data in `lab-notes-data` during the practice?
7. How do `docker run -v mydata:/data` and `docker run -v /srv/mydata:/data` differ in storage source?
8. If you mount an empty volume onto a directory that already has files in the image, how does Docker normally handle that data? What does `volume-nocopy` change?
9. Why does updating an image not automatically update data at a path obscured by a mounted volume?
10. In Compose, how do `docker compose down` and `docker compose down --volumes` differ for project named volumes?
11. When a container gets `Permission denied` writing to a volume, which permission/configuration layers should you inspect first?
12. Why can two containers writing concurrently to one named volume corrupt data even when `docker volume inspect` shows valid driver/metadata?
13. Does a named volume replace scheduled backups and database restore testing?
14. What information must you verify before running `docker volume rm` or `docker volume prune` on a shared machine?

### Reference Answers

- **Questions 1–3:** Named volumes have a separate lifecycle; `create` creates the resource, `ls` lists them, `inspect` reads metadata; a volume is only used once mounted by a container.
- **Questions 4–5:** Driver is the backend; Mountpoint is the daemon-reported location; Scope is the driver's scope. Dangling does not mean safe to delete.
- **Questions 6–7:** Removing a container does not remove a named volume; `mydata` is a volume name, whereas `/srv/mydata` is a bind mount host path.
- **Questions 8–9:** An empty volume is normally populated from the image target unless copy is disabled; a populated volume obscures newer files in the image.
- **Questions 10–11:** `down` keeps named volumes by default; `down --volumes` can delete them. Permissions depend on UID/GID, filesystem, mount mode, and security policies.
- **Questions 12–14:** Sharing a mount does not automatically guarantee consistency; volumes are not backups. Before deleting, verify owner, references, data retention needs, and a recovery plan.

**Conclusion:** `docker volume create`, `docker volume ls`, and `docker volume inspect` are the three foundational tools for managing persistent data in Docker. Combining them with `docker run --mount`, `docker inspect CONTAINER`, and controlled backup/cleanup procedures lets operators recreate containers without losing application data, while avoiding dangerous confusion between container lifecycles, volumes, and storage backends.
