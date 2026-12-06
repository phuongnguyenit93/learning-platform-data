# Investigating Empty Volumes or Permission-Denied Write Errors

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish **a genuinely empty volume**, **the application writing to the wrong path**, **data masked by a mount**, **Compose selecting the wrong volume/project/daemon**, **no persistence**, and **insufficient write permissions**.
- Understand the differences among **named volumes**, **anonymous volumes**, **bind mounts**, **tmpfs**, and the container's **writable layer**, especially across container recreates.
- Read the interpolated model via `docker compose config`, list containers and volumes for the right project, and inspect `Type`, `Source`, `Destination`, and `RW` in `docker inspect .Mounts` to verify **actual** mounts.
- Use `docker compose logs`, `ps`, `exec`, `id`, `ls -ldn`, `stat` (when available), and **non-destructive** write checks to distinguish `EACCES`, `EPERM`, `EROFS`, `ENOSPC`, and `EDQUOT`.
- Investigate **UID/GID**, supplementary groups, mode bits, parent-directory traversal permissions, ACLs, SELinux, rootless Docker, `userns-remap`, host/VM permissions, and read-only mount settings.
- Reproduce three scenarios in an Alpine + Docker Compose lab: a named volume persisting data across recreate, a non-root user blocked from writing to a root-owned directory, and a `read_only` bind mount rejecting writes.
- Apply properly scoped fixes: align mount target/source, declare stable named volumes, provision application directories with appropriate ownership, grant least-privilege permissions, and restart/recreate when config changes.
- Follow a data-preserving runbook: verify project/context, gather evidence, back up before changing mounts or ownership, test fixes in isolation, verify, and prepare rollback.
- Recognize special considerations for PostgreSQL, Redis, Docker Desktop/WSL 2, and remote Docker daemons without reaching for a blanket `chown` or `down -v`.

This lesson belongs to the **Observability and Diagnostics** chapter in **DEVOPS_DOCKER_COMPOSE**. The module teaches how to use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; stand up reproducible dev or integration-testing stacks; and handle dependencies, secrets, persistent data, and runtime incidents.

With persistent data, a wrong diagnosis can be more dangerous than the original error. If an app says "data missing," **do not immediately run `down -v` to recreate the database**; if it reports "Permission denied," **do not immediately run `chmod -R 777` or run containers `privileged`**. Verify you are looking at the right data source and the right process identity first.

## 1. Start by Classifying the Symptom

Two similar-looking error reports lead down very different diagnostic paths:

```text
"I see no data / directory is empty"
          |
          +-- Does Docker have a mount?
          |        |
          |        +-- No -> data may live in the writable layer
          |        |
          |        +-- Yes -> check Type, Source, Destination, project, context
          |
          +-- Is the app actually writing to the mount target?
          |
          +-- Which named volume is attached? Did the project name change?
          |
          +-- Does the bind source point to the right host directory?
          |
          +-- Is data masked by a mount, unflushed, or in another volume?


"Cannot write / Permission denied / Read-only file system"
          |
          +-- Is the mount read_only=true / RW=false?
          |
          +-- What UID:GID is the process running as?
          |
          +-- Owner, group, mode, ACL, SELinux on target?
          |
          +-- User namespaces, rootless, Docker Desktop, remote host?
          |
          +-- Are disk/inodes/quota full?
          |
          +-- Is the app writing to the mount or to a read-only root filesystem?
```

### 1.1. Initial Error Recognition Table

| Symptom | Do Not Jump to Concluding | Evidence to Gather |
| --- | --- | --- |
| `ls /data` shows an empty directory | "Docker deleted the data." | Are source and target right; what is the volume name; is data in an older volume/project? |
| Files disappear after `up --force-recreate` | "Volumes lost persistence." | Were files inside a mount or the writable layer; was an anonymous volume used? |
| `Permission denied` creating a file | "Just run the container as root." | UID/GID, directory mode/ACLs, security labels, host source ownership. |
| `Read-only file system` | "Wrong owner." | `Mounts[].RW=false`, service-level `read_only: true`, rootfs policy. |
| `No space left on device` | "App lacks permissions." | Host/VM free disk, inodes, volume quota, writable layer/logs. |
| Image had files, yet mounting hides them | "Image build forgot to copy files." | Mount masked existing files at that target; named volume copy-up vs. `nocopy`. |
| Data visible in container yet missing on host | "Docker sync is broken." | Named volume lives in Docker-managed storage, not `./data`; or app writes to another path. |
| PostgreSQL/Redis starts with an empty database | "The database wiped itself." | Image version, `PGDATA`/Redis `dir`, project volume, init/bootstrap semantics. |

**Rule:** Collect **read-only evidence first**, then select a fix. If production data has value, ensure a backup/snapshot strategy is in place before any change that modifies contents or ownership.

### 1.2. Layers That Can Produce the Same Symptom

```text
Compose YAML / profile / -f / project name
                  |
                  v
Docker Engine & container runtime
   |              |               |
   v              v               v
Mount metadata   UID/GID         Read-only / userns / LSM
   |              |               |
   +--------------+---------------+
                  |
                  v
Filesystem (host path / Docker volume / tmpfs)
                  |
                  v
Application: which path does it write? when does it flush/commit?
```

A passing `docker compose config --quiet` proves only that the configuration model resolves and validates statically. It **does not prove** files inside the volume exist, the process has write permission, storage has free space, SELinux permits access, or the database committed data.

## 2. Five Places a File Might Actually Reside

Before hunting for "lost" files, determine the **storage type**.

| Type | Compose Syntax Example | Where Are Files Stored? | Lifecycle / Characteristics |
| --- | --- | --- | --- |
| **Named volume** | `app_data:/data` | Docker-managed volume, typically project-scoped name. | Survives recreate/default `down`; requires matching volume name/daemon. |
| **Anonymous volume** | `- /data` | Docker volume with an auto-generated ID/name. | May survive removal, yet has no stable name for a new `up` to reattach automatically. |
| **Bind mount** | `./host-data:/data` | Directory/file on the **Docker daemon host**. | Depends on host path, permissions, and platform file sharing. |
| **tmpfs** | `type: tmpfs; target: /run/cache` | Memory-backed mount where supported by runtime. | Ephemeral; never for keeping data across stop/recreate. |
| **Writable layer** | No mount at the write path. | Writable filesystem layer of the **current container**. | Lives only with that container; lost when removed/recreated. |

### 2.1. A Named Volume Is Not the `./data` Directory

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - app_data:/data

volumes:
  app_data:
```

`app_data` is a **logical volume name** in Compose. On a standard Docker Engine, the real name might look like `projectname_app_data`, unless controlled via `name` or `external`. It **does not** create a `./app_data` or `./data` directory in your repository.

To store files at a repository host path, use a **bind mount**:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./host-data
        target: /data
        bind:
          create_host_path: false
```

Both configurations can present `/data` to the app **while storing data in completely different places**.

### 2.2. Anonymous Volumes Easily Cause Confusion

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - /data
```

There is no source before `:/data`. Docker creates an **anonymous volume**, and the container can write to it.

When running `docker compose down`, anonymous volumes are **not deleted by default**, yet they are **not automatically reattached** when a fresh `up` creates a new container. Thus the app appears to have "lost data" while old data sits inside an unnamed/generated volume.

**Do not run `docker volume prune` at this point.** First inspect mounts/volumes of the old container if still present, list volumes with `docker volume ls`, and check metadata/backups. For data meant to persist, migrate to a named volume or explicit bind mount with a planned data-migration path.

### 2.3. The Writable Layer Does Not Survive Recreate

If the app writes to `/app/uploads/image.png` while your volume mounts `/data`, files land in the container's writable layer **outside the mount**. `docker compose restart` on the old container keeps those files, whereas `docker compose up --force-recreate` builds a new container with a blank writable layer and the files vanish.

The fix is changing the app write path to live inside the mount **or** mounting the volume at the path the app uses. **Before changing the mount target, back up any data still in the old container's writable layer**, otherwise the new mount masks old files and container removal deletes them.

### 2.4. `tmpfs`, `secrets`, and `configs` Are Not Persistent Data Stores

`tmpfs` is only for transient data like caches or runtime files not needed across container lifecycles. Mounting files via Compose `secrets` or `configs` serves **configuration/secret injection**, not an arbitrary writable application data volume; secret/config files commonly appear read-only with platform-specific permissions and UID/GID constraints.

If an app tries writing "sessions" into `/run/secrets` or "database.sqlite" into a read-only mounted config directory, permission errors are expected behavior; fix the **write path** or storage design rather than granting write access to secrets.

## 3. Mount Masking and Copy-Up: Files Do Not Vanish on Their Own

### 3.1. Bind Mounts Mask Image Contents

Suppose an image contains:

```text
/app/
├── app.py
├── config.yaml
└── static/
    └── index.html
