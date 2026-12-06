# Why Data in the Writable Layer Can Be Lost When Deleting a Container

An application successfully writes `/app/data/orders.db` inside a container, and Docker reports the process is running normally. However, when the operations team deletes the old container and creates a new container from the same image, the database is empty. This is not necessarily a bug in Docker or the application: **data written to a container's own filesystem layer has a lifecycle tied to that container itself**. When the container is removed, its writable layer is normally removed along with it. An image does not automatically become a persistent data store just because a process wrote a file successfully.

This lesson belongs to the **Persistent Storage** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding the filesystem lifecycle helps you use Docker Engine, images/layers, Dockerfiles, BuildKit, and Compose properly, while also designing storage, controlling resources, securing data, backing up, and troubleshooting deployment issues. The focus is on answering accurately **where a file is written, which object's lifecycle it shares, and which operations it survives**, before choosing a volume, bind mount, or external storage service.

## 1. Three Frequently Confused Components: Image, Container, and Data

A Docker image is an artifact built from a Dockerfile or another build source. In the standard image model, the image's filesystem is represented by **immutable content layers**. When Docker Engine creates a container, it provides the process with a **unified filesystem view**: the image layers for reading, along with a writable change area dedicated to that container.

```mermaid
flowchart TB
    IMG["Image: immutable filesystem layers"] --> A["Container A"]
    IMG --> B["Container B"]
    A --> WA["Container A's own writable layer"]
    B --> WB["Container B's own writable layer"]
    VA["Named volume: data with its own lifecycle"] -. "Mounted at /data" .-> A
    VA -. "Can be mounted when creating B" .-> B
```

Two containers created from the same image **do not share a writable layer**. If container A creates `/tmp/a.txt` in A's writable layer, container B does not automatically see that file. Conversely, if two containers are attached to the **same volume** at appropriate paths, they can see the volume's data subject to access permissions and the application's synchronization mechanisms.

### Simplified Structure When a Container Runs

```text
Initial image filesystem (read-only)
├── Base layer: libraries, programs
├── Application layer: binaries, source, assets
└── Filesystem configuration layer
           │
           ▼
Container writable layer (per-container)
├── New files created by the process
├── New versions of modified files
└── Deletion/hide markers for files in lower layers
           │
           ▼
Unified container filesystem view
     + named volume / bind mount / tmpfs if present
```

Layer names and physical storage depend on the storage driver/snapshotter and platform. On Linux, overlayfs is a common mechanism, but you should not treat this diagram as an exact description of every implementation. The **lifecycle principle** remains more important than the driver name: the default writable area belongs to the container, not an independent storage guarantee.

## 2. How Data Written to the Writable Layer Is Created and Stored

Suppose an image contains `/app/config.json`. When a container runs:

- Reading a file usually uses the unified filesystem view, which may retrieve content from an image layer.
- Modifying an existing file may cause the copy-on-write system to create a copy in the writable layer, after which subsequent reads see the new version.
- Creating `/app/data/new.txt` usually writes a new file into the writable layer if `/app/data` is not overlaid by a mount from another storage source.
- Deleting a file from the image may create a hide/delete marker (such as a whiteout) in the writable layer; the original data in the image is not modified directly.

Logical example:

```text
Image:
  /app/config.json = {"mode":"default"}

Container A after modification:
  /app/config.json = {"mode":"production"}
  /app/data/orders.db = <new data>

Container B created from the same image:
  /app/config.json = {"mode":"default"}
  /app/data/orders.db = does not exist, if the image does not contain this file
```

This model explains two important observations.

**First:** `docker stop` does not mean the writable layer is deleted. As long as the container still exists, the writable layer's data typically remains for `docker start` to reuse.

**Second:** when `docker rm` removes container A, A's dedicated writable layer is no longer kept as a restartable object. Creating another container from the same image creates **a new writable area**, rather than looking up A's filesystem by name or tag.

### "Written to Disk" Does Not Mean "Will Exist Forever"

An application may call `write`, `flush`, or `fsync` successfully. That relates to writing and durability at the underlying filesystem/storage layer being used, **not changing Docker's object lifecycle policy**. If the writable layer is deleted along with the container, the file can still be lost after `docker rm` even though the application previously wrote it successfully.

In addition, protection against data loss during host failure, power loss, or storage failure depends on the filesystem, storage device, backups, and the application's consistency mechanisms. **A volume alone does not automatically guarantee safety against every form of data loss.**

