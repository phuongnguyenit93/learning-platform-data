# UID, GID, and File Permissions in Containers

> **Lesson Scope:** Chapter **Linux Privileges** of the **DEVSECOPS_CONTAINER_SECURITY** module. Along the container security journey from image build, image distribution, vulnerability scanning, SBOM, and registry to Kubernetes operations, learners need to understand **which identity a process actually runs with** and **how the kernel decides data access permissions**. This is the foundation for limiting Linux privileges, protecting secrets/volumes, enforcing Pod policies, and investigating runtime behavior.

An application can pass image scanning successfully yet still lose data if the process runs with overly broad permissions. Conversely, after switching to `USER 10001` to reduce privileges, the application may fail to write logs, cache, or volumes and return `Permission denied`. Both situations require understanding **UID, GID, file permissions, directory permissions, supplementary groups, and mount mechanisms** — rather than solving them with `chmod -R 777` or enabling `privileged`.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **username**, **UID**, **primary GID**, **supplementary groups**, and the effective permissions of a process.
2. Read and calculate `rwx` permissions, modes `0640`, `0750`, `2770`, `1777`, directory access permissions, and the effect of `umask`.
3. Distinguish ownership in the **image filesystem** from ownership at **bind mounts, Docker volumes, and Kubernetes volumes**.
4. Configure `USER`/`COPY --chown` in a Dockerfile, `--user` when running a container, as well as `runAsUser`, `runAsGroup`, and `fsGroup` in Kubernetes.
5. Diagnose file access errors by root cause, evaluate secret permissions, and implement the **least privilege** principle without breaking application functionality.

## 2. Opening Scenario: Application Works as Root, Fails When Switched to Non-Root

A team has an order-processing container. The application writes state to `/var/lib/orders`, receives configuration via secrets, and runs under Kubernetes. Previously, the image did not declare `USER`, so the process ran with UID 0 inside the container. The team changed it to UID 10001; afterwards, the Pod started, but the logs showed:

~~~text
PermissionError: [Errno 13] Permission denied: '/var/lib/orders/state.json'
~~~

Possibilities include:

- `/var/lib/orders` was created at build time with owner UID 0, mode `0755`; UID 10001 can enter the directory but **cannot create files** inside it.
- `/var/lib/orders` sits on a volume that overrides the image directory's contents/metadata; `chown` in the Dockerfile does not change the permissions of the mount that appears at runtime.
- The process has UID 10001, but the primary GID is wrong, it does not belong to the data-owning group, or the file was created with an overly restrictive `umask`.
- The root filesystem is set to read-only, the mount has `readOnly` mode, or the volume driver does not support the expected ownership change mechanism.
- POSIX permissions appear valid, yet access is still denied by ACLs, SELinux/AppArmor, user namespaces, or filesystem policies.

Before fixing, you must identify **the denied object, the running UID/GID, the owner/mode of each path component, and the mount type**. This lesson builds that procedure.

## 3. Process Identity: UID Differs from Username, GID Differs from UID

### 3.1. What Is a UID?

**UID (User ID)** is the numeric identifier representing a user identity in Linux permission checks. Names like `root`, `app`, and `www-data` are merely convenient mappings in user databases (for example `/etc/passwd`). The kernel primarily uses **numeric IDs** to enforce permissions.

~~~text
/etc/passwd (illustration):
root:x:0:0:root:/root:/bin/sh
app:x:10001:10001:Orders App:/home/app:/usr/sbin/nologin
~~~

If image A calls UID 10001 `app` and image B has no corresponding username, a UID 10001 process can still run in image B. The lack of a name may cause certain utilities that look up usernames, home directories, or application libraries to behave differently, **but it does not automatically turn that UID into root**.

**UID 0** is root within the corresponding user namespace. In a container without a separate user namespace configured, UID 0 can still hold strong permissions within the filesystem/kernel context and granted capabilities; its ability to affect the host still depends on namespaces, capabilities, mounts, runtime, and other protection policies. When using user namespaces or rootless containers, UID 0 **inside the container may be mapped to an unprivileged UID on the host**. Therefore, "root inside the container" and "root on the host" are not always synonymous.

### 3.2. What Is a GID?

**GID (Group ID)** represents a group. A process typically has:

- **Primary GID**: the primary group of the process, usually affecting the group ownership of newly created files.
- **Supplementary groups**: additional groups that can grant read/write access to files whose group owner matches one of those groups.
- **Effective UID/GID and filesystem UID/GID**: values the kernel uses when evaluating permissions in each situation. In ordinary application containers, check `id` to understand observable identity and groups, though complex setuid/capability cases require inspecting the actual credentials.

Example:

~~~text
$ id
uid=10001(app) gid=10001(app) groups=10001(app),20001(shared)
~~~

The process has UID 10001, primary GID 10001, and additionally belongs to group 20001. A file owned by root but with group 20001 **can** still allow this process to read or write if the mode/ACLs and other conditions permit.

> **Key takeaway:** Adding group `20001` does not automatically make files belong to group `20001`. Process identity and file ownership are **two independent sides** of the permission check.

### 3.3. Distinguishing Commonly Confused Values

| Value | Where Does It Live? | What Is It Used For? | Common Misconception |
|---|---|---|---|
| Username `app` | `/etc/passwd` or NSS source | Resolving name to UID, home/shell info | The name must exist for the kernel to enforce permissions properly |
| UID 10001 | Process credentials; file metadata | Comparing owner UID against effective UID | Merely having a non-zero UID is enough to isolate data |
| Primary GID 10001 | Process credentials | Primary group of the process, file creation | GID always automatically matches UID |
| Supplementary GID 20001 | Process group list | Can grant access via group bits/ACLs | Adding a group automatically changes ownership of all files |
| File owner UID/GID | Inode/filesystem metadata | Determining owner/group branch during checks | Names displayed on host always match those inside the container |
| `fsGroup` (Kubernetes) | Pod security context | Adds a group for accessing supported volumes; can adjust ownership/permissions on mount | It runs `chown` on every directory in the image and every volume type |

