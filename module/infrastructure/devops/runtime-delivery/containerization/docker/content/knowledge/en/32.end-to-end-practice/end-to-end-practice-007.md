# Comparing Volumes, Bind Mounts, and tmpfs by Data Lifecycle

A Docker application typically produces data with varying lifespans: database records must survive container updates, source code or configuration files need editing from the development machine, while temporary files serve only a single processing session. Putting everything into the container's writable layer or forcing a single mount type onto everything leads to at least one of these problems: **losing data on container recreation, files falling out of sync with the host, exposing sensitive data, or consuming unexpected memory**.

This hands-on lesson belongs to the **End-to-End Practice** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, images and writable layers, Docker Compose, filesystem permissions, performance, resource limits, and operational safety to answer: **when should you choose a Docker volume, bind mount, or tmpfs, and how long does each type's data survive?**

We will **create three data markers** inside one container, observe them from a second container, and then step through `stop`, `start`, `recreate`, `compose down`, and `compose down -v`. Each step predicts outcomes beforehand and verifies data afterward. The end of the lesson covers a named-volume backup/restore drill, failure scenarios, and a decision table for databases, source code, configs, and temporary files.

**Safety scope:** run experiments only on an authorized Docker Engine and inside a **fresh lab Compose project**, using files with dummy test strings. Never run `docker volume prune`, `docker system prune`, delete production volumes, or put real passwords into example files.

## Learning Objectives

After this lesson, you can:

1. Explain the differences between **image layers**, **container writable layers**, and the three mount types: `volume`, `bind`, and `tmpfs`.
2. Identify **who owns the storage**: the Docker daemon, the host filesystem, or Linux kernel memory.
3. Predict what happens to data when a container is **stopped**, **started**, **removed**, **recreated**, or brought down with Compose `down` and `down -v`.
4. Distinguish a **named volume** from an **anonymous volume** and understand when a volume becomes eligible for deletion.
5. Use Compose long syntax, `docker inspect`, and `docker volume inspect` to verify mount type, source, destination, and read/write permissions.
6. Prove two containers can share a named volume/bind path while **each container's tmpfs remains isolated**.
7. Explain why a mount can **shadow pre-existing image data**, and why an empty volume can receive initial image data via copy-up.
8. Perform a backup/restore drill on a lab volume without touching Docker's internal managed paths directly.
9. Evaluate UID/GID, read-only mounts, remote Docker daemons, Docker Desktop, SELinux, and tmpfs RAM/swap limits.
10. Design a data-storage policy for multi-container applications covering persistence, sharing, read-only, ephemeral, backups, retention, and cleanup.

## 1. Data Model: A Container Is Not a Persistent Disk

Every image consists of essentially immutable layers. When a container runs, Docker creates a **writable container layer** to hold changes outside mounts. That layer follows **that specific container's lifecycle**, not the image tag or Compose service name.

If an app writes `/app/results.json` to the writable layer:

- `docker stop` then `docker start` on **the same container**: data in the writable layer usually survives.
- `docker rm` or Compose **recreation** of the container: the old container's writable layer is destroyed.
- `docker compose down`: service containers are removed, so data stored solely in writable layers is lost with them.
- Image rebuilds or pulling newer versions never merge changes from an old container's writable layer into the new image.

**Mounts** redirect a path inside the container to separate storage with a different lifecycle. Inside a Linux container, the application still sees normal filesystem paths, while the backing data resides outside the writable layer.

~~~mermaid
flowchart TD
    A["Application inside container"] --> P{"Which path does it write?"}
    P -->|"Unmounted: /app/local.txt"| W["Container writable layer\nLost when container is deleted"]
    P -->|"/records"| V[("Named volume\nDocker-managed storage")]
    P -->|"/exchange"| B[("Bind mount\nHost directory/file")]
    P -->|"/scratch"| T[("tmpfs\nMemory-backed, per-container")]
    V --> VC["Survives remove/recreate\nuntil volume is deleted"]
    B --> BC["Follows host path\npersists until host/user deletes"]
    T --> TC["Lost when container stops\nnever use as backup"]
~~~

### 1.1. Four concepts to separate

| Storage type | Where does data reside? | Who primarily manages it? | Primary lifecycle |
| --- | --- | --- | --- |
| Writable container layer | Container's writable layer on Docker Engine | Docker Engine | **One specific container** |
| Named Docker volume | Docker daemon/driver volume backend | Docker + volume driver | **Volume object**, independent of containers |
| Bind mount | Path on the **Docker daemon host** filesystem | Host user/admin + container granted mount | **Host path**, independent of containers |
| tmpfs mount | Linux kernel memory attached to the container mount | Kernel + Docker runtime | **One container run/mount session** |

With Docker Desktop, the Linux daemon runs inside a VM with path-sharing from Windows/macOS; with a remote Docker daemon, bind sources refer to paths on **the daemon machine**, not automatically the machine running the CLI.

### 1.2. Persistence is not backup or high availability

A named volume can preserve data across dozens of recreations, yet still lose everything if the volume is deleted, the disk fails, or the host is lost without replication. A bind mount can hold vital data yet be altered directly outside Docker. **Both require backups and restore drills** whenever data has value.

Conversely, tmpfs is not a persistence mechanism. It avoids writing to the writable layer and suits short-lived scratch data; kernel/host settings can push tmpfs pages to swap, so **never promise absolute secrecy or that bytes never touch disk**.

## 2. Comparison Table: Volume, Bind Mount, and tmpfs

| Criterion | Docker volume | Bind mount | tmpfs |
| --- | --- | --- | --- |
| Storage source | Docker-managed volume object/driver | Explicit path on daemon host | Memory-backed Linux filesystem |
| Data after `stop` | **Kept** | **Kept** | **Lost** |
| Data after `start` same container | **Kept** | **Kept** | Fresh, empty mount |
| After `rm` / recreate container | **Kept**, unless volume deleted | **Kept**, unless host file deleted | **Lost** |
| After `docker compose down` | Named volume **kept** | Host path **kept** | **Lost** |
| After `docker compose down -v` | **May be deleted** if declared named/anonymous volume is in scope | **Path not deleted by Docker** | Already lost on stop |
| Two containers reading same data | Can mount shared volume | Can bind shared path | **Cannot** share one tmpfs mount |
| Easy host file editing | Should not edit Docker mountpoints directly | **Yes**, via host path | Not a normal host file |
| With remote daemon | Volume on daemon/driver side | Path belongs to **remote daemon host** | Kernel tmpfs on runtime host |
| RAM impact | Mostly disk/backend, plus page cache | Mostly disk/backend, plus page cache | **Charged to memory cgroup limit** |
| Permissions | UID/GID/mode, volume ownership | UID/GID/mode/host policy, SELinux | Mode/UID/GID/mount options |
| Best suited for | Database data, uploads, durable app state | Dev source, host-managed configs, shared host files | Scratch, session intermediates, temp files |
| Primary risks | Accidental volume deletion, host/node locality | Unintended host writes, machine-specific paths | Data loss, OOM, swap |

**Common misconception:** "persistent mount" does not mean a named volume is accessible from **every Docker node**. The `local` driver normally ties to a single Docker host. When the Swarm scheduler moves a task to another node, you need a cross-node storage strategy rather than hoping `driver: local` handles it.

### 2.1. Three questions for choosing a mount

1. Must the data **survive container deletion**? If yes, keep it out of the writable layer and tmpfs.
2. Must the data **be edited/read directly from the host**? If yes, a bind mount usually fits better than a volume.
3. Can the data **safely vanish when the container stops**? If yes and you want to avoid disk I/O, consider tmpfs with a size/quota limit.

Beyond those three questions, weigh security, backups, portability, distribution, performance, and access permissions. No single mount type is "best for every path."

## 3. CLI and Compose Syntax: Distinguishing source, target, and type

### 3.1. `docker run --mount`: explicit syntax

~~~bash
# Named volume: auto-created if absent; source is the volume name
docker run --rm \
  --mount type=volume,source=example-data,target=/records \
  alpine:3.21 sh -c 'echo sample > /records/a.txt'

# Bind: source is an absolute path on the Docker daemon host
docker run --rm \
  --mount type=bind,source=/absolute/host/path,target=/exchange,readonly \
  alpine:3.21 ls /exchange

# tmpfs: no volume name or host path source
docker run --rm \
  --mount type=tmpfs,target=/scratch,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'echo temp > /scratch/temp.txt; cat /scratch/temp.txt'
~~~

These three commands use **illustrative** paths/names; never run them blindly on a shared host. Specifically, `/absolute/host/path` must already exist before binding with `--mount`; Docker fails if the source is missing.

### 3.2. `-v` has three meanings depending on the source field

~~~bash
# Named volume
docker run --rm -v example-data:/records alpine:3.21 ls /records

# Anonymous volume: no source name, only container target declared
docker run --rm -v /records alpine:3.21 ls /records

# Bind mount: source is a host path
docker run --rm -v /absolute/host/path:/exchange:ro alpine:3.21 ls /exchange
~~~

With short `--volume/-v` syntax, a missing host path **may be auto-created as a directory by Docker**, shadowing expected files or hiding typos. With explicit `--mount type=bind`, a missing source fails clearly.

**Do not confuse:** `docker run -v /records` is an **anonymous volume**, not a bind mount to `/records` on the host. Meanwhile `docker run -v example-data:/records` uses the named volume `example-data`.

### 3.3. Compose long syntax clarifies permissions and catches host path typos

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
      - type: bind
        source: ./shared
        target: /exchange
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216

volumes:
  records:
~~~

`create_host_path: false` prevents Docker from **auto-creating** a host directory when a bind path has a typo. `read_only: true` stops the container from writing via that mount without stopping the host/other users from modifying the source. Long syntax is used in the main lab below.

### 3.4. Bind mounts and tmpfs are not named volumes