```

And Compose specifies:

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - ./empty-static:/app/static
```

If `./empty-static` on the host is empty, the container sees `/app/static` as **empty**, even though the image shipped `index.html` at that path. Image contents are **masked by the bind mount**. There is no default copying from the image into the bind source.

Visualization:

```text
Image layer:
  /app/static/index.html     <- file exists

Host bind source:
  ./empty-static/            <- empty

Container after mount:
  /app/static/               <- sees empty host directory
  /app/static/index.html     <- hidden beneath the mount path
```

**Remediation:** Use a host source containing the data, or avoid mounting over directories holding required image files; to extract files from the image, start a **separate container without that mount** and copy/inspect in a controlled manner before updating configs. Never delete a volume or host directory just to "reveal" image files.

### 3.2. Empty Named Volumes Have Default Copy-Up

Unlike bind mounts, when Docker mounts an **empty named volume** onto an image directory that already contains files, Docker normally **copies the image directory's contents into the volume** upon initial creation/attachment.

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - type: volume
        source: web_assets
        target: /app/static

volumes:
  web_assets:
```

However:

- A **non-empty volume** masks image files at the target; Docker does not automatically sync newer files from updated images.
- Copy-up occurs only when initializing an empty volume per volume semantics, **not as a migration or versioning mechanism**.
- If the image target itself is empty, the volume stays empty.
- If `volume.nocopy: true` is declared, Docker **does not** copy image contents into the empty volume on mount.

Long-syntax example:

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - type: volume
        source: web_assets
        target: /app/static
        volume:
          nocopy: true

volumes:
  web_assets:
```

Do not set `nocopy` if you expect default image copy-up. At the same time, **never rely on copy-up** to update assets when deploying a newer image over an already populated volume.

### 3.3. Never Fix This by Deleting a Named Volume

If image v2 adds `/app/static/new.html` while volume `web_assets` still holds v1 files, deleting the volume and restarting may make v2 files appear—**at the cost of destroying user data** inside the volume.

The right approach separates **read-only image assets** from **user-generated files**, then:

1. Back up the current volume.
2. Diff the new image against existing data.
3. Migrate/sync data through a controlled script with appropriate write permissions.
4. Avoid mounting a user-data volume over an image's static assets directory when the two lifecycles differ.

Sources: [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) and [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/).

## 4. A Read-Only Runbook Before Modifying Data

### 4.1. Confirm Docker Daemon, Project, and File Set

From the directory containing the Compose project:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

Notes:

- `docker context show` reveals **which Docker daemon** you are controlling.
- `docker compose config` shows the model after merging `-f` files, interpolating variables, and normalizing config.
- `docker compose ps -a` shows running and stopped containers for the current project.
- `docker compose config --volumes` lists logical volume names; it **does not** guarantee volumes contain data or that the app writes to them properly.
- If `-p`, `-f`, `--env-file`, profiles, or `COMPOSE_PROJECT_NAME` are used, pass the **exact same inputs to every diagnostic command**.

Common mistake: a developer runs `docker compose -p app-dev up`, then checks with `docker compose ps` omitting `-p`. Compose is looking at a **different project**; the volume may not be missing at all.

### 4.2. Read Logs First to Identify the Real Error

```bash
docker compose logs --no-color --tail=100 app
docker compose ps -a
```

`app` is an illustrative service name; substitute the actual service in your project.

Look for signals:

- `Permission denied`, `EACCES`, `EPERM`.
- `Read-only file system`, `EROFS`.
- `No space left on device`, `ENOSPC`; quota `EDQUOT`.
- `Cannot create directory`, `open() failed`, `mkdir failed`.
- `Database directory is not empty` or `initdb`/permission failures.
- Application messages revealing the real path it tried to write, e.g., `/srv/app/uploads` while Compose mounted only `/data`.

**Never publish logs containing passwords, connection strings, or PII.** In production, store evidence under organizational access/retention rules and scrub/redact before sharing.

### 4.3. Inspect Actual Mounts on a Container

On Linux/macOS/WSL Bash, when service `app` has **only a single container running**:

```bash
cid="$(docker compose ps -q app)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$cid"
```

Meaning:

- `Type=volume`: Docker-managed named or anonymous volume.
- `Type=bind`: Host source path.
- `Type=tmpfs`: Ephemeral storage.
- `Source`: Real source attached by Docker Engine (host path or storage path); for named volumes, also check `Name` when needed.
- `Destination`: Target inside the container — **the application must write to this path or a subdirectory beneath it**.
- `RW=true/false`: Whether the mount is read-write; **`RW=true` does not prove the process holds Unix/ACL/SELinux permissions**.

The command above suits singletons only, because if `app` has multiple replicas, `docker compose ps -q app` returns **multiple IDs**. Loop over and inspect each container individually rather than passing multiple IDs as one string. On Windows PowerShell:

```powershell
$cid = docker compose ps -q app
docker inspect --format '{{json .Mounts}}' $cid
```

Never modify `Mountpoint` directly underneath the Docker data-root directory. Metadata tells you where data lives; modify data using containers/volume drivers and proper backup procedures.

### 4.4. Verify the Exact Named Volume Name

```bash
docker compose volumes
docker volume ls
```

On a standard Docker Engine, if the project is `myapp` and logical volume is `db_data`, Docker typically creates `myapp_db_data`. However, if YAML specifies:

```yaml
volumes:
  db_data:
    name: shared-database-data
```

the real name is `shared-database-data`, without a project prefix. Or if:

```yaml
volumes:
  db_data:
    external: true
```

Compose looks up an existing volume and **does not** create a missing external volume. External volumes are also **not deleted by Compose on `down -v`** per external semantics.

Use the verified real name:

```bash
docker volume inspect <ACTUAL_VOLUME_NAME>
```

Here `<ACTUAL_VOLUME_NAME>` is a placeholder to replace with the name from `docker compose volumes`—**do not** type literal `< >` characters in the shell. Check `Name`, `Driver`, `Labels`, `Mountpoint`, and mount options if present. `docker volume inspect` **does not** list files stored inside the volume.

### 4.5. Inspect Inside the Container Without Writing Files

If the image includes a shell:

```bash
docker compose exec -T app sh -c 'id; umask; ls -ldn /data; ls -la /data'
```

With Linux images that have `stat`:

```bash
docker compose exec -T app sh -c 'stat -c "%u:%g %a %n" /data'
```

Note:

- UID, primary GID, and supplementary groups of the **exec'd process**.
- Owner UID/GID/mode of the target and **its parent directories**.
- Whether the app actually writes to `/data`, or uses another path from environment variables.
- Whether files appear inside another container sharing the same volume.

**Caution:** `docker compose exec` defaults to the container's configured user, yet the application process may drop privileges after startup. Thus `id` in a debug shell may not match the UID of the actual file-writing process. When in doubt, inspect `/proc/<pid>/status` if permitted or check the process tree/entrypoint.

`distroless` images often lack `sh`, `ls`, and `stat`. Do not modify production images just to inject a shell; rely on `docker inspect`, application diagnostic endpoints, or an **authorized read-only helper container**.

