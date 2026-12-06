# Evaluating File Permissions, UID, GID, and Host Directory Sharing in Docker Compose

A Docker Compose stack may run fine on Linux yet fail with `Permission denied` when moved to Docker Desktop on macOS, Windows, or WSL2. On one machine, a service creates files inside a bind-mounted directory; on another, the same image cannot write to that directory. Sometimes the container writes successfully, yet the file ends up owned by `root`, preventing the editor on a Linux host from modifying it. These situations reflect the interplay between **container process identity**, **filesystem permissions at the mount**, **the host user**, and **the file-sharing mechanism of the Docker Engine/VM**.

For example, if the host directory `./workspace` is owned by UID `1000`, GID `1000`, mode `0755`, a container process running as `10001:10001` normally cannot create a new file in it on native Linux Engine. When moving to Docker Desktop, however, the outcome also depends on the sharing layer between the Linux VM and the macOS/Windows filesystem; the numeric UID/GID observed inside the container **does not necessarily correspond directly to the host user**.

This lesson belongs to the **Platform Differences** chapter in the **DEVOPS_DOCKER_COMPOSE** module, directly tied to using Compose to manage services, networks, bind mounts, named volumes, configurations, and persistent data. The goal is not to find a single `chmod` command that "fixes everything," but to **identify who is accessing, where the data actually resides, and which layer enforces permissions**. We will practice the same Compose model across operating systems, compare bind/named volume/tmpfs mounts, and fix ownership on **a test volume** without touching system directories.

> **Scope:** The `id`, `stat`, `chmod`, and `chown` commands in this lesson run inside **Linux containers**. Windows containers use Windows security identities (SID)/ACLs, which follow a separate model. Do not test permission-changing commands on production data, company repositories, or the Docker data root. The lab uses dummy data, does not mount the Docker socket, and does not touch real secrets.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish UID, primary GID, supplementary groups, usernames, and numeric file ownership in Linux.
2. Read file and directory permission bits, especially `w+x` permissions when creating/deleting entries.
3. Understand the difference between `Dockerfile USER`, Compose `user:`, `docker compose run --user`, and daemon user namespaces.
4. Predict the impact of bind mounts, named volumes, anonymous volumes, and tmpfs on data and ownership.
5. Evaluate the limits of "running the container with the same UID/GID as the host" on native Linux, macOS Docker Desktop, Windows Docker Desktop, and WSL2.
6. Recognize cases where access is blocked by RO filesystem mounts, POSIX ACLs, SELinux, rootless Docker, or userns-remap.
7. Design a separation between **read-only source code** and **writable runtime data**, managing volume permissions within proper scope.
8. Use `id`, `ls -ln`, `stat`, and Docker mount metadata to diagnose real-world errors.
9. Run the lab with UID 0 and 10001, observe three different mounts, and then provision a named volume for a non-root user.
10. Avoid high-risk workarounds such as `chmod -R 777`, `privileged: true`, and `chown -R` on directories outside your working ownership.

**Prerequisites:** Docker Engine/Docker Desktop with Docker Compose plugin v2, able to pull `alpine:3.20`. The lab requires no Dockerfile, database, host port connections, or external packages. On Windows, run the host-side commands in PowerShell; on Linux/macOS/WSL2, use a POSIX/Bash shell. Create files only inside the lab directory and the lab-managed named volume.

## 2. Permission Model: Three Layers Not to Mix

When an application attempts to write `/workspace/report.txt`:

1. **Process:** Which UID/GID is the container running as, and which supplementary groups does it hold?
2. **Mount:** Is `/workspace` a bind mount, named volume, tmpfs, or read-only? Do parent directory permissions, filesystem, ACLs, and SELinux allow it?
3. **Host/VM backend:** Does the source reside on a Linux filesystem, Docker Desktop's Linux VM, macOS host, Windows NTFS, or WSL2 filesystem?

```mermaid
flowchart TD
  P["Process inside Linux container<br/>UID / GID / groups"] --> M{"Which mount?"}
  M -->|Bind| H["Source on host or VM file sharing"]
  M -->|Named volume| V["Docker volume driver"]
  M -->|Tmpfs| T["Temporary filesystem in memory"]
  H --> C["DAC, ACL, SELinux, namespace, host policy"]
  V --> C
  T --> C
  C --> Q{"Read/write/traverse permitted?"}
  Q -->|Yes| OK["I/O succeeds"]
  Q -->|No| ERR["EACCES / EPERM / EROFS"]
```

**Not every error is caused by chmod.** `EACCES` typically indicates access denied; `EPERM` can occur when `chown`/privileged operations are blocked; `EROFS` usually indicates a read-only filesystem/mount; `No such file or directory` may mean a wrong path or Docker context. Finding the true cause requires checking all three layers.

### 2.1. Quick Observation Commands Table

| Need to know | Command inside Linux container | Meaning |
| --- | --- | --- |
| Process UID/GID | `id`, `id -u`, `id -g` | Numeric user/primary group |
| Group memberships | `id -G` | Supplementary groups that may grant permissions |
| Directory owner/mode | `ls -ldn /workspace` | Owner and group in numeric form |
| File metadata | `stat -c '%u:%g %a %n' /workspace` | UID, GID, and octal mode |
| Mount source/target | `docker inspect CONTAINER_ID`, inspect `.Mounts` | Type, Source, Destination, RW |
| Which project/daemon | `docker context show`, `docker compose ps -a` | Avoid confusing hosts or projects |
| Is Compose valid | `docker compose config --quiet` | Validate model without printing sensitive environment |

Usernames can differ between host and container; therefore, **prefer numeric UID/GID** when comparing permissions. `id -un` may report that no username was found if the image does not declare a specific UID in `/etc/passwd`, yet that process can still run.