## 3. Distinguishing Stop, Start, Restart, Remove, and Recreate

This is the most common source of confusion in deployments.

| Operation | Does the old container still exist? | What happens to its default writable layer? | Consequence for data not mounted externally |
| --- | --- | --- | --- |
| `docker stop NAME` | Yes, in stopped state | Usually intact | Files usually remain |
| `docker start NAME` | Yes, reruns the old object | Reuses the old object's writable layer | Old files usually appear |
| `docker restart NAME` | Yes | Does not create a new writable layer just by restarting | Old files usually remain |
| `docker rm NAME` after stop | No | Container's writable layer is removed | Files only in the writable layer are lost |
| `docker rm -f NAME` | No, forced stop/removal | Writable layer is removed | Risk of data loss and interrupted tasks |
| `docker run --rm ...` | Container is automatically removed upon exit | Writable layer is cleaned up along with it | Files only in the writable layer are not kept |
| `docker run IMAGE` again | Creates a new container | Has its own new writable area | Does not automatically inherit data from the previous container |
| `docker container prune` | Removes selected stopped containers | Their writable layers are removed | Data existing only inside them can be lost |
| Compose `down`, or container recreate | Old container is removed/replaced depending on operation | Old writable area is not used as persistent storage | Must rely on volumes or external storage sources |

**Important condition:** this table describes files located **in the default writable layer**, not files stored in a named volume, bind mount, or tmpfs. To know which source a specific path uses, you must inspect the container's **mounts**.

### Container Name Is Not a Data Identifier

You can run:

```bash
docker run --name api ...
```

and after deleting it, create a new container also named `api`. Having the same name **does not mean the same container ID**, the same writable layer, or the same data.

Similarly, an image tag like `api:1.2` does not automatically store the state of every container created from it. A Dockerfile describes the initial filesystem and default configuration; Docker does not automatically push runtime-generated files back into the image.

## 4. When Is a File Actually Outside the Writable Layer?

A path inside a container can be backed by several types of storage sources:

| Source | Mount example | Typical data lifecycle | Best suited for |
| --- | --- | --- | --- |
| **Container writable layer** | No mount at the write path | Tied to the container, cleaned up when the container is removed | Temporary data that can be regenerated |
| **Named volume** | `my-data:/data` | Has its own volume object; can be reused after the container is removed | Application data that must survive recreate |
| **Anonymous volume** | `-v /data` | Has its own volume without a user-defined stable name; easy to lose track of | Certain Docker-managed data where identity still needs tracking |
| **Bind mount** | `/host/path:/data` | Data resides at a path on the host running Engine | Development, file sharing, configs, host integration |
| **tmpfs** | `--tmpfs /tmp` | Stored in memory/temporary tier; not designed to survive container lifecycle | Temporary data to avoid writing to disk |
| **External service** | Database or object storage over the network | Follows that system's service and policies | Shared storage, backups, HA, or large scale |

A Docker volume is not an image filesystem layer. When a volume is mounted at `/data`, read/write operations under `/data` generally go to the volume rather than into the default writable layer at the same path.

```mermaid
flowchart LR
    APP["Application in container"] --> DIR{"Path being written"}
    DIR -->|"/app/log.tmp: no mount"| RW["Container writable layer"]
    DIR -->|"/var/lib/app: volume"| VOL["Named volume"]
    DIR -->|"/config: bind mount"| HOST["Docker host filesystem"]
    DIR -->|"/tmp: tmpfs"| MEM["Temporary memory"]
    RW --> RM["Remove container: layer data is lost"]
    VOL --> KEEP["Can be reattached to a new container"]
    HOST --> KEEP
    MEM --> DROP["Temporary data is lost"]
```

**Never infer storage location from the path alone.** The file `/var/lib/postgresql/data/...` may reside on a volume if mounted properly, or in the writable layer if the container was created without the mount. The same path in two containers does not mean they use the same storage.

## 5. Practice A: Proving Writable Layer Data Is Lost After `docker rm`

This exercise uses Alpine and requires no separate project or application. Run it on a test Docker Engine; **do not use the name `writable-lab` if a container with that name already exists for other work**.

**Prerequisites:** Docker Engine/Docker Desktop running Linux containers, Docker CLI permission to create/remove containers, and permission to pull `alpine:3.21`. Command examples use Bash/sh syntax, though standalone Docker commands mostly work in other terminals as well.

