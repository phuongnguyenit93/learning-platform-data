# Missing Data Caused by Wrong Volume or Bind Mount Attachment

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **truly deleted data**, **data obscured by a new mount**, **application reading the wrong path**, **container attached to a different volume**, and **permission errors**.
- Accurately read `Type`, `Name`, `Source`, `Destination`, `RW`, and `Propagation` in `docker inspect .Mounts` rather than guessing from YAML volume names.
- Use `docker context show`, `docker compose config`, `docker volume ls/inspect`, `docker exec`, and **read-only** file checks to trace data origins.
- Understand named volumes, anonymous volumes, bind mounts, container writable layers, `tmpfs`, and differences across Docker host/VM/remote daemons.
- Explain how mounts **obscure** existing image contents, **copy-up** behavior on empty named volumes, and `volume-nocopy`.
- Detect Compose project name changes, `external: true`/`name:`, working directory/Compose base paths, auto-created bind paths, and multiple `-f` file merges.
- Diagnose apps reading the wrong mount destination, wrong database URL, wrong UID/GID, `read_only`/`:ro`, SELinux labels, and service user permissions.
- Build two safe Alpine/Compose labs intentionally attaching the **wrong named volume** and **wrong bind source**, then verify before/after fixes without deleting data.
- Write a production runbook following the **never write or delete data before confirming the original dataset and consistent backups** rule, avoiding reckless `down -v`, `rm -v`, and `volume prune`.
- Design tests/monitoring to prevent the regression "deploy succeeded yet the app sees an empty database."

## 1. Opening Scenario: New Container Runs Yet "All Data Vanished"

A database or application container was just recreated. The HTTP server returns 200 and the UI loads, yet the user list is empty. An operator concludes:

> "Docker deleted the entire database when it created the new container."

That conclusion **lacks sufficient evidence**. Many explanations exist:

1. The new container mounted a **differently named volume**.
2. Compose ran under a **different project name**, creating a differently prefixed volume.
3. A bind mount points to a **different host directory or a freshly auto-created empty folder**.
4. The mount sits at `/data`, yet the application reads `/app/data`.
5. An empty mount **obscures** files packaged inside the image.
6. The app connects to a different database endpoint/environment than before.
7. Files exist yet the service user **lacks permission to read them**.
8. Storage/DB actually suffered an error or an explicit data deletion.

**The goal of troubleshooting is separating these hypotheses with evidence, not repeatedly deleting and recreating.**

## 2. Storage Landscape: Where Can Data Live?

~~~mermaid
flowchart TD
    APP["Application process"] --> PATH["Path inside container<br/>e.g., /var/lib/app"]
    PATH --> DEC{"Mount present at path<br/>or parent directory?"}
    DEC -->|"No"| LAYER["Image + container writable layer"]
    DEC -->|"Named/anonymous volume"| VOL["Docker volume<br/>daemon-managed storage"]
    DEC -->|"Bind mount"| HOST["Host source path<br/>on Docker daemon host/VM"]
    DEC -->|"tmpfs"| TMP["Temporary memory<br/>lost on stop/remove"]
    VOL --> ENGINE["Storage driver / plugin / host scope"]
    HOST --> ENGINE
    LAYER --> ENGINE
~~~

| Storage type | Survives `docker rm`? | Inspect signature | Risk |
| --- | --- | --- | --- |
| Image filesystem | Image contents remain in the image. | No mount overlaid on the read path. | **Obscured** if anything mounts over that destination. |
| Container writable layer | **No** when container is removed; survives stop/start of that same container. | Files written outside any volume/bind/tmpfs. | Recreating destroys unpersisted changes. |
| Named volume | Usually survives container removal unless explicitly deleted. | `Type=volume`, specific `Name`. | Attaching **different name** → sees different or empty dataset. |
| Anonymous volume | Lifecycle depends on actions, yet lacks a user-chosen stable name. | `Type=volume`, Docker-generated `Name`. | Recreate/Compose down may not reattach the old one. |
| Bind mount | Data lives at the **host source path**. | `Type=bind`, `Source` is host path. | Wrong folder, wrong daemon host, or permissions. |
| `tmpfs` | Does not survive container lifecycle. | `Type=tmpfs`. | Unsuitable for persistent storage. |

**Remember:** A named volume is not a backup; a database inside an intact volume can still be logically wiped, corrupted, overwritten, or errored.

## 3. First Rule: Never Cause Additional Loss While Investigating

When production data suddenly looks "empty," **never** start with:

~~~text
# DANGEROUS COMMANDS — NEVER run as initial troubleshooting steps
docker compose down -v
docker volume prune
docker system prune --volumes
docker rm -v CONTAINER_NAME
rm -rf /path/to/volume
chown -R ... /path/to/production-data
~~~

These can wipe volumes, data, history, or alter permissions on real datasets; none distinguishes "lost" from "looking in the wrong place."

### Priority Action Sequence

1. **Freeze write-capable actions** if the app is initializing fresh state into a wrong path and risking overwrites/migrations.
2. Preserve old containers, old volumes, and host paths if possible; avoid recreating again blindly.
3. Confirm daemon, project, container ID, image digest, mounts, and app data path.
4. Perform **read-only** inspection on suspected sources.
5. If copying/restoring is needed, use verified backups/copies and plan writer quiesce or consistent snapshots.
6. Only after confirming root cause should you update mounts and recreate under control.

**Never run `docker cp` writing into containers or `cp`/`rsync` into volumes while still unsure which dataset is authoritative.** Writes complicate recovery.

## 4. Decision Flowchart for Rapid Isolation

~~~mermaid
flowchart TD
    A["App sees missing data"] --> B["Confirm context + container ID + service"]
    B --> C["Inspect .Mounts and app data path"]
    C --> D{"Mounted at right destination?"}
    D -->|"No"| E["Wrong container path / env / subdirectory"]
    D -->|"Yes"| F{"What Type?"}
    F -->|"volume"| G["Check Name, project, volume inspect"]
    F -->|"bind"| H["Check Source path on daemon host"]
    F -->|"tmpfs / no mount"| I["Not expected persistent storage"]
    G --> J{"Is data in that source?"}
    H --> J
    J -->|"Yes"| K["Check permissions, RW, user, SELinux, app config"]
    J -->|"No"| L["Locate old volume/host path, backups"]
    K --> M["Fix config, verify read-only, then roll out"]
    L --> M
~~~

This is an **evidence-gathering sequence**, not an automated data-migration script. Any branch mutating state needs operator approval for that environment.

## 5. Preflight: Which Docker Daemon Are You Talking To?

~~~bash
docker context show
docker context ls
docker info --format 'Engine={{.Name}} OS={{.OSType}} DockerRootDir={{.DockerRootDir}}'
docker version
~~~

Meaning:

- `docker context show` reveals which context the CLI targets.
- Docker CLI on a laptop may control a **remote daemon**; named volumes and bind paths live on that daemon.
- Docker Desktop on macOS/Windows runs Linux containers in a Linux VM/backend with host file sharing. `/var/lib/docker` inside the VM **is not** a host folder to open or delete arbitrarily.
- Rootless Docker has a different data-root and UID mapping from rootful; never assume a fixed path holds every volume.

### Common Mistake

~~~text
Before deploy: docker context = lab-server
After deploy:  docker context = production-server
docker volume ls shows a different set of volumes
~~~

There is no basis to say a volume "disappeared" until you confirm you are querying the **same daemon/host/storage plugin**. Never treat matching volume names on two hosts as proof they share data.

## 6. Identify the Exact Running Container

~~~bash
docker ps -a
docker inspect --format 'ID={{.Id}} Name={{.Name}} Image={{.Image}}' CONTAINER_NAME
docker inspect --format 'Created={{.Created}} Status={{.State.Status}}' CONTAINER_NAME
~~~