## 3. UID, GID, and Permission Bits on Linux

### 3.1. Numeric Identity Matters More Than Names

Host user example:

```text
uid=1000(dev) gid=1000(dev) groups=1000(dev),...
```

Container process:

```text
uid=10001 gid=10001 groups=10001
```

The Linux kernel checks numeric UID/GID and corresponding permissions. Names like `dev` or `appuser` are merely local mappings; users with the same name on host and container **do not necessarily share the same numeric ID**.

### 3.2. Reading File Modes

```text
-rw-r-----  1 1000 2000 ... report.txt
```

Mode `0640` means:

- Owner UID `1000` has `rw-`.
- Members of group GID `2000` have `r--`.
- Others have no permissions.

A process with UID `10001` belonging to GID `2000` can **read** the file if path traversal permissions allow, but **cannot write** because the group lacks `w`.

### 3.3. Directory Permissions Differ from File Permissions

| Bit on directory | Typical meaning |
| --- | --- |
| `r` | List entry names |
| `x` | Traverse/search: pass through directory to access a known name |
| `w+x` | Create, delete, rename entries, subject to conditions such as sticky bit/ACL |
| `r+x` | List and access entries per relevant permissions |

For example, `drwxr-xr-x 1000 1000 /workspace` (mode `0755`) lets the owner create files; group/other usually **lack permission to create new files**. Even if a file inside is world-writable, a process may still fail to delete the **filename** because the parent directory disallows it.

### 3.4. Umask Affects New Files

For a program creating files with base mode `0666`:

- Umask `022` → regular files typically `0644`.
- Umask `027` → regular files typically `0640`.
- Directories created from base mode `0777` typically become `0755` or `0750`.

Umask cannot grant permission to a directory where the process already lacks permission to create files. Using umask `000` as a "fix" can make data overly readable/writable.

## 4. Dockerfile USER, Compose `user`, and `--user`

| Mechanism | Example | Effect |
| --- | --- | --- |
| Dockerfile `USER` | `USER 10001:10001` | Default identity when the image runs |
| Compose `user:` | `user: "10001:10001"` | Overrides the image default for the service |
| CLI one-off `--user` | `docker compose run --rm --user 10001:10001 app` | Overrides identity for the test container run |
| `group_add` | `group_add: ["2000"]` | Intentionally grants a supplementary group |
| Rootless/user namespace | Daemon/runtime policy | May map container UID to a different host UID |

### 4.1. Dockerfile USER Does Not Automatically Fix Bind Sources

```dockerfile
FROM python:3.12-slim

RUN useradd --uid 10001 --create-home appuser
WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001
CMD ["python", "app.py"]
```

When nothing is mounted, files `COPY --chown`'d in the image have the build-time permissions. However, when Compose declares:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./src:/app
```

the `/app` directory in the image is **masked** by the host files. `COPY --chown` does not change the ownership of host `./src`; the container still must abide by the bind source's permissions.

### 4.2. Compose `user` Does Not Automatically Run `chown`

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - app-data:/data

volumes:
  app-data:
```

This service runs non-root, yet **a named volume does not automatically change ownership** to `10001:10001`. If `/data` is root-owned mode `0755`, the app still may not be able to write. You need a volume-provisioning step/entrypoint per the image's documentation rather than forcing permissions blindly.

**Do not apply `user: "1000:1000"` to every database image.** Some images need an entrypoint to initialize specific permissions or intentionally drop privileges. Arbitrarily overriding the user can break startup or data directory permissions.

### 4.3. When to Use Host UID/GID?

On a native Linux Engine without remapping, a dev tool can run:

```bash
docker compose run --rm --user "$(id -u):$(id -g)" tool
```

This approach usually ensures new files in a bind-mounted workspace receive numeric ownership matching the host user, **provided** the host user owns the path and permissions allow it.

However, supplementary groups, ACLs, userns/rootless, and backend still need checking. On Windows PowerShell there is no Linux `id -u` equivalent to a Windows SID. On macOS, host `id -u` exists, yet Docker Desktop uses a Linux VM and file-sharing translation, so numeric equality alone is not a guarantee.

### 4.4. Host Environment Interpolates Before the Container Starts

```yaml
services:
  app:
    image: alpine:3.20
    user: "${LOCAL_UID:-1000}:${LOCAL_GID:-1000}"
```

Compose interpolates `LOCAL_UID` and `LOCAL_GID` from the environment/`.env` per Compose rules when reading the model. This is **not auto-detection of UID/GID inside the container**. A Linux POSIX shell can pass:

```bash
LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)" docker compose up -d app
```

Do not assume everyone across macOS, Windows, CI, and Linux has UID/GID `1000`. Project names and mount paths can also affect where data is created.

### 4.5. Supplementary Groups Are a Separate Layer

If a directory belongs to GID `2000` with mode `0770`, process `10001:10001` does not automatically belong to group `2000`. Under controlled scope:

```yaml
services:
  worker:
    image: alpine:3.20
    user: "10001:10001"
    group_add:
      - "2000"
```

However, verify GID 2000 is accurate on the mounted filesystem, does not collide with privileged groups, and is allowed by security policy. Prefer least privilege rather than adding the user to every group.

## 5. Permissions of Bind Mounts, Named Volumes, Anonymous Volumes, and Tmpfs

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./src:/app/src:ro
      - app-data:/app/data
    tmpfs:
      - /app/cache

volumes:
  app-data:
```

| Type | Data source | What to evaluate | Common purpose |
| --- | --- | --- | --- |
| **Bind** `./src:/app/src` | Host directory/file accessible by Docker daemon | Host owner/ACL, mount mode, Desktop sharing, userns | Source hot reload, config, artifacts |
| **Named volume** `app-data:/app/data` | Docker-managed volume driver | Initial owner/mode, app UID, storage backend | Persistent databases/state |
| **Anonymous volume** `/app/cache` in `volumes` | Docker volume without a stable source name | Ownership, recreate/down lifecycle, orphan cleanup | Container-specific data needing disk-backed volume |
| **Tmpfs** | Memory-backed mount | Mode/owner, memory limit, lifecycle | Temp files, caches, scratch |
| **Compose secret** | Secret mounted from declared source | Actual identity/mode, how local Compose implements file-backed secrets | Runtime credentials less exposed than env vars |

**Named volumes are not automatically writable by every UID** and are **not backups**. `down` normally keeps named volumes; `down -v` can delete data volumes. Bind mounts have a separate lifecycle: `down -v` does not delete the host source.

### 5.1. Bind Mounts Mask Image Files

If the Dockerfile created `/app/config` owned by UID 10001, and then you mount `./config:/app/config`, the original files in the image are masked. Having a non-root user and `COPY --chown` in the image does not modify the owner/mode of the host directory.

### 5.2. Read-Only Mounts Protect by Access Direction

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

The container cannot modify source contents through this mount **even when running as root**. Another host process or container with an RW mount can still alter the source, so RO does not guarantee an immutable snapshot.

### 5.3. Named Volumes Need Ownership Provisioning

A fresh volume can be root-owned with mode `0755`. When the app runs as UID 10001, you need to prepare the owner/group/mode of **the exact mount target** in an init job or image-supported mechanism.

**Do not** run `chown -R` on `/var/lib/docker` or the entire source tree. Under rootless/userns-remap, changing ownership inside a volume may face specific restrictions; evaluate the actual backend.

## 6. Differences Across Linux, macOS, Windows, and WSL2

| Environment | Linux container runs on | Bind source permissions typically feature |
| --- | --- | --- |
| **Native Linux Engine** | Docker host Linux kernel | Numeric UID/GID reflect fairly directly on POSIX filesystems without userns-remap/rootless |
| **macOS Docker Desktop** | Desktop-managed Linux VM | macOS host file sharing translates permissions and metadata; chmod/chown from container may differ from native Linux |
| **Windows Docker Desktop + Linux containers** | Linux VM/WSL2 backend | NTFS ACL/SID and file sharing layer; container UID is not a Windows account ID |
| **WSL2 + Docker Desktop integration** | Corresponding Linux VM/backend | Source on Linux filesystem `/home` differs from source on Windows filesystem `/mnt/c` |
| **Remote Docker Engine** | Remote daemon host | Bind source must exist and be accessible **on the daemon host** |
| **Windows containers** | Windows container runtime | Windows SID/ACL; Linux UID/GID commands do not apply directly |

### 6.1. Native Linux: Check Numeric Permissions

On a typical Linux host without remapping, a container running as UID 1000 creating a file in a bind mount may result in a host file owned by UID 1000. However, that says nothing about `:ro`, ACLs, supplementary groups, SELinux, or a rootless daemon.

If new files become UID 0 and the developer's IDE cannot edit them, do not make the workspace world-writable; run the tool under an appropriate UID or change the output directory, adjusting ownership **only on the necessary files** when authorized.

### 6.2. macOS Docker Desktop: Linux VM and File Sharing

macOS does not run Linux containers directly on the macOS kernel. Docker Desktop uses a Linux VM and a host file-sharing layer; mechanisms can vary by version/configuration.

- `stat` inside the container may report a UID/GID different from how Finder or `ls -l` on macOS interprets it.
- `chown` inside the container may not alter the owner of host-shared source as on Linux ext4.
- macOS user permissions and Docker Desktop folder-access permissions still matter.
- File change notifications, case sensitivity, symlinks, and I/O latency can affect hot reload and multi-file libraries.

For PostgreSQL or I/O-heavy dependencies, a named volume may be more suitable than binding a data directory to a host folder. Do not grant sharing access to your entire home directory just to make one lab folder work.

### 6.3. Windows Docker Desktop: NTFS and SID/ACL

Windows uses SIDs/ACLs, not a one-to-one Unix UID/GID equivalent. When bind-mounting `C:\projects\app` into a Linux container, Docker Desktop translates paths and permissions between the Windows filesystem and the Linux VM.

- `ls -ln`/`stat` inside the container may show translated or backend-represented owners/modes.
- `chmod` and `chown` do not necessarily modify Windows ACLs.
- NTFS and Linux filesystems can differ in case sensitivity and symlinks.
- CRLF scripts can fail with `/bin/sh^M` or `bad interpreter`; that is not an ownership error.
- Container paths should use Linux syntax like `/workspace`; PowerShell host paths can contain drive letters and backslashes.

**Windows containers** use a different security model; do not run Linux `id -u` inside them expecting Linux output.

### 6.4. WSL2: `/home` Differs from `/mnt/c`

In WSL2, a project in `/home/user/project` typically resides in the distro's Linux filesystem, having permission semantics closer to Linux and generally better performance for I/O-heavy Linux toolchains. A project under `/mnt/c/Users/...` goes through the Windows filesystem/WSL mount; Windows ACLs and metadata options affect behavior.

If `chmod` in WSL on `/mnt/c` behaves unexpectedly, analyze NTFS permissions, WSL metadata mount options, and Docker Desktop sharing. **Do not chown/chmod all of `/mnt/c`** just to run a service.

### 6.5. Remote Docker Context

```bash
docker context show
docker context ls
```

If the CLI talks to a remote Docker daemon, the bind source must exist/be accessible by the daemon on the **remote machine**. Files on your laptop do not automatically appear on the remote daemon just because the Compose YAML says `./workspace`.

## 7. Paths, Case Sensitivity, Symlinks, and Line Endings

What looks like a permission error can actually be a path or formatting error.

- **Relative path:** Compose resolves it per project/model path and daemon environment. Running from the wrong directory or using a different Compose file can mount somewhere else.
- **File-vs-directory:** binding a nonexistent file with certain short syntaxes can auto-create a host directory and then fail with `not a directory`; use long syntax with `create_host_path: false` when you want to fail early.
- **Case:** `App.py` differs from `app.py` on case-sensitive Linux; do not rely on a host's case-insensitive behavior.
- **CRLF:** Windows scripts can fail the interpreter despite proper mode; inspect shebang, line endings, and executable bit.
- **Symlink:** a source or target link may cross filesystems or unshared paths; inspect the real path before changing permissions.
- **Executable bit:** `./script.sh` usually requires execute permission, whereas `sh script.sh` reads the file via the shell; both still require the file to be readable and have valid contents.

**Do not use `chmod 777` to fix `bad interpreter` or wrong paths.**

## 8. Lab: One Alpine Image, Three Write Locations, and Multiple UIDs

This lab creates test files only inside `./workspace` and the project's named volume. It creates no database, exposes no host ports, and requires no elevated privileges. We will measure **actual** permissions without assuming identical results across all operating systems.

Objectives:
1. Observe identity and mode/owner at `/workspace` (bind), `/state` (named volume), and `/scratch` (tmpfs).
2. Attempt writes with Alpine's default user and with UID/GID 10001.
3. Provision **only the lab named volume** for UID 10001 and compare.
4. Verify a `read_only: true` mount refuses writes.
5. Compare results across native Linux, macOS/Windows Desktop, and WSL2.

### 8.1. Create the Directory

```text
uid-gid-hostshare-lab/
├── compose.yaml
└── workspace/
```

**Linux/macOS/WSL POSIX shell:**

```bash
mkdir -p uid-gid-hostshare-lab/workspace
cd uid-gid-hostshare-lab
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force uid-gid-hostshare-lab/workspace
Set-Location uid-gid-hostshare-lab
```

Place `compose.yaml` in this directory. The `workspace` directory must exist beforehand to prevent the bind source from being auto-created in the wrong place.

### 8.2. Complete `compose.yaml` File

```yaml
name: uid-gid-hostshare-lab

