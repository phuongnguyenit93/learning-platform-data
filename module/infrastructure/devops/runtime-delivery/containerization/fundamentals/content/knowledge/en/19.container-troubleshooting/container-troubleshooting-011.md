# Volume Permission Errors Due to UID, GID, or Host Access Policies

A container may start cleanly yet fail with `Permission denied` when reading or writing a volume. The cause usually lies in a mismatch between the container process's UID/GID and the file's owner/group on the host. Beyond traditional Unix permissions, access can also be restricted by ACLs, SELinux, AppArmor, user namespaces, NFS, or Docker Desktop file sharing. Fixing it properly requires identifying the mount type, the process's numeric identity, permissions on every path segment, and which policy layer is denying the operation.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson presents a workflow for diagnosing volume permission errors across UID, GID, and host policies, distinguishing bind mounts from named volumes, scoping ownership fixes safely, and upholding least privilege.

## 1. Identifying Symptoms Before Making Changes

These messages can look similar yet stem from different causes:

| Message or Symptom | Initial Inspection Direction |
|---|---|
| `Permission denied` / `EACCES` | UID/GID, mode bits, ACLs, SELinux/AppArmor, or device permissions |
| `Operation not permitted` / `EPERM` | Capabilities, LSM, user namespace, filesystem, or policy-blocked action |
| `Read-only file system` / `EROFS` | Read-only mount, read-only rootfs, or host filesystem mounted read-only |
| `No such file or directory` / `ENOENT` | Wrong source/target path, file shadowed by mount, or file not yet created |
| File created owned by `root` | Process runs as UID `0` or volume initialized with unexpected ownership |
| Readable yet not writable | Write permission, ACL, read-only mount, quota, or write policy |
| Only specific subdirectories fail | Permissions along path components, inherited ACLs, or inconsistent ownership |

Record completely:

- The `docker run` command or Compose configuration.
- Host path and container mount target.
- Container ID, image digest, and status.
- Effective numeric UID/GID of the running process.
- Numeric user/group owner of host files.
- Error message, timestamp, and failing operation.

Never start with `chmod 777` or `privileged`. Those changes mask symptoms without identifying which permission layer rejected the access.

## 2. UID and GID Are Numeric Identities

Linux stores file ownership and process identity numerically:

- **UID (User ID):** numeric user identifier owning a file or process.
- **GID (Group ID):** numeric group identifier owning a file or associated with a process.

Names like `app`, `www-data`, or `node` are merely labels looked up in user/group databases—typically `/etc/passwd` and `/etc/group`. The kernel checks numeric UIDs and GIDs, not usernames across host and container.

Example:

~~~text
Host:
  appuser  UID=1001
  appgroup GID=2001

Container:
  app       UID=10001
  app       GID=10001
~~~

Two accounts with similar names yet different UID/GIDs are completely distinct identities for permission checks. Conversely, differently named accounts sharing the same numeric UID are treated as the same user identity by the kernel for DAC checks.

This explains why a host directory owned by UID `1001` cannot be written by a container process running as UID `10001`, even if both environments display a friendly username.

## 3. Container Users Do Not Automatically Match Host Users

A Dockerfile may configure a user:

~~~dockerfile
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app
USER 10001:10001
~~~

Or the user may be supplied at container creation:

~~~bash
docker run --user 10001:10001 example/api:1.0
~~~

When bind-mounting a host directory, host owner/group metadata remains unchanged. Docker does not automatically rewrite ownership to match the container's username.

Check the image user:

~~~bash
docker image inspect --format '{{.Config.User}}' example/api:1.0
~~~

Check the container user:

~~~bash
docker inspect --format '{{.Config.User}}' api
docker exec api id
~~~

If the main process does not match the user returned by `exec`, inspect processes:

~~~bash
docker top api
~~~

`docker exec` defaults to the container's configured user unless `--user` is passed. Some entrypoints start as `root` and drop privileges before launching the app; in those cases, verify the application process's UID/GID after startup.