### Step 1. Create a Container Without a Volume

```bash
docker run -d \
  --name writable-lab \
  alpine:3.21 \
  sleep 3600
```

Docker creates a new container with a filesystem based on the image and its own writable area. The `sleep` command keeps the process running so `docker exec` can be used.

### Step 2. Write a File at Runtime

```bash
docker exec writable-lab sh -c \
  'mkdir -p /work && printf "created in writable layer\n" > /work/state.txt'

docker exec writable-lab cat /work/state.txt
```

Expected output:

```text
created in writable layer
```

There is no mount at `/work` in this example, so the created file is a filesystem change of **container `writable-lab`**, not part of the `alpine:3.21` image.

Check the changes visible through Docker:

```bash
docker container diff writable-lab
```

Typically the output shows `A` (added), `C` (changed), or `D` (deleted) markers, for example:

```text
A /work
A /work/state.txt
```

Exact output may vary by image/storage driver. `docker diff` shows changes in the container's filesystem; **it is not a backup assurance tool** and should not be used to conclude that all data on mounts/volumes has been listed.

### Step 3. Stop and Start the **Same Container** Again

```bash
docker stop writable-lab
docker start writable-lab
docker exec writable-lab cat /work/state.txt
```

While `sleep 3600` is still running after starting, the file is printed again:

```text
created in writable layer
```

This demonstrates: **stop/start does not automatically delete the writable layer**, because the container ID is still the object created in Step 1. You can verify:

```bash
docker container inspect --format \
  'id={{.Id}} status={{.State.Status}}' \
  writable-lab
```

### Step 4. Remove the Old Container

```bash
docker stop writable-lab
docker rm writable-lab
```

`docker rm` deletes the stopped container object. **There is no named volume or bind mount** holding `/work/state.txt` to carry this data over to another container.

### Step 5. Create a New Container With the Same Name and Same Image

```bash
docker run -d \
  --name writable-lab \
  alpine:3.21 \
  sleep 3600

docker exec writable-lab sh -c \
  'if [ -e /work/state.txt ]; then echo "UNEXPECTED: file exists"; else echo "EXPECTED: file is missing"; fi'
```

Expected output:

```text
EXPECTED: file is missing
```

The file did not disappear because the `alpine:3.21` image wiped it; the file disappeared because **the old container and its writable area were removed**. The name `writable-lab` is simply reused for a new container ID.

### Step 6. Clean Up Only the Exercise Resources

```bash
docker stop writable-lab
docker rm writable-lab
```

Do not use `docker rm -f` on containers serving users or `docker container prune` on a shared host just to clean up an exercise.

## 6. Practice B: Using a Named Volume to Preserve Data Across Two Containers

A named volume has an **independent identity and lifecycle** from containers. This exercise directly contrasts with the previous experiment.

### Step 1. Create a Named Volume

```bash
docker volume create storage-lab-data
docker volume inspect storage-lab-data
```

The `storage-lab-data` volume is managed by Docker Engine. With the local volume driver, data is generally tied to the current host; **do not assume the volume is replicated to other hosts**.

### Step 2. Attach the Volume and Write a File

```bash
docker run -d \
  --name storage-lab-1 \
  --mount type=volume,src=storage-lab-data,dst=/data \
  alpine:3.21 \
  sleep 3600

docker exec storage-lab-1 sh -c \
  'printf "persisted in a named volume\n" > /data/state.txt'

docker exec storage-lab-1 cat /data/state.txt
```

Verify the mount:

```bash
docker container inspect --format \
  '{{json .Mounts}}' \
  storage-lab-1
```

The output should contain a mount of type `volume`, volume name `storage-lab-data`, and destination `/data`. If you do not see the right mount, **do not proceed with the persistence test**, because the file may have been written to the writable layer instead of the volume.

### Step 3. Remove the Container Without Removing the Volume

```bash
docker stop storage-lab-1
docker rm storage-lab-1

docker volume inspect storage-lab-data
```

The container ID of `storage-lab-1` no longer exists, yet the `storage-lab-data` volume still exists because we did not issue a command to remove the volume.

### Step 4. Create a New Container and Attach the **Same Old Volume**

