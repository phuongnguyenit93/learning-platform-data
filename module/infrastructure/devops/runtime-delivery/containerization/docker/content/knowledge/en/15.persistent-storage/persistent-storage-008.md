# Ownership, UID/GID, and Data Read/Write Permissions

An application runs fine when writing to a temporary directory inside a container, yet after mounting a volume at `/data`, it reports `Permission denied`. You update the Dockerfile to `USER 10001` and the error persists; rerunning as root lets writes succeed, yet new files on a bind mount end up owned by an unwanted account on the host. In another environment, the application can read files but cannot create or delete new files in the same directory.

To resolve these situations, you must understand that **Docker does not replace the filesystem's permission checks**. On Linux, the kernel checks process identity, **UID** (user ID), **GID** (group ID), supplementary groups, mode bits, ACLs, mounts, and other security mechanisms. Containers provide an isolated runtime, whereas volumes/bind mounts bring data with its own lifecycle into that environment. Changing `USER` in an image does not automatically change the owner of data already stored on a volume.

This lesson belongs to the **Persistent Storage** chapter of the Docker module. Its goal is to manage ownership, read/write permissions, and safe data sharing across Docker Engine, Dockerfiles, and Compose, especially during deployments or container replacements.

## Learning Objectives

After this lesson, you will be able to:

1. Read and explain UID/GID, `rwx` permissions, owner/group/others, `umask`, directory permissions, and supplementary groups.
2. Understand the relationship between `USER` in a Dockerfile, `docker run --user`, Compose `user`, and file ownership on mounts.
3. Distinguish file permissions across image layers, writable layers, named volumes, and bind mounts.
4. Prepare a named volume so unprivileged containers can write data while restricting access from unrelated users.
5. Use `chown`, `chmod`, `--chown`, `--group-add`, setgid directories, and, when necessary, POSIX ACLs in a controlled manner.
6. Recognize the impact of Docker Desktop, rootless mode, `userns-remap`, SELinux, and remote/NFS storage on permissions.
7. Investigate `Permission denied`, `Read-only file system`, and related errors without resorting to root or `chmod -R 777`.
8. Design data restoration workflows that preserve required UID/GID and permissions after backups or migrations.

## 1. UID/GID Are Numeric Identities; Names Only Help Humans Read

Linux associates every process with a security identity consisting of a **UID**, a **primary GID**, and optional **supplementary GIDs**. Files and directories in the filesystem typically have an owning UID/GID alongside mode bits and, depending on the filesystem, ACLs or security metadata.

Example commands inside a Linux container:

```bash
id
id -u
id -g
id -G
ls -ln /data
stat -c '%u:%g %a %n' /data
```

Meanings:

| Command | What can you inspect? |
| --- | --- |
| `id` | Process UID, primary GID, and supplementary groups |
| `id -u` | Effective UID in the command's context |
| `id -g` | Primary GID |
| `id -G` | All GIDs the process belongs to |
| `ls -l` | Permissions and owner/group names if resolvable |
| `ls -ln` | Permissions and **numeric UID/GID**, avoiding name confusion |
| `stat -c '%u:%g %a %n'` | Numeric UID, GID, and octal mode on Linux/GNU or supported tools |

Names like `appuser`, `postgres`, or `www-data` are looked up from user databases in the active environment; two systems can use the **same UID with different names**, or the same name with different UIDs. When the kernel enforces standard Unix permissions, **numeric values and namespace mappings** matter more than displayed names.

### UID Mismatch Example

On a Linux host, `/srv/app-data` is owned by `1000:1000` with mode `0750`. A container running as `10001:10001` mounting this directory at `/data` usually cannot write there without a matching supplementary group, ACL, or adjusted permissions. Creating a user named `appuser` inside the image **does not make the host transfer file ownership** to UID 10001.

Conversely, when two independent containers share the same volume and both use UID 10001, they can access the data as the same Unix identity, even if their image usernames differ. Account for this when sharing volumes between services requiring separation of privileges.

```mermaid
flowchart TB
    P["Process in container<br/>UID + GID + supplementary groups"] --> K["Kernel and access control mechanisms"]
    M["Path /data/file.txt<br/>owner UID, group GID, mode, ACL"] --> K
    N["Mount: volume/bind/ro<br/>namespace mapping, SELinux..."] --> K
    K --> D{"Operation allowed?"}
    D -->|"Yes"| W["read / write / create / delete"]
    D -->|"No"| E["EACCES / EPERM / EROFS ..."]
```

## 2. `rwx` Permissions on Files Differ From `rwx` Permissions on Directories

A filesystem object has three traditional permission classes:

- **Owner (`u`)**: permissions of the file's owner.
- **Group (`g`)**: permissions applied if the process belongs to the file's owning group, subject to relevant ACL rules.
- **Others (`o`)**: permissions for processes not in either class above.

For regular files:

| Permission | Symbol | Primary meaning |
| --- | --- | --- |
| Read | `r` | Read file contents |
| Write | `w` | Write or modify file contents |
| Execute | `x` | Execute file when format and policy permit |

For directories, the same symbols carry different meanings:

| Directory permission | Primary meaning |
| --- | --- |
| `r` | List entry names in the directory |
| `w` | Add, delete, or rename entries; usually requires **`x` as well** |
| `x` | Traverse directory / access entries by name when permitted on the entry |
| `r+x` | List and access entries by name |
| `w+x` | Create/delete/rename entries, unless restricted by sticky bit or similar |

Example:

```text
drwxr-x---  appuser appgroup  /data
-rw-r-----  appuser appgroup  /data/report.txt
```

- `/data` is a directory with mode `0750`: owner has full rights, group can list and traverse, others cannot enter.
- `report.txt` has mode `0640`: owner can read/write, group can only read, others have no access.
- A user in the group can **read** the file, yet normally **cannot create new files in `/data`** because the group lacks `w` on the directory.
- To read `/data/report.txt`, the process also needs traverse (`x`) permission on every ancestor directory involved.

### Why Does Deleting a File Require Directory Permissions?

Suppose a file is `-rw-r--r--`, while its parent directory is `drwx------` writable only by the owner. Another user who can read the file **cannot delete or rename it inside that directory**. Conversely, a user with `w+x` on the directory may be able to unlink the file entry **even without write permission on the file's contents**, unless a sticky bit or other protection applies.

When debugging, always inspect **the file, its containing directory, and parent directories**, not just the `ls -l` line of the final file.

### Converting Numeric Modes

| Mode | Typical effect |
| --- | --- |
| `0644` | File: owner read/write, group/others read |
| `0660` | File: owner and group read/write, others none |
| `0755` | Directory/program: owner full, group/others read and traverse/execute |
| `0750` | Directory: owner full, group read/traverse, others none |
| `0770` | Directory: owner and group full, others none |
| `2770` | Like `0770`, plus **setgid on directory** so new files usually inherit the directory's GID |

Never use `0777` as a default fix: it grants write access to every identity able to reach the path, increasing the risk of tampering or data destruction.

## 3. `USER` in Dockerfiles and `--user` When Running Containers

A Dockerfile can specify the default user for subsequent build steps and the runtime process:

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
CMD ["sh", "-c", "id && sleep 3600"]
```

`USER 10001:10001` means subsequent `RUN` instructions and the default runtime process run with that identity unless overridden. Using numeric UID/GID reduces dependency on how usernames are defined.

You can override the user at runtime:

```bash
docker run --rm --user 10002:10002 alpine:3.21 id
docker run --rm -u 10002:10002 alpine:3.21 id
```

Both use numeric UID/GID at runtime; a numeric user does not strictly need an entry in the image's `/etc/passwd` for the process to start, though some applications require username lookups, a home directory, or a shell and thus still need an account entry configured.

**`--user` changes the process's identity, not the ownership of files already residing on a volume.** If the mount directory only permits UID 10001 to write, running as `10002:10002` will not fix those permissions.

### Supplementary Groups

In some cases, a process runs as UID 10002 while gaining write access via a shared group GID 10001:

```bash
docker run --rm --user 10002:10002 \
  --group-add 10001 alpine:3.21 id