## 4. Checking UID/GID and Permissions on the Host

On a Linux host, view numeric owner and group:

~~~bash
ls -ln /srv/app/data
stat -c 'uid=%u gid=%g mode=%a path=%n' /srv/app/data
~~~

Check the current user's identity:

~~~bash
id
id appuser
getent passwd appuser
getent group appgroup
~~~

Inside the container:

~~~bash
docker exec api id
docker exec api sh -c 'stat -c "uid=%u gid=%g mode=%a path=%n" /data'
~~~

Compare numeric UIDs/GIDs on both sides. Do not rely solely on names printed by `ls -l`, as user/group names inside the container may differ or be absent.

If the image lacks a shell or `stat`, use appropriate debug tooling or read metadata from the host. Never install packages into production images just for one-off diagnostics.

## 5. Unix Permissions: Owner, Group, and Other

File/directory mode bits consist of three classes:

- **Owner:** permissions for the owning UID.
- **Group:** permissions for processes matching the GID or a supplementary group.
- **Other:** permissions for everyone else.

Three basic permissions:

- **r:** read file contents; on directories, list entry names.
- **w:** modify file contents; on directories, create/delete/rename entries when other checks allow.
- **x:** execute files; on directories, traverse/search to reach entries inside.

Example:

~~~text
drwxrwx---  app  data  /srv/app/data
      770
~~~

The owner UID has `rwx`; the group has `rwx`; others have none. A process whose primary GID or supplementary group matches `data` accesses the directory under group permissions.

For directories, the `x` bit is crucial. Even if a process knows a filename, it cannot traverse a parent directory lacking execute permission. Creating or deleting files inside a directory typically requires both `w` and `x` on that directory.

Inspect the entire path:

~~~bash
namei -l /srv/app/data/report.db
~~~

A subdirectory with proper permissions remains unreachable if any parent directory denies `x` to the process.

## 6. Supplementary Groups and Group Permissions

A process has one primary GID and can hold multiple supplementary groups. If a volume belongs to group `2001`, the process can be granted that group without changing its UID:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    group_add:
      - "2001"
    volumes:
      - /srv/app/data:/data
~~~

Verify effective groups:

~~~bash
docker exec api id
~~~

Supplementary groups only help if the file or directory actually belongs to group `2001` and group mode bits allow the operation. If the volume's group owner is not `2001`, adding that group has no effect.

Do not add broad lists of groups indiscriminately. Grant only the groups required for data the application must access.

## 7. How Bind Mounts and Named Volumes Differ

### Bind Mounts

A bind mount maps an explicit host path into the container:

~~~bash
docker run --mount \
  type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

Owner, group, mode, and ACLs of the host source path directly govern container process access. Fixing permissions generally means adjusting the host source path or the process's UID/GID/groups.

### Named Volumes

Named volumes are managed by Docker:

~~~bash
docker volume create app-data
docker run -d --name api \
  --mount source=app-data,target=/data \
  example/api:1.0
~~~

Inspect volume metadata:

~~~bash
docker volume inspect app-data
~~~

Local named volumes still reside on the host filesystem, yet Docker manages their lifecycle and mountpoint. External volume drivers may impose their own ownership and permission semantics.

Never assume named volumes are always owned by `root` or bind mounts always belong to the host user. Inspect actual owner/group and how the volume was initialized.

## 8. Mounts Shadow Content and Ownership Created in the Image

A Dockerfile can create a data directory with the right owner:

~~~dockerfile
RUN install -d -o 10001 -g 10001 -m 0750 /var/lib/app
USER 10001:10001
~~~

However, mounting a volume onto `/var/lib/app` hides the image layer's contents at that path. Runtime permissions then depend on the mounted filesystem rather than the directory metadata baked into the image.

This often causes confusion: `image inspect` or Dockerfile shows UID `10001`, yet the bind mount points to a host directory owned by UID `1000` with mode `0750`. Process UID `10001` cannot write there.