x-common: &common
  image: alpine:3.20
  working_dir: /workspace
  volumes:
    - type: bind
      source: ./workspace
      target: /workspace
      bind:
        create_host_path: false
    - type: volume
      source: state-data
      target: /state
  tmpfs:
    - /scratch

services:
  inspect:
    <<: *common
    command:
      - sh
      - -ec
      - |
        echo "=== process identity ==="
        id
        echo "=== numeric ownership / mode ==="
        for path in /workspace /state /scratch; do
          ls -ldn "$$path"
          stat -c 'path=%n uid=%u gid=%g mode=%a' "$$path"
        done

  write-test:
    <<: *common
    command:
      - sh
      - -c
      - |
        id
        umask 027
        for dir in /workspace /state /scratch; do
          dest="$$dir/from-uid-$$(id -u)-gid-$$(id -g).txt"
          if printf 'demo-file\n' > "$$dest"; then
            echo "WRITE_OK $$dest"
            stat -c 'uid=%u gid=%g mode=%a path=%n' "$$dest"
          else
            echo "WRITE_FAILED $$dest"
          fi
        done

  state-init:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - state-data:/state
    command:
      - sh
      - -ec
      - |
        # Only change ownership of the lab named volume.
        chown 10001:10001 /state
        chmod 0770 /state
        stat -c 'state uid=%u gid=%g mode=%a' /state

  readonly-check:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./workspace
        target: /workspace
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -ec
      - |
        if touch /workspace/should-not-appear.txt; then
          echo "FAIL: readonly mount unexpectedly writable"
          exit 1
        fi
        echo "PASS: readonly mount refused write"

volumes:
  state-data:
```

**Reading the structure:**

| Service | Task | Expected permissions |
| --- | --- | --- |
| `inspect` | View `id`, path owners/modes | Does not modify files |
| `write-test` | Attempt file creation in all three mounts and print results | Reports specifically which mounts fail |
| `state-init` | Chown/chmod **one lab named volume** | Does not mount/chown host `./workspace` |
| `readonly-check` | Verify write denial on RO bind mount | Cannot create file on host source |

`state-init` and `readonly-check` are under profile `tools`, so they do not run by default with `up`. `docker compose run --rm state-init` targets the service directly, suitable for one-off jobs. YAML anchors `&common`/`*common` only reduce config repetition; they do not duplicate volumes.

**Variable escaping mechanism:** Compose YAML uses `$$path`, `$$(id -u)`, `$$dest` to pass **a single `$`** to the container shell. Writing `$path` directly can be wrongly interpolated by Compose on the host before the shell runs. Do not double `$` signs in ordinary shell scripts outside the Compose model.

### 8.3. Preflight

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

If Compose cannot reach Engine, fix daemon/context first; if `./workspace` is missing, create the right directory. With Docker Desktop, ensure it is running **Linux containers**, because the lab uses Alpine/Linux shell.

### 8.4. Observe Default Owner/Mode

```bash
docker compose run --rm inspect
```

An example output on native Linux, workspace created by host UID 1000:

```text
uid=0(root) gid=0(root) groups=0(root)
path=/workspace uid=1000 gid=1000 mode=755
path=/state uid=0 gid=0 mode=755
```

This is **not mandatory output**: Docker Desktop may show a different UID/GID; tmpfs mode may differ. Record the actual numbers from your own machine.

### 8.5. Test Writing with the Default UID

```bash
docker compose run --rm write-test
```

The command creates (if allowed) the files:

```text
/workspace/from-uid-0-gid-0.txt
/state/from-uid-0-gid-0.txt
/scratch/from-uid-0-gid-0.txt
```

On unremapped native Linux with an appropriate workspace, Alpine's default root can usually write. On Desktop/userns, however, root inside the container **can still** receive `WRITE_FAILED` if host sharing/ACLs disallow it.

On a Linux host:

```bash
ls -ln workspace/
```

If the new file is root-owned, host users may need different privileges to delete or edit it. That is why dev tools should run under an appropriate UID or separate generated outputs from source.

### 8.6. Test with UID/GID 10001

```bash
docker compose run --rm --user 10001:10001 inspect
docker compose run --rm --user 10001:10001 write-test
```

Example output when workspace belongs to UID 1000 mode 0755 and the new volume is root-owned mode 0755:

```text
uid=10001 gid=10001 groups=10001
WRITE_FAILED /workspace/from-uid-10001-gid-10001.txt
WRITE_FAILED /state/from-uid-10001-gid-10001.txt
WRITE_OK /scratch/from-uid-10001-gid-10001.txt
```

Reason:

- `/workspace` is a bind mount of a host directory with a different UID, preventing non-owners from creating files.
- `/state` is a fresh named volume not yet provisioned for UID 10001.
- `/scratch` typically has a tmpfs mode allowing temporary file creation, though check the actual mode.

**Do not expect Desktop/WSL results to match this table verbatim.** Inspect owner/mode and backend before drawing conclusions.

### 8.7. Provision a Named Volume with Proper Permissions and Retry

Only within the **lab project**, run:

```bash
docker compose run --rm state-init
docker compose run --rm --user 10001:10001 inspect
docker compose run --rm --user 10001:10001 write-test
```

Expect `/state` to report owner `10001:10001` mode `770` and the write command to return:

```text
WRITE_OK /state/from-uid-10001-gid-10001.txt
```

This **does not alter host `./workspace` permissions**. If `state-init` reports `Operation not permitted`, check rootless/userns/volume driver; do not switch to chowning Docker data root or disabling security policy. Do not run `state-init` under a different project name expecting it to modify the right volume.

### 8.8. Test with Linux Host UID/GID

For Linux/WSL shells (macOS has a similar command, though Desktop semantics may differ):

```bash
id -u
id -g
docker compose run --rm \
  --user "$(id -u):$(id -g)" inspect
docker compose run --rm \
  --user "$(id -u):$(id -g)" write-test
```

If the bind source belongs to that host user on native Linux and the owner has `w+x`, writing to `/workspace` usually succeeds. If not, check ACLs, groups, user namespaces, and the path chain.

On Windows PowerShell, `id -u` does not yield a Linux UID for the Windows user; use `--user 10001:10001` in the lab to measure Linux identity inside the container, **and do not treat it as a Windows SID**.

### 8.9. Check the Read-Only Mount

```bash
docker compose run --rm readonly-check
```

Expected:

```text
PASS: readonly mount refused write
```

Even though the container runs as root by default, a read-only bind mount still refuses `touch`. You may also see `Read-only file system` on stderr. If you see `FAIL: ... writable`, inspect model/daemon/mount before continuing.

**Read-only does not guarantee immutable data across all processes:** another container with an RW bind or the host user themselves can still modify the source.

### 8.10. Inspect Mount Metadata When Needed

The `inspect` service finishes and its container is removed by `--rm`. To inspect a running container in your **own lab**, you can create a temporary one-off container:

```bash
docker compose run -d --name uidgid-mount-inspection \
  inspect sleep 300

docker inspect uidgid-mount-inspection \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'

