# Role of SELinux Labels When Sharing Host Directories on SELinux-Enabled Systems

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, this lesson explains why a container can encounter `Permission denied` errors when bind mounting a host directory on a Linux machine with SELinux enabled, even when Unix permissions and file ownership appear correct. The focus is on SELinux security labels, how Docker labels shared directories, and the meaning of the `:z` and `:Z` options.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as how containers differ from virtual machines. When using volumes and bind mounts, beyond regular filesystem access permissions, operators must understand the host's mandatory access control mechanisms. SELinux labels help restrict which data container processes can access, even when a process runs with UID 0 inside the container.

## 1. Why can a bind mount be denied by SELinux?

A bind mount attaches a specific path on the host to a path inside the container. The container sees the contents of the host path at the mount point, yet processes inside the container remain subject to the host kernel's security policies.

On a system with SELinux in enforcing mode, access is checked in two primary layers:

- **DAC (Discretionary Access Control):** Unix permissions such as owner, group, mode bits, ACLs, and the process's UID/GID identity.
- **MAC (Mandatory Access Control):** SELinux policies based on security contexts, type enforcement, and other constraints.

Therefore, a `chmod` or `chown` command may make DAC allow access, yet SELinux still denies it. Root inside the container does not automatically bypass the host's SELinux policy either.

For example, the `/srv/orders-data` directory has `755` permissions and files are owned by root. The container runs a process with UID `0`, yet still cannot read the files. The cause may be that the files carry an SELinux type intended for host content, whereas the container process is only permitted to access types allowed by container policy.

```mermaid
flowchart TD
    P[Process in container requests file read]
    DAC[Check DAC<br/>UID/GID, mode, ACL]
    MAC[Check SELinux MAC<br/>process context and file context]
    ALLOW[Allow access]
    DENY[Deny access<br/>Permission denied / AVC]
    P --> DAC
    DAC -->|DAC allows| MAC
    DAC -->|DAC denies| DENY
    MAC -->|Policy allows| ALLOW
    MAC -->|Policy denies| DENY
```

For a container to read/write a bind mount, both DAC permissions and SELinux policy must permit that operation. SELinux labels do not replace Unix permissions; both mechanisms are enforced together.

## 2. What does an SELinux security context consist of?

SELinux assigns a security context to processes and objects such as files, directories, and sockets. The display format typically has four components:

```text
user:role:type:level
```

Illustrative examples:

```text
system_u:object_r:container_file_t:s0
system_u:system_r:container_t:s0:c123,c456
```

| Component | Meaning |
|---|---|
| `user` | SELinux user attached to the object |
| `role` | Role in the SELinux model |
| `type` | Type used in type enforcement rules |
| `level` | MLS/MCS level or sensitivity and category |

In common container environments, a process may run with type `container_t`. Files prepared for container access typically have type `container_file_t`. Exact type names and policies depend on the Linux distribution and installed container policy packages.

### 2.1. Type enforcement

SELinux policy decides which process type is allowed to perform which action on which object type. A container process carrying type `container_t` is not allowed by default to access every file on the host. Policy may allow it to read or write files carrying an appropriate type, such as `container_file_t`, while denying other sensitive types.

This is an additional isolation layer: even if a container has broad Unix permissions, SELinux can still prevent the process from reading host files not authorized by policy.

### 2.2. MCS categories and isolation between containers

Docker on SELinux-enabled hosts commonly combines type enforcement with MCS (Multi-Category Security) to isolate containers from one another. Process labels can contain distinct categories, such as `s0:c123,c456`. Corresponding mount labels can be set so that only the container assigned that category can access its dedicated data.

MCS helps restrict cases where one container accesses data used by another container. Two containers both running as UID `0` can still be separated by SELinux based on categories.

## 3. SELinux labels of host directories when bind mounting

A directory on the host may carry types such as `default_t`, `var_t`, `home_root_t`, or another type per system policy. These types are not necessarily permitted for container process access by policy.