For a brand-new named volume, Docker typically seeds the empty volume by copying existing contents from the image directory while preserving metadata, unless disabled. This initialization behavior does not apply identically to bind mounts or pre-populated volumes.

Never assume a Dockerfile `chown` solves permissions across all mount types. Always inspect the live filesystem after creating the container.

## 9. Designing Ownership in Dockerfiles

Create explicit user and data directory ownership with numeric UID/GID:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -g 10001 app \
    && adduser -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001

CMD ["./server"]
~~~

`COPY --chown` sets ownership on copied files; `USER` sets the default process user. These keep the internal image filesystem consistent, though they do not alter host bind-mount permissions.

Avoid running the entire app as `root` just to write to a volume. If only a brief initialization step needs elevated privileges, isolate a tightly scoped init step and run the main process unprivileged.

## 10. Choosing a Strategy to Align UID/GID

Several strategies exist depending on host organization and workload:

| Approach | When Appropriate | Caveats |
|---|---|---|
| Run container with host UID/GID | Personal dev workloads or controlled single-user Linux hosts | UID/GID may vary across machines |
| Standardize app UID/GID | Deployment environments with fixed service-user conventions | Requires standardizing volume ownership |
| Use supplementary groups | Sharing data via group access | Must manage group IDs and group mode bits |
| Deliberately initialized named volumes | Docker manages data and lifecycle | Verify ownership when the volume is created |
| User namespace remapping / rootless | Minimizing host privileges of container root | UID/GIDs are mapped; ownership may need adjustment |

### Running with Current Host User's UID/GID

On a Linux shell:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source="$PWD/data",target=/data \
  example/tool:1.0
~~~

This works well when a container manipulates files inside the invoking user's workspace. The container process shares the host user's numeric UID/GID when user namespace remapping is not shifting IDs.

In PowerShell or environments lacking `id`, obtain the target numeric UID/GID from the relevant system and pass explicit integers. Never assume POSIX command substitution works everywhere.

### Using Fixed UID/GID

For repeatable service deployments, standardize:

~~~bash
install -d -o 10001 -g 10001 -m 0750 /srv/app/data
docker run -d --name api \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

Apply `chown`/`chmod` strictly to the designated data path. Never change ownership across parent directories or entire filesystems unnecessarily.

## 11. Diagnosing with `stat`, `ls`, `namei`, and `getfacl`

Useful commands on a Linux host:

~~~bash
id
ls -ldn /srv /srv/app /srv/app/data
stat -c '%A %a %u:%g %n' /srv/app/data
namei -l /srv/app/data/file.db
getfacl -p /srv/app/data
findmnt -T /srv/app/data
~~~

Purpose:

- `id`: current user's UID, primary GID, and supplementary groups.
- `ls -ldn`: numeric owner/group and modes of directories.
- `stat`: exact path metadata.
- `namei -l`: traverse permissions across every path component.
- `getfacl`: extended ACLs and default ACLs.
- `findmnt`: underlying filesystem and mount options.

Inside the container:

~~~bash
docker exec api sh -c 'id; ls -ldn /data; stat -c "%A %a %u:%g %n" /data'
~~~

If the container lacks a shell or tools, run a debug container with the same user, mounts, and security context where possible. Testing must replicate the failing workload's access policy.

## 12. Fixing Permissions Safely with Scoped `chown` and `chmod`

If the source path has the wrong UID/GID and the app owns that data, update ownership:

~~~bash
sudo chown -R 10001:10001 /srv/app/data
~~~

Run this only after confirming:

- Exact mounted source path.
- Data belongs solely to this application.
- Target UID/GID matches the desired identity on the host.
- Changing ownership will not break other users or services.

Set directory mode as needed:

~~~bash
sudo chmod 0750 /srv/app/data
~~~

Set directory and file modes separately if required:

~~~bash
sudo find /srv/app/data -type d -exec chmod 0750 {} +
sudo find /srv/app/data -type f -exec chmod 0640 {} +
~~~

Never apply one uniform mode across all files if the app relies on executables, sockets, or special-permission files. Never run `chmod -R 777` to bypass errors.

