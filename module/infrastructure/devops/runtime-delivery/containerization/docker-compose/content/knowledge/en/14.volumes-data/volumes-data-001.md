# Distinguishing Container Writable Layer Data from Persistent Storage

> **Chapter:** Volumes and Data  
> **Module:** DEVOPS_DOCKER_COMPOSE — Use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration testing stacks.

An application may write files successfully inside a container, yet after you run `docker compose up --force-recreate`, upgrade an image, or run `docker compose down`, those files suddenly disappear. Conversely, removing a PostgreSQL container does not necessarily delete the database because the data may still reside in a **named volume**. These two seemingly opposite behaviors are simply the result of data being written to **storage layers with different lifecycles**.

Docker Compose manages **containers** and how **storage** is attached to them, but it does not automatically turn every filesystem path into persistent storage. To operate APIs, databases, queues, workers, test runners, and integration jobs safely, you need to distinguish a container's **writable layer**, **named volumes**, **bind mounts**, **anonymous volumes**, and **tmpfs**; and understand the exact behavior of `start`, `restart`, `up`, `down`, and `down --volumes`.

This lesson uses a small self-contained stack to observe these differences, then connects them to backups, image upgrades, file permissions, and data-deletion risks.

## 1. Objectives and Prerequisites

After completing this lesson, you will be able to:

1. Explain that an image consists of read-only filesystem layers while a container has its own **writable layer** (container writable layer).
2. Predict which data survives **stop/start**, **restart**, **recreate**, **down**, and **down -v**.
3. Distinguish named volumes, anonymous volumes, bind mounts, and tmpfs by declaration syntax, sharing scope, and lifecycle.
4. Use Compose to mount data at the right path, understanding what happens when a mount hides existing content and when an empty volume is populated.
5. Inspect container mounts and volumes using `docker inspect` and `docker volume inspect` without guessing where the actual data lives.
6. Build a lab to verify data loss in the writable layer and persistence in a named volume/bind mount.
7. Choose storage options for databases, source code, caches, artifacts, and secrets; and know when a consistent backup is required.

**Prerequisites:** Docker Engine or Docker Desktop running, with Docker Compose V2 available:

```bash
docker compose version
docker version
```

`docker version` must show both Client and Server. The lab uses the Linux container `alpine:3.20` and requires no real data. If the image is not cached locally, the first run may require Internet access to pull it.

## 2. Filesystem Model: Images, Writable Layers, and Mount Points

### 2.1. Images Are Typically Immutable; Containers Have Separate Writable Layers

An image is built from a Dockerfile and build steps, carrying filesystem layers along with execution metadata. When Docker creates a container from an image, Docker provides a **dedicated writable layer for the container** on top of the read-only image layers. The application sees a unified filesystem, so it can read files from the image and create or modify files in permitted locations.

```text
Image: read-only layers
  +-------------------------+
  | base OS, runtime        |
  | libraries, built source |
  +-------------------------+
              |
              v
Container A                            Container B
  +-------------------------+            +-------------------------+
  | writable layer A        |            | writable layer B        |
  | /tmp/a.txt              |            | /tmp/b.txt              |
  +-------------------------+            +-------------------------+
  | image layers (read)     |            | image layers (read)     |
  +-------------------------+            +-------------------------+

  /data ------> named volume X <------ /data
                   (separate resource)
```

Two containers can use the **same image** without **automatically sharing a writable layer**. If a process in Container A writes `/tmp/a.txt` and there is no mount at `/tmp`, Container B will not see that file just because they use the same image.

On Linux, Docker commonly uses layered filesystem mechanisms (such as overlay/copy-on-write), though driver details may vary by Docker Engine and platform. What matters is: **the writable layer belongs to one specific container**.

### 2.2. Mounts Change Where Data Is Actually Stored

Suppose a service has:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

If the application writes `/var/lib/app/state.json`, the data resides in **volume `app_data`** rather than the container's writable layer, because that path is mounted. The same container can write `/tmp/request.log` into the writable layer if `/tmp` has no mount.

You cannot conclude whether an "in-container path" is temporary or persistent purely from the path name. **You must inspect the container's effective mounts.**

