# Impact of down --volumes on Data

A Docker Compose application can have its entire database wiped by a tiny change in an operational command:

```bash
docker compose down
# Dangerous difference:
docker compose down --volumes
```

Both commands stop and remove containers and networks belonging to the Compose project scope, yet **`--volumes` (short form `-v`) also requests removing scoped volumes managed by Compose**. If those volumes store database files, uploaded assets, queue state, or user data, routine environment cleanup can turn into a data-loss incident.

This lesson belongs to the **Compose Operations** chapter of the Docker module covering Docker Engine, images, containers, networking, volumes, and safe deployment/operations. It focuses on distinguishing data stored in **container writable layers**, **project named volumes**, **anonymous volumes**, **external volumes**, **bind mounts**, and **tmpfs** across `stop`, `down`, `up`, and `down --volumes`. It provides a reproducible lab environment, backup/restore procedures, Docker Engine verification methods, and a pre-deletion risk-mitigation checklist.

**Objective:** after this lesson, you will be able to explain accurately what `docker compose down -v` deletes and preserves, why plain `down` can still make an app appear to "lose data," why `external: true` differs from `name:`, and how to protect real data with inventories, backups, restore tests, and review procedures.

> **Warning:** `down --volumes`, `docker volume rm`, and `down -v` are **potentially irreversible data-deletion operations without backups**. Execute them only on test Compose projects and volumes you own; never copy deletion commands verbatim into production or shared daemons.

## 1. Two Commands Differing by a Single Option

Under current Docker Compose CLI behavior:

- **`docker compose down`:** stops and removes containers for services in the project scope along with Compose-managed networks. **Does not remove named volumes by default**, nor **anonymous volumes** by default.
- **`docker compose down --volumes`:** performs `down`, while also removing **named volumes declared in top-level `volumes:` of the model** and **anonymous volumes attached to removed containers**.
- **Volumes/networks declared with `external: true`:** lifecycle is managed externally; Compose **does not delete** them during `down` or `down -v`.
- **Bind mounts:** data lives in host files/directories, not Docker volumes deleted by Compose; `down -v` **does not delete the host source directory**.
- **Data residing only in a container's writable layer:** disappears when the container is removed, **even with plain `down` without `-v`**.
- **Tmpfs:** temporary in-memory data, not persisted across stop/unmount, **lost even without `-v`**.

```mermaid
flowchart TB
    START["docker compose down"]
    STOP["Stop service containers"]
    REMOVE["Remove service containers and project networks"]
    D{"Has --volumes / -v?"}
    KEEP["Keep named volumes and anonymous volumes<br/>yet anonymous does not auto-reattach on next up"]
    DELETE["Remove declared named volumes<br/>and anonymous volumes attached to removed containers"]
    EXT["External volumes & bind host paths:<br/>not deleted automatically by down -v"]
    START --> STOP --> REMOVE --> D
    D -->|No| KEEP
    D -->|Yes| DELETE
    KEEP --> EXT
    DELETE --> EXT
```

### Quick Decision Table

| Data Location | `stop` / `start` Same Container | `down` Then `up` | `down --volumes` Then `up` |
| --- | --- | --- | --- |
| Service container **writable layer** | Usually remains across stop/start | **Lost** as old container is removed | **Lost** |
| **Named volume** declared top-level, Compose-managed | Kept | **Kept, reattached** if same name/project | **Volume deleted**; next `up` typically creates a new empty one |
| **Anonymous volume** | Kept on same container | Old volume may remain in Engine yet **does not auto-reattach** to new container | Anonymous volume attached to removed container **is deleted** |
| **External volume** | Kept | Kept, reattaches while external resource exists | **Kept**; Compose does not delete it |
| Host **bind mount** | Host files kept | Host files kept | Host files kept |
| **Tmpfs** | Temporary data not guaranteed across stop/start | Lost | Lost |

For named volumes, "reattached" assumes you keep **the exact same volume name**, the same Docker daemon/context, the same mount configuration, and no third party deleted the data. Changing `-p`, `name:`, volume source, or Docker context can make the application look like it started on an empty volume.

## 2. Data Lifecycle and Container Lifecycle Are Not the Same

A Docker container has a filesystem built from image layers plus a writable layer. When a process writes a file to the writable layer, that file belongs to **that container instance**. If the container is removed and recreated from the image, the old writable layer is gone.

By contrast, a **Docker volume** is a storage resource managed by Docker Engine/volume drivers that can outlive containers. It is mounted at a path inside the container. A named volume can be reused across recreate or `down`/`up` cycles; its data **does not vanish simply because a container stops**.

```mermaid
flowchart LR
    IMAGE["Image: read-only layers"] --> CONT["Container"]
    CONT --> W["Writable layer<br/>deleted on container removal"]
    CONT --> N["Named volume<br/>project-managed"]
    CONT --> A["Anonymous volume<br/>engine-generated name"]
    CONT --> X["External volume<br/>lifecycle outside Compose"]
    CONT --> B["Bind source path<br/>host filesystem"]
    CONT --> T["Tmpfs<br/>temporary data"]
    DOWN["down -v"] -->|removes| CONT
    DOWN -->|removes| N
    DOWN -->|removes if attached to container| A
    DOWN -.->|does not auto-delete| X
    DOWN -.->|does not auto-delete| B
```

**Note:** a named volume is not automatically a "backup." If `down -v` deletes that volume, the data copy on it is deleted too. Databases running inside containers may use WAL, checkpoints, and multiple files; a volume's mere existence does not guarantee consistent recovery.

## 3. Named Volumes, Anonymous Volumes, External Volumes, and Bind Mounts

### 3.1. Named Volume: Stable Name, Not Immune to `-v`

```yaml
services:
  db:
    image: postgres:18-alpine
    volumes:
      - db-data:/var/lib/postgresql

volumes:
  db-data:
```

In this **syntax illustration**, `db-data` is the logical name in the Compose model. For project `shop` without a custom global name, the Engine resource typically gets named `shop_db-data`. `docker compose down` preserves it, while `docker compose down -v` **deletes that volume and all data inside it**. This snippet omits full PostgreSQL configuration needed for a database lab; complete runnable steps using Alpine data files appear later.

### 3.2. Anonymous Volume: No Logical Name for Easy Reattachment

```yaml
services:
  worker:
    image: alpine:3.23
    volumes:
      - /var/cache/worker
```

When Compose creates the container, Docker Engine assigns a random volume name to `/var/cache/worker`. It sits outside the writable layer, yet **Compose has no stable source name to reuse after a `down` then `up` cycle**. This explains a seemingly contradictory symptom: `down` did not delete the old volume, yet the newly started app sees an empty directory.

**Never use anonymous volumes for long-term business data requiring predictable recovery or reuse.**

### 3.3. External Volume: Compose References It Without Owning Its Lifecycle

```yaml
services:
  archive:
    image: alpine:3.23
    volumes:
      - shared-data:/data

volumes:
  shared-data:
    external: true
    name: organization-shared-data
```