## 13. Using `setgid` Directories for Group Sharing

When multiple containers or processes write to one directory via group sharing, set the `setgid` bit on the directory:

~~~bash
sudo chgrp -R appdata /srv/app/shared
sudo chmod 2770 /srv/app/shared
~~~

On supporting filesystems, new files and subdirectories inherit the parent directory's group. Final file modes still depend on `umask` and the creating application.

Example running a writer container with group `appdata`:

~~~bash
docker run -d --name writer \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/app/shared,target=/shared \
  example/writer:1.0
~~~

Here, GID `2001` must correspond to `appdata` on the host and the container process must carry that supplementary group. Verify with `id` and `stat` after creating a file.

## 14. ACLs When Mode Bits Are Insufficient

POSIX ACLs grant permissions to specific users or groups beyond traditional owner/group/other bits.

View ACLs:

~~~bash
getfacl -p /srv/app/data
~~~

Grant read/write/traverse to UID `10001`:

~~~bash
sudo setfacl -m u:10001:rwx /srv/app/data
~~~

Ensure new files/subdirectories inherit default ACLs:

~~~bash
sudo setfacl -m d:u:10001:rwx /srv/app/data
~~~

The ACL mask caps effective permissions for named user/group entries. If `getfacl` shows a `+` or a mask lower than an entry's permissions, read the effective permissions rather than trusting one entry line.

Remove a specific ACL when no longer needed:

~~~bash
sudo setfacl -x u:10001 /srv/app/data
~~~

ACLs allow selective sharing yet require management and auditing. Avoid placing broad ACLs on parent directories when only one subdirectory needs access.

## 15. SELinux Can Deny Access Even When UID/GID and Modes Match

On hosts running SELinux in `enforcing` mode, file access also depends on labels and policies. A bind mount with matching ownership and mode `0770` can still be denied if the container domain lacks policy permission for the host path's label.

Check status:

~~~bash
getenforce
ls -Zd /srv/app/data
ps -eZ
~~~

Inspect denials if audit tools are installed:

~~~bash
sudo ausearch -m AVC -ts recent
~~~

With Docker on SELinux-enabled Linux, apply volume label options:

~~~bash
docker run -d --name api \
  -v /srv/app/data:/data:Z \
  example/api:1.0
~~~

Two common options:

- **`z`:** applies a shared label for content accessed by multiple containers.
- **`Z`:** applies a private, unshared label isolating the mount to a single container.

Relabeling modifies SELinux labels on the host source path. Never apply `Z` to directories shared across multiple containers or host services requiring shared labels. Choose `z` or `Z` based on your data-sharing model.

Do not disable SELinux or switch to `permissive` as a permanent fix. Check AVC denials, verify the path, and choose the right label or policy. Note that some remote filesystems do not support Docker-style relabeling.

## 16. AppArmor and Other Access Policies

AppArmor enforces per-process profiles. Even when mode bits and UID/GID permit access, a profile can deny access to a path or resource class.

Inspect profiles:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' api
~~~

On AppArmor-enabled Ubuntu/Debian hosts:

~~~bash
sudo aa-status
sudo journalctl -k --since "10 minutes ago"
~~~

Look for denial logs referencing the profile and path. Never set a profile to `unconfined` merely to silence errors. If an exception is warranted, scope it to the exact path and operation.

Beyond AppArmor/SELinux, denials can come from:

- Seccomp blocking a required syscall.
- Device cgroups restricting device nodes.
- Read-only mounts.
- Storage server export options or policies.
- Orchestrator security policies.

Distinguish filesystem DAC errors from kernel/host policy denials.

## 17. User Namespace Remapping Shifts UID/GID as Seen by the Host

With user namespaces, container UID/GIDs map to a different range on the host. Container `root` is therefore not necessarily host UID `0`.

Illustrative example:

~~~text
Container UID range: 0-65535
Host mapped range:   231072-296607

Container UID 0     -> Host UID 231072
Container UID 10001 -> Host UID 241073
~~~