### 4.6. Verify the Exact Path the Application Writes To

Example Compose:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      UPLOAD_DIR: /srv/app/uploads
    volumes:
      - uploads:/data

volumes:
  uploads:
```

If code uses `UPLOAD_DIR=/srv/app/uploads`, files are written **outside the `/data` mount**. This is a path mismatch, not a volume permission error.

Two functionally equivalent fixes with different operational impacts:

1. Change `UPLOAD_DIR=/data`, if the app supports it.
2. Or mount `uploads` at `/srv/app/uploads`.

**Before changing the mount**, inspect and back up any files already written inside the old container; a new mount masks old files and recreation destroys the old writable layer.

## 5. Investigating Write Permissions: Look Beyond `chmod`

When `Mounts[].RW=true` yet the app gets `Permission denied`, multiple filesystem access-control layers may be involved.

### 5.1. UID, GID, and Directory Traversal Permissions

On Linux, file ownership is stored as **numeric UID/GID**, not usernames from the container's `/etc/passwd`. Example:

```text
App process:
  uid=10001 gid=10001

Volume mount /data:
  drwxr-xr-x root root

Permissions on /data:
  owner(root): rwx
  group(root): r-x
  other:       r-x

UID 10001 is not root -> can read/list if permitted,
but cannot create new files directly in /data.
```

Three directory permission bits:

- `r`: list entry names inside the directory, subject to traversal.
- `w`: create/delete/rename entries inside the directory **only together with appropriate `x` permission**.
- `x`: enter/traverse the directory; missing `x` on **any parent directory** causes opening a file underneath to fail.
- **Permissions on an existing file** differ from permissions to create a new file in a directory: opening an existing file to write requires write permission on the file, whereas creating a new file requires write+execute permission on its parent directory.

A file with mode `0666` under a parent directory lacking `x` can still fail to open. Conversely, mode `0777` on a directory is overly broad in almost all environments; never use it as a default fix.

### 5.2. Inspecting User in Compose, Docker Engine, and Process

In Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - app_data:/data

volumes:
  app_data:
```

First:

```bash
docker compose config
docker compose ps -a
```

If the container has a shell:

```bash
docker compose exec -T api sh -c 'id; ls -ldn / /data; umask'
```

To inspect the main Linux process details:

```bash
docker compose exec -T api sh -c 'grep -E "^(Name|Uid|Gid|Groups):" /proc/1/status'
```

**Limitation:** PID 1 may be an init wrapper, supervisor, or parent process running with a different UID than the file-writing worker. Apps can also drop privileges after startup. When uncertain, find the real PID via `docker compose top` or process tooling and check **that specific process's** UID/GID.

On a native Linux host, inspect the host source:

```bash
ls -ldn ./host-data
stat -c '%u:%g %a %n' ./host-data
```

`stat -c` is GNU/Linux syntax; on macOS/BSD use OS-appropriate flags or `ls -ldn`. On Docker Desktop, host uid/gid/mode reported by the host filesystem may not map 1:1 into the Linux VM.

### 5.3. Check Every Parent Directory

Suppose the app wants to create:

```text
/data/uploads/2026/11/photo.jpg
```

Check separately:

- Is `/data` the real mount target?
- Do `uploads` and its subdirectories exist?
- Can the process traverse `/data`, `/data/uploads`, `.../2026`, `.../11`?
- Does it have permission to create an entry in the **parent directory holding the file**?
- Does the target file already exist under a different UID/GID without write permission?

On images with the right utilities:

```bash
docker compose exec -T api sh -c '
  id
  ls -ldn /data /data/uploads /data/uploads/2026 2>&1
'
```

You cannot judge solely from `/data`'s mode if the failure happens inside a subdirectory owned by another UID. Linux provides `namei -l` to display permissions along every path component; do not assume minimal images include it.

### 5.4. ACLs Can Alter Outcomes Even When Mode Bits Look Right

If the host filesystem uses POSIX ACLs, granted ACL entries and ACL masks affect effective user/group permissions. On a Linux host with the tool installed:

```bash
getfacl -p ./host-data
```

Run only if `getfacl` is already present and you are authorized to read metadata. Do not change permissions or strip ACLs merely to diagnose. On NFS/CIFS/SMB, access also depends on server ACLs, mount options, and identity mapping.

### 5.5. SELinux: Denied Despite Valid Unix Permissions

On Linux hosts running SELinux in enforcing mode, bind mounts can fail due to mismatched **security contexts (labels)** even when mode `0775` and UID/GID look right.

Compose short syntax supports:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./host-data:/data:z"
```

- `:z`: relabels bind-source content to be **shared** across multiple containers per SELinux semantics.
- `:Z`: applies a **private** container label where supported, which can block other containers from accessing the same data.
- In long syntax on supporting Compose versions, `bind.selinux: z` or `Z` can be used.

**Warning:** relabeling modifies labels on the **host path**. Never apply `:Z`/`:z` indiscriminately to system directories, home directories, shared production data, or files host processes also need to read. Inspect SELinux audit logs / `ls -Z` and organizational policy before applying. These options have no effect on non-SELinux platforms and depend on the Docker backend.

### 5.6. Rootless Docker and `userns-remap`

A UID appearing as `0` or `10001` inside a container **does not necessarily match** that UID on the Docker host.

- `userns-remap` maps container UID 0 to a high subordinate UID on the host.
- Rootless Docker maps differently: container UID 0 typically corresponds to the host user running the rootless daemon, while non-zero UIDs map into subordinate ID ranges.
- Permissions on bind sources must be evaluated using the **actual mapping**, not by guessing `chown 10001:10001` on the host.
- Docker Desktop/WSL 2 adds another layer of filesystem sharing and NTFS/VM semantics.

Running `chown -R` on a host directory without knowing the UID mapping can **break another application's permissions** or alter millions of files. On systems with user namespaces or remote volume drivers, use the permission provisioning workflow designed for that backend.

Sources: [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/) and [Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping).

### 5.7. Mount `read_only` Differs from Root Filesystem `read_only`

Two configurations look similar yet differ in scope.

**A. Specific mount is read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true

volumes:
  app_data:
```

`/data` cannot be written through this mount, even when the container process runs as root. `docker inspect` typically shows `Mounts[].RW=false`.

**B. Container's root filesystem is read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    read_only: true
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: false

volumes:
  app_data:
```

In B, the container's rootfs/writable layer is read-only, **yet `/data` remains writable** if configured read-write and permissions allow. Therefore always inspect **both** `HostConfig.ReadonlyRootfs` **and** `Mounts[].RW`, never inferring the whole picture from one field.

### 5.8. Distinguish `errno` Before Fixing

| Common Signal | Core Meaning | Priority Investigation Branch |
| --- | --- | --- |
| `EACCES` / `Permission denied` | File/directory access denied due to mode/ACL/LSM. | UID/GID, parent traversal, ACLs, SELinux. |
| `EPERM` / `Operation not permitted` | Operation forbidden by policy/capability/immutable flags/mapping, depending on syscall. | Exact operation, capabilities, security context, filesystem. |
| `EROFS` / `Read-only file system` | Target resides on a read-only filesystem/mount. | `read_only`, `Mounts[].RW`, rootfs, storage backend. |
| `ENOSPC` / `No space left on device` | Out of blocks or inodes, depending on filesystem. | Free disk/inodes, Docker VM/host/volume, logs. |
| `EDQUOT` / `Disk quota exceeded` | User/project/filesystem quota reached. | Storage backend quota, not `chmod`. |
| `ENOENT` / `No such file or directory` | Parent path or expected mount source/target missing. | Paths, file/directory type, path resolution, startup. |

Applications can wrap error messages; extract **path, syscall, errno, and timestamp** if logged. `EROFS` cannot be fixed with `chown`; `ENOSPC` cannot be fixed with `chmod 777`.

## 6. Hands-On Lab: Three Services Separating Persistence and Write Permissions

The lab uses `alpine:3.20` and two **learning-only** named volumes. There are no databases, credentials, network ports, or sensitive host mounts. Three services:

1. `named_probe`: writes a file inside a named volume and a temporary file outside any mount, then recreates the container to test persistence.
2. `uid_probe`: runs as UID `10001` with a named volume whose root directory is owned by root; tests writing and prepares a subdirectory with proper ownership.
3. `readonly_probe`: bind-mounts a host directory with `read_only: true`, demonstrating a write failure distinct from Unix permissions.

### 6.1. Prerequisites and Structure

- Docker Engine/Desktop running Linux containers, working Compose plugin.
- Ability to pull `alpine:3.20`.
- Run in an isolated directory on a **lab** Docker context, not a host holding real data.
- Never run `docker volume prune`, `system prune`, or alter ownership of the Docker data-root directory.

```text
storage-diagnostics-lab/
├── compose.yaml
└── host-data/
    └── reference.txt