```

Compose provides the matching `group_add` attribute. Setting a group via `USER uid:gid` or `--user uid:gid` does not automatically grant all supplementary groups you might expect. Verify with `id -G` instead of assuming from the username.

### Can Root Always Write?

You cannot assume so unconditionally. In many default Linux setups, container root retains capabilities allowing it to bypass standard DAC checks; this explains why rerunning as root can mask permission bugs. Yet root can still be blocked by **read-only mounts**, user namespaces, SELinux/AppArmor, remote filesystems, capability drops, and runtime configurations.

Running an application as root solely to dodge `Permission denied` increases risk. The sustainable fix is provisioning proper data permissions for the application user.

## 4. Permissions on Image Layers, Writable Layers, Named Volumes, and Bind Mounts

Docker merges read-only image layers with a writable container layer to present a unified root filesystem. When a volume/bind mount attaches to a path, the mount's content is exposed at that path with a lifecycle independent of the writable layer.

| Where data resides | Where ownership/mode comes from | Consequence when container is removed |
| --- | --- | --- |
| Files packaged in image | Dockerfile, `COPY --chown`, `RUN chown/chmod`, base image | Image keeps original files without runtime changes |
| New files in container writable layer | Process user creating file, mode/umask, and filesystem | Usually lost when container is removed |
| **Named volume** | Existing volume content, driver, initialization, and subsequent edits | Volume is independent, can attach to other containers |
| **Bind mount** | Filesystem and metadata of path **on Docker daemon host** | Data persists with host path, not the container |
| **tmpfs** | Mount permissions/options and writing process | Data is not persistent after mount/container stops |

### New Named Volumes Can Receive Existing Image Data

For Docker-managed volumes, mounting an **empty volume** onto an image directory containing files/directories causes Docker by default to **copy existing contents into the volume**. If the volume already contains data, its contents obscure the underlying image files.

The `volume-nocopy` option disables auto-copying initial contents into the volume. This is helpful when you want the volume to start empty, though you must provision contents and permissions before the app uses it.

**Consequence:** adding `RUN chown -R 10001:10001 /data` to a Dockerfile and rebuilding **does not fix ownership on an existing named volume** that already holds data. The volume keeps its own metadata. Likewise, a bind mount at `/data` obscures the `/data` directory prepared in the image.

### Mounts Are Not the Container's Writable Layer

You can recreate a container to upgrade the image while keeping the same named volume holding files. Recreating does not automatically update file owner/group to match a new `USER` or image version. That is why **data permissions must be managed as part of deployment and migration procedures**, not solely by tweaking the Dockerfile.

## 5. Safe Practice: Two UIDs Sharing One Named Volume by GID

This lab uses a **named volume** and does not require running `chown` on any host system directory. You need Docker Engine or Docker Desktop running Linux containers and ability to pull `alpine:3.21` if absent. Commands use Bash/WSL syntax; on PowerShell, enter commands on single lines.

**Scope:** creates only the `uid-gid-lab` volume and temporary Alpine containers. If a volume with that name already exists and holds data to keep, switch to another test name **across all commands**. These commands simulate Unix filesystem permissions on a local volume; behavior on special volume drivers or NFS may differ.

### Step 1 – Create Volume and Shared Directory

```bash
docker volume create uid-gid-lab

docker run --rm \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    mkdir -p /data/shared
    chown 10001:10001 /data/shared
    chmod 2770 /data/shared
    ls -ldn /data/shared
  '
```

Here the container defaults to root specifically to **provision permissions** in the lab, not to run an everyday application. Output should look close to:

```text
drwxrws---    2 10001    10001 ... /data/shared
```

`2770` grants owner and group read/write/traverse; other users cannot enter the directory. The `s` in the group position indicates the **setgid bit** on the directory.

### Step 2 – UID 10001 Writes a File With GID 10001

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    umask 0002
    printf "created by uid=10001\n" > /data/shared/message.txt
    id
    ls -ln /data/shared/message.txt
  '
```

The non-root app writes successfully because it owns the directory. With `umask 0002`, regular files created by the process normally get mode `0664` (barring other constraints), allowing the group to write as well.

### Step 3 – Another UID Sharing the Same GID

```bash
docker run --rm --user 10002:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    umask 0002
    cat /data/shared/message.txt
    printf "created by uid=10002\n" > /data/shared/second.txt
    ls -ln /data/shared
  '
```

Even though the process has UID 10002, it belongs to GID 10001 and therefore has group rights on `/data/shared`. New files normally inherit GID 10001 thanks to the setgid directory. **Setgid alone does not guarantee new files are group-writable:** `umask` or ACLs still govern the created mode.

### Step 4 – Unrelated UID/GID Is Denied

```bash
docker run --rm --user 10003:10003 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    if printf "should fail\n" > /data/shared/denied.txt; then
      echo "UNEXPECTED: write succeeded"
      exit 1
    else
      echo "Expected: no write permission for uid=10003"
    fi
  '
```

With the volume driver and Unix DAC working as expected, a process outside the owner/group is denied. A shell `Permission denied` line may print before `Expected`; that is expected evidence from the experiment, not a bug to "fix" with `chmod 777`.

### Step 5 – Data Remains After Removing Temporary Containers

The containers in the four steps above used `--rm` and were deleted, yet the **named volume** persists. Verify:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c 'cat /data/shared/message.txt; cat /data/shared/second.txt'

