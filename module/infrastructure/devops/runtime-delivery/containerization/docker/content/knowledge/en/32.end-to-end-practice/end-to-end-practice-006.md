# Preserving Data Across Container Deletion and Recreation

## Objectives and Practice Scope

In the **End-to-End Practice** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson connects Docker Engine, image and container lifecycles, Dockerfiles, volumes, bind mounts, tmpfs, Compose, filesystem permissions, and deployment/recovery steps to answer one operational question:

> How do you **delete an old container and create a new container from the same image or an updated image** while keeping important data intact, properly readable/writable, and recoverable when failures happen?

Suppose an application writes orders to `/data/orders.db`. If `/data` resides in the **container's writable layer**, running `docker rm` removes access to those runtime changes. If `/data` is a properly permitted and managed **named volume** or **bind mount**, a replacement container can attach to **that exact data source**. However, merely seeing a file survive recreation is not enough to prove data safety against host loss, accidental volume deletion, concurrent database writes, permission errors, or incompatible schema migrations.

This lesson progresses from **small, observable demonstrations** to a self-contained HTTP + SQLite application with a Dockerfile/Compose stack, then analyzes backup, restore, non-root permissions, and deployment/rollback scenarios.

### Learning outcomes

After completing this lesson, you can:

1. Distinguish **image read-only layers**, **container writable layers**, **named/anonymous volumes**, **bind mounts**, and **tmpfs** across container creation, stopping, deletion, and recreation.
2. Explain the exact differences among `docker stop/start`, `docker rm`, `docker run --rm`, `docker compose down`, `docker compose down -v`, and `docker volume rm`.
3. Prove firsthand that **data written only to the writable layer is lost**, whereas **data mounted in the right named volume persists**.
4. Read `.Mounts` in `docker inspect` to verify `Type`, `Name`, `Source`, `Destination`, and `RW` rather than guessing from container paths.
5. Write a simple Dockerfile, run an application **non-root**, configure a dedicated writable directory, and use a **named volume** for SQLite.
6. Use Docker Compose to build once on a lab daemon, `up`, write data via API, `down` **without deleting volumes**, then `up --no-build` and read the data back.
7. Distinguish **recreating on the same Docker host** from moving a container to another Docker host: `local` volumes **do not automatically sync across hosts**.
8. Diagnose `permission denied`, mounts shadowing image contents, updated images paired with old volume data, anonymous volumes, and Compose project-scoped volume names.
9. Describe backup/restore at the **application** and **storage lifecycle** levels rather than treating `docker commit`, `docker export`, or hot-copying a live DB file as valid backups by default.
10. Design a checklist covering data validation, security, recovery testing, ownership, and cleanup **without damaging data outside the lab scope**.

**Experiment scope:** Commands create containers/volumes and write **dummy data**, require no production credentials, use no `--privileged` flags or Docker socket mounts, and alter no real data. Examples target **Docker Engine Linux containers** with compatible BusyBox/Python images. Specific differences for Windows containers and remote/rootless daemons are called out explicitly.

## 1. Model: Containers Have Their Own Lifecycle; Data Needs Its Own Lifecycle

### 1.1. What lives in the image, container, and volume?

```mermaid
flowchart TD
  IM["Docker image<br/>code + runtime dependencies<br/>read-only layers"] --> C1["Old container<br/>writable layer A"]
  IM --> C2["New container<br/>writable layer B"]
  C1 -->|"Mount /data"| V[("Named volume<br/>application data")]
  C2 -->|"Remount /data"| V
  C1 -. "docker rm deletes container/layer A" .-> X["Does not delete V unless<br/>explicitly requested"]
```

In this diagram, the new container **does not inherit writable layer A**, yet it can access data written into volume V provided it runs on the same **Docker daemon/storage backend**, the volume still exists, and permissions/mounts match.

Key terminology:

| Component | Lifecycle and role |
| --- | --- |
| **Image** | Artifact used to spawn containers; rebuilding/pulling an image does not contain writes produced by an old container |
| **Container writable layer** | Writes to filesystem paths not shadowed by a mount; tied to one container instance; normal access disappears when the container is deleted |
| **Named volume** | Storage object with an explicit name and a lifecycle independent of containers; attachable to another container on the same daemon/backend |
| **Anonymous volume** | Volume assigned a random name by Docker; also independent of the container, though hard to intentionally reattach |
| **Bind mount** | Maps a host file/directory into a container; data lives on the host path and depends on host filesystem/security |
| **tmpfs** | Linux memory-backed mount; temporary data scoped to mount/container runtime; never use for state needed across recreation |

### 1.2. A container path is not enough to draw conclusions

Two containers both seeing `/data/notes.txt` **does not prove** they access the same data. Always inspect the **mount source**.

```text
Container A: /data  ---> named volume "demo-data"
Container B: /data  ---> named volume "demo-data"
      Two containers on the SAME Engine + local driver
      → can share the same "demo-data" volume instance

Container A: /data  ---> local volume "demo-data" on node A
Container B: /data  ---> local volume "demo-data" on node B
      Two DIFFERENT Engine hosts
      → DOES NOT auto-sync data despite identical names
```

To confirm reliably, check `docker inspect CONTAINER --format '{{json .Mounts}}'`, `docker volume inspect NAME`, daemon context/host, driver, and backend storage identity.

### 1.3. Different states are not equivalent

```mermaid
flowchart LR
  A["docker run<br/>container + writable layer"] --> B["docker stop<br/>container remains"]
  B --> C["docker start<br/>same container/layer"]
  B --> D["docker rm<br/>container/layer deleted"]
  D --> E["New docker run<br/>new layer"]
  V[("Named volume exists independently")] --- A
  V --- E
```

With `docker stop` then `docker start`, you restart **the exact same old container** and its writable layer. Seeing files persist at that step **does not prove** durability across container deletion. You must genuinely `docker rm` the lab container, create **another container**, and read the same file back from the volume to verify the requirement.

### 1.4. Container-level persistence is not host-level durability

A named volume using the `local` driver still depends on the **Docker daemon/host** storage. It survives `docker rm` and `docker compose down`, yet can still be lost if:

- The volume is accidentally deleted (`docker volume rm`, `docker volume prune`, or Compose `down -v`).
- The Docker Engine host/disk/VM fails or is deleted.
- An operator points at a different Docker context/daemon holding an identically named volume with different data.
- Storage permissions/backend drivers change, preventing mounting.
- Database logic bugs, destructive schema migrations, or application bugs corrupt/delete records.

Therefore, this practice separates **persistence**, **backups**, **availability**, and **disaster recovery**; they are distinct layers of assurance.

## 2. Data Prediction Matrix Before Practicing

| Action | Writable layer | Named volume (`local`) | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| Process stops, container remains | Preserved | Preserved | Preserved | Not persistent; tied to mount lifecycle |
| `docker stop` then `docker start` same container | Preserved in same writable layer | Preserved, remounted | Preserved, points to host path | **Not guaranteed to retain content**; temporary mount |
| `docker rm` after stop | **Container/layer deleted** | **Usually preserved** | Host source preserved | Mount/data gone |
| `docker run --rm` container finishes | Container auto-deleted | Named volume kept unless removed separately | Host source kept | Lost with container |
| Create new container mounting **same named volume** | New writable layer | **Reads old data** if volume remains on compatible backend | N/A unless bind-mounted | N/A |
| Create new container mounting **same host path** | New writable layer | N/A unless volume-mounted | **Reads data at host path** | Lost if new tmpfs |
| `docker compose down` (without `-v`) | Container deleted | Named volumes **retained** | Host source retained | Lost with container |
| `docker compose down -v` | Container deleted | **Deletes Compose-scoped named volumes** per semantics, plus container anonymous volumes | Host bind source not deleted merely by down | Lost |
| `docker volume rm VOLUME` | Unrelated | **Deletes named volume** if unused and permitted | Unrelated | Unrelated |
| Docker daemon moves to another host | Does not move | **`local` driver does not auto-migrate** | Host path does not auto-migrate | None |

**Warning:** `docker compose down -v` and `docker volume rm` are **data-deletion commands**, not standard "pre-deploy cleanup." For anonymous volumes, `--rm` and cleanup rules differ: **anonymous volumes auto-created by `docker run --rm` can be deleted with the container**, whereas named volumes are not deleted merely by `--rm`. Never treat anonymous volumes as safe storage for important data without managing names/lifecycles.

### 2.1. One verification rule

Before and after every change:

```text
Which resource?    Container name, image ID, volume name, daemon context
Which file?        Path inside container /data/...
Which mount?       Volume/bind/tmpfs, Source, Destination, RW
Which value?       A safe marker with deterministic content
What to delete?    ONLY the lab container, NOT the volume under test
What to recreate?  New container ID, remounting the same data source
Pass?              Marker content stays identical; app reads/writes again
```

`docker ps` showing `Up` only proves the process/container is alive; it **does not** prove data is intact, write permissions are valid, or backups restore cleanly.

## 3. Safe Lab Preparation and Checking Docker Context

### 3.1. Prerequisites

CLI snippets use **POSIX shell** syntax (Linux/WSL or compatible terminal). On pure Windows PowerShell, `$(pwd)`, `id -u`, quoting, and bind paths may need adjustments; all containers in this lesson are **Linux containers**, not Windows Server containers.

Required:

- Docker Engine/CLI installed and an **experimental Docker daemon you are authorized to control**.
- Ability to pull `busybox:1.36.1`, or already pre-loaded per policy.
- For the advanced section, Docker Compose plugin (`docker compose`) and `python:3.13-alpine` to build a standard Python app.
- No production data directories, real secrets, real databases, or user-serving clusters.
- Access to a **new, empty lab directory** you own. Never create/delete files in `/var/lib/docker`, run `sudo chown -R` on the host, or use `--privileged`.

### 3.2. Always know which daemon the Docker client talks to

```bash
docker context show
docker version
docker info --format 'Server={{.ServerVersion}} Root={{.DockerRootDir}}'
docker compose version
```

`DockerRootDir` shows the Engine's data root for the active context; it is not an invitation to touch those internal folders directly. On Docker Desktop, storage typically sits inside a VM/backend; on rootless/remote Engines, the actual path lives on a different daemon environment from your shell.

**If the context points to a production or shared remote daemon, do not practice** until switching to an authorized lab daemon. Never assume Docker administrator access on a production host is safe merely because container names say "lab."

### 3.3. Naming conventions

In these examples, only resources prefixed with `e2e06_` belong to this practice:

```text
e2e06_layer           container writing to writable layer
e2e06_layer_new       replacement container for comparison
e2e06_writer          container writing to named volume
e2e06_tmpfs           container with tmpfs
e2e06_tmpfs_new       new container with fresh tmpfs
e2e06_bind_writer     container writing to bind source
e2e06_named_data      named volume for CLI lab
e2e06_notes_lab_data  named volume for SQLite/Compose app
e2e06_notes_lab       Docker Compose project
```

**Fixed names fit a single learner on a single lab daemon.** If resources with those names already exist, **stop and pick a different prefix** across all examples; never delete or overwrite resources unless you have proven ownership.

### 3.4. Check for collisions before creating

```bash
docker ps -a --filter 'name=^/e2e06_layer$'
docker ps -a --filter 'name=^/e2e06_layer_new$'
docker ps -a --filter 'name=^/e2e06_writer$'
docker ps -a --filter 'name=^/e2e06_tmpfs$'
docker ps -a --filter 'name=^/e2e06_tmpfs_new$'
docker ps -a --filter 'name=^/e2e06_bind_writer$'

docker volume ls --filter name=e2e06_named_data
docker volume ls --filter name=e2e06_notes_lab_data
docker compose ls --all
```

`docker ps` and `docker volume ls` are an **inventory step**, not a guarantee against hidden/other-configured collisions; re-verify at creation time. Never run `docker volume rm` or `docker container rm -f` to "free a name" unless verified as your own lab resource.

### 3.5. Predict results before running

Fill in this table yourself:

| Exercise | Replace old container with new container | Predict marker remains? | Why? |
| --- | --- | --- | --- |
| A: writable layer | Yes | ? | Layer tied to container |
| B: named volume | Yes, mount same `e2e06_named_data` | ? | Volume survives `docker rm` |
| C: bind host path | Yes, bind same source | ? | File lives on host source |
| D: tmpfs | Yes, fresh tmpfs | ? | Ephemeral filesystem does not persist |
| E: Compose SQLite | Yes, remount same named volume | ? | DB file lives inside volume |

After running, compare **actual observations** against predictions. When results diverge from expectations, inspect `.Mounts` and daemon context before altering permissions or deleting volumes.

## 4. Lab A — Seeing Clearly That the Writable Layer Does Not Survive `docker rm`

### 4.1. Create a running container

```bash
# Run only on a lab daemon verified free of name collisions.
docker run -d \
  --name e2e06_layer \
  busybox:1.36.1 sh -c 'sleep 3600'
```

The container uses BusyBox with no volume mounts, published ports, or Docker socket. Writes under `/work` below go into the container's writable layer.

### 4.2. Write a marker file inside the old container