Inspect the directory's label:

```bash
ls -Zd /srv/orders-data
ls -Z /srv/orders-data
```

`-Z` displays the SELinux context; `-d` tells `ls` to display the directory itself rather than listing its contents. Sample output may look like:

```text
system_u:object_r:var_t:s0 /srv/orders-data
```

This is only an illustrative example; actual contexts depend on the system. If the container process is not permitted to access type `var_t`, read/write operations may be denied even if mode bits allow them.

Docker provides two common relabel options in the short bind mount syntax:

- `:z`: labels in **shared** mode, for data that can be accessed concurrently by multiple containers.
- `:Z`: labels in **private/unshared** mode, for data dedicated to a single container.

Both options require Docker Engine and the SELinux policy on the host to support relabeling. Docker changes the SELinux label on the host path's contents to match how the container uses the mount.

## 4. The :z option — sharing a directory across multiple containers

Lowercase `z` denotes shared mode. Docker relabels the path so multiple policy-compliant containers can access that data together.

Example where a web container and a worker container both read an assets directory:

```bash
docker run -d \
  --name web \
  -v /srv/shared-assets:/usr/share/nginx/html:ro,z \
  nginx:alpine

docker run -d \
  --name asset-checker \
  -v /srv/shared-assets:/data:ro,z \
  alpine:3.21 sleep infinity
```

In this example:

- `/srv/shared-assets` is the directory on the host.
- Container `web` sees the directory at `/usr/share/nginx/html`.
- Container `asset-checker` sees the same contents at `/data`.
- `ro` restricts the mount to read-only mode.
- `z` indicates the content is shared among multiple containers under SELinux policy.

`z` does not mean the data is opened to every process on the host or any arbitrary container. DAC, SELinux type enforcement, MCS policy, and mount configuration still apply. Only processes with compatible contexts are allowed access.

## 5. The :Z option — a private directory for a single container

Uppercase `Z` denotes private/unshared mode. Docker sets a dedicated label on the mount so the container assigned the matching MCS category can access the data.

Example container processing private data:

```bash
docker run -d \
  --name orders-worker \
  -v /srv/orders-private:/var/lib/orders:Z \
  example/orders-worker:1.0
```

In this example, `/srv/orders-private` is relabeled in private mode for the `orders-worker` container. This is the right choice when the data does not need to be shared with other containers.

### 5.1. Do not use :Z for directories that need sharing

If two containers both mount the same directory with `:Z`, the second container's relabeling may change the directory's MCS category. The first container may then lose access.

Unsuitable example:

```bash
docker run -d --name app-a \
  -v /srv/shared:/data:Z example/app-a:1.0

docker run -d --name app-b \
  -v /srv/shared:/data:Z example/app-b:1.0
```

If both containers need to share data, consider `:z` and verify access permissions under policy. If each container needs isolated data, create separate directories and use `:Z` for each directory.

### 5.2. Distinguishing shared and private

| Scenario | Typically Suitable Option |
|---|---|
| One container uses a private data directory | `:Z` |
| Multiple containers access the same directory | `:z` |
| One container reads private configuration only | `:ro,Z` |
| Multiple containers read a shared configuration directory | `:ro,z` |

The examples above assume the host has SELinux enforcing and Docker Engine supports SELinux relabeling. Confirm the exact sharing scope before running because relabeling directly modifies labels on the host.

## 6. Combining SELinux labels with read-only permissions

SELinux relabeling and read-only mode solve two different problems:

- `:z` or `:Z` changes the SELinux label so policy can allow the container to access it.
- `:ro` restricts the mount to read-only mode, preventing the container from writing through that mount.

Example attaching a private configuration directory in read-only mode:

```bash
docker run -d \
  --name config-reader \
  -v /srv/app-config:/etc/app:ro,Z \
  example/app:1.0
```