### 2.3. Persistence Does Not Mean Complete Safety

Named volumes and bind mounts have lifecycles **decoupled from the container**, allowing data to survive container replacement. However, they do not guarantee:

- That data is backed up, encrypted, or recoverable after disk failure.
- That data is consistent while the application is writing continuously.
- That file permissions are already aligned between the host and the container.
- That data automatically moves to another host when you switch to a different daemon.
- That data cannot be deleted; `docker compose down -v` and manual removal commands can still destroy it.

**Persistence** answers "does data survive container replacement?"; **backup/restore** answers "can we recover when data or infrastructure fails?". These are two distinct requirements.

## 3. Five Storage Types to Distinguish

| Storage type | Location/management | When container is removed | Use cases |
|---|---|---|---|
| **Writable layer** | Belongs to one container, managed by Docker with the container | **Lost** when container is removed/recreated | Temporary files within container lifecycle, changes not meant to be kept |
| **Named volume** | Managed by Docker, has a stable logical name | **Retained** unless volume is explicitly removed | Database data, application state, shared data |
| **Anonymous volume** | Managed by Docker, assigned a random name/ID | May still exist, but hard to reference again; lifecycle depends on specific operation | Unnamed temporary mounts, cases where image declares `VOLUME` |
| **Bind mount** | Path on the Docker/daemon host or corresponding host-sharing mechanism | **Retained** at the host source path | Development source code, config files, and artifacts needed on the host |
| **tmpfs** | Temporary in-memory/kernel mount on supported Linux runtimes | **Lost** when mount/container stops | Very ephemeral data that should not be written to the on-disk writable layer |

These concepts do not by themselves dictate **access permissions**. A volume may be mounted by one container, multiple containers, or mounted read-only. A bind mount can be modified from both the host and the container. Nor does tmpfs automatically become a completely secure secret store; environments with swap or specific kernel policies must be evaluated.

### 3.1. Writable Layer

Requires no extra Compose configuration:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

Running `docker compose exec worker sh -c 'echo sample > /tmp/job.txt'` writes to the container's filesystem, provided `/tmp` is not separately mounted. That file **survives stop/start of the same container**, but is **lost when the container is removed**.

Why not store a database in the writable layer?

- Changing the image or recreating the service can lose all unmounted changes.
- Data is tied to a specific container identity, making it hard to move and recover.
- Write-heavy workloads in the writable layer may be less suitable in terms of I/O or management than a volume, depending on the storage driver.
- Backups from a specific container are easily missed when the container is replaced.

### 3.2. Named Volume

```yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: "chi-la-gia-tri-minh-hoa"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

This is an example of volume syntax for a specific PostgreSQL image, **not a complete production database configuration**. Do not use illustrative passwords in real environments; prefer appropriate secret management.

Compose creates/locates a volume with the logical name `db_data`. In a typical project, the actual resource name is usually **prefixed with the project name** (for example `myproject_db_data`) to avoid collisions across projects. Other containers can mount that volume with appropriate configuration. When the database container is recreated, the data in the volume can still be reattached.

### 3.3. Bind Mount

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./source:/workspace
```

`./source` is the **source directory on the host/daemon context**, while `/workspace` is the path inside the container. On Docker Desktop, host paths are provided via the file-sharing layer with the Linux VM; on a remote Docker context, you must check where the Docker daemon runs and its path-access constraints.

Bind mounts are typically well suited when you want to edit source code on the host and observe changes immediately in the container. However:

- The container can modify or delete host files if the mount is writable.
- Ownership/UID/GID and file-sharing behavior on macOS/Windows may differ from native Linux.
- Files changed on the host are not "packaged into the image".
- Using a bind mount for database data requires carefully evaluating permissions, filesystem behavior, and platform performance; it is not inherently better than a named volume.

