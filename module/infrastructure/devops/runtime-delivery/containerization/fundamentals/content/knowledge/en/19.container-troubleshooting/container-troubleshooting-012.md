# Data Disappearing Due to Writing to the Writable Layer or Wrong Volume Mount

## 1. Objectives and Scope

A containerized application may write and read back files fine, yet lose that data once the container is recreated. A common cause is that the application writes into the container's **writable layer** rather than a volume or bind mount with an independent lifecycle. Another cause is mounting a volume at the wrong path, leaving the app reading an empty directory or writing somewhere the operator does not inspect.

Container images consist of read-only layers; each container adds its own writable layer on top. That writable layer lives with the container. When the container is removed, data stored only in that layer is removed too. Stopping and starting the same container preserves its writable layer, whereas creating a new container from the image does not carry over changes from the old container.

Volumes and bind mounts provide storage decoupled from the writable layer. However, mounting onto a container path hides the image or writable layer contents at that path. Mounting the wrong target, an empty directory, or the wrong source can leave data intact somewhere else while the app sees an unexpected directory.

This lesson belongs to the **Common Container Troubleshooting** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on data lifecycles and pinpointing exactly where data is written.

After this lesson, learners will be able to:

- Distinguish the writable layer, named volumes, anonymous volumes, and bind mounts.
- Explain which data survives stop, restart, remove, and container recreation.
- Recognize when a mount target shadows existing image contents.
- Inspect source, destination, and mount type via `docker inspect`.
- Inspect resolved volume configurations in Docker Compose.
- Diagnose empty volumes, wrong mount paths, and apps writing to unexpected locations.
- Back up and restore data before altering mounts or removing containers.
- Design persistent storage configurations and test data lifecycles.

## 2. Where Does Data Live Inside a Container?

### 2.1. Image Layers and Writable Layer

Images are built from multiple read-only layers. When creating a container, Docker adds a writable layer above the image layers. Processes inside the container see a unified filesystem, yet writes to image files trigger copy-on-write changes inside the writable layer via the storage driver.

Conceptual model:

~~~mermaid
flowchart TB
    A["Visible container filesystem"] --> B["Container writable layer"]
    B --> C["Image layer 3: read-only"]
    C --> D["Image layer 2: read-only"]
    D --> E["Image layer 1: read-only"]
    F["Volume or bind mount"] -. "Mounted at a specific path" .-> A
~~~

A writable layer belongs exclusively to a single container. Another container created from the same image has its own writable layer and cannot see changes written into the previous container's layer.

### 2.2. Which Data Is Lost When Removing a Container?

| Operation | Container Writable Layer | Named Volume | Bind Mount |
|---|---|---|---|
| `docker stop` then `docker start` same container | Preserved | Preserved | Preserved |
| Restart same container | Preserved | Preserved | Preserved |
| `docker rm container` | Deleted | Usually preserved | Data at host source preserved |
| Create new container from same image | Fresh layer without old changes | Can reattach old volume | Can reattach old source |
| Delete volume | Unrelated to layer | Volume data deleted | Not applicable |
| Delete host bind-mount source directory | Unrelated | Unrelated | Source data deleted or altered per host action |

Stop/start does not create a new container. Data stored solely in the writable layer survives stop/start of the same container, yet vanishes once the container is removed and recreated.

### 2.3. Example Writing to the Writable Layer

~~~bash
docker run -d --name app-lab alpine:3.21 sleep 3600
docker exec app-lab sh -c 'mkdir -p /var/lib/app && echo sample > /var/lib/app/data.txt'
docker exec app-lab cat /var/lib/app/data.txt
~~~

The file is readable because it was written into the container's filesystem. If you remove and recreate the container:

~~~bash
docker rm -f app-lab
docker run -d --name app-lab alpine:3.21 sleep 3600
docker exec app-lab ls -la /var/lib/app
~~~

The new container lacks `data.txt`. The previous file lived in the old container's writable layer and was deleted alongside it.

Never store databases, uploads, user documents, or deployment-persistent state solely in the writable layer. The writable layer is suited for temporary data, regenerable caches, or changes that do not need to outlive the container.