Docker Compose looks up the **already-existing `organization-shared-data`** resource on the daemon/volume driver. It **does not auto-create** a missing external volume and **does not delete** it on `down --volumes`. Administrators can still delete the resource via Docker CLI or underlying storage tools, so `external` **is not an indestructible lock**.

Do not casually pair creation attributes such as `driver` or `driver_opts` alongside `external: true`; external volumes are managed outside Compose, and properties other than `name` are invalid for external volume definitions under the Compose Specification.

### 3.4. `name:` Is Not `external: true`

```yaml
volumes:
  db-data:
    name: shared-looking-volume
```

This defines a **Compose-managed named volume with a fixed resource name** `shared-looking-volume`, not an external volume. Even without a project prefix on the resource name, Compose can still **delete it during `down -v`**. A global name also increases the chance **multiple projects reference the same volume**; never use `name:` as a trick to "protect a database from deletion."

To reference an existing resource and shield its lifecycle from project `down -v`, declare `external: true` explicitly (alongside out-of-Compose ownership/governance). For any critical resource, backups and access controls remain essential.

### 3.5. Bind Mounts, `tmpfs`, and Writable Layers

| Type | Example Declaration | On `down -v` | Key Caveat |
| --- | --- | --- | --- |
| Bind mount | `./uploads:/uploads` | Host source files/dirs **remain** | Can still be overwritten/deleted **before** `down` by the app or commands |
| Tmpfs | `tmpfs: ["/run/cache"]` | No persistent data | Lost on unmount / container stop |
| Writable layer | No mount declared | Lost when service container removed | Data **lost even on plain `down`** |

A bind mount is not an absolute safety guarantee. If the app has write access to the bind path, it can erase host data while running; `down -v` merely **does not delete the bind source directly**.

## 4. Compose Commands Frequently Confused Over Data Impact

| Command | Stops Processes? | Removes Containers? | Deletes Compose-Managed Named Volumes? | Notes |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Yes | **No** | No | `start` can resume the exact containers |
| `docker compose start` | Starts existing containers | No | No | Does not create uncreated services |
| `docker compose restart` | Restarts service process/container | Not a recreation | No | Does not apply new env/ports/mounts from YAML |
| `docker compose up -d` | Creates/starts; may recreate | Can replace old container on config/image change | No by default | Has rules for reusing anonymous volumes across recreation |
| `docker compose up -d -V` | Creates/starts; renews anonymous mounts when applicable | Can recreate | Does not delete regular named volumes | `-V` is **`--renew-anon-volumes`**, not `down -v` |
| `docker compose down` | Yes | **Yes** | **No** | Removes project networks, keeps named volumes |
| `docker compose down -v` | Yes | **Yes** | **Yes** | Also deletes anonymous volumes attached to removed containers |
| `docker compose rm -v` | Requires stopped containers or stop option | Removes stopped service containers | **Not equivalent to `down -v`** | `rm -v` targets containers' anonymous volumes |
| `docker volume rm VOLUME` | Does not manage service lifecycle | No | Deletes the named volume if Engine permits | Never run without inventory/backup |
| `docker volume prune` | No | No | Can delete **daemon-wide unused volumes** per options | Not a per-Compose-project cleanup tool |

**Key takeaway:** `-v` does not mean the same thing across subcommands. `down -v` deletes named volumes, `rm -v` removes stopped containers' anonymous volumes, and `up -V` renews anonymous volumes. Never guess from flag letters alone.

### What About Images and Networks?

By default, `down` removes project-managed networks while preserving external networks; images **are not deleted unless `--rmi` is passed**, and `--volumes` **does not delete images**. Built or pulled images stay in the image store after `down -v`.

## 5. Before Running a Destructive Command: Confirm the Exact Scope

Compose relies on **the file model, project name, Docker context, and CLI options** to decide which resources it manages. Two terminals both displaying `docker compose down -v` yet targeting different projects or daemons produce completely different consequences.

### Read-Only Verification Steps

```bash
docker context show
docker compose version
docker compose config --services
docker compose config --volumes
docker compose ps -a
docker volume ls
```

`docker compose config --volumes` prints **logical volume keys in the resolved model**, not a guarantee of all Engine resources that will be deleted or that backups exist. Inspect **actual resources**:

```bash
# Pass the specific container ID you verified:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID

# Pass the actual Engine volume name from Mounts[].Name:
docker volume inspect VOLUME_NAME
```

### Three Common Ways to Target the Wrong Project

1. **`-p` or `COMPOSE_PROJECT_NAME`:** changes the project name, creating named volumes with a different prefix.
2. **`-f` / working directory:** Compose reads a different file, altering the service/volume list.
3. **Docker context:** CLI points to a local daemon, Docker Desktop, or another remote server; identical volume names on two daemons are separate resources.

With multiple Compose files, profiles, or service targets, inspect the **actual model and operational scope** of the exact command you plan to run. Never rely on muscle memory ("I run this every day").

### Recognizing Risk When a Named Volume Is Shared

A named volume can be mounted by multiple containers simultaneously. If `compose down -v` tries to delete a volume still in use by another container, Docker Engine may refuse deletion because the resource is referenced. **Never treat "volume is in use" as a permanent data safeguard**: once that other container stops or is removed, deletion can succeed.

## 6. Lab Setup: Six Storage Regions in One Container

We use one Alpine container writing files to six paths:

| Path Inside Container | Type | What to Prove |
| --- | --- | --- |
| `/data/named` | Compose-managed named volume | Survives `down`, deleted by `down -v` |
| `/data/anonymous` | Anonymous volume | Does not auto-reattach on `down` then `up`; attached one deleted by `down -v` |
| `/data/external` | External named volume | Not deleted by Compose `down -v` |
| `/data/bind` | Host directory bind mount | Host data remains after `down -v` |
| `/run/scratch` | Tmpfs | Temporary file lost on stop/unmount |
| `/work/layer` | Writable layer (unmounted) | Lost when container removed, even on `down` without `-v` |

**Requirements:** Docker Compose v2, Docker Engine running Linux containers, permission to pull `alpine:3.23`, and a Docker daemon where you are authorized to create/delete **dedicated lab resources**. Do not reuse these names if someone else already owns matching resources on the daemon.

### 6.1. Create Directories and Verify Daemon

```bash
# Bash/POSIX shell syntax; in PowerShell you can create directories via editor or mkdir.
mkdir -p ps008-volume-lab/bind-data ps008-volume-lab/backups
cd ps008-volume-lab

docker context show
docker compose version
docker ps -a --filter 'label=com.docker.compose.project=ps008-volume-lab'
docker volume ls --filter name=ps008
```

If an existing project or volume with those names holds protected data, **pause the lab and rename the project, external volume, and inspect commands consistently**. Never delete existing resources to claim a name.

### 6.2. Create an Independent Volume for the External Test

