# Checking Ownership, UID, GID, and Process Write Permissions

In the **Volumes and Data** chapter, a classic Docker Compose failure is: the container is running, the volume is mounted, yet the application cannot write logs, create files, or fails with `Permission denied` when initializing the database. The root cause is usually not the `volumes` syntax, but **the process identity (UID, GID, supplementary groups) and the actual ownership and permissions of the mounted directory or file**.

Especially when running containers as a non-root user to reduce privilege, you must be able to answer:

1. **Which UID/GID is the actual process running as?**
2. **Where is the path the application writes to mounted from: image layer, named volume, or bind mount?**
3. **Which UID/GID currently owns the file/directory, and what are its mode and ACLs?**
4. **Does the process have permission to traverse parent directories, create files, open existing files, or rename/delete files?**
5. **Are additional restrictions active, such as read-only mounts, user namespaces, SELinux, NFS, or host policies?**

This lesson focuses on **inspecting before changing permissions**, then builds a Docker Compose lab with a named volume and two services: one that initializes permissions in a controlled way, and one that writes data using an unprivileged UID/GID. You will actively test permissions under different users/groups, inspect mount details via Docker Engine, and distinguish issues on named volumes from bind mounts. These skills are essential for multi-container stacks with persistent volumes, secrets, healthchecks, and reproducible integration tests.

## 1. Volume Permissions Are Still Filesystem Permissions

Docker volumes do not bypass operating system access controls. In Linux containers, file read/write access is normally governed by **discretionary access control (DAC)** based on UID, GID, mode bits, and potentially ACLs, alongside other security layers.

A process writing to `/data/app/events.log` must be allowed to **traverse all parent directories** and have appropriate permissions on the target file. When the file does not exist yet, the process needs **write and traverse** permissions on the directory that will hold the new file.

~~~mermaid
flowchart TD
    P["Process in container<br/>UID, GID, supplementary groups"]
    M["Docker mount<br/>named volume / bind mount"]
    F["File or directory inside mount<br/>owner UID:GID, mode, ACL"]
    P --> C{"Is the mount read-only?"}
    C -->|"Yes"| RO["Cannot write through mount"]
    C -->|"No"| D{"Parent directory permissions<br/>and target permissions?"}
    M --> F
    F --> D
    D -->|"Sufficient"| W["Writable unless blocked by another layer"]
    D -->|"Insufficient"| E["Permission denied"]
~~~

**Distinguish file permissions from mount permissions:** a directory showing `drwxrwxrwx` still cannot be written to if the mount is attached `read_only`; conversely, an `rw` mount does not grant write access if DAC/ACLs deny it.

### Do Not Look Only at Usernames

Linux checks permissions primarily by **numeric IDs**. Names like `app`, `node`, or `postgres` are just mappings in `/etc/passwd`/`/etc/group` inside the inspected environment. Two containers can both have a user named `app` with different UIDs, or share UID `10001` despite having different usernames.

| Term | Example | Role |
| --- | --- | --- |
| UID (*user ID*) | `10001` | Numeric identity of the user owning a process/file. |
| GID (*group ID*) | `10001` | Primary group ID of a process or owning group of a file. |
| Supplementary groups | `10001,2000` | Additional groups the process belongs to, which can grant access via group bits/ACLs. |
| File owner | `10001:10001` | UID and GID recorded in filesystem metadata. |
| File mode | `664`, `644` | Owner/group/other permissions for a file. |
| Directory mode | `2770`, `755` | Directory permissions; the setgid bit has extra behavior for files created inside. |
| Compose service `user` | `user: "10001:10001"` | UID/GID used to start the container process; **does not auto-chown mounts**. |

**Crucial rule:** `user: "10001:10001"` changes *who runs the process*, not *who owns* files already present in a named volume or on the host.

## 2. Reading `ls -l`, `stat`, `id`, and r/w/x Permissions

On Linux, `ls -l` may print:

~~~text
drwxrws--- 2 10001 10001 4096 ... shared
-rw-rw-r-- 1 10001 10001   16 ... events.log
~~~

When using `ls -ln`, owner/group columns display **numeric UID/GIDs** rather than names. On directory `shared`, the `s` in the group execute slot shows the **setgid** bit is enabled; it causes new files/subdirectories created inside to normally inherit the directory's GID.