```

Create the directory and a non-sensitive sample file in Bash:

```bash
mkdir -p host-data
printf '%s\n' 'read-only sample' > host-data/reference.txt
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force host-data | Out-Null
Set-Content -Path host-data/reference.txt -Value 'read-only sample'
```

### 6.2. Lab `compose.yaml`

```yaml
name: storage-diagnostics-lab

services:
  named_probe:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - evidence_data:/data

  uid_probe:
    image: alpine:3.20
    user: "10001:10001"
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - restricted_data:/work

  readonly_probe:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/input
        read_only: true
        bind:
          create_host_path: false

volumes:
  evidence_data:
  restricted_data:
```

**Why is it designed this way?**

- `named_probe` and `uid_probe` use **two separate named volumes** so they do not interfere.
- `uid_probe` runs non-root (`10001:10001`), common in modern application images.
- `readonly_probe` cannot write to its bind mount even as root because the mount is **read-only**.
- `create_host_path: false` makes Compose fail fast if `./host-data` is missing rather than silently creating a stray directory.
- `sleep 3600` merely keeps the process alive for `exec` exercises. After an hour the containers exit; run `docker compose up -d` to resume the lab session.
- Avoids `container_name` or host paths like `/var/lib/docker`; the lab touches no other projects' data.

**UID Caveat:** Newly created Docker-managed volumes in standard Linux labs have a root directory not directly writable by UID `10001`. On customized volume backends/drivers or images with copy-up, permissions may differ; **always read `id`/`ls -ldn` before concluding**, rather than assuming identical permissions on every platform.

### 6.3. Step 1 — Validate Model and Start Lab

From `storage-diagnostics-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes

docker compose up -d
docker compose ps
```

Expect three services `named_probe`, `uid_probe`, and `readonly_probe`, plus two named volumes `evidence_data` and `restricted_data`.

If startup fails, inspect `docker compose logs --tail=60 <service>` and `docker compose ps -a`. Never run `down -v` to "reset" before understanding the mount error.

### 6.4. Step 2 — Inspect Mount Metadata Before Any Write Tests

For singleton `named_probe`:

```bash
named_id="$(docker compose ps -q named_probe)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$named_id"
```

Expect a `volume` at `Destination=/data` with `RW=true`.

For `readonly_probe`:

```bash
readonly_id="$(docker compose ps -q readonly_probe)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$readonly_id"
```

Expect `Type=bind`, `Destination=/mnt/input`, and `RW=false`. `Source` points to the resolved `host-data` directory on the Docker host/backend, not a named volume.

### 6.5. Step 3 — One Persistent File and One Ephemeral File

In this disposable lab only:

```bash
docker compose exec -T named_probe sh -c '
  printf "data-in-volume\n" > /data/persist.txt
  printf "data-in-container-layer\n" > /tmp/ephemeral.txt
  ls -l /data/persist.txt /tmp/ephemeral.txt
'
```

Expect both files to exist **in the current container**. Their storage locations differ:

- `/data/persist.txt` resides in named volume `evidence_data`.
- `/tmp/ephemeral.txt` resides in `named_probe`'s writable layer (there is no mount on `/tmp` in the lab).

Now recreate **only** `named_probe`:

```bash
docker compose up -d --force-recreate named_probe
```

Check again:

```bash
docker compose exec -T named_probe sh -c '
  if test -f /data/persist.txt; then
    echo "VOLUME_PERSISTED"
  else
    echo "VOLUME_MISSING"
  fi

  if test -e /tmp/ephemeral.txt; then
    echo "EPHEMERAL_STILL_PRESENT"
  else
    echo "EPHEMERAL_GONE"
  fi
'
```

Expected:

```text
VOLUME_PERSISTED
EPHEMERAL_GONE
```

This illustrates: **not all data "inside the container" lives in a volume**. `restart` on an existing container and `recreate` have different writable-layer semantics. Never run `--force-recreate` on real data projects until you verify no needed data sits outside mounts.

### 6.6. Step 4 — Reproduce the UID/GID Error

In a standard Linux lab, try:

```bash
docker compose exec -T uid_probe sh -c '
  id
  ls -ldn /work
  printf "hello\n" > /work/blocked.txt
'
```

Expect UID `10001` and a write failure in `/work` because the named volume's root directory is not owned by this UID and lacks group/other write bits.

**If the write succeeds**, your backend has non-default permissions; inspect owner/mode rather than falsely claiming the test must fail. The learning goal is using `id` + `ls -ldn` + mount metadata to **explain observed reality**.

### 6.7. Step 5 — Provision a Subdirectory with Least-Privilege Permissions

On this **fresh lab volume only**, run a one-time setup as root **inside the lab container**:

```bash
docker compose exec -T -u 0:0 uid_probe sh -c '
  mkdir -p /work/app
  chown 10001:10001 /work/app
  chmod 0750 /work/app
  ls -ldn /work/app
'
```

Then run again as application user `10001`:

```bash
docker compose exec -T uid_probe sh -c '
  id
  printf "write-ok\n" > /work/app/ok.txt
  cat /work/app/ok.txt
'
```

Expected:

```text
write-ok
```

Why provision a **subdirectory `/work/app`** instead of `chmod 777 /work`?

- Grants write access only at **the exact path the app needs**.
- Avoids opening permissions to every user and container.
- Avoids recursively altering ownership across existing files.
- Easy to audit and roll back within a well-scoped lab/volume.

**Do not blindly copy `chown 10001:10001` to production** without verifying UID/GID, image behavior, backups, volume drivers, namespace mappings, and other processes sharing that volume. On rootless, userns, or remote volume drivers, even commands run as container root may lack rights or behave differently.

### 6.8. Step 6 — Reproduce a Read-Only Mount

Read first:

```bash
docker compose exec -T readonly_probe sh -c '
  id
  ls -ldn /mnt/input
  cat /mnt/input/reference.txt
'
```

Expect `read-only sample`.

Next attempt writing **a new file in the lab only**:

```bash
docker compose exec -T readonly_probe sh -c '
  printf "should-fail\n" > /mnt/input/blocked.txt
'
```

Expect a **non-zero exit code**, with a message like `Read-only file system`. This is enforced by `read_only: true` on the mount; `chown` or `chmod` cannot make a read-only mount writable.

**The proper fix** when an app genuinely needs to write is configuring a **separate writable target** or updating the mount policy after review. In the lab, you could change `read_only: true` to `false` and run `docker compose up -d --force-recreate readonly_probe`, but only when the host source is right and policy allows writing to the host.

### 6.9. Step 7 — Inspect Actual Named Volumes

```bash
docker compose volumes
docker volume ls
```

Note the real names `storage-diagnostics-lab_evidence_data` and `storage-diagnostics-lab_restricted_data` under default naming; if environments or overrides specify `name`/`external`, take the **actual name** from output instead of hardcoding.

To inspect volume metadata:

```bash
docker volume inspect storage-diagnostics-lab_evidence_data
```

**That last command works only with the default Compose project name and uncustomized volume names.** If different, substitute the real name. `persist.txt` must be verified inside `named_probe` at `/data`; `docker volume inspect` does not list file contents.

### 6.10. Step 8 — Controlled Lab Cleanup

Keep lab data for later review:

```bash
docker compose down
```

`down` preserves named volumes by default; a later `up` can still read `/data/persist.txt` as long as project, context, and volume names stay unchanged.

**Only when you intentionally want to delete data for this disposable lab**, after confirming you do not share a Docker context/project with important data:

```bash
# WARNING: deletes the lab project's named volumes.
docker compose down -v
```

This is a **data-deletion step**, not a diagnostic step. Never run `down -v`, `docker volume prune`, or `docker system prune --volumes` on a Docker daemon holding valuable data without verified scope and backups.

## 7. "Empty" Bind Mounts: Checking Source Path, Type, and Real Host

### 7.1. Two Similar Syntaxes with Different Semantics

```yaml
services:
  # Named volume — Docker-managed:
  app_named:
    image: alpine:3.20
    volumes:
      - app_data:/data

  # Bind mount — relative path on host:
  app_bind:
    image: alpine:3.20
    volumes:
      - ./app-data:/data