### 3.4. Anonymous Volume

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - /cache
```

Only the **target** path `/cache` is specified, with no source name: Docker creates an **anonymous volume**. The volume is not part of the writable layer, but because it has no stable logical name in Compose, managing and reusing it is harder than with a named volume.

An anonymous volume usually **survives stop/start** of the container. During some recreate workflows orchestrated by `docker compose up`, Compose may reuse the previous container's anonymous volume; `docker compose up -V` or `--renew-anon-volumes` requests creating a fresh anonymous volume. After `docker compose down`, old anonymous volumes may remain on the host, **but are not automatically reattached** on the next `up` because they lack a stable logical name.

Some images also declare `VOLUME` in their Dockerfile, which can cause Docker to create a mount automatically when a container is created. Therefore, inspect `docker inspect` to see actual mounts rather than looking only at the Compose file.

### 3.5. tmpfs

Example on environments supporting **Linux containers**:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    tmpfs:
      - /scratch
```

`tmpfs` is temporary storage, unsuitable for retaining data after a container stops. It can be useful for sensitive temporary files or fast scratch writes when configured properly, but it is not a backup solution and does not guarantee data never touches swap on every system.

`tmpfs` capabilities and syntax depend on the platform/container OS. On Windows containers or specialized environments, verify support before using it.

## 4. Lifecycle Matrix: What Survives Which Command?

Suppose a container holds three files: `/tmp/layer.txt` in the writable layer, `/data/volume.txt` on a named volume, and `/host-data/bind.txt` on a bind mount.

| Action | Container writable layer | Named volume | Bind mount |
|---|---|---|---|
| `docker compose stop` then `start` same container | **Retained** | **Retained** | **Retained** |
| `docker compose restart` same container | **Retained** | **Retained** | **Retained** |
| `docker compose up -d --force-recreate` | **Lost** old container writable layer | **Retained**, remounted | **Retained**, same host path |
| `docker compose down` then `up` | **Lost** because container is removed | **Retained** by default | **Retained** |
| `docker compose down --volumes` / `down -v` | **Lost** | **Removed** if it is a project volume within command scope; external volumes are not removed | **Does not delete host path contents** |
| Host/disk holding data fails or user deletes file | No recovery guarantee | No recovery guarantee | No recovery guarantee |

**Notes on the table:**

- `start`/`restart` reuses the **existing container**; `recreate` creates a **new container** with a new writable layer.
- `up -d` does not always recreate. Compose usually keeps an existing container if it detects no changes requiring recreation; when config or image changes, Compose may recreate it.
- `down -v` can remove **named volumes declared in the project's `volumes` section** and **anonymous volumes attached to containers removed by Compose**. Volumes with `external: true` are not removed by Compose this way. This data may be unrecoverable without a backup.
- A bind mount can still have its contents modified while the container is running; `down` is not a mechanism for restoring host files.
- `tmpfs` does not appear in the three columns above because its data **does not persist when the container stops**, even across `stop`/`start` of the same container.

### 4.1. Why Does Data in the Writable Layer Survive `restart`?

`docker compose restart` stops and restarts the **same container**; changes in the writable layer are not cleared. This is why testing only with `restart` can **mislead** you into thinking data is "persistent". You must also test when the container is **recreated**.

### 4.2. Why Can Changing the Image Cause Data Loss?

When a service is recreated from a new image, the new container gets new image layers and a new writable layer. Content written to the old writable layer **is not automatically transferred to the new container**. Only properly declared mounts (such as a named volume at the path the database actually uses) preserve data across this recreation.

### 4.3. `run --rm` Follows the Same Principle

`docker compose run --rm SERVICE COMMAND` creates a one-off container and removes it once the command finishes. Files created in the one-off writable layer are normally lost; files written to a shared named volume/bind mount **remain**. Therefore, `--rm` does not mean "all changes are rolled back".

In a stack with PostgreSQL, a migration job executed via `run --rm` can still modify the real DB's schema and data, even though the migration container is removed afterward.

## 5. Mount Syntax in Compose: Short and Long Syntax

### 5.1. Short Syntax

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
      - ./config:/config:ro

volumes:
  app_data: {}
```

Explanation:

- `app_data:/data`: named volume with logical source name `app_data`, target `/data`.
- `./config:/config:ro`: relative host-path bind mount, mounted **read-only** inside the container.
- `:ro` prevents the container from modifying contents through that mount via normal filesystem operations, but it is not encryption, read restriction, or secret masking.
- `/cache` alone in the `volumes` list can specify an anonymous volume.

For bind mounts, a relative host path such as `./config` is resolved according to Compose rules (typically relative to the directory containing the Compose file or base file when multiple `-f` files are used), **which is distinct from paths inside the container**. When running Docker Compose from elsewhere or against a remote daemon, verify that the path is supported.

### 5.2. Long Syntax

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: false
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data: {}
```