The container is permitted to read according to the matching SELinux label, yet the mount disallows writes to that directory. If the application needs to write data, use a separate volume or bind mount for writable data instead of switching the entire configuration to read-write.

A read-only mount does not prevent the application from writing to other paths inside the container. Similarly, relabeling does not automatically grant DAC permissions; owner, group, mode, and ACLs still must match the process UID/GID.

## 7. How Docker relabels host paths

When using `:z` or `:Z` in a bind mount, Docker performs a relabel operation on the contents of the source path to match the requested sharing mode. This is a change on the host filesystem, not merely temporary metadata inside the container.

Consequences to understand:

- Labels of host files and directories can change after the container is created.
- Relabeling typically applies recursively to contents inside the mounted directory.
- Other host services accessing the same files may be affected if their policies expect the old label.
- `:Z` can change the directory's MCS category when another container is created with the same path.
- Removing the container does not mean Docker automatically restores the host's original labels.

Therefore, only relabel data directories dedicated to the application. Do not attach `:z` or `:Z` to broad or sensitive paths such as `/`, `/etc`, `/var`, `/home`, or directories containing shared system data. Create a dedicated subdirectory, such as `/srv/orders-data`, and clearly identify which containers need access.

## 8. Docker and Docker Compose syntax

### 8.1. Docker CLI

The `z` and `Z` options are typically passed via the `-v`/`--volume` syntax:

```bash
docker run -d \
  --name orders-api \
  -v /srv/orders-data:/var/lib/orders:Z \
  example/orders-api:1.0
```

For bind mounts using `--mount` syntax, the Docker CLI has named fields like `type`, `src`, and `dst`, while `z`/`Z` relabel syntax is documented through the `-v` form. When SELinux relabeling is required, use syntax supported by the deployed Docker Engine and verify the exact version's documentation.

### 8.2. Docker Compose

Compose short syntax can pass mount options after the `:` separator:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - /srv/orders-data:/var/lib/orders:Z
      - /srv/shared-config:/etc/orders:ro,z
```

In this example:

- `/srv/orders-data` is attached privately for the `api` service using `Z`.
- `/srv/shared-config` is attached read-only and marked shared using `ro,z`.

Before using the same host path across multiple services, decide whether it is private or shared data. Do not use `Z` on a directory accessed concurrently by multiple containers.

### 8.3. Named volumes and bind mounts

The `:z`/`:Z` topic commonly arises when bind mounting host paths that require Docker relabeling. Docker-managed named volumes have a different lifecycle and location than bind mounts; Docker may manage volume labels via the engine's and policy's own mechanisms. Do not mechanically apply bind mount relabel syntax to every storage type. Identify the mount type and verify the behavior of the specific Docker Engine.

## 9. Checking SELinux before and after mounting

### 9.1. Identifying SELinux mode

```bash
getenforce
sestatus
```

Common states:

| State | Behavior |
|---|---|
| `Enforcing` | Policy is enforced; violating accesses are denied and typically generate audit records |
| `Permissive` | Policy is evaluated and violations are logged, but operations are not blocked |
| `Disabled` | SELinux does not enforce policy |

If the host is `Disabled`, access errors do not stem from SELinux enforcement. If `Permissive`, AVC logs can still help uncover policy mismatches even though operations are not blocked yet.

### 9.2. Viewing directory and process labels

```bash
ls -Zd /srv/orders-data
ls -Z /srv/orders-data
ps -eZ | grep container
```

`ls -Z` displays file/directory contexts. `ps -eZ` displays process contexts; while a container is running, you can inspect its process label and compare it with the mount label.

Docker inspect also provides label and mount details:

```bash
docker inspect orders-api \
  --format 'ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect orders-api \
  --format '{{json .Mounts}}'
