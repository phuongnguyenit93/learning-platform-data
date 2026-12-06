# Reusing Volumes When Creating New Containers

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why **removing and recreating a container** does not necessarily lose data, provided the data is stored on a **persistent volume** and that volume still exists.
- Distinguish **container writable layer**, **named volume**, **anonymous volume**, **bind mount**, and **tmpfs**; choose the mechanism suited to the data lifecycle.
- Create, attach, and reuse **the same named volume** using `docker volume create`, `docker run --mount`, `docker volume inspect`, and `docker rm`.
- Verify data persists after **the first container is completely removed**, while a second container reads the old file and appends additional data.
- Use named volumes with **Docker Compose** across service recreations; understand the difference between Compose-managed volumes and `external: true`.
- Avoid common causes of perceived "data loss" such as **changing the volume name**, wrong Docker context, using anonymous volumes, writing outside the mount path, or running `down --volumes`.
- Build safe procedures for backups, permission checks, migrations, and volume deletion for valuable data.

## 1. Scenario: Replacing the Application Container While Preserving Data

Suppose a web service stores user files or a database writes data into `/data`. You edit the Dockerfile, build a new image, and replace the old container. If the data resided only in the **container's writable layer**, deleting the container causes any data not on a persistent mount to disappear.

The standard solution is to **decouple data from the container lifecycle** using a Docker volume. The new container can still attach **the exact old volume** at the path the application expects.

~~~mermaid
flowchart TD
    I1["Image version 1"] --> C1["Container A<br/>writes /data/message.txt"]
    C1 -->|"mount /data"| V[("Named volume<br/>reuse006-data")]
    C1 -. "docker rm: remove container" .-> X["Container A gone"]
    I2["Image version 2"] --> C2["Container B<br/>reads /data/message.txt"]
    V -->|"reattach same volume name"| C2
~~~

In the diagram, **container A can be deleted yet the volume remains**. Container B is created with a fresh writable layer, while the data at `/data` comes from the old volume.

This forms the basis for many real-world Docker workflows: swapping images during deployment, fixing bugs and restarting services, running backup/restore tools, transitioning between application versions on **the same Docker Engine**, and organizing data via Docker Compose.

**Do not misunderstand:** "Persistent volume" does not mean "backed up," "impossible to lose," "automatically portable to another machine," or "replicated for HA." A Docker volume merely decouples data management from the container; actual durability depends on the driver, host, storage, and operations.

## 2. Distinguishing the Container Writable Layer and Volumes

When running a Linux container, Docker combines read-only image layers with writable state serving the container. For data that must outlive the container, the writable layer is normally **not the right place to store it**.

| Mechanism | Where does data live? | When container is removed | When suitable |
| --- | --- | --- | --- |
| **Container writable layer** | Container's private filesystem region managed by storage driver. | Lost when the container is deleted. | Temporary data scoped to container lifecycle. |
| **Named volume** | Data store managed by Docker volume driver, with a stable name within Engine scope. | Usually **preserved**, unless a volume deletion occurs. | Databases, uploads, state needed across recreates. |
| **Anonymous volume** | Docker-managed volume with a random, hard-to-remember name. | May remain after normal `docker rm`; `docker run --rm` and `docker rm -v` can delete related anonymous volumes. | Temporary/explicitly managed cases; not the first choice for data needing easy reattachment. |
| **Bind mount** | Specific path on the Docker daemon host. | Host data remains unless deleted separately. | Data needing direct host access, source code during development. |
| **tmpfs** | Kernel-provided memory for temporary mounts. | Not for long-term data retention. | Temporary secrets/data that need not be persisted to disk. |

Example of data stored only in the writable layer:

~~~bash
docker run --name state-without-volume alpine:3.21 \
  sh -c 'mkdir -p /data && echo hello > /data/message.txt'

docker rm state-without-volume
~~~

After removing this container, creating a new container from `alpine:3.21` will not automatically read `/data/message.txt`. That file existed only in the deleted container's writable layer.

With a **named volume**, two different containers can mount the same source:

~~~text
container A: --mount type=volume,source=reuse006-data,target=/data
container B: --mount type=volume,source=reuse006-data,target=/data
~~~

**The invariant part of this example is `source=reuse006-data`.** Container names, image tags, and many runtime parameters can change; to read the same data again, you must mount the exact **volume holding the data to keep**.

## 3. Named Volumes Have a Lifecycle Independent of Containers

Docker volumes are resources managed by dedicated commands:

~~~bash
docker volume create reuse006-data
docker volume ls
docker volume inspect reuse006-data
~~~

Typical information returned by inspect:

~~~json
[
  {
    "CreatedAt": "2026-01-01T00:00:00Z",
    "Driver": "local",
    "Labels": {},
    "Mountpoint": "/var/lib/docker/volumes/reuse006-data/_data",
    "Name": "reuse006-data",
    "Options": {},
    "Scope": "local"
  }
]
~~~

This is **illustrative JSON**, not fixed output. Mountpoint, timestamp, driver, and many fields vary by Docker Engine/volume driver. On Docker Desktop, the daemon usually runs inside a Linux VM; `Mountpoint` is not necessarily a path directly openable on Windows/macOS.

Commands to remember:

| Command | Purpose | What to watch out for |
| --- | --- | --- |
| `docker volume create NAME` | Creates a named volume if it does not exist. | If it already exists, **do not assume it is empty**. |
| `docker volume ls` | Lists volumes on the current Docker Engine. | Only shows volumes on the daemon selected by the active context. |
| `docker volume inspect NAME` | Shows driver, mountpoint, labels, options. | Does not show all files inside or whether contents are valid. |
| `docker volume rm NAME` | Deletes a volume when no longer used by any container. | **Destroys data in the volume** if there is no backup. |
| `docker volume prune` | Cleans up unused volumes per CLI criteria/options. | Broad scope; avoid using it just to delete one lab volume. |

Volumes using the **`local` driver** reside within one Docker Engine's scope and are not automatically synced to other daemons. Some volume plugins or external storage configurations support shared/remote access, but consistency, availability, and permissions must be verified before use.

### Docker Context Is Part of Data Identity

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OSType={{.OSType}}'
docker volume ls
~~~

Two independent Docker Engines can **both have a volume named `reuse006-data` containing completely different data**. Having the same name does not make that volume a shared network repository.

For this lab, use only **a local/lab Docker Engine**. Never run volume create, remove, or prune commands against production or an unverified remote context.

## 4. Two Ways to Declare a Volume When Creating a Container

Docker supports the full `--mount` syntax and the short `-v`/`--volume` syntax.

~~~bash
# Explicit form: volume reuse006-data appears inside the container at /data
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 ls -la /data
~~~

~~~bash
# Equivalent short form for a named volume
docker run --rm -v reuse006-data:/data alpine:3.21 ls -la /data
~~~

| Component | How to understand |
| --- | --- |
| `type=volume` | Tells Docker to attach a volume, not a bind mount. |
| `source=reuse006-data` | Volume name in Docker Engine. |
| `target=/data` | Directory appearing **inside the container**. |
| `readonly` or `-v NAME:/data:ro` | Attaches the volume read-only for that container. |

`--mount` is generally easier to read and extend with flags. `-v` is concise, yet easily misread when specifying host paths, especially on Windows.

### Without a Source Name, It Is Not an Intentionally Named Volume

~~~bash
# Creates an anonymous volume because no source/name is specified
docker run --rm -v /data alpine:3.21 sh -c 'echo demo > /data/temp.txt'
~~~

In this example, `-v /data` does not mount the host's `/data` directory. Docker creates an **anonymous volume** for target `/data`; because `--rm` is used, the associated anonymous volume is typically auto-deleted when the container exits. Do not pick this approach if you want easy reattachment across container creations.

## 5. Main Lab: Remove Container A, Create Container B, and Read the Data Again

This exercise uses `alpine:3.21` and requires no database or project files. It simply writes a text file to demonstrate volume lifecycle.

**Prerequisites:** Docker Engine running Linux containers, Docker CLI permissions to create containers/volumes, registry access if Alpine is not cached, and a **local/lab Docker context**. Multi-line commands use Bash line continuation; on PowerShell, place each `docker ...` command on one line.

### Step 1 — Check Names to Avoid Deleting Existing Resources

~~~bash
docker context show
docker ps -a --filter name=reuse006-
docker volume ls --filter name=reuse006-data
~~~

If containers or volumes with similar names already exist, **verify exact names, owners, and data**. If they do not belong to this lab, change the `reuse006` prefix across **all** commands to a fresh name. Never delete existing resources blindly.

### Step 2 — Create a Fixed Named Volume

~~~bash
docker volume create reuse006-data
docker volume inspect reuse006-data
~~~

The volume may be empty, or already populated if you are intentionally continuing practice with the same volume. When reusing existing resources, never assume `create` clears or resets data.

### Step 3 — Container A Writes a File Into the Volume

~~~bash
docker run --name reuse006-writer \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 \
  sh -c 'printf "written-by-container-A\n" > /data/message.txt && cat /data/message.txt'
~~~

Expected output:

~~~text
written-by-container-A
~~~

Container A runs a brief script and **exits**. Because `--rm` is omitted, the container object stays listed in `docker ps -a`, making it convenient to inspect mounts before deleting it.

Read metadata:

~~~bash
docker ps -a --filter name=reuse006-writer
docker inspect --format '{{json .Mounts}}' reuse006-writer
docker volume inspect reuse006-data
~~~

In `.Mounts`, look for an entry with `Type=volume`, `Name=reuse006-data`, and `Destination=/data`. This is proof that Docker attached the right volume. Simply seeing a file inside a container is **not enough** to know it is stored on a volume without verifying the mount location.

### Step 4 — Remove Container A Without Removing the Volume

~~~bash
docker rm reuse006-writer
docker volume inspect reuse006-data
~~~

After `docker rm`, container A **no longer exists**. Yet inspecting the volume still succeeds because the volume is independent of the container.

Do not run `docker volume rm reuse006-data` at this step: this is the resource holding the file we need to verify.

### Step 5 — Create Container B From a New Container and Read the Old File

~~~bash
docker run --rm --name reuse006-reader \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 \
  sh -c 'cat /data/message.txt && printf "appended-by-container-B\n" >> /data/message.txt'
~~~

Expected output includes:

~~~text
written-by-container-A
~~~

Container B reads the file A wrote, then **appends another line** to the same volume. When the command completes, `--rm` removes container B, yet **named volume `reuse006-data` remains**.

### Step 6 — Create Container C Purely to Verify Data

~~~bash
docker run --rm --name reuse006-verifier \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

Expected output:

~~~text
written-by-container-A
appended-by-container-B
~~~

This time container C receives only a **read-only mount**, preventing accidental edits to the file under verification. This pattern is useful when running auditing, backup, or data-comparison tools.

### Step 7 — Record Conclusions

The experiment proves three distinct points:

1. **Container A was removed**, yet data at `/data` remained because it belonged to `reuse006-data`.
2. **Container B is a brand-new entity**, reusing the volume by exact name `source=reuse006-data` and reading/appending to that data.
3. **Container C is also new**, able to read the same volume with a `readonly` mount, while its lifecycle does not govern the volume's lifecycle.

The point **is not** Alpine or specific container names; the point is **right volume + right mount target + right Docker Engine**.

### Step 8 — Controlled Lab Cleanup

~~~bash
docker ps -a --filter name=reuse006-
docker volume inspect reuse006-data
~~~

Since B and C used `--rm` and A was removed, usually no lab containers remain. **If you want to keep evidence**, leave the volume as is. Only when you are certain this volume **was created solely by this lab, holds no data to keep, and has no referencing containers**, run:

~~~bash
docker volume rm reuse006-data
~~~

Deleting a volume permanently destroys contents if no backup exists. Never run `docker volume prune` or `docker system prune --volumes` to clean up a small exercise.

## 6. Reusing Volumes When Changing Images or Container Configurations

In the lab, all containers used the same image to avoid unrelated variables. In real-world application upgrades, however, you create a container from a **newer image version** while still attaching the old volume.

Illustrative deployment logic:

~~~bash
# Old container version using volume app-state
docker run -d --name app-v1 \
  --mount type=volume,source=app-state,target=/srv/data \
  registry.example.org/team/app:1.0

# When ready to upgrade, stop and remove the old container per procedure
docker stop app-v1
docker rm app-v1

# New container uses image 2.0 while pointing to the EXACT SAME volume name
docker run -d --name app-v2 \
  --mount type=volume,source=app-state,target=/srv/data \
  registry.example.org/team/app:2.0
~~~

**This is an illustrative workflow.** The image/registry above do not exist by default; real deployments need actual applications, credentials, backups, healthchecks, networks, and traffic-shifting procedures. `docker stop` does not guarantee a database flushed cleanly if the application fails to handle signals properly.

### Three Conditions for Properly Reusing Data

| Condition | What to preserve or verify | If wrong |
| --- | --- | --- |
| **Data source** | Same named volume `app-state`. | New container mounts a different volume and may see empty data. |
| **Application path** | Mount target matches where the app actually reads/writes, e.g., `/srv/data`. | Files get written to the writable layer or a different directory. |
| **Data compatibility** | New image understands the old data's structure/schema/file ownership. | App may crash or run migrations that alter data. |

Never upgrade a database image and reuse the same data volume while skipping the **version compatibility matrix, backups, and migration plan**. Keeping bytes on a volume does not guarantee the new application version can read them.

## 7. How Anonymous Volumes Differ From Named Volumes on Recreate

Suppose an image or run command creates an anonymous volume:

~~~bash
docker run --name anon-v1 -v /data alpine:3.21 \
  sh -c 'echo test > /data/info.txt'
~~~

Docker assigns a random volume name. If you run only `docker rm anon-v1` without a volume-removal option, the anonymous volume **may still exist** in the volume store, yet it is hard to identify in order to reattach deliberately.