docker volume inspect uid-gid-lab
```

Takeaway: permissions and data belong to the **volume**, not the lifecycle of a temporary container. Changing the runtime UID alone does not turn new files into image data.

### Step 6 – Clean Up the Lab Volume Intentionally

Only when sure you have finished the lab and no longer need the created files:

```bash
docker volume rm uid-gid-lab
```

If another container uses the volume, Docker may refuse removal. Do not run `docker volume prune` or `docker compose down -v` globally without checking what data must be kept. **Deleting a volume deletes data**, unlike merely stopping a container.

## 6. Bind Mounts: Host and Container UID/GIDs Meet

A bind mount maps an existing directory/file **on the Docker daemon host** into the container. On standard Linux Docker Engine **without user namespace remapping**, process UID/GID maps directly to host file UID/GID, so a container running as UID 10001 creates files whose host owner shows up as numeric 10001.

### Dedicated Practice on Linux/WSL

Assuming you run native Linux Docker Engine, have write rights in your working directory, and understand host mounts. Create a **new lab directory**:

```bash
mkdir -p ./bind-ownership-lab

docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$(pwd)/bind-ownership-lab,target=/data" \
  alpine:3.21 sh -c '
    id
    printf "bind mount example\n" > /data/from-container.txt
    ls -ln /data/from-container.txt
  '

ls -ln ./bind-ownership-lab/from-container.txt
```

On native Linux Docker Engine without remapping and with appropriate host permissions, passing `$(id -u):$(id -g)` normally ensures created files belong to the host terminal user/group.

**Do not assume this test works identically on every platform:**

- On Docker Desktop for macOS/Windows, the host filesystem is shared through a virtualization/file-sharing layer; presented permissions can differ from native Linux.
- With a remote Docker daemon, `$(pwd)` is a path on the **CLI machine**, whereas a bind mount requires a path existing on the **daemon host**. Those two machines do not necessarily share a filesystem.
- With rootless Docker or `userns-remap`, UID/GID are **remapped** between container and host. Passing your host UID as above may not produce the ownership you expect.
- On NFS, SMB, or volume plugins, server/driver policies can override behavior; `chown` operations may be restricted.

When using PowerShell, adapt `$(id -u)`/`$(pwd)` syntax and path notation for your environment. Practice with the named volume in Section 5 first before modifying host data.

### Host Directories Should Not Have Permissions Changed Arbitrarily

If the host has `/srv/database-data`, running:

```bash
sudo chown -R 10001:10001 /srv/database-data
```

**is not a default fix**. It alters ownership across the entire live data tree, can break other services, takes long on large disks, and can conflict with ACLs or network filesystem mappings. Only perform it after a migration plan, backup, confirmed right UID/GID, and exact scope.

In development, reasonable alternatives include running containers with the host UID/GID, using ACLs/shared groups, or storing stateful data in a named volume instead of a bind mount.

## 7. Preparing Ownership in the Dockerfile: Right, but Not Enough

Setting an unprivileged user right in the image is good practice to reduce attack surface. Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0750 /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 --chmod=0555 app.sh /usr/local/bin/app.sh

USER 10001:10001
CMD ["/usr/local/bin/app.sh"]
```

This example targets Alpine Linux and requires an executable `app.sh` in the build context. Explanation:

- `addgroup`/`adduser` creates the account entry for the Linux environment inside the image.
- `chown` and `chmod` prepare directories **inside the image filesystem**.
- `COPY --chown` sets UID/GID for copied files; `--chmod` sets modes per Dockerfile frontend support.
- `USER` ensures the default runtime process runs as UID/GID 10001 instead of root.

Yet at deployment:

```bash
docker run --rm \
  --mount type=volume,source=production-data,target=/var/lib/app \
  app-image:version
```

**mounting a volume at `/var/lib/app` obscures the image's directory**. If `production-data` already exists with different owner/mode, changing `chown` in the Dockerfile and rebuilding **does not fix ownership on the old volume**.

Therefore, separate two phases:

1. **Build secure images:** create users and set permissions for paths and artifacts belonging to the image.
2. **Provision runtime data:** create/initialize volumes or host paths with proper UID/GID, mode, and ACLs, and verify before the app writes.

Do not permanently leave `USER root` just to bypass data provisioning.

## 8. Docker Compose: A Provisioning Step Followed by Running Unprivileged

In Compose, `user` sets the service's running user and `group_add` adds supplementary groups. Volumes are declared separately and exist outside container lifecycles unless deleted.

Example `compose.yaml` **for lab use**, using a setup service to configure permissions before the app service writes to a named volume:

```yaml
services:
  prepare-storage:
    image: alpine:3.21
    user: "0:0"
    command:
      - sh
      - -c
      - |
        mkdir -p /data/work
        chown 10001:10001 /data/work
        chmod 2770 /data/work
    volumes:
      - app-data:/data

  app:
    image: alpine:3.21
    user: "10001:10001"
    depends_on:
      prepare-storage:
        condition: service_completed_successfully
    command:
      - sh
      - -c
      - |
        umask 0002
        printf 'application started\n' >> /data/work/events.log
        cat /data/work/events.log
    volumes:
      - app-data:/data

volumes:
  app-data:
```

With Docker Compose versions supporting `service_completed_successfully`:

```bash
docker compose config
docker compose up app
docker compose logs app
```

- `prepare-storage` runs as root **once in the startup chain** to create the directory and set permissions. In production, coordinate provisioning properly with your infrastructure instead of letting an everyday service routinely alter data ownership.
- `app` runs as UID/GID 10001 and writes to the prepared directory.
- `depends_on.condition: service_completed_successfully` ensures the preparation job finishes successfully before starting the dependent service on supported Compose versions.
- Volume `app-data` is managed by Docker; recreating the `app` container does not remove volume data.

When finishing the lab:

```bash
docker compose down
```

Do not add `-v` if you want to keep the volume. `docker compose down -v` can remove declared project named volumes along with their contents. Verify the project and context before cleaning up resources.

### Why Not Start the App as Root and Run `chown -R` Every Time?

In production, running `chown -R` across millions of files can be slow, alter metadata broadly, cause race conditions across replicas, and overwrite ownership of data intentionally owned by other users. A **scoped** migration/provisioning job is usually safer.

If an application truly needs elevated privileges at startup, limit its actions and drop privileges to an unprivileged user immediately afterward. Carefully audit the entrypoint, shutdown signals, and remaining capabilities; do not treat root-by-default scripts as optimal.

## 9. Sharing Data via Groups: Setgid, Umask, and ACLs

When two services with different UIDs must read/write the same data, granting access through a **shared GID** is usually cleaner than `chmod 777`.

Directory example:

```bash
chown 10001:2000 /data/shared
chmod 2770 /data/shared
```

Meaning:

- UID 10001 owns the directory.
- Group 2000 has read/write/traverse permissions.
- Setgid on the directory causes new files/subdirectories inside to normally inherit GID 2000.
- Every process writing via the group must have GID 2000 as its primary or supplementary group.

At container runtime:

```bash
docker run --rm --user 10002:10002 \
  --group-add 2000 \
  --mount type=volume,source=shared-data,target=/data \
  alpine:3.21 id
```

This illustrative command only inspects identity; for actual writes, `shared-data` must exist and carry appropriate ownership/mode. Never assume creating a volume named `shared-data` gives it mode `2770`.

### `umask` and New Files

When a process creates a regular file with typical requested mode `0666` or a directory with `0777`, `umask` masks out bits from those permissions:

| `umask` | Typical new file mode | Typical new directory mode |
| --- | --- | --- |
| `0022` | `0644` | `0755` |
| `0002` | `0664` | `0775` |
| `0077` | `0600` | `0700` |

This is the common model for normal files/directories; programs can pass more restrictive modes, and filesystems/ACLs can alter outcomes. **A setgid directory controls inherited GID, not group-write bits.** For multiple users to write files, both a shared group and write-granting mode/ACL are needed.

Where POSIX ACLs are available, you can configure **default ACLs** on a directory so new entries inherit appropriate rights. Tools like `getfacl`/`setfacl` are not necessarily installed in minimal Alpine images; ACLs also depend on the filesystem and mount options. When debugging, run `getfacl` if supported on the host and look for a `+` sign in `ls -l` (when shown).

### Avoid Broad Permissions on Sensitive Data

Do not share a common group across mutually untrusted services unless strictly needed. A shared GID is a **trust domain for data access**, not an isolation barrier. Separate volumes/paths and apply least privilege per service.

## 10. Other Protection Layers: Read-Only Mounts, SELinux, and User Namespaces

Unix permissions are not the only deciding layer. A user with `w` mode bits can still be blocked by mount options or security policies.

### Read-Only Mounts Differ From `chmod`

```bash
docker run --rm \
  --mount type=volume,source=uid-gid-lab,target=/data,readonly \
  alpine:3.21 sh -c 'echo test > /data/new.txt'
```

This command can fail with `Read-only file system` if the volume exists and is mounted read-only. Even if the owner is root or mode is `0777`, a `readonly` mount blocks writes through that mount.

A container's root filesystem can also run with `--read-only`, while separately mounted volumes/tmpfs remain writable if configured:

```bash
docker run --rm --read-only --tmpfs /tmp \
  alpine:3.21 sh -c 'echo transient > /tmp/note.txt; cat /tmp/note.txt'
```