```bash
# Run only if this name does not exist and you are authorized to create volumes.
docker volume create ps008-external-keep
docker volume inspect ps008-external-keep
```

External volumes are created on Docker Engine **before** Compose runs. If missing, Compose will not auto-create it because of `external: true`.

### 6.3. Create `compose.yaml`

```yaml
name: ps008-volume-lab

services:
  writer:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: volume
        source: app-data
        target: /data/named

      # Target only -> anonymous volume.
      - /data/anonymous

      - type: volume
        source: shared-data
        target: /data/external

      - type: bind
        source: ./bind-data
        target: /data/bind
        bind:
          create_host_path: false

    tmpfs:
      - /run/scratch

volumes:
  app-data:
  shared-data:
    external: true
    name: ps008-external-keep
```

`app-data` is a **project-owned named volume**, expected to be named `ps008-volume-lab_app-data` by the Engine. `shared-data` is just a logical key pointing to the **external volume** named `ps008-external-keep`. `- /data/anonymous` asks Docker to create a randomly named anonymous volume. `./bind-data` already exists, as `create_host_path: false` refuses to auto-create missing sources.

### 6.4. Validate the Compose Model

```bash
docker compose config -q
docker compose config --services
docker compose config --volumes
docker compose config
```

Expected output lists one service `writer` and two top-level volume keys `app-data` and `shared-data`, with `shared-data.external: true`. `docker compose config` **creates no volumes or containers**; `up` must run for the Engine to create resources. This lab file holds no secrets, though real-project `compose config` can print sensitive variables/paths.

## 7. Lab 1 — Writing Data and Recording Volume Identities

### Step 1. Create the Container

```bash
docker compose up -d
docker compose ps
docker volume ls --filter name=ps008
```

Docker Engine creates named volume `ps008-volume-lab_app-data`, a randomly named anonymous volume, the default network, and container `writer`; it **reuses** the pre-created `ps008-external-keep`.

### Step 2. Write a File into Each Region

```bash
docker compose exec writer sh -c '
  mkdir -p /work/layer
  printf "named-v1\n" > /data/named/record.txt
  printf "anonymous-v1\n" > /data/anonymous/record.txt
  printf "external-v1\n" > /data/external/record.txt
  printf "bind-v1\n" > /data/bind/record.txt
  printf "layer-v1\n" > /work/layer/record.txt
  printf "tmpfs-v1\n" > /run/scratch/record.txt
'
```

Verify immediately:

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/anonymous/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt \
    /work/layer/record.txt \
    /run/scratch/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
'

cat bind-data/record.txt
```

Inside the container, each file prints its matching `*-v1` line. On the host, `bind-data/record.txt` also holds `bind-v1`.

### Step 3. Inspect Actual Mounts Through the Engine

```bash
WRITER_ID="$(docker compose ps -q writer)"
docker inspect --format '{{json .Mounts}}' "$WRITER_ID"
```

Read `Type`, `Name`, `Source`, and `Destination`. Expected:

| Destination | Type | Source |
| --- | --- | --- |
| `/data/named` | `volume` | `ps008-volume-lab_app-data` |
| `/data/anonymous` | `volume` | Random name |
| `/data/external` | `volume` | `ps008-external-keep` |
| `/data/bind` | `bind` | Corresponding host path |
| `/run/scratch` | `tmpfs` | No Docker volume name |

`/work/layer` **does not** appear as a separate mount entry because it sits in the container's writable layer.

### Step 4. Save the Exact Anonymous Volume ID

```bash
ANON_BEFORE="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$WRITER_ID")"

printf 'Anonymous volume before down: %s\n' "$ANON_BEFORE"
docker volume inspect "$ANON_BEFORE"
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
```

Keep `ANON_BEFORE` in the **same Bash session** for subsequent steps; never substitute a random volume from `docker volume ls`. Labels `com.docker.compose.project` and `com.docker.compose.volume` (if present) provide clues, yet the **exact container mount `Name`** identifies the newly created anonymous volume.

## 8. Lab 2 — `stop` / `start`: Still the Old Container

```bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
```

Re-read the data:

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/anonymous/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt \
    /work/layer/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
  if test -e /run/scratch/record.txt; then
    echo "tmpfs file unexpectedly still present: inspect mount behavior"
  else
    echo "tmpfs file no longer present after stop/start"
  fi
'
```

Named, anonymous, external, bind, and writable-layer **files remain intact** because the old container was not removed; the `tmpfs` file does not survive stop/start. `docker compose ps -q writer` continues returning the same container ID. This is what distinguishes **`stop`** from **`down`**.

## 9. Lab 3 — `down` Without `-v`: Volume Remains, Yet App Misses Old Anonymous Volume

### Step 1. Tear Down the Project with Default Behavior

```bash
WRITER_BEFORE="$(docker compose ps -q writer)"
printf 'Container before down: %s\n' "$WRITER_BEFORE"
printf 'Old anonymous volume: %s\n' "$ANON_BEFORE"

docker compose down
```

Once finished:

```bash
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
docker volume inspect "$ANON_BEFORE"
cat bind-data/record.txt
```

**Named**, **external**, **old anonymous volume**, and the host bind file **all still exist**. However, the container was removed, so `/work/layer/record.txt` from the old writable layer is gone. This distinguishes **container-layer files** from **volume data**.

### Step 2. Create a New Container with `up`

```bash
docker compose up -d
WRITER_AFTER="$(docker compose ps -q writer)"
ANON_AFTER="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$WRITER_AFTER")"

printf 'New container: %s\n' "$WRITER_AFTER"
printf 'New anonymous: %s\n' "$ANON_AFTER"
```

`WRITER_AFTER` differs from `WRITER_BEFORE`, and `ANON_AFTER` differs from `ANON_BEFORE`. The prior anonymous volume **was not reattached automatically** because it lacked a stable source name in the model.

### Step 3. Read Contents After `down` Then `up`

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
  for path in \
    /data/anonymous/record.txt \
    /work/layer/record.txt \
    /run/scratch/record.txt
  do
    if test -e "$path"; then
      printf "Unexpected existing file: %s\n" "$path"
    else
      printf "No file after down/up: %s\n" "$path"
    fi
  done
'
```

Expected: `named-v1`, `external-v1`, and `bind-v1` survive; the other three paths **have no file**. **Docker did not delete the old anonymous volume**: `docker volume inspect "$ANON_BEFORE"` still succeeds, while the new container mounts `ANON_AFTER`.

### Step 4. Write Data into the New Anonymous Volume

```bash
docker compose exec writer sh -c \
  'printf "anonymous-v2\n" > /data/anonymous/record.txt'