With Compose, run from the **right project directory with the exact `-f` files**:

~~~bash
docker compose ls
docker compose ps -a
docker compose ps -q api
docker compose config
~~~

Replace `api` with the actual service name. `docker compose ps -q api` may filter by running state depending on Compose version; pass `ps -a -q api` when exited containers matter.

**Never rely on guessed container names from project folders:** Compose generated naming varies by version, `container_name`, and project name. Container **IDs and labels** are far more reliable.

### Inspect Container Labels

~~~bash
docker inspect \
  --format 'Project={{index .Config.Labels "com.docker.compose.project"}} Service={{index .Config.Labels "com.docker.compose.service"}}' \
  CONTAINER_NAME
~~~

If labels are absent, the format outputs empty values; never assume a container belongs to your current working directory's project without checking. Pick the container from verified listings.

## 7. Key Evidence: `docker inspect .Mounts`

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
~~~

A named volume mount looks like:

~~~json
[
  {
    "Type": "volume",
    "Name": "project_db-data",
    "Source": "/var/lib/docker/volumes/project_db-data/_data",
    "Destination": "/var/lib/postgresql/data",
    "Driver": "local",
    "Mode": "z",
    "RW": true,
    "Propagation": ""
  }
]
~~~

A bind mount:

~~~json
[
  {
    "Type": "bind",
    "Source": "/srv/app-data",
    "Destination": "/data",
    "Mode": "ro",
    "RW": false,
    "Propagation": "rprivate"
  }
]
~~~

These are **illustrative outputs**; fields/paths/Mode/Propagation vary by Engine and container. Volume drivers/plugins may show sources unlike `/var/lib/docker/volumes`.

| Field | How to read it |
| --- | --- |
| `Type` | `volume`, `bind`, `tmpfs`, etc.; selects the troubleshooting branch. |
| `Name` | Actual volume identifier for `Type=volume`; absent on bind mounts. |
| `Source` | Source path supplied by daemon/driver; host path for bind mounts. |
| `Destination` | **Path visible to the process inside the container**. |
| `RW` | If `false`, mount is read-only per mount metadata. |
| `Mode` | Mount options such as `ro`, `z`, `Z`, depending on mechanism. |
| `Driver` | Volume driver for Docker volumes. |
| `Propagation` | Mount propagation setting when relevant; rarely the cause of basic missing-data issues. |

**Three mandatory checks:** right container ID? right `Destination` that the app reads? right `Name`/`Source` matching the expected dataset?

## 8. `HostConfig.Binds` and `Config.Volumes` Do Not Replace `.Mounts`

You can also inspect:

~~~bash
docker inspect \
  --format 'Binds={{json .HostConfig.Binds}} Mounts={{json .HostConfig.Mounts}}' \
  CONTAINER_NAME

docker inspect \
  --format 'Image-declared-volumes={{json .Config.Volumes}}' \
  CONTAINER_NAME
~~~

Differences:

- `HostConfig.Binds`/`HostConfig.Mounts` record creation options passed via respective APIs.
- `Config.Volumes` reflects **volumes declared in image/container config** (e.g., Dockerfile `VOLUME`); **not a complete list of active mounts**.
- `.Mounts` is the clearest runtime source showing **actual mount types/sources/destinations reported by Docker**.

An image declaring `VOLUME /data` prompts Docker to create an **anonymous volume** if no named volume is supplied at creation. Overlooking this tricks operators into thinking data sat in the writable layer when it actually went into an anonymous volume.

## 9. Named Volumes: The Name Is an Identifier, Not an App Folder Path

Example:

~~~bash
docker volume create tr010-example
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data \
  alpine:3.21 sh -c 'printf "hello\n" > /data/message.txt'
~~~

Here:

- `tr010-example` is the volume name **on the current daemon**.
- `/data` is the mount destination **inside the container**.
- The file to read is `/data/message.txt`, not `/tr010-example/message.txt`.
- When the `--rm` container exits, **named volume `tr010-example` remains**, unless explicitly removed.

**Write examples** apply strictly to local/lab volumes you verified belong to no one else. Never run test writes against a volume holding a production DB.

## 10. Anonymous Volumes: Data May Persist Yet Be Hard to Reattach

Docker generates random names for anonymous volumes. Example:

~~~bash
docker run -d --name CONTAINER_NAME \
  --mount type=volume,target=/data \
  alpine:3.21 sleep 600
~~~

This is **syntax illustration only**; never run verbatim if that container name collides. Omitting `source` creates an anonymous volume.

Trace:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
docker volume ls
~~~

Across recreations, anonymous volumes may not reattach as hoped. Compose may preserve anonymous volumes across certain recreates, whereas `docker compose up -V`/`--renew-anon-volumes` intentionally allocates fresh ones; `docker compose down` does not delete anonymous volumes automatically, yet the next `up` typically will not reattach them since they lack stable names.

**Never assume "hashed names in `docker volume ls` = all junk."** An ugly hash can hold critical data needing recovery. Verify via container inspect, metadata, timestamps, and safe content checks before deleting anything.

## 11. Bind Mounts: Host Folder Path Dictates Visible Data

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/myapp/data,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

This runs only if **`/srv/myapp/data` exists on the Docker daemon host** and is readable through Docker. On a remote daemon, that source **is not a laptop folder**. On Docker Desktop, host paths go through Desktop's file-sharing layer.

Another case:

~~~text
Source=/srv/myapp/data-old
Destination=/data
~~~

is completely valid syntax yet mounts a **different** dataset. Docker has no idea `data-old` is wrong for business logic.

**Never mount `/var/lib/docker/volumes/NAME/_data` as a bind source to "patch around" named volumes.** Reference volumes via Docker volume names and APIs rather than coupling internal storage layout paths into mount configs.

## 12. Right Mount Type, Wrong `Destination`

Suppose the app config specifies:

~~~text
APP_DATA_DIR=/app/state
~~~

While Compose mounts:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - mydata:/data

volumes:
  mydata:
~~~

The app writes `/app/state`, while the volume sits at `/data`. The two paths never intersect. Writes land in the **container writable layer** and vanish upon recreate even though `mydata` sits untouched.

### How to Gather Evidence

1. Confirm the app's **effective data directory** from args/env/config—never guess from tutorial paths.
2. Inspect `Destination` in `docker inspect .Mounts`.
3. Inspect actual files read-only: bounded `ls -la`, `stat`, `find`.
4. If the app follows symlinks, resolve canonical paths against mounts.
5. For databases, verify whether an image/version bump changed the default data directory.

**Do not move files immediately.** Confirm the exact locations first; changing mount destinations abruptly can make an app initialize fresh state or trigger unintended migrations.

## 13. Mounts Obscure Existing Image Data

Suppose an image contains:

~~~text
Image:
  /app/data/seed.json
  /app/data/defaults.json
~~~

When a bind mount overlays `/app/data`:

~~~text
Container runtime:
  bind source /host/empty-dir -> /app/data

App sees /app/data = contents of /host/empty-dir
Image's seed.json/defaults.json are OBSCURED.
~~~

Docker Docs calls this **obscuring data by a mount**. Just like mounting a disk over a non-empty Linux directory, underlying files are not necessarily deleted, yet remain hidden while the mount stays active.

### Safe Confirmation

- Inspect the mount for `Type`, `Destination`, and `Source`.
- Start **a fresh container from the same image with no mount** in a test environment and inspect that path read-only.
- Never try unmounting inside a running production container to "reveal" files. Launching a **new unmounted container** is simpler and matches Docker Docs guidance.

**When image seed files are masked:** never "recover" them by deleting the existing volume. They are separate storage locations; decide first which data source the app actually needs.

## 14. Empty Named Volumes: Why Image Data Sometimes Copies In