```bash
docker exec e2e06_layer sh -c '
  mkdir -p /work
  printf "kept-only-while-container-exists\n" > /work/marker.txt
  cat /work/marker.txt
'

docker container inspect e2e06_layer \
  --format 'ContainerID={{.Id}} ImageID={{.Image}}'

docker container inspect e2e06_layer \
  --format '{{json .Mounts}}'
```

With no mounts, `.Mounts` is normally `[]`. `/work/marker.txt` lives inside this container's writable layer.

### 4.3. Stop then start **the same container**

```bash
docker stop e2e06_layer
docker start e2e06_layer
docker exec e2e06_layer cat /work/marker.txt
```

Expect `kept-only-while-container-exists` to remain, because **the old container was not deleted**. Note carefully: this **is not** a test of persistence across `docker rm`.

### 4.4. Delete the exact lab container, create a new container

```bash
# Delete only the container verified for Lab A.
docker stop e2e06_layer
docker rm e2e06_layer

# A fresh container from the same BusyBox image:
docker run -d \
  --name e2e06_layer_new \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_layer_new sh -c '
  if test -f /work/marker.txt; then
    echo "UNEXPECTED: inspect image and mounts before concluding"
  else
    echo "EXPECTED: marker from old writable layer is absent"
  fi
'
```

**Expected result:** The marker is gone in the new container. `docker rm` did not push runtime changes from the old layer back into the BusyBox image.

### 4.5. Clean up the exact new container

```bash
docker stop e2e06_layer_new
docker rm e2e06_layer_new
```

No need to remove the BusyBox image: it is a base image usable across lessons. Avoid `docker image prune -a` or daemon-wide prune commands.

### 4.6. Lab A conclusion

`docker stop`/`start` keeps the file because it reuses **the same container instance and layer**, yet deleting the container and spawning a new instance **does not restore** `/work/marker.txt`. If an application writes important files without a persistent mount, that is a storage design flaw to fix before deployment.

## 5. Lab B — Named Volume Preserves Files When the Writing Container Is Deleted

This directly demonstrates the lesson title: **delete the old container while preserving the volume and remounting it on a new container**.

### 5.1. Create an independent named volume

On the lab daemon after verifying the name is unused:

```bash
docker volume create e2e06_named_data
docker volume inspect e2e06_named_data
```

On Linux with the `local` driver, volumes typically have a `Mountpoint` on Docker-managed storage. **Never access that mountpoint directly from a host shell**, change permissions, or create files in `/var/lib/docker/volumes`. Use the Docker API and containers as the access interface.

### 5.2. Run the first container with the volume mounted

```bash
docker run -d \
  --name e2e06_writer \
  --mount type=volume,source=e2e06_named_data,target=/data \
  busybox:1.36.1 sh -c 'sleep 3600'

docker container inspect e2e06_writer \
  --format '{{json .Mounts}}'
```

In `.Mounts`, verify `Type=volume`, `Name=e2e06_named_data`, `Destination=/data`, and `RW=true` (unless read-only was requested). Files created inside `/data` are stored **on the volume**, not in the container's writable layer at that path.

### 5.3. Write dummy data and verify from the same container

```bash
docker exec e2e06_writer sh -c '
  mkdir -p /data/archive
  printf "record-0001\n" > /data/archive/record.txt
  printf "writer-created-this-file\n" > /data/marker.txt
  cat /data/archive/record.txt
  cat /data/marker.txt
'
```

The markers must appear. You can inspect file metadata with `ls -l` inside the container if desired, though **never infer from mtime** that content was backed up.

### 5.4. Delete **only the container**, keeping the volume

```bash
docker stop e2e06_writer
docker rm e2e06_writer

# Volume remains after the container is deleted:
docker volume inspect e2e06_named_data
```

This is a critical lifecycle boundary. `docker rm` deletes `writer`'s container and layer; it **does not automatically delete the named volume** `e2e06_named_data`.

### 5.5. Read back via another container, mounted read-only

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 sh -c '
    test -f /data/archive/record.txt
    test -f /data/marker.txt
    cat /data/archive/record.txt
    cat /data/marker.txt
  '
```

Expected:

```text
record-0001
writer-created-this-file
```

The reader container is newly created and auto-removed when the command finishes due to `--rm`. It mounts the volume **read-only**, proving the data survived the writer's deletion rather than being generated by the new container.

### 5.6. Test continued writing with a new container

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data \
  busybox:1.36.1 sh -c '
    printf "record-0002\n" >> /data/archive/record.txt
    cat /data/archive/record.txt
  '
```

Then verify using a fresh **read-only reader** container:

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 cat /data/archive/record.txt
```

Expect both `record-0001` and `record-0002`. This verifies **persistence and continued write access**, not merely reading an old snapshot.

### 5.7. Why didn't `--rm` delete the named volume here?

`docker run --rm ... --mount type=volume,source=e2e06_named_data,...` spawns a temporary container and auto-removes that container on exit. **A named volume referenced by name is not deleted merely because the container used `--rm`**. This differs from anonymous volumes created automatically by Docker and volume-removal flags per policy.

During cleanup, **do not delete** `e2e06_named_data` until finishing the backup/restore exercises. Commands to delete named volumes appear separately at the end with ownership verification steps.

## 6. Lab C — Bind Mount: Files Live on a Host Path, Not in a Layer

Named volumes fit when Docker/volume drivers manage filesystem state; **bind mounts** fit when a specific host directory must be exposed to the container. Both can keep files across `docker rm`, yet **ownership and operational responsibilities** differ.

### 6.1. Environment limits

This lab targets Linux/WSL2 with a **local Docker Engine on the same host running the shell**. If the Docker context points to a remote daemon, or Docker Desktop uses file sharing/mapping distinct from native Linux, **do not run these commands unmodified** without verifying how the host source is shared. On a remote Docker Engine, bind sources resolve on **the daemon host**, not the client machine.

Create a new directory inside a **lab workspace you own**:

```bash
mkdir -p ./e2e06_bind_source
HOST_BIND_DIR="$(pwd)/e2e06_bind_source"
printf 'host source is: %s\n' "$HOST_BIND_DIR"
ls -ld "$HOST_BIND_DIR"
```

Continue only if you own the directory, it does not symlink into real data, and it holds no sensitive files. `--user "$(id -u):$(id -g)"` runs the process under your Linux host UID/GID **when user namespace remapping does not shift IDs**. On rootless, NFS, Windows/Desktop, or custom ACL setups, check the mapping.

### 6.2. Mount the host directory into a container

```bash
docker run -d \
  --name e2e06_bind_writer \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$HOST_BIND_DIR,target=/data" \
  busybox:1.36.1 sh -c 'sleep 3600'

docker container inspect e2e06_bind_writer \
  --format '{{json .Mounts}}'
```

In `.Mounts`, check `Type=bind`, `Source=<host path>`, and `Destination=/data`. Although accessed via `/data` inside the container, the actual bytes reside at the **host source path**.

### 6.3. Write from container, read from host

```bash
docker exec e2e06_bind_writer sh -c '
  printf "bound-to-host-directory\n" > /data/source-marker.txt
  cat /data/source-marker.txt
'

# On the local host:
cat "$HOST_BIND_DIR/source-marker.txt"
```

Expect the host to read `bound-to-host-directory`. If the container hits `permission denied`, do not jump to root/privileged mode: inspect UID/GID, host source owner/ACL, SELinux labels, rootless namespaces, and file-sharing backends.

### 6.4. Delete container, verify host source, and recreate

```bash
docker stop e2e06_bind_writer
docker rm e2e06_bind_writer

# Host file persists.
cat "$HOST_BIND_DIR/source-marker.txt"

# Completely new reader container:
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$HOST_BIND_DIR,target=/data,readonly" \
  busybox:1.36.1 cat /data/source-marker.txt
```

Expect both reads to succeed. The file survives independently of the container because it belongs to the **host directory**. Mounting read-only on the reader restricts writes from that container, not acting as a backup.

### 6.5. Do not confuse bind mounts with portable volumes

If you spawn a replacement container **on a different Docker host**, the same `source=/some/path` may point to a different directory or fail to exist. Identical host path strings **do not mean** shared backing storage. In Docker Swarm, a task rescheduled to another worker **does not automatically copy** bind sources from the old node to the new node.

If the host source holds an actively written database, seeing the file after `rm` does not prove consistent backups. Bind mounts still need backups, quotas, permissions, and recovery plans if the host loses its disk.

### 6.6. When to use bind mounts?

Sensible for:

- Local development: mounting source code/configs under control.
- Host-managed directories with clear backups/permissions needed inside a container.
- Mounting a **read-only configuration file**, rather than writable app state.

Unsuitable when:

- Host source paths cannot be guaranteed on remote daemons.
- Multi-node deployments lack a shared-storage strategy.
- Sources hold secrets/keys unneeded by the workload.
- You merely want persistence without tying to a host path; named volumes are usually cleaner.

## 7. Lab D — tmpfs for Temporary Data, Not State Needing Recovery

### 7.1. Create a container with its own tmpfs

On Linux containers on the lab daemon:

```bash
docker run -d \
  --name e2e06_tmpfs \
  --tmpfs /scratch:rw,size=16m,mode=1777 \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_tmpfs sh -c '
  printf "temporary-secretless-data\n" > /scratch/temp.txt
  cat /scratch/temp.txt
'

docker container inspect e2e06_tmpfs \
  --format '{{json .HostConfig.Tmpfs}}'
```

This is a **fake, non-sensitive** file. `mode=1777` illustrates a sticky `/tmp`-style scratch directory; it is not a recommendation to open `0777` on databases, volumes, or secrets.

### 7.2. Recreate the container with a fresh tmpfs

```bash
docker stop e2e06_tmpfs
docker rm e2e06_tmpfs

docker run -d \
  --name e2e06_tmpfs_new \
  --tmpfs /scratch:rw,size=16m,mode=1777 \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_tmpfs_new sh -c '
  if test -e /scratch/temp.txt; then
    echo "UNEXPECTED: inspect mounts/container identity"
  else
    echo "EXPECTED: tmpfs data did not survive recreation"
  fi
'
```

If an important data path is accidentally mounted as tmpfs, files vanish on recreation/restart. **Ephemeral data** benefits from disappearing for security/performance; **business data** requires named volumes or durable backends.

### 7.3. Clean up the exact test container

```bash
docker stop e2e06_tmpfs_new
docker rm e2e06_tmpfs_new
```

Lab D creates no named volumes. tmpfs **is not** a backup mechanism or shared memory across distinct containers.

## 8. Named Volumes, Anonymous Volumes, and Dockerfile `VOLUME`

### 8.1. Why prefer named volumes for data that must persist?

A named volume has a stable name, such as `e2e06_named_data`. After deleting a container, you can remount that exact name onto a new container and verify:

```bash
docker volume inspect e2e06_named_data
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 ls -l /data
```

An **anonymous volume** lacks a user-assigned name; Docker generates a random identifier. It may remain after a container is removed (depending on cleanup flags), yet it is hard to tell **which volume to reattach** and orphaned volumes pile up. If a replacement container auto-creates another anonymous volume, old data sits in an orphan while the app sees empty storage.

### 8.2. `docker run --rm` can remove anonymous volumes

Analysis example:

```bash
# An anonymous volume auto-created by Docker; DO NOT use for business data.
docker run --rm \
  --mount type=volume,target=/data \
  busybox:1.36.1 sh -c 'echo scratch > /data/temporary.txt'
```

Docker can auto-delete an anonymous volume created for a `--rm` container. **Named volumes** specified with `source=e2e06_named_data` follow their own lifecycle. Never generalize "all volumes keep data after `--rm`"—distinguish **named vs. anonymous** and cleanup semantics.

### 8.3. Dockerfile `VOLUME` does not automatically create shared persistent storage

An image containing:

```dockerfile
VOLUME /var/lib/app
```

When starting a container without supplying an explicit volume/bind source, Docker can create an **anonymous volume** for that path. As a result, files may live outside the writable layer, yet the next container will not automatically reattach the exact old anonymous volume. `VOLUME` can also cause surprises during subsequent builds/runs altering that directory.

For apps requiring controlled persistence, **explicitly declare named volumes/drivers/sources in deployment specs** instead of relying on an image's `VOLUME` directive to carry data across recreations.

### 8.4. New volumes can receive initial content from the image

Docker defaults to **copying existing data from an image directory** into an empty new volume upon mount when supported, unless `volume-nocopy` is set. While handy for seed data, this carries risks:

- **Existing** volumes do not automatically pick up updated files/permissions after image rebuilds.
- Mounting shadows original image data while the container runs.
- Initial seeding is not **database migration/backup/restore**.
- Copy-up can mislead you into thinking volume state was newly generated by the app when it actually came from the image.

Never design persistence around "each deploy lets Docker copy fresh files into the volume." Databases require dedicated migrations, versioning, and provisioning.

### 8.5. Mounts shadow permissions and files in the image

Example:

```dockerfile
RUN mkdir -p /var/lib/app && chown 10001:10001 /var/lib/app
USER 10001:10001
```

If runtime then bind-mounts a host directory at `/var/lib/app` owned by `root:root` with mode `0755`, the host directory **shadows** the `chown`'d directory from the image, and UID 10001 hits `permission denied` creating files.

When errors appear after recreation, check **`docker inspect .Mounts`**, not just Dockerfile `RUN chown`. Never fix with `chmod -R 777` or `--privileged`.

## 9. Verify the Exact Data Source Before Replacing a Container

### 9.1. Three layers of facts to combine

| Layer | Inspection tool | Question |
| --- | --- | --- |
| Container | `docker container inspect` | User, image, writable layer, mounts, runtime flags |
| Docker volumes | `docker volume inspect` | Volume name, driver, mountpoint, labels, scope |
| Application | HTTP/DB/file read-write tests | Does real data have the expected version and contents? |

A valid `.Mounts` alone does not prove SQLite schemas match or backups exist. Conversely, an app reading the right file might be reading from a writable layer that disappears on recreation.

### 9.2. Focused inspect commands limiting sensitive leakage

```bash
# With an actual identified container, replace CONTAINER_ID_OR_NAME:
docker container inspect CONTAINER_ID_OR_NAME \
  --format 'Image={{.Config.Image}} LocalImageID={{.Image}} User={{.Config.User}}'