## 3. How Volumes and Bind Mounts Differ

### 3.1. Docker Volumes

Volumes are managed by Docker and have a lifecycle independent of containers. Named volumes receive explicit names set by operators or Compose configs. Docker stores data inside Engine-managed volume storage; users interact via the Docker CLI rather than manipulating internal paths directly.

Create and attach a named volume:

~~~bash
docker volume create app-data
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

Data written to `/var/lib/app` is stored inside `app-data`. Removing the container leaves the named volume intact:

~~~bash
docker rm -f app-lab
docker run -d \
  --name app-lab-2 \
  --mount type=volume,source=app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

A new container attaching the same volume reads the saved data back.

### 3.2. Bind Mounts

A bind mount maps a specific host file or directory to a container path. The source is a host path chosen by the operator.

~~~bash
docker run -d \
  --name app-lab \
  --mount type=bind,source=/srv/app-data,target=/var/lib/app \
  alpine:3.21 sleep 3600
~~~

Data inside container `/var/lib/app` resides at `/srv/app-data` on the host. Bind mounts work well for pre-existing directories, sharing files with the host, or live development from source code.

Bind-mount path resolution depends on the host. On Docker Desktop, sources map through the Linux environment used by Docker Engine; check your platform's filesystem-sharing rules.

### 3.3. Anonymous Volumes

Declaring a volume without a name causes Docker to create an anonymous volume with an auto-generated ID:

~~~bash
docker run -d \
  --name app-lab \
  -v /var/lib/app \
  alpine:3.21 sleep 3600
~~~

Anonymous volumes remain separate from the writable layer and can outlive container removal. However, reattaching them cleanly across recreations is awkward because their names are auto-generated. For data meant to persist across deployments, always use named volumes.

### 3.4. Comparing Storage Types

| Storage Type | Who Manages Source? | Lifecycle | Best Use Cases |
|---|---|---|---|
| Writable layer | Docker, tied to container | Same as container | Temporary data, regenerable caches |
| Named volume | Docker volume driver | Independent of container | Databases, uploads, persistent data |
| Anonymous volume | Auto-named by Docker | Independent yet hard to track | Data kept off writable layer without needing a stable name |
| Bind mount | Operator manages host path | Tied to host source | Shared directories, config files, dev environments |

A volume is not automatically a backup. Accidental volume deletion, filesystem corruption, app bugs, or bad writes can still destroy data. Maintain separate backup and restore procedures.

## 4. Mount Targets Shadow Existing Data

### 4.1. Mounts Hide Image Contents

When a volume or bind mount attaches to a path, the mount source appears at `target` and obscures whatever existed at that path inside the image.

Suppose an image includes:

~~~text
/var/lib/app/
└── default-config.json
~~~

If you attach an empty bind mount onto `/var/lib/app`:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/empty-app,target=/var/lib/app \
  my-app:1.0
~~~

the application sees the contents of `/srv/empty-app` at `/var/lib/app`. `default-config.json` inside the image is hidden while the mount is active. It is not deleted from the image; it is simply masked at that target in the running container.

This frequently causes confusion: operators inspect the Dockerfile or image and confirm the file was copied in, yet the app reports the file missing because an empty mount shadowed it.

### 4.2. Empty Volumes Can Be Initialized from Image Contents

Docker has special behavior for volumes: mounting an empty volume onto a container directory containing image files copies those existing image files into the volume by default. You can disable this copying with `volume-nocopy` in `--mount` syntax.

Example:

~~~bash
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app \
  my-app:1.0
~~~

If `app-data` is new and empty, `/var/lib/app` contents from the image are copied into the volume on initialization. From then on, the volume holds its own independent copy. Bind mounts do not perform this automatic copy.

To mount an empty volume without copying image files:

~~~bash
docker run -d \
  --name app-lab \
  --mount type=volume,source=app-data,target=/var/lib/app,volume-nocopy \
  my-app:1.0
~~~

Understand this option before using it. If the app expects seed files from the image, `volume-nocopy` leaves the mount empty.

### 4.3. Empty Bind Mounts Do Not Auto-Copy Image Contents