## 4. How Does Linux Decide File Access Permissions?

In the basic **Discretionary Access Control (DAC)** permission model, an inode has an owner UID, an owner GID, and three sets of permission bits:

~~~text
-rw-r-----  1 app  shared  1024 state.json
^ ^^^ ^^^ ^^^
|  |   |   |
|  |   |   +--- others: --- (no permissions)
|  |   +------- group: r-- (read-only)
|  +----------- owner: rw- (read, write)
+-------------- type: '-' is regular file; 'd' is directory
~~~

For a regular file:

| Bit | Symbol | Meaning |
|---|---|---|
| 4 | `r` | Read file contents |
| 2 | `w` | Modify/truncate file contents; **file deletion depends on parent directory permissions** |
| 1 | `x` | Execute the file if format and system policy permit |

Common mode combinations:

| Mode | Owner | Group | Others | Illustrative Purpose |
|---|---|---|---|---|
| `0600` | `rw-` | `---` | `---` | Private data/credentials for a single UID |
| `0640` | `rw-` | `r--` | `---` | Application writes, monitoring group reads only |
| `0644` | `rw-` | `r--` | `r--` | Non-sensitive file readable by all users |
| `0700` | `rwx` | `---` | `---` | Private directory for a single UID |
| `0750` | `rwx` | `r-x` | `---` | Directory writable by owner, accessible/readable by group |
| `0755` | `rwx` | `r-x` | `r-x` | Directory traversable and listable by all users |
| `0777` | `rwx` | `rwx` | `rwx` | All users have access; usually too broad for application data |

In octal notation, `0750` = owner `7 = 4+2+1`, group `5 = 4+1`, others `0`. The leading `0` is a prefix commonly used to emphasize that this is an octal mode, not decimal.

### 4.1. Rule for Selecting Owner/Group/Others Permissions

Suppose the file `/srv/orders/state.json` belongs to UID 10001, GID 20001, mode `0640`. Under basic DAC checks (excluding special ACLs and privilege-bypassing capabilities):

| Process | Match | Read? | Write? | Reason |
|---|---|---|---|---|
| UID 10001, GID 10001 | Owner UID matches | Yes | Yes | Uses owner's `rw-` |
| UID 10002, member of group 20001 | Group matches | Yes | No | Uses group's `r--` |
| UID 10002, not in group 20001 | Others | No | No | Uses `---` |
| UID 10001, supplementary group 20001 | Owner UID matches | Yes | Yes | Owner bits are evaluated for the owner condition; branches are not arbitrarily "summed" |

In standard UNIX permissions, you do **not add** the owner's `r` with the group's `w` to create new permissions. When the owner UID matches, the owner branch is used for the basic mode check. POSIX ACLs have additional rules (entries, mask) that must be checked with appropriate tools if the system uses ACLs.

### 4.2. Directory Permissions Differ from File Permissions

For **directories**:

| Bit | Effect |
|---|---|
| `r` | List entry names (e.g., `ls`) when required lookup conditions are met |
| `w` | Create, rename, or delete entries **when combined with search/traverse permission `x`** |
| `x` | Traverse through the directory and look up entries by known name |

A file with mode `0644` is still **unreadable by path** if an ancestor directory denies the process `x` permission. To create `/var/lib/orders/state.json`, the process needs `x` on every ancestor directory and `w+x` on the `/var/lib/orders` directory.

**Deletion permission:** Deleting a file depends primarily on `w+x` permissions on the **parent directory**, not directly on the file's `w` bit. Important exceptions include directories with the **sticky bit** and additional policies. Therefore, a "read-only file" does not mean "undeletable" when the parent directory permits deleting entries.

### 4.3. Sticky Bit, Setgid Directory, and Setuid

Three commonly encountered special bits:

- **Sticky bit** on a directory (e.g., `1777`) restricts deleting/renaming entries in a shared directory based on rules regarding file/directory ownership and privileges. `/tmp` commonly has this mode, but it does not replace workload isolation or provide absolute protection against all users.
- **Setgid on a directory** (e.g., `2770`) causes newly created files/subdirectories to inherit the **group owner of the parent directory**. It must be coordinated with `umask`/default ACLs so the group actually gets write permissions.
- **Setuid/setgid on executable files** can change the effective UID/GID at execution time, depending on filesystem, mount flags, and system policy. In containers, reduce escalation potential with `allowPrivilegeEscalation: false`, drop unnecessary capabilities, and control binaries. Do not use setuid to "fix" ordinary data write permission issues.

### 4.4. Umask: Default Permissions When Creating Files

`umask` is a mask that strips certain permission bits when a process creates objects. For regular files with a common maximum requested mode of `0666` and directories `0777`:

| Umask | Typical New File | Typical New Directory | Characteristics |
|---|---|---|---|
| `0022` | `0644` | `0755` | Group/others can read files and enter directories |
| `0027` | `0640` | `0750` | Others have no permissions |
| `0077` | `0600` | `0700` | Only owner has access under basic mode |
| `0002` | `0664` | `0775` | Useful for shared workgroups if group owner is right |

These are **typical** values, depending on the mode requested by the program, default ACLs, and filesystem behavior. A program can create a `0600` file regardless of umask. `umask 0027` does not convert existing files to `0640` and does not change file ownership.

Illustrative commands in a test environment:

~~~bash
umask 027
mkdir -p /tmp/mode-lab
touch /tmp/mode-lab/check.txt
stat -c '%a %u:%g %n' /tmp/mode-lab/check.txt
~~~

When using `/tmp`, the final mode may also be affected by default ACLs and the prior state of the path. In practice, create a dedicated lab directory and read back the metadata rather than assuming commands behave identically in every image.

## 5. What Makes File Permissions in Containers Different from the Host?

Containers share the host's Linux kernel; final file access permissions are determined based on **process credentials within the namespace/mount context** and the filesystem metadata seen by the kernel.

### 5.1. Image Filesystem and Layers

When building an image, each file has an owner/mode inside the layers. If you do:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . /app
USER 10001
CMD ["python", "app.py"]
~~~

...switching to `USER 10001` **does not automatically change the owner** of `/app` or files already copied via `COPY` during the build. With a standard build context and without `--chown`, files from `COPY` usually enter the image with UID/GID 0. An unprivileged UID can read `0644` files but cannot write root-owned files/directories when the mode does not permit it.

Additional notes:

- `USER` in a Dockerfile sets the default identity for subsequent `RUN` instructions and for the process when running the image, unless overridden by the runtime.
- `COPY --chown` sets ownership at the time of copying into the image; you can use **numeric UID:GID** to avoid depending on username mapping.
- Mode and owner still need to be checked in the **resulting image**. Multi-stage builds can carry over files created by another stage.
- Application files should be granted only the necessary read/execute permissions; not every directory should grant write access to the app.

### 5.2. Bind Mounts

Suppose you mount the host directory `/srv/orders-data` into the container at `/var/lib/orders`. Metadata and permissions come from the **mounted filesystem**, not from the `/var/lib/orders` directory prepared in the image.

~~~text
In image:
  /var/lib/orders  owner=10001:10001, mode=0750

Host (bind-mounted directory):
  /srv/orders-data owner=0:0, mode=0755

Container after mount:
  /var/lib/orders -> sees the data and metadata of /srv/orders-data
~~~

In a standard Linux setup without user namespace remapping, UID 10001 inside the container has no permission to create files in a root-owned `0755` host directory. If using Docker Desktop, rootless Docker, userns-remap, idmapped mounts, or filesystem/network volumes, identity mapping may differ; always inspect the actual configuration and verify from both sides when needed.

**Warning:** Using `chmod 777` on a host directory as a "quick fix" can grant write access to unrelated processes. Choose an appropriate owner/group or ACL and restrict mounts to actual needs.

### 5.3. Docker-Managed Volumes

A Docker-managed volume is a storage object managed by Docker. When a new, empty volume is mounted onto a path that already has data in the image, Docker may **copy the initial contents of the image into the volume via default initialization behavior**; this differs from bind mounts. Depending on how it is created/mounted, copy-up can be disabled (e.g., the `volume-nocopy` option), and pre-existing data retains its existing metadata.

Therefore, do not assume every volume gets its ownership from the Dockerfile or always defaults to root. Verify the actual state using `stat`, mount information, and the driver type.

### 5.4. Kubernetes Volumes

Kubernetes has many volume types: `emptyDir`, PersistentVolume (PVC/CSI), Secret, ConfigMap, projected, hostPath, etc. The ability to change ownership/mode varies by volume type and driver. Specifically:

- `fsGroup` can provide access to certain volumes as a supplementary group and, for supported volume types, Kubernetes/CSI applies appropriate ownership/permissions at mount time.
- `fsGroup` **is not a universal `chown -R` command** for the image root filesystem, arbitrary bind mounts, or every storage backend.
- Projected Secret/ConfigMap volumes are typically mounted **read-only** and manage file modes via their own mechanisms. Do not build workflows that require running `chmod/chown` directly on those mounts.
- For PVCs handled by a CSI driver, check `fsGroupPolicy`, ownership delegation mechanisms, and driver status before expecting ownership changes.

## 6. Least-Privilege Permission Architecture

A sound strategy classifies **what the application needs to read** and **what it needs to write**, then grants permissions precisely:

| Object | Typical Need | Recommended Design |
|---|---|---|
| Code, binaries, dependencies | Read/execute, do not modify at runtime | Root-owned or build-owned, appropriate read/exec modes, read-only root filesystem |
| Application data directory | Read/write by the application process | Application UID owner or controlled group grant, restrictive mode |
| Temporary directory | Write within required bounds | Separate ephemeral volume like `emptyDir` with appropriate quota/limits |
| Secrets | Readable only by the receiving process | Minimal mount/identity, mode `0400`/`0440` depending on owner/group; never embed in image |
| Logs | Prefer stdout/stderr; write to file only if mandatory | Do not open write permissions across the entire image just for log files |
| Shared data between processes | Authorized group shares access | Shared GID, mode `2770`/`0660`, or managed ACLs |
| Host path / host socket | Most applications do not need this | Avoid mounting; if mandatory, establish a dedicated threat model and strict limits |

**Principle:** Separate permissions for *read code*, *write state*, *read secret*, *execute binary*, *call Kubernetes API*, and *connect network*. A non-root UID can still be compromised; restricting these permissions limits the blast radius.

### 6.1. Prefer Stable, Consistent UID/GIDs

For applications that need to write persistent data, pick an explicit UID/GID and keep it consistent between the Dockerfile and manifests, or use official volume permission management mechanisms. Do not rely on `app`/`www-data` names on the host or across different images because they may map to different numbers.

There is no "inherently secure UID" like 1000 or 10001. Choosing a non-zero UID avoids default root privileges in the corresponding namespace; **real security comes from file/volume permissions, isolation, and combined control layers**.

### 6.2. Separate Execution Directories from Writable Directories