docker container inspect CONTAINER_ID_OR_NAME \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_ID_OR_NAME \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

# With an actual verified named volume:
docker volume inspect VOLUME_NAME
```

Never post full `docker inspect`/`docker compose config` outputs into public tickets: metadata can leak internal host paths, environment variables, and secret references. For minimal images lacking `sh`, inspect via the Docker API without installing debug tools into production containers.

### 9.3. Which test confirms durability?

A valid test must:

1. Write a **marker with a known value** to the exact target path/mount.
2. Record the old container ID and volume/source identity.
3. Delete **the old container**, keeping the named volume/host source.
4. Create a **new container** mounting the same source.
5. Read back the marker intact.
6. Write a second marker using **the actual runtime user**.
7. Re-verify volume identity, error logs, and security controls.

If you dare not run this on production due to real data, execute it in lab/staging, keep backups, and **never use a production database to demonstrate deletion**.

## 10. End-to-End Practice: HTTP Notes App Backed by SQLite

Earlier labs used text files to isolate storage lifecycles. Now we practice closer to a real app: **an HTTP API written with the Python standard library**, storing notes in SQLite inside a named volume, built from a Dockerfile, run non-root via Compose, and **still readable after deleting and recreating the container**.

### 10.1. Why SQLite?

SQLite ships in the Python standard library (`sqlite3`), needing zero extra packages. It fits a **single-process API lab on one Docker host**, offering real transactions, schemas, and a database file. However:

- **Never** treat this demo setup as HA PostgreSQL/MySQL or a multi-user production service.
- SQLite relies on proper filesystem locking/durability semantics; do not assume NFS or multi-host shared mounts are safe.
- Do not run multiple API replicas writing to the same SQLite file without concurrency and storage-behavior design and testing.
- Backing up SQLite while writes happen **requires a proper backup API/transaction-consistent snapshot**, not arbitrary `cp` of the DB file.
- The demo app **has no authentication, authorization, rate limiting, or TLS termination**; therefore the host port binds strictly to **loopback `127.0.0.1`**.

The aim is observing **file-based business state surviving container deletion**, not building an Internet-facing service.

### 10.2. Lab diagram

```mermaid
flowchart TD
  CLIENT["curl on lab Docker host<br/>127.0.0.1:18086"] --> API["Compose service api<br/>image e2e06-notes:lab<br/>USER 10001:10001"]
  API --> DB[("SQLite /data/notes/notes.db")]
  V[("Named volume<br/>e2e06_notes_lab_data")] --- DB
  INIT["Compose one-shot init-data<br/>prepares /notes ownership only"] --> V
  API -. "compose down: deletes container" .-> NEW["compose up --no-build:<br/>new container"]
  NEW --> V
```

`init-data` is a **one-shot helper running as root inside the lab container** purely to create **a single subdirectory** owned by UID/GID 10001 on **a fresh named volume**. `api` runs as **UID 10001** with a read-only root filesystem, leaving only `/tmp` and `/data/notes` writable. The helper **has no host bind mounts, Docker socket, or privileged flags**.

Do not turn `init-data` into a startup `chown -R` across arbitrary production volumes. In real systems, initialization/provisioning has clear owners, backups, rollbacks, and driver-specific semantics.

### 10.3. Source directory layout

Create a new directory `e2e06-notes-app/` that you own:

```text
e2e06-notes-app/
├── app.py
├── Dockerfile
└── compose.yaml
```

Create these three files only in **the learner's own environment**. This lesson does not write these files into the curriculum repository; the Markdown serves as a self-practice guide.

### 10.4. API contract

| Method | Path | Expectation |
| --- | --- | --- |
| `GET` | `/health/live` | 200 if the HTTP process is serving |
| `GET` | `/health/ready` | 200 if SQLite opens and queries cleanly; 503 otherwise |
| `GET` | `/notes` | 200 with JSON array of stored notes |
| `POST` | `/notes` | 201, inserts JSON note `{"text":"..."}` into SQLite |
| Other | Other paths | 404 |

The API caps text at 200 characters and request bodies at 4096 bytes for demo safety, using SQL parameter binding instead of concatenating input into SQL queries. It lacks auth/pagination and runs strictly **on loopback on the lab machine**.

## 11. Writing `app.py`: API and SQLite with Data Outside the Container Layer

Create `app.py` inside `e2e06-notes-app/`:

```python
import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_PATH = os.environ.get("DB_PATH", "/data/notes/notes.db")
PORT = int(os.environ.get("PORT", "8080"))


def connect():
    return sqlite3.connect(DB_PATH, timeout=5)


def initialize_database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with closing(connect()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health/live":
            self.respond(200, {"status": "live"})
            return

        if path == "/health/ready":
            try:
                with closing(connect()) as conn:
                    conn.execute("SELECT 1").fetchone()
                self.respond(200, {"status": "ready"})
            except (sqlite3.Error, OSError):
                self.respond(503, {"status": "not-ready"})
            return

        if path == "/notes":
            try:
                with closing(connect()) as conn:
                    rows = conn.execute(
                        "SELECT id, text, created_at FROM notes ORDER BY id"
                    ).fetchall()
                items = [
                    {"id": row[0], "text": row[1], "created_at": row[2]}
                    for row in rows
                ]
                self.respond(200, {"notes": items})
            except (sqlite3.Error, OSError):
                self.respond(503, {"error": "database-unavailable"})
            return

        self.respond(404, {"error": "not-found"})

    def do_POST(self):
        if urlsplit(self.path).path != "/notes":
            self.respond(404, {"error": "not-found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096:
                self.respond(413, {"error": "invalid-body-size"})
                return
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, UnicodeError):
            self.respond(400, {"error": "invalid-json"})
            return

        if not isinstance(payload, dict):
            self.respond(400, {"error": "expected-object"})
            return

        value = payload.get("text")
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 200:
            self.respond(400, {"error": "text-required-max-200"})
            return

        try:
            with closing(connect()) as conn:
                with conn:
                    cursor = conn.execute(
                        "INSERT INTO notes(text) VALUES (?)",
                        (value.strip(),),
                    )
                    note_id = cursor.lastrowid
            self.respond(201, {"id": note_id, "text": value.strip()})
        except (sqlite3.Error, OSError):
            self.respond(503, {"error": "database-unavailable"})


if __name__ == "__main__":
    initialize_database()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"HTTP listening on port {PORT}, DB={DB_PATH}", flush=True)
    server.serve_forever()
```

### 11.1. Analyzing key lines

1. **`DB_PATH`** is supplied when the container starts. The image carries no notes; the database file is created under `/data/notes`, mounted from the named volume.
2. **`initialize_database`** creates the table only if absent without wiping existing data. This is a demo bootstrap, not a replacement for versioned database migrations.
3. **`with closing(connect())`** closes the SQLite connection afterward; `with conn` commits or rolls back the INSERT transaction on success/failure.
4. **`INSERT ... VALUES (?)`** uses parameterized SQL rather than interpolating user input into SQL strings.
5. **`GET /health/ready`** verifies SQLite can open and query; real systems must check deeper invariants (schema/data identity and write access) if required.
6. **`ThreadingHTTPServer`** is fine for illustrating HTTP with Python stdlib, yet **lacks TLS/auth/rate limiting** and must not be promoted as a production server.
7. Request bodies use dummy data only; never send real credentials or user PII to the demo API.

### 11.2. Does data actually live in the volume?

The process's SQLite path is:

```text
/data/notes/notes.db
```

Compose mounts the named volume at `/data`, so `notes.db` is written into **the volume**. If you forget to mount `/data`, the DB might still be written into the container's writable layer (if writable) and **be lost on recreation**. Always inspect `.Mounts` while the app runs to prove `Destination=/data` points to the right source.

### 11.3. When does SQLite raise errors?

`sqlite3.OperationalError: unable to open database file` can happen when:

- `/data/notes` does not exist or is not writable by UID 10001.
- The named volume/bind source was mounted read-only.
- Disk/quota/inodes are exhausted, the driver hits I/O errors, or the database is corrupted.
- User namespaces or host ACL/SELinux/AppArmor policies block access.
- File locks/transactions contend or the underlying filesystem fails SQLite locking semantics.

**Never "fix" this with `chmod -R 777` or by running the app as root.** Inspect `.Mounts`, UID/GID, ownership/mode, and logs first to pinpoint the real layer.

## 12. Writing the Dockerfile and Compose: Non-Root App, Init Job, Named Volume

### 12.1. Application Dockerfile

Create `Dockerfile` in `e2e06-notes-app/`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

CMD ["python", "-u", "/app/app.py"]
```

Meaning:

- The image contains only **runtime and `app.py`**, never business records; the DB is never `COPY`'d into the image.
- `USER 10001:10001` ensures the app process **does not run as root**.
- `PYTHONDONTWRITEBYTECODE=1` avoids writing `__pycache__` into a read-only rootfs; the app never needs to write into its code directory.
- `EXPOSE 8080` is metadata only and **does not publish** a host port.
- `CMD` uses exec form for cleaner signal/exit behavior than shell form; this is a lab app without complete orchestrated graceful-shutdown logic.

Production should pin base images by digest, scan images, apply supply-chain checks, enforce resource limits, and run runtime compatibility tests. Here `python:3.13-alpine` is used for **reproducible lab learning**; tags are not guaranteed immutable over time.

### 12.2. Complete Compose file

Create `compose.yaml` in the same directory:

```yaml
name: e2e06_notes_lab

services:
  init-data:
    image: busybox:1.36.1
    user: "0:0"
    restart: "no"
    entrypoint: ["sh", "-ec"]
    command:
      - "mkdir -p /state/notes && chown 10001:10001 /state/notes && chmod 0700 /state/notes"
    volumes:
      - type: volume
        source: notes-data
        target: /state

  api:
    image: e2e06-notes:lab
    build:
      context: .
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,size=32m,mode=1777
    environment:
      PORT: "8080"
      DB_PATH: /data/notes/notes.db
    ports:
      - "127.0.0.1:18086:8080"
    volumes:
      - type: volume
        source: notes-data
        target: /data
    depends_on:
      init-data:
        condition: service_completed_successfully
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

### 12.3. Why include `init-data`?

When a brand-new empty named volume is created, **the volume's root directory is not always writable by UID 10001**. Rather than running the entire API as root or using `chmod 777`, the `init-data` helper:

1. Mounts only the **lab** named volume at `/state`.
2. Creates only **the subdirectory `/state/notes`**.
3. Sets that subdirectory's owner to `10001:10001`.
4. Sets mode **`0700`**, withholding permissions from other users.
5. Exits with code 0; `api` starts only after the helper succeeds.

**Never** run `chown -R` across an entire volume or host path. If a volume already holds data from another workload or the storage plugin forbids `chown`, stop and inspect ownership/backend instead of widening permissions. `user: "0:0"` in the helper is **a privilege scoped to one provisioning step on the lab volume**, not the API's default privilege.

### 12.4. Why `depends_on: service_completed_successfully`?

Long-form `depends_on` with `condition: service_completed_successfully` makes `api` wait until the **one-shot `init-data` job** finishes cleanly before starting, on Compose plugins supporting this condition.

This **does not** mean:

- The app automatically waits for external DB services without its own retries/readiness.
- `init-data` is guaranteed to rerun before **every process restart** if runtime merely restarts the container.
- Transactional migrations, fencing, or database replication exist.
- Multiple API replicas can safely write to the same SQLite file concurrently.

In production, provisioning should be an explicit, versioned, audited, and scoped deploy/recovery phase. For real services needing complex migrations, use migration tooling instead of stuffing schema/permission changes into every entrypoint.

### 12.5. Explicitly named volume

```yaml
volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

Setting an explicit `name:` instructs Compose to use **that exact volume name** instead of prefixing it with the project name. While making the lab easier to trace, it creates a **daemon-wide resource name**: if another project already uses `e2e06_notes_lab_data`, it risks mounting the wrong dataset.

That is why you must confirm **the volume does not exist before your first run**. In production, manage volume names/owners via IaC, labels, environment isolation, and backups; never change volume names casually during deployments.

### 12.6. Protections included in the example, and its limits

| Mechanism | Present in lab? | Limitation |
| --- | --- | --- |
| App runs as UID/GID 10001 | Yes | Cannot write volume if init hasn't run |
| Read-only root filesystem | Yes | `/data` and tmpfs have dedicated writable mounts |
| `tmpfs /tmp` | Yes | Files in tmpfs do not persist |
| Loopback port `127.0.0.1` | Yes | Does not replace TLS/auth if exposed on a network |
| Healthcheck queries SQLite | Yes | Does not verify schema/dataset identity or write capability |
| Named volume | Yes | Does not protect against host loss or volume deletion |
| API uses prepared SQL | Yes | Does not replace full input validation/auth/rate limits |
| Versioned DB migrations | No | `CREATE TABLE IF NOT EXISTS` is bootstrap demo only |
| Automated backup/restore | No | Cold backup/restore practiced separately |
| Scale/HA | No | Single-process, single-node SQLite demo |

Never put this demo Compose file straight onto the Internet or production. The exercise teaches **storage lifecycle**, not deploying a complete multi-user production platform.

## 13. First Launch and Verifying Data Writes to the Volume

### 13.1. Pre-build preflight

Inside `e2e06-notes-app/` containing `app.py`, `Dockerfile`, and `compose.yaml`:

```bash
docker context show
docker compose version
docker volume ls --filter name=e2e06_notes_lab_data
docker ps -a --filter label=com.docker.compose.project=e2e06_notes_lab
docker image ls e2e06-notes
docker compose -p e2e06_notes_lab -f compose.yaml config --services
```

If a project/volume/image with the same name belongs to someone else, **do not proceed**. Pick a fresh prefix and update all matching resources. If host port 18086 is taken, switch to another free **loopback port**; never bind `0.0.0.0` "for convenience."

Full `docker compose config` output in real projects can expose environment variables/host paths; while this lab has no secrets, good operational habit limits shared output.

### 13.2. Build once in the lab

```bash
docker compose -p e2e06_notes_lab -f compose.yaml build api
docker image inspect e2e06-notes:lab \
  --format 'ImageID={{.Id}}'
```

Record the **local image ID** to compare before and after container recreation. Because the lab does not push to a registry, this is not a manifest digest for production promotion. Build only once unless you **intentionally cut a new release**.

### 13.3. Start the API from the built image

```bash
docker compose -p e2e06_notes_lab -f compose.yaml up -d --no-build

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 80
```

Expected:

- `init-data` runs one-shot and reaches **exited (0)**.
- `api` is running, and once the SQLite probe passes, health transitions to `healthy` if supported by the platform.
- Named volume `e2e06_notes_lab_data` is created and mounted at `/data`.

If the Compose plugin/Engine rejects `condition: service_completed_successfully` or mount/healthcheck syntax, **stop and check versions**. Never strip out the init dependency and let `api` run against an unprepared volume.

### 13.4. Verify mounts and container user

```bash
docker compose -p e2e06_notes_lab -f compose.yaml exec api id

docker compose -p e2e06_notes_lab -f compose.yaml exec api \
  sh -c 'ls -ld /data /data/notes; ls -l /data/notes'

docker volume inspect e2e06_notes_lab_data
```

To inspect mounts directly via the Docker API:

```bash
# POSIX shell:
API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
docker container inspect "$API_ID" --format '{{json .Mounts}}'
docker container inspect "$API_ID" \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

Expect a volume entry with `Destination=/data`, `Name=e2e06_notes_lab_data`, `RW=true`. The API user must be `10001:10001` with a read-only root filesystem. If mount targets or owners diverge from expectations, **do not send API writes** until verified.

### 13.5. Test the API and write the first note

From the **lab Docker host**, using `curl`:

```bash
curl -fsS http://127.0.0.1:18086/health/live
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes

curl -fsS \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"text":"ghi-chu-truoc-khi-xoa-container"}' \
  http://127.0.0.1:18086/notes