| Character/bit | For regular files | For directories |
| --- | --- | --- |
| `r` | Read file contents | List entry names in directory (usually also needs `x` to view metadata). |
| `w` | Modify/write file contents if opened for writing | Add/delete/rename entries in directory when paired with `x`. |
| `x` | Execute file if content/format is valid | **Traverse** directory and access entries inside according to their permissions. |
| Owner | Applies when effective UID matches owner UID | Applies similarly. |
| Group | Applies when primary GID or supplementary group matches | Applies similarly. |
| Other | Applies when neither owner nor matching group | Applies similarly. |

Examples:

- `644` on a file: owner can read/write; group and other are read-only.
- `664` on a file: owner and group can read/write; other is read-only.
- `755` on a directory: owner can read/write/traverse; group and other can read/list/traverse, **cannot** create new files.
- `770` on a directory: owner and group can read/write/traverse; other has no access.
- `2770` on a directory: same as `770` plus **setgid bit**, useful for data needing a shared GID.

A file `events.log` with mode `644` can deny **appending** by a member of the same group even if its parent directory is `2770`. Write permission on a directory **does not override** permissions on an existing file. Conversely, deleting or renaming a file is typically governed by permissions on the directory holding the entry, not just the file's own mode; flags like sticky bit and ACLs can also affect this.

### Essential Inspection Commands

Inside a running container:

~~~bash
id
id -u
id -g
id -G
umask
ls -ldn /data /data/shared
ls -ln /data/shared
stat -c '%u:%g %a %n' /data/shared
~~~

Explanation:

- `id` shows the UID, primary GID, and supplementary groups of the process running the command.
- `id -u`, `id -g`, and `id -G` output numeric values, avoiding reliance on user/group names in the image.
- `umask` shows the default permission mask when the process creates files/directories.
- `ls -ldn` inspects permissions of **the directory itself**, not its contents; `ls -ln` lets you compare numeric owner/group of files inside.
- `stat -c` shows UID:GID, mode, and path; flag syntax can differ between minimal images and GNU tools, so fall back to `ls -ln` if an image lacks the expected `stat` format.

Note: `docker compose exec service id` spawns a **new exec process** in the container. It normally uses the container's default user, yet if the application switches users after startup, the application process's identity can differ. When diagnosing, check the **actual writing process**, not just the interactive test shell's user.

## 3. Named Volumes, Bind Mounts, and Writable Layers Have Different Ownership Behavior

In Compose, three storage configurations are commonly seen:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - app_data:/data
      - ./config:/app/config:ro

volumes:
  app_data: {}
~~~

`app_data:/data` is a Docker-managed named volume; `./config:/app/config:ro` is a read-only bind mount pointing to a host path. Although both appear under service `volumes`, their permission and source-path management differ.

| Where data lives | Who manages the source path? | Permissions to check | Effect of container recreation |
| --- | --- | --- | --- |
| Container writable layer | Docker/container filesystem | File owner/mode inside container filesystem | Lost when container is removed/recreated. |
| Named volume `app_data` | Docker Engine (on daemon host/VM) | Actual UID/GID and mode inside the volume | Normally preserved and reattached on `up`. |
| Bind mount `./host-data:/data` | Operator-managed host path | Host permissions/ACLs, UID/GID mapping with container | Host data remains across container recreation. |
| Volume or bind mount `:ro` | Follows respective source, but mounted read-only in container | Check `RW`/mount options before DAC | Cannot write through mount even if owner/mode allow it. |

### Why Can an Image Still Get "Permission denied" After `RUN chown`?

If a Dockerfile contains:

~~~dockerfile
RUN mkdir -p /data && chown -R 10001:10001 /data
USER 10001:10001
~~~

and at runtime a volume or bind mount is attached to `/data`, the contents and metadata from the image path **can be masked by the mount's contents and metadata**. In particular, bind mounts use host files/directories and are never automatically chowned just because the image chowned `/data`.

For **a new, empty named volume**, Docker may copy initial contents and metadata from the image's mount path into the volume in some cases; this behavior is also affected by `volume.nocopy` and how the volume was created. Never rely on implicit copying to guarantee proper permissions across every run or once the volume already contains data. Always **inspect and explicitly initialize permissions**, especially when changing images or UIDs.

## 4. Lab: Named Volume with a Permission-Init Step and Unprivileged Worker