Do not declare a `tmpfs` as:

~~~yaml
volumes:
  scratch:
    driver: local
~~~

and think it is a RAM filesystem. That creates a **Docker volume** using the `local` driver unless driver options explicitly configure otherwise; it does not magically become a container tmpfs. Use `type: tmpfs` in the service mount or the service's `tmpfs:` key.

**Never take a database volume and switch it to tmpfs** just for faster benchmarks if data must persist. The `type` field directly governs lifecycle.

## 4. Lab Setup: Two Containers, Three Mount Types, One Data Source

The lab uses two services, `primary` and `observer`, in the same Compose project `storage-lab`:

- `primary` can write to `/records` (named volume), `/exchange` (bind mount), and `/scratch` (tmpfs).
- `observer` reads **the same** named volume and host bind path in **read-only** mode, while having **its own tmpfs**.
- Both run `sleep` in the foreground so you can run `docker compose exec` repeatedly without rebuilding images.
- No published ports, no Docker socket mounts, no `--privileged`, and no real credentials.

**Scope note:** the example uses `alpine:3.21` with its default user (root) to focus purely on storage lifecycles; this **is not** a production hardening setup. Later sections cover non-root users, ownership, and mount options.

### 4.1. Check your environment before creating resources

Shell commands target **POSIX shells** (Linux, macOS Terminal, or Bash/WSL on Windows Docker Desktop). In PowerShell/cmd, `$(pwd)`, quoting, and `mkdir -p` require adjustment. Containers still run Linux Alpine even when invoked from macOS/Windows.

~~~bash
docker context show
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose ls --all
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
~~~

Proceed only when certain the connected **Docker daemon/context** is a lab environment. If project `storage-lab` or matching labeled/named volumes **already exist**, pick another project name consistently across the entire lesson; **never delete existing resources** just to claim the name.

### 4.2. Create a dedicated lab directory on the host

~~~bash
mkdir -p storage-lifecycle-lab/shared storage-lifecycle-lab/backup
cd storage-lifecycle-lab
printf 'host-seed\n' > shared/from-host.txt
~~~

Structure:

~~~text
storage-lifecycle-lab/
├── compose.yaml
├── shared/
│   └── from-host.txt
└── backup/
~~~

**Important:** `shared/` must exist beforehand because we set `bind.create_host_path: false`. If the Docker Engine is a remote Linux host, `./shared` resolves on **the daemon host**; the client does not upload local laptop folders to a remote daemon. Use a local Docker/Docker Desktop lab for this example.

### 4.3. Complete `compose.yaml`

~~~yaml
services:
  primary:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
      - type: bind
        source: ./shared
        target: /exchange
        bind:
          create_host_path: false
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216

  observer:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
        read_only: true
      - type: bind
        source: ./shared
        target: /exchange
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /scratch:size=16m

volumes:
  records:
    labels:
      lesson.storage: "lifecycle-lab"
~~~

**Configuration breakdown:**

1. Top-level `volumes.records` declares a **named volume** scoped to the Compose project, defaulting to Docker's `local` driver unless specified otherwise.
2. `primary` and `observer` mount **the same named volume** at `/records`; `observer` has read-only access.
3. `./shared` is relative to the Compose project/file context and is mounted at `/exchange` in both containers; `observer` receives a `read_only` bind mount.
4. `primary` uses long tmpfs syntax `type: tmpfs` capped at **16 MiB** (16777216 bytes).
5. `observer` uses service shorthand `tmpfs`, also at `/scratch` capped at 16 MiB, which creates **a separate tmpfs instance**.
6. `sleep 86400` keeps containers running so learners can experiment; **never use `sleep` in place of real app processes in production**.
7. Never mount external host paths like `/etc`, `/var/lib/docker`, or the Docker socket—they are unnecessary to prove lifecycles.

### 4.4. Verify Compose parses cleanly

~~~bash
docker compose -p storage-lab config --quiet
docker compose -p storage-lab config
~~~

In the output, cross-check `type`, `source`, `target`, `read_only`, `create_host_path`, `tmpfs.size`, and volume `records`. This sample contains no secrets; in real projects `docker compose config` can print env/secret values, so redact sensitive fields before sharing.

If the parser rejects a tmpfs or long-bind option, check `docker compose version` and matching Compose docs; never silently drop `read_only` or switch to a mount type with a different lifecycle.

### 4.5. Start both containers

~~~bash
docker compose -p storage-lab up -d
docker compose -p storage-lab ps -a
docker compose -p storage-lab logs --tail 20
~~~

Expect `primary` and `observer` to be `running`. On the first run, Docker may pull `alpine:3.21`. **Never run on an Engine holding production data merely because the image is small**: bind/volume operations run on whichever daemon is connected.

Docker names the volume with the Compose project scope (typically `storage-lab_records`), though rather than guessing when project names vary, inspect the inventory:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
~~~

If you chose a different project name, substitute the actual volume name returned by `docker volume ls` for `storage-lab_records`.

### 4.6. Verify all three mounts via container inspect

~~~bash
docker compose -p storage-lab ps -q primary
docker inspect --format '{{json .Mounts}}' \
  "$(docker compose -p storage-lab ps -q primary)"
~~~

In the inspect JSON, check:

| Mount destination | Expected type | What to record |
| --- | --- | --- |
| `/records` | `volume` | Engine-owned volume name/source |
| `/exchange` | `bind` | Resolved host source path |
| `/scratch` | `tmpfs` | No named volume or host source |

Depending on how Docker/Compose represents tmpfs across versions, you may need to inspect `.HostConfig.Tmpfs` or `.HostConfig.Mounts` as well; **never** look at one field alone and conclude tmpfs is missing. `.Mounts` and `HostConfig` together provide Engine-verified proof.

**Note:** `docker volume inspect` may display an internal Docker daemon path. **Never edit or delete that path directly** to test lifecycles; use the volume API or container mounts.

## 5. Step 1: Write Simultaneously to All Three Locations

### 5.1. Create three markers in `primary`

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  printf "volume-alpha\n" > /records/persist.txt
  printf "bind-alpha\n" > /exchange/shared.txt
  printf "tmpfs-alpha\n" > /scratch/ephemeral.txt
  printf "layer-alpha\n" > /layer-only.txt
  echo "PRIMARY WRITE:"
  cat /records/persist.txt /exchange/shared.txt /scratch/ephemeral.txt /layer-only.txt
'
~~~

Four test files:

| File inside container | Backend | Significance |
| --- | --- | --- |
| `/records/persist.txt` | Named volume | Durable across container recreation |
| `/exchange/shared.txt` | Host bind path `./shared/shared.txt` | Visible to host and other containers |
| `/scratch/ephemeral.txt` | `primary`'s own tmpfs | Lost when `primary` stops |
| `/layer-only.txt` | Container writable layer | Survives `stop/start` of **same container**, lost on recreation |

The fourth file highlights that **writable layers differ from tmpfs**. Neither should hold state needing to survive recreation, yet they behave differently on simple `stop/start`.

### 5.2. Inspect the host bind mount from outside Docker

Inside the lab directory:

~~~bash
cat shared/from-host.txt
cat shared/shared.txt
printf 'host-second\n' > shared/edited-by-host.txt
~~~

`shared.txt` written by `primary` must appear on the host (where bind sharing is properly configured). Next, read the newly created host file from `primary`:

~~~bash
docker compose -p storage-lab exec -T primary \
  cat /exchange/edited-by-host.txt
~~~

This demonstrates a key trait of **bind mounts**: host and container access the exact same data at the linked path. Very convenient for source hot-reloading or dev configs, while also meaning the container app can modify/delete host files if the mount allows writes.

### 5.3. `observer` sees volume and bind, not `primary`'s tmpfs

~~~bash
docker compose -p storage-lab exec -T observer sh -c '
  set -eu
  echo "SHARED VOLUME:"
  cat /records/persist.txt
  echo "SHARED HOST BIND:"
  cat /exchange/shared.txt /exchange/edited-by-host.txt
  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: tmpfs from primary is visible"
    exit 1
  else
    echo "EXPECTED: observer tmpfs has no primary file"
  fi
'
~~~

Expect `observer` to read `volume-alpha` and `bind-alpha` while **not seeing** `/scratch/ephemeral.txt`. Both containers have `/scratch`, yet **identical path names do not mean a shared memory filesystem**.

Create a separate marker inside `observer`:

~~~bash
docker compose -p storage-lab exec -T observer \
  sh -c 'printf "tmpfs-observer\n" > /scratch/observer-only.txt'

docker compose -p storage-lab exec -T primary \
  sh -c 'test ! -e /scratch/observer-only.txt && echo isolated'
~~~

This proves tmpfs **isolation**, not just disappearance upon container stop.

### 5.4. Read-only does not mean the underlying data never changes

`observer` mounts the volume and bind read-only, so it **cannot write through those mounts**, e.g.:

~~~bash
# Expected permission / read-only filesystem error; test only in lab.
docker compose -p storage-lab exec -T observer \
  sh -c 'printf "should-fail\n" > /records/deny.txt'
~~~

Expect a non-zero exit code; that is **a passing result for this check**, not a Docker failure. Still, whenever `primary` or the host writes to the source, `observer` sees **the updated content**. `read_only` restricts **write access via that mount**, not an immutable snapshot.

### 5.5. Observe with read-only commands

~~~bash
docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker system df -v
~~~

`docker system df -v` reveals Docker-managed objects/storage, yet **does not** account fully for host bind-mounted filesystems or tmpfs RAM usage in a way you can simply add to Docker volume sizes. Combine with `docker stats` and OS tools to evaluate actual memory/disk consumption.

## 6. Step 2: Stop and Start **the Same Container**

### 6.1. Predict beforehand

If you merely stop `primary` and start **the exact same container** (without deleting/recreating):