Unlike bind mounts, when an **empty named/anonymous volume** mounts onto a non-empty image directory, Docker **normally copies** existing destination contents into the new volume (copy-up).

~~~text
Image /data/seed.txt
          |
          | attach empty named volume (default copy-up)
          v
Volume gets /seed.txt

Image /data/seed.txt
          |
          | attach bind mount /host/empty-dir
          v
Container sees empty directory (image file obscured)
~~~

### When Copy-Up Does Not Happen

- The volume **already contains data**; Docker will not overwrite existing volume data with new image contents.
- `volume-nocopy` or Compose `volume.nocopy: true` is set.
- The image path lacks the expected files.
- Another overlapping mount covers the target path.

~~~bash
# Syntax illustration requiring valid image and volume:
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data,volume-nocopy \
  IMAGE:TAG
~~~

**Crucial during upgrades:** If a newer image changes seed/default files, **an existing named volume does not update automatically** on recreate. Apps need explicit migration/versioning logic to update existing volumes.

## 15. `-v` Auto-Creating Bind Paths Masks Typos

Docker CLI has two mount syntaxes:

~~~bash
# -v bind mount: missing host source path may be auto-created as a directory.
docker run -v /host/dataa:/data IMAGE:TAG

# --mount bind mount: errors by default when host source path does not exist.
docker run --mount type=bind,source=/host/dataa,target=/data IMAGE:TAG
~~~

These are **illustrative only**; image/paths are placeholders. If the intended source is `/host/data` yet you mistype `/host/dataa`:

- `-v` can **auto-create an empty directory** on the daemon host at the typo path, making the app look like data "vanished."
- `--mount type=bind` fails cleanly with `bind source path does not exist`—helpful fail-fast behavior.
- Newer Docker versions offer `bind-create-src` on `--mount`; **keep it off** when you want typos caught.

**This applies to bind sources**, not named volumes. Docker normally auto-creates missing named volumes—which can also mask a mistyped volume name behind an empty new volume.

## 16. Docker Compose Bind Mounts: Short Syntax and Relative Paths

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./data:/var/lib/app
~~~

Compose treats `./data` as a relative **host source path** and `/var/lib/app` as the **container destination**. Relative host paths must begin with `.` or `..` so they aren't parsed as named volumes.

### Why `./data` Can Point Somewhere Unexpected

- Compose ran from a different base path/directory than assumed.
- Files moved to a new directory in CI/CD.
- Multiple Compose files merged via `-f` resolve relative paths against the **base/first Compose file**, not override files.
- `--project-directory` was changed.
- Compose runs against a backend/daemon that doesn't share the local directory you expect.

**Inspect resolved model before deploying:**

```bash
docker compose config
```

After deploying, **verify actual runtime paths**:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

Never trust `volumes: - ./data:/var/lib/app` in one source YAML alone; merged/interpolated output can differ.

## 17. Compose Long Syntax Prevents Accidental Empty Host Folders

Compose short-syntax bind mounts keep legacy compatibility: if the host source path is absent, Compose may auto-create an **empty directory**.

Fail-fast long syntax:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./data
        target: /var/lib/app
        read_only: false
        bind:
          create_host_path: false
```

On Compose versions supporting `bind.create_host_path: false`, missing sources **are not auto-created**, surfacing typos immediately at container creation.

**Do not apply blindly** to host paths your pipeline intentionally creates dynamically. Better yet, pre-create sources explicitly in provisioning, verify owner/perms/contents, and then run Compose.

### File vs. Directory?

When an app expects a config file:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./app-config.yaml
        target: /etc/app/config.yaml
        read_only: true
        bind:
          create_host_path: false
```

Never let a typo make `./app-config.yaml` auto-create as an **empty directory**, mounting a directory onto a path the app expects to open as a file.

## 18. Compose Project Name: Wrong Project Creates a Different Volume

Compose defaults project-managed volume names to:

~~~text
<project-name>_<volume-key>
~~~

Example:

~~~yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - db-data:/var/lib/app

volumes:
  db-data:
~~~

If the project is `orders`, the actual volume is `orders_db-data`. If a CI job runs the same Compose file under project `orders-staging`, it creates a fresh empty `orders-staging_db-data`. The container runs cleanly yet queries return empty results.

### Project Name Precedence

Per current Docker Compose rules, precedence is:

1. `-p` flag on the command line.
2. `COMPOSE_PROJECT_NAME` environment variable.
3. Top-level `name:` in the Compose model (merged result across `-f` files).
4. Project directory/base file directory per Compose rules.
5. Current directory name if no file is specified.

**Never assume folder name alone sets the project name.** Inspect verbatim deploy/CI commands, env vars, `docker compose config`, and actual volume listings:

~~~bash
docker compose config
docker volume ls
docker volume inspect VOLUME_NAME
~~~

During triage, look for **both old and new volumes** across previously used project names. Never delete the new volume solely because it looks empty; verify the app did not write new data into it during the incident.

## 19. `external: true` and `name:` for Stable Volumes

When a volume is managed outside Compose's lifecycle:

~~~bash
docker volume create orders-prod-db
~~~

In Compose:

~~~yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - dbstore:/var/lib/app

volumes:
  dbstore:
    external: true
    name: orders-prod-db
~~~

Meaning:

- `dbstore` is the **logical key** inside Compose.
- `orders-prod-db` is the **actual volume name** on the active Docker Engine.
- `external: true` requires the volume to exist beforehand; Compose **refuses to auto-create it** if missing, preventing silent fallback to an empty project-prefixed volume.
- External volumes are not removed by `docker compose down -v` per Compose semantics.

**Not a complete production pattern:** `example/database:1.0` is a placeholder; PostgreSQL/MySQL have specific data paths and requirements. Before switching to an external volume, verify DB format, schema, ownership, backups, image compatibility, and confirm old writers stopped safely.

### `name:` Without `external: true`

~~~yaml
volumes:
  dbstore:
    name: orders-prod-db
~~~

Here Compose skips the project prefix and uses `orders-prod-db`, yet it **remains a Compose-managed resource**, not protected from removal. To verify existence and decouple lifecycle from Compose cleanup, add `external: true` where appropriate and govern external deletions separately.

## 20. Same Volume Name on Two Docker Hosts Are Still Two Different Datasets

`orders-prod-db` can exist on two separate Docker daemons:

~~~text
Docker Engine host A:
  volume orders-prod-db -> dataset A

Docker Engine host B:
  volume orders-prod-db -> dataset B
~~~

With the default `local` volume driver, data stays bound to its host/Engine. Networked volume plugins can provide shared storage, yet you must inspect actual `Driver` and `Options` rather than guessing from the name.

### Typical Clues

- Deploy job moved to a new VM/host.
- Docker context changed.
- Docker Desktop switched Linux backends/VMs.
- Ephemeral CI runners changed hosts between runs.
- Swarm task rescheduled onto another node while using `local` driver.

### Diagnosis

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker volume inspect VOLUME_NAME
~~~

**Never cite matching mountpoint paths as proof of "same data"** across two hosts. Verify host identity, driver/plugin, and storage backend.

## 21. Multiple Compose Files and Env Vars Can Silently Switch Mounts

Suppose:

~~~yaml
# compose.yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - ./data:/app/data
~~~

An override:

~~~yaml
# compose.prod.yaml
services:
  api:
    volumes:
      - ./prod-data:/app/data
~~~

Running:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

can change the mount source per **target-path merge** while resolving relative paths against the **first/base Compose file**. Never read `compose.yaml` or `compose.prod.yaml` in isolation to guess the mount.

### Environment Interpolation

~~~yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ${APP_DATA_HOST_PATH}
        target: /app/data
        bind:
          create_host_path: false
~~~

If CI or a shell sets a different `APP_DATA_HOST_PATH`, Compose mounts a different directory or errors. Verify the resolved model via:

~~~bash
docker compose config
docker compose config --environment
~~~

`--environment` depends on Compose CLI version; if unsupported, inspect `docker compose config` and authorized shell/CI env vars. **Never print secrets to logs/terminals**; treat path variables and credentials separately.

### Safe Interpretation

Only edit Compose mounts after confirming the **merged configuration**, real container ID, and data location. Editing an override file while forgetting its `-f` flag at deploy time leaves deployments unchanged.

## 22. Conflicting Mounts, Nested Mounts, and Path Normalization

A container can hold more than one mount under `/data`:

~~~text
Volume A -> /data
Bind B   -> /data/config
~~~

When the app reads `/data/config/app.yaml`, the **nested mount** masks that subpath inside Volume A. Inspecting only `/data` misleads you about the real source.

### Steps to Follow

1. List **all** entries in `.Mounts`.
2. Identify the **most specific** matching mountpoint for the target path.
3. Follow symlinks and canonicalize paths if the app uses them.
4. Check the app's current working directory if the data path is relative.
5. Check whether an image upgrade changed the app's default data directory.

Example:

~~~text
App writes: ./state/db.sqlite
WorkingDir: /app
Expected:   /app/state/db.sqlite
Mount:      /state
Actual:     file lands in container writable layer, not the /state volume
~~~

Never assume matching folder names mean the same mount. **Absolute paths inside the container** govern everything.

## 23. "Missing Data" Due to Permissions, Not an Empty Volume

A process lacking UID/GID rights can get `Permission denied`, or the app may catch the error and show "no data found"—even though the data sits safely on the mount.

Check **inside the running app container**:

~~~bash
docker exec CONTAINER_NAME sh -c 'id; ls -ld /data; ls -la /data'
~~~

If the image lacks `sh`/`ls` (e.g., distroless), never install tools into production containers. Use observability tooling, authorized read-only `docker cp`, or an approved **read-only helper container** to inspect the volume (never run `chmod`/`chown` without understanding ID mapping).

### Common Permission Causes

- App upgraded from root to UID 10001.
- Existing named volume holds UID 0 files or files from another UID.
- Host bind source auto-created by `-v` is root-owned; non-root app cannot read/write.
- Rootless Docker or `userns-remap` maps UIDs/GIDs differently on host.
- ACLs, POSIX modes, or filesystem restrictions.
- SELinux/AppArmor denying despite permissive `ls -l` bits.
- `:ro` mount forbids writes; not missing data.

**Never run `chmod -R 777` or `chown -R` blindly on production volumes.** That breaks permission models or databases, introduces security risks, and extends downtime.

## 24. Read-Only Mounts: Readable Yet Unwritable for New Data

On a volume:

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-example,target=/data,readonly \
  alpine:3.21 ls -la /data
~~~

On a bind mount:

~~~yaml
services:
  api:
    image: example/app:1.0
    volumes:
      - type: bind
        source: ./data
        target: /app/data
        read_only: true
        bind:
          create_host_path: false
~~~

**Read-only is valid** for config/seed paths. Yet if the app tries writing DBs, logs, or uploads to a `:ro` mount, failed writes leave subsequent requests seeing no new data.

Check:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
docker logs --tail 80 CONTAINER_NAME
~~~

`RW=false` in `inspect` is key evidence. Still, write failures can also stem from permissions, quotas, full disk, or filesystem errors—not solely `ro` mounts.

## 25. SELinux and Docker Desktop: Same Path, Different Access

On SELinux-enabled Linux hosts, security labels can block container access to bind sources despite open Unix modes.

Docker supports `:z` and `:Z` on some bind-mount forms:

- `:z`: shared label across containers.
- `:Z`: private/unshared label for one container.

**Major warning:** Relabeling host directories affects the host and other containers. **Never apply `:Z` carelessly to `/home`, `/usr`, or sensitive host folders**; follow host policies, audit logs, and Docker Docs. Some backends/Swarm services handle mount options differently.

On Docker Desktop:

- Host file sharing runs through the Linux VM backend.
- Symlinks, permissions, case sensitivity, and file watching/consistency can differ from native Linux.
- A path existing on the host shell yet unshared/unauthorized in Desktop settings fails mounting.

**Never blame SELinux for every `Permission denied`.** Combine logs, app UID/GID, inspect, host filesystem/ACLs, and authorized audit logs.

## 26. Database Volumes Require Version Compatibility and Clean Stops

When pointing a DB container at an old volume, seeing `PG_VERSION` or database files is not enough. Also check:

- Does the DB engine **version/data format** support opening the old volume?
- Is an old service still writing to the volume concurrently?
- Are filesystem/user permissions compatible?
- Does the volume contain the exact DB data directory or a parent directory holding a subdirectory?
- Did migrations/schemas apply once cleanly or roll back safely?
- Do recovery mode/replication/WAL/logs allow consistent reads?

**Never attach one database directory to two independent DB servers and start both just to "check the data."** Databases demand exclusive writer locking and strict recovery semantics.

For production DB checks, use **read-only filesystem inventories, database-native backup/check tools, consistent snapshots**, and an engine/version-specific DBA runbook. Confirm ownership before stopping servers or swapping data directories.

## 27. Finding Old Datasets Without Touching Their Contents

### 27.1. List Existing Volumes

~~~bash
docker volume ls
docker volume ls --filter driver=local
~~~

This is **metadata lookup** only. Never judge a volume "empty" by its name or creation date.

### 27.2. Inspect Suspected Volumes

~~~bash
docker volume inspect VOLUME_NAME
docker volume inspect --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}' VOLUME_NAME
~~~

`Mountpoint` is an Engine/plugin-managed path; **never edit this directory directly**. On remote daemons, that path sits on the remote host, not the client.

### 27.3. Cross-Check Container References

~~~bash
docker ps -a --filter volume=VOLUME_NAME
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
~~~

Filtering containers by volume helps locate links, though removed old containers no longer show. An unreferenced volume **never means safe to delete**.

### 27.4. Verify Contents Read-Only if Needed

Use a **trusted read-only helper container** on the target Engine to inspect harmless markers/metadata—never start a database or "init" script:

~~~bash
docker run --rm \
  --mount type=volume,source=VOLUME_NAME,target=/inspect,readonly \
  alpine:3.21 sh -c 'id; ls -la /inspect'
~~~

Only use when the volume supports read-only mounting, permissions/driver allow it, and you are authorized. It **does not guarantee a consistent snapshot if an app is actively writing**. Limit output and audit access for sensitive data.

## 28. Safe Recovery: Simply Swap Mounts or Copy Data?

Scenarios:

| Evidence | Preferred approach |
| --- | --- |
| Right dataset sits in old named volume; new container uses another volume | Switch mount source **back to old volume**, after checking compatibility/writers. |
| Data sits in old bind path; Compose points to new path | Restore right path config; verify path existence and ownership. |
| Image seed files obscured by empty bind | Decide whether app wants image seeds or host overrides; configure cleanly. |
| Data sits inside preserved old container's writable layer | Extract **read-only via safe tooling**, back up; keep old container intact. |
| Old anonymous volume still exists | Identify via inspect/backup/metadata before migrating to a named volume. |
| Source data truly deleted or corrupted | Follow backup/snapshot/DB recovery runbook; mount swap alone won't help. |
| App wrote new records into the wrong new source | **Reconcile/merge** with old data per business logic; never overwrite blindly. |

### Recovery Principle

**Never copy live DB files with `cp -r`/`tar` and call it a consistent backup.** Active writers produce torn reads across files. Quiesce/stop writers or use DB-native backups/engine snapshots, test restores separately, and then switch.

### Avoid Unverified Cloning

Helper containers can copy between volumes, yet copying risks overwriting data and altering ownership. This troubleshooting guide limits live examples to **read-only checks**. Production copy/restore belongs in approved runbooks with backups and staging verification.