docker volume inspect "$ANON_BEFORE"
docker volume inspect "$ANON_AFTER"
```

Keep both names to verify `down -v`. **Do not delete `ANON_BEFORE` yet**, because an important lesson awaits: an older anonymous volume no longer attached to the current container will not be cleaned up automatically by a later `down -v`.

## 10. Lab 4 — Backing Up the Named Volume Before Deletion

**Complete this section if you want to restore `named-v1` after the `down -v` lab.** For important data, backups require app-consistent strategies, independent storage locations, and restore testing. The lab's plain text file can be backed up with `tar` after stopping the writer; for PostgreSQL/MySQL/Redis or transactional apps, use database-native backup/snapshot tools and quiescing procedures.

### Step 1. Verify the Volume and Stop the Writing Process

```bash
docker compose ps
docker volume inspect ps008-volume-lab_app-data
docker compose stop writer
```

**Do not proceed if `docker volume inspect` reports no such volume**: Docker can auto-create an empty volume when asked to mount under some syntaxes. Backing up an auto-created empty volume due to a typo produces a backup missing the data you meant to save.

### Step 2. Run a Backup Container Mounting Source Read-Only

```bash
# The backups directory was created in Lab Setup.
docker run --rm \
  --mount type=volume,source=ps008-volume-lab_app-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backups \
  alpine:3.23 sh -c 'cd /source && tar -czf /backups/app-data.tgz .'
```

In this command:

- `/source` is the **lab named volume mounted read-only** into the backup container.
- `/backups` is a **host bind mount**, outside the named volume slated for deletion.
- `app-data.tgz` is written on the host, so **`down -v` will not delete it**.
- `docker run --rm` removes the backup container when done without deleting `ps008-volume-lab_app-data`.

**Never write a backup into a directory inside the volume being deleted.** Storing the backup on the same volume means `down -v` wipes both the data and its "backup."

### Step 3. Verify the Backup Actually Contains the File

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/backups",target=/backups,readonly \
  alpine:3.23 tar -tzf /backups/app-data.tgz
```

Expect `./record.txt` in the archive listing. This is a minimal check; **listing filenames does not prove application-level restore works**. For critical data, restore into an isolated volume/container, verify contents, and run consistency checks before deleting the original source.

### Live Data and Inconsistent Backup Risks

If a writer is actively updating multiple files or a database is committing transactions, `tar` can capture mismatched timestamps across files even if the archive is readable. `docker compose stop` avoids that here because the lab writer is idle. For production databases, use DB-supported logical dumps, hot backups, WAL/binlog archiving, or consistent snapshots—never blindly `tar` a live data directory.

## 11. Lab 5 — Running `down --volumes` on the Lab Project and Comparing Each Storage Type

**Proceed only after confirming the right Docker context/project, finishing backup, and verifying all volumes/containers belong to the lab.** This is an **intentional data-destruction step**, not an everyday command.

### Step 1. Print Object Names Before Deletion

```bash
printf 'Named: %s\n' 'ps008-volume-lab_app-data'
printf 'Old anonymous: %s\n' "$ANON_BEFORE"
printf 'Attached anonymous: %s\n' "$ANON_AFTER"
printf 'External: %s\n' 'ps008-external-keep'

docker compose config --volumes
docker compose ps -a
docker volume inspect ps008-volume-lab_app-data
docker volume inspect "$ANON_AFTER"
docker volume inspect ps008-external-keep
```

If any name no longer matches `docker inspect` mounts or you switched projects/contexts midway, **stop**. Never run destructive commands using stale shell variables left over from yesterday.

### Step 2. Execute Teardown Including Volume Deletion

```bash
# DESTROYS LAB DATA: run only on a dedicated, backed-up lab project.
docker compose down --volumes

# EQUIVALENT short syntax (do not run a second time):
# docker compose down -v
```

Upon completion, the Engine removes project containers/networks while Compose deletes named volume `ps008-volume-lab_app-data` and anonymous volume `ANON_AFTER` attached to the removed container.

### Step 3. Verify Current Named and Anonymous Volumes Are Gone

For the checks below, **"No such volume" is the expected outcome**—do not "fix" it by recreating volumes immediately:

```bash
if docker volume inspect ps008-volume-lab_app-data >/dev/null 2>&1; then
  echo "Named volume still present - check down status / active consumers"
else
  echo "Named volume is gone"
fi

if docker volume inspect "$ANON_AFTER" >/dev/null 2>&1; then
  echo "Anonymous attached before down -v still present - check errors"
else
  echo "Anonymous removed with container is gone"
fi
```

If a volume still exists, do not immediately blame Compose: `down -v` may have partially failed, another container may still reference it, or the project/model scope differed from expectations. Inspect exit status, messages, and resource metadata.

### Step 4. Prove External and Bind Mounts Survive

```bash
docker volume inspect ps008-external-keep
cat bind-data/record.txt
```

The external volume survives because of `external: true`. The host bind file still contains `bind-v1`. To inspect the external volume's **contents** after removing the writer, mount it read-only into a short-lived container:

```bash
docker run --rm \
  --mount type=volume,source=ps008-external-keep,target=/data,readonly \
  alpine:3.23 cat /data/record.txt
```

Expect `external-v1`. Run only after `docker volume inspect ps008-external-keep` confirmed the resource exists and belongs to the lab; never run against someone else's data.

### Step 5. Orphaned Anonymous Volume Trap

```bash
docker volume inspect "$ANON_BEFORE"
```

Without a background cleanup tool intervening, **the anonymous volume from the earlier non-`-v` `down` still exists**: it was no longer attached to the active container when you ran `down -v`. Thus `down -v` **is not equivalent to deleting all unused volumes on the Docker daemon**.

Do not rush to run `docker volume prune`: that affects the entire daemon beyond the lab project, and named/anonymous filtering depends on flags and Engine version. To remove only the verified old lab anonymous volume, run `docker volume inspect "$ANON_BEFORE"` followed by `docker volume rm "$ANON_BEFORE"` once data is no longer needed (see cleanup section).

## 12. Lab 6 — `up` After `down -v` and Restoring Data from Backup

### 12.1. Running `up` Without Restoring

```bash
docker compose up -d
docker volume inspect ps008-volume-lab_app-data

docker compose exec writer sh -c '
  if test -f /data/named/record.txt; then
    cat /data/named/record.txt
  else
    echo "New named volume does not have record.txt"
  fi
'
```

Expected: Docker **created a fresh named volume** under the same logical/Engine name, yet `named-v1`'s `record.txt` is **missing** because the old volume was deleted. Same name **does not** restore old data.

This explains a classic real-world outage: a successful `docker compose up` with a healthy database container can hide the fact that the database **initialized an empty data directory**.

### 12.2. Stop and Remove the Container While Keeping the New Named Volume

```bash
# Record the anonymous volume that will be orphaned after this down;
# use only to inspect/clean up lab resources later.
TEMP_WRITER_ID="$(docker compose ps -q writer)"
ANON_TEMP="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$TEMP_WRITER_ID")"

docker compose down
docker volume inspect ps008-volume-lab_app-data
```

We pass `down` **without `-v`** to preserve the existing volume. Now the writer is stopped, making file restoration cleaner.