curl -fsS http://127.0.0.1:18086/notes
```

`POST` returns HTTP 201 and JSON with `id`/`text`. The subsequent `GET /notes` must include `ghi-chu-truoc-khi-xoa-container`. Test strings contain **no real data**. If `curl -f` fails, check `docker compose logs`, `.Mounts`, ownership, and healthchecks instead of switching the API to root.

### 13.6. Record the container ID to prove recreation

```bash
OLD_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Old container ID: %s\n' "$OLD_API_ID"

docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

In the next step, **the container ID must change** while **the image ID stays identical** (no rebuild); SQLite data remains readable because **the exact same named volume** is reattached.

## 14. The Decisive Test — `docker compose down` Then `up --no-build`

### 14.1. Capture state before deletion

Before deleting the lab container, confirm the saved note:

```bash
curl -fsS http://127.0.0.1:18086/notes

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data

OLD_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Before container ID: %s\n' "$OLD_API_ID"
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

**Precondition to continue:** The note contains `ghi-chu-truoc-khi-xoa-container`, the volume name matches, and `api` mounts that volume at `/data`. Without full evidence, stop and diagnose first.

### 14.2. Remove Compose project containers while preserving the volume

```bash
# Only on your self-created e2e06_notes_lab project:
docker compose -p e2e06_notes_lab -f compose.yaml down
```

`docker compose down` stops and removes project containers and networks; **named volumes are not deleted** when `-v`/`--volumes` is omitted. Because the command has side effects, run it only on a clearly owned lab project. Never add `-v` or run `docker volume prune`.

Observe:

```bash
docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

Expect project containers to be gone while **the volume still exists**. The local image also persists; `down` does not bake volume data into image layers.

### 14.3. Spawn new containers from **the same image**, without rebuilding

```bash
docker compose -p e2e06_notes_lab -f compose.yaml up -d --no-build

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 80
```

Because the Compose spec still defines `init-data`, it may run again to ensure `/state/notes` exists with the expected ownership. That job **neither deletes nor reinitializes the DB file**, since it runs only `mkdir -p`, `chown`, and `chmod` on **that specific subdirectory**. `api` opens the existing `/data/notes/notes.db`; `CREATE TABLE IF NOT EXISTS` **does not delete old records**.

### 14.4. Prove the **new container** uses the **old volume**

```bash
NEW_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Old container ID: %s\n' "$OLD_API_ID"
printf 'New container ID: %s\n' "$NEW_API_ID"

test "$OLD_API_ID" != "$NEW_API_ID" \
  && echo "PASS: a new container was created"

docker container inspect "$NEW_API_ID" \
  --format '{{json .Mounts}}'

docker volume inspect e2e06_notes_lab_data
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

If `OLD_API_ID` is unset because you opened a new terminal, compare against the ID recorded earlier in your notes. **Never** assign a dummy value just to claim two containers differ. Seeing `.Mounts.Name=e2e06_notes_lab_data` and `Destination=/data` proves the data source matches.

### 14.5. Read the record back from SQLite via HTTP

```bash
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes
```

Expect `/notes` to still include:

```text
ghi-chu-truoc-khi-xoa-container
```

If `api` reports `healthy` yet `/notes` is empty, inspect `.Mounts`, volume name, project name, and whether the app truly uses `DB_PATH=/data/notes/notes.db`. **Never assume records are permanently lost** before inspecting old volumes/hosts.

### 14.6. Test continued writing **after** recreation

```bash
curl -fsS \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"text":"ghi-chu-sau-khi-tao-container-moi"}' \
  http://127.0.0.1:18086/notes

curl -fsS http://127.0.0.1:18086/notes
```

Expect the list to hold **both** pre- and post-recreation notes. This proves more than just `.db` file existence: SQLite **reads old data and commits new transactions** under the non-root process.

### 14.7. End-to-end lab summary

| Evidence | Expected |
| --- | --- |
| `OLD_API_ID` and `NEW_API_ID` | Different |
| `e2e06-notes:lab` Image ID | Identical (not rebuilt) |
| Volume `e2e06_notes_lab_data` | Same named volume, not deleted |
| `.Mounts.Destination` | `/data` |
| `.Mounts.RW` | `true` for the volume |
| Runtime UID/GID | `10001:10001` |
| Read-only rootfs | `true` |
| `GET /notes` after recreation | Contains old note |
| `POST /notes` after recreation | Succeeds, appends new note |
| API network exposure | Published strictly on host loopback `127.0.0.1:18086` |

Do not call this proof of zero data loss on disk/host failure, because **backups and replication are not yet in place**. It proves data survives **container deletion and recreation on the same Docker daemon using the right volume**.

## 15. What Happens When the Image Changes?

### 15.1. Images, containers, and volumes have independent lifecycles

Suppose API releases `v1` and `v2` both mount the same named volume:

```text
Release v1 image   ──> Container 1 ──> /data → volume X
                              (docker rm)
Release v2 image   ──> Container 2 ──> /data → volume X
```

**Code and dependencies** can change between releases, yet **the SQLite DB inside volume X is not wiped** merely because a new image was pulled or built. This underpins stateful image rollouts and rollbacks.

### 15.2. Not every image update can read old data seamlessly

Updating an image can introduce:

- Schema migrations from v1 to v2.
- Changed UID/GID making existing volume permissions incompatible.
- Changed app paths, e.g., `/data/notes/notes.db` to `/app/data.sqlite`.
- Changed SQLite/library/runtime versions or database format expectations.
- Altered transaction handling, storage locks, or cache paths.
- Unintended Compose project or volume name changes.

Therefore:

1. Identify the new **image digest/release identity**.
2. Keep the right **volume source** and record its identity.
3. Use versioned/compatible migrations and take backups before mutating state.
4. Test business read/write operations after rollout.
5. Maintain a rollback/restore plan; **rolling back an image does not roll back the SQLite DB file**.

### 15.3. Why not use `docker commit` to save state?

`docker commit` creates an image from container filesystem changes within supported mechanisms, yet **does not copy data from mounted volumes** into the image under normal semantics. It does not produce a transaction-consistent backup for a DB file on a named volume. Baking user data into images also blurs code/data boundaries, bloats size, leaks PII/secrets, and complicates rollbacks.

To promote the same release image across environments, use a tested/approved **registry `repo@digest`**; let volume/DB data and environment configs flow through separate pipelines.

### 15.4. `docker export` and `docker cp` are not default DR strategies

`docker export` dumps a container's merged filesystem, not serving as a volume backup tool. `docker cp` copies files by path to/from a container, yet for an active database **copying individual files does not guarantee transaction consistency**.

Backing up data volumes properly requires backend- and app-aware tooling; SQLite/PostgreSQL databases must be backed up and restored per database contracts, not arbitrary hot file copies.

## 16. Data-Deleting Commands Must Be Clearly Distinguished

### 16.1. Removing a container is not removing a volume

| Command | Primary deletion scope | Warning |
| --- | --- | --- |
| `docker stop NAME` | Stops process, keeps container | May interrupt in-flight transactions |
| `docker rm NAME` | Deletes stopped container | Does not automatically delete named volumes |
| `docker rm -v NAME` | Deletes container + attached anonymous volumes under matching rules | Named volumes remain separately managed |
| `docker run --rm ...` | Auto-deletes container on exit | Container-created anonymous volumes may be cleaned; named volumes kept |
| `docker compose down` | Stops/deletes project containers and networks | Named volumes preserved unless `-v` is given |
| `docker compose down -v` | Also deletes Compose-scoped volumes per semantics | **Data-loss risk**; never run casually on stateful apps |
| `docker volume rm NAME` | Deletes specific named volume if unused and valid | **Data-destructive** |
| `docker volume prune` | Deletes unused volumes per CLI options/version | "Unused" does not mean "unneeded" |
| `docker system prune --volumes` | Broad Engine cleanup potentially including volumes | **Never use to clean up a lab** |

Options and scopes vary by CLI/Engine version. Check `--help` and verify volume names/owners before running real operations. This lesson demonstrates **deleting only lab containers**, never production data.

### 16.2. Especially: `docker compose down -v`

When a Compose file declares:

```yaml
volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

`docker compose down -v` can delete **named volumes defined in the Compose model**, even if they hold SQLite records. **Never run this line in an exercise where data must persist**:

```bash
# ANTI-PATTERN when data should be preserved:
# docker compose -p e2e06_notes_lab -f compose.yaml down -v
```

For `external: true` volumes, Compose does not manage their lifecycle; `down -v` is not supposed to delete them. Even so, **external volumes are not automatically backed up** and can still be deleted via Docker/storage APIs by operators with permissions.

### 16.3. When the Docker daemon changes host or node

If a new Docker context targets a different Engine, both hosts may hold a volume named `e2e06_notes_lab_data` with completely different datasets. Local volumes live only on the old host; Compose `up` on a new host can spawn **a brand-new empty volume**.

This does not contradict Lab E: we verified persistence **on the same Docker daemon**. Moving data across hosts requires proper backup/restore, network storage, or database replication; Swarm task rescheduling **does not automatically copy** local volumes.

## 17. Backup Lab — Creating a Cold SQLite Backup from a Quiesced Named Volume

**Surviving container recreation is not a backup.** To verify recoverability, we create a backup copy in a **dedicated lab host directory** while the API is stopped, then restore it into **a new lab named volume**. Never perform this raw copy while a production database is actively accepting writes.