```bash
docker run -d \
  --name storage-lab-2 \
  --mount type=volume,src=storage-lab-data,dst=/data \
  alpine:3.21 \
  sleep 3600

docker exec storage-lab-2 cat /data/state.txt
```

Expected output:

```text
persisted in a named volume
```

The mechanism here is that **the new container mounts an existing volume**, not that Docker automatically copies files from the old writable layer into the new container.

### Step 5. Clean Up Resources in a Controlled Way

```bash
docker stop storage-lab-2
docker rm storage-lab-2
```

At this point the volume **still exists**. Only when you are certain this is the exercise volume and you no longer need the data:

```bash
docker volume rm storage-lab-data
```

`docker volume rm` is a **command that deletes data stored in the volume**, not something to run on every deployment. If the volume is still in use by a container, Docker may refuse to remove it. Do not run `docker volume prune` or `docker system prune --volumes` in a shared environment without evaluating all data that could be purged.

## 7. How Do Named Volumes, Anonymous Volumes, and Bind Mounts Differ?

### 7.1. Named Volume: Reusable Identity

Equivalent short syntax for attaching a named volume:

```bash
docker run --rm \
  -v storage-example:/data \
  alpine:3.21 \
  sh -c 'echo hello > /data/message.txt'
```

`-v storage-example:/data` creates the **named volume** `storage-example` if it does not yet exist and mounts it at `/data`. The container is automatically removed because of `--rm`, **but a named volume is not automatically removed just because the container ran with `--rm`**.

You can check with a new container:

```bash
docker run --rm \
  -v storage-example:/data \
  alpine:3.21 \
  cat /data/message.txt
```

To clean up after completing this separate test:

```bash
docker volume rm storage-example
```

Do not use volume names shared with running systems.

### 7.2. Anonymous Volume: Independent Lifecycle, but Hard to Find Again

Example:

```bash
docker run -d \
  --name anonymous-lab \
  -v /data \
  alpine:3.21 \
  sleep 3600
```

`-v /data` **does not specify a source volume name**, so Docker creates an anonymous volume with a system-generated name/ID. Inspect it:

```bash
docker container inspect --format \
  '{{json .Mounts}}' \
  anonymous-lab
```

Data in this volume is not simply the writable layer. However, if the container is removed, **a new container does not automatically know which old anonymous volume to reattach**. If you do not record the volume name/ID, the data becomes hard to find and can be left orphaned.

Cleanup rules to remember:

- A normal `docker rm CONTAINER` **does not automatically delete all volumes** just because the container was removed.
- `docker rm -v CONTAINER` can remove **anonymous volumes** attached to the container, but **does not remove named volumes** by the same rule.
- `docker run --rm` automatically cleans up **anonymous volumes** created for that container when the container exits; named volumes are not deleted by this mechanism.
- In Compose, anonymous volumes may be kept/reused across certain recreate flows, but **they lack a stable user-defined name** for reliable management like named volumes. The `--renew-anon-volumes` flag can cause Compose to provision new anonymous volumes upon recreate.

To clean up this lab without accidentally removing the volume before inspecting it, after inspecting:

```bash
docker stop anonymous-lab
docker rm anonymous-lab
```

If you want to clean up the remaining anonymous volume, identify the **exact volume name from the inspect output** and verify there is no data to keep before running `docker volume rm ACTUAL_VOLUME_NAME`. Do not bulk-delete volumes of unknown origin.

### 7.3. Bind Mount: Data Located at a Host Path

Example on a Linux/macOS host using Bash:

```bash
mkdir -p ./host-data

docker run --rm \
  --mount "type=bind,src=$(pwd)/host-data,dst=/data" \
  alpine:3.21 \
  sh -c 'printf "data on Docker host\n" > /data/note.txt'

cat ./host-data/note.txt
```

With a local Engine and appropriate filesystem permissions, the file resides in `./host-data` **on the host** and remains after the `--rm` container exits.

Limitations to understand:

- A bind mount uses a path on the **machine running Docker Engine**, not necessarily the machine running the CLI. If the Docker context points to a remote Engine, a path on your laptop may not exist on that host.
- Docker Desktop uses a host directory sharing mechanism through a VM; the implementation is not identical to every Linux Engine.
- The `$(pwd)` syntax here is for Bash/sh; PowerShell and Windows hosts represent paths differently.
- `--mount type=bind` typically requires the source path to already exist; the `-v` form may automatically create a missing source directory in some cases, leading to "mount succeeded, but directory is empty."
- Bind mounts can grant write access to host files; restrict paths and use `readonly` when only reading is required.

