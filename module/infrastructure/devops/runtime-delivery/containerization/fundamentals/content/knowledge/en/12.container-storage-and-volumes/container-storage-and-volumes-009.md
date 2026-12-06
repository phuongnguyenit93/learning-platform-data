# Read/Write Permissions, UID/GID, and Permission Denied Errors with Mounts

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, containers often run as a non-privileged user and write data to mounts managed by the host or Docker. A mount may be attached to the exact right path, yet the application still encounters **Permission denied** errors because the process UID/GID does not match the data's owner/group, mode bits disallow the operation, or host security policies block access.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on how Linux checks access permissions, how UID/GID inside the container relate to the host, and how to diagnose errors when using bind mounts, named volumes, or tmpfs.

After this lesson, learners can:

- Explain UID, GID, owner, group, and mode bits in access control.
- Distinguish directory permissions from file permissions.
- Understand why a username inside a container does not determine permissions on the host.
- Diagnose permission denied errors with bind mounts, named volumes, and tmpfs.
- Recognize the impact of rootless Docker, user namespace remapping, and Docker Desktop.
- Use `chown`, `chmod`, ACLs, and mount options intentionally.
- Design permission initialization for volumes without granting broader root privileges than necessary.

## 1. Why does a mount succeed yet the application still cannot write?

Mounting handles bringing a filesystem or path from the host into the container's namespace. It does not automatically grant read/write permissions to the user running the application.

For example, the host has a directory:

~~~bash
mkdir -p /srv/app-data
sudo chown root:root /srv/app-data
sudo chmod 0755 /srv/app-data
~~~

The container runs as UID `10001`:

~~~bash
docker run --rm --user 10001:10001 --mount type=bind,src=/srv/app-data,dst=/data alpine:3.20 sh -c 'touch /data/test.txt'
~~~

The mount can be created successfully, yet the `touch` operation fails because the directory belongs to root and only the owner has write permission. Group and others only have read/traverse permissions on the directory.

Key takeaway: **Docker mounting does not mean Docker changes the owner or permissions of the source data**. The kernel still enforces filesystem and user namespace access permissions.

## 2. UID, GID, and how Linux checks permissions

Linux uses numeric identifiers rather than user names to enforce access control at the kernel level:

- **UID (User Identifier):** identifier of the user owning a process or file.
- **GID (Group Identifier):** identifier of the primary group of a process or file.
- **Supplementary groups:** additional groups of which the process is a member.
- **File owner/group:** UID and GID stored in inode metadata.

Names like `root`, `app`, `www-data`, or `postgres` are how the system displays numeric UID/GID via user/group databases, typically `/etc/passwd` and `/etc/group`. Two environments may use different names for the same UID/GID; conversely, the same username can carry different UIDs.

Example:

~~~bash
id
id app
id 10001
~~~

The `id` command reports the UID, primary GID, and supplementary groups of the current or specified user.

Inside a container:

~~~bash
docker run --rm --user 10001:10002 alpine:3.20 id
~~~

The process runs with UID `10001` and primary GID `10002`. Even if the image lacks a corresponding username, the kernel can still enforce permissions by numeric IDs; however, applications that look up usernames, home directories, or user info may require a corresponding entry in `/etc/passwd`.

## 3. Owner, group, and mode bits

Each file or directory has an owner, group, and set of access permissions. You can inspect them with:

~~~bash
ls -ln /srv/app-data
stat -c '%u:%g %a %n' /srv/app-data
~~~

The `-n` option displays numeric UID/GID. This is a useful way to compare permissions between host and container without being misled by different user names.

### Three permission groups

Mode bits divide permissions into three groups:

- **u (user/owner):** owner of the file.
- **g (group):** processes belonging to the file's group.
- **o (others):** all remaining users.

Each group can have:

- **r (read):** read file contents; for directories, list entry names.
- **w (write):** modify file contents; for directories, create, delete, or rename entries when combined with execute permission.
- **x (execute):** run executable files; for directories, traverse through and access entries by path.

### Directory permissions differ from file permissions

For files:

- Read permission allows reading contents.
- Write permission allows modifying contents.
- Execute permission allows executing the file if format and policy permit.

For directories:

- Read allows listing entry names.
- Write allows creating or deleting entries, though accessing them usually also requires execute.
- Execute allows traversing the directory and accessing files inside if relevant permissions allow.

Therefore, to create a new file in `/data`, a process normally needs write and execute permissions on the `/data` directory. To modify an existing file, a process needs appropriate permissions on the file itself; to delete a file, permissions on the parent directory are the deciding factor, subject to sticky bits and ACLs.

### Common mode examples

| Mode | Meaning |
|---|---|
| `0755` | Owner read/write/execute; group and others read/execute |
| `0750` | Owner full permissions; group read/execute; others no permissions |
| `0700` | Only owner has full permissions |
| `0770` | Owner and group have full permissions |
| `0644` | Owner read/write; group and others read-only |
| `0660` | Owner and group read/write |
| `1777` | Any user can create files; sticky bit restricts deleting/renaming other users' files |

Do not use `chmod 777` as a default workaround. It grants write access to every user and can allow an unrelated process to modify or replace data.

## 4. Umask and permissions of newly created files

When a program creates a file or directory, requested permissions are affected by **umask**. Umask masks out certain permissions from the requested mode.

Check umask:

~~~bash
umask
~~~

For example, with umask `0022`, files are normally created from base mode `0666` down to `0644`; directories are normally created from `0777` down to `0755`. Actual results also depend on the creating program and the mode it passes to the syscall.

You can set umask when running commands:

~~~bash
umask 0007
mkdir -p /data
touch /data/example.txt
~~~

Umask does not alter permissions of existing files and does not change owner/group. If an application needs files with a shared group, design appropriate owner, group, setgid directory, or ACLs.

## 5. Bind mounts: host permissions apply to container processes

A bind mount maps a specific path from the host into the container:

~~~bash
docker run --rm --mount type=bind,src=/srv/app-data,dst=/data myapp:1.0
~~~

On standard Linux Docker Engine, container processes access the inodes of the mounted host path. The kernel checks UID/GID and permissions according to the effective identity of the process after accounting for user namespace mapping.

A username inside the container does not change ownership on the host. If the container has user `app` with UID `10001`, while the host directory belongs to UID `1000`, the kernel compares the actual numeric IDs and permissions, not the string `app` against host account names.

### Inspecting permissions on both sides

On the host:

~~~bash
stat -c '%u:%g %a %n' /srv/app-data
~~~

Inside the container:

~~~bash
docker run --rm --mount type=bind,src=/srv/app-data,dst=/data alpine:3.20 sh -c 'id; stat -c "%u:%g %a %n" /data'
~~~

With Linux Docker Engine and user namespace remapping disabled, numeric UID/GID typically look identical on both sides. When rootless mode or user namespace remapping is enabled, mapping can cause IDs inside the container to differ from the IDs seen by the host.

### Source directory must have appropriate permissions

If the application runs as UID `10001` and needs to write to a bind mount, you can prepare the host directory with matching UID/GID:

~~~bash
sudo chown 10001:10001 /srv/app-data
sudo chmod 0750 /srv/app-data
~~~

Or if multiple processes sharing a group need to write:

~~~bash
sudo chown 10001:2000 /srv/app-data
sudo chmod 2770 /srv/app-data
~~~

The setgid bit on a directory causes new files/directories to typically inherit the parent directory's group on standard Linux systems. The application and collaborating processes still need group `2000` in their supplementary groups or primary GID.

Do not arbitrarily change ownership of a host directory if it holds data managed by another user or service. Before running `chown`, verify the source path, contents, backup policy, and the user that truly needs access.

## 6. Named volumes: Docker-managed data, yet permissions are still Linux permissions

Named volumes have a lifecycle independent of the container:

~~~bash
docker volume create app-data
docker run -d --name app --mount type=volume,src=app-data,dst=/var/lib/app myapp:1.0
~~~

Docker manages where the volume is stored, but file permissions inside the volume still affect container processes. A named volume does not automatically make every user able to write.