Designs are generally easier to secure when structured as:

~~~text
/opt/orders/             code/binaries, read-only
/var/lib/orders/         persistent data, dedicated writable volume
/tmp/orders/             temporary data, bounded volume
/run/secrets/...         secret mount, read-only, restricted readers
~~~

Avoid having a single `WORKDIR` containing code, credential files, logs, and runtime data and then granting `0777` everywhere because of file write errors.

## 7. Dockerfile Example: Creating User/Group and Setting Permissions at Build Time

Assume a Python application with `app.py` and `requirements.txt`, serving an API on port 8080, without needing to write to the source tree.

### 7.1. Problematic Pattern to Recognize

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
RUN chmod -R 777 /app
CMD ["python", "app.py"]
~~~

Design flaws:

1. No `USER` is set; if the base image does not change the identity, the runtime may run as UID 0.
2. `COPY . .` risks pulling unintended files from the build context if `.dockerignore` is not configured.
3. `chmod -R 777` gives every process write access to code/config, creating opportunities to modify contents if the workload is compromised.
4. The image leaves code broadly writable yet fails to guarantee permissions on **volumes mounted at runtime**.
5. There is no plan separating read-only paths from paths the application needs to write to.

### 7.2. Improved Pattern

~~~dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --home-dir /home/app --shell /usr/sbin/nologin app

WORKDIR /opt/orders
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/orders

COPY --chown=0:0 app.py /opt/orders/app.py
RUN chmod 0644 /opt/orders/app.py \
    && chmod 0755 /opt/orders

USER 10001:10001
EXPOSE 8080
CMD ["python", "/opt/orders/app.py"]
~~~

Explanation:

- `groupadd`/`useradd` creates convenient name mappings for the app and tools, with numeric UID/GID declared explicitly.
- Python dependencies are installed while build privileges are appropriate; the application runs with UID/GID 10001.
- Code belongs to root, with a mode allowing the app to read without writing under normal permissions. Being root-owned **does not prevent** a UID 10001 process from reading a `0644` file when the directories along the path allow traversal.
- `/var/lib/orders` belongs to 10001:10001, mode `0750`, reserved for runtime data. If replaced by a volume, permissions on the mount must be handled separately.
- `USER 10001:10001` gives the image an explicit default identity; Kubernetes can still override it.

**Characteristics of this pattern:** This is an example for learning file permissions, not a complete production Dockerfile. In real environments, pin the base image by verified digest, manage dependency locks and hashes, scan images/SBOMs, optimize the build context, and protect the registry. `groupadd`/`useradd` commands depend on the base image; with `distroless`/`scratch`, you can run a numeric UID without those utilities, provided the runtime/application is compatible.

### 7.3. Verifying the Image in Docker

~~~bash
docker build -t orders-permissions:lab .

# Username "app" is not required to use numeric UID/GID
docker run --rm --entrypoint id orders-permissions:lab

# Inspect metadata if the image includes stat and a shell
docker run --rm --entrypoint sh orders-permissions:lab \
  -c "id; stat -c '%a %u:%g %n' /opt/orders /opt/orders/app.py /var/lib/orders"
~~~

Expected result: the process runs as UID/GID 10001, code belongs to UID/GID 0, and `/var/lib/orders` belongs to 10001:10001. If a minimal image lacks `sh`, `id`, or `stat`, that does not mean it lacks a UID/GID; use appropriate debug tools in a lab environment or inspect image/Pod metadata without arbitrarily modifying production containers.

### 7.4. Runtime Overriding the Image USER

Docker can override the default user:

~~~bash
docker run --rm --user 12001:12001 --entrypoint id orders-permissions:lab
~~~

The command above instructs the process to run as UID/GID 12001; it **does not automatically chown** `/var/lib/orders`, which belongs to 10001. The likely outcome: the program can no longer write data unless an appropriate group/ACL exists. Effective permissions must be evaluated alongside mount permissions, not just by looking at the `--user` flag.

## 8. Working with Volumes: When Runtime Ownership Breaks Expectations

### 8.1. Bind Mounts and Write Errors

Example on a Linux host, with a test directory already created at `$PWD/lab-data`. In practice, the directory may be created with the developer's UID/GID; metadata depends on the OS and mapping mechanism.

~~~bash
mkdir -p lab-data

docker run --rm --user 10001:10001 \
  --mount "type=bind,src=$PWD/lab-data,dst=/var/lib/orders" \
  --entrypoint sh orders-permissions:lab \
  -c 'id; stat -c "%a %u:%g %n" /var/lib/orders; touch /var/lib/orders/test.txt'
~~~

If you see `Permission denied`, first inspect owner/mode on both the host and inside the container. Depending on the Docker Desktop platform and user namespaces, numeric UID/GIDs may be mapped; do not infer solely from displayed usernames.

One **remediation approach** in a lab environment is granting appropriate ownership to a directory dedicated exclusively to the application:

~~~bash
# Example only for a lab-data directory you intentionally created,
# on a Linux host where you have administrative rights over this directory.
sudo chown 10001:10001 lab-data
sudo chmod 0750 lab-data
~~~

**Do not indiscriminately apply** `chown -R`/`chmod -R` on production data directories, especially on hostPath, NFS, or PVCs serving multiple Pods. Such operations can unexpectedly alter permissions, cause downtime, or break access for other components. For shared volumes, consider groups/ACLs or storage provisioning mechanisms.

### 8.2. Sharing via GID Instead of Opening Access to Everyone

Suppose two processes need to write to the `/shared` directory together. One design is:

~~~bash
# Illustration for a directory owned by the practitioner in the lab
chgrp 20001 shared
chmod 2770 shared
~~~