If you create another container with:

~~~bash
docker run --rm -v /data alpine:3.21 ls -la /data
~~~

Docker normally creates **a different anonymous volume**, so `info.txt` from the previous run is missing. Learners may mistakenly conclude data was deleted, when the old volume still exists unattached.

**Recommended choice:** For data that must survive deploys/recreates, **use a named volume with a managed name**. When deleting or restoring data, know the exact volume ID/name and which backup belongs to the service.

### Container/Volume Removal Flags to Remember

| Command | Impact on container | Impact on volume |
| --- | --- | --- |
| `docker stop C` | Stops main process of C. | Does not delete named volumes. |
| `docker rm C` | Removes stopped container C. | Does not delete named volumes; anonymous volumes may remain. |
| `docker rm -v C` | Removes container and related anonymous volumes per Docker rules. | **Named volumes are NOT deleted just by `-v`**. |
| `docker run --rm ...` | Auto-removes container when command exits. | Related anonymous volumes may be deleted; **named volumes remain**. |
| `docker volume rm NAME` | Does not remove containers. | Deletes **volume NAME** if not in use, deleting managed data. |

Note: Docker may refuse to remove a volume while any container still references it, including stopped containers. Inspect the containers using the volume before cleaning up rather than forcing past warnings.

## 8. Mount Paths Can Obscure Existing Data in the Image

Mounting a volume over a directory **that already contains files in the image** has two key behaviors:

1. If the volume is **empty** and mounted for the first time over an image directory containing files, Docker normally **copies existing data into the volume** per volume mount rules.
2. If the volume **already has data**, contents at the image's mount target are **obscured** by the volume contents when the container runs.

Therefore, upgrading an image with new default files inside `/app/data` does not ensure those files appear if an old volume is already mounted at `/app/data`.

~~~mermaid
flowchart TD
    A["Image v2 contains /app/data/default.json"] --> B{"Volume mounted at /app/data"}
    C["Empty volume on first mount"] --> D["Default data may be copied up"]
    E["Old volume already has data"] --> F["Volume data obscures image content at mount target"]
    B --> C
    B --> E
~~~

### Why This Easily Causes Configuration Bugs

For example, a new image adds `/app/data/schema.json`, while the operator mounts the old volume at `/app/data`. If the old volume lacks `schema.json`, the program may report a missing file even though inspecting the image shows it was packaged.

**Good design direction:** Separate immutable image files (e.g., `/app/config-defaults`) from writable runtime data (e.g., `/var/lib/app`). If seeding is required, use an explicit initialization/migration step instead of relying implicitly on first-mount copy-up.

### Blocking Copy-Up When Truly Needed

Docker supports `volume-nocopy` with `--mount`:

~~~bash
docker run --rm \
  --mount type=volume,source=existing-data,target=/data,volume-nocopy \
  alpine:3.21 ls -la /data
~~~

`existing-data` is a placeholder; with `--mount type=volume`, Docker can create a new volume if it does not yet exist. Only use `volume-nocopy` when you understand default data will **not be copied from the image into an empty volume**. This flag does not erase existing volume contents.

## 9. Docker Compose: Preserving Volumes Across Service Recreations

Compose regularly recreates containers when images or configurations change. A named volume declared under top-level `volumes` gets a project-managed name and **is not deleted when merely recreating containers**.

Example Compose file using a project-managed volume:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - app_data:/data

volumes:
  app_data:
~~~

Commands:

~~~bash
docker compose -p vol006demo up -d
docker compose -p vol006demo exec app sh -c 'echo compose-data > /data/info.txt'
docker compose -p vol006demo up -d --force-recreate
docker compose -p vol006demo exec app cat /data/info.txt
docker compose -p vol006demo down
~~~

When executed inside the directory containing `compose.yaml` on the lab Docker Engine, the Compose-created volume name usually takes the form `vol006demo_app_data`. The container can be recreated, yet the volume is reattached. `docker compose down` by default stops and removes the project's containers and networks **without removing named volumes**.

**Important warning:** `docker compose down --volumes` (short `down -v`) requests deleting project-declared named volumes and related anonymous volumes, except `external` volumes. Never use this flag on a project with data to retain.

### Why Does Project Name Matter?

If the same Compose file runs under a different project name, the default volume name changes:

~~~text
project A: vol006demo_app_data
project B: anotherproject_app_data
~~~

The two projects receive **two independent volumes**, creating the illusion of "lost data." In deployments, control the project name, volume naming settings, and Docker Engine environment.

## 10. Compose External Volumes: Reusing Pre-Existing Volumes Across Creations

If a volume was created via the Docker CLI or managed by an external system outside Compose, declare an **external volume** to tell Compose to attach that exact physical name rather than creating a different one:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: persistent_data
        target: /data