The lab uses two services:

- `init-permissions` runs once as root **solely to prepare a subdirectory inside the named volume**: creates `/data/shared`, chowns `10001:10001`, and chmods `2770`. This service does not stay running long-term.
- `writer` runs with `user: "10001:10001"`, writes to `/data/shared/events.log`, and keeps running for `exec` exercises. Data resides in named volume `app_data`.

The goal is to **grant write access only at the specific path that needs it**, rather than turning the whole volume or host into `777`. This lab uses Docker Engine with Linux containers and Docker Compose CLI v2.

### 4.1. Create Configuration

Create an empty directory, e.g. `compose-permissions-lab`, containing `compose.yaml`:

~~~yaml
name: permissions-lab

services:
  init-permissions:
    image: alpine:3.20
    user: "0:0"
    command:
      - sh
      - -c
      - |
        mkdir -p /data/shared
        chown 10001:10001 /data/shared
        chmod 2770 /data/shared
        echo "permissions initialized"
    volumes:
      - app_data:/data
    restart: "no"

  writer:
    image: alpine:3.20
    user: "10001:10001"
    depends_on:
      init-permissions:
        condition: service_completed_successfully
    command:
      - sh
      - -c
      - |
        umask 0002
        echo "writer ready" >> /data/shared/events.log
        exec tail -f /dev/null
    volumes:
      - app_data:/data

volumes:
  app_data: {}
~~~

`depends_on.condition: service_completed_successfully` requires the permission-prep step to exit cleanly before starting `writer` on Compose versions supporting that condition. With Alpine, `mkdir`, `chown`, `chmod`, `id`, and `ls` are available from BusyBox. `tail -f /dev/null` keeps the practice process running; it is not a production workload.

**Intended permissions:**

| Path/object | UID:GID | Mode | Explanation |
| --- | --- | --- | --- |
| `/data` (named volume root) | May be `0:0` depending on volume state | May be `755` | Writer only needs traverse access to reach the subdirectory. |
| `/data/shared` | `10001:10001` | `2770` | Owner and group members can create files; others cannot traverse. |
| New `events.log` created by writer | `10001:10001` | Typically `664` with `umask 0002` | Owner and group can append; others cannot write. |

Actual results depend on pre-existing data, default ACLs/mount policies, and platform. Therefore, the next step **reads the real state** rather than relying purely on YAML expectations.

### 4.2. Run and Inspect Initial State

In the lab directory:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d writer
docker compose ps -a
docker compose logs --tail=30 init-permissions
docker compose logs --tail=30 writer
~~~

`up -d writer` pulls in its dependency `init-permissions`, waiting for init to exit 0 before starting `writer`. `ps -a` should show `init-permissions` exited cleanly and `writer` running. If init fails, check logs first; do not start `writer` against an unprepared mount and then patch it with `chmod 777`.

`docker compose config` only parses the model; it does **not** prove filesystem permissions. If you pass a different project name via `-p` or `COMPOSE_PROJECT_NAME`, the named volume name also changes; verify which project you are operating on before deleting or chowning data.

### 4.3. Inspect Process User, Owner, and Mode Inside the Mount

~~~bash
docker compose exec writer id
docker compose exec writer id -u
docker compose exec writer id -g
docker compose exec writer id -G
docker compose exec writer sh -c 'ls -ldn /data /data/shared; ls -ln /data/shared; stat -c "%u:%g %a %n" /data/shared /data/shared/events.log'
~~~

In a fresh lab setup, expected results:

- `id -u` is `10001`, `id -g` is `10001`.
- `/data/shared` is owned by `10001:10001`, mode `2770`.
- `events.log` is owned by `10001:10001`; mode is normally `664` after the process sets `umask 0002`.
- `/data` may be owned by root, yet `writer` can still traverse it if actual permissions allow.

**What to compare:** the **process** UID/GID against the owner/group of the **file and every parent directory**. Running only `ls -l /data` lists inner files while overlooking permissions on `/data` itself; use `ls -ldn` to inspect the directory directly.

### 4.4. Test Writing with the Matching UID/GID

~~~bash
docker compose exec writer sh -c 'echo "write by owner" >> /data/shared/events.log'
docker compose exec writer sh -c 'cat /data/shared/events.log'
~~~