### 12.3. Restore into the Current Named Volume

**Never run restore steps against a live production volume holding data**; extracting an archive can overwrite files. Apply only to empty lab volumes or verified isolated recovery targets.

```bash
docker volume inspect ps008-volume-lab_app-data

docker run --rm \
  --mount type=volume,source=ps008-volume-lab_app-data,target=/restore \
  --mount type=bind,source="$(pwd)/backups",target=/backups,readonly \
  alpine:3.23 sh -c \
  'cd /restore && tar -xzf /backups/app-data.tgz'
```

Because the archive was created via `cd /source && tar ... .`, `record.txt` extracts into the volume at `/restore/record.txt`. Only extract **trusted archives you created**; untrusted tarballs can contain dangerous paths, symlinks, or mismatched metadata.

### 12.4. Verify After Restore

```bash
docker compose up -d
docker compose exec writer cat /data/named/record.txt
```

Expect `named-v1`, demonstrating a full **backup → volume deletion → new volume creation → restore → restart** cycle for the lab text file. Anonymous and writable-layer files remain fresh objects, while external/bind keep their own data.

**Never equate restoring a text file with verifying a production database restore.** Real systems require checking schemas, transaction consistency, ownership/permissions, clean startup, and business record completeness.

## 13. Why Can Databases Lose Data on `down -v`?

Suppose you have a web app and PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:18-alpine
    environment:
      POSTGRES_PASSWORD: "ONLY_FOR_ILLUSTRATION"
    volumes:
      - pg-data:/var/lib/postgresql

volumes:
  pg-data:
```

This **illustrates data volume placement for PostgreSQL 18**, not a complete production manifest; the password in `environment` is a dummy string never meant for real environments. On different PostgreSQL versions, data directory paths may differ; check docs for the **exact image tag**.

In this setup:

1. On initial `up`, Compose creates project-scoped named volume `pg-data`.
2. PostgreSQL initializes the database cluster and writes data into the volume.
3. `docker compose down` removes containers while keeping the volume; the next `up` reuses the database.
4. `docker compose down -v` **deletes the project-managed `pg-data` volume**.
5. The next `up` creates a **new volume with the same name**, causing PostgreSQL to initialize a blank cluster. Healthchecks may still pass as `healthy`.

```mermaid
flowchart LR
    OLD["DB data on named volume<br/>pg-data (old)"] --> DOWN["down --volumes"]
    DOWN --> GONE["Volume removed<br/>old data gone"]
    GONE --> UP["up"]
    UP --> NEW["Fresh named volume created"]
    NEW --> INIT["DB initializes blank<br/>may report healthy yet lack old data"]
```

**The trap:** `Up` container state, open ports, completed migrations, and HTTP 200 **do not prove historical data survived**. After an incident, verify business records, schemas, WAL/replication state, and backup status.

### Does an External Volume Guarantee No Database Loss?

No. `external: true` only ensures **Compose does not own creation/deletion** of the volume within project lifecycle. Another script, administrator, or storage layer can still delete the resource, volumes can corrupt, or volume names can point elsewhere.

### What If Data Lives in a Bind Mount?

`down -v` does not delete the bind source directory directly. Yet if a deploy script runs `rm -rf ./data`, the app overwrites files before exiting, or the host path changes, data can still be lost or orphaned. **Audit the entire pipeline**, not a single flag.

## 14. Changing Project/Volume Names: Appearing to Lose Data When Old Volumes Still Exist

Compose normally names volumes as `<project>_<volume-key>`, e.g.:

```text
shop_db-data
shop-staging_db-data
```

If you initially ran:

```bash
docker compose -p shop up -d
```

and later ran:

```bash
docker compose -p shop-staging up -d
```

Compose creates **a new volume for the new project**, even from the exact same YAML. An operator sees an empty database and assumes `down` deleted the data, while `shop_db-data` sits untouched on the Engine under the other name.

### Variables That Alter Volume Identity

| Change | Likely Consequence |
| --- | --- |
| Changing `-p` / `COMPOSE_PROJECT_NAME` | Managed named volume prefix changes |
| Changing top-level `name:` | Default resource namespace changes |
| Renaming key `db-data` to `postgres-data` | New resource created; old data not migrated automatically |
| Setting volume `name: fixed-name` | Drops project prefix; increases accidental cross-project sharing |
| Pointing `external: true` to another name | Project looks up a different volume or fails if absent |
| Switching `docker context` | Resources looked up on a **different daemon** |
| Changing `volume driver` or host | Physical backing store, mount semantics, and available data can differ |

### Verification Steps Before Concluding Data Was Lost

```bash
docker context show
docker compose config --volumes
docker compose ps -a
docker volume ls

# Read volume attached to a specific container:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

For a supposedly "lost" volume, check its **actual name**, labels, driver, scope, mountpoint, and data directory. **Never run `docker volume prune` before clarifying**—pruning could wipe the exact old volume you are trying to recover.

## 15. Backup Strategies Before Deleting a Compose Project

No single `tar` command fits every workload. Match the technique to the application:

| Data | Backup Approach to Consider | Restore Verification |
| --- | --- | --- |
| Static files in named volume | Mount volume read-only into backup container; `tar`/snapshot while quiescent | Extract into fresh volume, compare checksums/contents |
| PostgreSQL | `pg_dump`, physical backup/WAL per RPO/RTO | Restore into isolated cluster, verify schemas/queries |
| MySQL/MariaDB | Logical dump or consistent hot-backup tool | Verify transaction/schema restore and run tests |
| Redis | RDB/AOF and proper snapshot workflow | Load into test instance, verify keys/TTLs |
| User uploads | Versioned object storage / snapshots / volume backups | Verify files, metadata, and permissions |
| Bind-mounted directories | Host filesystem backup at source | Test restore on isolated host/volume |
| Tmpfs or writable layer | Do not treat as durable storage | Redesign storage location rather than relying on backups |

### Storing Backups Outside the Project Is Not Automatically Safe

An archive `./backups/app-data.tgz` on the same host as the database can still be lost to disk failure, ransomware, or accidental workspace deletion. Production requires:

- **Copies independent** from the source volume and host where appropriate.
- **Retention, versioning, encryption, and access controls** matching sensitivity.
- **RPO (Recovery Point Objective):** maximum tolerable data loss window prior to failure.
- **RTO (Recovery Time Objective):** maximum acceptable recovery time.
- **Regular restore drills:** prove backups actually work rather than trusting exit code 0.
- **Clear resource identification:** project, container/image revision, volume name, driver, and schema/version at backup time.

### Never Casually Archive a Live Database

Database data directories contain interrelated files updating concurrently. Running `tar` while the database writes can produce an inconsistent snapshot even if the archive unpacks without errors. Logical/hot/snapshot backups must follow the database engine's documentation and account for WAL/binlogs, replication, and recovery.

## 16. Approval Process for `down --volumes` in Real Operations