volumes:
  app_data:
```

In this example:

- `app_data:/data` is a named volume.
- `./app-data:/data` is a bind mount.
- Prepending `./` to the source name changes **the mount type**, not the name of a volume.

With a local Compose runtime, relative host paths resolve according to Compose file/project directory rules and the active `-f` set. With multiple override files, inspect the resolved model rather than guessing from the terminal's current directory.

### 7.2. Do Not Let Compose Create a Wrong-Typed Source Path

Short syntax retains legacy compatibility behavior: when a bind source host path does not exist, Docker Compose can auto-create a **directory**. Example:

```yaml
volumes:
  - ./config/app.conf:/etc/app/app.conf
```

If `./config/app.conf` does not exist yet, a **directory named `app.conf`** can be created on the host, making the file-to-file mount fail with `not a directory` or causing the app to read the wrong path.

Use long syntax to fail fast:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/app/app.conf
        read_only: true
        bind:
          create_host_path: false
```

**Requirement:** The host source must match the target type (file for file, directory for directory) and exist prior to `up`. Setting `create_host_path: false` does not fix ownership or supply file contents; it simply prevents unintended directory creation.

### 7.3. Remote Docker Daemons and Docker Desktop/WSL

- **Remote Docker Engine**: bind sources reside on the **daemon machine's filesystem**, not automatically copied from the CLI laptop.
- **Docker Desktop**: Engine runs inside a Linux VM/backend, with Desktop managing host path sharing; host permissions and sync can differ from native Linux.
- **WSL 2**: paths inside a Linux distro vs. `/mnt/c/...` have different permission semantics and performance; verify your backend and where Compose runs.
- **Rootless/`userns-remap`**: UID/GID maps between container and host, so do not assume laptop UIDs match daemon host UIDs.
- **Network filesystems (NFS/SMB/CIFS)**: subject to server-side ACLs, mount options, UID mapping, and remote permissions; changing modes inside the container may have no effect.

When bind-mounting code during development, editors that save via **atomic rename** can leave a container holding a single-file bind mount pointing at the stale inode. That is not a lost volume; inspect source/target and mount lifecycle, then recreate the service cleanly if needed.

## 8. When PostgreSQL or Redis Data Appears to "Vanish"

For real databases, do not stop at `ls` showing an empty folder. Check **the application's data directory**, image version, persistence settings, schema state, and live Docker volume.

### 8.1. PostgreSQL: Match `PGDATA` and Image Major Version

Example with PostgreSQL Official Image **tag 16**:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

This is a **configuration sample**; provision a real secret file per environment policy before running. On PostgreSQL tag 16, `/var/lib/postgresql/data` is the standard default data path. **Never assume every PostgreSQL major image version shares the same `PGDATA` layout**; check the documentation for the tag you run before changing mounts.

When a project starts up with an empty database, investigate in order:

1. Confirm Docker context, project name, and top-level `volumes.pg_data` match the previous run.
2. Confirm `Destination` in `docker inspect .Mounts` matches the **actual** `PGDATA` directory.
3. Inspect `docker compose logs --tail=100 db`: did it log initializing a fresh cluster (`initdb`) or opening an existing cluster?
4. Connect with an authenticated SQL client to check **the exact database and schema**, not just the filesystem. The app might be querying another DB name on the same cluster.
5. Check whether major image version, `PGDATA`, `user`, volume driver, or mount target changed.
6. If startup appears to have initialized a new cluster on a different volume, **never overwrite or delete the old cluster**; locate the old volume and plan a consistent backup/restore/upgrade.

**Key point:** Scripts in `/docker-entrypoint-initdb.d` of the official PostgreSQL image run only when the data directory is **uninitialized**. Editing `init.sql` and running `docker compose restart db` is not a migration. Conversely, seeing the entrypoint execute init scripts again is a strong hint that it is **mounting a brand-new or empty data directory**.

### 8.2. PostgreSQL: Permission Denied Can Stem from Ownership and Data Directories

If PostgreSQL logs errors creating/reading `PG_VERSION`, writing WAL, or opening the data directory:

- Check `HostConfig.User`/entrypoint: official images often start as root and drop privileges to `postgres`; do not assume PID 1's UID stays identical throughout runtime.
- Check permissions on `PGDATA` itself, parent directories, and mount metadata.
- If bind-mounting a host directory owned by root or another user, align owner/mode with the PostgreSQL process UID/GID **and active user namespace**.
- If mounted `read_only: true`, PostgreSQL cannot write WAL or data; fix the mount to be writable as designed.
- If Docker Desktop, remote drivers, or SELinux enforce policies, never run `chown -R` without a backup and confirmed mapping.

**Never alter a live database directory with `chmod -R 777`, `rm -rf`, `chown -R`, or raw file copies across hosts while PostgreSQL is running.** Databases require consistent backup/snapshot/restore procedures, and filesystem permissions are part of data integrity.

### 8.3. Redis: Mounting `dir` Alone Does Not Guarantee Persistence

Example:

```yaml
services:
  cache:
    image: redis:7-alpine
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --dir
      - /data
    volumes:
      - redis_data:/data

volumes:
  redis_data:
```

Here Redis AOF is enabled and persistence writes into `/data` as specified. Yet if Redis runs:

```text
redis-server --save "" --appendonly no
```

then **both RDB snapshots and AOF persistence are disabled**; Redis accepts `SET` and answers `GET` from RAM, with zero guarantee keys survive restart or recreate even with `/data` mounted right.

Investigate:

```bash
docker compose exec -T cache redis-cli PING
docker compose exec -T cache redis-cli CONFIG GET dir
docker compose exec -T cache redis-cli CONFIG GET appendonly
docker compose exec -T cache redis-cli CONFIG GET save
docker compose logs --tail=100 cache
```

`CONFIG GET` may be restricted by Redis ACLs in real environments. A successful `PING` **does not prove persistence**. Inspect RDB/AOF write errors, persistence configuration, and verify across restart/recreate on test data.

**Never change `appendonly`, `save`, or `dir` on production Redis without evaluating file format, recovery, disk, backups, and consistency.**

### 8.4. Note on Two Containers Sharing One Volume

Docker lets you mount one volume into multiple containers, yet that **does not** mean independent database processes can safely write to the same data directory.

- Multiple apps reading shared static assets can validly share a volume.
- Two independent PostgreSQL instances writing one data directory is a **dangerous** design.
- Concurrent writers creating identically named files can race or lose updates without locking/coordination.
- If a service uses `--scale`, every replica can receive the same named volume; verify your data model before scaling.

"Sometimes present, sometimes missing" data is occasionally an application **race/replication/consistency** bug rather than a disappearing Docker mount.

## 9. Checking Disk, Inodes, Quotas, and Filesystem State

Not every file-creation failure is `EACCES`. A container with full write permissions still fails when storage runs out.

### 9.1. `ENOSPC` Differs from `EACCES`