## 29. First 10-Minute Investigation Checklist

| Time | Collect | Question |
| --- | --- | --- |
| 0–2 min | Context/Engine, incident timeline, deploy ID | Did host or environment change? |
| 2–4 min | Effective Compose config, container IDs, image version | What changed between old and new containers? |
| 4–6 min | `.Mounts` Type/Source/Name/Destination/RW | Which dataset is the app actually mounting? |
| 6–8 min | Volumes list/inspect, host bind path, app data path | Where does the old data reside? |
| 8–10 min | Read-only metadata, logs/errors/permissions | Wrong source, masked, bad perms, or true data loss/corruption? |

Minute markers suggest **priority order**, not SLAs. Large production DBs or remote storage take longer and demand protecting consistency first.

### Summary Commands (Read-Only)

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker ps -a
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Labels}}' CONTAINER_NAME
docker volume ls
docker volume inspect VOLUME_NAME
docker logs --tail 80 CONTAINER_NAME
docker compose config
~~~

Run `docker compose config` only with the matching Compose inputs; it is irrelevant for standalone `docker run` containers.

## 30. Lab A — Create a Real Dataset in a Named Volume and Intentionally Mount the Wrong One

Uses **Alpine 3.21** with a tiny marker file—no real database, no host secrets, and no Docker socket.

### Prerequisites and Safety

- Local/lab Docker Engine permitting volume and container creation.
- Docker context **does not point to production**.
- Names `tr010-original`, `tr010-other`, and container `tr010-reader` **are unused**.
- `alpine:3.21` pullable or cached.
- Run `docker volume rm` at the end **only on the two lab volumes you created after verifying no needed data remains**.

### Preflight

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker volume ls
docker ps -a --filter name=tr010-
~~~

If lab names already exist, **pick a unique prefix consistently** before running; never run `docker volume rm` to free a taken name.

### Step 1 — Create Two Named Volumes

~~~bash
docker volume create tr010-original
docker volume create tr010-other
docker volume inspect tr010-original tr010-other
~~~

Two `local` volumes on one Engine sit under neighboring mountpoints, yet remain **two completely separate datasets**.

### Step 2 — Write a Harmless Marker to the Original Volume

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-original,target=/data \
  alpine:3.21 \
  sh -c 'printf "source=original\nrecord=order-42\n" > /data/marker.txt'
~~~

Verify read-only:

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 cat /data/marker.txt
~~~

Expected output:

~~~text
source=original
record=order-42
~~~

**Key point:** `--rm` removes the temporary container; the named volume and marker survive.

## 31. Lab A — Intentionally Attach the Wrong Volume and Diagnose

### Step 3 — Start Reader Mounted to the Other Volume

~~~bash
docker run -d --name tr010-reader \
  --mount type=volume,source=tr010-other,target=/data,readonly \
  alpine:3.21 sleep 600
~~~

Because `tr010-other` is separate and empty, `tr010-reader` **does not see** `tr010-original`'s file.

~~~bash
docker exec tr010-reader sh -c \
  'ls -la /data; if test -e /data/marker.txt; then echo "UNEXPECTED marker found"; else echo "EXPECTED missing marker"; fi'
~~~

### Step 4 — Read Metadata Before Fixing

~~~bash
docker inspect --format '{{json .Mounts}}' tr010-reader
docker inspect --format 'Image={{.Image}} Status={{.State.Status}}' tr010-reader
docker volume inspect tr010-original tr010-other
~~~

Expect reader's mount to show:

~~~text
Type=volume
Name=tr010-other
Destination=/data
RW=false
~~~

**Diagnosis:** app path `/data` is right and read permission is fine, yet the **volume name is wrong**. There is zero evidence `tr010-original` was deleted.

### Step 5 — Fix Source via a New Container Without Copying Data

~~~bash
docker stop tr010-reader
docker rm tr010-reader

docker run -d --name tr010-reader \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 sleep 600

docker inspect --format '{{json .Mounts}}' tr010-reader
docker exec tr010-reader cat /data/marker.txt
~~~

Output now shows Step 2's marker. We merely **switched the mount source** by recreating the reader—**zero data copying** between volumes.

**Production note:** Recreating a container attached to a real database volume requires quiescing writers, verifying version/schema compatibility, backups, and a rollout plan. This Alpine read-only lab does not replace a DB recovery runbook.

## 32. Lab A — Independent Verification and Cleanup

### Confirm the Two Volumes Remain Distinct

~~~bash
docker run --rm \
  --mount type=volume,source=tr010-other,target=/data,readonly \
  alpine:3.21 ls -la /data

docker run --rm \
  --mount type=volume,source=tr010-original,target=/data,readonly \
  alpine:3.21 cat /data/marker.txt
~~~

If results differ from expectations, inspect actual outputs rather than forcing deletions/overwrites.

### Remove Container First

~~~bash
docker stop tr010-reader
docker rm tr010-reader
~~~

### Remove Lab Volumes Only After Confirming Ownership

~~~bash
docker volume inspect tr010-original tr010-other
docker ps -a --filter volume=tr010-original
docker ps -a --filter volume=tr010-other
~~~

Once sure both hold only lab markers and **no containers reference them**, remove:

~~~bash
docker volume rm tr010-original tr010-other
~~~

**Never run** `docker volume prune` or `docker system prune --volumes` to clean labs. If in any doubt about ownership, **leave it intact** and check with the owner.

## 33. Lab B — Reproduce a Bind Mount Pointing to the Wrong Directory

This lab uses an isolated Compose project without named volumes, databases, or ports—just markers in host folders you create.

### Layout

~~~text
tr010-bind-lab/
├── compose.yaml
├── expected-data/
│   └── marker.txt
└── other-data/
    └── marker.txt
~~~

These files are **created by the learner inside a dedicated practice directory**. Authoring this lesson creates no extra files outside the assigned doc pair.

### Create Directories and Markers in Bash/Zsh

~~~bash
mkdir -p tr010-bind-lab/expected-data tr010-bind-lab/other-data
cd tr010-bind-lab
printf 'source=expected\n' > expected-data/marker.txt
printf 'source=other\n' > other-data/marker.txt
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .\tr010-bind-lab\expected-data
New-Item -ItemType Directory -Force .\tr010-bind-lab\other-data
Set-Location .\tr010-bind-lab
Set-Content -LiteralPath .\expected-data\marker.txt -Value 'source=expected'
Set-Content -LiteralPath .\other-data\marker.txt -Value 'source=other'
~~~

**Never use a directory holding personal or production data.** `tr010-bind-lab` must be a new directory you own.

## 34. Lab B — Fail-Fast Compose with Verified Bind Source

Contents of `compose.yaml`:

~~~yaml
name: tr010binddemo

services:
  reader:
    image: alpine:3.21
    command: ["sleep", "600"]
    volumes:
      - type: bind
        source: ./expected-data
        target: /data
        read_only: true
        bind:
          create_host_path: false
~~~

**Explanation:**

- `source: ./expected-data` resolves relative to project/base Compose file.
- `target: /data` is the container path.
- `read_only: true` prevents the reader from mutating host markers.
- `create_host_path: false` forces Compose to error if the host source is missing rather than silently creating an empty folder.
- `command: sleep 600` keeps the container alive briefly for inspection.

### Run and Verify the Right Source

~~~bash
docker context show
docker compose config
docker compose up -d
docker compose ps -a
docker compose exec -T reader cat /data/marker.txt
~~~

Expected:

~~~text
source=expected
~~~

Inspect actual mount from container ID (Bash/Zsh):

~~~bash
cid=$(docker compose ps -q reader)
docker inspect --format '{{json .Mounts}}' "$cid"
~~~

PowerShell:

~~~powershell
$cid = docker compose ps -q reader
docker inspect --format '{{json .Mounts}}' $cid
~~~