Do not assume a bind mount is better than a named volume for a production database. Bind mounts are tightly coupled to the host's layout/permissions and require corresponding backup, migration, and security procedures.

## 8. Mounts Can Obscure Data Already Inside the Image

There is another situation often misdiagnosed as data loss: **the file is still in the image, but a mount obscures it from view at that path**.

Suppose the Dockerfile is:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /data \
    && printf "seed-data\n" > /data/default.txt
CMD ["sh"]
```

If a container **bind-mounts an empty host directory** onto `/data`, the `/data` path inside the container typically displays the contents of the host directory; `/data/default.txt` from the image is **obscured**, not deleted from the image.

With a **new, empty named volume** mounted onto an image directory that already contains data, Docker typically **copies existing data from the image into the volume** on the first mount, unless an option like `volume-nocopy` is used. This is not a universal rule for every mount type and should not be relied upon to update application data later.

| Scenario | What is typically seen at `/data` |
| --- | --- |
| No mount | Content from image + changes in writable layer |
| Bind mount of an empty host directory | Empty host directory obscures image data |
| New empty named volume | May be populated from image data at target on first mount |
| Existing non-empty named volume | Existing volume contents; does not automatically receive updates from a new image |
| tmpfs mount | Temporary data in tmpfs, obscuring target contents |

This explains why **rebuilding an image with a new config file** can still leave the container reading the old version from a volume. Once mounted at `/data`, the application uses the data managed by the volume rather than simply the new file in the image layer.

## 9. Dockerfile `VOLUME` Is Not a Complete Backup Strategy

A Dockerfile can declare:

```dockerfile
FROM alpine:3.21
VOLUME ["/data"]
```

The `VOLUME` instruction marks `/data` as an expected volume mount point when creating a container. If the user does not specify a corresponding named volume or bind mount, Docker may create an **anonymous volume** according to the container configuration.

**Do not treat `VOLUME` as "already backed up."** It does not define a stable volume name across releases, nor does it set up replication, encryption, retention, snapshots, or access permissions. For services that must store data, explicitly declare volumes in the run command/Compose or use a properly designed storage system.

Distinguish between:

```dockerfile
# Data created at build time; becomes part of the image content
RUN mkdir -p /app \
    && echo "default" > /app/default.txt
```

and:

```bash
# Data created at runtime; check whether a mount is present
docker exec CONTAINER sh -c \
  'echo "runtime state" > /app/state.txt'
```

And do not use `docker commit` as a persistence strategy:

```bash
docker commit CONTAINER temp-image:snapshot
```

`docker commit` can create an image from filesystem changes belonging to the container, but **it does not include data inside mounted volumes**. It is no substitute for a consistent database backup, is not a persistent storage workflow, and can produce hard-to-reproduce artifacts that do not match the reviewed Dockerfile/source.

## 10. Data When Using Docker Compose and Recreate

Compose often recreates containers when an image or service configuration changes. Therefore, if a database writes to the default writable layer, updating the service can cause data loss.

A test configuration using a **named volume**:

```yaml
services:
  demo:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - demo-data:/data

volumes:
  demo-data:
```

Run in a directory **dedicated solely to the lab** containing the Compose file:

```bash
docker compose up -d

docker compose exec demo sh -c \
  'printf "persist across recreate\n" > /data/notes.txt'