docker rm -f uidgid-mount-inspection
```

If the name `uidgid-mount-inspection` is already taken on a shared daemon, **do not delete an unfamiliar container** to claim the name; choose another name you own. `docker inspect .Mounts` reveals bind/volume type, actual source, destination, and read-write status. On Desktop, the source may go through a VM path different from the string the user typed.

### 8.11. Scoped Cleanup

Keep the named volume for further testing:

```bash
docker compose down
```

Only when sure `state-data` is disposable lab project data:

```bash
# WARNING: deletes the named volume of the lab project.
docker compose down -v
```

`down -v` can delete `state-data` yet **does not delete the host `workspace` directory**. Check owners/files inside workspace before manual removal. Do not use `docker system prune`/`volume prune` to clean a single project: those commands have daemon-wide scope.

## 9. Fixing Permission Errors by Root Cause

| Symptom | Common cause | Scoped fix |
| --- | --- | --- |
| Host output file is root-owned | Container process ran as root on Linux bind | Run dev tool with appropriate UID/GID; fix owner only on right files |
| Non-root cannot write bind | Owner/group/ACL or directory mode blocks writes | Grant proper permissions to directory, right user/group; use dedicated artifact dir |
| Non-root cannot write named volume | Volume not provisioned for service UID | Init the right volume; avoid chowning Docker data root |
| Chown on macOS bind does not change owner as expected | Desktop filesystem sharing/translation | Check host permissions and use named volume for state |
| Windows shared file denied | NTFS ACL, Desktop sharing/policy | Check Windows and Desktop permissions; no chmod 777 |
| WSL2 `/mnt/c` shows odd mode | NTFS/WSL metadata translation | Compare with source on WSL Linux filesystem |
| File mode allows yet container cannot write | SELinux, ACL, parent directory, RO mount | Check labels/ACL/mount first |
| Chown reports EPERM | Rootless/userns or volume driver policy | Provision properly; do not enable privileged |
| Script reports `bad interpreter` | CRLF, wrong shebang, or missing interpreter | Fix line endings/shebang; do not randomly change permissions |
| Bind source not found | Wrong path/Docker context | Check source on daemon host |
| DB data permission failure | Owner/mode incompatible with image, different bind backend | Consult DB image docs, use named volume with right driver |
| Compose healthy yet app fails to write | Healthcheck did not test writable path | Add business-level tests or appropriate readiness |

### 9.1. Safe Sequence

1. Identify the right project and Docker context.
2. Check the effective service user and Dockerfile/Compose overrides.
3. Check mount type, source, destination, read-only status.
4. Check numeric owner/mode on the target **and parent directories**.
5. Check ACLs, SELinux, and userns/rootless if applicable.
6. Determine whether the host path is native Linux or Desktop/WSL/NTFS.
7. Test with a dummy file in the lab to isolate the cause.
8. Fix **only one specific root cause** (UID, group, volume init, ACL, or mount mode).
9. Re-run tests and inspect host files.
10. Clean up the exact project; do not delete production data to work around permissions.

### 9.2. Anti-Patterns to Avoid

```bash
# DO NOT RUN:
# sudo chmod -R 777 .
# sudo chown -R 1000:1000 /var/lib/docker
```

These commands can break permission and ownership controls, leak secrets, corrupt database volumes, and **do not solve** RO mounts, Windows ACLs, rootless mapping, or SELinux. The better way is identifying the right UID/GID, directories, and least privileges.

## 10. Rootless Docker and userns-remap

### 10.1. A Container UID Is Not Necessarily the Same-Number Host UID

When Docker uses **user namespace remapping**, UID/GID inside the container can be mapped to a different range on the host. Container UID 0 can correspond to an **unprivileged** host UID. Thus, a bind path owned by UID 1000 on the host may still deny a process showing UID 1000 inside the container.

What to do:
- Verify whether rootless/userns-remap is enabled from the managed daemon configuration.
- Identify file sources, mappings, and storage driver limits.
- Use proper provisioning/ownership mechanisms; do not modify entire host directories.
- Do not treat `docker compose run --user "$(id -u):$(id -g)"` as proof permissions will always match when remapping is active.

### 10.2. Rootless Does Not Make Bind Mounts Automatically Writable

Rootless Docker avoids running many daemon operations as host root, yet **grants no new permissions** on files owned by other users. Mounts, cgroups/networking, and ownership can carry their own restrictions. Do not disable rootless or open up host permissions just so an arbitrary test can write; adjust data layout and provisioning first.

## 11. SELinux, ACLs, and Desktop Sharing Permissions

### 11.1. SELinux on Linux Hosts

A host with SELinux can deny I/O even when POSIX mode/owner look correct. Docker provides bind mount relabeling options on supported environments:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./workspace:/workspace:z
```

- `:z` is used in some cases where the source needs to be shared among containers under SELinux labeling rules.
- `:Z` is used for a private per-container label under corresponding rules.

**Do not relabel critical system/home/data directories:** changing contexts can affect processes outside Docker and other containers. Consider this only on directories dedicated to containers, after inspecting logs/audit and host documentation. This is not a solution for macOS/Windows Desktop.

### 11.2. POSIX ACLs

Files/directories can have ACLs granting specific permissions to other UIDs/GIDs beyond owner/group/other. On Linux, inspect ACLs using authorized host tools, and check default ACLs for new files. Scoped ACLs are usually safer than opening `other+w` on an entire directory.

ACLs cannot make a **read-only mount** writable and do not resolve Windows host-sharing policies.

### 11.3. Docker Desktop File Access

If the macOS/Windows host does not allow Docker Desktop to access a folder, switching the container UID from 10001 to 0 may still not bypass host policy. Check folder/share permissions in the right place; do not grant full-disk permissions when only a single code folder is needed.

## 12. Portable and Least-Privilege Compose Design

### 12.1. Pattern: RO Code, RW Data Volume, Temp Tmpfs

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app-data
        target: /app/data
    tmpfs:
      - /tmp

volumes:
  app-data:
```

**This is an illustrative architecture, not runnable** since `example/api:1.0` is a placeholder and the volume must be provisioned for UID 10001. Idea:

- Code/config usually only needs read access → mount RO.
- Runtime state → named volume with proper owner.
- Temp files → tmpfs.
- Root filesystem → read-only if image is compatible.

Distinguish service-level `read_only: true` (root filesystem) from mount-level `volumes[*].read_only: true`. An explicitly declared RW mount can still be writable even when the root filesystem is RO, if the process has permissions.

### 12.2. Decisions by Environment

| Environment | Source code | State/database | Artifact output | Identity |
| --- | --- | --- | --- | --- |
| Native Linux dev | Bind mount for hot reload | Named volume | Separate bind output path | Can use matching host UID/GID |
| macOS Desktop | Bind editable files, consider file I/O | Named volume usually convenient | Bind only when needed on host | Test actual permissions, do not infer UID directly |
| Windows + WSL2 | Prefer source on Linux filesystem for Linux toolchains | Named volume | Managed job/WSL workspace | Distinguish Linux UID and Windows ACL |
| CI | Dedicated per-job image/workspace | Compose project-scoped named volume | Dedicated artifact store | Fixed UID with standard provisioning |
| Production | Immutable image/read-only config | Managed storage/backed-up volume | Logs/stdout/artifact store | Non-root, least privilege, and monitoring |

### 12.3. Host Paths and Portability

Do not hard-code `/Users/alice/...`, `C:\Users\Bob\...`, or a specific drive letter in shared Compose files if relative paths work. However, relative paths still must resolve properly and exist on the daemon host. A missing file cannot be "fixed" by changing ownership of a different volume.

### 12.4. Configs and Secrets

Configs are usually mounted read-only:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

For secrets, prefer Compose `secrets` or a secret manager. In local Compose, file-backed secrets may be implemented via bind mounts; `uid/gid/mode` attributes do not always take effect as on a specialized Linux secret filesystem. Check the **actual permissions** seen by the non-root application and do not expose host secret permissions to all users.

## 13. Database Volumes and Filesystem Differences

An error-prone approach is mounting a raw PostgreSQL data directory from a developer folder:

```yaml
# Risky config if backend/permissions are unverified:
services:
  db:
    image: postgres:16-alpine
    volumes:
      - ./pgdata:/var/lib/postgresql/data