These numbers illustrate linear mapping; real mappings depend on daemon configuration and host subordinate IDs.

Inspect a container process's mapping on Linux:

~~~bash
cat /proc/CONTAINER_PID/uid_map
cat /proc/CONTAINER_PID/gid_map
~~~

Replace `CONTAINER_PID` with the container process's host PID. Check Docker settings:

~~~bash
docker info
~~~

Look for user-namespace remapping or rootless mode in daemon config and runtime state. Never assume `chown` run by container `root` produces host `root` ownership when user namespace remapping is active.

## 18. Rootless Docker and Volume Permissions

Rootless Docker runs the daemon and containers inside an unprivileged host user's namespace. This reduces daemon host privileges while changing how UID/GIDs map and access filesystems.

Check:

- Which host user runs the rootless daemon.
- Assigned subordinate UID/GID ranges.
- Whether the host user can access the bind-mount source.
- How container UID/GIDs map outward.
- Whether the volume driver supports rootless mode.
- Which owner appears on created files from the host's perspective.

If a rootless container cannot write a bind mount, check the daemon-running host user's permissions first, then check internal container UID/GID mapping. Running the container as UID `0` does not grant host root privileges.

Never switch back to a rootful daemon merely to skip fixing ownership. Evaluate security requirements and risks before changing runtime models.

## 19. NFS `root_squash` and UID/GID on Storage Servers

With NFS, the server normally checks numeric UID/GIDs sent by the client. Depending on exports, **`root_squash`** maps client UID `0` requests to an anonymous UID/GID on the server. Thus, `root` inside a container or host may be unable to `chown` files on NFS.

Check mounts and export behavior:

~~~bash
findmnt -T /mnt/nfs/app
nfsstat -m
~~~

On the NFS server, administrators must review export options and directory ownership.

Safer solutions:

- Align numeric app UID/GIDs across client and NFS server.
- Grant group or ACL permissions on the server for the workload.
- Run the container with that aligned UID/GID.
- Have storage administrators adjust server-side ownership when needed.

Never disable `root_squash` via `no_root_squash` just so one container can `chown` data. Doing so can grant broad client root power over the exported filesystem and affect other clients.

## 20. CIFS/SMB and Remote Filesystems

With CIFS/SMB, Linux UID/GIDs and modes may be synthesized from mount options such as `uid`, `gid`, `file_mode`, `dir_mode`, or server-managed ACLs.

Check:

~~~bash
findmnt -T /mnt/share
mount | grep cifs
~~~

Some mounts present every file under uniform synthesized UID/GIDs or modes. Running `chown` inside the container then does nothing or is rejected by the server.

Effective access may depend on the SMB account, share permissions, and server NTFS/ACLs. Fix permissions at the server or mount configuration rather than running repeated `chmod`/`chown` commands inside the container.

## 21. Docker Desktop, Windows, and macOS

On Docker Desktop, Docker Engine normally runs inside a Linux VM or managed Linux environment. Bind mounts from Windows/macOS cross a file-sharing layer between host and Linux.

Consequently:

- Container UID/GIDs may not map identically to native Linux.
- `chmod`/`chown` may be constrained or emulated by file sharing.
- Performance and permission semantics differ between Windows/macOS host paths and Linux filesystems inside WSL2.
- Source paths must be shared with Docker Desktop.

On Windows with WSL2, file operations inside a distribution's native Linux filesystem generally follow full Linux semantics better than Windows-mounted paths, depending on DrvFS metadata settings.

Check:

- Is the source path shared with Docker Desktop?
- Is Docker context targeting Docker Desktop or another daemon?
- Does the file sit on the WSL Linux filesystem or a Windows-mounted path?
- Are WSL metadata settings and Windows ACLs aligned?
- Is the container running as an appropriate user?

Never blindly apply native Linux `chown` commands to Windows/macOS shared mounts. Identify the backing filesystem and file-sharing mechanism first.

## 22. Read-Only Mounts and Read-Only Root Filesystems