```

Fields may be empty or vary by configuration and engine version. Use them alongside `ls -Z` and audit logs rather than relying on a single value alone.

### 9.3. Checking AVC denials

On a host with `auditd` and appropriate administrative privileges:

```bash
sudo ausearch -m AVC -ts recent
```

You can filter by time, process, or path to find relevant events. Some systems support `sealert` to explain audit events:

```bash
sudo sealert -a /var/log/audit/audit.log
```

An AVC denial indicates that SELinux denied a specific operation, typically including source context, target context, class, and permission. Read these fields to pinpoint the exact file, process, and denied action.

## 10. Troubleshooting Permission denied errors

When a container cannot read or write a bind mount on an SELinux host, proceed in order:

1. **Confirm exact paths:** verify the source on the host and destination inside the container.
2. **Inspect container mounts:** use `docker inspect` to confirm source, destination, RW mode, and that the container actually uses that mount.
3. **Check DAC:** check owner, group, mode, and ACLs using `ls -l`, `stat`, or `getfacl`.
4. **Check SELinux mode:** use `getenforce` to see whether it is enforcing, permissive, or disabled.
5. **Check file labels:** use `ls -Zd` and `ls -Z` on the host directory/files.
6. **Check process labels:** inspect `docker inspect` and `ps -eZ`.
7. **Read audit logs:** look for AVC denials at the time the error is reproduced.
8. **Choose sharing mode:** use `:Z` for single-container private data or `:z` if multiple containers need to share.
9. **Recheck DAC and application:** verify the container user has required permissions and the application encounters no other errors.

Do not solve every error by disabling SELinux or broadly relabeling the entire filesystem. First pinpoint the exact source path, process context, file context, and denied operation.

## 11. Hands-on example: one private directory and one shared directory

The examples below are for a Linux host running Docker Engine with container SELinux policy installed. Perform them on dedicated lab directories, not production data directories.

### 11.1. Prepare dedicated directories

```bash
sudo mkdir -p /srv/selinux-lab/private
sudo mkdir -p /srv/selinux-lab/shared
echo 'private data' | sudo tee /srv/selinux-lab/private/message.txt
echo 'shared data' | sudo tee /srv/selinux-lab/shared/message.txt
```

### 11.2. Mount the private directory with :Z

```bash
docker run --rm \
  --name private-reader \
  -v /srv/selinux-lab/private:/data:ro,Z \
  alpine:3.21 cat /data/message.txt
```

Docker relabels the `private` directory in private mode for the container. `ro` only permits reading through the mount. You can inspect the label on the host after running:

```bash
ls -Zd /srv/selinux-lab/private
```

### 11.3. Two containers reading the shared directory with :z

```bash
docker run --rm \
  --name shared-reader-a \
  -v /srv/selinux-lab/shared:/data:ro,z \
  alpine:3.21 cat /data/message.txt

docker run --rm \
  --name shared-reader-b \
  -v /srv/selinux-lab/shared:/data:ro,z \
  alpine:3.21 cat /data/message.txt