| Error | Common Cause | What to Check |
| --- | --- | --- |
| `EACCES` | User/group/ACL/SELinux denied access. | UID/GID, mode/ACL/labels. |
| `EROFS` | Mount or filesystem is read-only. | Mount `RW`, rootfs policy, remount-RO due to I/O errors. |
| `ENOSPC` | Out of free blocks or inodes. | `df -h`, `df -i` on target filesystem; Docker VM/host disk. |
| `EDQUOT` | Filesystem/user/project quota exceeded. | Storage driver/quota/user, not `chmod`. |
| `EIO` | Storage I/O error. | Host/daemon/volume driver/kernel logs and backups. |

On a Linux container with the required utilities:

```bash
docker compose exec -T app sh -c '
  df -h /data
  df -i /data
'
```

Minimal images may omit `df` or full inode reporting. For bind mounts, the filesystem might be host NFS/CIFS/SMB. On Docker Desktop, the Docker VM disk image can fill up even while the host OS reports free space on another drive.

### 9.2. Do Not Use `docker system df` as a Single-Volume Capacity Report

```bash
docker system df
docker system df -v
docker compose volumes
```

- `docker system df -v` reports Docker-managed assets across the **entire daemon**, not isolated project data.
- Image layers can be shared across containers and projects.
- Bind mounts live at host source paths and are not counted as Docker-managed named volumes.
- Database WAL, AOF, logs, bind mount files, and tmpfs have separate lifecycles and quotas.

`docker volume inspect` reports metadata such as volume name, driver, labels, and mountpoint; it does not count files or logical size. Measure usage with filesystem/driver-appropriate tools with proper authorization, avoiding heavy I/O scans on production.

### 9.3. Read-Only Remount After Filesystem Errors

Some filesystems automatically remount **read-only** upon I/O errors or host policies. Previously valid file permissions will no longer allow writes. Where authorized, inspect host/kernel logs and mount state per operational procedures.

**Never force a writable remount or keep writing to failing storage** without assessing data-loss risk. Prioritize backups, isolate the fault, and coordinate with host/storage administrators.

## 10. Safe Remediation Runbook for Environments Holding Data

The goal is not merely making `touch` succeed, but **restoring the application to use the right data with the right permissions and zero data loss**.

### Phase A — Preserve State and Collect Evidence

1. Record Docker context, project, Compose files/profiles, and failure timestamp.
2. Identify service, container ID, image digest/tag, UID/GID, and mount metadata.
3. Capture `docker compose ps -a`, redacted `logs --tail`, and relevant `config` (mind sensitive env vars).
4. List logical/physical volumes and inspect `docker volume inspect`.
5. Inspect app write paths, DB name, Redis `dir`, and target contents strictly **read-only**.
6. Determine where real data currently lives: old volume, bind source, or writable layer.

**Never delete or recreate the old container until you have decided whether writable-layer data needs recovery.** Never switch Docker contexts mid-investigation and assume you are looking at the same store.

### Phase B — Protect Data Before Making Changes

Before changing mount targets, ownership, data directories, or image versions:

- Identify data type and consistency requirements.
- For PostgreSQL, prefer valid logical/physical backups (`pg_dump`/`pg_basebackup` or DB-coordinated snapshots); never `tar` an **active** database data directory and assume it is a consistent backup.
- For Redis, evaluate RDB/AOF, snapshot commands, and policy backups; never hot-copy an AOF folder without consistency guarantees.
- For uploads/assets, copy preserving ACLs, ownership, and metadata as needed; consider pausing writers during copy.
- Test restoration in an isolated environment before touching production.
- If multiple services share a volume, coordinate with owners to avoid cross-impact.

A copy command that can help **before an old container is removed** (illustrative):

```bash
docker cp <CONTAINER_ID>:/app/uploads ./recovery/uploads
```

**Caution:** This works only if data truly sits at that container path, `./recovery` has space and permissions, and it does not guarantee consistency for an active database. `<CONTAINER_ID>` is a placeholder—omit `< >`; never extract sensitive data into an unprotected folder.

### Phase C — Pick the Minimal Fix

| Verified Root Cause | Recommended Fix | Never Do |
| --- | --- | --- |
| App writes to wrong path | Align app config or mount target. | Swap mounts before backing up old writable layer. |
| Wrong Compose project/volume | Switch back to right context/project/volume, or perform controlled migration. | Delete an "empty" volume thinking the old one vanished. |
| Bind source wrong/missing | Create the right source file/dir; use long syntax `create_host_path: false`. | Let short syntax auto-create a wrong-typed directory. |
| App UID does not own write path | Provision app subdirectory with least-privilege owner/mode matching mapping. | `chmod -R 777` or `chown -R` whole volume without backup. |
| Read-only mount yet app needs writes | Update mount policy and recreate after review, or provide separate writable data path. | Grant `privileged: true` to "bypass permissions." |
| SELinux denial | Inspect audit/labels; apply scoped relabel/policy after review. | Uncontrolled `:Z` on host system/shared data. |
| Rootless/userns mapping | Provision backend permissions based on real UID mapping and volume driver. | Guess host UID from container UID. |
| Disk/inode/quota full | Check usage and ownership; expand or run approved cleanup. | Reckless `docker system prune --volumes`. |
| DB initialized on new volume | Locate old cluster; follow DB backup/restore/upgrade. | Overwrite live DB files or reset volumes. |
| Redis persistence disabled | Configure persistence + backups per Redis design. | Claim Docker volumes lost data solely from `GET` after restart. |

### Phase D — Verify and Plan Rollback

After fixing:

1. `docker compose config --quiet` with the exact `-f`/`-p`/context.
2. `docker compose up -d` to apply config; mount changes require container recreation.
3. Inspect `docker inspect .Mounts` and `ReadonlyRootfs` on the **new** container.
4. Verify live process user and parent directory ownership/ACL/SELinux.
5. Run a **non-destructive** write test in an authorized path; avoid overwriting real files.
6. Verify app-level read-back, DB queries, or Redis persistence as designed.
7. Monitor logs, healthchecks, and restart loops.
8. Reconcile data counts/integrity against backups/expectations.
9. Document the config change, approver, rollback steps, and closure criteria.

If verification fails, roll back **configuration and permissions in a controlled way** using your backup/copy; never recreate a volume holding valuable data.

## 11. Operational Mistakes That Erase Forensic Traces

### 11.1. `down -v` Is Not a "Refresh Container" Command

Per Docker Docs, `docker compose down` stops and removes project containers and networks by default while **keeping named volumes**. `docker compose down -v` **deletes Compose-declared named volumes and anonymous volumes attached to containers**. External volumes are not managed by Compose and are skipped per external semantics.

With persistent data:

- `restart`: restarts the old process/container without changing volume mappings.
- `up --force-recreate`: builds a fresh container from config and keeps named volumes unless mappings changed/deleted, yet **the old writable layer is lost when the old container is removed**.
- `down` then `up`: named volumes remain if name, project, and context stay the same; old anonymous volumes do not automatically reattach like named volumes.
- `down -v`: **destructive data deletion**, not harmless debugging.

### 11.2. `docker volume prune` Does Not Know Which Data Matters

`docker volume prune` removes volumes unused by containers according to policy/version/options. It **has no idea** that an unattached database volume is being held for tomorrow's restore. Flags like `--all` expand which volumes get removed.

Running prune while investigating an "empty volume" can wipe out the exact old source you were trying to locate. Clean up only after verifying **ownership, backups, and retention policies**; never use prune to paper over config errors.

### 11.3. `docker compose run` and One-Off Containers

`docker compose run --rm app` creates a **one-off container**; it inherits the service's volume configuration yet has an independent lifecycle. If the app writes into the one-off container's writable layer and `--rm` removes it, the file vanishes. If it writes into a mounted named volume, data follows the volume's lifecycle.

During investigation, determine whether a file was created by an `up` service container, a `run` container, or another container on the Docker daemon—never search by service name alone.

### 11.4. Never Use `privileged` or Root as a First Resort