Long syntax explicitly specifies `type`, `source`, `target`, and options. `bind.create_host_path: false` requires the bind-mount source to already exist instead of letting Compose create a new directory on a typo. For production configurations, this is a good safeguard to catch wrong host paths early.

If an application needs to write to a mount, `read_only: true` on that mount blocks normal writes; you must design a separate writable path. Do not mount the entire DB data directory read-only when the database needs to write.

### 5.3. Volume Identification and Sharing

```yaml
volumes:
  app_data: {}
```

Creates a project-managed volume. If multiple services specify `- app_data:/data`, they can **read/write the same data**, but sharing files does not mean the application is safe when multiple processes concurrently modify a database or file. Proper locking, transactions, or a reader/writer model is required.

To use an existing volume created and managed outside Compose:

```yaml
volumes:
  shared_backup:
    external: true
```

Compose expects that resource to **already exist**, will not create it, and will not remove it on `down -v`. Volume names, permissions, and lifecycle must be managed outside the project. Do not add `external: true` for a volume that does not exist yet and expect Compose to initialize it.

## 6. Mounts Can Hide Existing Content in the Image

### 6.1. Bind Mounts Hide Content Under the Mount Point

Suppose an image contains `/app/default.conf`, and you mount an empty host directory onto `/app`:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./empty-dir:/app
```

`/app/default.conf` from the image may **no longer be visible** inside the running container because the `/app` mount hides that directory. It has not necessarily been deleted from the image; you are observing the filesystem mounted over that path.

This is a very common pitfall when mounting `./source:/app` in development: the image already installed dependencies under `/app/node_modules`, yet the host bind mount masks that directory, causing the app to report missing packages.

**How to handle it:** Only mount the exact source subdirectory needed for live editing, change where dependencies are installed, or use a separate volume for data that should be preserved depending on the application structure. Do not delete host data to "try to clear the error".

### 6.2. An Empty Named Volume Can Be Populated from the Image

With a **new, empty volume** mounted to a path that already has data in the image, Docker normally **copies existing content** from that image path into the volume on first mount (the default behavior for volumes). Afterward, the data in the volume exists independently and will mask the image's content at the same path.

This has two consequences:

1. Some applications are designed to seed default data into a volume on the first run.
2. When upgrading the image, new default files at the mounted path **do not automatically replace** old content in a volume that already holds data.

When you need to disable copy-up behavior for a volume, Compose provides an option:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
        volume:
          nocopy: true

volumes:
  app_data: {}
```

`nocopy: true` is appropriate when you want the volume to start empty and have the application initialize its data explicitly. Do not toggle `nocopy` casually on a database that already has data without understanding its actual data paths.

### 6.3. Do Not Confuse Image Updates with Database Migrations

A new container from a new image does not automatically migrate schemas or convert data in a named volume. For PostgreSQL, MySQL, Redis, and other stateful engines, **version upgrades** may require a dedicated backup/migration procedure. The fact that the volume still exists does not guarantee the new database version can read the old data.

## 7. Hands-On Lab: Proving the Writable Layer Is Lost After Recreate

This lab uses only illustrative text files—no databases, secrets, or real data to keep. You will observe the difference between:

- `/tmp/layer.txt` — the container's **writable layer**.
- `/data/named.txt` — a **named volume** managed by Compose.
- `/host-data/bind.txt` — a **bind mount** from a host directory.
- `/scratch/tmpfs.txt` — **tmpfs**, only on Linux containers where supported.

### 7.1. Prepare the Directory

Create a dedicated directory `compose-persistence-lab`, containing `host-data`. On Bash:

```bash
mkdir -p compose-persistence-lab/host-data
cd compose-persistence-lab
```

On PowerShell, you can create the equivalent directory with `New-Item -ItemType Directory -Force compose-persistence-lab/host-data`, then `Set-Location compose-persistence-lab`.