With matching directory and file permissions, appending succeeds. This is an **actual write test**—far more reliable than running `test -w` or eyeing a `w` bit without considering parent directories, ACLs, or read-only mounts.

An application might have permission to append to an existing file yet fail to create a new file, or create new files yet fail to overwrite an old file. Always test the **exact operation the application performs**: create file, open for write, append, truncate, rename, delete, or create directory.

## 5. Extended Lab: Different UID, Same GID, and Completely Different Identity

To distinguish owner/group/other permissions, run a **one-off container** from service `writer` overriding the user. `docker compose run --rm --no-deps` does not change the running `writer` container's UID/GID; it starts a separate container sharing the service's volume configuration and removes it when finished.

### 5.1. Different UID and GID: Expected Denial

~~~bash
docker compose run --rm --no-deps --user "10002:10002" writer sh -c 'id; echo "outsider write" >> /data/shared/events.log'
~~~

This is an **intentional failure test**. UID `10002` does not match owner `10001`, GID `10002` does not match group `10001`, and directory mode `2770` denies traversal to `other`. Thus the shell should return `Permission denied` and a non-zero exit code.

Do not "fix" this by setting the whole directory to `777`; this error demonstrates identity-based access control. Before modifying permissions in a real application, verify whether that process is even supposed to access that directory.

### 5.2. Different UID, Matching GID: Writable via Group Permissions

~~~bash
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'id; echo "group write" >> /data/shared/events.log'
~~~

With directory `2770` and `events.log` mode `664` as expected, UID `10002` with primary GID `10001` can traverse the directory and write to the file via **group permissions**. If this still fails, **do not trust predicted modes**: check `stat` on the file to verify it is truly `664`, whether ACLs or mount policies apply, and whether init completed.

Read back the data from `writer`:

~~~bash
docker compose exec writer sh -c 'ls -ln /data/shared/events.log; cat /data/shared/events.log'
~~~

### 5.3. Distinguishing Directory Permissions from File Permissions

Suppose an existing file accidentally has mode `644`, while the directory remains `2770`. A member of group `10001` can **create a new file** in the directory, yet cannot **append to the old file**. Test this in the lab:

~~~bash
docker compose exec writer chmod 644 /data/shared/events.log
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'echo "group create" > /data/shared/group-created.txt'
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'echo "group append" >> /data/shared/events.log'
~~~

Creating the new file should succeed; appending to the `644` `events.log` should be denied. This proves **chowning/chmodding only the directory does not necessarily fix write access for existing data files**.

Restore the file's mode for subsequent tests:

~~~bash
docker compose exec writer chmod 664 /data/shared/events.log
~~~

**Note on setgid:** the `2` bit in `2770` causes new files to normally inherit the **directory's GID**; it **does not automatically grant group-write on new files**. Umask/default ACLs still control creation mode. In the standalone `run` above, if `10002:10001` creates a file under default umask `0022`, the file may get mode `644` even though it belongs to group `10001`. To share write access across multiple processes, align **group ownership, umask, and permissions on existing files**.

## 6. Inspecting the Named Volume at the Docker Engine Level

The previous steps inspected inside the container; now confirm `/data` is truly a **named volume** rather than the image's writable layer.

~~~bash
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker volume inspect permissions-lab_app_data
docker compose ps -q writer
~~~

Without overriding the project name, Compose typically names the volume `permissions-lab_app_data`. In `docker volume inspect`, look at `Name`, `Driver`, `Mountpoint`, and `Labels`. On Docker Desktop, `Mountpoint` may live inside the Linux VM; do not edit volume files via a guessed host path.

Using the real container ID returned by `docker compose ps -q writer`:

~~~bash
docker container inspect <WRITER_CONTAINER_ID>
~~~

In the inspect JSON, check:

| Field | Meaning |
| --- | --- |
| `Config.User` | User configured to create the container, e.g. `10001:10001`. |
| `Mounts[].Type` | `volume` or `bind`. |
| `Mounts[].Name` | Docker named volume name when `Type=volume`. |
| `Mounts[].Source` | Mount source used by the daemon. |
| `Mounts[].Destination` | Mount point inside the container, e.g. `/data`. |
| `Mounts[].RW` | Whether the mount is attached writable from Docker's perspective. |
| `HostConfig.Binds` or `HostConfig.Mounts` | Bind/mount configuration depending on how the container was created. |