| Marker | Prediction after stop/start |
| --- | --- |
| `/records/persist.txt` | **Kept**, resides in named volume |
| `/exchange/shared.txt` | **Kept**, resides on host bind path |
| `/scratch/ephemeral.txt` | **Lost**, tmpfs is unmounted when container stops |
| `/layer-only.txt` | **Kept**, writable layer of **the same container** persists |
| `observer:/scratch/observer-only.txt` | **Kept** as long as `observer` stays running without recreation |

The contrast between `/scratch` and `/layer-only.txt` is the target here: **tmpfs differs from the writable layer**, even though neither survives container deletion.

### 6.2. Record container IDs before stopping

~~~bash
docker compose -p storage-lab ps -q primary
docker compose -p storage-lab ps -q observer
~~~

Note `primary`'s ID. Then:

~~~bash
docker compose -p storage-lab stop primary
docker compose -p storage-lab ps -a
docker compose -p storage-lab start primary
docker compose -p storage-lab ps -a
docker compose -p storage-lab ps -q primary
~~~

Expect `primary`'s ID **to stay unchanged**: `start` restarts the existing container. In the lab, `sleep` runs again; in real apps, startup logic/initializers also rerun, so evaluate side effects.

### 6.3. Read all four markers again

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  echo "volume:"; cat /records/persist.txt
  echo "bind:"; cat /exchange/shared.txt
  echo "writable layer:"; cat /layer-only.txt
  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: old tmpfs marker survived stop/start"
    exit 1
  else
    echo "EXPECTED: tmpfs marker was lost"
  fi
'
~~~

Check further:

~~~bash
docker compose -p storage-lab exec -T observer \
  cat /scratch/observer-only.txt
~~~

Because `observer` was neither stopped nor recreated, **`observer`'s tmpfs** retains its file. This proves tmpfs is **scoped to one container's runtime session**, not a project-wide shared resource.

### 6.4. When might results differ?

If Compose unexpectedly replaced the container due to a config edit, the ID will change; inspect `docker compose ps -q` to verify whether you tested **starting the same container** or recreation. If an app explicitly deletes files on startup, data loss comes from **application logic**, not lack of volume/bind durability.

**Step 2 conclusion:** `stop/start` retains the writable layer and durable mounts while resetting tmpfs. Never generalize "everything outside volumes disappears on restart"—the writable layer survives on **the same container**, yet remains unreliable across deployments/recreations.

## 7. Step 3: Recreate the Container **Without Deleting the Volume**

### 7.1. Recreation differs from restart

`docker compose up --force-recreate` instructs Compose to recreate containers, whereas `docker compose restart` merely restarts existing ones. Recreation happens when:

- A new image/tag is pulled or built.
- Compose changes command, environment, or mounts.
- An operator passes `--force-recreate`.
- An orchestrator replaces a task/pod/container during rollout or failure.

**This test wipes `primary`'s writable layer.** Run it only on lab containers, never on services holding un-migrated state.

### 7.2. Record IDs before recreation

~~~bash
docker compose -p storage-lab ps -q primary
docker compose -p storage-lab up -d --force-recreate primary
docker compose -p storage-lab ps -q primary
~~~

Expect `primary`'s ID **to change**. Named volume `records` remounts onto the new container; bind path `./shared` points to the same host directory; a fresh empty tmpfs is attached. `observer` does not need recreating here.

### 7.3. Verify outputs after recreation

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  cat /records/persist.txt
  cat /exchange/shared.txt

  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: old tmpfs marker exists"
    exit 1
  fi
  if test -e /layer-only.txt; then
    echo "UNEXPECTED: old writable layer marker exists"
    exit 1
  fi
  echo "EXPECTED: volume and bind survived; tmpfs and writable layer did not"
'
~~~

| Location | After recreating `primary` |
| --- | --- |
| Named volume | **Data kept** |
| Bind mount | **Data kept** |
| tmpfs | **Old data gone** |
| Writable layer | **Old data gone** |

In Dockerfile-built apps, files baked into the **base image** still appear in the new container; those are not leftover writable-layer data. Do not confuse a `COPY config.yaml` inside the image with an application-created file lost with the old container.

### 7.4. Another scenario: container crashes and Docker spawns a new task

In Docker Swarm or other orchestrators, when a task reschedules onto another node, a `local` named volume **does not auto-migrate data** with the task. This Compose lab runs on **one Engine**, so "volume survives recreation" does not prove multi-node portability or HA.

Across multiple hosts, evaluate storage drivers, replication, access modes, database design, and backups/restores instead of relying on the word `volumes:`.

## 8. Step 4: `docker compose down`, Then `up`

### 8.1. What does default `down` delete?

In this project:

~~~bash
docker compose -p storage-lab down
~~~

Per Docker Compose CLI, default `down` stops and removes service containers along with project-owned networks. **Named volumes declared under top-level `volumes:` are not deleted by default.** Anonymous volumes are also kept by default, though without stable names the next `up` will not predictably reattach the old anonymous volume.

Bind host path `./shared` is untouched by Compose. tmpfs vanishes as soon as containers stop. Container writable layers are deleted.

### 8.2. Inspect after `down` with zero containers

~~~bash
docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
cat shared/shared.txt
~~~

Expected:

- Neither `primary` nor `observer` service container remains.
- Volume `storage-lab_records` still exists containing `persist.txt`.
- Host file `shared/shared.txt` still exists.
- `docker compose exec primary` fails because the container was removed.
- No `tmpfs` from old containers remains to inspect.

No need to poke directly into Docker's volume mountpoint to verify data; bringing the stack `up` lets the new container read it back.

### 8.3. Bring back `up` and read the data

~~~bash
docker compose -p storage-lab up -d
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  cat /records/persist.txt
  cat /exchange/shared.txt
  test ! -e /scratch/ephemeral.txt
  test ! -e /layer-only.txt
  echo "EXPECTED after down/up"
'
~~~

**Proven point:** the named volume survives **removing all containers** in the Compose project, while bind data survives on the host filesystem independent of the project. Neither tmpfs nor writable-layer files come back upon `up`.

### 8.4. `down` may leave external resources alone

In Compose, resources marked `external: true` (e.g., a named volume provisioned and owned externally) **are not** deleted by `docker compose down` or `down -v`. Still, verify ownership/scope and never rely on a single YAML flag alone to safeguard real data.

Conceptual example:

~~~yaml
volumes:
  production_data:
    external: true
    name: managed-by-platform
~~~

This **is not** a lab file. External config tells Compose to use an existing volume without creating or managing its lifecycle. **`external` does not replace backups, ACLs, or access management**; anyone authorized to run `docker volume rm` can still delete it outside Compose.

## 9. Verified Data Lifecycle Events Table

Assuming a file was created once and the application **does not itself alter/delete** the file on startup:

| Event | Writable layer | Named volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| Process keeps running | Kept | Kept | Kept | Kept |
| `docker stop` | Kept in stopped container | Kept | Kept | **Lost** |
| `docker start` same container | Kept | Kept | Kept | Fresh empty mount |
| `docker restart` same container | Kept | Kept | Kept | Fresh empty mount |
| `docker rm` container, keep volume | **Lost** | Kept | Kept | Lost |
| `docker compose up --force-recreate` | **Lost** | Kept | Kept | Lost |
| `docker compose down` | **Lost** | Kept | Kept | Lost |
| `docker compose down -v` | Lost | **Declared named volume may be deleted** | Kept | Lost |
| `docker volume rm NAME` when unused | Unrelated | **Deleted** | Unrelated | Unrelated |
| Host user deletes bind directory | Unrelated | Unrelated | **Lost** | Unrelated |
| Host reboot | No running containers; layer data depends on container survival | Kept if disk/driver intact | Kept if filesystem intact | **Lost** |
| Total disk/host failure | Likely lost | **Likely lost** | **Likely lost** | Lost |

**"Kept" does not promise database consistency** if power failed mid-write, the host filesystem suffered errors, or the app flushed improperly. A file merely still existing after restart differs from transactional durability.

### 9.1. Lifecycle is a function of the owning object

~~~text
Writable layer: container ID
Named volume:   volume name/ID + driver + host/backend
Bind mount:     host path + host filesystem
tmpfs:          container mount instance / runtime session
~~~

To predict whether data is lost, ask **"is the actual owning object being deleted/lost?"** rather than only "is the container still running?"

## 10. Step 5: Back Up the Named Volume and Run a Restore Drill

### 10.1. Why back up before demonstrating `down -v`?

A named volume is persistent storage, **not a backup**. Once deleted, Docker offers no Undo button for volumes. Before running any volume-deletion command, create an archive of the **lab volume** and **test restoring it to a separate lab volume**; only then proceed to the destructive step.

Never back up a live production database by tarring its volume while writes continue: the archive can capture an inconsistent snapshot. For PostgreSQL/MySQL/SQLite or other engines, use **database-aware backups/snapshots** and verify recovery properly.

### 10.2. Ensure nothing is writing to the lab volume

~~~bash
docker compose -p storage-lab ps -a
docker compose -p storage-lab stop
docker volume inspect storage-lab_records
~~~

In the lab, both containers only `sleep` and writes are finished, so stopping them models taking a clean snapshot. A volume could also be mounted by **other containers** outside the Compose project; verify all writers are stopped/quiesced rather than trusting `compose stop` blindly.

### 10.3. Create the archive using a read-only helper container

The `backup/` folder was created earlier. In a POSIX shell inside the **exact lab directory**, run:

~~~bash
docker run --rm \
  --mount type=volume,source=storage-lab_records,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backup",target=/backup \
  alpine:3.21 \
  sh -c 'tar -C /source -czf /backup/records.tar.gz .'

ls -lh backup/records.tar.gz
~~~

**What happens:**