Write failures can simply come from a read-only mount:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app/config,target=/config,readonly \
  example/api:1.0
~~~

Even if UID/GID and mode bits allow writes, the container cannot write through a read-only mount.

Check:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Also check root filesystem mode:

~~~bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' api
~~~

If the app needs to write data, mount a dedicated writable directory or volume for that path while keeping configs, binaries, and the rest of the root filesystem read-only where appropriate.

## 23. Initializing Named Volume Permissions

You can define desired ownership directly in the image:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -g 10001 app \
    && adduser -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/app

VOLUME ["/var/lib/app"]
USER 10001:10001
~~~

When Docker initializes a new named volume at a path containing image data, it normally copies initial content and preserves metadata. Once the volume already exists, existing data and ownership persist; updating the Dockerfile does not retroactively fix an existing volume.

To skip initial copying, Docker supports `volume-nocopy` in compatible mount syntax, in which case you must provision contents and ownership yourself.

Inspect a volume:

~~~bash
docker volume inspect app-data
docker run --rm --mount source=app-data,target=/data alpine:3.20 \
  stat -c '%u:%g %a %n' /data
~~~

This check uses an Alpine image with `stat` and reads metadata only. Never attach critical volumes casually to arbitrary containers without knowing whether startup scripts alter data.

## 24. Step-by-Step Volume Permission Isolation Workflow

Execute in order:

1. Confirm whether the error happens on read, write, file creation, deletion, or directory traversal.
2. Identify the mount type: bind, named volume, `tmpfs`, or volume driver.
3. Run `docker inspect` to verify source, destination, and read/write mode.
4. Determine the app process's actual numeric UID/GID.
5. Check numeric owner, group, and mode of the host path.
6. Check every path component with `namei`.
7. Check ACLs with `getfacl`.
8. Check SELinux/AppArmor and denial logs.
9. Check user namespace mapping, rootless mode, or storage server policies.
10. Check read-only mounts and filesystem state.
11. Adjust only the specific permission layer needed.
12. Re-test using the application's exact user, mounts, and security context.

Never test with a `root` debug container and assume the app will succeed. Tests must match the real process's UID/GID and policies.

## 25. Example: Bind Mount Unwritable Due to UID Mismatch

Suppose the host has:

~~~bash
sudo install -d -o 1000 -g 1000 -m 0750 /srv/api/data
~~~

Container runs as UID/GID `10001`:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,source=/srv/api/data,target=/data \
  alpine:3.20 \
  sh -c 'touch /data/test.txt'
~~~

The process is neither owner nor in group `1000`, and `other` lacks write permission. Result: `Permission denied`.

If the app can run as UID/GID `1000`:

~~~bash
docker run --rm \
  --user 1000:1000 \
  --mount type=bind,source=/srv/api/data,target=/data \
  alpine:3.20 \
  sh -c 'touch /data/test.txt'
~~~

Or keep UID `10001` and grant appropriate group/ACL permissions, or change ownership if the data belongs exclusively to this app:

~~~bash
sudo chown 10001:10001 /srv/api/data
sudo chmod 0750 /srv/api/data
~~~

Choose based on data ownership and other processes accessing the directory.

## 26. Example: Supplementary Group for a Shared Directory

Suppose a host directory belongs to GID `2001` with mode `2770`:

~~~bash
sudo chgrp -R 2001 /srv/shared
sudo chmod 2770 /srv/shared
~~~

Run the container as UID `10001` with supplementary GID `2001`:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/shared,target=/shared \
  alpine:3.20 \
  sh -c 'id; touch /shared/from-container.txt'
~~~

Inspect the file on the host:

~~~bash
stat -c '%u:%g %a %n' /srv/shared/from-container.txt
~~~

New files normally inherit the `setgid` directory's group on supporting filesystems; final modes still depend on `umask` and the creating application.

## 27. Example: Permissions Match Yet SELinux Denies

Symptoms:

- Container UID/GID matches host owner.
- Mode bits allow writes.
- Process still receives `Permission denied`.
- Host runs SELinux `enforcing` with matching AVC denials.