If an app merely needs to write to `/data/uploads`, running `privileged: true` or `user: "0:0"` permanently widens privileges and masks the real cause: wrong mount target, SELinux denial, rootless mapping, or read-only storage.

Use an unprivileged user and properly owned/modeled directories. For database images whose entrypoints manage permissions, study the official mechanism of **the image you run**; overriding `user` can prevent startup scripts from adjusting permissions or break initialization.

## 12. Comprehensive Diagnostic Matrix

| Symptom | Common Cause | Priority Evidence | Resolution Direction |
| --- | --- | --- | --- |
| File in `/tmp` vanishes after recreate | File was in writable layer, unmounted. | `inspect .Mounts` lacks `/tmp`. | Mount a named volume or bind at the right path if persistence is needed. |
| `/data` empty despite files in image | Bind mount masked image contents. | `Mounts[].Type=bind`, empty host source. | Fix source; avoid masking needed image assets. |
| New volume lacks files from image | `volume.nocopy: true` or image path was empty. | Resolved config and image contents. | Use copy-up/migration properly; do not wipe data. |
| New image has assets yet volume keeps old files | Non-empty volume masks new image files. | Volume holds old data at matching target. | Migrate/update with backup; separate user data from image assets. |
| Data "lost" after changing `-p` | Compose created a different project-scoped volume. | `docker compose volumes`, context/project name. | Return to original project or migrate data cleanly. |
| Data "lost" after switching Docker context | CLI is querying another daemon. | `docker context show`, `docker volume ls`. | Switch back to the right daemon; avoid creating/deleting wrong data. |
| Data gone after `down`/`up` with `- /data` | Old anonymous volume did not reattach. | Old `Mounts[].Name`, volume list. | Locate old volume; convert to named volume first. |
| Host `./data` empty while app has data | App uses named volume or another path. | `Mounts` Type/Source/Destination. | Choose intended mount type; check app write path. |
| App reports `Permission denied`, `RW=true` | UID/GID/ACL/SELinux/parent permissions deny write. | `id`, `ls -ldn`, ACLs/labels. | Set least-privilege permissions per real user mapping. |
| App reports `Read-only file system` | Mount/rootfs is read-only or filesystem remounted RO. | `Mounts[].RW`, `ReadonlyRootfs`, host logs. | Use a writable target or fix underlying storage fault. |
| App running as root still hits `EACCES` on bind | Rootless/userns, ACL/SELinux/remote storage policy. | Docker security info, host mapping, audit logs. | Fix backend mapping/host policy; never `privileged`. |
| App writes wrong type due to missing config file | Short syntax created a **directory** named `.conf`. | `ls -ld` host source, `docker inspect` mount error. | Create real file; use `create_host_path: false`. |
| App reports `ENOSPC` | Out of disk/inodes on filesystem, VM disk, or quota. | `df -h`, `df -i`, storage metrics. | Clean up/expand per policy; never `chmod`. |
| PostgreSQL starts with fresh cluster | Wrong `PGDATA`/mount/project or fresh volume. | DB logs (`initdb`), mount target, real `PGDATA`. | Locate old volume; backup/restore/upgrade. |
| PostgreSQL `Permission denied` creating WAL | `PGDATA` owner/perms/read-only/SELinux. | Logs, `postgres` UID, mount target, ACLs. | Follow image & DB backup workflow; avoid blind `chown -R`. |
| Redis `SET` succeeds yet keys vanish on restart | RDB/AOF disabled or not persisted cleanly. | `CONFIG GET save/appendonly/dir`, logs. | Design persistence; verify across restarts. |
| Two replicas writing same directory corrupt data | No concurrency control; stateful scaling flaw. | Shared mount source, app/DB logs. | Isolate writes or use DB-appropriate replication/locking. |
| Works on Docker Desktop, `EACCES` in Linux CI | Different host/VM filesharing, UID/GID, SELinux/mounts. | Compare backends, process UID, host dir perms. | Provision portable permissions; never hardcode host UIDs. |
| `config --quiet` succeeds yet app still fails | Static model check cannot prove runtime/permissions. | `docker inspect`, `exec`, logs, app checks. | Continue runtime investigation; do not stop at syntax. |
| `docker system df` large yet unseen in project | Daemon-wide images/volumes/build cache/logs. | `docker system df -v`, ownership/labels. | Isolate project resources; avoid blanket pruning. |

## 13. Real-World Cases: Evidence-Based Reasoning

### 13.1. Case A — Uploaded Images Vanish After Deploy

**Context:** Service `api` saves uploads to `/srv/app/uploads`. Compose declares `uploads:/data`. After building a new image and running `up -d`, files are gone.

**Right hypothesis:** Files were likely written into the writable layer at `/srv/app/uploads`, outside the `/data` mount. Recreating the container deleted the old layer.

**How to investigate:** Check app config/write path, `docker inspect .Mounts` of the live container, and whether the old container is still around for recovery.

**Fix:** Back up uploads from the old container if still present, then align the write path or mount target. Test a dummy upload, recreate, and re-verify. Do not delete the `uploads` volume, as it was not the cause.

### 13.2. Case B — PostgreSQL "Empty" After Switching Branches

**Context:** A developer ran `docker compose -p app-v1 up`, switched branches and ran `docker compose -p app-v2 up`, and sees only a blank database.

**Hypothesis:** Different project names produce distinct named volumes, e.g., `app-v1_pg_data` and `app-v2_pg_data`. The old volume **may still exist**.

**How to investigate:** `docker context show`, `docker compose -p app-v1 volumes`, `docker compose -p app-v2 volumes`, and `docker volume ls`; check new DB logs for `initdb`.

**Fix:** Select the right project or plan a database migration/restore. Do not point both projects at the same cluster concurrently or mix incompatible versions/schemas.

### 13.3. Case C — Non-Root App Cannot Write to a Named Volume

**Context:** A service uses `user: "10001:10001"`, mounts `cache_data:/var/cache/app`, and logs `EACCES` creating files.

**Hypothesis:** The volume's root directory is owned by root without write permissions for UID 10001. `RW=true` means the mount allows writes at the mount layer, not that the Linux process has directory permissions.

**How to investigate:** Process `id`, `ls -ldn` on mount and parent dirs, inspect mounts. Check rootless/SELinux if mode looks fine yet writes still fail.

**Fix:** Provision `/var/cache/app/runtime` inside the volume with matching owner and mode, configure the app to write there, and retest as non-root. Never switch to `privileged`.

### 13.4. Case D — Nginx Sees an Empty Static Directory

**Context:** The image shipped `/usr/share/nginx/html/index.html`; Compose bind-mounted `./site:/usr/share/nginx/html` where `./site` is empty.

**Hypothesis:** The bind mount masked the image's static files.

**How to investigate:** Check `Mounts[].Type=bind`/`Source` and host directory; if needed, inspect the image in a temporary container **without the bind** in a test environment.

**Fix:** Populate `./site` with the static assets, or remove the bind mount to serve the image's built-in assets. Never delete the host folder thinking Docker "cached wrong" before checking data origins.

### 13.5. Case E — Redis Has a Volume Yet Drops Keys

**Context:** Redis mounts named volume `redis_data:/data`, yet its command passes `--save "" --appendonly no`. After recreate, keys are gone.

**Hypothesis:** Redis held data only in RAM; the volume exists, yet Redis was configured not to write RDB or AOF files.

**How to investigate:** Check `CONFIG GET save`, `appendonly`, `dir`, logs, and target mount.

**Fix:** Choose persistence aligned with RPO/RTO, test backup/restore and load, and never assume `volumes` forces every app to write to disk.

## 14. Self-Assessment Exercises

### Question 1 — Why Are Files Missing from the Host Directory?

Compose has:

```yaml
volumes:
  - uploads:/data

volumes:
  uploads:
```

You check `./uploads` on the host and find it empty.

**Answer:** `uploads` is a logical **named volume**, not a `./uploads` host bind mount. Check `docker compose volumes` and `docker inspect .Mounts` to see where the volume resides. For a host directory, intentionally configure a `./uploads` bind mount.