Result:

```text
compose-persistence-lab/
  compose.yaml
  host-data/
```

The `host-data` directory is initially empty. Do not create the lab inside a directory containing production data.

### 7.2. Create `compose.yaml`

```yaml
name: compose-persistence-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - lab_data:/data
      - ./host-data:/host-data
    tmpfs:
      - /scratch

volumes:
  lab_data: {}
```

In this configuration:

- `sleep 3600` keeps the container running long enough to execute `exec` commands; after about an hour the process may exit—run `up -d` again if needed.
- `lab_data` is a named volume **independent** of the writable layer lifecycle.
- `./host-data` is a bind mount whose data can be observed directly on the host machine.
- `/scratch` is a tmpfs mount for Linux containers where supported. If the daemon reports that tmpfs mode is unsupported, remove the `tmpfs` field and perform the lab using the remaining three paths.

### 7.3. Start and Inspect the Container

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose ps -q app
```

Note the container ID returned by `docker compose ps -q app`. When recreated, the ID will change. The following commands use `sh`/`printf` built into Alpine and invoke `docker compose exec -T` to run without an interactive TTY.

### 7.4. Write to All Four Locations at Once

```bash
docker compose exec -T app sh -c '
  printf "writable layer\n" > /tmp/layer.txt
  printf "named volume\n" > /data/named.txt
  printf "bind mount\n" > /host-data/bind.txt
  printf "tmpfs\n" > /scratch/tmpfs.txt
'
```

This is dummy content containing no passwords or sensitive information. Verify the files exist:

```bash
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

Expected: all four report `present`. On the host, open `host-data/bind.txt` to confirm the bind mount wrote the file to the host; there is no need to run `docker cp`.

### 7.5. Stop and Start the **Same Container**

```bash
docker compose stop app
docker compose start app
docker compose ps -q app
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

Expected:

| Path | After stop/start of same container | Explanation |
|---|---|---|
| `/tmp/layer.txt` | **present** | Writable layer of the old container remains intact |
| `/data/named.txt` | **present** | Named volume is reattached |
| `/host-data/bind.txt` | **present** | File still resides on the host |
| `/scratch/tmpfs.txt` | **missing** | tmpfs contents do not survive stop/start |

The container ID is expected to remain the same as in step 7.3, since no recreation occurred. If using a non-Linux container environment or if tmpfs was removed from the config, skip checking `/scratch`.

### 7.6. Intentionally **Recreate** the Container Without Removing Volumes

```bash
docker compose up -d --force-recreate app
docker compose ps -q app
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

This time the container ID changes. Expected:

| Path | After recreate | Why |
|---|---|---|
| `/tmp/layer.txt` | **missing** | New container has a new writable layer |
| `/data/named.txt` | **present** | Old named volume is reused |
| `/host-data/bind.txt` | **present** | Bind mount still points to the host directory |
| `/scratch/tmpfs.txt` | **missing** | Fresh tmpfs without old files |

This is the **core experiment** of the lesson: stop/start does not lose the writable layer, whereas **recreate does**. Testing only with container restarts is insufficient to verify whether data is persisted.

### 7.7. `down` Then `up` Again: Volume Still Remains

```bash
docker compose down
docker compose up -d app
docker compose exec -T app sh -c '
  test ! -e /tmp/layer.txt && echo "layer: absent"
  test -f /data/named.txt && echo "named: present"
  test -f /host-data/bind.txt && echo "bind: present"
'
```

After `down`, the old container is removed; `up` creates a new container. The named volume and bind mount still keep their files. Do not confuse `down` with `down -v`.

### 7.8. Clean Up Resources Without Accidentally Deleting Data

```bash
docker compose down
```

This command stops and removes project-managed containers and networks; the lab's named volume still exists. The host file `host-data/bind.txt` also remains. The pulled Alpine image may remain cached by Docker.

**Do not automatically run `docker compose down -v`** in this example if you want to keep the volume for further inspection. If your goal is to clean up the lab volume, only do so after verifying the exact project, confirming data is backed up or disposable, and understanding the deletion effect of `-v`. Never make this volume-deletion habit a reflex on stacks with databases.