### New volumes and contents in the image

When attaching an empty volume to a directory that already has data in the image, Docker by default can copy the initial contents of that directory into the volume. This mechanism is commonly called copy-up. You can disable copy behavior using the `volume-nocopy` option when appropriate.

Example:

~~~bash
docker run --rm --mount type=volume,src=app-data,dst=/var/lib/app,volume-nocopy myapp:1.0
~~~

Do not rely on copy-up to fix permissions on an already existing volume. A volume with prior data keeps that data's metadata; Docker does not automatically change ownership every time a container is created.

### Inspecting volumes

~~~bash
docker volume inspect app-data
docker inspect --format '{{json .Mounts}}' app
~~~

These commands display volume and container mount details. Actual mount paths can vary between Linux Docker Engine, Docker Desktop, and volume drivers.

## 7. Tmpfs: mount permissions and process permissions

Tmpfs provides a temporary in-memory filesystem in the host or VM environment. You can set owner, group, and mode at mount time:

~~~bash
docker run --rm --user 10001:10001 --tmpfs /tmp/app:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 myapp:1.0
~~~

In this example:

- The process runs as UID/GID `10001`.
- Tmpfs is mounted at `/tmp/app`.
- The tmpfs root has owner `10001:10001`.
- Mode `0700` grants access only to the owner.
- Size is limited to 64 MiB.

If tmpfs has owner `root` and mode `0700` while the process runs as UID `10001`, the application cannot create files. When encountering errors, check both mount options and the user running the application.

Tmpfs is not persistent storage. Data disappears when the mount or container ends according to its lifecycle. Furthermore, tmpfs data consumes host/VM memory and can be affected by container memory limits.

## 8. Running as a non-privileged user and preparing permissions in the Dockerfile

A Dockerfile should create application directories needing writes and set owner/mode before switching to a non-privileged user:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp && install -d -o 10001 -g 10001 -m 0700 /tmp/myapp

ENV HOME=/home/myapp
ENV TMPDIR=/tmp/myapp

RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

Application code is kept read-only for the runtime user, while data is written into dedicated directories. At deployment, you can mount a volume onto `/var/lib/myapp` and tmpfs onto `/tmp/myapp`.

If the image has a named user/group, you can use:

~~~dockerfile
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid 10001 --create-home app
USER app
~~~

User creation syntax depends on the distro. Alpine uses `adduser`/`addgroup` with different options than Debian. For portability, numeric UID/GID can be used in `USER`, though check whether the application requires a username or home directory.

## 9. Rootless Docker and user namespace remapping

In the default Linux Docker Engine configuration, UID/GID inside the container can correspond directly to UID/GID on the host. However, two mechanisms change that relationship.

### User namespace remapping

User namespaces allow mapping UID/GID inside a container to a different ID range on the host. For example, a UID in the container may be mapped to a subuid/subgid of the account managing the daemon.

Consequences:

- A root process inside the container is not necessarily root on the host.
- Files created by the container on a bind mount may show ownership by a high or different UID on the host.
- Running `chown` on the host must use the mapped ID, not just the ID displayed inside the container.
- Some ownership operations may be constrained by the allocated ID range.

### Rootless Docker

Rootless Docker runs the daemon and containers under an unprivileged user. UID `0` inside the container is mapped to the user owning the rootless daemon; other UIDs typically map through subordinate ID ranges.

Consequently, you cannot assume `chown` or `chmod` inside the container will produce the same owner as when running rootful Docker Engine. Inspect the mapping and permissions of the user owning the daemon.

### How to inspect mappings

Inside the container:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

On a Linux host, you can inspect subordinate ID configuration:

~~~bash
grep -E '^(root|appuser):' /etc/subuid /etc/subgid
~~~

The username in the example should be replaced with the account managing the Docker daemon. Mapping files may vary by system configuration.

## 10. Docker Desktop and host filesystem differences

Docker Desktop runs Linux containers inside a Desktop-managed Linux environment. Bind mounts from macOS or Windows pass through Desktop's file-sharing layer; owner, permission, and performance behaviors can differ from native Linux Docker Engine.