- The helper container mounts the source named volume **read-only** at `/source`, preventing accidental writes.
- `/backup` bind-mounts the **host** backup folder, so the archive persists after the `--rm` helper exits.
- `tar` packages the files, including `persist.txt`, from the lab volume.
- The helper exists only for the command duration, needing no Docker socket mount or privileged mode.

If you get "invalid mount config for type bind," verify `$(pwd)` points to the lab directory, the daemon runs locally or Docker Desktop file sharing covers it, and the host backup path exists. Never "fix" this by mounting the entire host root filesystem into a container.

### 10.4. Test-restore into a **new volume**, never overwriting the active volume

First verify no volume named `storage-lab-restorecheck` exists:

~~~bash
docker volume ls --filter "name=storage-lab-restorecheck"
~~~

If it exists, pick another name; never reuse or delete an unverified volume. Once the name is free:

~~~bash
docker volume create storage-lab-restorecheck

docker run --rm \
  --mount type=volume,source=storage-lab-restorecheck,target=/restore \
  --mount type=bind,source="$(pwd)/backup",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'set -eu; tar -C /restore -xzf /backup/records.tar.gz; \
         grep -Fx "volume-alpha" /restore/persist.txt'
~~~

Expect `grep` to match `volume-alpha` and exit 0. This is a minimal **restore drill** for one file, proving the archive holds expected contents and unpacks into another volume. Real data additionally requires checksums, ACL/ownership checks, consistency validation, and booting the app against the restored data.

### 10.5. Clean up only the restore-test volume

Once the helper container self-removes and you confirm the exact test volume:

~~~bash
docker volume inspect storage-lab-restorecheck
docker volume rm storage-lab-restorecheck
~~~

**Delete only the newly created restorecheck volume**, not `storage-lab_records`. `volume rm` is not "clean all volumes"; it targets **one specific object**.

### 10.6. Resume lab containers after backup

~~~bash
docker compose -p storage-lab start
docker compose -p storage-lab exec -T primary \
  cat /records/persist.txt
~~~

Expect `volume-alpha` to still be present. Only after confirming the backup archive and restore drill succeeded should you proceed to **intentionally deleting the volume** in the lab.

**Never treat a local tar archive as sufficient protection for valuable data** unless copied to an independent device/account/failure domain. In this lab, keeping the archive on the same host is solely for practice.

## 11. Step 6: Running `docker compose down -v` Under Control

### 11.1. Verify the exact project and volume that will be deleted

**This step is intentionally destructive.** `docker compose down -v` stops service containers and also deletes **named volumes declared in top-level `volumes:`** and anonymous volumes attached to project containers within Compose's scope. If a named volume holds databases or uploads, data can be **permanently lost without a backup**.

Before proceeding, verify:

~~~bash
docker context show
docker compose -p storage-lab ps -a
docker volume inspect storage-lab_records
ls -lh backup/records.tar.gz
~~~

If context, project, or volume names do not match the lab, **stop here**. Never test this on production or a team-shared Compose project.

### 11.2. Run `down -v` and observe the volume disappear

~~~bash
# ONLY run against the storage-lab project you created and backed up/restore-checked.
docker compose -p storage-lab down -v

docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
cat shared/shared.txt
~~~

Expected result:

- `primary` and `observer` containers are removed.
- Named volume `storage-lab_records` **is gone**; `docker volume inspect` reports not found (non-zero exit is expected).
- `shared/shared.txt` **still exists on the host**.
- Both containers' tmpfs vanished when they stopped.
- `backup/records.tar.gz` remains in host `backup/` because Docker does not delete host bind sources.

**Read carefully:** `down -v` does not delete bind-mounted host directories. Still, that does not guarantee host contents are immutable; containers or users could have edited/deleted files earlier.

### 11.3. Bringing the stack back `up` creates a **new empty named volume**

~~~bash
docker compose -p storage-lab up -d

docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  if test -e /records/persist.txt; then
    echo "UNEXPECTED: old named volume marker survived down -v"
    exit 1
  else
    echo "EXPECTED: named volume was recreated empty"
  fi
  cat /exchange/shared.txt
  test ! -e /scratch/ephemeral.txt
'
~~~

Docker creates a fresh volume object matching the project's `volumes.records` config. The name may look **identical to the old name** `storage-lab_records`, yet **the data is gone**. Thus checking only whether **the volume name exists** is insufficient to prove data survival or restore.

### 11.4. Restore the archive back into the fresh volume — lab only

~~~bash
docker compose -p storage-lab stop

docker run --rm \
  --mount type=volume,source=storage-lab_records,target=/restore \
  --mount type=bind,source="$(pwd)/backup",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'set -eu; tar -C /restore -xzf /backup/records.tar.gz; \
         grep -Fx "volume-alpha" /restore/persist.txt'

docker compose -p storage-lab start
docker compose -p storage-lab exec -T primary \
  cat /records/persist.txt
~~~

This illustrates that **data does not magically return after `down -v`**. It reappeared only because you **actively restored** it from the archive.

In production, never restore by untarring straight into a live or populated database volume. Follow application/database-aware procedures with overwrite/merge decisions, consistency checks, and change approvals.

### 11.5. Clean up only lab Docker objects

Once done with the lesson, verify the exact project and confirm the test named volume is no longer needed:

~~~bash
docker compose -p storage-lab ps -a
docker compose -p storage-lab down -v
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
~~~

**Never** run `docker system prune` or `docker volume prune --all` to "clean up the lab"; those affect the entire Docker Engine and can wipe other projects.

Host directories `shared/` and `backup/` **still exist**. You may keep them as evidence, or delete only that exact lab directory after verifying no valuable files remain inside. This lesson avoids prescribing `rm -rf` with guessed paths to prevent accidental workspace deletion.

## 12. Named Volumes and Anonymous Volumes Are Not the Same

### 12.1. A named volume can always be looked up by name

Example:

~~~bash
docker volume create storage-lab-named-demo
docker volume inspect storage-lab-named-demo
~~~

A named volume has a stable identity on a Docker daemon/driver. You can mount it on container A and later container B by exact name, respecting concurrency/driver limits. It **does not vanish** merely because container A stopped.

**Only after confirming this exact volume is your unused test volume**:

~~~bash
docker volume rm storage-lab-named-demo
~~~

If a volume with that name already existed, neither create nor delete it; pick a distinct new name.

### 12.2. Anonymous volumes lack stable human-chosen names

~~~bash
# Expected to create an anonymous volume mounted at /anonymous.
docker run --name storage-lab-anonymous \
  -v /anonymous \
  alpine:3.21 sh -c 'echo anonymous-value > /anonymous/value.txt'

docker inspect --format '{{json .Mounts}}' storage-lab-anonymous
~~~

Once the container exits, the anonymous volume may still persist **after the container stops**. Docker assigns it a random name; it **is not tmpfs** and **does not vanish on container exit** merely because its name is obscure.

To clean up the anonymous volume **along with the test container**:

~~~bash
docker rm -v storage-lab-anonymous
~~~

`docker rm -v` removes associated anonymous volumes, yet **does not delete named volumes** merely because the container mounted them. Use the right flag and remember data can still matter even in an anonymous volume.

### 12.3. `--rm` with anonymous volumes

~~~bash
docker run --rm -v /anonymous \
  alpine:3.21 sh -c 'echo temporary-anon > /anonymous/value.txt'
~~~

When the container exits and `--rm` auto-removes it, Docker also removes the anonymous volume created for that container per auto-remove rules (unless referenced elsewhere under Docker semantics). This differs sharply from running without `--rm`.

**Do not infer:** "because `--rm` can delete an anonymous volume, named volumes also disappear." Named volumes follow their own lifecycle.

### 12.4. Compose anonymous volumes across `down`/`up`

Per Docker docs, `docker compose down` by default **does not delete anonymous volumes**, yet lacking a stable source name in the manifest, the next `up` **does not automatically remount** the old anonymous volume. This creates the illusion of "lost data" while old volumes keep consuming disk orphaned from the service.

**Guidance:** for data needing identification or recovery, use **named volumes with explicit owners and backup policies**. Never pick anonymous volumes merely for shorter YAML.

## 13. Extra Experiment: Mounts Shadowing Image Data and Volume Copy-Up Rules

### 13.1. A mount can shadow files already present in the image

Suppose an image contains:

~~~text
/etc/passwd
/etc/profile
/etc/alpine-release
~~~

Mounting a bind mount or tmpfs **at `/etc`** **shadows** those underlying original files inside the container. Docker does not delete them from image layers, yet processes cannot see them at that path while the mount is active.

Common beginner mistakes caused by this:

- Bind-mounting `./src` onto `/app`, hiding dependencies `COPY`'d into the image.
- Mounting an empty directory onto the path holding entrypoint binaries/configs.
- Mounting tmpfs onto a directory where the app expects static config files.

**Fix:** mount **strictly the data directory needing writes/sharing**, never overwriting paths holding image executables or read-only configs unless intended.

### 13.2. Empty volumes usually copy initial image data

Per Docker Engine semantics, creating **an empty volume** and mounting it onto a container directory that **already holds files** usually triggers Docker to **copy existing files from the image directory into the volume** on first use (unless `volume-nocopy` is set).

Lab experiment:

~~~bash
# First pick a distinct name to avoid colliding with existing volumes.
docker volume ls --filter "name=storage-lab-copyup"
docker volume create storage-lab-copyup

docker run --rm \
  --mount type=volume,source=storage-lab-copyup,target=/etc \
  alpine:3.21 \
  sh -c 'test -f /etc/passwd && echo "copy-up observed"'

docker volume inspect storage-lab-copyup
~~~

Expect `/etc/passwd` to appear in the volume because Alpine's `/etc` holds files and the volume started empty. This is **strictly a copy-up demo**; never mount `/etc` as data storage in a real app.

### 13.3. `volume-nocopy`: empty volume shadows original data