With bind mounts, Docker never copies image contents into the host source. If `/srv/empty-app` is empty and mounted onto `/var/lib/app`, the app sees an empty host directory at the target.

Depending on syntax and CLI version, a missing source path can either error out or be auto-created as an empty directory; verify sources explicitly beforehand. `--mount type=bind` normally fails if the source is missing, catching path typos earlier than `-v` in many cases.

## 5. Common Wrong-Volume Scenarios

### 5.1. Wrong Mount Target

The app writes to `/var/lib/app`, yet the volume is mounted onto `/data`:

~~~bash
docker run -d \
  --name api \
  --mount type=volume,source=api-data,target=/data \
  my-api:1.0
~~~

The volume does not protect `/var/lib/app`. Writes there still land in the writable layer and vanish when the container is removed.

Always verify the exact path the app uses against `Destination` in mount configuration.

### 5.2. Mounting a Volume Too High in the Parent Tree

Suppose an app keeps configs and runtime data under `/app`, and a volume mounts onto all of `/app`. Image contents under `/app`—including binaries, packages, or app configs—become shadowed.

Mount onto a dedicated data directory like `/var/lib/app` or `/app/data` rather than covering the entire program directory unless intentional.

### 5.3. Mounting an Old Volume or Another Environment's Volume

Volume names can collide across environments or receive different Compose project prefixes. A service might attach a staging volume while an operator inspects a production volume, or vice versa.

Use `docker volume ls`, `docker volume inspect`, and `docker inspect <container>` to identify the exact active volume. Never guess volume names solely from service names.

### 5.4. Bind Mount Pointing to a Different Empty Directory

Hosts often contain lookalike paths:

~~~text
/srv/app/data
/srv/apps/data
/home/deploy/app/data
~~~

A single typo in the source path points the container elsewhere. Writes succeed, yet operators inspect the other directory and believe data disappeared.

Always verify absolute paths, ownership, source contents, and mount destination before deploying.

### 5.5. Relative Paths in Compose

Short-syntax bind mounts can use relative paths:

~~~yaml
services:
  api:
    volumes:
      - ./data:/var/lib/app
~~~

`./data` resolves relative to Compose rules and the config/project directory location. Running Compose from another directory, layering override files, or changing the project directory can change the resolved host path.

Run `docker compose config` to inspect resolved paths and verify the host source directory.

## 6. Inspecting Actual Mounts with `docker inspect`

### 6.1. Reading the `Mounts` List

~~~bash
docker inspect api
~~~

In `Mounts`, pay attention to:

| Field | Meaning |
|---|---|
| `Type` | `volume`, `bind`, `tmpfs`, or corresponding mount type |
| `Name` | Volume name if a Docker volume |
| `Source` | Host path or volume storage path |
| `Destination` | Mount path inside container |
| `Driver` | Volume driver, if applicable |
| `Mode` | Reported mount options |
| `RW` | Whether writes are allowed |
| `Propagation` | Bind-mount propagation policy where applicable |

Print only the mounts list:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

When checking a mount, verify `Source`, `Destination`, `Type`, and `RW` together. A properly named volume attached to the wrong destination still fails to protect application data.

### 6.2. Inspecting Volumes

~~~bash
docker volume ls
docker volume inspect api-data
~~~

`docker volume inspect` reveals name, driver, mountpoint, and metadata. Avoid directly modifying files inside Docker's internal mountpoint directory while a container runs; use containers or supported backup tools to read and write data.

You can inspect volume contents read-only using a temporary container:

~~~bash
docker run --rm \
  --mount type=volume,source=api-data,target=/inspect,readonly \
  alpine:3.21 \
  find /inspect -maxdepth 2 -type f -print
~~~

If the inspection image lacks `find`, use an appropriate tool. Mounting read-only prevents accidentally altering data during diagnostics.

### 6.3. Checking Bind Mount Sources

On a Linux host:

~~~bash
ls -la /srv/app-data
findmnt /srv/app-data
df -h /srv/app-data
~~~

Confirm the source exists, resides on the expected filesystem, and has free space. On Windows/macOS with Docker Desktop, check shared host directories and paths seen by Docker Engine per platform.