### 17.1. Key constraints before starting

- Use only the **demo SQLite database** and `e2e06_notes_lab_data` volume you created.
- **Never** run `tar` directly against a live production database; PostgreSQL/MySQL/SQLite require application-consistent backup tools.
- The lab uses a **cold backup after stopping the API** to minimize transaction-inconsistency risks. Production additionally requires graceful shutdown/write quiescing, DB recovery logs/snapshots, and dedicated backup policies.
- Production `backup` destinations should reside in a **separate failure domain** from the source. In the lab, writing to a host directory merely demonstrates the workflow and **does not prove DR** against host disk failure.
- On Docker Desktop/remote daemons, bind mounts use platform-specific file sharing; the commands below assume an authorized local Linux/WSL daemon.
- Volume `e2e06_restore_data` and directory `e2e06-backup` must **not already exist**, or you must confirm they belong solely to you with no real data.

### 17.2. Verify records and stop the API

Before backing up:

```bash
curl -fsS http://127.0.0.1:18086/notes

# Stop ONLY the lab project's api before taking a cold backup.
docker compose -p e2e06_notes_lab -f compose.yaml stop api

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data
```

**Important:** `docker stop` sends a signal and waits up to its timeout before force-killing; the lab server lacks complete graceful shutdown. Real databases need proper **quiesce/checkpoint/consistent backup** steps. An uncheckpointed SQLite journal after a crash may require recovery before validating a backup. Never equate "container stopped" with "every database backup is guaranteed consistent" in all situations.

### 17.3. Prepare a dedicated backup directory

Inside your lab workspace, never `/var/lib/docker`:

```bash
mkdir -p ./e2e06-backup
chmod 0700 ./e2e06-backup
BACKUP_DIR="$(pwd)/e2e06-backup"
ls -ld "$BACKUP_DIR"
```

If a `notes-cold.tar.gz` owned by someone else already exists, **do not overwrite it**; pick a new filename. Backup files hold application data and should have careful ownership/mode even for dummy lab data.

### 17.4. Create the archive from the volume without touching daemon data-root

```bash
docker run --rm \
  --mount type=volume,source=e2e06_notes_lab_data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  busybox:1.36.1 sh -c '
    cd /source
    tar -czf /backup/notes-cold.tar.gz notes
  '
```

Notes:

- The source volume is **mounted read-only** in the helper container.
- During copying, the API writer is stopped; no other writers are permitted to modify the volume.
- The archive captures the `notes/` directory containing the SQLite DB and related files.
- The `/backup` bind mount writes into the **local host lab directory**. Under rootless/userns setups, host ownership/permissions may differ; inspect instead of adding `--privileged`.
- Never create or modify files directly under `/var/lib/docker/volumes`, which is the Engine's internal data-root.

Verify on the host:

```bash
ls -l "$BACKUP_DIR/notes-cold.tar.gz"
tar -tzf "$BACKUP_DIR/notes-cold.tar.gz"
```

Listing the archive confirms expected paths, yet **is not enough** to prove SQLite readability or backup consistency. A restore test is required.

### 17.5. Bring the lab application back online

```bash
docker compose -p e2e06_notes_lab -f compose.yaml start api
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes
```

If startup fails due to changed Compose/plugin state, check `ps -a`/logs and restore the service per deployment spec; never delete the source volume. The backup snapshot captures data **only up to the archive timestamp** and does not reflect subsequent writes.

## 18. Restore Lab — Restoring to Another Named Volume and Verifying Contents

An untested backup **is not a recovery plan**. This exercise restores into a fresh volume to **avoid overwriting the live database**.

### 18.1. Preflight the restore target

```bash
docker context show
docker volume ls --filter name=e2e06_restore_data
ls -l "$BACKUP_DIR/notes-cold.tar.gz"
```

If `e2e06_restore_data` already exists, **do not reuse or delete it** without verifying ownership. Choose a completely fresh name for restore tests. When handling archives from external sources, verify checksums/signatures, file structure, path traversal safety, and trust policies; this lab uses only **the archive created by the lab itself**.

### 18.2. Create the target named volume

```bash
docker volume create e2e06_restore_data
docker volume inspect e2e06_restore_data
```

This volume has a separate lifecycle from `e2e06_notes_lab_data` and is not mounted by the Compose API. Using a dedicated target lets you **validate the backup** without touching the original source volume.

### 18.3. Restore the archive strictly to the lab directory

```bash
docker run --rm \
  --mount type=volume,source=e2e06_restore_data,target=/restore \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  busybox:1.36.1 sh -ec '
    test ! -e /restore/notes
    tar -xzf /backup/notes-cold.tar.gz -C /restore
    chown -R 10001:10001 /restore/notes
    chmod 0700 /restore/notes
    ls -ld /restore/notes
    ls -l /restore/notes
  '
```

Here `chown -R` **affects only `/restore/notes` inside the new restore volume containing dummy lab data**. This is not a production database runbook: never run `chown -R` across Docker data-root, shared NFS, or unverified volumes. Storage plugins or rootless setups may reject ownership changes; consult backend semantics if denied.

### 18.4. Verify SQLite using a non-root reader container

No need to launch a second API or publish host ports:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,source=e2e06_restore_data,target=/restore,readonly \
  python:3.13-alpine \
  python -c '
import sqlite3
conn = sqlite3.connect(
    "file:/restore/notes/notes.db?mode=ro", uri=True
)
rows = conn.execute(
    "SELECT id, text, created_at FROM notes ORDER BY id"
).fetchall()
print(rows)
conn.close()
'
```

Expect to see all notes created **before the backup timestamp**. Any notes added afterward **should not** appear in this restore, illustrating a **recovery point**.

Key details:

- Mount `e2e06_restore_data` **read-only** on the reader so verification cannot accidentally mutate data.
- User 10001 can read the restored directory/files when ownership is right.
- SQLite `mode=ro` enforces read-only file access; this is only a read test and **does not replace integrity checks** or business validation.
- For real backups, run `PRAGMA integrity_check`, check application invariants/metadata/schema, and restore into an isolated environment per policy.

### 18.5. Do not equate a single archive file with a backup strategy

This experiment proved:

1. Data in a named volume can be **exported to an archive** while writes are controlled.
2. That archive can be **imported into another volume**.
3. A fresh reader container can query the restored DB.

It **does not** prove automated backups, encryption, off-site redundancy, RPO/RTO compliance, retention, PITR, recovery after host failure, or consistency if copied while SQLite/DB is live. Those require dedicated system engineering.

## 19. From Lab to Operational Persistent-Data Strategy

### 19.1. Data durability has multiple assurance tiers

| Tier | Test | Technology / conditions |
| --- | --- | --- |
| **Across process restart** | `docker stop` then `start`, app reads records | Container and writable layer may persist |
| **Across container recreation** | `docker rm`, new container mounts same source | Named volume/bind mount on compatible daemon/backend |
| **Across image update** | Deploy new image, data intact | Decoupled image and volume; schema/UID/path compatibility |
| **Across Docker host failure** | Restore/reattach on another host | Backups / off-host shared or replicated storage |
| **Across disk corruption or operator deletion** | Restore from verified copy | Backup versioning, retention, integrity, immutable copies |
| **Across zone/region outage** | DR site recovers data/service | Independent failure domains, replication/off-site backups |
| **Across application/data bugs** | PITR/replay/reconciliation | DB-aware backups + transaction/event logs, audit trail |

Lab A/B/Compose proved **container-recreation durability**. The backup/restore lab demonstrates initial recovery steps, not host/zone DR. Real architectures must define **RPO/RTO** and explicit failure models.

### 19.2. RPO and RTO explain the gap between "volume survived" and "service recovered"

- **RPO (Recovery Point Objective):** maximum tolerable data loss window, e.g., 15 minutes. Nightly backups risk losing nearly 24 hours of data if a host fails right before the next backup, violating a 15-minute RPO.
- **RTO (Recovery Time Objective):** target recovery duration, e.g., 1 hour. Having an off-site backup that takes 6 hours to restore violates a 1-hour RTO.
- **Consistency:** the extent to which transactions/commits/invariants remain valid; never infer consistency merely from file sizes or `ls` output.
- **Availability:** the uptime/ability to serve traffic; a single-host named volume remains a single point of failure.

**Data surviving `docker rm` ≠ having backups ≠ having HA ≠ having disaster recovery.**

### 19.3. Why shouldn't you arbitrarily `tar` an actively writing database?

An active database updates multiple files, journals, or WAL segments during transactions. Copying files at mismatched instants produces corrupt archives or loses committed transactions. Example:

```text
Actively writing database:
  orders.db      being modified
  orders.db-wal  uncheckpointed transactions (under WAL mode)
  orders.db-shm  auxiliary shared-memory index

Hot-copying individual files without an application consistency contract
      ≠ a transaction-consistent snapshot
```

Proper choices depend on the DB:

- **SQLite:** use the **SQLite Online Backup API**, `VACUUM INTO` when appropriate, or cold backups once all writers stop per SQLite requirements; run `PRAGMA integrity_check` on restore.
- **PostgreSQL:** `pg_dump` for logical backups; `pg_basebackup`/WAL archiving/PITR or version-compatible physical backup tools per policy.
- **MySQL/MariaDB:** matching logical/physical backup tools respecting engine transaction/replication consistency.
- **Object storage:** versioning/retention/replication and IAM instead of keeping blob data inside container layers.

Never promote a `tar -czf` command written for a **stopped lab** as a default production backup procedure.

### 19.4. Restore data alongside matching app versions; never mix schemas

Suppose `notes:v1` uses schema 1, and `notes:v2` upgrades to schema 2 with new columns and formats. Rolling the image back to `v1` leaves schema 2 inside the named volume. `v1` code may break or fail to read it and must never blindly drop the new columns.

Real applications need:

1. Versioned and tracked migration files.
2. An image/schema compatibility matrix.
3. Backward-compatible **expand–migrate–contract** patterns for rolling upgrades/rollbacks.
4. Data backups or PITR checkpoints before breaking migrations.
5. Post-rollout data checks and owned rollback/forward-fix runbooks.

In the lab, `CREATE TABLE IF NOT EXISTS` only avoids wiping tables on restart; it does not provide versioned migrations.

### 19.5. Data and images are two independent governance streams

```mermaid
flowchart TD
  SOURCE["Source + Dockerfile"] --> CI["CI Build/Scan/Test"]
  CI --> IMAGE["Immutable image digest"]
  IMAGE --> RUN1["Old container"]
  IMAGE --> RUN2["Replacement container"]
  RUN1 --> VOL[("Persistent volume / external DB")]
  RUN2 --> VOL
  VOL --> BACKUP["DB-aware backup / snapshots"]
  BACKUP --> RESTORE[("Restore to another volume/site")]
```

When promoting an identical image from staging to production, **never migrate the staging volume into production** without explicit authorized data procedures. The same image digest runs across environments, each with isolated datasets and secrets.

## 20. Docker Compose and Swarm: What Is the Scope of a Named Volume?

### 20.1. Single-host Compose

`docker compose up` creates containers on the **active Docker daemon/context**; `local` named volumes are managed on that daemon. `down`/`up` on the same host with **the same volume identity** is what the lab demonstrated.

A common trap:

```yaml
volumes:
  data: {}