Create **another new volume** after checking the name is unused:

~~~bash
docker volume ls --filter "name=storage-lab-nocopy"
docker volume create storage-lab-nocopy

docker run --rm \
  --mount type=volume,source=storage-lab-nocopy,target=/etc,volume-nocopy \
  alpine:3.21 \
  sh -c 'test ! -e /etc/passwd && echo "empty volume obscures image /etc"'
~~~

Copy-up is disabled, so the fresh volume **receives no `/etc/passwd` from the image**. This illustrates how identical volume mount types yield different initial contents **depending on `nocopy`**.

After verifying **both exact lab volumes**:

~~~bash
docker volume rm storage-lab-copyup storage-lab-nocopy
~~~

**Warning:** in real apps, placing an empty volume over `/etc` breaks user/cert/config resolution. These commands run one-off Alpine containers, never production services.

### 13.4. Bind mounts and tmpfs have no equivalent copy-up

Binding an empty host folder onto an image path containing files shadows the image contents; Docker **does not auto-copy** image files into host paths like empty-volume population does. tmpfs likewise shadows underlying files and starts as a fresh session filesystem.

That is why a successful Dockerfile `COPY` **does not guarantee** files remain visible at runtime if a mount covers the same destination.

## 14. Permissions and Safety: Same Mount Concept, Different Consequences

### 14.1. Bind mounts can directly modify the host filesystem

In the lab, `primary` can write to `./shared`. If the container or app is compromised, it can **edit or delete files in that bind directory** within host filesystem/Engine limits. This is not a Docker bug: sharing read/write access between host and container is the very purpose of writable bind mounts.

Safeguards:

- Bind **only the exact directory/file needed**; never mount `/`, `/etc`, `$HOME`, or repos holding credentials.
- Use `read_only: true` when the app only reads configs/assets.
- Pre-create host paths explicitly, verify existence, and set `bind.create_host_path: false` to catch typos.
- Review UID/GID, SELinux/AppArmor, and user namespaces/rootless Engine settings.
- Keep sources recoverable (Git, backups) with controlled file permissions and secret scanning.

Read-only config file bind example:

~~~yaml
services:
  api:
    image: example/api:1
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

This is an architectural template (`example/api:1` is not guaranteed to exist). `./config/app.yaml` **must already exist** on the Docker daemon host per bind rules. If missing while short `./config/app.yaml:/etc/...` auto-creates a directory, runtime fails with "not a directory" or unreadable config.

### 14.2. Volumes still require ownership design

A named volume does not automatically make concurrent writes safe across containers. If `primary` and another worker both mount a volume read/write, they can **overwrite or corrupt each other's data** without locking/transaction semantics.

Match the mechanism to the need:

| Need | Guidance |
| --- | --- |
| Single database writer process | Dedicated persistent volume for DB process, DB-aware backups |
| App only reads shared data | Mount volume `read_only` on readers |
| Multiple writers | Protocol/locking/transactions/driver supporting concurrent writes |
| Non-root container | Provision owner/mode/ACLs for the target UID/GID |
| Multi-node Swarm | Shared/replicated storage or HA data service; never rely on `local` driver |
| Critical data | Backups, restore drills, retention, access control, auditing |

### 14.3. Non-root users and mount ownership

In a container built with:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /records /scratch && \
    chown 10001:10001 /records /scratch
USER 10001:10001
CMD ["sleep", "86400"]
~~~

The app runs as UID/GID 10001. Once you mount a volume, bind mount, or tmpfs onto those paths, **the mount carries the storage's ownership/mode**, which can override image-level permissions. A fresh named volume may inherit initial files/metadata via copy-up, whereas a bind mount enforces **the actual host path's permissions**; never expect Dockerfile `chown` to change a host bind source.

For tmpfs, mount options can be specified where Compose/Engine supports them:

~~~yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
    tmpfs:
      - /scratch:mode=0700,uid=10001,gid=10001,size=16m
~~~

These target Linux tmpfs; actual permissions depend on kernel/runtime and Compose version. **Verify with `id` and `stat` inside the actual container**, not just YAML. Never fix permissions using `chmod -R 777` or `--privileged`.

### 14.4. SELinux and bind-mount labels

On Linux hosts enforcing SELinux, bind mounts can raise `permission denied` even with permissive mode bits. Docker supports relabeling options `:z` (shared) or `:Z` (private) where appropriate, yet **never apply them blindly to sensitive system/host directories** because relabeling can impact host processes and other containers.

In Compose, verify SELinux relabeling support in your tool/version and policy. **Never disable SELinux globally** just to work around a misconfigured bind mount.

### 14.5. The writable layer is not for "temporary is fine forever"

`/layer-only.txt` showed that the writable layer survives `stop/start` yet disappears on recreation. Saving job outputs, DB files, or user uploads into the writable layer ties data to a specific container ID and complicates backup/restore.

Where each goes:

- Durable data → named volume / managed storage.
- Dev source code or host-managed configs → bind mount (`read_only` whenever possible).
- Disposable scratch on stop → size-limited tmpfs.
- Logs → stdout/stderr + centralized logging pipeline/retention; never treat the writable layer as long-term log storage.

### 14.6. Docker volume drivers can swap the backend

`type: volume` describes the **Docker-managed volume interface**, while the backend can be `local`, a plugin, or another storage provider. Performance, locality, backups, and multi-node behavior depend on the exact driver.

**Never treat "volumes are always local disk" as an absolute rule**; Docker's default `local` driver is common, while other drivers require checking docs and consistency guarantees. High-latency storage backends may violate database fsync/locking assumptions.

## 15. tmpfs: Fast and Ephemeral, Not "Unlimited RAM"

### 15.1. tmpfs keeps data in a memory-backed filesystem

Docker tmpfs mounts on Linux use kernel tmpfs. They bypass the writable layer and lose contents on container stop. Useful for:

- Per-request/job temporary files that can be regenerated.
- Pipeline intermediate data unneeded after the process exits.
- Scratch space for decompression/transcoding.
- Apps needing a writable temp path under a read-only root filesystem.

However, **unsuitable** for databases needing durable writes, user uploads, or sole copies of job outputs not yet pushed to durable storage.

### 15.2. `tmpfs-size` caps the filesystem, not extra container RAM

In the lab:

~~~yaml
- type: tmpfs
  target: /scratch
  tmpfs:
    size: 16777216
~~~

The 16 MiB cap is a filesystem quota, **not** 16 MiB of bonus RAM outside the container's memory cgroup. Docker docs confirm tmpfs usage **counts against the container memory limit**; heavy tmpfs writes alongside large app heaps can trigger RAM exhaustion/OOM.

Conceptual budget example:

~~~text
Container memory limit:       256 MiB
App heap/native allocations:  200 MiB
tmpfs writes:                  48 MiB
Other memory/overhead:         24 MiB
Total demand (illustrative):  272 MiB > 256 MiB
~~~

These numbers are **illustrative**; kernel reclaimable caches and accounting differ in detail. The point is proving `tmpfs-size=64m` **does not** give you 64 MiB exempt from cgroup limits.

### 15.3. Swap effects: never guarantee "it never touches disk"

Per Docker docs, kernel memory management **can page tmpfs data out to swap**, meaning contents may hit disk at the swap layer. Using tmpfs shortens data lifetime and avoids normal disk persistence, **not guaranteeing secrets are absent from every storage medium**.

When handling credentials or session secrets:

- Use Docker secrets or an appropriate secret manager.
- Audit swap/encryption/host hardening, core dumps, and logging.
- Never print secrets to stdout, CLI args, image layers, or CI artifacts.
- Enforce TTLs, rotation, ownership, and least privilege.
- Define the threat model clearly (host admin, compromised container, memory dumps).

### 15.4. tmpfs cannot be shared across containers like a volume

Mounting `/scratch` on three containers gives each container **its own isolated tmpfs**. You cannot use generic tmpfs mounts as a shared queue or file-exchange bus across containers.

When two containers must exchange data:

- Named volumes allow shared mounting (requiring concurrency/ACL management).
- Bind mounts expose a shared host directory (requiring host protection).
- Network APIs, queues, or object storage usually fit cross-workload data exchange better, especially across nodes.

### 15.5. tmpfs depends on the Linux runtime

Per Engine docs, Docker tmpfs mounts work only on **Linux containers**. Docker Desktop on macOS/Windows runs a Linux Engine in a VM to provide tmpfs; that **does not** turn tmpfs into a RAM folder visible on the macOS/Windows host via bind paths.

Never copy `--tmpfs` commands onto **Windows containers** expecting portability. For Windows Engines, pick platform-appropriate storage strategies and consult matching docs.

### 15.6. tmpfs with healthchecks and read-only root filesystems

Configuring:

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
    tmpfs:
      - /tmp:size=16m
~~~

lets the app use `/tmp` as writable scratch while keeping the root filesystem read-only. If the app also writes to `/var/cache`, `/var/run`, or home directories, add targeted writable mounts instead of turning `read_only: false` on the whole filesystem just for one temp path.

**Caution:** healthchecks/test scripts may create temp files; some runtimes require `/tmp` mode `1777`. Test with your actual image's UID/mode rather than assuming temp writes always succeed.

## 16. Docker Desktop, Remote Daemons, and Multi-Node Environments

### 16.1. Docker Desktop does not turn a bind path into a volume

On Windows/macOS, Docker Desktop shares selected host paths into its Linux VM. When binding `./shared:/exchange`:

- Files remain in your Windows/macOS project directory via Desktop's file sharing.
- Performance and filesystem events (file watching, metadata) can differ from native Linux ext4.
- UID/GID/permission mapping must be tested; Windows ACLs and Linux mode bits are not identical.
- Docker Engine `local` volumes usually reside inside Docker Desktop's VM-managed storage, **not** in your host `./shared` directory.