## 8. Inspecting Effective Mounts and Volumes

The Compose file expresses **configuration intent**. To know which mounts a container actually has, inspect the container after creation. During the lab, run:

```bash
docker compose ps -q app
```

Replace `CONTAINER_ID` in the next command with the actual ID returned:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

The JSON output can be long; focus on these attributes:

| Mount attribute | Meaning |
|---|---|
| `Type` | `volume`, `bind`, or `tmpfs` depending on mount type |
| `Name` | Docker-managed volume name (if it is a volume) |
| `Source` | Source location known to the daemon; for bind mounts, typically the host path |
| `Destination` | Mount path inside the container |
| `RW` | Whether the mount is writable through the mount mechanism |

To list volumes:

```bash
docker volume ls
docker compose config --volumes
```

`docker compose config --volumes` lists the **logical volume names in the Compose model**, whereas `docker volume ls` lists volumes on the Docker Engine. In many cases, Compose-created volumes have actual names prefixed with the project name, such as `compose-persistence-lab_lab_data`.

You can inspect a volume using its actual name from `docker volume ls`:

```bash
docker volume inspect VOLUME_NAME
```

`Mountpoint` is the data location from the Docker daemon's perspective. **Do not manually edit the Mountpoint directory directly** while the engine or database is running. On Docker Desktop, `Mountpoint` may reside inside the Linux VM; that path is **not necessarily** directly accessible from the Windows/macOS file manager.

### 8.1. Ask the Right Question: "Where Is the Data Located?"

```text
File written by application: /var/lib/app/state.db
               |
               v
Is any mount covering that path?
   |
   +-- No --> container writable layer (not persistent on recreate)
   |
   +-- Yes
         |
         +-- Type=volume --> data on Docker-managed volume
         |
         +-- Type=bind   --> data on host path
         |
         +-- Type=tmpfs  --> temporary data scoped to mount lifecycle
```

A mount at `/var/lib/app` also covers subpaths such as `/var/lib/app/data/file.db`. When diagnosing, examine **the nearest mount path covering the file in question**, rather than only looking for a mount matching the exact full path string.

## 9. Database Data and Dangerous Misconceptions

### 9.1. "The Container Restarted Fine, So the Data Is Persistent"

False. Restarting the **same container** preserves the writable layer. An API storing uploads in `/app/uploads` without a mount can survive hundreds of restarts and still lose all data when recreated from a new image.

The solution is to identify the application's **actual write path** and mount a volume or bind mount there, then test recreating the container. Do not mount an arbitrary path like `/data` if the application actually writes to `/var/lib/postgresql/data`.

### 9.2. "Having a Volume Means the Database Needs No Backup"

False. Named volumes preserve data across container replacements, yet a database can still get corrupted, an application can accidentally drop tables, or the host can lose a disk. For PostgreSQL/MySQL or similar database engines:

- Use engine-supported **logical/physical backup** mechanisms and verify consistency.
- Do not assume live-copying the database directory while the DB is actively writing yields a consistent backup.
- Periodically **test restoring** backups into an isolated environment instead of merely checking that a backup file exists.
- Store backups with proper retention and access policies, not solely inside the same volume as the live data.

**Volumes do not replace transactional consistency, replication, backups, or disaster recovery.**

### 9.3. "Bind Mounts Are Always More Convenient Than Volumes"

Not necessarily. Bind mounts are great for live-editing source code, but carry permission risks, host-path dependencies, and performance/file-sharing differences between Linux and Docker Desktop. Named volumes are usually better suited for application data or databases managed by Docker on a single host, whereas bind mounts fit cases needing explicit interaction with host files.

For multi-host deployments, neither local named volumes nor host-local bind mounts **automatically share data across hosts**. If workloads must move between hosts, you must design an appropriate storage driver, volume backend, backup/restore workflow, or distributed data solution.

### 9.4. "A Read-Only Mount Cannot Lose Data"

`:ro` prevents the container from writing through that mount via normal access paths, yet a user on the host or another container/service with write access can still modify the data. Even deleting the volume can still destroy data if someone holds Docker administrative privileges. Combine permissions, daemon access control, backups, and monitoring.