Mode `2770` grants `rwx` to owner and group, blocks others, and sets a **setgid directory** so new entries generally inherit group `20001`. However, if a new file is created with `umask 0077`, the group still lacks read/write access; you must check `umask`, default ACLs, and application behavior. Group 20001 must actually be in the process's group list.

### 8.3. Mount Permissions vs. Application Permissions

A mount can deny writes because:

- The filesystem/mount is **read-only**, even when `ls -l` shows `rwx`.
- ACLs/SELinux/AppArmor or NFS export policies block the operation.
- UID/GID remapping differs from expectations.
- The root filesystem allows writes, but the mounted path comes from a storage backend with its own policy.
- Full storage, quota limits, or inode exhaustion also cause write failures, typically with a **different error code** than `EACCES`.

Do not apply a single one-size-fits-all fix to every error.

## 9. Kubernetes: runAsUser, runAsGroup, fsGroup, and securityContext

Kubernetes allows configuring identity at both the **Pod** and **container** levels. `runAsUser`/`runAsGroup` fields set at the container level can override corresponding Pod-level values when both are present. `fsGroup` is a **Pod securityContext** field intended for volume permission needs.

| Field | Typical Location | Meaning | What It Does Not Do Automatically |
|---|---|---|---|
| `runAsNonRoot: true` | Pod or container `securityContext` | Requires runtime not to run process under UID 0 | Does not create users, change file owners, or narrow RBAC/network |
| `runAsUser: 10001` | Pod or container | Sets UID when running the process | Does not automatically set primary GID to 10001 |
| `runAsGroup: 10001` | Pod or container | Sets primary GID when running the process | Does not automatically change group owner of an entire volume |
| `supplementalGroups: [20001]` | Pod | Adds supplementary groups to processes in the Pod | Does not guarantee files/volumes belong to that group |
| `fsGroup: 20001` | Pod | Uses group for volume access; can apply ownership/permissions on supported volumes | Does not modify the entire image filesystem; does not apply to all drivers |
| `fsGroupChangePolicy: OnRootMismatch` | Pod | Can reduce ownership-change overhead for certain supported volumes | Does not guarantee every CSI driver performs `chown` the way kubelet does |

### 9.1. Sample Pod Manifest for a Non-Root Application

Assume the image is built for UID/GID 10001 and the application writes data to `/var/lib/orders`. This is an **illustrative** configuration; replace placeholders with an approved digest before deploying:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-lab
  namespace: demo
  labels:
    app: orders-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.org/team/orders-api@sha256:<digest-duoc-duyet>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: state
          mountPath: /var/lib/orders
        - name: temporary
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: state
      emptyDir:
        sizeLimit: 128Mi
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
~~~

**Reading the configuration accurately:**

1. `runAsUser`/`runAsGroup` set the process's UID and primary GID. Declaring `runAsNonRoot` expresses and enforces the requirement not to use UID 0.
2. `fsGroup: 20001` provides a supplementary group and assists access permissions on applicable volumes. With standard `emptyDir`, Kubernetes supports volume permissions; still read back metadata in the actual environment.
3. The example uses `emptyDir`, so `fsGroupChangePolicy` is not declared. This field **has no effect on ephemeral volumes such as Secret, ConfigMap, and emptyDir**. For certain persistent volumes whose ownership is managed by kubelet, `fsGroupChangePolicy: OnRootMismatch` can be considered to reduce permission-processing overhead; CSI behavior may differ.
4. The root filesystem is read-only, while two `emptyDir` volumes are used for state and temporary data. `emptyDir` is **not persistent** after the Pod is removed; do not use it for data requiring long-term retention.
5. `drop: ["ALL"]`, `allowPrivilegeEscalation: false`, and `seccompProfile: RuntimeDefault` help reduce impact if the image contains untrusted code.
6. The example does not mount a service account token because the application is assumed not to call the Kubernetes API. In real applications, if API access is needed, configure minimal identity/RBAC.

### 9.2. Crucial Distinction: runAsGroup vs. fsGroup

Suppose inside the container:

~~~text
id                 -> uid=10001 gid=10001 groups=10001,20001
file A             -> owner=0:10001  mode=0660
file B (volume)    -> owner=0:20001  mode=0660
file C             -> owner=0:0      mode=0600
~~~

Under basic DAC, the process can read/write A via its primary group, B via `fsGroup`/supplementary group, and **cannot** read C without additional permissions or a DAC-bypassing capability. `fsGroup` does not make the process "become root"; nor does it bypass root-owned `0600`.

Do not set only `runAsUser` and assume the primary GID will match that number. If `runAsGroup` is not declared, in some configurations the primary GID may remain 0. This expands read access to root-group-owned files when modes allow; therefore, inspect the **actual** `id` output and set the primary group explicitly.

### 9.3. Supplemental Groups May Come from the Image

Kubernetes may merge supplementary groups declared in the Pod with groups from `/etc/group` inside the image, depending on the group policy mechanism and version. This can make the process's group list **broader than expected from YAML alone**.

Inspect the actual running groups and, when supported by the cluster, consider supplemental group policies that restrict unwanted merging. Do not infer the full group list solely from `fsGroup`/`supplementalGroups` in the Pod spec.

### 9.4. PVC/CSI and fsGroupChangePolicy

On large persistent volumes, recursively changing permissions on mount can be time-consuming. `fsGroupChangePolicy: OnRootMismatch` instructs kubelet to consider changing permissions only when the volume root directory's metadata does not match expected conditions, **for volume types where kubelet handles ownership changes**. This field has no effect on ephemeral volumes such as `emptyDir`, Secret, and ConfigMap.

However:

- Some CSI drivers handle permissions at mount time using `fsGroupPolicy` configuration or apply `fsGroup` themselves; when group application is delegated to the driver, `fsGroupChangePolicy` does not control the `chown` chain the way kubelet does.
- For NFS or storage with its own permission mechanisms, server/export policies and UID/GID mapping rules may govern accessibility; storage vendor guidance may be needed.
- Do not force `chown -R` on a shared PVC while multiple Pods are active. Ownership changes can cause disruptions or create race conditions.
- Measure mount duration, permissions of newly created files, and effects after Pod restart/migration rather than only validating YAML syntax.

## 10. Secrets, ConfigMaps, and Read Permissions Inside Containers

Secret security does not end with storing data in a Kubernetes Secret or external secret manager. If a process has permission to read a secret file, **code running under that same process identity can also read it**. Thus, even with `runAsNonRoot: true`, a compromised application can still extract secrets needed for its operation.

Principles:

- Never put credentials into `COPY`, layers, image history, Dockerfile `ARG`/`ENV`, or build logs. Secrets baked into a layer are not safely removed merely by running `rm` in a later layer.
- Secret mounts are usually **read-only**; the displayed mode must match the user/group reading the file. The `defaultMode` field in a Secret volume sets the default mode for created files and can be written as `0400` or `0440` in YAML (mind octal syntax), though actual owner/group still must be verified.
- `defaultMode: 0400` does not guarantee a UID 10001 process can read the file if it is root-owned without a corresponding ownership mechanism.
- Do not make secrets world-readable with `0644` just to silence errors; design file ownership, groups, and mount mechanisms properly.
- `automountServiceAccountToken: false` should be used on Pods that do not need to call the Kubernetes API; if required, restrict RBAC and token lifetime.
- Consider expiration, rotation, service account permissions, secret leak detection, and revocation capabilities.

Conceptual example of a Secret volume (containing no real secret values):

~~~yaml
volumes:
  - name: credentials
    secret:
      secretName: orders-client-credentials
      defaultMode: 0440
containers:
  - name: api
    volumeMounts:
      - name: credentials
        mountPath: /run/orders-secrets
        readOnly: true
~~~

This is an **illustrative YAML snippet**, not a complete Pod manifest. Whether a UID 10001 application can read the file depends on ownership/group/`fsGroup` and volume handling on the cluster; it must be tested in practice. When unsuitable, consider supported secret delivery mechanisms rather than enabling privileges or opening permissions to others.

## 11. Control Mechanisms Beyond rwx Bits

Mode bits are foundational, yet they cannot represent every kernel decision:

| Mechanism | Impact on Access | When to Check |
|---|---|---|
| POSIX ACL | Grants fine-grained permissions beyond owner/group/others; ACL mask can reduce effective permissions | `ls -l` shows a `+` sign; mode looks adequate yet access is denied |
| Linux capabilities | E.g., `CAP_DAC_OVERRIDE` or `CAP_DAC_READ_SEARCH` can bypass corresponding DAC checks if granted and effective | Running as root/privileged or container has extra capabilities |
| SELinux/AppArmor | MAC policies restrict actions even when mode/owner allow | LSM denial logs exist, especially on hosts with SELinux enforcing |
| Mount flags | `ro`, `noexec`, `nosuid`, and other options limit operations | Executable fails to run, filesystem mode allows write but mount is read-only |
| User namespace/idmapped mount | Different UID/GID mapping between container and host | Rootless runtime, userns-remap, container sees "unfamiliar" owner |
| Network filesystem | Permissions also affected by server/export and identity mapping | NFS PVC or remote storage driver denies `chown`/write |
| Kubernetes policy | Admission, Pod Security Standards, or runtime policy can block privileged configurations | Pod fails creation or is rejected by policy before running |

**Important example:** UID 0 with `CAP_DAC_OVERRIDE` can bypass many DAC permission checks within the corresponding namespace/scope. This explains why running an app as root can make errors "disappear" even though file owner/mode remain wrong — yet that fix increases risk, especially if mounts hold sensitive data.

## 12. Evidence-Based Permission Troubleshooting Procedure

### Step 1 — Identify the Operation and Error Code

From application logs, record the exact path, operation (open/read/write/create/rename/delete/execute), and error:

| Symptom | First Hypothesis | Do Not Jump to Conclusions |
|---|---|---|
| `EACCES` / `Permission denied` | Missing DAC/ACL/traverse permission or denied by security policy | Do not assume `chmod 777` is missing |
| `EPERM` / `Operation not permitted` | Action disallowed by capabilities, ownership, policy, or filesystem | Do not automatically conclude `privileged` is needed |
| `EROFS` / `Read-only file system` | Root filesystem/volume/mount is set read-only | `chown/chmod` will fix it |
| `ENOENT` / `No such file or directory` | File/path does not exist, broken symlink, or different path in container | Always a permission error |
| `ENOSPC` / `No space left on device` | Disk space, quota, or inodes exhausted | UID/GID error |

### Step 2 — Identify the Running Identity

If the container has appropriate POSIX utilities and you have permission to inspect:

~~~bash
id
umask
cat /proc/self/status
~~~

In `/proc/self/status`, pay attention to `Uid:`, `Gid:`, `Groups:`, and `CapEff:`. This reflects the **process executing the inspection command**; if the application spawns multiple processes or changes UID/GID itself, inspect the credentials of the exact process encountering the error.

In Kubernetes, inspect configuration on the API server (read-only):

~~~bash
kubectl get pod orders-api-lab -n demo -o yaml
kubectl describe pod orders-api-lab -n demo
kubectl exec -n demo orders-api-lab -c api -- id
~~~

`kubectl exec` requires RBAC permissions and the `id` utility inside the image. For minimal images lacking commands, use logs, process metadata, and organization-approved debugging tools. Avoid attaching shells/root to production workloads just for testing.