Thus for **hot-reloading host source edits**, bind mounts fit better than named volumes. For **databases doing heavy small random writes**, named volumes inside the VM often outperform cross-VM bind mounts, though you should benchmark your exact workload/platform.

### 16.2. Remote Docker Engine: bind sources live on the daemon host

Suppose laptop A holds `/home/user/project/shared`, while Docker CLI points to a daemon on server B. Running:

~~~bash
docker run --mount type=bind,source=/home/user/project/shared,target=/exchange ...
~~~

makes the Engine check that path on **server B**, without uploading files from laptop A. If the path is absent on B, long bind syntax fails; if an unrelated path with the same name exists on B, the app reads **the wrong dataset**.

**Safe approach:** verify `docker context show`, storage sources, and topology; use registries, Docker volumes, configs/secrets, or explicit data sync mechanisms. Never "fix" this by exposing an unencrypted Docker TCP API to the Internet.

### 16.3. Swarm service tasks can move between nodes

| Mount type | When a task moves from Node A to Node B |
| --- | --- |
| Local named volume | Node B may have a **different empty volume with the same name** |
| Bind mount | Path must exist on B; may hold different data or deny access |
| tmpfs | New task starts with a fresh empty tmpfs |
| External shared/replicated storage | Depends on driver/protocol/consistency and application |

This explains why "volume survived recreation on one host" **does not** prove an app has HA on a Swarm cluster.

### 16.4. Bind mounts and CI/CD runners

In CI:

- Source code/build context usually lives in the runner workspace.
- BuildKit `RUN --mount=type=cache` uses **build cache**, not Compose runtime named volumes.
- Runtime bind mounts in test containers resolve against the daemon host the runner talks to.
- Self-hosted runners can leave host files behind after jobs; clean only owned paths, never wiping shared workspaces.

If publishing an image for deployment elsewhere, never depend on bind-mounting `./src` that existed only on the runner. Source/artifacts must be **COPY'd into the final image** or supplied via explicit deployment storage/config.

### 16.5. Correctness before performance tuning

Teams sometimes want to move durable data onto tmpfs to cut disk I/O. Instead of putting a database on tmpfs:

- Keep only **scratch/temp** in tmpfs while keeping durable data on volumes/databases.
- Use proper database transactions, logging, and checkpoints.
- Measure actual disk latency, batch sizes, memory pressure, and swap.
- Use external durable storage when sharing across hosts.
- Rehearse backups/restores and failure/restart tests before declaring an optimization safe.

**A fast benchmark never validates choosing the wrong storage lifecycle.**

## 17. Diagnosing Storage Errors by Symptom

### 17.1. Decision flowchart

~~~mermaid
flowchart TD
    A["Container I/O error or data loss?"] --> B["Inspect Mounts + Compose config + Docker context"]
    B --> C{"Which path type?"}
    C -->|Volume| D["Check name/driver/labels/owner/refs"]
    C -->|Bind| E["Check host source path/ACL/UID/SELinux"]
    C -->|tmpfs| F["Check session, size, memory/swap"]
    C -->|No mount| G["Is it the writable layer?"]
    D --> H{"Lost after recreate/down?"}
    H -->|Yes| I["Changed project/volume name? down -v? different node?"]
    E --> J{"File missing/unwritable?"}
    J -->|Yes| K["Missing source, mount shadowed file, read-only/permissions"]
    F --> L{"Temp lost/OOM?"}
    L -->|Yes| M["Expected tmpfs lifecycle? Check cgroup memory + workload"]
    G --> N["Move durable data to owned persistent storage"]
    I --> O["Fix exact object; check backup/restore"]
    K --> O
    M --> O
    N --> O
~~~

### 17.2. Quick error matrix

| Symptom | Hypothesis | First check / command |
| --- | --- | --- |
| `invalid mount config for type "bind"` | Missing host path or syntax error | `docker context show`, `ls -ld ./shared` |
| `not a directory` mounting config | Host source is a directory while target expects a file | Inspect path types; use long bind syntax |
| `permission denied` writing bind | UID/GID/ACL/SELinux/noexec or `ro` | `id`/`stat`, inspect mount `RW` |
| `Read-only file system` | `read_only` mount or rootfs | Inspect `Mounts`/`ReadonlyRootfs` |
| Image file missing after mount | Bind/tmpfs/volume shadowed the path | Inspect target and source contents |
| Empty volume after `docker compose up` | Changed `-p`, earlier `down -v`, different volume/host | Volume list/labels/project/context |
| Empty volume when Swarm moves node | Using non-replicated `local` driver | Node/task placement + volume driver |
| Volume gone after `down -v` | Named volume intentionally deleted | Backup/restore records |
| Anonymous volume keeps using disk | Default `down` does not remove anonymous volumes | `docker volume ls`, owner inventory |
| tmpfs file gone after restart | **Expected behavior** per lifecycle | Check events/container ID; switch storage if durability needed |
| tmpfs reports `No space left on device` | Exceeded `tmpfs.size`/inode cap | `df -h /scratch` inside container |
| Container OOMs with large tmpfs | Memory cgroup limit + app allocations | `docker stats`, OOMKilled/memory metrics |
| Host file remains after `down -v` | Host bind paths are not deleted by Compose | Check host path; expected behavior |
| Dockerfile `chmod` fails to fix volume permissions | Mount retains source permissions | Inspect uid/gid/mode; provision storage |
| Mac/Windows bind behaves differently from Linux | Docker Desktop file sharing/UID mapping | Docker Desktop settings, host/VM |
| Backup helper misses host archive | Bind source resolves on remote daemon or wrong cwd | Context + absolute host path |
| `volume is in use` | Running/stopped container still references it | `docker ps -a --filter volume=NAME` |
| Disk usage stays high after deleting containers | Data lives in named volumes/host binds | `docker system df -v` + host disk metrics |

Error messages above are common examples; different Docker Engine/Compose/OS versions phrase errors differently. **Never diagnose solely from one word in stderr** without inspecting the mount's source and target.

### 17.3. Read-only inspection commands before modifying storage

~~~bash
docker context show
docker compose -p storage-lab config
docker compose -p storage-lab ps -a
docker volume ls
docker volume inspect storage-lab_records
docker system df -v
~~~

For a running container:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig}}' CONTAINER_NAME
~~~

`CONTAINER_NAME` is a placeholder. Inspecting `HostConfig` can reveal sensitive environment variables, paths, and configs; **never dump full output into public logs**. Share only redacted relevant fields.

### 17.4. Check permissions using the process's actual UID

In images with POSIX utilities:

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  id
  ls -ld /records /exchange /scratch
  ls -l /records /exchange
'
~~~

For non-root apps, check **the effective runtime ID** via `docker inspect .Config.User` and inside the container. `permission denied` can stem from:

- Incompatible host bind directory owner/mode.
- Named volume initialized by root.
- Read-only target path/mount.
- SELinux policy denying access despite mode bits.
- Rootless/user namespace remapping shifting expected UIDs.
- tmpfs `mode`/`uid`/`gid` mismatching the runtime user.

Never run `chmod -R 777` on production data; enforce ownership and least privilege.

### 17.5. Database fails to start after changing mounts

Suppose PostgreSQL reports re-initialization or permission errors. Never follow this sequence:

~~~text
DB fails -> docker compose down -v -> up -> "database is fresh"
~~~

Because `down -v` **can wipe named database volumes holding real data**. Instead:

1. Stop writes and put the service in a safe state.
2. Verify actual Docker context, project, and volume source.
3. Read DB logs and check ownership, version, and schema.
4. Compare volume objects before and after deployment.
5. Rehearse backup/restore in an isolated environment without overwriting the live volume.
6. Recover the service using a DB-specific runbook and rollback plan.

### 17.6. tmpfs is mounted yet the app still fills up the disk

Not every temporary file lands in `/scratch`. Apps or dependencies may write to `/tmp`, `/var/tmp`, `/root/.cache`, user home, or log files on the writable layer.

**How to investigate:** trace actual write paths via configs/logs/metrics, inspect `Mounts`, `docker system df -v`, and host disk usage. Mount tmpfs only on **exact paths the app is configured to use**, never across the root filesystem or binary directories "just to catch all temp files."

## 18. Design Scenarios for Real Applications

### Scenario 1 — PostgreSQL database surviving image upgrades

Requirement: DB data must survive image/container updates, support backups/restores, and allow writes only from the DB service.

**Choice:** named volume or durable storage backend/managed DB. Compose DB services typically mount `PGDATA` per official version docs. **Never** put a database directory on tmpfs; bind mounts fit only when host paths, permissions, and backups are strictly managed.

Risks: `docker compose down -v`, changing Compose project names, wrong `PGDATA` path, moving nodes with `local` volumes, incompatible DB migrations. Never treat `volumes:` alone as complete HA.

### Scenario 2 — Source code edited on laptop, hot-reloaded in container

Requirement: edit files in a host IDE and see updates immediately in a dev container; files live in Git.

**Choice:** bind-mount only the edited source path:

~~~yaml
services:
  dev:
    image: example/dev:1
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        bind:
          create_host_path: false
~~~

Risks: shadowing `node_modules`/`venv`/image artifacts, file-watching quirks on Docker Desktop, UID/GID/permission mismatches. **Production** should build immutable images from source instead of relying on laptop bind mounts.

### Scenario 3 — Nginx configuration file managed by the host

Requirement: host admins manage `nginx.conf`; the container only reads it and must not modify it.

**Choice:** bind-mount **that specific file** with `read_only: true` and a reload/recreate workflow. Across multi-node Swarm, prefer **Docker configs** or config distribution rather than assuming every node maintains the same host file path.

Risks: missing host path auto-created as a directory, shadowing default image configs, edits bypassing change management. A read-only bind does not make the file immutable: the host can still edit it.