docker compose exec demo cat /data/notes.txt
```

Remove the project's containers/networks while **keeping the named volume via normal `down`**:

```bash
docker compose down
docker compose up -d
docker compose exec demo cat /data/notes.txt
```

The expected result is still:

```text
persist across recreate
```

With the same Compose project/volume name, Compose reattaches the existing named volume. Note that the actual volume name may be prefixed by Compose with the project name, such as `myproject_demo-data`, unless a specific/external name is declared.

### Distinguishing `down` and `down -v`

| Operation | Important impact on volumes |
| --- | --- |
| `docker compose stop` | Stops containers; does not delete named volumes |
| `docker compose start` | Restarts already-created containers |
| `docker compose up -d` | Creates or updates/recreates services depending on changes; named volumes are attached as configured |
| `docker compose down` | Removes project containers/networks; typically **keeps** named volumes |
| `docker compose down -v` | Removes named volumes declared in the project and anonymous volumes attached to cleaned-up containers; **risk of data loss** |
| `docker compose up -d --renew-anon-volumes` | Upon recreate, may provision new anonymous volumes instead of reusing the old ones |

`docker compose down -v` can delete real project data. Do not run that command to "clean up" an important system without a backup and approval. External volumes managed by Compose with `external: true` are not automatically deleted by Compose during `down`, though they still require independent protection and backup policies.

### Be Careful With Old Containers After Rebuilding an Image

```bash
docker compose build demo
docker compose restart demo
```

`restart` does not automatically replace a container with an instance using the new image or apply all configuration updates. To apply image/config changes, use an appropriate `docker compose up -d`/recreate workflow, then **verify the mounts, image ID, and runtime output**. Data to be preserved must be stored outside the writable layer before recreating.

## 11. Why Volumes Still Need Backups, Restores, and Lifecycle Management

**Persistent across container deletion** does not mean **durable against every failure**. A named volume usually prevents data from being lost simply due to `docker rm`, yet data can still be lost if:

- The volume is deleted manually (`docker volume rm`) or by a cleanup operation that targets volumes.
- The host/disk holding the volume fails or is lost.
- Data is overwritten or accidentally deleted by the application, ransomware, or a logic bug.
- A new container accidentally mounts a volume with a **different name**, making the application see an empty dataset.
- The environment moves to another host while using the `local` volume driver without migration/replication.
- A database crashes mid-transaction; file copies exist, but lack the consistent state needed for recovery.

### Layers of Data Protection

| Goal | Appropriate mechanism |
| --- | --- |
| Survive `docker rm`/recreate | Named volume, bind mount, or external storage service |
| Recover from accidental user deletion | Backups with retention and tested restores |
| Recover from host failure | Off-host backups/replication |
| Transaction consistency | Database-supported backup/snapshot mechanisms |
| Protection against unauthorized read/write | Access permissions, encryption where needed, secrets, and auditing |
| Move a service to another machine | Data export/migration along with metadata and permissions |
| Reduce downtime | Tested replication, failover, and HA strategies |

### Backing Up a Volume: Do Not Just Copy While a Database Is Writing

For static files when the application has stopped writing, a helper container can read the volume and create an archive. Example on Linux/macOS with Bash, **applicable only to lab volumes and quiesced data**:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=storage-lab-data,dst=/source,readonly \
  --mount "type=bind,src=$(pwd)/backups,dst=/backup" \
  alpine:3.21 \
  tar -czf /backup/storage-lab-data.tgz -C /source .
```

**Do not run this example verbatim if the lab volume has already been deleted**, and do not treat this `tar` command as a production database backup method while transactions are active. For PostgreSQL, MySQL, and similar databases, you must use database-supported consistent backup mechanisms (such as appropriate snapshots, logical/physical backups, and WAL/binlog procedures), manage encryption keys, and test actual restores.

A backup is only valuable when it can be **restored into a test environment** and both the data and recovery quality are verified. Volume persistence does not replace backups; backups also do not replace controlling which users or processes have permission to delete volumes.

## 12. Permissions, Performance, and Security When Storing Data Outside the Writable Layer

### UID/GID and Permission Errors

Inside an image, `USER 10001:10001` may run the application. A named volume or bind mount has its own owner/permissions; if the user is not allowed to write, the application reports `Permission denied`.

Inspect the user and mounts:

```bash
docker container inspect --format \
  'user={{.Config.User}} mounts={{json .Mounts}}' \
  CONTAINER
```

With an image containing supporting tools:

```bash
docker exec CONTAINER id
docker exec CONTAINER ls -ld /data
```

Do not fix this reflexively by running the container as root or running `chmod -R 777 /data`. Design ownership/GID, ACLs, or an init step according to policy, especially when moving volumes across hosts or running rootless Docker.

### Do Not Use Broader Read-Write Mounts Than Necessary

- A volume holding a database needs write permission only for the proper process.
- Configuration directories should use `readonly` mounts when the service only needs to read.
- The Docker socket or sensitive host directories should **not** be casually bind-mounted into a container.
- On Linux with SELinux/AppArmor, security contexts/labels and policies can affect bind-mount read/write permissions.
- Volume drivers and data encryption must be evaluated; **named volumes do not automatically encrypt all data by default**.
- If multiple containers write to the same volume, the application must have proper synchronization/coordination mechanisms; never assume two database servers can safely write to the same data directory simultaneously.