For any project storing user data, treat `down -v` as a conditional destructive action. Minimum workflow:

1. **Confirm goal:** why delete volumes instead of `stop`, `down`, or recreating services?
2. **Confirm daemon/context:** local, remote, or Docker Desktop VM; never run from a terminal pointing at the wrong context.
3. **Confirm project/model:** Compose file path, `-f`, project name `-p`/`name`, and profiles/service scope.
4. **Inventory volumes:** real names from `docker inspect .Mounts`, top-level volumes, external flags, drivers, labels, and other containers mounting them.
5. **Classify data:** database/uploads/queues/caches/test artifacts; confirm owner and criticality.
6. **Stop writes cleanly:** achieve application quiescence or a consistent snapshot/backup.
7. **Back up and test restore:** verify files/DB/business records restore properly, stored outside the teardown target.
8. **Confirm authorization and window:** data owner sign-off, outage plan, notifications, and rollback.
9. **Execute once in exact scope:** never broaden into `docker system prune` or delete extra volumes by guesswork.
10. **Verify aftermath:** container/network state, remaining/deleted volumes, logs, restored data, migrations, health, and SLOs.

**No single flag makes it safe.** If your Compose CLI supports global `--dry-run`, preview expected actions:

```bash
# Check Docker Compose version and resources first.
docker compose --dry-run down --volumes
```

Yet **dry-run does not replace inventories, backups, or approvals**, nor can it catch external operations or changes between preview and execution. If your CLI lacks `--dry-run`, rely on resource-inspection inventories rather than installing unfamiliar CLI builds onto production hosts for one convenience flag.

### Commands Usually More Suitable When You Only Want a Restart

```bash
# Stop without removing containers:
docker compose stop

# Start existing containers again:
docker compose start

# Recreate service from new model while keeping named volumes:
docker compose up -d --force-recreate SERVICE
```

`SERVICE` is a placeholder; substitute the real service. When changing environment or images, recreation may be needed, **never `down -v`**. Never treat data deletion as a universal cure for build or dependency errors.

## 17. CI/Test: When Does `down -v` Make Sense?

In CI, each job may spin up **purely ephemeral** databases/data containers holding zero user data. When project names are unique, volumes belong solely to that job, and scope is verified, `down -v` works well to **reclaim disk space after tests**.

### Controlled Cleanup Pattern

```bash
#!/usr/bin/env bash
set -eu

# CI must supply a unique, sanitized ID per job;
# never share one static name across concurrent jobs.
: "${CI_JOB_ID:?CI_JOB_ID is required for isolated cleanup}"
PROJECT="ci-vol-${CI_JOB_ID}"

cleanup() {
  # ONLY for jobs with PURELY ephemeral data,
  # never external or production volumes.
  docker compose -p "$PROJECT" down --volumes
}
trap cleanup EXIT

docker compose -p "$PROJECT" config -q
docker compose -p "$PROJECT" up -d

# Run tests here, verify exit codes/logs/health.
docker compose -p "$PROJECT" ps
```

This is an **illustrative skeleton**, not a full pipeline; `PROJECT` must be derived uniquely from a sanitized job ID and the Compose file must contain no volumes needing preservation. In multi-job runners, also guard against **host port collisions**, wrong contexts, leaked registry/cache credentials, and failed cleanups.

When a job fails, **capture logs/test artifacts before cleanup** using `always`/`finally` steps or CI equivalents. `trap EXIT` runs only if the shell can execute; hard runner crashes can leave orphaned volumes requiring a **scoped, retention-based cleanup policy** rather than indiscriminate daemon-wide pruning.

### When Never to Use It in CI

**Never run `down -v` on a CI project pointing to staging/prod databases, shared external volumes, shared host paths, or volumes holding retained artifacts.** Naming a project "ci" does not prove data is disposable.

## 18. Docker Desktop, Rootless Mode, and Volume Drivers

### Docker Desktop

With Linux containers on Docker Desktop, Docker volumes live **inside Desktop's VM/backend storage**. `docker volume inspect .Mountpoint` may print a Linux path inside the VM rather than a Windows/macOS folder you can browse directly.

`down -v` removes volumes via that Docker Engine backend. **Never use File Explorer/Finder to delete data directly inside the Docker VM** to "reclaim space," as doing so can corrupt storage or wipe other projects' data.

### Remote Docker Context

Two daemons can both hold a volume named `mydb_data` storing entirely different data. `docker compose down -v` acts on the **daemon in your active context**, not all hosts and not your laptop's volumes if pointed at a remote Engine.

Verify:

```bash
docker context show
docker version
docker volume ls
```

### Non-`local` Volume Drivers

A named volume can use storage plugins/drivers backed by off-host storage, NFS, or cloud infrastructure. `down -v` asks Engine/driver to **remove the volume resource**; whether physical bytes are deleted, retained in the backend, snapshotted, or rejected depends on **the driver and infrastructure policies**.

**Do not assume** a volume plugin is "protected" merely because physical data lives off-host. Read driver docs, permissions, retention, and backup/snapshot policies. Conversely, **never assume** removing a logical resource securely erases every byte on underlying storage.

### Rootless Docker

Rootless Docker uses different volume storage locations, sockets, and ownership rules from rootful Docker daemons. `docker volume ls` in a rootless context does not list rootful daemon volumes (and vice versa). Always verify **the right Engine/context** before concluding a resource exists or was deleted.

## 19. Distinguishing Real Data Loss from Data Simply Not Visible

When an app appears to lose data after `down`, investigate before running further deletion commands. Root causes can be completely different:

| Symptom | Hypothesis | Non-Destructive Check |
| --- | --- | --- |
| After `down`, `up` shows empty database | Changed project/volume name, wrong mount | `docker context show`, `docker volume ls/inspect`, `inspect .Mounts` |
| `down -v` reported removing named volume | Volume actually deleted | Read output, `docker volume inspect`, backup/restore inventory |
| Named volume exists yet app reads wrong/stale data | Different volume attached, or app uses different dir | `.Mounts[].Destination` and image data directory config |
| Old anonymous volume exists yet new app misses file | `down` kept it yet `up` created a fresh anonymous volume | Compare `ANON_BEFORE` and `ANON_AFTER`; mount old volume read-only |
| `/app/cache` data lost after `down` | File lived in writable layer | Inspect mount list and app write paths |
| `tmpfs` file lost after restart | Ephemeral nature of `tmpfs` | Check `tmpfs` mounts, lifecycle, and logs |
| Bind-mounted file gone | Host file deleted/edited externally, not `down -v` | Check exact host source path, backups, audit logs |
| `down -v` failed to remove volume | Another container uses it or driver failed | `docker ps -a`, volume inspect, daemon logs, driver status |
| `down -v` kept external volume | `external: true` configured properly | `docker compose config`, resource name, mount metadata |
| Used `name: db-data` yet `down -v` deleted it | Had `name` without `external: true` | Check top-level volume definition; distinguish name from ownership |
| `docker volume ls` shows many random IDs | Orphaned anonymous volumes | Inventory mount history, referencing containers, ownership |
| Database `up` and healthy yet old records gone | Fresh data directory initialized | Check database/schema/data, not only health status |
| Visible locally, missing in CI | Different Docker context/daemon | `docker context show` in both places |
| `docker volume prune` ran and no backup exists | Daemon-wide cleanup ran beyond project | Halt changes; look for snapshots/backups; avoid writing to underlying disk |