### Scenario 4 — Per-request image/video processing scratch

Requirement: intermediate files can be regenerated, reduce disk I/O, unneeded after worker stops.

**Choice:** tmpfs with a size quota and memory budget; durable outputs must be **pushed to volumes/object storage** before marking the job complete.

Risks: oversized files exceeding quota, memory OOMs, swap exposure, losing intermediates on restart. If jobs require resuming, checkpoint to durable storage rather than tmpfs.

### Scenario 5 — Customer uploads across multiple replicas

Requirement: a user uploads an image to API replica A, and subsequent reads hit replica B on another host.

**Insufficient:** tmpfs or per-node local named volumes. A bind mount on Node A is likewise invisible on Node B.

**Choice:** object storage, shared storage with compatible consistency semantics, or a dedicated data service, with metadata transactions, access controls, and backups per requirements.

### Scenario 6 — Large regenerable temporary cache

Requirement: 20 GiB cache of regenerable data inside a container with a 1 GiB memory limit.

**Avoid:** 20 GiB tmpfs, because filling the cache causes OOM; tmpfs quotas do not add cgroup RAM.

**Choice:** cache directory on a volume or disk-backed storage with a disk budget, eviction TTL, quota/GC, or a smaller cache. "Non-durable" data does not belong on tmpfs when it is huge.

### Scenario 7 — Ephemeral session keys or tokens

Requirement: sensitive material needed only while the app runs.

**Possible approach:** secret managers / Swarm secrets / Kubernetes Secrets mounting appropriate files, plus tmpfs scratch within your threat model if needed. Never rely on `tmpfs` alone to guarantee zero disk presence: swap, logs, memory dumps, and host-level access still require controls.

### Scenario 8 — CI runner generating test reports and artifacts

Requirement: tests run in a container, yet reports must be collected by the CI runner after the container exits.

**Choice:** bind-mount an artifact output directory **on the daemon/runner host** with matching permissions, or use `docker cp`/artifact exporters. On tmpfs, reports disappear when the container stops; in an unnamed writable layer, `--rm` deletes outputs before CI collects them.

### Scenario 9 — Production application log files

Requirement: centralized logging, retention, and traceability after container recreation.

**Preference:** log to stdout/stderr via Docker logging pipelines/central collectors. If an app must write log files, pair a mount with rotation and permission policies; never let logs fill up the writable layer.

### Scenario 10 — Docker Desktop setup on Windows

Requirement: Windows IDE edits files while Linux containers read/write dev sources.

**Choice:** bind paths via Docker Desktop file sharing/WSL2 per documentation. Distinguish Docker's Linux VM volumes from Windows host directories; never paste Linux paths like `/home/user/...` into PowerShell without checking which filesystem owns the path.

### Scenario 11 — Backing up a continuously writing volume

Requirement: zero lost database transactions.

**Insufficient:** tarring `/var/lib/docker/volumes/...` directly or mounting the volume `ro` in a helper while the DB writes. Backups may be inconsistent.

**Choice:** DB-native dumps, filesystem snapshots with quiescing/WAL strategies, restore tests, and PITR matching RPO/RTO.

### Scenario 12 — An image directory appears "empty" after adding a mount

Requirement: the app needs config files `COPY`'d into `/app/config`.

**Cause:** Compose bind `./config:/app/config` with an empty host `./config` shadows image contents, or `volume.nocopy` creates an empty volume at that path.

**Fix:** decide whether host or image owns the config; remove the wrong mount, mount a single file, or initialize properly. Never try to fix this with `docker volume prune`.

## 19. Combined Design: One Container Using All Three Mount Types

A real deployment may use volume, bind, and tmpfs **simultaneously**:

~~~yaml
services:
  app:
    image: registry.example.com/team/app:1.2.3
    user: "10001:10001"
    read_only: true
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 67108864
    environment:
      APP_DATA_DIR: /var/lib/app
      APP_CONFIG_FILE: /etc/app/app.yaml
      TMPDIR: /tmp

volumes:
  app-data:
~~~

This is an **architectural template** (image/registry do not exist, and healthchecks/networks/secrets/deployment policies are omitted so it is not a complete production stack). Runtime UID 10001 needs write access to `/var/lib/app` and `/tmp`; the host must already hold `./config/app.yaml` before deploy.

| Path | Mount | Lifecycle requirement |
| --- | --- | --- |
| `/var/lib/app` | Named volume | Data surviving rollouts |
| `/etc/app/app.yaml` | Read-only bind | Host/config-delivery managed |
| `/tmp` | tmpfs | Scratch discarded on container stop |
| Other paths | Read-only root filesystem | Restricts writes outside allowed areas |

**No single mount "beats" the others**: classify every path by business function, owner, retention, security, and backup needs. Whenever updating images or Compose files, confirm no mount shadows executables or configs.

## 20. Hands-On Exercises and Comprehension Checks

### Exercise A — Predict data before running

Suppose a container has:

~~~text
/app/session.log        writable layer
/records/orders.db      named volume
/exchange/site.txt      bind mount
/scratch/work.bin       tmpfs
~~~

Predict which files survive after:

1. `docker stop`, then `docker start` on the same container.
2. `docker restart` on the same container.
3. `docker rm` then recreating the container with **the same named volume and bind source**.
4. `docker compose down` then `up` with **the same project name**.
5. `docker compose down -v` then `up` with a fresh empty named volume.
6. The host deletes the bind source path.
7. The host is permanently lost with no backup.

**Requirement:** explain in terms of **storage-owning objects**, not just "kept/lost."

### Exercise B — Read Compose YAML and classify types

~~~yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - cache-data:/var/lib/app
      - ./src:/workspace/src:ro
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 33554432

volumes:
  cache-data:
~~~

Answer:

1. Which entry is a named volume?
2. Which is a bind mount, and which host actually stores `./src`?
3. Which uses a 32 MiB tmpfs?
4. Who does `:ro` block from writing—does it stop the host IDE from editing code?
5. Which survive `down`? What changes under `down -v`?
6. If CI uses a remote daemon, is `./src` guaranteed to be the runner's repo folder?

### Exercise C — Two containers sharing a source lab

Execute sections 4–5 on a lab Engine:

1. Create `./shared` before `docker compose up`.
2. Write the three markers from `primary`.
3. Prove `observer` reads the named volume and bind path.
4. Prove `observer` cannot see `primary`'s tmpfs file.
5. Write an isolated file in `observer`'s tmpfs and prove `primary` cannot see it.
6. Verify `observer` cannot write to `read_only` mounts.
7. Use `docker inspect` to record a table of mount type/source/target/RW.

**Criterion:** report must include **container IDs**, actual paths, expected vs. observed results, and conclusions on **sharing**, not just a `docker ps` screenshot.

### Exercise D — Distinguish `stop/start` from `recreate`

Following the lab:

1. Write `/layer-only.txt` and `/scratch/ephemeral.txt`.
2. Stop `primary`, start **the same container**, compare all four files.
3. Record container ID, run `docker compose up --force-recreate primary`, compare again.
4. Explain why `/layer-only.txt` survived step 2 yet disappeared in step 3.
5. Explain why volume/bind survived both.
6. Note the exception when application startup code deletes files itself.

### Exercise E — How do `down` and `down -v` differ?

Given:

~~~yaml
services:
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./config:/etc/app-config:ro
volumes:
  db-data:
~~~

Do not run this against a real DB. Predict:

1. After `docker compose down`, does `db-data` remain?
2. After `docker compose down -v`, can `db-data` be deleted?
3. Does Compose delete `./config`?
4. If `db-data` is marked `external: true`, how does its lifecycle change?
5. Why shouldn't you run `-v` to "reset" without checking backups?
6. Across multiple nodes, does a `local` volume auto-sync?

### Exercise F — Backup and restore drill

Using a **verified lab named volume**:

1. Stop writers so data does not change mid-backup.
2. Create `backup/records.tar.gz` via a read-only helper container.
3. Restore into a **fresh test volume**.
4. Compare marker content before/after.
5. Only after the restore drill succeeds, test `down -v` on the **lab project**.
6. Verify the new named volume is empty, then restore the archive into it.
7. Explain why tarring an actively written database is not a consistent backup.

**Criterion:** learners must never touch `/var/lib/docker/volumes` directly and never run global volume prunes.

### Exercise G — Named vs. anonymous volumes

Explain the behavior of:

~~~bash
docker run --name anon-example -v /data alpine:3.21 true
docker run --rm -v /data alpine:3.21 true
docker run --name named-example -v example-data:/data alpine:3.21 true
~~~

These are descriptive commands; **do not run if names belong to others**. Answer:

- Which command creates an anonymous volume?
- Which creates a named volume?
- When the container stops before deletion, which data persists?
- What is the scope of `docker rm -v anon-example`?
- Does `docker rm -v named-example` delete named volume `example-data`?
- Why might an anonymous volume still hold data needing backup?

### Exercise H — Mounts shadowing image files

Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /app/config && \
    echo 'mode=stable' > /app/config/default.conf
CMD ["cat", "/app/config/default.conf"]
~~~

Compose mount:

~~~yaml
services:
  app:
    image: example/app:1
    volumes:
      - ./config:/app/config
~~~

Suppose `./config` is empty. Why is `default.conf` missing at runtime even though Dockerfile `RUN` created it? Compare:

- Binding an empty host directory.
- Mounting an **empty named volume** with default copy-up.
- Mounting an empty named volume with `volume.nocopy: true`.
- Mounting tmpfs onto the same path.

Propose the right config when the host only needs to override **one config file** without shadowing the whole directory.

### Exercise I — Non-root and filesystem permissions

An image runs `USER 10001:10001`, mounting:

~~~yaml
volumes:
  - type: bind
    source: ./data
    target: /data
  - type: tmpfs
    target: /tmp
    tmpfs:
      size: 16777216