Confirm `Source` points to the **actual `expected-data` folder** with `Destination=/data` and `RW=false`.

## 35. Lab B — Point to Wrong Source to Reproduce the Error

In `compose.yaml`, **change only**:

~~~yaml
# Before:
source: ./expected-data

# After:
source: ./other-data
~~~

This is an **illustrative diff**, not a full Compose file. Because `other-data` exists, the config stays valid and the container runs—precisely why this mistake passes unnoticed.

### Redeploy in the Lab

~~~bash
docker compose config
docker compose up -d --force-recreate
docker compose exec -T reader cat /data/marker.txt
~~~

Output:

~~~text
source=other
~~~

Meanwhile the true data file **remains intact**:

~~~bash
cat expected-data/marker.txt
~~~

PowerShell equivalent:

~~~powershell
Get-Content -LiteralPath .\expected-data\marker.txt
~~~

**Evidence-based conclusion:**

- Host source still contains `source=expected`.
- New container sees `source=other`.
- `docker inspect .Mounts` confirms the bind source path changed.
- Zero grounds to claim Docker deleted the original data; the container simply reads a **different directory**.

### Restore

Change `source: ./other-data` back to `source: ./expected-data`, then:

~~~bash
docker compose config
docker compose up -d --force-recreate
docker compose exec -T reader cat /data/marker.txt
~~~

Output returns `source=expected`. In production with active writers or stateful services, **never run `--force-recreate` casually**—plan writer stop/quiesce, backups, and rollbacks.

## 36. Lab B — Nonexistent Path and How Fail-Fast Protects Data

Suppose someone mistypes:

~~~yaml
volumes:
  - type: bind
    source: ./expectedd-data
    target: /data
    read_only: true
    bind:
      create_host_path: false
~~~

Because `expectedd-data` does not exist and `create_host_path: false` is set, Compose/Engine **errors at container creation** instead of silently mounting a fresh empty host folder.

**Why failing at startup is good:** on a stateful app, launching against an empty directory can initialize a blank DB, run improper migrations, and split state needing painful reconciliation. Fail-fast catches typos before initialization happens.

**Never create `expectedd-data` just to clear the error.** Fix the typo back to `expected-data`.

### Clean Up Only the Compose Project