### Step 3 — Inspect Owner/Mode of the File and All Ancestor Directories

~~~bash
stat -c '%F %a %u:%g %n' /var /var/lib /var/lib/orders
stat -c '%F %a %u:%g %n' /var/lib/orders/state.json
namei -l /var/lib/orders/state.json
~~~

`namei` may not be pre-installed. If the file does not yet exist due to a creation error, check the **parent directory** first; running `stat` on a non-existent file returning `ENOENT` is normal behavior.

Distinguish between:

- Cannot traverse an ancestor directory due to missing `x`.
- Cannot create a file because the target directory lacks `w+x`.
- Cannot modify an existing file because owner/group/others or ACLs do not grant `w`.
- Cannot delete a file despite the file mode having `w` because the parent directory lacks `w+x` or has the sticky bit set.

### Step 4 — Identify Mounts and Additional Protections

In a test environment, depending on the image and granted permissions:

~~~bash
cat /proc/self/mountinfo
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

On a Linux host with appropriate tools, inspect ACLs with `getfacl`; on SELinux systems, inspect host-provided audit denials. Do not arbitrarily relabel a hostPath or disable SELinux/AppArmor to quickly work around a permission error.

In Kubernetes, inspect `volumes`, `volumeMounts`, `securityContext`, and PV/PVC/CSI characteristics; having `fsGroup` in the Pod spec does not substitute for observing the filesystem.

### Step 5 — Choose the Smallest Change and Verify

Example decisions:

| Verified Root Cause | Resolution Direction | Post-Fix Verification |
|---|---|---|
| File in image belongs to root, app needs **read** | Grant mode `0644` or appropriate group read | App can read; cannot write code |
| Image data directory is root-owned, app needs write | Create/chown **only that directory** at build stage; mode `0750` or minimal required | App can write data; code remains read-only |
| Host bind mount UID/GID mismatch | Adjust host ownership/ACL within dedicated scope or map user appropriately | Both host and container access per their respective roles |
| Shared group volume misconfigured | Verify driver, use group/`fsGroup` or proper provisioning | Group has needed rights; others are not opened |
| Read-only root filesystem while app writes cache | Provide `emptyDir` only at cache path; set resource limits | App functions; other paths remain read-only |
| Secret file root-only, non-root app needs it | Grant via proper group/owner and minimal mode through mount mechanism | Intended app reads it; other processes lack excess rights |
| LSM or ACL denies access | Adjust proper policy/ACL after investigating the denial | Error resolved without disabling system protection |

After fixing, test both **application functionality** and denial behavior: unauthorized UIDs must fail to read/write protected files. A test that only proves "the app runs" is insufficient to evaluate least privilege.

## 13. Guided Practice: From Permission Error to Proper Configuration

All labs operate strictly in dedicated environments with dummy data. Never mount sensitive host paths, use production secrets, or change permissions on directories shared by others.

### Lab A — Predict Permissions from Modes

Suppose:

~~~text
/srv/                         root:root       0755
/srv/orders/                  10001:20001     0750
/srv/orders/report.csv        10001:20001     0640
/srv/orders/inbox/            10001:20001     2770
~~~

Three processes:

- **P1:** UID 10001, GID 10001.
- **P2:** UID 10002, GID 30000, supplementary group 20001.
- **P3:** UID 10003, GID 30000, without group 20001.

Answer:

1. Can P1 and P2 read `report.csv`? Can P3 check if the file exists given its path?
2. Can P2 modify `report.csv`? Can it create a new file in `inbox`?
3. Can P1 delete `report.csv` if `/srv/orders` is `0750`?
4. If P2 creates a file in `inbox` with `umask 0077`, is P1 guaranteed to be able to read the new file?

**Suggested answers:** P1 reads/writes report as owner; P2 only reads report via group; P3 lacks `x` permission to traverse `/srv/orders` and thus cannot access via this path. P2 cannot modify the `0640` report but can create entries in `inbox` thanks to group `rwx`. P1 has `w+x` on `/srv/orders` and can delete the report entry, assuming no additional constraints. A new file from P2 may receive group 20001 due to setgid, but `umask 0077` usually makes files readable/writable only by the owner, so **P1 is not guaranteed to be able to read it**.

### Lab B — Inspect Before Fixing

In a lab container with a shell and `stat`:

~~~bash
id
umask
stat -c '%a %u:%g %n' /opt/orders /opt/orders/app.py /var/lib/orders
touch /var/lib/orders/probe.txt
stat -c '%a %u:%g %n' /var/lib/orders/probe.txt
~~~

If `touch` fails, record the error and analyze using Steps 1–4 from the previous section. If it succeeds, check whether the new file's group/mode matches sharing policy. Remove the probe file when finishing the lab and ensure it contains no sensitive data.

### Lab C — Compare Three Identity Configurations

Compare three options with the same image:

| Option | Process Credentials | Expected Outcome When Volume Data Is 10001:10001 Mode `0750` |
|---|---|---|
| A — Use `USER 10001:10001` in image | 10001:10001 | Can write if mount does not alter owner/mode and policy does not block |
| B — Override `--user 12001:12001` | 12001:12001 | Cannot write under basic DAC unless permitted by group/ACL |
| C — Pod `runAsUser: 12001` + `fsGroup: 10001` | UID 12001, may belong to group 10001 | Possible via group **only if** directory grants group `w+x` and volume driver supports it; `0750` does not let group write |

**Key distinction:** In C, adding a group only grants access via **group bits**, whereas mode `0750` is `r-x` for group; thus adding `fsGroup` alone **still does not grant write permission**. You must redesign owner/mode or volume provisioning within minimal bounds.