### Performance and Resources

Copy-on-write filesystems can incur overhead, especially when copying up large files before modifying them. Volumes can help separate continuously changing data I/O from the writable layer. However, **volumes are not guaranteed to be faster for every workload**, because performance also depends on the storage driver, host filesystem, remote volume driver, Docker Desktop/VM, and I/O patterns.

To evaluate properly, measure in a real environment: throughput, latency, fsync, capacity, IOPS, CPU/RAM, and backup performance. `docker system df -v` helps observe some storage usage managed by Docker, though it does not fully reflect backups, host filesystems, or remote storage costs.

## 13. Diagnosing "Data Disappeared" After Deployment

| Symptom | Possible cause | First check |
| --- | --- | --- |
| Files survive container restart, lost on recreate | Files were only in the writable layer | Inspect `.Mounts`, identify the write path |
| `docker run --rm` finishes and files are lost | Container was auto-removed and writable layer cleaned up | Use a named volume/bind mount for data that must persist |
| Changed image tag, created new container, database looks empty | New container did not attach the old volume | Compare volume `Name` and `Destination` in inspect |
| Ran Compose `down -v` and lost the database | Project's named/anonymous volumes were removed | Check backups and command history; stop further writes |
| Ran Compose `down` then `up` and data looks empty | Project name/volume name changed, wrong mount attached | `docker compose config`, `docker volume ls`, inspect mounts |
| File in image "disappeared" when mounting `/data` | Mount obscured data already present in the image | Check mount type, source, and image directory |
| Container used an anonymous volume that is hard to find again | Volume name/ID was not recorded | Inspect container before deleting, manage volumes by name |
| `docker exec` writes file fine, but app reports it missing | App writes to a different path, wrong volume mount, or permissions | Compare path config, cwd, env, and mounts |
| Another host does not see the named volume | Local volume is host-specific, not auto-replicated | Check Docker context and volume driver |
| App cannot write to `/data` | UID/GID, ACL, SELinux, or read-only mount | Inspect user/mounts, permission logs |
| Docker image appears larger after runtime? | May be viewing writable container size, logs, or volumes in another tool | Distinguish image, container layer, logs, and volumes |
| Removed image, but volume is still there | Image and volume are separate objects | `docker volume ls`, do not delete volume if still needed |
| File exists, but data is corrupted after crash | Lacked transaction-safe fsync/snapshot/backup | Use the application's recovery/backup tools |
| Multiple containers share one volume and data is corrupted | Application does not support concurrent writers | Check synchronization model, ownership, and transactions |

### Safe Investigation Procedure

1. **Identify the right container and Engine:** `docker context show`, `docker ps -a`, container ID, image ID, and time of recreate.
2. **Identify the path the application writes to:** environment variables, Dockerfile, service config, log files, and stack traces.
3. **Read the actual mounts:** `docker container inspect --format '{{json .Mounts}}' CONTAINER`.
4. **Distinguish the data source:** writable layer, named volume, anonymous volume, bind mount, or tmpfs.
5. **Check operational history:** was `docker rm`, `--rm`, `docker compose down -v`, prune, or a Compose project name change executed?
6. **Do not overwrite further if data loss is suspected:** take a snapshot/backup according to procedure before attempting fixes, as a database initialization step can make recovering the old state harder.
7. **Restore and verify:** select the right volume, restore from a consistent backup if needed, and verify application functionality.
8. **Prevent recurrence:** name volumes explicitly, verify mounts at deploy time, rehearse backup/restore, and guard against dangerous commands.

If a container has already been removed with `docker rm` and the file **existed only in the writable layer** with no backup/snapshot, Docker provides no standard way to recover that data. Never promise recovery via `docker start` or `docker commit` after a container has been deleted.

## 14. Designing Data Paths Right in the Dockerfile and Compose

A clean separation:

```text
/app/bin/                  -> immutable binaries, inside the image
/app/static/               -> assets packaged inside the image
/etc/myapp/config.yaml     -> config supplied via image or read-only mount
/var/lib/myapp/            -> persistent data, named volume or external service
/tmp/                      -> temporary data, can use tmpfs
stdout/stderr              -> logs, collected via logging driver/observability
```

Example Compose configuration for a hypothetical application with data directory `/var/lib/myapp`:

```yaml
services:
  app:
    image: example/myapp:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - app-data:/var/lib/myapp
    environment:
      APP_DATA_DIR: /var/lib/myapp

volumes:
  app-data:
```

This is a **design pattern**, not a public image guaranteed to exist. The application must actually support `APP_DATA_DIR`, write data to that exact path, and operate with a read-only root filesystem; otherwise, adjust the configuration accordingly.

Notes:

- `read_only: true` makes the default root filesystem read-only; a read-write volume mount can still allow the application to write to the mounted path according to its permissions.
- Do not assume logs written directly to `/var/log` are persistent. With containers, typically emit application logs to stdout/stderr and configure centralized collection; logs Docker records through a logging driver have their own lifecycle and also need retention.
- Volumes created with the default local driver normally belong to a single Docker host. If the application needs multiple replicas or host migration, you must have an appropriate storage topology, volume driver, or database/service.
- Set disk quotas/alerts, ownership, and backup procedures for data directories; mounting the right path alone is not enough for safe operations.

## 15. Checklist Before Recreating or Upgrading a Container With Data

| Question | Safety condition to verify |
| --- | --- |
| Where is business data written? | Actual path and mount confirmed via inspect |
| Are important files sitting in the writable layer? | Migrated or backed up before removing the container |
| Using a named volume or an anonymous volume? | Volume identifier is clear enough to reattach |
| Is the Compose project name stable? | Not accidentally creating a new volume due to project rename |
| Are `down -v`, `rm -v`, or prune commands used? | Full impact on deleted objects evaluated, never run casually |
| Does the new container have read/write permission on the volume? | UID/GID, ACL, SELinux, rootless, and mount options match |
| Does the schema/database need migration? | Version upgrade, rollback plan, and consistent backup in place |
| Is there a restorable backup? | Restore has been tested and retention meets requirements |
| Is the host/cluster changing? | Volume driver/replication/migration is designed |
| Is there enough capacity and IOPS? | Disk usage, performance, and alarms are monitored |
| Are secrets and sensitive data protected? | Least privilege, encryption where needed, not baked into images |
| Was old data verified after deployment? | Healthchecks, query/functional tests, and record checks pass |

**Operational rule:** before running any operation that can delete a container, be sure **important bytes reside outside the container writable layer and can be recovered**. For stateful systems, replacing a container must be a designed operation, not a random trial.

## 16. Self-Check Questions

1. How do image filesystem layers and the container writable layer differ?
2. Do two containers created from the same image share runtime-created files by default?
3. Why do `docker stop` and `docker start` usually preserve files in the writable layer?
4. Why does `docker rm` lose files that exist only in the writable layer even if the application flushed data?
5. Does a container recreated with the same name and image regain the old container's writable layer?
6. How does `docker run --rm` affect the writable layer when the process exits?
7. How does a named volume differ from an anonymous volume in reattachment and management?
8. Why does a named volume usually survive `docker rm`, whereas `docker rm -v` can delete anonymous volumes?
9. How do `docker compose down` and `docker compose down -v` differ regarding data?
10. When the Compose project name changes, why can the same service name attach a different volume?
11. Does a bind mount reside on the machine running the CLI or the machine running Docker Engine?
12. When bind-mounting an empty host directory onto a path with files in the image, are those files actually deleted from the image?
13. When attaching a new named volume to an image directory that already contains data, what should you watch out for regarding initial population behavior?
14. Does Dockerfile `VOLUME ["/data"]` automatically guarantee backup and replication of data?
15. Is data inside a volume saved into a new image by `docker commit`?
16. Why does a named volume survive container deletion yet not protect against disk loss or data corruption?
17. When an application runs as a non-root user, which permissions on a mount should you check?
18. Why is having multiple containers write to the same database directory not safe by default?
19. Which commands help identify which volume a container has mounted and which files changed in the writable layer?
20. If data was lost due to removing a container without a backup, why can you not simply run `docker start` to recover it?

**Key takeaway:** **The writable layer is a change area belonging to one specific container.** It typically remains when you **stop/start/restart the same container**, but is cleaned up when the container **is removed**; creating a new container from the same image does not recreate old runtime data. **Named volumes, bind mounts, or external storage** let you decouple data lifecycle from the container, provided you **attach the right source and path**. Truly durable data also requires proper access permissions, consistent backups, restore testing, update policies, and recovery capability when the host or storage fails.