### macOS

macOS uses POSIX filesystems and permissions, but maps them through Docker Desktop's file-sharing layer. Certain metadata such as UID/GID and file modes are translated or presented according to the rules of the file-sharing backend.

If you encounter permission denied:

- Check directory permissions on the macOS host.
- Check whether Docker Desktop has been granted sharing permissions for the directory.
- Check the container user and the access permissions exposed by the backend.
- Try a named volume if direct host access to the data is not required.

### Windows

Bind mounts from NTFS can be affected by Windows ACLs and Docker Desktop's file-sharing mechanism. Linux UID/GID inside the container do not necessarily correspond directly to the owner shown in Explorer.

When an application requires strict POSIX semantics, a named volume managed by Docker Desktop's Linux environment is generally more predictable than a bind mount from a Windows directory. If a bind mount must be used, inspect NTFS permissions, sharing permissions, and how the backend maps permissions.

Do not conclude that every permission error on Docker Desktop can be fixed by running `chown` inside the container. If the source filesystem is Windows or shared via a backend, effective permissions also depend on the host filesystem and sharing mechanism.

## 11. ACLs, setgid, and sharing directories across multiple users

Mode bits only represent owner, group, and others. When a directory needs to be shared among multiple users or groups with different permissions, Linux can use Access Control Lists (ACLs).

View ACLs:

~~~bash
getfacl /srv/app-data
~~~

Grant write permission to a specific user:

~~~bash
setfacl -m u:10001:rwx /srv/app-data
~~~

Grant default permissions for newly created files/directories inside:

~~~bash
setfacl -m d:u:10001:rwx /srv/app-data
~~~

Default ACLs allow permissions to be inherited by new entries, though the final result is still affected by the mode requested by the program and the ACL mask. Check with `getfacl` after creating a test file.

With a shared group model, you can use a setgid directory:

~~~bash
chgrp 2000 /srv/app-data
chmod 2770 /srv/app-data
~~~

New files normally inherit group `2000` from the parent directory. Processes must be members of this group and `umask` must allow the corresponding group permissions.

## 12. SELinux and additional security policies

On systems with SELinux enabled, traditional Unix permissions may be valid while access is still denied due to security labels. Bind mounts may need labels compatible with containers.

Docker supports labeling options for bind mounts on compatible systems:

- **z** applies a shared label for multiple containers.
- **Z** applies a private label for a single container.

Example:

~~~bash
docker run --rm -v /srv/app-data:/data:Z myapp:1.0
~~~

Only use this option when the host genuinely uses SELinux and deployment policy permits it. Relabeling can alter labels on the host path; do not apply it indiscriminately to system directories or shared data outside the intended scope.

AppArmor, seccomp, ACLs, NFS export policies, and other security policies can also affect file operations. If mode bits and UID/GID look right yet access is still denied, check audit logs and host security policies.

## 13. Common causes of permission denied

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Cannot create files in bind mount | UID/GID lacks write permission on host directory | `id`, `stat`, `ls -ln` |
| Can read but cannot write | Mode only grants read/traverse | `stat`, `namei -l` |
| Directory has permissions, yet still inaccessible | Missing execute permission on a parent directory | `namei -l /data/path` |
| Running as root in container still denied | User namespace mapping, SELinux, ACL, or NFS policy | `uid_map`, `getfacl`, audit log |
| Old named volume fails after image upgrade | Volume retains owner/mode from previous run | `docker volume inspect`, inspect metadata |
| Cannot write to tmpfs | Mount `uid`/`gid`/`mode` mismatches user | `findmnt`, `stat`, `id` |
| Bind mount fails on Docker Desktop | Host ACL or file-sharing backend | Check host permissions and Desktop settings |
| Can create files, but cannot delete | Write/execute permissions on parent directory, sticky bit, or ACL | `stat`, `getfacl` |
| New file gets unexpected group | Primary/supplementary group, setgid, or umask | `id`, `stat`, `umask` |