### Do Not Rely Only on Container Names

Compose can recreate containers when images/configs change. Changing container IDs and IPs is normal; named volumes may or may not reattach depending on the model. Trace **Docker context → project → container ID → `Mounts[].Name` / `Destination` → volume contents** before declaring data lost.

### Do Not Treat `docker volume inspect` as a File Browser

`docker volume inspect` returns metadata such as `Name`, `Driver`, `Mountpoint`, `Labels`, and `Scope`; it **does not list files inside the volume**. To inspect contents, mount the volume read-only into an authorized container, e.g.:

```bash
# Run only on a verified lab named volume:
docker run --rm \
  --mount type=volume,source=ps008-external-keep,target=/data,readonly \
  alpine:3.23 ls -la /data
```

On Docker Desktop, never tamper directly with internal VM `Mountpoint` folders for a "quick peek." Mounting the volume read-only in a diagnostic container is far safer.

## 20. Incident Response After Someone Accidentally Runs `down -v`

If `down -v` ran by mistake on a system with critical data, prioritize **preventing further loss and capturing state**, rather than running random recovery guesses.

1. **Halt further writes/deletes** on the affected daemon/storage. Do not keep running `up` and writing new records into blank volumes if that hinders recovery.
2. **Capture evidence:** exact command run, timestamp, terminal/CI job, Docker context, Compose files, project name, stdout/stderr, and volume names.
3. **Inspect surviving resources** via `docker volume ls`, `inspect`, and container lists—never run `prune`.
4. **Check for remaining external/bind/anonymous data**, matching exact paths or old volume names. Mount read-only when investigating.
5. **Engage storage/DB administrators** to check snapshots, WAL, PITR, replication, and backups. If backend retention exists, avoid changes that expire recovery windows.
6. **Restore into an isolated environment** first; verify consistency and recovery point against accepted RPO/RTO.
7. **Return the app to service per runbook**, verifying business records, schemas, permissions, health/latency, and alerts.
8. **Prevent recurrence:** tighten permissions, review gates, backup drills, separate CI/prod environments, and lint/guard destructive flags.

### Recovering Data From an Old Anonymous Volume

If the issue is simply data sitting in an anonymous volume **that didn't reattach after plain `down`**, `ANON_BEFORE` may still hold the data. Once the exact name is verified from prior mounts:

```bash
docker volume inspect "$ANON_BEFORE"

# Read the old file WITHOUT writing into the volume:
docker run --rm \
  --mount type=volume,source="$ANON_BEFORE",target=/recovery,readonly \
  alpine:3.23 cat /recovery/record.txt
```

Expect `anonymous-v1` if the volume survived as in the lab. To migrate data elsewhere, perform a **controlled backup/copy** before removing the original volume. This command is safe only when the resource name comes from a verified inventory, never an unverified volume picked at random.

**If a named volume was genuinely deleted by the Engine**, no `docker compose up`, `docker volume create`, or `docker volume inspect` command brings back the old bytes. Creating an empty volume with the same name **does not restore data**; you need backups, snapshots, or storage-backend recovery.

## 21. Cleaning Up Lab Resources Without Touching Others' Data

After restoring in Lab 6, `ps008-volume-lab` is running and has:

- Named volume `ps008-volume-lab_app-data` holding restored `named-v1`.
- External volume `ps008-external-keep` holding `external-v1`.
- Host bind file `bind-data/record.txt`.
- Anonymous volumes created across runs, some now **orphaned** after plain `down`.
- Backup archive `backups/app-data.tgz` on the host.

### Option A — Keep Data for Further Practice

```bash
docker compose down
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
```

This stops and removes services/networks while **keeping data in named/external volumes and host directories**. For extra restore practice, this is the least destructive option.

### Option B — Intentionally Delete Temporary Lab Data

Only after **confirming every name belongs solely to the lab, keeping needed backups, and confirming no other container mounts the volumes**, run:

```bash
# ONLY while lab project containers are running and you want to DELETE named volumes:
docker compose down --volumes

# This does not delete external volume ps008-external-keep
# or host directories bind-data/ and backups/.
```

If you already ran `docker compose down` earlier and containers are gone, do not count on `down -v` to sweep up older anonymous volumes. Use `docker volume ls`, container history, and recorded names to verify which resources remain.

### Cleaning Up the Verified Old Anonymous Volume

If `ANON_BEFORE` is verified **to belong strictly to the lab** and you no longer need its data:

```bash
docker volume inspect "$ANON_BEFORE"

# DESTROYS data inside this specific anonymous volume:
docker volume rm "$ANON_BEFORE"
```

This targets **only the one recorded volume name**. The lab may have spawned additional anonymous volumes across `up`/`down` cycles, such as `ANON_TEMP` saved before restore. Only run `docker volume inspect "$ANON_TEMP"` and `docker volume rm "$ANON_TEMP"` **if proven to be a lab-only orphan with unneeded data**. If the shell variable isn't set or the name is uncertain, **never guess names to delete**. Never run `docker volume prune` on shared daemons as a substitute for tracking lifecycle/ownership.

### Handling the External Volume at Lab End

Even though the external volume was created just for this lab, **Compose will not delete it automatically**. If you genuinely want to remove it and confirmed **you created it, nothing else uses it, and no needed data remains**:

```bash
docker volume inspect ps008-external-keep

# OPTIONAL, DESTROYS EXTERNAL DATA; DO NOT RUN BY DEFAULT:
# docker volume rm ps008-external-keep
```

Host folders `bind-data/` and `backups/` live on the host and are not touched by `docker compose down -v`. Remove host lab files only once sure backups aren't needed and paths are exact; **never run unverified recursive deletes**.

## 22. Checklist Before Running `docker compose down --volumes`