volumes:
  persistent_data:
    external: true
    name: reuse006-data
~~~

Save the above as `compose.yaml` in a directory **dedicated solely to the lab**. This example reuses **the exact `reuse006-data` volume** created in Section 5. If you deleted it during cleanup, recreate it with `docker volume create reuse006-data`; old data **does not recover automatically** after deleting a volume.

### Verification Commands

~~~bash
# Confirm the volume already exists on the current Engine
docker volume inspect reuse006-data

# Check Compose configuration before creating containers
docker compose -p reuse006compose -f compose.yaml config

# Start the service and try reading data written in the main lab
docker compose -p reuse006compose -f compose.yaml up -d
docker compose -p reuse006compose -f compose.yaml exec reader cat /data/message.txt

# Force-recreate the service while still using the same external volume
docker compose -p reuse006compose -f compose.yaml up -d --force-recreate
docker compose -p reuse006compose -f compose.yaml exec reader cat /data/message.txt

# Stop/remove service and network; external volume stays intact
docker compose -p reuse006compose -f compose.yaml down
docker volume inspect reuse006-data
~~~

Once you completed the main lab, `message.txt` holds the lines from containers A and B. If the volume was just recreated empty, write test data before calling `cat`, or revisit Section 5.

**Semantics of `external: true`:**

- Compose **requires the volume to already exist** on Docker Engine; if missing, Compose errors rather than silently creating a separate store.
- `name: reuse006-data` is the exact lookup name, **not automatically prefixed with the project name**.
- Lifecycle is managed outside Compose. External volumes **are not deleted by `docker compose down`**, even when passing `down --volumes` under current rules.
- When `external: true` is set, do not declare volume-creation attributes like `driver` or `driver_opts` in the same definition alongside `name`, as Compose may reject the configuration as invalid.

This distinction is vital in projects where containers/services are freely replaced while **preventing deploy pipelines from having permission to delete data**.

## 11. How to Verify the New Container Actually Uses the Right Volume

Do not just see a file and conclude the mount is right. Verify **both sides**: container and volume.

~~~bash
# Container must exist to inspect; replace placeholder with real container
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME

# Does the volume exist on the current daemon?
docker volume inspect reuse006-data

# Right Docker Engine selected?
docker context show
docker info --format 'Engine={{.Name}}'
~~~

In `Mounts`, pay attention to:

| Field | Expected value |
| --- | --- |
| `Type` | `volume`, not `bind`. |
| `Name` | Expected volume name, e.g., `reuse006-data`. |
| `Destination` | Path inside the container, e.g., `/data`. |
| `RW` | `true` if app needs to write; `false` if read-only. |
| `Source` | Mount source managed by Docker Engine; may be a path in a VM/host. |

If you can read a file in the container yet `Mounts` shows no volume at that path, the app may be reading **a file from the image or writable layer**, not persistent storage.

### A Common Typo Pitfall

Two containers are created with:

~~~text
Old container: source=appdata,target=/var/lib/app
New container: source=app-data,target=/var/lib/app
~~~

Just one differing hyphen creates **two separate volumes**. `docker run --mount type=volume,source=...` can auto-create a volume if the source does not exist; thus a typo silently yields an empty volume instead of an obvious error.

To prevent this, deploy workflows should **run `docker volume inspect NAME` before creating containers**, maintain reviewed configuration manifests, and record exact resource names.

## 12. Data Survives Recreate, Yet the Application Still Needs Compatibility

When a new container opens a volume holding data from an older version, the question shifts from **"do the bytes still exist?"** to **"does the new version understand those bytes?"**

Risk examples:

- A new database version requires schema migrations or changes file formats.
- Process UID/GID changes, preventing reads/writes on the volume.
- The new image uses a different data path than the old image.
- The new app ships a default config file, yet the old volume obscures that path.
- The old workload failed to flush transactions before receiving `SIGKILL`.
- Two instances concurrently write to a single file/database without coordination.

### Controlled Upgrade Procedure

1. **Confirm the exact volume**, data to keep, and a tested backup.
2. **Read migration documentation** for the specific app/database version.
3. **Stop accepting new work**, wait for active writes to finish, and shut down the old container gracefully.
4. Run backup/migration steps using the application's tools if required.
5. Create the new container with **the same volume** and the new image/config.
6. Verify logs, health, representative records, and write capability.
7. If rollback is needed, check whether migrations are backward-compatible; **never assume the old image can read migrated data**.

For transactional databases, taking a tar/filesystem snapshot of an actively written directory **does not guarantee a consistent backup**. Prefer database backup utilities, checkpoints, or storage snapshots coupled with application-consistent workflows.

## 13. Access Permissions: UID/GID Varies by Container