```

With default Compose named volumes, the actual name includes the **project prefix**, like `project_data`. Changing `-p` or top-level `name` creates a brand-new volume; the service sees an empty directory and initializes blank data. To share a specific volume intentionally across Compose projects, use `external`/explicit names with clear ownership and policies, never assuming default sharing is safe.

### 20.2. Remote Docker contexts

When a laptop Docker CLI controls a remote Docker Engine:

- Named volumes reside on the **remote daemon**.
- `docker volume inspect` through that context inspects the remote volume.
- Bind-mount host paths resolve on the **daemon host**, not the laptop.
- Creating a new container on your local Engine will not see the remote volume even with the same name.

A reported "data lost after deploy" incident can simply be **pointing at the wrong Docker context**. Before editing DBs or creating new volumes, verify `docker context show`, container `.Mounts`, and volume identity on the right daemon.

### 20.3. Docker Desktop and filesystem sharing

Docker Desktop for Linux containers runs inside a Linux VM/backend; Windows/macOS host files are shared via platform mechanisms. `docker volume inspect` may report a mountpoint inside the VM, not a host folder directly accessible in Explorer/Finder.

Resetting Docker Desktop, deleting its disk image, switching VM backends, or changing storage settings can affect volumes. **A named volume is not an off-VM backup.** To protect real data, export/run database-aware backups externally; never manually edit files inside the VM disk image.

### 20.4. Docker Swarm rescheduling does not auto-copy local volumes

In Swarm, a service task may run on node A and later be rescheduled to node B. If it mounts:

```text
source=notes-data, driver=local, target=/data
```

then `notes-data` on A and on B are **two separate node-local resources** unless backed by a shared storage driver. Node B can initialize an empty volume and SQLite will start a separate DB. Manager Raft replication manages cluster control-plane state; **it does not copy application volume files**.

Multi-node stateful workloads require:

- Managed/replicated databases and object storage external to tasks.
- Shared/cluster volume drivers **verified for attach, consistency, writer exclusivity, and backups**.
- DB-native replication/failover/fencing when transactional HA is needed.
- Or node placement constraints pinning tasks to where local data lives, **accepting node outages** with a restore plan.

Never scale multiple SQLite writers onto one shared file or point multiple PostgreSQL primaries at one data directory and call it HA.

### 20.5. Swarm manager backups differ from application data backups

Raft managers hold control-plane metadata such as service definitions and cluster state. Application volume files on worker nodes are not automatically included in manager Raft backups. Recovering a Swarm cluster requires **restoring the data tier separately** with DB/app consistency, registry image digests, and matching secrets/configs.

## 21. Common Failure Scenarios When Deleting and Recreating Containers

### 21.1. Case A — `docker stop`/`start` shows data, `rm` then `run` loses it

**Cause:** App writes into the writable layer. `stop/start` reuses the old container; `rm/run` creates a fresh layer. **Fix:** Choose a proper volume/bind/external DB before deploy, write to the mounted data path, verify `.Mounts`, and test recreation in staging.

### 21.2. Case B — Named volume exists yet app misses old files

**Possible causes:** New container mounted **a different volume name**, project name changed, target path shifted, Docker context points to a different host, or `DB_PATH` changed. **Investigation:** Check `docker volume ls/inspect`, `.Mounts`, `DB_PATH`, resolved Compose config, and container/daemon identity. **Never delete old volumes** before determining the source of truth.

### 21.3. Case C — Compose `down -v` wiped the volume

**Cause:** `--volumes` instructed Compose to delete project-scoped data volumes, not just containers. **Response:** Halt new writes onto the same storage if recovery is possible, check backups/snapshots/storage-driver recovery; never promise trivial Docker recovery after `volume rm`.

### 21.4. Case D — Anonymous volume used without knowing its name

**Symptom:** Every new container spawns a random long-named volume; old data sits orphaned. **Fix:** Inventory mounts/volumes on the right daemon; migrate via controlled backup/migration to an **explicit named volume**. Avoid `volume prune` before confirming anonymous volumes hold no business data.

### 21.5. Case E — `Permission denied` after switching to UID 10001

**Cause:** Named volume directory or bind source is owned by root/another UID, mode/ACL blocks writes, or user namespaces/SELinux deny access. **Fix:** Provision **the app's specific directory** with expected UID/GID/ACL; never revert the service to root, run `chmod -R 777`, or `chown` the entire daemon data-root.

### 21.6. Case F — `Read-only file system`

**Cause:** App writes into a read-only rootfs or read-only bind mount instead of a writable volume/tmpfs. **Fix:** Separate state into writable `/data` while keeping config/secrets read-only. Fix app paths or mounts per contract rather than disabling hardening globally.

### 21.7. Case G — SQLite reports `database is locked`

**Possible causes:** Multiple connections/transactions contending for writes, long-held transactions, crash journal recovery, or a filesystem lacking SQLite locking semantics. **Fix:** Review query/transaction handling, timeouts, WAL/locking contracts, replica counts, and storage drivers. **Never scale multiple API replicas writing to one SQLite file on NFS** "to boost throughput."

### 21.8. Case H — API is `healthy` yet notes are empty after recreation

**Cause:** Healthcheck only tests process/`SELECT 1`, not dataset identity. The API may have initialized a blank DB in a different volume. **Fix:** Verify volume `Name/Source`, DB file identity, schema/generation/app markers, and pre/post data. In production, add **dataset ID/readiness gates** to avoid silently serving an empty DB.

### 21.9. Case I — New container uses a different image and fails to read old DB

**Cause:** App path, UID, DB driver, or schema migration changed; rolling back the image does not roll back the DB. **Fix:** Release by digest, maintain compatibility matrices, use expand–contract migrations, backups/PITR, and business verification.

### 21.10. Case J — `docker volume inspect` returns `no such volume`

**Possible causes:** CLI targets a **different daemon**, volume name has a Compose project prefix, volume was deleted, or a typo. **Investigation:** `docker context show`, `docker compose config`, `docker volume ls` on the right host. Never assume a Docker volume is "gone" before verifying source/host identity.

### 21.11. Case K — Volume exists yet helper cannot back it up

**Symptom:** `tar` inside helper fails with `Permission denied` or cannot write to the bind target. **Cause:** Source volume ACL, user namespace/rootless limits, read-only backup host directory, SELinux labels, or path pointing to the wrong daemon.

**Resolution:** Check `.Mounts`, permissions on volume and backup source, UID/GID, and storage driver. Never mount the Docker socket or use `--privileged` to bypass backend policy. For real databases, use scoped backup tools and credentials.

### 21.12. Case L — Restored SQLite opens yet shows wrong data

**Possible causes:** Archive was taken **before** newer writes, app wrote to a different database, backup corrupted, or schema differs. **Resolution:** Check backup timestamp/recovery point, source volume/dataset ID, `PRAGMA integrity_check`, application record IDs, and last committed transactions. Never manually merge diverged DB files with `cp`.

### 21.13. Case M — Fresh named volume contains unexpected files before app runs

**Possible causes:** Docker copied up seed files from an image directory into the empty volume on mount, or the volume name collided with an existing dataset. **Resolution:** Check whether the volume pre-existed, `.Mounts.Name`, image source files, and copy-up/nocopy behavior. Never assume every file in a volume was written by the app.

### 21.14. Case N — Two containers write concurrently into one DB directory

**Cause:** Scaling a service to multiple replicas sharing one local/shared data directory. SQLite/PostgreSQL do not support arbitrary independent multi-writers by default. **Fix:** Adopt a DB architecture with explicit concurrency/replication protocols and keep stateless apps separate from the data tier. **Never** bump `replicas=1` to 3 while ignoring locking/leader election.

### 21.15. Case O — Docker Desktop reset wipes volumes

**Cause:** Local volumes sit inside Desktop's storage backend/VM; resetting or deleting the disk image erases data. **Fix:** Maintain backups outside the failure domain and test image/config/data restores; never treat Docker Desktop volumes as the sole repository for business records.

### 21.16. Case P — Identical source paths on two Swarm nodes hold different data

**Cause:** Bind mounts `/srv/app/data` on nodes A and B are independent host directories, or each node has a separate local volume with the same name. **Fix:** Check node placement, backend storage identity, shared/replicated storage, or DB-native replication; never assume Swarm's routing mesh syncs filesystems.

### 21.17. Case Q — App keeps running yet host backup path disappears

**Cause:** Docker daemon switched to a remote host; `--mount type=bind,source=...` now resolves on the remote daemon, where your laptop shell directory does not exist. **Fix:** Use a backup exporter/object storage or run backup tooling on an authorized host; never mount host `/` or expose an unencrypted Docker TCP API as a shortcut.

### 21.18. Case R — Wrong cleanup deletes test files or backups

**Cause:** Running `docker system prune --volumes`, `docker volume prune`, or `rm -rf` on unverified paths. **Prevention:** Scope resources with owners/labels/dedicated names, inventory before deleting, remove only self-created containers, and retain volumes/backups per retention rules. An unmounted data volume may still be a **critical recovery source**.

## 22. Quick Symptom-Based Diagnostic Table

| Symptom | Layer to inspect | First safe check |
| --- | --- | --- |
| `stop/start` keeps marker, `rm/run` loses it | Container writable layer | Inspect `.Mounts` before deleting |
| File exists on host yet absent in container | Bind source/target | Inspect `Source`, `Destination`, daemon context |
| File in old volume, new container sees empty dir | Volume name/project/backend | `docker volume inspect`, container `.Mounts` |
| Volumes differ between two Docker hosts | Node-scoped `local` driver | Context, node, volume driver/backend |
| Scattered anonymous volumes | Volume lifecycle | `docker volume ls` and anonymous mount names |
| `Permission denied` in `/data` | UID/GID/ACL/LSM | `id`, owner/mode, `.Mounts.RW`, labels |
| `Read-only file system` | Rootfs/mount read-only | `ReadonlyRootfs`, mount `RW`, app path |
| App starts yet SQLite is empty | Wrong DB path/source | `DB_PATH`, volume name, file presence |
| `sqlite3.OperationalError` | DB/permissions/storage | Logs, filesystem, SQLite error |
| Port 18086 fails to bind | Host port collision/network | Port usage/Compose ports, loopback setting |
| `init-data` fails | Volume preparation | `compose ps -a`/logs, UID/driver |
| API container unhealthy | Startup/app DB access | Healthcheck logs, `/health/ready`, DB path |
| `down` keeps volume | Expected named-volume lifecycle | `docker volume inspect` |
| `down -v` wiped volume | Destructive cleanup | Backups/snapshots, incident containment |
| Backup archive exists yet restore fails | Consistency/archive/permissions | Archive listing, source timestamp, restore to new volume |
| Restore shows old records, misses newer ones | Recovery point | Compare backup timestamp vs. write timeline |
| Runtime image ID changed while volume matches | Image release update | Image digest, schema compatibility, new UID |
| Moving machine loses files | Host-local storage | Storage/DB replication or restore strategy |
| Registry pull works yet DB unreachable | External DB/config/ACL | Endpoint, secret issuer, schema, mounts |
| `docker ps` Up yet requests fail | App readiness/logic | Smoke test, DB read/write, metrics |

### 22.1. Investigation decision tree

```mermaid
flowchart TD
  A["After recreation, data missing or writes fail"] --> B{"New container mounts the right source?"}
  B -- "No" --> C["Check context, project, volume/bind<br/>name + Source/Destination"]
  B -- "Yes" --> D{"Source holds expected files/DB?"}
  D -- "No" --> E["New/empty volume, wrong backend,<br/>previous writable layer?"]
  D -- "Yes" --> F{"Process UID/GID has rights<br/>and mount is writable?"}
  F -- "No" --> G["Owner/ACL/LSM/rootless/readonly"]
  F -- "Yes" --> H{"DB has schema + records<br/>and transaction integrity?"}
  H -- "No" --> I["Migration/backup/restore<br/>dataset identity & consistency"]
  H -- "Yes" --> J["Test app read + write + health,<br/>recreate again in staging"]
  C --> K["Fix the right layer and verify rollback"]
  E --> K
  G --> K
  I --> K
```

### 22.2. Collect evidence before changing permissions or removing volumes

```bash
docker context show
docker compose -p e2e06_notes_lab -f compose.yaml config --images
docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 100

docker volume inspect e2e06_notes_lab_data

API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
docker container inspect "$API_ID" --format '{{json .Mounts}}'
docker container inspect "$API_ID" \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

`API_ID` is valid only if the API container exists; `inspect` fails if `ps -q` is empty. Never try to "fix" an error by running `docker compose down -v` and bringing it back up: that can **destroy forensic evidence and recoverable data**.

## 23. Security When Designing and Operating Persistent Data

### 23.1. Immutable image; runtime writes only to required paths

A secure design avoids granting an app both write access to its code/executables and control over the Docker daemon. For a stateful app:

```text
/app                     code and binaries (read-only at runtime)
/etc/myapp               config (read-only; permissioned)
/run/secrets             secrets (read-only per delivery mechanism)
/tmp                     scratch (tmpfs, bounded size/mode)
/data/notes              application state (writable named volume)
/var/run/docker.sock     never mounted into the app
```

The Compose example used `read_only: true`, UID 10001, and a single writable named volume. The goal is constraining **where the app can create/modify files**, rather than leaving the entire filesystem writable.

### 23.2. Choose consistent UID/GIDs and ACLs

With persistent volumes, changing an app's UID across releases can lock out old data. Options include:

- Keep runtime UID/GID fixed in the image contract.
- Provision **only the app's directory** on the volume before the app starts.
- Use group ownership/ACLs and `group_add` when multiple trusted processes need shared access.
- Account for user namespace remapping/rootless Docker and host UID mappings.
- For bind mounts, verify **owner and ACLs on the daemon host**, not just inside the container.

**Never** run `chmod -R 777 /var/lib/docker` or `--privileged` to resolve `permission denied`. The `chown` in `init-data` touches **a single directory on a fresh lab volume** and must be replaced by controlled provisioning in production.

### 23.3. Never turn the Docker socket into a "backup mechanism"

Applications rarely need permission to control Docker Engine. Mounting `/var/run/docker.sock` from a rootful host grants sweeping power over containers, volumes, files, and the host. **A read-only bind mount of a Unix socket does not make the Docker API read-only**, because processes can still send mutating requests once connected.

Backup/recovery workflows should run via **trusted operator/CI/backup systems** with scoped credentials, separated from Internet-facing HTTP APIs. Never mount host `/` or Docker data-root into an app "to copy its own volume."

### 23.4. Protecting data inside backups

When real data includes personal information, credentials, or business records:

- Backups must enforce **restricted access**, encryption at rest/in transit per policy, and restore identity checks.
- Never print full SQLite rows, private keys, plaintext tokens, or raw `docker inspect` dumps into CI logs/tickets.
- Enforce retention, versioning/immutability, and audited deletion workflows.
- Separate failure domains: a backup stored on **the same disk** does not protect against disk loss.
- Run checksum/integrity checks and **rehearse restores in isolated environments**.
- Once a secret leaks, rotate/revoke it at the issuer; deleting containers or re-chowning volumes **does not revoke** already-copied secrets.