### 9.5. "Anonymous Volumes Are Temporary, So `down` Cleans Them Up Completely"

Not guaranteed. Anonymous volumes can remain after `down` and consume disk space, even though new containers will not automatically reattach them. `docker volume ls` may accumulate many unnamed/random-ID volumes. Do not run prune on a shared host without checking which volumes other projects are using.

## 10. Data, Security, and File Permissions

### 10.1. UID/GID and Mount Permissions

A container running as a non-root user may fail to write to a bind mount or named volume if ownership or file permissions do not match. In Linux containers, numeric **UID/GID** usually matters more than user names.

Example of a service running with a specific UID/GID:

```yaml
services:
  worker:
    image: alpine:3.20
    user: "1000:1000"
    command: ["sleep", "3600"]
    volumes:
      - worker_data:/data

volumes:
  worker_data: {}
```

If the mount has an owner or permissions that deny writes to UID 1000, the app may fail with `permission denied`. Do not fix this with `chmod -R 777` or by running all production containers as root without assessing the consequences. Check the owner, group, process user, and the corresponding Docker Desktop/rootless behavior.

### 10.2. Volumes and Bind Mounts Do Not Automatically Hide Secrets

If you bind-mount a host directory containing `.env`, SSH keys, or credentials into a container, processes with read permissions can access them. Do not mount an entire home directory or secret-containing folder just to simplify development. For runtime sensitive data, consider Compose secrets and an appropriate secret store instead of storing them in source or broad bind mounts.

### 10.3. Multiple Containers Sharing One Volume

For example, an API and a worker both mounting `uploads:/uploads` can see the same files. However, if both update the same JSON file or SQLite database concurrently, you must understand file locking, transactions, and concurrency. **Volumes only share bytes; they do not automatically provide application-level synchronization.**

## 11. Storage Selection by Data Type

| Data type | Typical suitable choice | Operational notes |
|---|---|---|
| Source code for live editing in development | Host bind mount | Manage UID/GID and avoid masking image dependencies/files |
| PostgreSQL/MySQL data in single-host Compose | Named volume or well-designed storage backend | Exact path, consistent backup/restore, engine upgrade path |
| Uploaded files that must survive deployments | Named volume or external storage (object storage) | Never store in the API container's writable layer |
| Logs/traces sent to observability systems | STDOUT/STDERR and log collector; volume only for specific needs | Avoid sensitive logs or unbounded disk growth |
| Recomputable cache | Writable layer, tmpfs, or volume depending on size/lifecycle | Losing cache must not lose business data; avoid filling disk |
| Temporary request-processing files | Writable layer or tmpfs | Bound size; know when files are cleaned up |
| Artifacts needed back on host/CI | Bind mount or explicit artifact export | Clear write permissions and output path |
| Runtime secrets | Compose secrets/secret store where supported | Avoid baking into images and broad mounts |
| Data shared across multiple hosts | Storage/data service designed for multi-host | Local named volumes do not move across hosts automatically |

**Practical pattern:** A development stack might use a bind mount for API source code, a named volume for the database, tmpfs for temporary files, and the default network for service-to-service communication. Healthchecks and `depends_on` help coordinate service readiness, but they do not determine where data is stored.

## 12. Symptom-Based Troubleshooting

| Symptom | Likely cause | How to check/fix |
|---|---|---|
| File survives `restart` but disappears after `up --force-recreate` | File is in the writable layer with no covering mount | Check `docker inspect .Mounts`, mount the correct data path |
| `down` then `up` loses DB | DB wrote to writable layer or an anonymous volume was not reattached | Verify data path, declared `volumes`, and actual volume |
| `down -v` lost data | Project volumes were intentionally removed | Stop further writes, execute restore procedure if backups exist |
| Image files vanish after mounting `./source:/app` | Bind mount hides directory inside image | Inspect mount path and contents, adjust mount paths |
| New image still shows old default files | Old named volume masks files from new image | Plan migration/upgrade, do not delete volumes arbitrarily |
| Container reports `permission denied` writing `/data` | UID/GID/mount owner or read-only mount | Check app user, `RW`, and permissions |
| Container files not visible on host | Stored in named volume/writable layer, or bound to a different host path | Check `docker inspect` `Type`/`Source`/`Destination` |
| `docker volume ls` shows many unknown IDs | Accumulated anonymous volumes | Check whether volumes are still mounted, clean up in a controlled manner |
| DB backup file exists but restore fails | Inconsistent live copy, wrong version, or missing components | Use DB-supported backup tools and test restore |
| Slow I/O when bind-mounting source on Desktop | Host/VM file-sharing overhead or large file count | Try a named volume for dependencies/caches, optimize mounts |
| Different Docker daemon does not see old data | Local named volume belongs to old daemon/host | Check Docker context, backup/restore, or storage backend |
| `tmpfs` cannot be used | Container OS/daemon does not support configuration | Check platform support, remove tmpfs or choose alternative |