Named volumes preserve data along with ownership/permission metadata per filesystem/driver. When a new container runs as a different user, a successful mount **does not guarantee read/write permissions**.

Example inspecting permissions with Alpine:

~~~bash
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 sh -c 'id; ls -ld /data; ls -l /data'
~~~

Suppose the new container runs as:

~~~bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=reuse006-data,target=/data \
  alpine:3.21 sh -c 'id; cat /data/message.txt'
~~~

Whether `cat` succeeds depends on actual file/directory permissions; to write, the process also needs write permission. Do not assume UID 10001 in two images maps to the same username or the same data permissions.

### Better Solutions Than `chmod 777`

- Prepare ownership/group during an authorized, controlled initialization step.
- Align the application's UID/GID between old and new versions where appropriate.
- Use `USER`/`--user` and `--group-add` as needed; avoid routinely running as root just to bypass permissions.
- Check rootless Docker, user namespace remapping, SELinux/AppArmor, and the storage backend type if applicable.
- For shared data, design inter-process permissions and access controls instead of granting everyone access.

Do not automatically run `chown -R` on large or active production volumes: it can take a long time, alter metadata unexpectedly, and disrupt running services.

## 14. Can Multiple Containers Mount the Same Volume?

Docker allows mounting the same named volume into multiple containers, even concurrently, where the driver/filesystem permits.

~~~bash
# Read data from a short-lived container
docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

**However, concurrent mounting differs from concurrent-write safety.** Docker volumes do not provide transactions, distributed locks, leader election, or database replication. Two containers writing to the same file without coordination can overwrite or corrupt data.

| Sharing pattern | Suitability | Conditions |
| --- | --- | --- |
| One writer, multiple read-only readers | Can be suitable. | Consistent read/update workflow and clear permissions. |
| Two writers touching completely separate files | Can be suitable if application is designed for it. | Control filenames, locking, flushing, and storage errors. |
| Two database instances writing the same data directory | **Do not assume safe.** | Only follow the database's official cluster/shared-storage documentation. |
| Multiple hosts attaching default local volume | Not provided automatically by Docker. | Requires volume plugin/shared storage with appropriate semantics. |

A safe pattern when upgrading stateful services is to **stop the old writer before starting the new writer**, or use the clustering/failover mechanisms supported by the application itself.

## 15. Volumes on Docker Desktop, Remote Hosts, and Multi-Environment Setups

Common sources of confusion when learning Docker:

- **Docker Desktop:** volumes are typically managed by Docker Engine inside a Linux VM. Do not open or edit `Mountpoint` via File Explorer/Finder as if it were an ordinary host folder.
- **Remote Docker Engine:** `docker volume ls` lists volumes on the **remote daemon**. `docker run -v appdata:/data` creates/attaches the volume on that daemon, without automatically syncing data back to your laptop.
- **Two Docker contexts:** the same name `appdata` can point to two completely different datasets; switching contexts does not move volumes.
- **Migrating hosts:** a named volume using the `local` driver does not travel with an image via `docker save`/`docker load` or registry push/pull. You need separate backup/restore or storage migration mechanisms.

~~~mermaid
flowchart LR
    L["Docker Engine A"] --> VA[("volume appdata<br/>Data A")]
    R["Docker Engine B"] --> VB[("volume appdata<br/>Data B")]
    VA -. "Does not auto-sync" .-> VB
~~~

Therefore, when replacing a container on **the same host/daemon**, simply reattach the old volume. When changing **hosts/daemons**, plan data transfer and integrity checks; bringing the image alone to the new host is insufficient.

## 16. Backup and Restore Before Replacing Critical Containers

Named volumes protect data from **container deletion**, not from volume deletion, disk failure, application bugs, or accidental writes. For important data, maintain verified backup/restore workflows.

### 16.1. Example Backing Up Static Files From a Volume

Use this pattern only when **applications have stopped writing** or data is in a consistent state; **never use it to replace native backups of an active database**.

On Linux/macOS or WSL Bash, inside a directory you own:

~~~bash
mkdir -p backups

docker run --rm \
  --mount type=volume,source=reuse006-data,target=/data,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.21 \
  sh -c 'tar -czf /backup/reuse006-data.tar.gz -C /data .'
~~~

File `backups/reuse006-data.tar.gz` is written to the chosen host directory. On Docker Desktop or remote daemons, bind mount sources resolve on the Docker Engine environment per its path-sharing mechanism; the example above fits a local Docker Engine with an authorized shared directory.

**Why mount the volume read-only?** The backup container does not need to modify original data. Still, a read-only mount **does not stop another application from writing to the volume**; quiesce data or use application snapshot/backup tools.

### 16.2. Restoring Into Another Volume to Test