Inside `tr010-bind-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

`expected-data/marker.txt` and `other-data/marker.txt` remain **on the host**. `docker compose down` removes project containers and networks, not host bind directories.

When finished, you may delete **only the lab directory you created** via your OS after confirming it holds nothing else. Never confuse host folders with Docker volume cleanup.

## 37. Optional Lab C — Image Contents Obscured; Volume Copy-Up vs. Bind Mounts

This lab explains the behavior many misread as "Docker deleted my seed files."

### Create an Image with Default Files

In a **dedicated practice directory** with a `Dockerfile`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /demo && printf 'source=image\n' > /demo/seed.txt
CMD ["cat", "/demo/seed.txt"]
~~~

Build:

~~~bash
docker build -t tr010-seed:1.0 .
docker run --rm tr010-seed:1.0
~~~

Expected: `source=image`.

### Test Empty Named Volume Copy-Up

Use only unused names:

~~~bash
docker volume create tr010-seed-data
docker run --rm \
  --mount type=volume,source=tr010-seed-data,target=/demo \
  tr010-seed:1.0
~~~

When the volume is truly **empty** under default Docker copy-up, you still read `source=image` because `seed.txt` copied from the image into the volume on mount.

### Test `volume-nocopy`

~~~bash
docker volume create tr010-nocopy
docker run --rm \
  --mount type=volume,source=tr010-nocopy,target=/demo,volume-nocopy \
  tr010-seed:1.0
~~~

Default `cat /demo/seed.txt` **fails** because the empty volume obscures `seed.txt` and `volume-nocopy` prevents copy-up. Non-zero exit here is the **expected demonstration outcome**, not a broken image.

### Compare Against an Empty Bind Mount

Create an empty host directory `./empty-bind` inside the lab folder, then:

~~~bash
docker run --rm \
  --mount type=bind,source="$(pwd)/empty-bind",target=/demo,readonly \
  tr010-seed:1.0
~~~

The image file is also **obscured** because bind mounts never copy-up. This uses Bash/Zsh with local/host path compatibility; PowerShell requires adapting the absolute path and Desktop sharing rules.

### Clean Up Exact Lab Artifacts

~~~bash
docker volume inspect tr010-seed-data tr010-nocopy
docker ps -a --filter volume=tr010-seed-data
docker ps -a --filter volume=tr010-nocopy
~~~

Once sure both belong solely to the lab and no containers use them:

~~~bash
docker volume rm tr010-seed-data tr010-nocopy
docker image rm tr010-seed:1.0
~~~

**Do not run** if names match someone else's artifacts; remove only resources you created. If a container still references the image, `docker image rm` fails—do not force-delete globally.

## 38. Case Study: Project Name Change Makes the Database Look "Reset"

### Context

Before deploy:

~~~text
docker compose -p orders up -d
Actual volume: orders_db-data
Dataset: 120,000 orders
~~~

After changing a CI script:

~~~text
COMPOSE_PROJECT_NAME=orders-canary
Actual volume: orders-canary_db-data
Dataset: empty; app initialized fresh schema
~~~

The app connects to the DB cleanly with zero errors, yet the API shows zero orders.

### Root Cause Analysis

1. Same logical volume key `db-data` in Compose.
2. **Different Compose project name** produced a different actual volume name.
3. The old named volume was not deleted.
4. The DB image initialized an empty database inside the new volume.
5. Check whether new writes hit the canary volume before switching back.

### Remediation

- Inspect the new container: `.Mounts[].Name`.
- Inspect both volumes with `docker volume inspect` and authorized **read-only** checks.
- Verify DB engine compatibility, schema version, backups, and writer lifecycle.
- Fix the project name or declare a stable **`external` volume** by design.
- Recreate/roll out the container onto the right volume after stopping/quiescing writers.
- If the canary volume accepted new writes, **never delete/overwrite it**—reconcile per business logic.

**Verification evidence:** new container inspect shows the right volume name, DB-native checks confirm consistent records, queries return expected data, and nothing writes to the wrong dataset anymore.

## 39. Case Study: Typo in Bind Path Makes Docker Auto-Create an Empty Folder

A team runs:

~~~text
Expected source: /srv/orders/data
Actual source:   /srv/orders/dtaa
Mount target:    /var/lib/orders
~~~

Using `docker run -v` or Compose short syntax, the missing path auto-created as an **empty directory**. The app started, old data disappeared, and new writes landed in the wrong folder.

### Evidence

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
~~~

Source shows `/srv/orders/dtaa` instead of `/srv/orders/data`. Always verify on the daemon host, not a separate laptop.

### Remediation

1. Pause writers if needed to halt split-brain writes in the wrong directory.
2. Snapshot/back up data from both the right and wrong paths if writes occurred.
3. Fix the source path configuration.
4. Use `--mount type=bind` (fails fast when missing) or Compose long syntax `bind.create_host_path: false`.
5. Add preflight checks for source existence, ownership, marker files, and expected path.

**Never delete `dtaa` assuming it's junk.** It may contain valid records written during the incident.

## 40. Case Study: New Image Changed Data Directory While Compose Stayed Unchanged

App version A writes to:

~~~text
/app/data/db.sqlite
~~~

Version B moves to:

~~~text
/var/lib/app/data/db.sqlite
~~~

Compose still mounts:

~~~yaml
volumes:
  - data:/app/data
~~~

Version B writes its new database into the unmounted container writable layer; the next recreate wipes it, while volume `data` still holds version A's old dataset.

### Analysis

- **Mount Source is right**, yet **Destination no longer matches the app's data directory**.
- Logs may say "created new database" without any mount error.
- Mounts do not follow app directory refactors automatically.

### Remediation

- Read release notes before upgrades for path/migration changes.
- Compare effective app config against `docker inspect .Mounts`.
- Keep the old container intact to extract new writes from its writable layer **if writes happened**—do not delete hastily.
- Migrate/restore data per app runbook, back up, and test.
- Update the mount target for version B and test persistence across recreate in staging.

**Essential test:** create a test record, recreate the container with the same persistent store, and verify the record remains.

## 41. Case Study: Volume Holds Files Yet Non-Root App Cannot Read Them

Image A ran as UID 0, creating root-owned files in the volume. Image B hardened to `USER 10001:10001`.

After upgrade:

~~~text
docker inspect: right named volume
docker exec ... ls -la: files exist
application log: permission denied
UI: fails to load data
~~~

### Analysis

This is **not a wrong mount source**, despite resembling missing data at first glance. Check UID/GID/ACL/SELinux/userns mappings and **all parent directory permissions**, not just the leaf file.

### Remediation

- Check effective process user and filesystem owner/mode/ACLs.
- Check whether rootless/userns remapping shifts host UIDs.
- Apply minimal ownership/ACL adjustments via an approved migration job if needed.
- Never reflexively run `chmod -R 777`/`chown -R` or disable SELinux.
- Test on a data copy in staging for both read and write before rolling out.

**Lesson:** `File exists` and `Application can read` are two distinct statements.

## 42. Case Study: Empty Mount Obscures Default Image Files

Dockerfile:

~~~dockerfile
FROM alpine:3.21
COPY defaults/ /app/defaults/
~~~

Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./local-defaults:/app/defaults
~~~

When `./local-defaults` is empty, the app cannot find templates/configs packaged inside the image.

### Avoid Misreading

- Dockerfile `COPY` worked fine; the image isn't broken.
- The bind mount **obscures** image contents at the destination.
- Removing the bind mount in Compose makes image files "reappear" when **recreating the container**.
- Empty Docker volumes behave differently due to default copy-up.

### Design Choice

If you only need to override **one config file**, mount that specific file path or use layered app configs instead of mounting an empty folder over the image's defaults directory.

## 43. Case Study: Same Volume Name on CI Host vs. Production

A pipeline runs:

~~~bash
docker context show
docker volume ls
~~~

On the CI runner, an `app-data` volume exists with similar metadata. Yet production runs on a different daemon host. The two hosts maintain **independent** `local`-driver volumes.

**Problem:** CI checked volumes on **a daemon where the production app doesn't even run** and declared production data safe.

**Fix:**

1. Record daemon/host/context identity in every inventory entry.
2. With Docker Desktop or remote contexts, confirm which host/VM owns the source.
3. For multi-node orchestration, use appropriate shared/persistent storage drivers and rescheduling policies.
4. Never trust volume name alone; verify driver, options, mount source, labels, and app-level data checks.

**A local volume never replicates automatically to another node just because the names match.**

## 44. Symptom-Based Troubleshooting Table

| Symptom | Primary hypothesis | Non-destructive verification |
| --- | --- | --- |
| Empty DB after `up` | Different Compose project prefix. | Inspect `.Mounts[].Name`, project labels, `volume ls`. |
| Volume name matches yet data differs | Different daemon host/context or driver. | `docker context show`, `docker info`, `volume inspect`. |
| Host bind path has files, app sees empty dir | Wrong/mistyped source or path resolution shift. | `docker inspect .Mounts`, `docker compose config`. |
| `-v` used nonexistent source yet container started | Docker auto-created host directory. | Check host `Source` path; switch to fail-fast `--mount`. |
| Compose relative path changed after override file | Multiple `-f` base path/`--project-directory`. | Check exact CLI command and `docker compose config`. |
| Image file present unmounted, gone when mounted | Mount obscures image contents. | Compare unmounted vs. mounted containers from same image. |
| Empty named volume starts with seed files | Docker copied-up image data. | Read volume contents; note copy-up semantics. |
| Empty named volume lacks seed files | `volume-nocopy` or image path lacked files. | Inspect mount options and image filesystem. |
| Data present yet app gets `Permission denied` | UID/GID/ACL/SELinux/userns mismatch. | `id`, `ls -la`, audit/LSM, check `RW`. |
| App reads old data yet cannot write new | `:ro` mount, full filesystem, or permissions. | `.Mounts[].RW`, logs, host disk/quotas. |
| Recreating container loses new files | Writes went to container writable layer. | Compare app data path vs. mount `Destination`; keep old container. |
| Volume exists with zero attached containers | Possible orphaned volume needing recovery. | `volume inspect`, backup/metadata, read-only sample. |
| Old anonymous volume didn't reattach after `down`/`up` | No stable user-given name. | Inspect/history, locate volume IDs; never prune. |
| Data truly vanished right after `docker compose down -v` | `-v` removed project named/anonymous volumes per command. | Check backups and storage snapshots; never fake data. |
| `docker volume inspect` shows Mountpoint absent from local shell | Remote Docker daemon or Desktop VM. | Verify target daemon host; never hard-code internal path. |
| Container runs yet reads another environment's data | DB URL/env override, not mount. | Effective app config, credentials per authorization. |
| Two mounts `/data` and `/data/config` | Nested mount masks subpath. | Inspect all `.Mounts`, pick longest matching prefix. |
| Mounted config file yet app reports directory | Short-syntax bind auto-created directory. | Inspect host source type; use fail-fast checks. |
| Storage driver/plugin returns I/O errors | Backend/NFS/network storage outage. | Driver logs, backend health; don't assume empty volume. |
| SQLite file present yet schema empty | App opened a different file or auto-created new DB. | Log resolved DB path, file metadata, open handles if allowed. |
| DB reports incompatible data directory | Data format/engine version mismatch. | Release notes, DB diagnostics, backups; don't force start. |

### Similar Symptoms Requiring Different Fixes

| Situation | What to change |
| --- | --- |
| Wrong `Name` | Fix named volume source/external reference. |
| Wrong bind `Source` | Fix verified host path/Compose base path. |
| Wrong `Destination` | Fix container target or app data directory. |
| `RW=false` yet needs writes | Review policy and grant controlled write access. |
| Wrong UID/GID | Design permission/ownership migration. |
| Corrupted data | DB recovery/backup—not merely swapping mounts. |

## 45. Anti-Patterns to Avoid

- **Assuming data was deleted solely from an empty UI** without inspecting mounts and original storage.
- **Running `docker compose down -v` to "reset"** while investigating a missing DB.
- **Running `docker volume prune` because many unnamed volumes exist.**
- **Using `-v` on unverified paths letting Docker auto-create folders.**
- **Reading only one Compose file** instead of merged/interpolated effective config.
- **Reading only the logical volume key**, ignoring Compose project name / actual volume name.
- **Editing laptop paths** while Docker CLI targets a remote daemon.
- **Treating `/var/lib/docker/...` mountpoints as safe paths to copy/delete manually.**
- **Treating `Config.Volumes` as the full list of active mounts** instead of `.Mounts`.
- **Running `chmod -R 777`/`chown -R` hastily** to clear permission errors.
- **Running two DB writers concurrently on one data directory** to check integrity.
- **Copying raw DB files from an active writer** and calling it a consistent backup.
- **Assuming a named volume cannot be deleted or corrupted.**
- **Assuming existing named volumes auto-update seed files from newer images.**
- **Assuming `read_only: true` is the sole cause of write errors**, ignoring quotas, ownership, and SELinux.
- **Fixing a mount without testing container recreate**, leaving bugs hidden until the next deploy.

## 46. Self-Check Exercises

**Q1.** A new container cannot find old data. What should Docker commands verify first?
*Hint:* Docker context/daemon, container identity, and mount metadata; avoid deleting or restarting.

**Q2.** How do bind mount `Source` and `Destination` differ?
*Hint:* `Source` is the daemon-used host path; `Destination` is the path inside the container.

**Q3.** In `.Mounts`, which fields identify the actual mounted named volume?
*Hint:* `Type=volume` and the volume's `Name`.

**Q4.** Does `Config.Volumes` list all actual mounts?
*Hint:* No. Use `.Mounts` for actual mounts reported by Docker.

**Q5.** Why might `docker volume ls` on a laptop miss production volumes?
*Hint:* Context targets a different daemon or Desktop/remote backend.

**Q6.** Does Docker Engine copy files into an **empty named volume** mounted over a non-empty image folder?
*Hint:* Yes by default, barring options like `volume-nocopy`.

**Q7.** What happens when bind-mounting an empty host folder over a non-empty image folder?
*Hint:* Image files at that path are obscured, not copied into the host folder.

**Q8.** How do `docker run -v /missing:/data` and `--mount type=bind,source=/missing,target=/data` differ when source is missing?
*Hint:* `-v` may auto-create the directory; `--mount` errors by default.

**Q9.** Can Compose short syntax `./data:/data` auto-create a missing host source?
*Hint:* Yes; long syntax `bind.create_host_path: false` fails fast.

**Q10.** Changing project name from `orders` to `orders-v2` does what to volume `db-data`?
*Hint:* Creates/mounts a differently named volume per project prefix.

**Q11.** How does `external: true` differ from setting only `name: fixed-name`?
*Hint:* `external` requires pre-existence and prevents Compose from managing lifecycle normally.

**Q12.** Should an unattached volume automatically be treated as junk?
*Hint:* No. It can hold datasets needed for recovery.

**Q13.** App writes `/app/state/db.sqlite` while the volume mounts at `/data`. What is the risk on recreate?
*Hint:* Files land in the writable layer and do not survive removal/recreate.

**Q14.** Files exist yet the app reports permission denied. Does that mean the volume is empty?
*Hint:* No; inspect UID/GID, ACLs, LSM, and read-only flags.

**Q15.** Can `docker compose config` replace `docker inspect .Mounts`?
*Hint:* No. One shows intended model, the other shows actual runtime mount metadata.

**Q16.** When another mount attaches at `/data/config`, which source serves `/data/config/x`?
*Hint:* The most specific prefix mount obscures that subpath under `/data`.

**Q17.** To inspect an old DB volume, should you run old and new DB instances rw on the same data directory simultaneously?
*Hint:* No; follow DB runbooks with a single writer per engine semantics.

**Q18.** New data was written to the wrong volume during an incident; can you delete the wrong volume right after switching back?
*Hint:* No. Preserve and reconcile those new writes.

**Q19.** Does `docker compose down` delete named volumes by default? What about `down -v`?
*Hint:* `down` does not; `-v` deletes scoped volumes per Docker Compose semantics.

**Q20.** How do you prevent data directory shifts across image versions?
*Hint:* Release note reviews, config-to-mount validation, persistence tests across recreates, and backups.

## 47. Mount Troubleshooting and Prevention Checklist

- [ ] Confirmed exact Docker context/Engine/host before acting.
- [ ] Avoided `prune`, `down -v`, `rm -v`, or host deletions before locating original data.
- [ ] Recorded container ID, image version/digest, and Compose project/service labels.
- [ ] Inspected all `.Mounts` with `Type`/`Name`/`Source`/`Destination`/`RW`.
- [ ] Matched `Destination` against the app's actual data directory.
- [ ] Checked working directory, env, configs, symlinks, and nested mounts.
- [ ] Distinguished writable layer, named/anonymous volume, bind mount, and `tmpfs`.
- [ ] For named volumes, verified **actual name**, not just Compose logical key.
- [ ] Checked project name precedence across `-p`, `COMPOSE_PROJECT_NAME`, `name:`, and directory.
- [ ] Confirmed whether the volume is Compose-managed or `external: true`.
- [ ] For bind mounts, verified source path **on the daemon host/backend**.
- [ ] Ran `docker compose config` to inspect resolved paths after merge/interpolation.
- [ ] Preferred `--mount type=bind` or `bind.create_host_path: false` to catch missing sources.
- [ ] Accounted for mount obscuring; copy-up on empty volumes vs. none on binds.
- [ ] Checked `volume-nocopy`/`volume.nocopy` if seed files are absent.
- [ ] Verified UID/GID/ACLs/read-only/SELinux beyond mere file existence.
- [ ] Checked whether new writes landed in the wrong source before switching back.
- [ ] Ensured consistent backups/snapshots and app/DB recovery runbooks.
- [ ] Never launched two DB writers on the same data directory to "test."
- [ ] Verified image/DB version/schema compatibility before reattaching volumes.
- [ ] Never manually edited Docker-managed volume mountpoints without infra procedures.
- [ ] Validated via read-only helper containers on labs or copies.
- [ ] Inspected the **new container** post-fix and ran app-level data checks.
- [ ] Tested persistence across recreate/redeploy in staging/CI.
- [ ] Enforced ownership, labeling, backups, and retention for persistent volumes.
- [ ] Added alerts/gates when Compose project name, bind source, or mount destination changes unexpectedly.
- [ ] Never deleted anonymous volumes solely for having long hashes or zero current attachments.
- [ ] Cleaned lab resources by exact name only; never pruned daemon-wide.

## 48. Conclusion: Wrong Mounts Hide Data, Not Necessarily Delete It

When an updated app shows missing data after deploy/recreate, **the safest reaction is tracing from app path → container mount → Docker host/storage**. Identical images and app paths read completely different datasets if Compose project, volume name, bind source, or Docker context shifted.

`docker inspect --format '{{json .Mounts}}' CONTAINER_NAME` is the anchor of triage, backed by `docker compose config`, `docker volume inspect`, and read-only data checks. Understanding **mount obscuring**, **empty-volume copy-up**, **bind source auto-creation**, and **project-scoped volume naming** prevents destructive recovery mistakes.

**Never equate "empty UI" with "Docker deleted my volume."** Equally, never assume existence means health: files may be corrupt, permissions wrong, DB formats incompatible, or new writes split into another volume. With stateful systems—especially databases—quiesce writers, back up, and reconcile via dedicated runbooks.

Workflow to remember: **verify daemon → pinpoint container → inspect all mounts → match actual app data path → locate old volume/bind source → check read-only/permissions → preserve both old and new data → fix config → recreate cleanly → verify persistence functionally**.

## Official References

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, reuse, obscuring image contents, empty-volume copy-up, and `volume-nocopy`.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source on daemon, `-v` vs. `--mount`, auto-creating host paths, obscuring, and SELinux.
- [Docker Docs — Compose volume mounts in service spec](https://docs.docker.com/reference/compose-file/services/#volumes): mount types, short/long syntax, and options.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `bind.create_host_path`, relative host paths, and `volume.nocopy`.
- [Docker Docs — Define and manage volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): project scoping, `name:`, `external: true`, and labels.
- [Docker Docs — Specify a Compose project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:`, and precedence.
- [Docker Docs — Merge multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): relative paths resolving to base/first Compose file and override semantics.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): merged model, interpolation, and path resolution.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting container config and mount metadata.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): volume driver, `Name`, `Mountpoint`, `Options`, `Scope`.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): named/anonymous volumes, `-v`, and post-`down` lifecycle.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreation, `--force-recreate`, and `--renew-anon-volumes`.
- [Docker Docs — Keep data with volumes and bind mounts](https://docs.docker.com/learn/content/keep-data-with-volumes-and-bind-mounts/): example where data survives in a volume while a new container points elsewhere.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): prune scope and risk of deleting needed data.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): identifying which Docker daemon/endpoint CLI uses.