### Quick Investigation Flow

```text
Application reports missing data?
  |
  +-- Was the container recreated/downed/removed?
  |      |
  |      +-- Yes --> old writable layer may have been lost
  |      |
  |      +-- No --> check app path/permissions/application logic
  |
  +-- Which mount path covers the file?
         |
         +-- No mount --> writable layer
         |
         +-- Volume --> identify name, daemon, and remounting
         |
         +-- Bind --> identify host path, permissions, and host data
         |
         +-- tmpfs --> data does not survive stop
  |
  +-- Is the data critical DB/state?
         |
         +-- Verify backups and restores before attempting to delete/move volumes
```

## 13. Checklist Before Using Compose with Real Data

- [ ] I know **the exact path** the application writes to inside the container, not just the volume name.
- [ ] I distinguish writable layer, named volume, anonymous volume, bind mount, and tmpfs.
- [ ] I checked `docker compose config` and the container's actual mounts, rather than guessing from filenames.
- [ ] I verified data survives **recreate**, not merely restart.
- [ ] For named volumes, I know the project name, actual volume name, and managing daemon.
- [ ] For bind mounts, I know which host path is used and which user/process has write access.
- [ ] I understand empty volumes can be populated from the image and mounts can mask image files.
- [ ] I do not treat `down` and `down -v` as identical; I only run volume-deletion commands after verifying the right project and having a recovery plan.
- [ ] Anonymous volumes have a different lifecycle and reuse behavior from named volumes; I do not rely on them for critical data.
- [ ] Databases have **consistent backups and tested restores**, not just a volume.
- [ ] I have accounted for Docker Desktop, Windows/Linux, rootless, or remote daemon storage when deploying.
- [ ] Sharing a volume across multiple services is supported by the application for concurrency and permissions.
- [ ] Secrets are not mounted or committed more broadly than needed; Docker daemon permissions are properly restricted.
- [ ] I have an image/database upgrade plan that avoids accidentally deleting the data volume.

**Self-Check Questions**

1. Why can a file written to `/tmp/file.txt` survive `docker compose restart` yet disappear after `docker compose up -d --force-recreate`?
2. A service has `volumes: ["db_data:/var/lib/postgresql/data"]`. What happens to the data when the container is removed while the named volume remains?
3. If `docker compose down` does not delete named volumes, why is `down --volumes` dangerous?
4. Why can mounting `./source:/app` cause files or dependencies in the image under `/app` to "disappear"?
5. When can Docker copy initial contents from an image into an empty named volume, and what does `nocopy` change?
6. Why should an anonymous volume not be treated as stable persistent storage across all `down`/`up` cycles?
7. What is the difference between data on a bind mount and data in the writable layer when a container is recreated?
8. Why does the existence of a named volume not mean you have a safe backup for PostgreSQL?
9. What should you inspect when a container running with UID 1000 cannot write to a volume?
10. When running Compose against a remote Docker context, what issue can a relative bind mount path cause?

## Official References

- [Docker — Storage overview](https://docs.docker.com/engine/storage/)
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Compose file reference — service volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose file reference — top-level volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)

**Key Takeaway:** **A container's writable layer is tied to that single container's lifecycle**; named volumes and bind mounts exist independently of the container, while tmpfs is strictly temporary. Always verify the exact mounted data path, test **recreate** to verify persistence, and keep proper backups and tested restores before modifying or deleting real data.