Never overwrite production data during testing. Create a **new** volume:

~~~bash
docker volume create reuse006-restore-test

docker run --rm \
  --mount type=volume,source=reuse006-restore-test,target=/data \
  --mount type=bind,source="$(pwd)/backups",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/reuse006-data.tar.gz -C /data'

docker run --rm \
  --mount type=volume,source=reuse006-restore-test,target=/data,readonly \
  alpine:3.21 cat /data/message.txt
~~~

Check results and compare with the original data. If an archive could contain untrusted paths/files or sensitive data, enforce proper safeguards before extracting. For databases, test restoration using the database's own tools and consistency checks.

Delete `reuse006-restore-test` only when you are sure the test results are no longer needed:

~~~bash
docker volume rm reuse006-restore-test
~~~

### When Is a Backup Adequate?

An existing tar file does not prove the backup works. At a minimum, ensure: a backup schedule, storage independent of the container host when needed, access controls/encryption policies, integrity verification, periodic restore drills, and explicit **RPO/RTO** targets.

## 17. Common Errors When New Containers Cannot See Data

| Symptom | First hypothesis | How to verify |
| --- | --- | --- |
| New container sees an empty `/data` directory | Attached a different volume due to typo in `source`. | `docker inspect .Mounts` and `docker volume ls/inspect`. |
| First run had data, next run does not | New container reads/writes at a different path. | Compare application config with mount `Destination`. |
| Identical volume name, yet different data | Switched Docker context/daemon. | `docker context show`, `docker info`, inspect volumes on both environments. |
| Data disappeared after `docker compose down -v` | Compose-managed named volumes may have been removed. | Check command logs, `volume ls`, backups; do not recreate before assessing. |
| Volume still exists after `docker compose down` | Usually Compose's default behavior. | `docker volume ls`; check project name and configuration. |
| Compose recreate creates an empty volume | Project name or `volumes.name` changed. | `docker compose config`, labels, and actual volume names. |
| `external: true` reports volume does not exist | Compose does not auto-create external volumes. | `docker volume inspect NAME` on the right daemon; create/restore per runbook. |
| `Permission denied` on old volume files | UID/GID/mode or security policy mismatch. | `id`, `ls -l`, inspect user and driver/rootless/SELinux. |
| New image has files, missing after mount | Volume data obscures the image directory. | Inspect unmounted image and volume contents separately; isolate runtime path. |
| Image files copied into new volume on first run | Copy-up behavior when volume is empty. | Check image contents, initial mount timing, and `volume-nocopy`. |
| Removed container, anonymous volume exists, name unknown | Randomly named volume lacks a stable reference for recreate. | Inspect old container if still present; check Docker volume list and metadata. |
| `docker volume rm` reports volume in use | Running or stopped container still references it. | Find and check related containers; do not force-delete data. |
| Database reports incompatible data/schema after upgrade | New image version requires migration. | Review app docs, backups, logs, schema/version; do not blindly roll back. |
| New container lacks data on second host | Local volumes are not auto-transferred. | Check storage driver, backup/restore, shared storage, and daemon location. |
| Backup read changing files and failed to restore | File snapshot lacked consistency. | Stop writers or use DB-native backup/application-consistent snapshot. |

### Investigation Sequence for "Suspected Data Loss"

1. **Stop new writes** if there is a risk of writing to the wrong volume; prevent making the state worse.
2. Identify the actual **Docker context/Engine** and container ID.
3. Read `docker inspect .Mounts` to check `Type`, `Name`, and `Destination`.
4. Confirm the expected volume still exists via `docker volume inspect`.
5. Compare the mount target with **the actual path the application reads/writes**.
6. Check permissions, schema versions, and application state.
7. If the original volume was deleted, **do not assume recreating a volume with the same name restores data**; use proper backup/storage recovery.
8. Test reading/recovery in an isolated environment before reopening production writers.

Do not use `docker system prune --volumes`, `docker compose down -v`, `docker rm -f`, or `chmod -R 777` as default troubleshooting commands when data is missing.

## 18. Case Study: Image Upgrade and "False" Data Loss

An upload service runs container `media-v1` with named volume `media_data` mounted at `/srv/uploads`. Operations deploys container `media-v2` with a new image, and users report all uploaded files "vanished."

**Collected evidence:**

1. `docker volume ls` still lists `media_data`.
2. Old container mounted `source=media_data,target=/srv/uploads`.
3. New container mounted `source=media-data,target=/srv/uploads`.
4. Docker Engine auto-created `media-data` because the mount source did not exist.

**Root cause:** A single differing character in the volume name caused the new container to attach an empty volume. Original data was likely not lost; it was probably still inside `media_data`.

**Remediation:**