### 23.5. Read-only mounts for read-only consumers

In Lab B and the restore test, helper readers used:

```bash
--mount type=volume,source=e2e06_named_data,target=/data,readonly
```

This reduces the risk of accidental writes through that mount, yet does not replace application IAM, host daemon permissions, backup encryption, or database read-only roles. For production DBs, mounting a filesystem read-only does not guarantee a **transaction-consistent** data copy, especially if the primary is still writing.

### 23.6. Positive and negative tests

After configuring permissions:

| Test | Expected result |
| --- | --- |
| Non-root API writes `/data/notes/notes.db` | Succeeds |
| API reads notes back after recreation | Succeeds |
| API tries writing `/app` under read-only rootfs | Denied per policy |
| Container reads config/secrets per granted scope | Reads only what is needed; never writes/logs plaintext |
| Helper reader mounts volume `readonly` | Reads cleanly; writes fail |
| Untrusted service tries mounting volume/secret | Denied by IAM/daemon policy |
| API lacks raw Docker socket | Cannot control Docker Engine via socket |
| Volume survives routine deploy | Data persists across `compose down` without `-v` |

No need to run destructive negative tests directly in production. Execute them in lab/staging or validate via policy/config audits.

## 24. Runbook for Replacing a Container While Preserving Data

### 24.1. Pre-operation preflight

1. **Identify Docker context/daemon** and container/volume/app owner.
2. **Inventory running containers and service configs**; record old/new image digests and release revisions.
3. **Map data paths** and `.Mounts.Type/Source/Destination/RW`.
4. **Verify volume identity** (name, driver, backend) and application-level dataset identity.
5. **Check database schema/version** and compatibility with the new image.
6. **Check all writers:** are any other processes/jobs writing to the volume besides the container being replaced?
7. **Ensure an application-consistent backup** or snapshot/restore point and rollback owner exist.
8. **Prepare target:** image pulled/verified, UID/GID, permissions, secrets, network, ports, quotas.
9. **Plan downtime/rolling update** and health/readiness/business checks.
10. **Verify no `down -v`, `volume rm`, or `prune`** exists in release/cleanup scripts.

### 24.2. Controlled execution

```text
Collect data evidence before changes
    ↓
Quiesce/stop app writes per contract (if needed)
    ↓
Take verified backup/checkpoint
    ↓
Stop and remove ONLY the old container/service instance
    ↓
Leave the volume/backend dataset untouched
    ↓
Create new container using approved image/config
    ↓
Mount exact source to exact destination with right permissions
    ↓
Run startup/schema compatibility checks
    ↓
Verify reading old data and writing new data
    ↓
Monitor metrics/audits, retain rollback path
```

**Never copy these steps verbatim for a PostgreSQL primary cluster or multi-node Swarm**; those require DB/storage runbooks covering leader election/fencing, WAL/replication, and maintenance policies.

### 24.3. Post-recreation validation

| Evidence | PASS when |
| --- | --- |
| Container identity | New instance with ID distinct from old instance |
| Image identity | Exact approved release digest/platform |
| Mount identity | Same intended volume/source, not a blank new volume |
| Permissions | App UID/GID has exact permissions on writable directory |
| Startup/readiness | App queries DB cleanly without crash-looping |
| Persistence | Prior markers/records are intact |
| Post-recreation writes | Creates a new record and queries it back cleanly |
| Security | Read-only policy/LSM intact; no unintended root escalation |
| Backup | Backup copy and restore verification remain valid |
| Cleanup | Old volume retained until explicit sign-off |

### 24.4. If results are wrong: stop and collect evidence before fixing

Never fire off a chain of commands hoping "something makes the app work." Procedure:

```text
New API sees no data
    → check context, container image, mount source, volume name, DB_PATH

New API sees DB yet cannot write
    → check UID/GID, ACL, LSM, read-only mount, SQLite state

New API reports schema error
    → check image/config/data migration compatibility

New API has data yet records are missing
    → check transaction timeline, backup point, whether dataset matches

Original volume not found
    → check host/driver, operator changes, backups, incident owner
```

If there is any risk the new app wrote into **another empty database** while the old volume still exists, establish the **source of truth** and capture changes before switching back. Never run `rsync` between two actively written SQLite/PostgreSQL directories to "merge" them.

### 24.5. Rollback differs from restore

Rolling back to an old image **can** spawn a new container reusing the same volume, yet is safe only if the old code remains compatible with the current data/schema. Restoring a DB from backup can **lose transactions** committed after the recovery point. Choose rollback, forward-fix, or restore based on evidence and data policy—never blindly trigger all three at once.

## 25. Lab Cleanup Within the Smallest Scope

The goal of cleanup is **not destroying data or affecting other resources**. Decide whether you need to preserve backups/volumes for grading before deleting anything.

### 25.1. Pre-cleanup inventory

```bash
docker context show

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_named_data
docker volume inspect e2e06_notes_lab_data
docker volume inspect e2e06_restore_data

docker image inspect e2e06-notes:lab --format '{{.Id}}'
```

If a volume is missing because you skipped that exercise, `inspect` returning an error is normal; **never create a volume just to delete it**. If any name collides with a resource you do not own, stop cleanup and notify the owner.

### 25.2. Remove only Compose containers/network while keeping the named volume

```bash
# Only on the verified lab project:
docker compose -p e2e06_notes_lab -f compose.yaml down

# Data volume should remain:
docker volume inspect e2e06_notes_lab_data
```

After this, the API stops, loopback port 18086 is freed, and the named volume storing notes remains intact. This is also a convenient state if you want to **preserve evidence for review**.

### 25.3. When you want to fully delete dummy lab data

Only after confirming **these exact volumes were created by you**, backups exist (if needed), and no containers reference them, review these commands shown as comments:

```bash
# DATA-DESTRUCTIVE: do not execute if you need to keep records/backups.
# docker volume rm e2e06_named_data
# docker volume rm e2e06_notes_lab_data
# docker volume rm e2e06_restore_data
#
# Only remove the lab-built local image tag after the project is down:
# docker image rm e2e06-notes:lab
```

Never use `docker volume prune`, `docker system prune --volumes`, or `docker compose down -v` as a shortcut. For lab host paths `./e2e06_bind_source` and `./e2e06-backup`, check **exact absolute paths and file inventories** before removing with host filesystem tools; never run recursive deletes on unverified computed paths. For real data, keep off-host backups per retention policy.

### 25.4. Do not confuse unused old data with junk

A named volume may **not currently be mounted by any container** yet still be a critical copy needed for rollback, forensic recovery, or migration. `docker volume ls` does not show business retention policies. Prune commands rely solely on Docker reference state and **do not understand the business value of data**.

In production, track volume owners, labels, creation dates, data classifications, backup IDs, retention, and deletion approvals. Uninventoried cleanup can destroy more data than container recreation ever would.

## 26. Practice Exercises and Self-Assessment

These exercises can be completed on paper, via commands on an **authorized lab Docker daemon**, or by analyzing dummy logs/metadata. **Never use production Docker environments** to test deletion commands.

### Exercise A — Predict the fate of a file in the writable layer

A container `hello-old` creates `/cache/report.txt` with no mount. An operator runs:

```text
docker stop hello-old
docker start hello-old
docker stop hello-old
docker rm hello-old
docker run --name hello-new SAME_IMAGE ...
```

Questions: At which steps does `/cache/report.txt` remain? Why does `stop/start` keep it while `rm/run` does not? Does `docker image inspect` showing both containers point to the same image help recover the old runtime file?

### Exercise B — Migrate from writable layer to named volume

An app previously wrote `/app/uploads` in its writable layer and now requires persistence. Design the named volume, mount target, data-ownership preflight, and how to migrate **existing uploads** without deleting the old container before backing up. Ensure reading/writing original data is verified **before** removing the old instance.

### Exercise C — Named volume preserves data across `docker rm`

Build a test like Lab B with custom names:

1. Create a new volume and write marker A via a writer container.
2. Verify `.Mounts.Type/Name/Destination`.
3. Stop and delete only the writer.
4. Create a new reader container mounting the same volume read-only.
5. Verify marker A.
6. Write marker B via a new writer; verify both A+B.

Record container IDs, volume name/driver, and PASS/FAIL results in your report.

### Exercise D — `--rm` and anonymous volumes

Contrast:

```bash
docker run --rm \
  --mount type=volume,target=/data \
  busybox:1.36.1 sh -c 'echo a > /data/a.txt'
```

with:

```bash
docker run --rm \
  --mount type=volume,source=stabledata,target=/data \
  busybox:1.36.1 sh -c 'echo b > /data/b.txt'
```

Why is an anonymous volume unsuitable for data that a replacement container must intentionally reattach? With named volume `stabledata`, when does `docker run --rm` avoid deleting data? **Do not run this example if `stabledata` already holds someone else's data.**

### Exercise E — Renaming a Compose project and "losing" records

A Compose file defines:

```yaml
services:
  db:
    image: example/db:1.0
    volumes:
      - data:/var/lib/db
volumes:
  data: {}
```

First run `docker compose -p project_a up -d`, next run `-p project_b up -d`. Why does the new container see **a different volume**? Which inspect commands distinguish `project_a_data` from `project_b_data`? If you explicitly want to share it via `external`/explicit name, why must you still evaluate isolation and DB concurrency?

### Exercise F — `docker compose down -v`

A deploy script runs:

```text
docker compose down -v
docker compose up -d --build
```

Point out two risks: wiping named volumes and rebuilding artifacts outside release digests. Redesign the workflow around `pull`/`up --no-build` or digest-pinned releases with backup/migration compatibility; explain why `-v` must not be used on database projects.

### Exercise G — Bind mount over a remote daemon