`<WRITER_CONTAINER_ID>` is a **placeholder**: substitute the real ID from `ps -q`, never paste it literally into the shell. `RW: true` only indicates the mount **is not attached read-only at the Docker layer**; it does not guarantee the application's UID/GID can write files inside.

### Why Filter Volumes by Label/Project?

A single Docker Engine can hold volumes from many stacks sharing the logical name `app_data`. Project prefixes and Compose labels verify you are inspecting the right resource. If you change `name:`, `-p`, or `COMPOSE_PROJECT_NAME`, Compose may use a differently named volume and the app may appear to "lose data". Always confirm the actual volume name before deleting, changing ownership, or restoring data.

## 7. Bind Mounts: Same Numeric UID/GID, Different Host Permissions

Switching from a named volume to a bind mount is a major change. Suppose a service has:

~~~yaml
services:
  writer:
    image: alpine:3.20
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./host-data
        target: /data
~~~

In this variant, `./host-data` is a path on the **Docker daemon host** (or mapped from the user's machine by Docker Desktop), no longer a Docker-managed named volume.

### Linux Engine: Host Numeric UID Usually Matters Greatly

Suppose on Linux, the host directory is:

~~~text
drwxr-xr-x 2 root root ... host-data
~~~

A container process with UID `10001` typically cannot create files in a root-owned `755` directory, because only the owner can write. `user: "10001:10001"` does not change the host path's owner.

Inspect host and container separately:

~~~bash
ls -ldn ./host-data
~~~

~~~bash
docker compose exec writer sh -c 'id; ls -ldn /data; stat -c "%u:%g %a %n" /data'
~~~

**Never run permission changes on a system directory or a folder with real data you have not checked.** On a Linux host, if it is a **dedicated lab directory** and policy permits, a controlled option is adjusting owner/group/mode *only on the target directory needing writes* for the chosen user, such as `chown 10001:10001` and `chmod 2770`. Host `chown` generally requires administrative privileges and can affect other users/apps reading those files. Never carelessly run `chown -R` across an entire repository or live database directory.

### Docker Desktop, Windows, macOS, Rootless, and User Namespaces

Do not assume every platform represents owners and modes identically to native Linux Engine:

- **Docker Desktop on macOS/Windows**: bind mounts pass through a file-sharing layer between the host OS and Docker's Linux VM. `chown`/`chmod` inside the container may be emulated, mapped, or constrained depending on filesystem and settings; host share permissions still matter.
- **Rootless Docker Engine**: the daemon and containers use user namespaces; a UID visible inside the container may not equal the same UID on the host.
- **User namespace remapping**: container UIDs map to shifted host UIDs; owner `10001` in the container does not necessarily correspond to UID `10001` on the host filesystem.
- **SELinux** (on certain Linux distributions): mounts can be denied even when chmod/chown look right, due to security labels. Some bind mounts support `:z`/`:Z` suffixes for relabeling in suitable contexts; **never apply them blindly** to shared or system directories.
- **NFS/CIFS and remote mounts**: permissions are also affected by server-side ACLs, ID mapping, `root_squash`, mount options, and identities recognized by the remote server.

If you suspect UID/GID mapping or SELinux issues, check Docker context, filesystem type, mounts, and host/daemon policies rather than only changing file modes.

## 8. `user`, `group_add`, Dockerfile `USER`, and Supplementary Groups

This line in Compose:

~~~yaml
services:
  writer:
    image: example/app:1.0
    user: "10001:10001"
~~~

sets the user for the service process. It can override the `USER` declared in the image's Dockerfile. If `user` is omitted from Compose, the image may define its own non-root user; if the image specifies none, the container normally defaults to root inside its container namespace.

**`group_add`** is useful when a process needs access via a **supplementary group**:

~~~yaml
services:
  writer:
    image: example/app:1.0
    user: "10002:10002"
    group_add:
      - "10001"
~~~

Here UID is `10002` and primary GID is `10002`, yet the process is also a member of group `10001`. If `/data/shared` has group owner `10001` and appropriate group permissions, the process can write even though its UID differs from the owner.

You can check `id -G` inside the container to verify supplementary groups. However, **`group_add` does not chown/chmod files**, does not override read-only mounts, and does not bypass ACLs or host policies. For shared directories, permissions must be designed consistently across all authorized writers.

### Why Not Fix Permissions Permanently with `user: "0:0"`?

Running a service as root can bypass certain DAC checks when the process has matching capabilities, yet it does not fix wrong ownership, does not bypass layers like read-only mounts, NFS `root_squash`, or SELinux, and increases security impact if the application is compromised.

For real applications:

1. Pick a stable unprivileged UID/GID for the process.
2. Identify paths that **genuinely need write access** and grant appropriate ownership/ACLs.
3. Use a scoped init/permission-migration step when needed rather than running the main process as root permanently.
4. Re-verify identity, owner, and mode in the target deployment environment.
5. Keep volumes and secrets that do not require writes read-only whenever possible.

## 9. Umask, Setgid, and Pre-Existing Files Determine Long-Term Writability

The lab intentionally uses `chmod 2770 /data/shared` and `umask 0002`:

~~~text
Directory /data/shared: owner=10001, group=10001, mode=2770
New file:               owner=creating process UID, group usually=10001,
                        mode usually=0664 if process creates with 0666 and umask=0002
~~~

Distinguish three factors:

- **Ownership** (UID/GID) determines whether owner or group bits apply.
- **Mode/ACL** determines r/w/x permissions.
- **Umask** only masks default permissions at file/directory creation time; it **does not retroactively change existing files**.

A process can override its own umask, and an application can explicitly create files with mode `0600` regardless of umask. Therefore, sharing a group is not enough if two services must update the same file: you must also inspect the mode of files the application creates. For datasets like databases, letting arbitrary processes write to the same directory is unsafe anyway; permissions might allow it, yet **concurrent writes** will still corrupt data if unsupported by the engine.

### Why Did Init Only `chown` the Directory Instead of `chown -R`?

In the lab, `init-permissions` only changes owner/mode on `/data/shared`. That suffices for `writer` to create new files on an empty volume; later, if the volume holds pre-existing files with wrong owners, changing only the directory **does not fix ownership of existing files**.

For a volume that already has data:

1. List files/directories with their actual numeric UID/GIDs.
2. Check the image documentation for its default user, data migration path, and permission requirements.
3. If ownership changes are needed, schedule application downtime/backups and apply changes strictly scoped to the target path.
4. Avoid unconditional `chmod -R 777` or `chown -R` on production data; they can expose sensitive files, break ownership expected by another service, or cause outages.
5. After fixing, re-run a write test **as the actual application identity**, not just as root.

## 10. Distinguishing `Permission denied` from `Read-only file system`

This configuration:

~~~yaml
services:
  viewer:
    image: alpine:3.20
    volumes:
      - app_data:/data:ro

volumes:
  app_data: {}
~~~

mounts named volume `app_data` at `/data` **read-only**. Even if a file's owner/mode permits writes for the process UID, writing through that mount fails with `Read-only file system` or an equivalent error.

Similarly:

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    volumes:
      - app_data:/data
volumes:
  app_data: {}
~~~

`read_only: true` sets the container's root filesystem to read-only; the **separate mount** `app_data:/data` can still remain writable if `:ro` is omitted and filesystem permissions allow. This is a strong pattern for least-privilege containers: read-only root filesystem, with explicitly mounted paths for required writes.

| Error/outcome | First cause worth checking |
| --- | --- |
| `Permission denied` / `EACCES` | UID/GID, mode, parent directory permissions, ACL, SELinux, host mapping. |
| `Read-only file system` / `EROFS` | `:ro` mount, `read_only` service setting, or read-only source filesystem. |
| `No such file or directory` | Target path or parent directory missing; wrong mount. |
| `No space left on device` | Disk space, inodes, or quota exhausted—not a DAC error. |
| `Operation not permitted` | Ownership, capabilities, user namespace, LSM, or mount policy forbidding the operation. |

**Never use `chmod 777` as a reflex.** Mode `777` cannot fix a read-only mount, SELinux label, NFS server permissions, wrong path, or full disk—while dangerously over-exposing permissions.

## 11. Secrets, Configs, and Healthchecks Do Not Guarantee Writability

A real-world stack may combine:

- **Named volumes** for persistent writable DB/cache data.
- **Read-only bind mounts** for configuration files.
- **Secrets** for tokens/passwords delivered as files.
- **Healthchecks** to observe whether the application process is responsive.

Illustrative structural example:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app_db
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This is an **illustrative example** combining storage types, not an extension of the Alpine lab above. The official PostgreSQL image has its own UID and data-initialization logic, and its documented data-directory permission requirements must be preserved. Never blindly `chown` `/var/lib/postgresql/data` to UID `10001` just because the lab used that UID; determine the proper UID/GID from the **actual database process** and image/platform policy.

Secret files should normally be readable, never modified by the application. If an app fails to read a secret, check the secret path, read permissions, and delivery mechanism—**do not alter database volume write permissions to solve the wrong problem**. A healthy healthcheck only reflects the chosen probe; a passing `pg_isready` does not prove every backup, log, or upload path of the application is writable.

In Compose, `$$POSTGRES_USER` inside the healthcheck passes a literal `$` to the container shell instead of interpolating from the host environment. Variable escaping is also distinct from mount file permissions.

## 12. Container Lifecycle vs. Volume Permission/Data Lifecycle

Once `writer` in the lab has written data:

~~~bash
docker compose exec writer sh -c 'cat /data/shared/events.log'
docker compose down
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker compose up -d writer
docker compose exec writer sh -c 'ls -ln /data/shared; cat /data/shared/events.log'
~~~

Regular `docker compose down` removes project-managed containers and networks, while **retaining named volume** `app_data`. Consequently, data and ownership/mode inside the volume remain. The next `up` creates a new container (new container ID), while reattaching the old volume.

Also remember:

- `docker compose stop` stops containers while keeping both containers and volumes.
- `docker compose start` restarts existing containers without creating a new volume.
- `docker compose up` can recreate containers to apply image/config changes without resetting named volumes.
- `docker compose down --volumes` **deletes declared named volumes and associated anonymous volumes**; this can cause irreversible data loss.
- `docker compose rm` affects selected containers only; it does not wipe all data.
- Changing project name or volume name can point the app to **a different volume**, even though the old volume remains on the Engine.
- Wrong ownership or modes **persist across container recreations**, because permissions reside in volume data rather than on the container name.

**Operational lesson:** when a permission error appears after an image upgrade, never rush to run `down --volumes` to "clean up". Check the new image's UID/GID, existing volume layout, migration needs, and backup/rollback plan.

## 13. Practical Diagnostic Workflow

A sequence that narrows down the cause without reckless permission changes:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 writer
docker compose exec writer id
docker compose exec writer sh -c 'ls -ldn /data /data/shared; ls -ln /data/shared'
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker volume inspect permissions-lab_app_data
~~~

Next, run a write test **on the exact path the application needs** using the same user as the application process. If the app writes to `/data/shared/events.log`, test appending to that file rather than merely touching a file in `/tmp`.

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Service using `user: "10001:10001"` cannot create files | Directory owned by root mode `755`; user lacks write access | Check `id`, `ls -ldn`, `stat`; set proper owner/mode on the writable directory. |
| Can create new files but cannot append to old file | Old file mode `644` / different owner | Check permissions on the **file**, not just directory; consider group/ACL. |
| Different UID in same GID still cannot write | File lacks group-write or directory lacks group-x | Check file mode and every parent directory; check `id -G`. |
| One service can write, another cannot | Different UID/GID or supplementary groups | Compare `user`, `group_add`, image `USER`, and volume metadata. |
| Even running as root fails to write | `:ro` mount, RO filesystem, SELinux, NFS `root_squash`, or other policy | Check `Mounts[].RW`, filesystem, labels, and logs. |
| Built with `chown`, yet still fails at runtime | Volume/bind mount masks image path | `docker container inspect` to see mount source; inspect runtime owner. |
| Bind mount fails on Linux while named volume works | Host permissions incompatible with container UID | Check host `ls -ldn`, userns/rootless, and modes/ACLs. |
| Bind mount permissions differ between Linux and Docker Desktop | Host/VM file-sharing and UID-mapping layer | Check platform and Docker settings; avoid applying Linux commands mechanically. |
| After image upgrade, DB fails with permission error | Process UID/GID or startup flow changed in new image | Check new image requirements; back up and plan permission migration. |
| New container still has the same error | Volume data and ownership persist across recreation | Inspect mounted volume and old file owners; recreating containers does not re-chown volumes. |
| Data "lost" after changing `-p` | Mounting a new project's volume | Compare volume names, labels, and Compose config; do not delete old volume. |
| `Read-only file system` even with `777` files | Mount is `:ro` or root filesystem is read-only | Check Compose, `docker inspect`, and mount paths. |
| `No space left on device` | Disk/inodes/quota exhausted | Check storage; `chmod` will not help. |
| Cannot read secret | Secret read permissions or mount mismatch | Check secret path/mode per delivery mechanism; never print secret contents. |

### Check the Actual Application Process, Not Just the `exec` Shell

An application may drop privileges after startup or spawn worker subprocesses under another UID. When `docker compose exec app id` returns UID A while logs report errors from process UID B, chowning for UID A may not fix the error.

On Linux containers with appropriate tools, inspect running processes and PIDs with `ps` or built-in monitoring tools to verify the identity of the process actually opening the path. For very minimal images, use an approved debug container or permitted tooling, avoiding installing extra packages into production containers when safer observation options exist.

## 14. Practice Exercises and Self-Assessment

**Exercise 1 — Reading Numeric Permissions.** In the lab, after `up -d writer`, use `id`, `ls -ldn`, and `stat` to record the worker's UID/GID, the owner/group of `/data/shared` and `events.log`, and their modes. Explain why you must look at **numeric** UID/GIDs rather than only usernames.

**Exercise 2 — Owner Writes, Other Denied.** Run an append from `writer` (UID `10001`) and an append via a one-off container with UID:GID `10002:10002`. Predict the outcomes before running, then verify against modes `2770` and `664`.

**Exercise 3 — Group-Write.** Run an append with UID:GID `10002:10001`. Why can a user whose UID differs from the owner still write? Try changing the file mode to `644`, creating a new file as the group, then appending to the old file. Does the difference come from directory permissions or file permissions?

**Exercise 4 — Umask and Setgid.** Directory `shared` has mode `2770`, yet a new file has mode `644`. Explain the independent roles of setgid and umask. How can processes in the same group collaborate without opening `other` permissions?

**Exercise 5 — Named Volume vs. Bind Mount.** Replace `writer`'s logical volume with a bind mount to a host lab directory. Before testing, inspect the host directory's owner/mode. Why does `user: "10001:10001"` not guarantee the path is writable? Describe the difference between Linux Engine and Docker Desktop.

**Exercise 6 — Read-Only.** Add a service reading the same named volume with `:ro`. Predict what happens when trying `echo x > /data/shared/new.txt` even if filesystem UID/GID and mode appear sufficient. Why cannot `chmod 777` fix the result?

**Exercise 7 — Production Scenario.** A new PostgreSQL image runs as a different UID than before. A volume holds critical data from the old version; the new container reports `permission denied`. Propose an inspection order and a backup-backed change plan without blind `chown -R` or `down --volumes`.

**Exercise 8 — Recreating Containers.** Run `docker compose down` then `docker compose up -d writer`. Compare `events.log` contents and owner/mode before and after; explain why they persist even though the container ID changed.

**Exercise 9 — Security and Supplementary Groups.** Compare two fixes: running the app as root versus adding supplementary group `10001` via `group_add` with minimal group permissions. When is group access more appropriate? What limitations of `group_add` still remain?

**Exercise 10 — Error Classification.** For `Permission denied`, `Read-only file system`, and `No space left on device`, list the fields/attributes to inspect first. Why should you never apply the same permission command to all three?

**Passing criteria:** you know how to retrieve a process's real UID/GID/groups; read file and directory ownership/modes; distinguish create, append, and traverse permissions; configure `user`, `group_add`, and appropriate init steps; inspect named volumes/bind mounts including `Mounts[].RW`; avoid running as root or mode `777` as default fixes; and preserve data when upgrading images or recreating containers.

## Key Takeaway

**Write access on a Docker volume depends on process identity, owner UID:GID, mode/ACLs, and mount state—not merely on declaring `volumes` in Compose.** When a service fails to write data, inspect **process `id`, `ls -ldn`/`stat` on the path, mount type, and read-only flags**, then run a write test matching the exact operation the application needs. With named volumes, permissions and data persist across container recreations; with bind mounts, host permissions and UID/GID mapping become even more critical. The sustainable practice is using stable UID/GIDs, granting least-privilege permissions on the exact directories needed, safeguarding persistent data, and changing ownership only after fully understanding the impact on the application and sharing services.