### 6.4. Checking Writable Layer Changes with `docker diff`

~~~bash
docker diff api
~~~

`docker diff` lists changes in the container's writable layer:

- `A`: added file or directory.
- `C`: modified file or directory.
- `D`: deleted file or directory.

If data paths such as `/var/lib/app/uploads` show up in `docker diff`, the app wrote into the writable layer rather than a mount. Changes inside volumes or bind mounts do not appear as writable-layer diffs in this way.

`docker diff` is a valuable diagnostic clue, though it does not replace checking `Mounts` and the paths your app uses.

## 7. Diagnosing by Symptom

### 7.1. Data Lost After Recreating the Container

Symptoms:

- Data persisted across stop/start of the old container.
- Data disappeared after removing and recreating the container.
- `docker diff` shows data files created inside the writable layer.
- `Mounts` shows no mount at the data path.

Remediation:

1. Identify the exact path where the app writes data.
2. Run `docker inspect` to confirm no mount exists at that path.
3. If the old container still exists, back up its data before deleting it.
4. Create a named volume or bind mount at the exact target.
5. Restore the data into persistent storage.
6. Test stop/start and container recreation.

### 7.2. Data Exists on Host Yet App Sees an Empty Directory

Cause may be a wrong bind-mount source, a different volume attached to target, or a mount shadowing image contents.

Check:

- `Source` in `docker inspect`.
- Whether `Destination` matches the path the app reads.
- Whether `Source` is the actual directory holding the data.
- Whether the volume is the intended one.
- Whether the mount is read-write.

Do not create test files before confirming the source; test writes can pollute the wrong directory.

### 7.3. App Cannot Find Default Files After Mounting

If files exist in the image yet disappear when running, check for mounts on parent directories or the file's own directory. A mount may be shadowing image contents.

Possible fixes:

- Move the mount to a narrower subdirectory reserved solely for data.
- Seed the volume with required initial contents.
- Have the entrypoint create default directories/files if appropriate.
- Check process UID/GID permissions.
- Use `volume-nocopy` only when you truly want an empty initial volume.

### 7.4. App Writes Successfully Yet Operator Cannot Find Files

With named volumes, data does not necessarily live inside the host's project directory—Docker manages volume locations. With bind mounts, data lives in the specified host source. With the writable layer, data lives inside the container.

Verify mount type and actual source before hunting for files on the host. Never assume container data always sits next to the Dockerfile or Compose file.

### 7.5. New Container Attaches Volume Yet Old Data Does Not Appear

Possibilities:

- New volume name differs from the old one.
- Compose project name changed, altering the volume prefix.
- Volume was recreated empty.
- Service mounts the wrong target path.
- Previous volume was an anonymous volume and was not reattached.
- App writes data to a different path.
- File permissions prevent the app from seeing/reading existing data.

List volumes and compare `Name` in `docker inspect`; never delete old volumes while investigating.

## 8. Docker Compose and Volume Lifecycles

### 8.1. Declaring Named Volumes

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Compose creates or uses a project-scoped volume. The actual name usually includes a project prefix such as `myproject_db-data`, unless `name` or `external` overrides it.

Run `docker compose config` to inspect the resolved config and `docker volume ls` to confirm the actual volume name.

### 8.2. Declaring Bind Mounts

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - type: bind
        source: ./data
        target: /var/lib/app
~~~

The bind mount resolves `./data` relative to the project context. Check resolved paths and confirm the source directory holds expected data.

### 8.3. Anonymous Volumes in Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    volumes:
      - /var/lib/app
~~~

Compose requests a volume at `target` without a name, causing Docker to create an anonymous volume. Across container recreations, anonymous volumes are not reliably reattached like explicitly named volumes. Always declare explicit named volumes for important data.

### 8.4. `docker compose down` vs. `down -v`

Cleanup commands have distinct effects:

| Command | Containers | Named Volumes Declared in Compose | Anonymous Volumes |
|---|---|---|---|
| `docker compose stop` | Stopped | Preserved | Preserved |
| `docker compose down` | Removes Compose-managed containers/networks | Preserved | Usually not removed, yet not guaranteed to reattach on next `up` |
| `docker compose down -v` | Removes containers/networks | Deletes project-declared named volumes, except `external` volumes | Deletes anonymous volumes attached to containers per command scope |
| `docker volume rm NAME` | Leaves containers alone | Deletes specified volume if unused | Applies by volume name |

`docker compose down -v` can wipe database or upload data stored in project-managed volumes. Inspect configs and volumes before running it. `external` volumes are not deleted by Compose `down`.

### 8.5. Project Name Affects Volume Names

Compose usually prefixes volume names with the project name. If the project name changes between deployments, the same `db-data` entry maps to different actual volumes.

Example:

- Project `orders-dev` uses `orders-dev_db-data`.
- Project `orders-prod` uses `orders-prod_db-data`.

Both volumes hold separate data. Running Compose under a different project name starts the app against an empty volume, making operators think old data vanished.

Pin the project name or declare explicit `name`/`external` volumes per operational standards. When using `external` volumes, pre-create and manage them per environment policy.

## 9. Data Recovery Workflow Before Making Changes

### 9.1. Do Not Hastily Delete Containers or Volumes

When suspecting data loss:

1. Halt deployments, prunes, or volume deletions that could destroy data sources.
2. Record container ID, name, image, and creation time.
3. Run `docker inspect` to save `Mounts`, `State`, and configuration.
4. Check `docker diff` for data residing inside the writable layer.
5. List and inspect relevant volumes.
6. Inspect bind-mount sources on the host.
7. Back up any discovered data before altering configs.

If the old container was already deleted, writable-layer-only data is generally unreachable via normal Docker CLI commands. Never poke around storage-driver internals blindly; rely on platform recovery procedures and existing backups.

### 9.2. Backing Up a Named Volume with `tar`

Archive a named volume using a temporary container:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  --mount type=bind,source=/srv/backup,target=/backup \
  alpine:3.21 \
  tar -czf /backup/app-data-$(date +%Y%m%d-%H%M%S).tar.gz -C /data .
~~~

This assumes `/srv/backup` exists on the host and Docker permits mounting it. The archive writes to the `/backup` bind mount while the source volume mounts read-only.

For live databases, copying raw files directly may yield an inconsistent backup. Use the database's native backup tool, or stop/quiesce writes properly before snapshotting.

### 9.3. Backing Up Bind Mounts

With bind mounts, sources live on the host. Use OS backup tools on the source directory, preserving ownership, permissions, ACLs, and extended attributes as needed.

Linux example:

~~~bash
tar --acls --xattrs -czf /srv/backup/app-data.tar.gz -C /srv/app-data .
~~~

Check disk space, permissions, and archive readability before altering the source. For continuously written data, use snapshots or consistent backup tools.

### 9.4. Restoring into a Named Volume

Create the target volume if needed:

~~~bash
docker volume create app-data-restored
~~~

Extract the archive into the volume:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data-restored,target=/data \
  --mount type=bind,source=/srv/backup,target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar -xzf /backup/app-data.tar.gz -C /data'
~~~

After restoring, verify files, owners, permissions, and app reads/writes before routing traffic. Never overwrite a production volume without a verified backup and rollback plan.

## 10. Access Permissions and Read-Only Mounts

### 10.1. Mounts Can Disallow Writes

A volume or bind mount may be attached read-only. The app can read yet cannot write. In `docker inspect`, `RW` shows whether writes are allowed.

Example:

~~~bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'touch /data/test.txt'
~~~

File creation fails because the mount is read-only. This is not a writable-layer bug; the mount replaced that path in read-only mode.

### 10.2. UID/GID and Filesystem Permissions

Volumes can hold files created by another user. If the app runs as UID `10001` while files belong to `root` without read/write permissions for `10001`, the app can fail with `permission denied` or skip data.

Check:

~~~bash
docker exec api id
docker exec api ls -lan /var/lib/app
~~~

With minimal images, inspect via a debug container mounting the volume read-only or supported host tools. Run `chown` only after confirming the right volume, data, and app requirements.

### 10.3. SELinux and Mount Labels