- Prevent the new app from accepting further writes if data is already split into the new volume.
- Inspect the old volume's data using a **read-only** mount on an inspection container.
- Take backups before making changes, including any new data generated in the new volume if reconciliation is needed.
- Fix the config to use `source=media_data` accurately and verify UID/GID.
- If data from both volumes must be merged, build a controlled reconciliation plan rather than mounting both and blindly overwriting without handling filename collisions.
- Verify application behavior and logs after deployment; add pipeline checks verifying volume names.

**Lesson:** When a new container sees empty data, first prove **it is mounting the exact right volume** before concluding Docker deleted the data.

## 19. Self-Check Questions

**Question 1.** Does `docker rm app-old` delete the named volume `app-data` that the container previously attached?

*Hint:* Normally no. Volumes have an independent lifecycle; data is only lost if deleted or if storage fails.

**Question 2.** Why is `docker run --rm -v /data alpine ...` not a good way to keep data across multiple containers?

*Hint:* `-v /data` creates an anonymous volume; `--rm` can delete the anonymous volume when the container exits.

**Question 3.** Do two `docker run --mount type=volume,source=app-data,target=/data` commands on two different Docker Engine hosts automatically share data?

*Hint:* No. Local volumes are scoped to their daemon/driver; shared storage or separate migration is needed.

**Question 4.** A new container is running and files exist at `/data`, yet `docker inspect` shows no volume mounted at `/data`. Can you conclude the files are persistent?

*Hint:* No. Files may belong to the image/writable layer or another mount type; check the actual storage location.

**Question 5.** What can happen the first time an empty volume is mounted onto an image directory that already contains files?

*Hint:* Docker usually copies existing files up into the empty volume; `volume-nocopy` disables this behavior.

**Question 6.** Why does `docker compose up -d --force-recreate` normally preserve named volume data?

*Hint:* It replaces the container without deleting the volume reattached per configuration—provided project/name match and no volume-deletion flag is invoked.

**Question 7.** In Compose, what happens with `external: true` when the volume does not yet exist?

*Hint:* Compose raises an error instead of creating a new volume; the volume is managed outside the project lifecycle.

**Question 8.** If a new image switches the user from root to UID 10001 while the old volume only grants read access to root, is simply mounting enough?

*Hint:* No. File permissions must be checked and proper ownership/permissions configured.

**Question 9.** Does attaching one volume to two database instances automatically make them a safe cluster?

*Hint:* No. Volumes do not create distributed locks, transactions, or replication; follow the database's clustering/storage design.

**Question 10.** Why is creating a new volume with the same name after the old volume was deleted not data recovery?

*Hint:* A name is just a reference. Original data does not return if the underlying blob/storage was deleted; backup/restore is required.

## 20. Checklist Before Replacing a Container With Data

- [ ] Identify the **exact Docker context/Engine** and volumes belonging to the workload.
- [ ] Record volume names, drivers, mount targets, and active containers/apps.
- [ ] Determine which files belong to volumes versus the writable layer or image.
- [ ] Have a verified, restorable consistent backup/snapshot if data is critical.
- [ ] Verify the new version is compatible with existing schema, file formats, and migrations.
- [ ] Verify UID/GID, read/write permissions, and mount security settings.
- [ ] Stop the old writer with a graceful shutdown procedure before transitioning stateful services.
- [ ] New container uses the **exact approved volume name and mount target**.
- [ ] If using Compose, project name/`volumes.name` or `external: true` is unambiguous.
- [ ] Ensure `docker compose down -v`, `docker volume prune`, or broad cleanup commands are absent from default deploys.
- [ ] After recreate, verify `docker inspect .Mounts`, representative data, logs, and health.
- [ ] Have a rollback plan including post-migration data compatibility assessment.

## 21. Summary

**Reusing volumes when creating new containers** is how Docker decouples **data to preserve** from **replaceable container lifecycles**. With named volumes, you can write data in container A, delete A, create B from a different image, and reattach the exact `source` at the exact `target` to continue reading and writing old data.

The key conditions are not keeping the container name or image tag unchanged, but **right volume, right Docker Engine, right application path, and right data permissions**. Compose can manage named volumes across recreates automatically; for independently managed data, `external: true` clarifies lifecycle ownership. When upgrading stateful applications, add backups, migrations, write consistency, and runtime verification: volumes do not replace those operational responsibilities.

## Official References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volume lifecycles, mounts, copy-up, read-only, and backups.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): creating volumes and driver options.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): inspecting volume metadata.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `-v`, `--rm`, and mount permissions.
- [Docker Docs — docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): removing containers and anonymous volumes via `-v`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, `external`, and `name`.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): removed resources and the impact of `--volumes`.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): differences between host bind mounts and Docker-managed volumes.