- **Is deleting data actually required?** To merely restart, use `restart`, `stop`/`start`, or `up`.
- **Right Docker context/daemon?** Local, Desktop VM, remote/CI?
- **Right project name?** Verify `-p`, `name:`, and `COMPOSE_PROJECT_NAME`.
- **Right merged Compose files?** Do `-f`, profiles, or service targets alter scope?
- **Listed actual named volumes?** Use `docker compose config --volumes` and `docker volume inspect`.
- **Inspected container `Mounts`?** Know mount type, `Name`/`Source`, and `Destination`.
- **Any shared or external volumes?** Check `external: true`, driver, and owners.
- **Any host bind sources?** `-v` won't delete host data, yet other steps might.
- **Any old anonymous volumes?** `down` keeps them without reattaching; later `down -v` won't clean older orphans.
- **Any data in writable layers?** Plain `down` without `-v` still deletes writable layers.
- **Is it database data?** Quiesce/back up consistently per DB docs; never blindly `tar` live writes.
- **Is the backup outside deletion scope?** Never store backups inside the volume slated for removal.
- **Has the backup been restore-tested?** Verify contents, schema, permissions, and business records.
- **Are RPO/RTO/rollback and approvers confirmed?** Mandatory for real data.
- **Need CI logs/artifacts before cleanup?** Collect them even when jobs fail.
- **Accounted for volume driver / host storage policies?** Logical removal can differ from physical retention.
- **Sure the project isn't shared with others?** Never prune daemon-wide or delete by prefix without inspecting.
- **What will you verify afterward?** Volume existence/removal, proper mounts, business data, and app health.

## 23. Self-Check Questions and Exercises

**Question 1.** How do `docker compose down` and `docker compose down --volumes` differ with respect to data?

**Question 2.** In Compose, do `--volumes` and `-v` after `down` mean the same thing?

**Question 3.** A service uses named volume `db-data` declared in top-level `volumes:`. If `down -v` succeeds, what happens to the database files?

**Question 4.** A service uses bind mount `./uploads:/uploads`. Does `down -v` delete `./uploads` on the host? Is that data completely immune to loss?

**Question 5.** Why can `/tmp/report.txt` inside the writable layer disappear after plain `down` even without `--volumes`?

**Question 6.** Why can an old anonymous volume still exist after `down` while the newly `up`ped service misses the old file?

**Question 7.** If you run `down -v` after a prior `down` then `up`, is the anonymous volume from the container **before the first `down`** guaranteed to be deleted?

**Question 8.** Do these two declarations share the same deletion behavior? (A) `volumes: { data: { name: global-data } }` and (B) `volumes: { data: { external: true, name: global-data } }`.

**Question 9.** Does `external: true` guarantee a volume can never be deleted or corrupted?

**Question 10.** Does `docker compose down -v` automatically delete built images, external networks, and all unused Docker volumes on the daemon?

**Question 11.** Why might a new project using `-p demo-v2` appear to "lose" the database from `-p demo-v1` even though nobody ran `down -v`?

**Question 12.** Does `docker volume inspect` display files inside a volume? How can you read its files?

**Question 13.** Why stop writers or use snapshots/DB-aware backups before archiving a data directory?

**Question 14.** If a backup file sits inside the very named volume about to be deleted, how does it help after `down -v`?

**Question 15.** If you run `docker compose up` after `down -v` and see a named volume recreated with **the same name**, are the old bytes back?

**Question 16.** Why is `docker volume prune` riskier on a shared daemon than deleting one verified anonymous volume by exact name?

**Question 17.** When is `down -v` acceptable in a CI job? What rules apply to project name, volume scope, and artifacts?

**Question 18.** Does `docker compose rm -v` share the same named-volume deletion scope as `docker compose down -v`?

**Question 19.** If `down -v` fails because another container uses the volume, can you treat the data as permanently safe?

**Question 20.** A database comes up healthy after `up` yet lost all records. List at least five non-destructive investigation and recovery steps.

### Suggested Answers

1. `down` normally keeps named and anonymous volumes; `down --volumes` also requests deleting **Compose-declared named volumes** and **anonymous volumes attached to removed containers**.
2. Yes. In the context of `docker compose down`, `-v` is shorthand for `--volumes`.
3. The volume is removed and its stored data is lost unless external backups, snapshots, or recovery mechanisms exist.
4. It does not delete the host bind path. Yet apps, operators, other scripts, or filesystem failures can still alter or delete contents.
5. `down` removes the service container, and the writable layer belongs to the container lifecycle rather than a named volume.
6. Anonymous volumes have random names; new containers normally receive fresh anonymous volumes instead of auto-reattaching old ones.
7. No. The older volume may already be an orphan unattached to the container removed during the later `down -v`.
8. No. (A) remains a Compose-managed volume despite its fixed name; (B) is external, so Compose will not delete it via `down -v`.
9. No. `external` only defines lifecycle ownership relative to Compose; admins or storage backends can still alter or delete the resource.
10. No. `--volumes` is neither `--rmi` nor `docker volume prune`, and external resources are not deleted by `down`.
11. Named volumes are namespaced by project name by default; two projects create/attach separate volumes.
12. No. `inspect` only returns metadata; to read files, mount the volume into an authorized container, preferring `readonly` during investigation.
13. If an app writes multiple files/transactions concurrently, `tar` can capture an inconsistent state; quiesce, use DB backup tools, or take snapshots.
14. It cannot aid recovery if the backup resided in the deleted volume; backups must live outside the deletion scope.
15. No. Same name only means resource identity, not data continuity; the newly created volume starts empty.
16. `prune` operates daemon-wide and can delete volumes currently unmounted yet belonging to other projects needing recovery later.
17. When data is **purely ephemeral**, project name is unique, no shared/prod volumes are referenced, artifacts/logs are captured beforehand, and cleanup is scoped and authorized.
18. No. `rm -v` targets anonymous volumes attached to stopped containers rather than removing top-level declared named volumes like `down -v`.
19. No. Engine only refuses while an active reference holds it; once that container disappears, the volume can be deleted.
20. Halt writes/deletes; record command/context/project; inspect `volume ls/inspect` and mount `Name`; search for old/external/bind/backup copies; restore to an isolated environment; verify schemas/records before resuming.

## Official References

- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): `-v/--volumes`, default container/network removal, external resources, and anonymous volumes.
- [Docker Docs — Define and manage volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): top-level `volumes`, `external`, `name`, and ownership semantics.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle, named/anonymous volumes, mounting, backups, and deletion.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layers, volumes, bind mounts, tmpfs, and intended usage.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreating, preserving/recreating anonymous volumes, and `--renew-anon-volumes`.
- [Docker Docs — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/): removing stopped containers and how `-v` differs from `down -v`.
- [Docker Docs — Compose quickstart: named volumes](https://docs.docker.com/compose/gettingstarted/): examples of data surviving `down`/`up` and resetting via `down -v`.
- [Docker Docs — docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/): deleting specific named volumes.
- [Docker Docs — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/): daemon-wide unused volume removal and dangerous options.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): targeting the right local/remote daemon.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): global options and inspecting models/objects.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): parsing, merging, interpolation, and volume listing before running.

**Conclusion:** `docker compose down --volumes` is not a harmless variant of `down`. It **removes containers/networks and deletes Compose-managed named volumes along with anonymous volumes attached to removed containers**, while external volumes and host bind paths are not deleted directly by Compose. **Plain `down` can still make an application lose writable-layer data or miss old anonymous volumes.** Always verify context, project, actual volume names, mount types, and backups before any destructive step; pass `-v` only when data destruction is an intentional, planned decision with a verified recovery path.