Do not fix everything by running containers as root or setting permissions to `777`. Identify which permission layer is rejecting the operation first.

## 14. Layer-by-layer diagnostic workflow

When an application reports `Permission denied` on a mount, proceed in order:

### Step 1: Identify the failing path and operation

Read logs or stack traces to see which file is being opened, created, modified, deleted, or renamed. Required permissions vary by operation.

### Step 2: Identify the process identity

~~~bash
docker exec app id
docker inspect --format '{{.Config.User}}' app
~~~

Check UID, primary GID, and supplementary groups. If the container has stopped, use `inspect` to read the user configuration and run diagnostic tools in an appropriate environment.

### Step 3: Identify the mount type

~~~bash
docker inspect --format '{{json .Mounts}}' app
~~~

Determine whether the mount is bind, volume, or tmpfs; source, destination, and read-write/read-only mode.

### Step 4: Inspect owner and mode

Inside the container:

~~~bash
ls -ldn /data
stat -c '%u:%g %a %n' /data
namei -l /data/subdir/file.txt
~~~

On a Linux host, inspect the corresponding source path. `namei -l` is helpful for finding a parent directory missing execute permission.

### Step 5: Check user namespaces and ACLs

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
getfacl /data
~~~

If the host uses SELinux, check labels and audit logs. If the volume resides on NFS or a network filesystem, check export policy, `root_squash`, and user/group mapping on the storage server.

### Step 6: Fix least-privilege permissions and retest

Change owner, group, ACL, or mount option within the right scope. Then rerun the exact failing operation under the same UID/GID used by the application. Confirm reading, writing, creating, renaming, and deleting if the application needs those operations.

## 15. Initializing volume permissions

An application may need a new volume to have an appropriate owner. There are several ways to organize this:

### Preparing the volume with an init container or init service

An initialization process with appropriate privileges can create directories and set owner/group and permissions before the main application runs. In orchestrators, an init container is commonly used for this purpose.

Illustrative example in Docker:

~~~bash
docker run --rm --user 0:0 --mount type=volume,src=app-data,dst=/data alpine:3.20 sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

This is a scoped administrative operation on the mounted volume. Only run it after verifying the exact volume and understanding runtime permissions; do not use root init as a default for every run.

### Using a group instead of changing ownership of all data

If multiple processes need to share data, you can choose a common group, set setgid on the directory, and add that group to the containers' supplementary groups. This avoids changing ownership on every deployment, though it requires consistent GIDs across images and environments.

### Be cautious with existing data

Do not run `chown -R` on large volumes without evaluating:

- It can take a long time and generate heavy I/O.
- It can change permissions on files managed by other systems.
- It can disrupt applications currently using the data.
- It may not work as expected on NFS, rootless, or user namespace remapping.

Establish an explicit, observable, and controlled migration or permission normalization step.

## 16. Hands-on practice: bind mounts and named volumes

### Exercise A: Reproducing the error with a bind mount

On a Linux host:

~~~bash
sudo mkdir -p /srv/permission-lab
sudo chown root:root /srv/permission-lab
sudo chmod 0755 /srv/permission-lab
~~~

Run a non-root container:

~~~bash
docker run --rm --user 10001:10001 --mount type=bind,src=/srv/permission-lab,dst=/data alpine:3.20 sh -c 'id; touch /data/probe.txt'
~~~

The `touch` command will fail because UID `10001` lacks write permission on the root-owned mode `0755` directory.

### Exercise B: Granting least-privilege permissions

On the host:

~~~bash
sudo chown 10001:10001 /srv/permission-lab
sudo chmod 0750 /srv/permission-lab
~~~

Rerun the file creation command. Then check ownership:

~~~bash
stat -c '%u:%g %a %n' /srv/permission-lab/probe.txt
~~~

The new file will belong to the UID/GID used by the process, unless another group, ACL, or mapping mechanism applies.

### Exercise C: Named volumes and non-privileged users

Create the volume:

~~~bash
docker volume create permission-lab-data
~~~

Initialize permissions:

~~~bash
docker run --rm --user 0:0 --mount type=volume,src=permission-lab-data,dst=/data alpine:3.20 sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

Run the application as UID/GID `10001`:

~~~bash
docker run --rm --user 10001:10001 --mount type=volume,src=permission-lab-data,dst=/data alpine:3.20 sh -c 'id; touch /data/probe.txt; ls -ln /data'
~~~

The volume preserves data and ownership across the container lifecycle. When removing the container and remounting the same volume, permissions are retained until an operation modifies metadata.

### Exercise D: Tmpfs with UID/GID

~~~bash
docker run --rm --user 10001:10001 --tmpfs /scratch:rw,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0700 alpine:3.20 sh -c 'touch /scratch/probe.txt && ls -ldn /scratch /scratch/probe.txt'
~~~

Try omitting `uid`/`gid` or changing the mode to observe the failure. Compare the behavior with bind mounts and named volumes.

## 17. Common misconceptions

**"Same username means same permissions."** The kernel compares numeric UID/GID and permissions, not display names.

**"Mount succeeded means write permission exists."** Mounting only attaches the filesystem or path. Access rights are still decided by owner, group, mode, ACLs, and security policies.

**"Root in a container is always root on the host."** User namespace remapping and rootless Docker can map UID `0` inside the container to a non-privileged UID on the host.

**"`chown` in the Dockerfile fixes host bind mounts."** `chown` in the image only alters metadata of the image filesystem. When bind mounting onto that path, the contents and permissions of the host source are what is seen.

**"Named volumes always automatically fix owner to match `USER`."** Volumes with existing data keep their own owner/mode. A dedicated initialization or permission migration step is required.

**"`chmod 777` is a safe quick fix."** This opens write permissions to all users and can create vulnerabilities or corrupt data.

**"If UID/GID match, there can be no permission errors."** ACLs, SELinux, AppArmor, NFS `root_squash`, read-only mounts, or user namespace mapping can still reject operations.

**"Only write permission on the directory is needed."** Many directory operations also require execute; traversing a path also requires execute on every parent directory.

## 18. Check your understanding

Explain or walk through the following scenarios:

1. A container runs as UID `10001`, but the bind mount has owner `root:root` and mode `0755`. Why can it not create files?
2. Why might the same username `app` in two images not have identical permissions when accessing a bind mount?
3. Distinguish write permission on a file from write and execute permissions on a directory.
4. A volume already contains data from a previous version owned by `1000:1000`. The new image runs as `10001:10001`. What should be checked and prepared before deploying?
5. Why does `chown` in a Dockerfile not guarantee that a host bind mount will have matching ownership?
6. When rootless Docker is enabled, why might files created by a container appear on the host with a different UID?
7. A directory has mode `0770`, yet the process is still denied. List additional permission layers to check.
8. When should you use ACLs or a setgid directory instead of changing ownership of the entire volume?
9. A tmpfs is mounted with owner `root` and mode `0700`, while the application runs as UID `10001`. What is the appropriate fix?
10. Why should `chown -R` not be run on a production volume on every container startup?

## 19. Key takeaways

- Linux controls permissions using UID/GID, owner, group, mode bits, and additional policies; usernames are merely a display representation of numeric identifiers.
- Bind mounts preserve permissions of the source filesystem. A successful mount does not mean container processes are allowed to read or write.
- Directory permissions must be understood separately: creating/deleting entries normally requires write and execute; traversing a path requires execute on parent directories.
- Named volumes have an independent lifecycle, yet still keep data owner/mode. Old volumes do not automatically change permissions to match `USER` in a new image.
- Tmpfs requires owner, group, and mode matching the process UID/GID, while also accounting for memory limits.
- Rootless Docker and user namespace remapping alter UID/GID mapping between container and host.
- ACLs, setgid, SELinux, AppArmor, and network filesystem policies can all affect access outcomes.
- Diagnose in order: identify the path and operation, check process identity, mount type, owner/mode, mappings, and security policies.
- Grant least-privilege permissions and normalize volumes in a controlled manner; avoid using root or `chmod 777` as default solutions.