tmpfs data in that example is not persistent. `--read-only` is a strong hardening choice, though writable paths must be explicitly designed.

### SELinux/AppArmor and Labels

On Linux hosts enforcing SELinux, bind mounts may need appropriate **security labels** in addition to UID/GID/mode. Some Docker setups use `:z` (shared) or `:Z` (private) on bind mounts in supported syntaxes. Relabeling alters security labels on host paths, so **never casually relabel system directories or production data**.

AppArmor and other LSM policies can also restrict actions permitted by mode bits. If Unix permissions look correct yet access is denied, inspect host security/audit logs via authorized procedures rather than widening `chmod`.

### Rootless and `userns-remap`

With **`userns-remap`**, UIDs/GIDs inside the container map to a shifted ID range on the host. With **rootless Docker**, the daemon and containers run in a non-root setup with UID/GID mapping rules distinct from `userns-remap`.

Consequence: UID 0 or UID 10001 viewed from inside the container **is not necessarily the same numeric UID on the host**. A bind mount owned by a host user can appear with a different owner inside the container. This matters greatly when fixing host permissions or migrating volumes across daemons.

**Do not disable user namespaces, run `--privileged`, or mount the Docker socket just to troubleshoot file permissions.** First understand the active mapping. On Linux, administrators can inspect `/proc/self/uid_map` and `gid_map` in an authorized environment to understand the mapping.

## 11. Layer-by-Layer Diagnosis of `Permission denied`

When an application fails to write data, a reliable workflow is **identifying exactly who writes, where they write, and which layer blocks them**.

```mermaid
flowchart TD
    A["App cannot read/write /data/..."] --> B["Identify container, path, and failing command"]
    B --> C["docker inspect: user + mount"]
    C --> D{"Readonly mount?"}
    D -->|"Yes"| E["Update mount config if authorized"]
    D -->|"No"| F["id, ls -ln, stat, parent directory permissions"]
    F --> G{"UID/GID/groups and mode/ACL match?"}
    G -->|"No"| H["Provision ownership/ACL or adjust runtime user safely"]
    G -->|"Yes"| I["Check SELinux, userns, NFS/SMB, quota, disk"]
    H --> J["Test writing a small file as the exact app user"]
    I --> J
    J --> K["Verify data and permissions after recreate"]
```

### Step 1 – Inspect Container and Mount Configuration

```bash
docker ps -a

docker inspect CONTAINER \
  --format 'user={{.Config.User}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Check `Destination` (in container), `Source` (host/volume), `Type`, and `RW`. This is especially vital because the same `/data` path could be a named volume, bind mount, or unmounted contrary to expectation.

### Step 2 – Check Identity and Permissions at the Exact Path

If the container is running and includes an appropriate shell:

```bash
docker exec CONTAINER id

docker exec CONTAINER sh -c '
  ls -ldn /data
  ls -ldn /data/work
  ls -ln /data/work 2>/dev/null || true
'
```

To check the real process, remember `docker exec` defaults to the container's configured user, whereas the application itself might drop privileges to a different UID. Where needed, inspect process state with valid tools in the environment. Do not blindly assume `docker exec id` always matches every worker subprocess UID.

If authorized and testing a specific UID:

```bash
docker exec --user 10001:10001 CONTAINER \
  sh -c 'id; test -w /data/work && echo writable'