### Question 2 — Recreate Container and Lose File

The app writes `/app/cache/state.json`. Compose mounts only `app_data:/data`. After `up --force-recreate`, the file vanishes.

**Answer:** The file lived outside `/data`, likely in the old container's writable layer. Recreation replaced the layer. Back up from the old container if still present, then align the app write path or mount target; do not delete `app_data`.

### Question 3 — Are Empty Named Volumes Always Empty?

An image contains `/app/static/index.html`. You mount a brand-new named volume at `/app/static`.

**Answer:** By default, Docker **copies existing image contents into an empty named volume** on mount. Bind mounts have no such copy-up. If `volume.nocopy: true` is set, or the image target is empty, the volume stays empty. A non-empty volume masks image contents.

### Question 4 — Why Doesn't a New Image Update Files in a Volume?

Image v2 adds `new.html` under `/app/static`, yet the mounted named volume still holds v1's files.

**Answer:** Docker does not sync updated images into a **non-empty volume**. The mount masks new image files; run a backed-up migration/sync and separate image assets from user data rather than deleting the volume recklessly.

### Question 5 — `RW=true` Yet Non-Root Write Fails

`docker inspect` reports `RW=true` on `/data`; the app runs as `uid=10001`, and the target has `drwxr-xr-x root root`.

**Answer:** `RW=true` grants read-write access at the mount level only. UID 10001 lacks owner/group write permissions on the directory and cannot create files. Provision proper owner/mode on the app's directory, checking user namespaces if applicable. Never default to `chmod 777`.

### Question 6 — Root Still Hits `Read-only file system`

A service runs as `user: "0:0"` with `read_only: true` on its data mount. The app cannot write.

**Answer:** A read-only mount raises `EROFS` regardless of Linux ownership. Update the mount config or provide a separate writable target per policy and recreate; `chown` cannot solve it.

### Question 7 — Which `down` Command Can Wipe the Database?

You want to stop a PostgreSQL stack and restart it later while keeping the named volume.

**Answer:** Default `docker compose down` preserves named volumes; `docker compose down -v` **deletes** project named volumes and attached anonymous volumes. Keep the same context/project/volume and never pass `-v` when preserving data.

### Question 8 — Database Empty After Changing Project Name

Previously you ran `-p shop-dev`, now you ran `-p shop-test`; PostgreSQL creates a brand-new database.

**Answer:** Project-scoped volumes get different names, e.g., `shop-dev_pg_data` and `shop-test_pg_data`. The old database likely still exists. Inspect `docker volume ls`/`docker compose volumes` for the right project and context; do not run `prune`.

### Question 9 — `.conf` File Became a Directory

You mount `./config/app.conf:/etc/app/app.conf` with short syntax while host source `app.conf` did not yet exist.

**Answer:** Short syntax can auto-create a **directory** named `app.conf`, causing file-to-file mount errors or app read failures. Create the real file first and use long syntax `bind.create_host_path: false` to fail fast.

### Question 10 — Choosing What Error to Investigate

Logs show `No space left on device` even though UID/GID and mode bits are all right.

**Answer:** Prioritize checking disk blocks, inodes, quotas, and Docker VM/host filesystems at the mount target; never `chmod`. Clean up only data with verified ownership and backups.

### Question 11 — Redis Has a Volume Yet Loses Data

Redis runs `--save "" --appendonly no` with `redis_data:/data`; after recreate, keys are gone.

**Answer:** Redis has neither RDB nor AOF persistence enabled, keeping keys in RAM only. A correct volume mount is not enough: the app itself must write persistent data to the mount.

### Question 12 — SELinux and User Namespaces

On an SELinux-enforcing Linux host, an app has matching UID/GID and modes yet receives `EACCES`. Another system running rootless Docker hits a similar error.

**Answer:** Investigate **security labels** and `userns/rootless UID mapping` before changing ownership. Under SELinux, check audit logs/labels and scoped `:z`/`:Z` policy; under userns, container UIDs need not match host UIDs. Never apply a blanket `chown -R` across hosts.

### Question 13 — Picking the Right Fix for API Uploads

API needs to write `/srv/app/uploads`, while the image holds static files in `/srv/app/static`. A developer proposes mounting an empty bind directory over `/srv/app` to "let the app write."

**Answer:** Mounting over `/srv/app` masks the image's code and static files, likely breaking startup. Mount only the writable directory `/srv/app/uploads` with proper permissions; avoid masking the whole codebase needlessly.

### Question 14 — Verifying After a Fix

After changing `read_only: true` to `false` in Compose YAML, you run `docker compose restart api` and see the mount is still `RW=false`.

**Answer:** `restart` restarts the existing container without applying updated mount definitions. Run `docker compose up -d` so Compose recreates on config change (or deliberately recreate in an appropriate environment), then verify `docker inspect .Mounts` on the new container.

### Question 15 — One Named Volume Shared by Multiple Database Replicas

You scale `db` to three containers, all mounting `pg_data:/var/lib/postgresql/data` to "boost performance."

**Answer:** This risks corrupting database consistency. Named volumes can attach to multiple containers yet **do not** provide safe multi-writer coordination for PostgreSQL. Use proper database replication/leader architectures and per-instance storage rather than scaling stateful DBs by simply adding replicas.

### Lesson Completion Checklist

- I know whether a file lives in a **named volume, anonymous volume, bind mount, tmpfs**, or writable layer.
- I verify Docker context, project name, and Compose files before investigating data.
- I understand mounts can **mask image files**, and empty named volumes copy up by default under appropriate conditions.
- I know how to use `docker compose config`, `ps`, `logs`, `volumes`, `docker volume inspect`, and `docker inspect .Mounts`.
- I verify the exact **path the app writes to** instead of guessing from volume names.
- I distinguish `RW=true` from process **UID/GID, groups, mode, ACLs, and SELinux** permissions.
- I recognize mount `read_only` differs from root-filesystem `read_only`.
- I know rootless Docker and `userns-remap` can make container UIDs differ from host UIDs.
- I handle `EACCES`, `EPERM`, `EROFS`, `ENOSPC`, and `EDQUOT` according to their distinct causes.
- I understand the three-service lab and provisioning permissions only on **the needed subdirectory**.
- I know PostgreSQL/Redis require checking **data directories, image tags, and app persistence**, not just mounts.
- I never run `down -v`, `volume prune`, `chmod 777`, or `chown -R` recklessly.
- I always prioritize **evidence, backups, re-verification, and rollback** before any data-risking action.

## 15. References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mounts masking image data, read-only, remote daemon host paths, and auto-directory creation.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — copy-up on empty volumes, `volume-nocopy`, named/anonymous volumes, and persistence.
- [Docker Docs — Compose container specification: volumes](https://docs.docker.com/reference/compose-file/container-spec/#volumes) — short/long syntax, `read_only`, `bind.create_host_path`, `bind.selinux`, `volume.nocopy`, and `subpath`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — top-level names, `external`, labels, and volume scope.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — resolved model when using `-f`, project/env inputs.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — container state by project.
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/) — per-service/replica logs to find paths and errno.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — runtime `Mounts`, `HostConfig`, and state.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/) — volume metadata, driver, labels, mountpoint.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — difference between `down`, `down -v`, and external volumes.
- [Docker Docs — Pruning unused objects](https://docs.docker.com/engine/manage-resources/pruning/) — risks of `volume prune` and cleanup scope.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/) — UID/GID mapping and host mount permissions.
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/) — mapping in rootless vs. `userns-remap`.
- [Docker Docs — Storage drivers and filesystem](https://docs.docker.com/engine/storage/drivers/) — writable layer, image layers, and storage backends.
- [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) and [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres) — `PGDATA`, init scripts, and matching named volumes to image paths.
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF, restore, and limits of RAM-only storage.
- [Docker Docs — Docker Desktop File Sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/) — host filesystem sharing into the Linux VM/backend and Desktop settings.