~~~

The app reports `permission denied` at `/data/cache`. Do the following:

1. Use `id`/`ls -ld`/inspect to find runtime UID and mount source.
2. Distinguish image directory mode/owner from host source directory mode/owner.
3. Propose proper UID/GID/ACL provisioning.
4. Explain why `chmod -R 777`/`--privileged` are inappropriate.
5. If the host enforces SELinux, which policy layer needs checking?
6. If the app needs only scratch space, which path should use tmpfs and with what permissions?

### Exercise J — Evaluating tmpfs memory

A container has a 512 MiB memory limit, 420 MiB peak app memory, and 180 MiB expected tmpfs writes (**hypothetical numbers**).

1. Does `tmpfs.size=256MiB` grant extra memory outside the cgroup?
2. What are the OOM and eviction risks?
3. If scratch files do not need persistence, should you direct the app to a different temp path?
4. Can tmpfs data hit swap?
5. If scratch grows to several GiB, what storage and quota fit better?
6. Why must RAM/disk benchmarks on Docker Desktop account for VM limits?

### Exercise K — CI artifacts after container removal

A pipeline runs:

~~~bash
docker run --rm test-image sh -c 'run-tests && write-reports-to-/tmp'
~~~

Suppose the internal command writes reports to `/tmp`. Once the container exits, CI finds no reports.

Analyze:

- If reports went to the writable layer, what happens with `--rm`?
- If reports went to tmpfs, what happens?
- What if a host artifact directory is mounted at `/reports` and tests write there?
- If using a named volume, how would a helper/exporter extract reports?
- How do CI runner and Docker daemon host permissions interact?

### Exercise L — Choosing storage for multi-node systems

An application has 3 API replicas, 2 workers, 1 database, and object uploads. Any replica can move across nodes.

Create a table for each data type:

~~~text
API source/config
DB tables/WAL
User uploads
Worker scratch/temp
Application logs
Session tokens/credentials
Large regenerable cache
CI-generated release artifacts
~~~

For each item, choose volume/bind/tmpfs/external DB/object storage or logging/secret services, and explain durability, access scope, consistency, permissions, backups, and HA. **Never** pick a single local named volume and call it distributed storage.

### Exercise M — Identifying dangerous operations

Someone says:

~~~text
Once the container is stopped, the volume is unused.
Run docker volume prune --all to clean up.
If the DB is lost, just run docker compose up again.
~~~

Critique each statement:

- Does a stopped container still hold a reference to a volume?
- What data could an unreferenced named volume still hold?
- What is the scope of `volume prune --all` compared to `volume rm NAME`?
- Does `docker compose up` restore contents of a **deleted** volume?
- What owner/backup/restore/approval checks are needed before cleanup?

**Criterion:** reject global pruning as a default cleanup step for a known volume.

### Exercise N — Complete experiment report

Submit a table:

| Event | Container ID | Volume marker | Bind marker | tmpfs marker | Layer marker | Conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| After initial write | ... | Present | Present | Present | Present | ... |
| Stop/start primary | ... | Present | Present | Absent | Present | ... |
| Recreate primary | New ID | Present | Present | Absent | Absent | ... |
| Down then up | New ID | Present | Present | Absent | Absent | ... |
| Down -v then up | New ID | Absent | Present | Absent | Absent | ... |
| Restore from archive | New ID | Present | Present | Absent | Absent | ... |

This table shows **expected results**, not executed evidence. Fill in actual observations from your lab, explain any discrepancies, and note factors like project name/context, bind paths, permissions, or app startup behavior that can shift outcomes.

## 21. Checklist Before Choosing or Deleting Storage

| Item | Question | How to verify |
| --- | --- | --- |
| Data value | Must data survive remove/recreate? | Data classification / business requirement |
| Owner | Who owns the data and authorizes deletion? | Project/team labels, change request |
| Docker context | Is the current daemon dev or production? | `docker context show` |
| Mount type | `volume`, `bind`, `tmpfs`, or writable layer? | `docker inspect .Mounts` |
| Volume identity | Named/anonymous, right project name? | `docker volume ls/inspect` |
| Volume driver | Local or external/shared storage? | Volume inspect + driver docs |
| Bind source | Which host holds the path? | Absolute path on daemon host |
| Bind creation | Could a typo auto-create an empty directory? | `create_host_path: false`, host inspect |
| Host access | Can the container edit/delete host files? | `read_only`/permissions |
| tmpfs lifecycle | Can files safely disappear on stop? | Data owner, restart test |
| tmpfs memory | Could it exceed cgroup/size limits? | Quota, `docker stats`, OS memory |
| tmpfs swap | Does the threat model forbid swap/dumps? | Host hardening / security policy |
| Sharing | Do multiple containers access the same data? | Driver, volume/bind path, concurrency |
| Copy-up | Will mount shadow or copy image files? | `nocopy`/bind/target inspection |
| Runtime user | Are UID/GID/ACL/mode right? | `id`/`stat`/ownership |
| SELinux | Does the host require relabel/special access? | Host audit / security policy |
| State consistency | Are DB writes, WAL, locks, or transactions involved? | App/DB-aware design |
| Backup | Is there a recent backup and restore drill? | Archive/dump/restore evidence |
| External state | Multi-node volume locality issues? | Node/scheduler/storage topology |
| Compose teardown | Is anyone planning to run `down -v`? | Review flags/volumes |
| Anonymous volumes | Any volumes lacking stable names? | Volume inventory |
| Cleanup | Tempted to run global prune? | Narrow scope; delete exact objects |
| Security | Accidentally mounting Docker socket, host root, secrets? | YAML/mount review |
| Audit | Recorded before/after state and approver? | Incident/change record |

### 21.1. Quick decision flowchart

~~~mermaid
flowchart TD
    A["A path needs to write data"] --> B{"Must survive container removal?"}
    B -->|No| C{"Small size and disposable on stop?"}
    C -->|Yes| D["tmpfs\nsize + memory budget"]
    C -->|No| E["Writability/runtime cache policy\nkeep business data out of layer"]
    B -->|Yes| F{"Must host edit/read path directly?"}
    F -->|Yes| G["Bind mount\nsource + owner + read-only policy"]
    F -->|No| H{"Multi-node / shared / HA?"}
    H -->|No| I["Named Docker volume\nbackup + restore"]
    H -->|Yes| J["Shared/replicated storage,\nmanaged DB/object service"]
    D --> K["Check permissions, security, metrics"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

## 22. Remember: True/False on Docker Data Lifecycles

| Statement | True or false? | Reason |
| --- | --- | --- |
| `docker stop` deletes the writable layer | **False** | Layer remains with the stopped container |
| `docker start` same container keeps all tmpfs data | **False** | tmpfs unmounts on stop |
| `docker rm` can lose writable-layer data | **True** | Layer belongs to the deleted container |
| Named volume remains after default `docker compose down` | **True** | Named volumes have their own lifecycle |
| `docker compose down -v` is always safe because it cleans cache | **False** | Can delete named DB volumes |
| `down -v` deletes bind-mount host directories | **False** | Host paths are not removed like Compose volumes |
| Bind mount source is on the Docker CLI client even with remote daemon | **False** | Source lives on the daemon host |
| `read_only: true` stops the host from modifying bind files | **False** | It restricts container writes via the mount |
| Two containers can mount the same named volume | **True** | Needs concurrency/access policy |
| Two containers with the same tmpfs path share files | **False** | Each container has an isolated tmpfs |
| An anonymous volume is tmpfs | **False** | Anonymous volumes are persistent Docker volumes until deleted |
| `local` driver volumes auto-replicate when Swarm tasks move nodes | **False** | Data stays local to the node/backend |
| An empty volume can receive files copied from an image directory | **True** | Default copy-up, unless `nocopy` |
| An empty bind mount auto-copies image files on mount | **False** | It shadows existing image contents |
| `tmpfs-size` adds RAM beyond the container memory limit | **False** | Memory usage counts against the cgroup |
| tmpfs guarantees secrets never hit disk | **False** | Swap/dumps/logs depend on host setup |
| `docker volume rm` is a backup step | **False** | It deletes the volume rather than archiving |
| Docker volumes holding data proves backup/HA | **False** | Restore drills and storage topology are still needed |
| Never prune volumes before verifying owners and contents | **True** | Avoids unrecoverable data loss |

**Conclusion:** classify data by **lifespan, access location, ownership, security, and recoverability**. Named volumes fit durable data decoupled from container lifecycles yet still require backups; bind mounts fit shared host-container files while exposing host paths to writes; tmpfs fits disposable scratch data on container stop within a memory budget. Also keep clear on writable layers, anonymous volumes, copy-up/nocopy, Compose `down -v`, and multi-node storage. **Most importantly:** run deletion operations only after verifying Docker context, object ownership, backups, and exact command scope.

### Official references

- [Docker: Storage overview — container layers, volumes, bind mounts, tmpfs](https://docs.docker.com/engine/storage/)
- [Docker: Volumes — lifecycle, copy-up, anonymous volumes, backup](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bind mounts — host paths, permissions, mount over existing files](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker: tmpfs mounts — lifecycle, swap, memory, and limitations](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker: Docker Compose volume top-level reference](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker: Compose services — volumes and tmpfs syntax](https://docs.docker.com/reference/compose-file/services/)
- [Docker: docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker: docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker: docker compose down — --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker: docker compose rm — anonymous volumes](https://docs.docker.com/reference/cli/docker/compose/rm/)
- [Docker: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker: docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker: docker system df](https://docs.docker.com/reference/cli/docker/system/df/)
- [Docker: Docker Desktop settings and file sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker: Swarm services and volume behavior](https://docs.docker.com/engine/swarm/services/)
- [Docker: Docker Engine storage drivers](https://docs.docker.com/engine/storage/drivers/)