Verify labels:

~~~bash
getenforce
ls -Zd /srv/api/data
sudo ausearch -m AVC -ts recent
~~~

If this directory is dedicated exclusively to one container, configure a private label:

~~~bash
docker run -d --name api \
  -v /srv/api/data:/data:Z \
  example/api:1.0
~~~

If multiple containers share the data, evaluate a shared label rather than per-container private labels. After relabeling, verify access for both containers and any host services using the directory.

## 28. Example: Container Root Cannot `chown` an NFS Volume

A container running as UID `0` receives `Operation not permitted` on `chown` against NFS. The cause may be `root_squash` on the NFS server, not missing Docker privileges.

Workflow:

1. Confirm the mount is NFS using `findmnt`.
2. Check export options on the NFS server.
3. Verify UID/GID and ownership on the server.
4. Establish consistent user/group or ACLs on the server.
5. Run the container with that assigned UID/GID.
6. Test reads/writes in a test data directory.

Never enable `no_root_squash` as a default workaround. Changing export policy affects every client allowed to mount that export.

## 29. Permission Fixes to Avoid

- `chmod -R 777` on data directories or host filesystems.
- Running applications as `root` just to bypass permission checks.
- Enabling `privileged` to solve volume write errors.
- Disabling SELinux/AppArmor or setting `unconfined` permanently.
- Disabling `root_squash` on NFS without impact evaluation.
- Running `chown -R` over parent directories or volumes shared by multiple services.
- Modifying internal paths inside Docker data-root for Docker-managed volumes.
- Assuming container UID `0` is always host `root`.
- Assuming identical usernames imply identical numeric UID/GIDs.
- Granting broader supplementary groups than required.

These shortcuts expand access beyond application boundaries, break ownership for other workloads, and weaken security isolation.

## 30. Documenting and Verifying Changes

After fixing permissions, record:

- Source path and mount target.
- Mount type and read/write mode.
- Process UID/GID.
- Directory/file owner UID/GID and mode.
- Any ACL or SELinux label changes.
- User namespace/rootless mapping if applicable.
- Updated deployment command or configuration.
- Verification results for read, write, create, rename, and delete using the exact process user.

Post-deployment verification:

~~~bash
docker inspect --format '{{json .Mounts}}' api
docker exec api id
docker exec api sh -c 'stat -c "%u:%g %a %n" /data; touch /data/permission-check'
~~~

Clean up test files afterward if unneeded. For production data, test in a separate test directory or with non-destructive checks first.

## 31. Volume Permission Troubleshooting Checklist

Before closing an incident, confirm:

- Identified the exact failing operation and path.
- Distinguished bind mount, named volume, `tmpfs`, and volume driver.
- Verified mount source/target and read-only/read-write mode.
- Checked numeric UID/GID of the process and host owner/group.
- Checked primary and supplementary groups.
- Checked mode bits along every path component.
- Read ACLs and ACL masks where supported.
- Checked SELinux/AppArmor denials if policies are active.
- Verified user namespace mappings or rootless mode.
- Checked NFS/CIFS/server-side permissions for remote storage.
- Verified named volume ownership and initialization state.
- Applied minimal scoped changes without unnecessary over-permissioning.
- Tested under the application's exact UID/GID and security context.
- Confirmed app reads/writes succeed and peer workloads remain unaffected.
- Documented the change and rollback plan.

## Conclusion

Volume permission errors usually stem from a mismatch between the container process's numeric UID/GID and host data ownership, yet Unix mode bits are only one layer in access decisions. Bind mounts inherit host source permissions; named volumes have their own lifecycle and initialization; user namespaces/rootless mode remap IDs; and ACLs, SELinux, AppArmor, NFS `root_squash`, CIFS, and read-only mounts can all deny operations. A reliable workflow inspects the exact mount, process identity, owner/group, full path, ACLs, and host policies, then grants the exact required UID/GID or permissions with minimal scope.