```

PostgreSQL relies on proper ownership, fsync, locks, WAL, renames, and latency. Windows/macOS host directories shared via a Linux VM may not have the same characteristics or performance as a native Linux filesystem. Do not assume `chown` inside the container changes Windows ACLs/modes as desired.

For cross-platform dev, Docker named volumes are usually convenient for PostgreSQL/Redis/RabbitMQ data when supported by driver and image. However:

- Named volumes still need permissions matching the server user.
- They do not automatically back up or replicate between Docker Engines.
- Do not scale two PostgreSQL servers against the same PGDATA to "create HA."
- Backing up a running database should use DB tools like `pg_dump`/`pg_basebackup` or properly coordinated snapshots per docs, **not** simply tarring raw data files.

## 14. Ordered Troubleshooting Process

| Symptom | Right way to think |
| --- | --- |
| `Permission denied` | Owner/group/mode, parent directory, ACL, SELinux, or host-sharing policy |
| `Operation not permitted` | Chown/capability/user namespace/volume driver restricts operation |
| `Read-only file system` | Mount/filesystem is RO; chmod cannot change RO state |
| `No such file or directory` | Wrong source, path, context, or file does not exist |
| `Not a directory` / `Is a directory` | Bind source and target have mismatched types |
| `Bad interpreter` | Shebang/CRLF or missing interpreter |
| Script fails with `./script.sh` | Executable bit/noexec/shebang; try `sh script.sh` to isolate |
| App runs yet editor cannot edit output | File is root-owned or host ACL |
| Healthcheck PASSES yet app cannot write | Healthcheck has not tested the writable path |

Diagnostic checklist:

1. Correct Docker context, project name, and Compose file.
2. Correct mount source/target, type (bind/volume/tmpfs), RW/RO.
3. Correct process UID/GID/supplementary groups.
4. Correct owner/mode on target and the entire parent path.
5. Are ACL/SELinux/userns/rootless/host sharing involved?
6. Is the source using Windows NTFS/WSL2/macOS VM translation?
7. Test with a dummy file in a separate directory.
8. Fix minimally in one place and re-test.
9. Verify no other project's data was impacted.
10. Do not use global prune or delete volumes to fix permissions.

## 15. Exercises and Solutions

### 15.1. File and Directory Modes

Suppose:

```text
drwxr-xr-x  1000 1000 /workspace
-rw-r-----  1000 2000 /workspace/report.txt
```

Process `uid=10001, gid=2000`:

- **Create `new.txt`?** Usually no: directory 0755 does not grant `w` to group/other.
- **Read `report.txt`?** Yes, because group 2000 has `r` and the directory has `x`.
- **Write `report.txt`?** No, because the group lacks `w`.

Assuming no other policy/ACL/namespace overrides.

### 15.2. Dockerfile Chowned, Yet Bind Still Fails

Dockerfile has:

```dockerfile
RUN mkdir -p /app/data && chown 10001:10001 /app/data
USER 10001:10001
```

Compose:

```yaml
volumes:
  - ./data:/app/data