```

`test -w` is a quick check, yet actual file creation/writing also depends on ACLs, mounts, quotas, and other policies. Test writing a small temporary file **at an authorized path** and remove it safely if verification is needed.

### Step 3 – Identify the Error and Remediation Path

| Symptom | Common possibilities | Right check / fix |
| --- | --- | --- |
| `Permission denied` creating a file | Missing `w+x` on target directory or missing `x` on an ancestor | `id`, `ls -ldn`, `stat`, groups, and ACLs |
| Can read file, cannot create new file | File has `r`, directory lacks write right | Check **directory** mode |
| Can create file, another user cannot edit | File created with `umask 0022`, lacks group-write | Shared group + `umask`/default ACL |
| Files in bind mount have unexpected owner | Host UID/GID differs from container, rootless mapping, or Docker Desktop | Check numeric UIDs and actual mapping |
| Works as root, fails as non-root | Data not provisioned for app UID/GID | Scoped ownership/mode fix; avoid long-term root |
| `Read-only file system` | Mount or rootfs is read-only | `docker inspect .Mounts`, `--read-only`, filesystem state |
| `Operation not permitted` on `chown` | Missing capability/ownership, NFS root-squash, userns, or driver policy | Check storage backend and host privileges |
| Mode `0770` still cannot write | Wrong effective GID, blocked by ACL/SELinux, mapping, or readonly mount | `id -G`, ACLs, audit logs, and mount options |
| Writes succeed then vanish on deploy | Written to writable layer instead of volume, wrong volume name, or wrong mount | `docker inspect .Mounts`, Compose project/volume, and paths |
| `No space left on device` | Capacity/inodes/quota or storage limit reached | Check storage metrics/backend; not a chmod issue |
| Only one replica can write | Different UID/GID, volume driver, host/node, or mount topology | Compare each node and volume sharing design |

**Never assume a write failure is automatically a permissions bug.** If the error is `ENOENT`, `ENOSPC`, `EROFS`, quota exhaustion, or a network filesystem error, the solution is completely different.

## 12. Backup, Restore, and Migration Must Care About Ownership

Persistent data must outlive containers, yet copying file bytes alone is insufficient if the application relies on specific ownership, permissions, ACLs, or extended attributes.

A backup/restore workflow must answer:

1. **Which data source?** Named volume, bind mount, database files, object storage, or external service?
2. **What consistency level is needed?** Databases typically require app-native backups or consistent snapshots rather than raw `tar` during writes.
3. **Are UID/GIDs preserved?** New environments can use different numeric IDs, especially under user namespaces/rootless mode.
4. **Are ACLs, xattrs, and SELinux labels preserved/restored properly?** Not all archive tools or target filesystems support them identically.
5. **Who will read/write after restore?** Test using the application's actual UID/GID, not just root.
6. **How to roll back?** Reverting to an older image does not automatically revert migrated schemas, data, or ownership.

### Example Post-Restore Verification

Suppose volume `restored-data` was restored via a separate workflow:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=restored-data,target=/data \
  alpine:3.21 sh -c '
    id
    ls -ldn /data
    test -r /data && echo "directory readable"
  '
```

Continue checking the actually required files/directories and perform a safe write test. Do not immediately run `chown -R` across a restored volume if preserving multi-service ownership or forensic evidence matters.

### Risks of Migrating Volumes Between Hosts

On a direct Linux host, files might carry numeric UID 10001. On another host using userns remapping, NFS, or different ACLs, the same number might not grant the desired access. Thus, migration plans must specify **identity mapping rules** and verify permissions post-restore.

## 13. Security and Operational Best Practices

Data read/write permissions are not merely for fixing bugs; they are part of container security architecture.

- **Run workloads as unprivileged users** whenever possible. Do not default to root merely for easy chowning.
- **Grant least privilege per volume/path**: read-only consumers get `readonly` mounts; writers get access only to their target directory, not the entire filesystem.
- **Prefer controlled shared groups** for workloads that must share data; separate GIDs/volumes across distinct trust groups.
- **Avoid indiscriminate `chmod 777` and `chown -R`**. Modify only exact files/directories knowing the intended owner and host impact.
- **Never mount the Docker socket into an application container** to "fix permissions"; control of the Docker daemon grants sweeping privileges.
- **Protect backups and volumes** with access controls, encryption, retention, and restore tests matching data sensitivity.
- **Set resource limits and monitor I/O errors**. A write failure can stem from disk/inode exhaustion rather than wrong UIDs.
- **Control changes during deployment**: a new image user, runtime GID, volume name, mount path, SELinux label, and user namespace can all alter access outcomes.

A solid architecture cleanly separates **a read-only image containing software**, **properly permissioned volumes holding persistent state**, and **an unprivileged runtime user**. Use Dockerfile/BuildKit to set ownership for image files; use Docker Compose to manage mounts/users/groups; and provision, back up, and restore data independently in operations.

## 14. Common Misconceptions

| Statement | True or false? | Reason |
| --- | --- | --- |
| "Container username matches host username, so bind mount reads will definitely work." | **False** | Permissions rely on UID/GID/mappings and metadata, not just names |
| "`USER 10001` automatically chowns the volume to 10001." | **False** | `USER` changes process identity, not existing ownership on volumes |
| "`COPY --chown` fixes permissions of data inside an existing named volume." | **False** | It sets ownership on files copied into the image at build time |
| "Stopping or removing a container always deletes its named volume." | **False** | Named volumes have independent lifecycles unless explicitly deleted |
| "Having write permission on a file is enough to create new files in the directory." | **False** | Creating files depends on permissions of the target and ancestor directories |
| "`chmod 2770` guarantees all new files automatically get group-write." | **False** | Setgid inherits group; mode still depends on `umask`/ACLs |
| "Root inside a container can always edit any bind mount." | **False** | Mounts, namespaces, SELinux, and backends can block writes |
| "`--read-only` blocks writing to all volumes." | **False** | Separately mounted writable volumes can still allow writes |
| "A numeric UID/GID always maps identically on every Docker host." | **False** | Rootless/userns and backends/OSes can differ |
| "`docker compose down -v` only removes containers." | **False** | It can remove volumes and project data |
| "`Permission denied` is always fixed by `chmod 777`." | **False** | Errors can stem from mode, ACLs, SELinux, mounts, userns, or backend config |