```

`z` marks the contents as shared for policy-compliant containers. Both containers can read the same file without altering per-container private MCS labels as `:Z` does.

### 11.4. Observe and clean up

```bash
ls -Zd /srv/selinux-lab/private /srv/selinux-lab/shared
```

When finished, remove the lab data if it does not need to be kept:

```bash
sudo rm -rf /srv/selinux-lab
```

Removing the lab directory does not restore labels on other directories. In practice, if you need to restore default labels on a path that was relabeled, use an appropriate SELinux administrative procedure for that exact path and host policy.

## 12. Restoring or establishing long-term labels

Docker relabeling can alter host labels, and those changes can remain after the container stops or is removed. Therefore, you need to know how to inspect and restore labels according to host policy.

### 12.1. Restoring default contexts

`restorecon` resets SELinux contexts according to the current file-context policy:

```bash
sudo restorecon -Rv /srv/orders-data
```

This command can return the directory to the policy's default label, which might no longer be suitable for containers. After running `restorecon`, if containers need access again, establish the appropriate label or mount policy and verify with `ls -Z`.

### 12.2. Persistent file-context rules

On systems managed with SELinux policy, administrators can define a file-context rule for an application directory using `semanage fcontext`, then apply it with `restorecon`. Illustrative example for a shared container data directory:

```bash
sudo semanage fcontext -a -t container_file_t '/srv/orders-data(/.*)?'
sudo restorecon -Rv /srv/orders-data
```

This rule assigns type `container_file_t` to the path per the declared policy. It works well when long-term label management under host policy is needed, though it does not automatically create a private MCS category like `:Z`. For private MCS labeling, use a runtime-supported relabel mechanism or an SELinux policy specifically designed by administrators.

Do not use `chcon` as the sole long-term management method. `chcon` changes contexts directly, but changes can be overwritten by `restorecon` when the system reapplies file-context policies. `semanage fcontext` combined with `restorecon` is a more durable way to manage rules on distributions supporting these tools.

### 12.3. Do not disable SELinux to bypass errors

Disabling SELinux or running containers with options that disable label separation can remove a protection layer the host relies on. Only authorized administrators should modify security policies, and changes must be based on AVC analysis and deployment requirements. For typical bind mount errors, fix the label within the proper scope and keep SELinux enforcing.

## 13. Common errors and resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container reports `Permission denied` even though file has mode `755` | SELinux type or MCS label disallows access | Check `getenforce`, `ls -Z`, process label, and AVC; choose appropriate `:z`/`:Z` |
| First container loses access after starting a second container | Same directory was relabeled with `:Z` for the second container | Use `:z` if sharing is needed, or separate directories per container |
| Other host service cannot access directory after relabel | Host label switched to container-specific type/category | Assess impact, restore, or define matching file-context policy |
| `:Z` does not resolve the error | Wrong path, DAC denial, missing/unsupported SELinux policy, or another AVC | Check actual mounts, UID/GID, mode, audit log, and Docker SELinux support |
| `restorecon` causes container to be denied again | Restored default label is not the label the container requires | Configure appropriate file-context policy or use runtime relabeling purposefully |
| Container should only read, yet can still write | Mount did not specify `ro` | Add `:ro` alongside `z` or `Z` |
| Shared directory is too broad | Relabeled an entire tree containing unrelated host data | Create a dedicated subdirectory and mount/relabel only that directory |
| Root in container is still denied | SELinux MAC operates independently of UID `0` inside the container | Check source/target contexts and policy, not just `chmod`/`chown` |

## 14. Safe operational principles

- Confirm the host uses SELinux and container policies are properly installed and enabled.
- Choose `:Z` for a single container's private directory; choose `:z` for directories genuinely needing sharing across multiple containers.
- Combine `:ro` when the container only needs to read data.
- Only relabel dedicated directories meant for the application; avoid system paths or broad directories.
- Check the impact on other host services before relabeling data already being shared.
- Keep SELinux in enforcing mode and resolve AVCs by root cause.
- Maintain DAC permissions matching the container process UID/GID.
- Manage long-term labels with file-context policies when needed, while understanding the difference between shared labels and private MCS.
- Test mounts, restarts, recreations, and backup/restore in a production-like environment.

## 15. Conclusion

SELinux labels determine whether a container process is permitted to access host files alongside regular Unix permissions. When bind mounting a directory on an SELinux-enabled host, `:z` requests a shared label so multiple policy-compliant containers can share it; `:Z` requests a private/unshared label tied to a single container's MCS category. You can combine these options with `:ro` to restrict the mount to read-only mode.

Because Docker relabeling can modify contexts directly on the host, choose directories carefully, understand sharing scope, and check impacts on other processes. When encountering errors, cross-check DAC permissions, SELinux process/file contexts, and AVC audit logs. Keeping SELinux enforcing, applying the minimal necessary labels, and testing data lifecycles helps bind mounts operate safely on SELinux-enabled Linux systems.