```

**Answer:** The host bind source masks the chowned directory inside the image. Permissions must be set on the host source or switched to a properly provisioned named volume.

### 15.3. Root and RO

Process UID 0 mounts `./config:/config:ro`, attempts `chmod 777 /config/file` and writes.

**Answer:** An RO mount blocks writes; root privileges do not bypass it. Edit the source through normal workflow and recreate/reload if needed.

### 15.4. Multiple Groups

Process `10001:10001`, directory group owner is GID 2000 and mode `0770`.

**Answer:** Requires supplementary group GID 2000 or an intentional group/ACL change; `user: "10001:10001"` does not automatically place the process in group 2000.

### 15.5. Root-Owned Volume

New volume has `0:0 0755`; app running as `10001` cannot write.

**Answer:** Provision the target volume with the owner/group or ACL appropriate for the image/backend. Do not run `chmod -R 777` on the host.

### 15.6. Windows WSL2

Source under `/mnt/c/Users/...` has odd modes and non-root container fails.

**Answer:** Inspect NTFS ACLs, WSL metadata, Docker Desktop sharing; test a disposable project on the Linux filesystem `/home/...`. Do not chmod the whole C drive.

### 15.7. SELinux

Mode 0664, matching owner/group, yet host logs show SELinux denial.

**Answer:** Check security labels and host audit logs. If permitted, relabel a dedicated bind source for that purpose; do not disable SELinux or relabel system directories.

### 15.8. Rootless/userns

Host UID 1000 equals container `id -u`, yet bind still denies.

**Answer:** Check UID mapping/backend capabilities; do not assume numeric equality means identical host identity when namespace remapping is active.

### 15.9. File-Backed Secret

Non-root app cannot read `/run/secrets/credential`; someone suggests `chmod 777`.

**Answer:** Do not do that. Inspect secret provisioning/mount mode, actual UID/GID, Docker Desktop/Compose policy; grant minimal read permission or use a suitable secret manager, and never print secrets while debugging.

### 15.10. CI and Host Paths

CI jobs A and B have different project names yet both bind `/shared/output:/output`.

**Answer:** Both jobs still write to the same host path and can collide on permissions/races. Separate workspace/output paths per job or use project-scoped named volumes.

## 16. 15 Quick Self-Check Questions

**1. What are UID and GID?** UID identifies a user and GID identifies a group used in Linux permission checks.

**2. Is having the same username on host and container enough?** No, names are locally scoped; check numeric IDs.

**3. What is typically required to create a new file in a directory?** `w+x` permissions on the parent directory plus relevant policies.

**4. Why can a writable file fail to be deleted?** Deleting a filename depends on parent directory permissions, plus sticky bit/policies if set.

**5. Does Dockerfile `COPY --chown` fix a host bind mount?** No; bind mounts mask image contents.

**6. Does Compose `user:` automatically chown a named volume?** No.

**7. What is `group_add` used for?** Adding supplementary groups to a process when it needs access to group-permitted resources.

**8. Does host UID from `id -u` always match inside Desktop?** No, there are VM/file-sharing/namespace layers.

**9. Are anonymous volumes the same as tmpfs?** No; anonymous volumes are disk-backed storage volumes, whereas tmpfs is non-persistent memory.

**10. Can a root container write to an RO mount?** No.

**11. Is a Windows ACL the same as Linux UID 1000?** No; Windows uses SID/ACL.

**12. Do WSL2 `/home` and `/mnt/c` always share the same permission semantics?** No.

**13. What error are SELinux `:z/:Z` used to fix?** Appropriate relabeling on SELinux-enabled hosts, not a Windows Desktop solution.

**14. Does `docker compose down -v` delete the host bind source?** Not under normal behavior; it can remove related named/anonymous volumes.

**15. Does a separate project name isolate two jobs binding the same host path?** No; the same host path still shares data.

## 17. Checklist Before Sharing Compose Across Operating Systems

- [ ] Identified whether images run Linux or Windows containers.
- [ ] Have commands to verify actual process UID/GID and groups.
- [ ] Do not confuse usernames with numeric IDs.
- [ ] Checked mode and permissions on parent directories, not just the file.
- [ ] Distinguished Dockerfile `USER`, Compose `user`, and one-off `--user`.
- [ ] Do not assume UID 1000 by default across all platforms/CI.
- [ ] Host bind source exists at the exact path and Docker daemon context.
- [ ] Know which data uses bind/named volume/tmpfs/anonymous volume.
- [ ] Code/configs mounted RO when the container does not need to modify them.
- [ ] Database state resides on a volume/driver with suitable semantics and backups.
- [ ] Named volumes provisioned with owner/mode for non-root apps.
- [ ] On macOS/Windows, accounted for Desktop file sharing and host ACLs.
- [ ] On WSL2, accounted for whether source is on Linux filesystem or `/mnt/c`.
- [ ] On Linux SELinux, checked labels without indiscriminately relabeling the host.
- [ ] With rootless/userns-remap, did not assume numeric UID equals equivalent permissions.
- [ ] Checked CRLF, shebang, executable bit, and filename case.
- [ ] Did not use `privileged`, Docker socket, or `chmod -R 777` to mask errors.
- [ ] CI jobs have separate workspaces, project names, and artifact paths.
- [ ] Cleanup does not delete real data named volumes or out-of-scope host files.
- [ ] All permission adjustments verified via read/write tests and owner checks.

## 18. Summary

- **UID/GID are numeric identities of a Linux process**; container usernames do not automatically correlate with host usernames.
- **File permissions and directory permissions differ.** Creating/deleting filenames usually requires write + execute on the parent directory.
- **Dockerfile `USER`, Compose `user:`, and `run --user`** set process identity yet do not automatically change ownership of bind mounts or named volumes.
- **Native Linux Engine** typically reflects numeric UID/GID directly on POSIX bind filesystems when unremapped; **Docker Desktop macOS/Windows** has a Linux VM and different file-sharing policies.
- **WSL2** can use the Linux filesystem or the Windows filesystem via `/mnt/c`; permissions and performance are not necessarily identical.
- **Named volumes** suit state that does not need direct editing from the host, yet still require proper provisioning and backups when important.
- **Read-only mounts, userns/rootless, ACLs, and SELinux** can restrict a root container; `chmod` does not fix every layer.
- **Separating RO code/configs, RW state volumes, and tmpfs temp files** makes Compose portable and lowers risk.
- **Diagnose with `id`/`stat`/mounts before changing permissions**, use small scoped operations, and never grant world-write or delete volumes on a hunch.

### Official References

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose services: user](https://docs.docker.com/reference/compose-file/services/#user)
- [Docker Docs — Compose services: group_add](https://docs.docker.com/reference/compose-file/services/#group_add)
- [Docker Docs — Compose service volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Dockerfile USER](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Docs — Docker Desktop file sharing settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Docs — Docker Desktop WSL 2 integration](https://docs.docker.com/desktop/features/wsl/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Microsoft Learn — File permissions in WSL](https://learn.microsoft.com/en-us/windows/wsl/file-permissions)
- [Microsoft Learn — WSL filesystem guidance](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

When a container reports `Permission denied`, do not rush to make every file writable. Answer **who the process is (UID/GID), what the source and mount are (bind/volume/tmpfs), which filesystem/VM/host controls access, and what restrictions apply**. That is the foundation for running a Docker Compose configuration reliably, with least privilege, and reproducibly across Linux, macOS, Windows, and WSL2.