## 15. Self-Check Questions and Exercises

**Exercise 1 – Directory permissions.** `/data/report.txt` has mode `0664` and group 10001. `/data` has mode `0750` and group 10001. Can a process with GID 10001 read the file? Can it create `/data/new.txt`? Why?

**Exercise 2 – Using `USER`.** The Dockerfile sets `USER 10001:10001`. An old volume mounted at `/data` is owned by `0:0` with mode `0755`. The app cannot create files. Describe how to provision proper permissions without switching the app to root.

**Exercise 3 – Same group, still cannot write file.** Shared directory mode `2770` belongs to group 2000. User A creates a file with mode `0644`. User B in group 2000 cannot edit it. Why? How should `umask` or ACLs be applied?

**Exercise 4 – Host bind mount.** Laptop user has UID 1000; container runs as UID 10001. Host directory is writable only by owner UID 1000. Predict the outcome on unremapped native Linux Docker Engine and give two reasonable fixes.

**Exercise 5 – Recreating container.** An old service running UID 1000 wrote data into a named volume. The new image version runs UID 10001 and hits `Permission denied`. Why is rebuilding with `COPY --chown=10001` insufficient? What should the migration procedure do?

**Exercise 6 – Right mode, still denied.** Both file and directory modes allow writes for the UID/GID, yet the host enforces SELinux and the bind mount comes from a restricted path. What else should you check before touching chmod?

**Exercise 7 – Resource cleanup.** Compare the impact on named volume data between `docker rm`, `docker volume rm`, `docker compose down`, and `docker compose down -v`.

**Exercise 8 – Error triage.** An application reports `Read-only file system` rather than `Permission denied`. Why are `chown`/`chmod` not the first step? Which Docker settings should you inspect?

### Guided Answers

1. It can read the file thanks to group `r` and `x` on the directory; it cannot create new files because the group lacks `w` on the `0750` directory.
2. Provision the volume: create a subdirectory owned by `10001:10001` with appropriately restricted mode, or configure managed groups/ACLs; verify before the app starts.
3. Setgid inherits the GID, yet file mode `0644` omits group-write. Configure `umask 0002` when creating files if suitable, or use default ACLs; avoid opening permissions to others.
4. UID 10001 normally cannot write to a `0755` directory owned by UID 1000. In dev you can run with the host UID, or grant scoped group/ACL/permissions to the service; account for userns/Desktop on other setups.
5. Old volume permissions exist separately from the image. Back up first, map UID/GIDs, perform a controlled ownership/ACL migration, and verify post-deploy.
6. Check SELinux labels/audit logs, mount context, and LSM policies; avoid relabeling host paths indiscriminately.
7. Removing containers normally leaves named volumes intact; `volume rm` deletes the volume; `compose down` keeps volumes by default; `compose down -v` can delete declared named volumes and container-attached anonymous volumes.
8. Inspect `.Mounts[].RW`, `readonly` mounts, `--read-only`, or filesystem/storage backend status; mode bits cannot override a read-only mount policy.

## References

- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycle, mounts obscuring files, and populating data in empty volumes.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mounts and interaction with the host filesystem.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `USER`, `COPY --chown`, `COPY --chmod`.
- [Docker Docs – UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/): mapping differences in rootless and `userns-remap`.
- [Docker Docs – Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `user`, `group_add`, and mount configuration.

## Conclusion

**Container data ownership and access permissions depend on process identity, filesystem metadata, and how data is mounted**, not merely on usernames or a single `USER` line in a Dockerfile. With named volumes, data and ownership live outside the container lifecycle; with bind mounts, they also depend on the Docker daemon host and UID/GID mapping mechanisms.

When troubleshooting, observe with `id`, `ls -ln`, `stat`, and `docker inspect`, check permissions on both directories and files, then examine mounts, ACLs, SELinux, and user namespaces. Provision permissions via needed UID/GIDs or shared groups, run workloads unprivileged, avoid `chmod 777`, and verify after recreate/restore. That is the foundation for storing persistent Docker data correctly, securely, and sustainably.