A developer runs Docker CLI on a laptop with context pointing to server X and configures:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - /srv/app/data:/data
```

On **which machine** must `/srv/app/data` exist with proper permissions? Why doesn't `ls -l /srv/app/data` on the laptop verify the source on server X? When switching context to server Y, does X's data follow automatically?

### Exercise H — UID/GID and directory permissions

An API container runs as UID/GID 10001. Named volume `/data` has a root-owned directory with mode `0755`; the app tries to create `/data/notes.db` and gets `Permission denied`.

Analyze ownership, directory `w+x` bits, supplementary groups/ACLs, and user namespaces. Propose granting permissions on **a single subdirectory** to UID 10001 instead of `chmod -R 777` or running as root. Why should an `init-data` helper stay narrowly scoped?

### Exercise I — Read-only root filesystem

Compose sets `read_only: true` and tmpfs `/tmp`; the app tries writing `/app/cache.json` and fails. Move temporary cache to `/tmp` with a quota and persistent state to `/data` on a named volume. Why wouldn't `chown /app` solve a read-only rootfs error? If `/tmp` is too small, what error might appear?

### Exercise J — Same volume, different image

A SQLite app `v1` and `v2` share a named volume. `v2` upgrades the schema, then `v1` is redeployed by old digest.

1. Does data remain in the volume across recreation?
2. Why might `v1` still fail?
3. Does rolling back the image roll back the schema?
4. Plan expand–contract migrations and matching data backups.

### Exercise K — Testing backup/restore, not just tar file existence

An operator creates `/backup/notes.tar.gz` while the app is still writing, checks `ls -lh` seeing a 5 MB archive, and declares backup success.

Critique this: SQLite locking/journal/WAL/transaction consistency, checksums/backup timestamps, restoring into a separate volume, SQLite integrity checks, and business record checks. Why doesn't an existing archive file guarantee **RPO/RTO**?

### Exercise L — Restore lab and non-root permissions

You have an `original` volume holding SQLite data and an archive. Write a plan to:

1. Create a **brand-new empty target volume**.
2. Restore the archive from a verified source.
3. Set ownership matching the app's UID/GID if the backend permits.
4. Test reading SQLite with `mode=ro` using a non-root container.
5. Leave the source volume untouched.
6. Record backup ID, restore time, and integrity/business check results.

Why does restoring straight into a live source volume risk data loss and corruption?

### Exercise M — Swarm moving a task between two nodes

A Swarm service has `replicas=1` with volume `orders-data` (`driver: local`). Initially the task runs on node A, then after an outage is rescheduled onto node B. Both nodes show a volume named `orders-data`.

Explain why identical volume names **do not** prove data was copied. Recommend placement constraints, external DBs/replication/shared volume drivers with single-writer/fencing, backups/restores, and measuring RPO/RTO.

### Exercise N — Same path does not mean same volume

Two containers have `/var/lib/app/state.db`. Container A uses an anonymous volume; container B uses bind mount `/srv/state`. State which inspect commands distinguish them. How do you confirm B is not accidentally reading an old file from the wrong host source?

### Exercise O — Why `docker commit` does not back up a DB volume

A team plans to run `docker commit running-db mydb-backup:today` and delete the named volume because "the new image has the state." Analyze the limits of `docker commit` regarding mounted volumes, app consistency, sensitive data, and image lifecycles. Propose DB-aware backups and restore rehearsals.

### Exercise P — Recoverability when Docker Desktop is reset

An app uses a named volume on Docker Desktop, and backup files are also stored inside the same Docker Desktop VM disk. After a reset, both vanish.

Identify the failure domain, propose off-VM/host/zone backups per requirements, retention/encryption, and a restore test measuring RTO/RPO.

### Exercise Q — True/False classification

| Statement | Answer |
| --- | --- |
| "`docker stop` deletes the container's writable layer." | **False** |
| "`docker rm` deletes the container and its writable layer." | **True** |
| "A named volume has an independent lifecycle from the container." | **True** |
| "The same container path `/data` always means the same storage." | **False** |
| "`docker run --rm` always deletes all named volumes mounted by the container." | **False** |
| "New anonymous volumes get Docker-generated names by default, not stable user-chosen names." | **True** |
| "`docker compose down` without `-v` preserves named volumes under normal semantics." | **True** |
| "`docker compose down -v` can delete project-scoped data volumes." | **True** |
| "Rebuilding a new image auto-copies schemas/data into every existing volume." | **False** |
| "A bind mount's source path resides on the Docker daemon host." | **True** |
| "A local volume with the same name on two Docker hosts always holds identical files." | **False** |
| "A read-only root filesystem can be paired with a writable named volume." | **True** |
| "Non-root apps require compatible ownership/ACLs on data paths." | **True** |
| "A tar backup archive always guarantees database consistency during live writes." | **False** |
| "Using SQLite backup APIs or controlled cold backups is better than arbitrary hot copies." | **True** |
| "Restoring into a separate volume validates backups without overwriting original data." | **True** |
| "Swarm automatically replicates all local Docker volumes when a task moves nodes." | **False** |
| "You can measure RPO/RTO solely from `docker ps` showing `Up`." | **False** |
| "Rolling back an image does not automatically roll back database migrations." | **True** |
| "`docker volume prune` knows which volumes are critical to the business." | **False** |

### Exercise R — Write a deployment runbook for a stateful application

You are tasked with replacing a production API container with **zero data loss** and a 15-minute RTO. List:

1. Context/daemon/owner verification.
2. Old/new image digests.
3. Named volume identity, driver, data source.
4. Schema compatibility and UID/GID permissions.
5. Backup/restore point and rollback preconditions.
6. Write quiescing or migration strategy.
7. How to recreate the container without deleting the named volume.
8. How to verify data before/after and post-change writes.
9. How to evaluate real RPO/RTO.
10. How to prevent accidental prunes/host deletions and store audit evidence.

Specify when you must **forward-fix or restore the DB** rather than automatically rolling back the image.

### Self-assessment rubric

| Competency | Passing evidence |
| --- | --- |
| Layer/lifecycle | Distinguishes image, container writable layer, and named volume |
| Commands | Understands `stop/start`, `rm`, `--rm`, `compose down`, and `down -v` |
| Lab A/B | Proved layer disappears on `rm` while named volume persists |
| Bind/tmpfs | Understands host path persistence and tmpfs lifetime |
| Mount identity | Reads `.Mounts.Type/Name/Source/Destination/RW` |
| Dockerfile | Builds Python app image containing no user data |
| Compose | Uses explicit named volume, one-shot init, non-root app |
| App/data | POST/GET SQLite records before and after recreation |
| Image lifecycle | Does not rebuild when merely recreating the service |
| Permissions | Grants permissions on exact path; never `chmod 777`/privileged |
| Backup | Stops writes, creates separate archive, understands consistency caveats |
| Restore | Restores into another volume, queries SQLite read-only |
| Multi-host | Does not confuse local volumes on nodes A/B with shared storage |
| Safety | Never uses `down -v`/prune to clean up real data |
| Operations | Covers RPO/RTO, preflight, readiness, rollback, and audit |

## 27. End-to-End Practice Acceptance Checklist

This checklist can be attached to a lab report or pull request for a stateful Docker application. Every item must carry **evidence from the exact Docker daemon and data source**.

### 27.1. Preflight and data protection

| Check | Question | Evidence |
| --- | --- | --- |
| Context | Does Docker CLI target the right lab daemon? | `docker context show` |
| Resource ownership | Do containers/volumes/host paths avoid colliding with others? | Inventory, prefixes/labels |
| Data classification | Are only dummy data used in the lab? | Input records free of secrets/PII |
| Backup scope | Are the backup directory and restore volume fresh and separate? | File/volume inventory |
| Destructive operations | No `down -v`, `volume prune`, or unintended data-root edits? | Command review |
| Platform | Running Linux containers with compatible image architecture? | `docker version`, image inspect |
| Workspace | Do `app.py`, `Dockerfile`, and `compose.yaml` reside in a dedicated lab directory? | File inventory |

### 27.2. Persistence via Docker CLI

| Check | PASS when |
| --- | --- |
| Lab A | Marker in writable layer **does not** appear in new container after `rm` |
| Lab B | Named volume still holds `record.txt` after writer is deleted |
| Lab B | New reader mounting read-only reads `record-0001` |
| Lab B | New writer appends `record-0002` without losing old data |
| Lab C | Bind marker appears at the exact host source and survives container deletion |
| Lab D | tmpfs marker is absent in the new container |
| Mount inspection | Accurate `Type`, `Source/Name`, `Destination`, `RW` |

### 27.3. Persistence via Compose and SQLite

| Check | PASS when |
| --- | --- |
| Build | Image `e2e06-notes:lab` built once, ID recorded |
| Init job | `init-data` exits 0; `/data/notes` owned by UID/GID 10001 |
| App | Non-root API, read-only rootfs, writable volume at `/data` |
| Network | Host binds `127.0.0.1:18086`, demo not exposed publicly |
| Initial write | POST creates record with text `ghi-chu-truoc-khi-xoa-container` |
| Pre-delete evidence | Recorded old container ID, image ID, and volume identity |
| Delete | Ran only `docker compose down`, **without `-v`** |
| Data source | `docker volume inspect e2e06_notes_lab_data` still succeeds |
| Recreate | `docker compose up -d --no-build` creates a new container ID |
| Image identity | Local image ID stayed constant because no rebuild ran |
| Existing data | GET `/notes` still contains the pre-deletion record |
| Continued writes | POST adds a note after recreation; GET returns both |
| Health | Readiness and logs show no DB errors |

### 27.4. Backup/restore and security

| Check | PASS when |
| --- | --- |
| Backup consistency | App stopped/quiesced writes per lab before cold copy |
| Backup storage | Archive saved in lab host directory, not inside Docker data-root |
| Restore isolation | Used **a separate volume** without overwriting source volume |
| Restore permissions | Reader UID/GID reads data in the right directory |
| Restore test | SQLite SELECT returns expected records from the recovery point |
| Data integrity | Plan exists to verify `integrity_check`/schema/business invariants in real deployments |
| Security | No Docker socket, privileged flags, or host root mounts |
| Data lifecycle | Did not prune volumes/backups lacking retention decisions |
| Recovery scope | Did not confuse single-host persistence with host/zone HA |

### 27.5. Result report template

```text
Task ID:                 end-to-end-practice-006
Lab daemon/context:      ______________________________
Host/OS/architecture:    ______________________________
Image before ID:         ______________________________
Image after ID:          ______________________________
Container old ID:        ______________________________
Container new ID:        ______________________________
Named volume:            ______________________________
Volume driver/backend:   ______________________________
Container target:        ______________________________
API effective UID/GID:   ______________________________
Record before deletion:  ______________________________
Record after recreation: ______________________________
New record post-recreate:______________________________
Backup archive ID/time:  ______________________________
Restore target volume:   ______________________________
Restore SELECT result:   ______________________________
Security checks:         PASS / FAIL / NOT TESTED
Data persistence:        PASS / FAIL / NOT TESTED
Backup/restore:          PASS / FAIL / NOT TESTED
Cleanup ownership:       VERIFIED / NOT VERIFIED
```

Never write "PASS" merely because a program printed one line. Mark PASS only with **actual observations from the lab daemon**, recording timestamps and context. Commands in this guide are provided as learner examples and **must not be claimed as executed** unless you actually ran them.

### 27.6. Minimum deliverables for the entire lesson

A passing submission must explain two independent conclusions:

1. **Writability/persistence:** Why a volume mount lets a new container read/write existing data after deleting the old container, while the writable layer does not carry over.
2. **Recoverability/security:** Why a named volume is not automatically a backup; ownership, permissions, schema compatibility, backup/restore rehearsals, and lifecycle management are mandatory to prevent data loss from host or operator errors.

Taking a screenshot of `docker volume ls` without actually deleting/recreating the container and checking real data does not satisfy the learning goal. Running `docker compose down` without verifying whether `-v` was passed requires assessing data-loss risk before proceeding.

## 28. Conclusion

To **preserve data across container deletion and recreation**, the fundamental design decision is **never relying on the container's writable layer for data that must persist**. Choose a named volume, bind mount, or external database/storage backend matching requirements. Separate container/image lifecycles from data lifecycles, and recreate containers with **the exact mount source, destination, user permissions, and compatible schema**.

This lab guided you through three levels of proof:

1. **Filesystem comparison:** `stop/start` on the same container keeps its writable layer whereas `rm/run` does not; named volumes and bind sources follow independent lifecycles; tmpfs is strictly for temporary data.
2. **End-to-end application:** Built a Python + SQLite API, wrote a note via HTTP, ran `docker compose down` without `-v`, ran `up --no-build`, observed the container ID change while records persisted in the **named volume**.
3. **Recovery:** Stopped the writer for a controlled cold backup, restored into **another volume**, queried SQLite via a non-root reader, and reviewed limits around consistency, RPO/RTO, and failure domains.

Moving to production requires elevating assurances: immutable image releases, application-consistent backups, restore testing, versioned DB migrations, least privilege, registry/data retention, monitoring, and operational runbooks. On Swarm or multi-host setups, **local volumes do not follow tasks across nodes**; use shared/replicated storage or dedicated database failover.

A reliable workflow for inspecting and replacing containers:

```mermaid
flowchart TD
  A["App data must persist"] --> B["Identify path and real storage source"]
  B --> C["Named volume/bind/external DB<br/>with clear owner and backups"]
  C --> D["Write data and gather evidence first"]
  D --> E["Stop/quiesce, verify backups when needed"]
  E --> F["Delete exact container, DO NOT delete volume"]
  F --> G["Create new container, mount SAME source"]
  G --> H["Verify UID/GID, app readiness,<br/>old records, and new writes"]
  H --> I["Audit + restore rehearsal + retention"]
```

**The key is not a file happening to remain on a Docker host, but the ability to identify, reattach, read/write, and recover the exact dataset in a controlled way—no matter how many times the container is recreated.**

## References

The resources below serve as references when practicing on specific Docker Engine/Compose versions and storage backends. Docker CLI/Compose options, storage driver behavior, and rootless/Windows/Desktop semantics vary by version; always verify against your authorized environment.

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layers, volumes, bind mounts, tmpfs, and data lifecycles.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, copy-up, `volume-nocopy`, mount behavior, and persistence.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, Docker daemon locality, read-only mounts, and file permissions.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs data lifetime, mode/size, and Linux limitations.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `--tmpfs`, `--rm`, `--user`, and container creation.
- [Docker Docs — Docker stop](https://docs.docker.com/reference/cli/docker/container/stop/): stopping processes and timeout semantics.
- [Docker Docs — Docker start](https://docs.docker.com/reference/cli/docker/container/start/): starting an existing container.
- [Docker Docs — Docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): removing containers and volume options.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): container mount metadata, image ID, and runtime config.
- [Docker Docs — Docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): managing named volumes and volume driver options.
- [Docker Docs — Docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): name/driver/mountpoint/scope and metadata.
- [Docker Docs — Docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/): potentially data-destructive volume deletion.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `USER`, `VOLUME`, `CMD`, and image semantics.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): creating/recreating services, `--no-build`, and Compose lifecycle.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): difference between `down` and `down --volumes`.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): named volumes, explicit names/external, options.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): mounts, `user`, `read_only`, `tmpfs`, `depends_on`, `healthcheck`.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_completed_successfully`.
- [Docker Docs — Back up, restore or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): volume backup workflow and backend notes.
- [Docker Docs — Docker rootless mode](https://docs.docker.com/engine/security/rootless/): UID mapping and mount permissions.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID mapping interactions between container and host.
- [Docker Docs — Docker Swarm services](https://docs.docker.com/engine/swarm/services/): task rescheduling and local volumes across nodes.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): disk image/backend and file sharing.
- [Python Documentation — sqlite3](https://docs.python.org/3/library/sqlite3.html): connections/transactions, parameter substitution, and backup API.
- [Python Documentation — http.server](https://docs.python.org/3/library/http.server.html): standard HTTP server and warning against direct production use.
- [SQLite Documentation — Online Backup API](https://www.sqlite.org/backup.html): backing up a live DB via SQLite's provided API.
- [SQLite Documentation — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check): verifying SQLite integrity.
- [SQLite Documentation — Transactions](https://www.sqlite.org/lang_transaction.html): consistency/locking and transaction behavior.
- [SQLite Documentation — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL files, checkpoints, and filesystem constraints.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): reference example for dedicated production DB backups.