On SELinux hosts, bind mounts may require appropriate labels (`z` or `Z` in volume syntax). Misconfiguration causes access denials even when Unix permissions look valid.

Never disable SELinux as a temporary fix. Check audit logs and apply the right label based on container sharing rules.

## 11. Designing Persistent Storage

### 11.1. Identifying Which Data Must Persist

Classify data by lifecycle:

| Data Category | Examples | Appropriate Location |
|---|---|---|
| Application code & dependencies | Binaries, packages, libraries | Image |
| Non-sensitive config | Default config files | Image or config mount |
| Runtime secrets | Passwords, tokens, private keys | Secret manager / secret mount |
| Business data | Databases, uploads, documents | Named volume, storage service, or external DB |
| Regenerable caches | Response caches, temp files | Writable layer or ephemeral volume per load |
| Logs | Application logs | `stdout`/`stderr` and centralized logging |
| Backups | Archives, snapshots | Independent backup storage |

Never keep sole business data in the writable layer or baked inside images. Images must remain replaceable; data needs an independent lifecycle and backup policy.

### 11.2. Mounting the Exact Data Directory

Application docs should clearly define data directories. Example:

~~~dockerfile
ENV APP_DATA_DIR=/var/lib/orders
VOLUME ["/var/lib/orders"]
~~~

`VOLUME` in a Dockerfile creates metadata for a default mount point. It does not create backups or ensure data uses a stably named volume across all invocations. Always declare named volumes explicitly in Compose or CLI deployments.

### 11.3. Using Named Volumes for Persistent Data

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      APP_DATA_DIR: /var/lib/app
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

The logical name `app-data` makes intent explicit. The physical volume name may include a project prefix. Manage project names and volume lifecycles so subsequent deployments reattach the exact same volume.

### 11.4. Separating Data Mounts from Application Directories

Avoid mounting volumes onto `/`, `/app`, or directories containing binaries and dependencies without clear intent. Prefer dedicated data targets like `/var/lib/app`, `/var/log/app`, or `/app/data`.

Separating paths prevents shadowing program files and lowers the risk of accidental writes into the writable layer.

## 12. Observing and Testing Data Lifecycles

### 12.1. Pre-Deployment Verification

~~~bash
docker compose config
docker compose ps
docker inspect api --format '{{json .Mounts}}'
docker volume ls
~~~

Verify:

- Volume or bind-mount source is correct.
- Destination matches the path the app reads/writes.
- Mount permits writes where needed.
- Project name and volume name match the environment.
- No parent mount shadows required app files.

### 12.2. Testing Stop/Start and Recreation

Use dummy data in a lab environment:

~~~bash
docker compose up -d
docker compose exec api sh -c 'mkdir -p /var/lib/app && echo sample > /var/lib/app/check.txt'
docker compose stop api
docker compose start api
docker compose exec api cat /var/lib/app/check.txt
~~~

To confirm survival across recreation in a lab:

~~~bash
docker compose up -d --force-recreate api
docker compose exec api cat /var/lib/app/check.txt
~~~

Expected result: the file persists when stored on a proper named volume or bind mount. If stored only in the writable layer, it disappears on recreate.

### 12.3. Testing Mount Targets

To detect shadowed data:

1. Check whether the image includes default files at `target`.
2. Run a container without mounts and confirm the files.
3. Run a container with an empty mount at `target`.
4. Compare visible contents inside the container.
5. Inspect `Source` and `Destination` with `docker inspect`.
6. Confirm volume-copy vs. bind-mount behavior per mount type.

Perform these checks in a lab; never alter production mounts without a backup plan.

### 12.4. Monitoring Disk Usage

~~~bash
docker system df -v
docker volume ls
docker volume inspect app-data
df -h
~~~

`docker system df -v` shows Docker storage consumption across images, containers, and volumes (version-dependent). `df -h` on the host checks underlying filesystem capacity. Even a properly mounted volume cannot accept writes if its host filesystem is full.

## 13. Missing-Data Incident Workflow

Follow this order:

1. **Pinpoint timing:** did data vanish after stop, restart, remove, recreate, or a Compose project change?
2. **Identify write path:** check app configuration for the actual data directory.
3. **Check container lifecycle:** determine whether the old container still exists or was removed.
4. **Inspect `Mounts`:** check `Type`, `Source`, `Destination`, `RW`, and `Name`.
5. **Check writable layer:** run `docker diff` if the old container still exists.
6. **Check volumes:** list volumes, inspect volumes, and verify project prefixes.
7. **Check bind sources:** verify host paths, filesystems, and contents.
8. **Check for shadowed mounts:** compare image contents with mount target contents.
9. **Back up before fixing:** archive any recovered data while preserving originals.
10. **Fix configuration:** attach the right volume to the right target and adjust permissions if needed.
11. **Restore data:** copy data into the target volume or reattach the verified old volume.
12. **Test recreation:** confirm data survives container lifecycles.
13. **Document changes:** update configs, backup policies, and runbooks.

Common investigation commands:

~~~bash
docker ps -a
docker inspect api --format '{{json .Mounts}}'
docker diff api
docker volume ls
docker volume inspect app-data
docker compose config
docker system df -v
~~~

If the old container was deleted without a volume or bind mount, writable-layer data is normally unrecoverable via the Docker CLI. Focus on backups, snapshots, or supported storage recovery; avoid directly editing storage-driver metadata.

## 14. Common Errors and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Data lost after recreate | Data lived only in writable layer | Attach named volume/bind mount at right target |
| Survives stop/start, lost on remove | Confused container lifecycle with volume lifecycle | Decouple data from writable layer |
| Default files vanish after mounting | Mount target shadows image contents | Narrow target path or seed volume |
| App writes fine yet host shows nothing | Writing to writable layer or named volume | Check `Mounts` and storage type |
| New volume appears empty | Different volume name or changed project prefix | Inspect to locate the original volume |
| Data lands in wrong directory | Bad bind source or Compose relative path | Check `docker compose config` and `Source` |
| App reports `permission denied` | Mismatched UID/GID or mount label | Check owner, mode, and SELinux label |
| Volume unwritable | Read-only mount or full filesystem | Check `RW` and disk space |
| `docker compose down -v` wiped data | Command deleted project named volumes | Restore from backup and adjust cleanup process |
| Anonymous volume not reattached | No stable name to reference | Use named volumes for persistent data |
| Right volume name yet old data missing | Wrong destination or parent mount shadows data | Cross-check `Source`/`Destination` and app paths |
| Image has file yet container misses it | Volume or bind mount masks directory | Check mounts and source contents |

## 15. Container Data Protection Checklist

Before deploying, verify:

- Separated temporary data from data requiring persistence.
- Databases, uploads, and business data are not kept solely in the writable layer.
- Named volumes are used for data reattached across recreations.
- Bind-mount sources use verified host paths.
- `Destination` matches the exact path the app reads and writes.
- Volumes do not unintentionally cover broad application directories.
- Understand how mount targets shadow image contents.
- Accounted for empty-volume initialization copying and `volume-nocopy`.
- Compose project names and volume names remain stable across deployments.
- Never run `docker compose down -v` without verifying which data will be deleted.
- UID/GID permissions, read-only flags, and SELinux labels are aligned.
- Backups exist and restore procedures are tested.
- Tested persistence across stop/start, recreate, and image upgrades.
- Have a documented workflow for locating writable layers, volumes, and bind sources during incidents.

## 16. Conclusion

Data written to the writable layer shares the container's lifecycle—surviving stop/start of the same container yet disappearing upon removal and recreation. Named volumes and bind mounts decouple data from the writable layer so it persists across recreations when the right source and target are attached.

Mounting onto a path hides image contents at that path. Empty volumes initialize by copying existing image directory contents by default, whereas empty bind mounts do not copy image data. Wrong targets, wrong sources, changed project names, or unmanaged anonymous volumes all cause applications to see a different dataset than operators expect.

When data appears lost, preserve existing containers and volumes, inspect `Mounts` via `docker inspect`, run `docker diff` for writable-layer writes, check volumes and bind sources, and back up before making changes. Using explicit named volumes, targeting exact data directories, testing recreations, and maintaining verified backups keep application data durable across the container lifecycle.