### Lab D — Security Mindset When Changing UID/GID

A development team proposes: "Let every Pod run as root, because the CSI volume won't let UID 10001 write." Design alternative solutions with at least three options:

1. Prove whether the error is DAC or driver-related; inspect PV/PVC, `fsGroupPolicy`, ownership, and mount.
2. If storage supports it, use `fsGroup`, a coordinated group, and appropriate mode; evaluate impact on existing workloads.
3. If the backend requires custom provisioning, standardize volume/owner creation through an approved administrative mechanism.
4. If an init container is needed to fix permissions, scope it strictly to the exact volume/path, permissions, and timing, control race conditions, measure duration, and do not run broad root for the main application.

The accepted option must explicitly document **which change enabled writing** and **which permissions remain restricted afterwards**.

## 14. Common Thinking Errors

| Misconception | Accurate Analysis |
|---|---|
| "Username `app` is the same, so two images share the same permissions." | The kernel uses numeric UID/GIDs and namespace mappings; names may map differently. |
| "Changing `USER` in the Dockerfile makes existing files belong to the new user." | `USER` changes instruction/process identity; existing file ownership does not change automatically. |
| "`runAsUser` is enough; no need to think about groups." | Primary/supplementary groups can determine read/write access; set and verify `runAsGroup`. |
| "`fsGroup` fixes every volume error." | Effect depends on volume type, CSI, and actual permissions; it does not alter the entire image filesystem. |
| "File mode `0644` means the app can always read it." | Missing `x` on a parent directory, ACL/LSM, or mount policy can deny access. |
| "Nobody can delete a `0444` file." | Deleting an entry depends on parent directory permissions and additional constraints. |
| "`chmod 777` is safe inside a container." | Other workloads or a compromised process can write arbitrary content into shared mounts. |
| "Without UID 0, nothing can be abused." | Secrets, network, RBAC, Linux capabilities, and writable paths still determine impact. |
| "Read-only root filesystem means nothing can be written anywhere." | Mounted volumes/`emptyDir` may still be writable; this is often required by apps. |
| "The Dockerfile already ran `chown`, so the PVC definitely has the right owner." | Mounted volume metadata can mask the directory prepared inside the image. |
| "Running as root stops `Permission denied`, so it is the best fix." | Root/capabilities can bypass DAC in some cases, but this expands the blast radius and masks misconfiguration. |

## 15. Implementation and Review Checklist

- [ ] Identify the UID, primary GID, and supplementary groups used by the **actual process**; do not rely solely on usernames or the Dockerfile.
- [ ] Run the application non-root when compatible; avoid granting `privileged` and unnecessary capabilities.
- [ ] Explicitly specify which directories are readable, executable, and writable; do not open write access to code/config that should not change.
- [ ] Apply `COPY --chown`, `install -d -m -o -g`, or equivalent build mechanisms where appropriate; ensure syntax does not depend on nonexistent usernames.
- [ ] Verify owner/mode and `x` traversal across the **entire path**, accounting for ACLs and `umask` when needed.
- [ ] Separate image filesystem from volume mounts; verify actual volume metadata upon deployment.
- [ ] In Kubernetes, declare `runAsNonRoot`, `runAsUser`, `runAsGroup`, and `fsGroup` where suitable and understand CSI support limits.
- [ ] Secrets are readable only by the exact required identity/group; never bake secrets into images or open `others` permissions to silence errors.
- [ ] Combine `readOnlyRootFilesystem`, dedicated writable mounts, seccomp, reduced capabilities, RBAC, and network policies according to the real architecture.
- [ ] Test behavior across Pod restarts, node shifts, image updates, and existing PVC mounts; avoid configurations that only work on a developer laptop.
- [ ] Maintain logs/telemetry to detect sensitive file reads or unexpected file writes after a workload is compromised.
- [ ] When encountering permission errors, record **evidence** (UID/GID, mode, mount, operation, errno) before proposing changes; verify unauthorized access remains denied after the fix.

## 16. Summary

**UID/GID are numeric identities; ownership and mode are attributes of files/directories; effective permissions are the outcome of checking those two sides in the context of the kernel, mounts, and system policies.** Switching processes to non-root is an important risk-reduction step, yet without matching file and volume permission design, the application may fail to operate; if errors are "fixed" with overly broad permissions, the original security goal is defeated.

In DevSecOps container security, permission management must span **image build → verifiable image distribution → Pod deployment → volume and secret attachment → runtime monitoring**. Lock down permissions by **exact path and exact identity**, verify actual runtime state, and link anomalous detections to an incident response plan. This lays the groundwork for further study of Linux capabilities, seccomp, Pod Security Standards, secrets, and defense-in-depth workload protection.

## References for Cross-Checking During Practice

1. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved UID/GID, filesystem IDs, and supplementary groups.
2. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): ownership, mode, permission bits, and special inode bits.
3. [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): how the kernel traverses path components and directory `x` permissions.
4. [Linux man-pages — umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html): principles of mode creation for files/directories.
5. [Dockerfile reference — USER and COPY](https://docs.docker.com/reference/dockerfile/): setting user/group and file ownership in images.
6. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): relationship between host paths and container filesystem, mount permissions.
7. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, volume permissions, and security context.
8. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): persistent volume model and CSI interaction.
9. [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/): secret mounts and file read permissions.
10. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): least-privilege principles and container protection layers.

> **Verification Scope:** Practice commands are illustrated for standard Linux/Docker/Kubernetes setups. Behavior of ACLs, user namespaces, rootless runtimes, CSI, host OS, base images, and Kubernetes versions may vary; verify against documentation and actual results in an authorized environment before changing permissions in production.
