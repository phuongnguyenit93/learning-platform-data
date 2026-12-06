# Configuring File Permissions, fsGroup, and Application Compatibility in Kubernetes

## Learning Objectives

An application that runs well in Docker or on a virtual machine can encounter `Permission denied` when deployed to Kubernetes with a PersistentVolumeClaim (PVC). Sometimes the root cause is not the Pod or Service, but **UID/GID, permission bits, volume mount mode, and CSI driver behavior**. Adding `securityContext.fsGroup` can solve some cases, but it is not a `chown` operation guaranteed to work across every storage type.

This lesson belongs to the **Persistent Storage** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understanding orchestration mechanisms from Pod, Deployment, and Service to storage, scheduling, RBAC, and autoscaling, while practicing workload deployment, updates, monitoring, and troubleshooting according to **desired state and safe operations**.

After this lesson, you will be able to:

1. Read Linux permissions using `id`, `ls -ln`, and `stat`, and distinguish UID, primary GID, supplementary groups, and owner/group/other permissions.
2. Understand the scope of `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups`, and `supplementalGroupsPolicy` in Pod/container `securityContext`.
3. Explain when `fsGroup` helps a non-root container write to a PVC, and when it **does not change ownership** of existing data.
4. Compare `fsGroupChangePolicy: Always` and `OnRootMismatch`, the performance of recursive ownership changes, and limitations when a CSI driver is responsible for mounting.
5. Understand the role of `CSIDriver.spec.fsGroupPolicy`, CSI `VOLUME_MOUNT_GROUP`, NFS root-squash, volume access modes, filesystem type, SELinux, and platform policies.
6. Evaluate application-specific file permission requirements (databases, caches, JVMs, web servers, init containers, and sidecars), rather than applying one configuration to every image.
7. Practice with a PVC in a lab namespace: create a file from a non-root process, inspect GID/mode, and verify that the file remains when the **Pod is deleted and recreated** using the same PVC.
8. Diagnose `FailedMount`, `ContainerCreating`, `CrashLoopBackOff`, `Read-only file system`, `Permission denied`, and slow rollouts caused by ownership changes on large volumes.

## 1. Problem Statement: Kubernetes Does Not Automatically Make Every Volume Writable

Suppose an application runs under UID `10001` and primary GID `30001`. It mounts a PVC at `/var/lib/app`, but the directory on the underlying filesystem has:

~~~text
drwxr-xr-x  root root  /var/lib/app
~~~

Permission `0755` allows the **owner** to write, while group and others can only read/traverse. Process UID `10001` is not root and does not own the folder, so it cannot create new files directly in the folder. If the application needs to create `/var/lib/app/state.db`, the open/write operation can fail.

General model:

~~~mermaid
flowchart LR
    PVC["PVC in namespace"]
    PV["PV / StorageClass / CSI backend"]
    Node["Node mounts volume"]
    Pod["Pod<br/>runAsUser / fsGroup"]
    App["Process in container"]
    FS["Files and directories<br/>UID:GID, mode, ACL, SELinux"]
    PVC --> PV --> Node --> Pod --> App
    App -->|"access check"| FS
~~~

To solve this properly, separate three questions:

1. **Who is the process?** Effective UID/GID at runtime, supplementary groups, and related capabilities.
2. **Who owns the file?** Inode UID/GID/mode/ACL, permissions on **all parent directories**, filesystem, and mount options.
3. **Who manages PVC ownership?** Kubelet, CSI driver, storage server/exports, or the application's provisioning/init/migration workflow.

**Do not** treat `runAsNonRoot: true` or `fsGroup: 2000` as an automatic guarantee of write access on every PVC. Those are inputs to policy enforcement, while the actual outcome depends on the storage driver and existing permissions.

## 2. Linux File Permissions: Essential Foundation Before `fsGroup`

### 2.1. UID, GID, and Permission Bits

Each process has an **effective UID** and a **primary/effective GID**, along with a list of supplementary groups. Each inode on a Linux filesystem has a UID owner, GID group, permission bits, and may also have POSIX ACLs/xattrs/SELinux labels.

~~~bash
# Read-only inspection in a container or lab environment
id
id -u
id -g
id -G
ls -ldn /data
ls -ln /data
stat -c '%u:%g %a %n' /data
~~~

Example:

~~~text
uid=10001 gid=30001 groups=30001,20001
drwxrwx--- 2 0 20001 4096 /data
~~~

UID `10001` does not own `/data` (owner UID `0`), but **belongs to group `20001`**, and the directory has group write/execute permissions. The process can create files in the folder if there are no other restrictions such as ACLs, a read-only mount, SELinux, or backend permissions.

### 2.2. Reading Common Permission Modes

| Mode | Owner | Group | Others | Typical Meaning |
|---|---|---|---|---|
| `0700` | rwx | --- | --- | Only the owner UID can access the folder; supplementary groups do not help if not the owner. |
| `0755` | rwx | r-x | r-x | Readable/traversable, but only the owner can create files. |
| `0770` | rwx | rwx | --- | Owner and group can read/write/traverse. |
| `0775` | rwx | rwx | r-x | Group can write; others can only read/traverse. |
| `0640` | rw- | r-- | --- | File: group can read, not write. |
| `0660` | rw- | rw- | --- | File: owner and group can read/write. |

**For a directory**, the `x` permission allows passing through/traversing, and `w` usually needs to be paired with `x` to create/delete entries; for a **file**, `x` controls execution. Permissions on a file do not replace permissions to traverse parent directories.

For example, a file may have `0660`, but every parent directory must still grant the process traverse permission for the app to read it. This is a common cause when the mount directory has reasonable permissions, yet `/parent` in the image is `0700` for another user.

### 2.3. Ownership, ACLs, and SELinux Are Different Layers

- **Ownership/mode**: DAC (discretionary access control) permissions via UID/GID/permission bits.
- **POSIX ACL** (if supported by the filesystem): adds rules for specific users/groups; can change how the group mask is interpreted.
- **SELinux** (on nodes configured with SELinux): both process and file labels must allow the operation; `chmod 777` will not fix SELinux label denials.
- **Read-only mount**: even with mode `0777`, a process still cannot write to a read-only mount.
- **Storage server policy**: NFS exports, SMB ACLs, or NAS policies can deny writes regardless of what local mode appears to allow.

Therefore, seeing `ls -l` look "correct" while the app still gets `Permission denied` is not enough to conclude Kubernetes is at fault. You need to inspect the **mount type, server policy, security context, and node logs** within your granted permissions.

### 2.4. `umask`, Group Inheritance, and Setgid Directories

A process creating a new file does not necessarily use mode `0666` intact. `umask` masks out granted permission bits:

~~~bash
umask
umask 002
touch /data/example.txt
ls -ln /data/example.txt
~~~

With `umask 002`, files created with standard modes can be group-writable; with `umask 077`, files may be owner-only. Setting the **setgid bit** on a directory can make newly created files/subdirectories inherit the directory's group according to Linux filesystem semantics, helping containers with different primary GIDs write together.

~~~text
drwxrws---  root 20001 /data
       ^
       s indicates setgid on the directory
~~~

Do not assume every CSI/NFS/SMB backend behaves identically regarding `chmod`, setgid, and ACLs. If multiple processes write concurrently, verify the **actual GID of newly created files**, not only the GID of the root folder.

## 3. `securityContext`: Fields Affecting User/Group

### 3.1. Comparison Table

| Field | Where Is It Usually Set? | Effect | What It Does NOT Do Alone |
|---|---|---|---|
| `runAsUser` | Pod or container `securityContext` | Selects the UID for running the container process | Does not automatically `chown` data in the PVC. |
| `runAsGroup` | Pod or container `securityContext` | Selects the primary GID of the process | Does not automatically change the GID of all files in the volume. |
| `runAsNonRoot` | Pod or container `securityContext` | Requires the process not to run as root; checked by the runtime | Does not grant write permissions to the volume. |
| `fsGroup` | **Pod-level** `spec.securityContext` | Adds a GID to the process and requests group ownership management for supported volumes | Does not guarantee the driver will apply ownership on every volume. |
| `supplementalGroups` | **Pod-level** `spec.securityContext` | Adds supplementary GIDs to the process | Does not automatically `chown` the PVC to those GIDs. |
| `supplementalGroupsPolicy` | **Pod-level**, depending on Kubernetes/runtime support | `Merge`/`Strict` controls supplementary groups inherited from the image | Does not change ownership of existing stored files. |
| `fsGroupChangePolicy` | **Pod-level** `spec.securityContext` | Controls when kubelet checks/modifies permissions on supported volumes | Has no effect on certain ephemeral volumes or CSI delegated group mounts. |
| `allowPrivilegeEscalation` | Container `securityContext` | Blocks certain ways of gaining extra privileges after process start | Does not mean the process has write permissions on the PVC. |
| `readOnlyRootFilesystem` | Container `securityContext` | Makes the image root filesystem read-only | Does not turn an RW volume mount into RO if the volume is configured for writing. |

A `securityContext` field placed on a **container** can override certain Pod-level process fields. However, `fsGroup` can only be configured at the **Pod level**, not `containers[].securityContext.fsGroup`.

### 3.2. Example: Non-Root Process, PVC with Dedicated Owning Group

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Meaning:

- The process runs with UID `10001` and primary GID `30001`.
- `fsGroup: 20001` typically adds **supplementary group 20001** to the process.
- For filesystem volumes that **support the fsGroup mechanism**, kubelet or the CSI driver can prepare ownership/mode so group `20001` can use the PVC.
- `OnRootMismatch` is intended to reduce unnecessary recursive changes under matching conditions; it **does not guarantee every child file has the right permissions**.
- Hardening flags increase container isolation; they do not replace an actual file-write test on the PVC.

**Do not confuse `fsGroup` with `runAsGroup`.** You can use a primary GID different from the GID used for the volume. If the application requires files to belong to a specific GID or strictly checks owner UID, you must verify how new files are created and possibly adjust `runAsGroup`/`umask`/setgid or the data workflow.

### 3.3. Common Misconception: `runAsGroup` Is Not `chown`

If existing PVC data is:

~~~text
drwx------  postgres postgres  /var/lib/postgresql/data
~~~

Setting `runAsGroup: 20001` for process UID `10001` **does not** grant it permission to traverse a `0700` directory if the UID does not match the owner and there is no special ACL. Even if you add `fsGroup: 20001`, the driver might not support changing permissions, or an application like a database may require exact UID-based directory/data ownership.

Do not blindly fix this with `chmod -R 777`. You need to examine the image UID/GID, source data, mount filesystem, and how the driver manages ownership.

### 3.4. Supplementary Groups Automatically Merged from the Image

Traditionally, Kubernetes can **merge** groups defined in the image's `/etc/group` for the running user with the GIDs declared in the Pod. This can grant **unintended** file access permissions.

On Kubernetes/runtime versions that support `supplementalGroupsPolicy`:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    supplementalGroups: [40001]
    supplementalGroupsPolicy: Strict
~~~

- `Merge` is the default behavior if unconfigured: supplementary groups from the image may be merged.
- `Strict` only uses GIDs declared via `fsGroup`, `supplementalGroups`, and `runAsGroup`, without adding group memberships from the image.
- When using `Strict`, the **node/runtime must support it**; otherwise, a `SupplementalGroupsPolicyNotSupported` Event may appear and the Pod may fail to start on some versions.

This feature reached GA in Kubernetes v1.35, but you still must verify the **node/container runtime version** and API in use. Do not blindly add `Strict` to every production manifest assuming an older cluster or runtime already supports it.

Check inside the Pod:

~~~bash
id
id -G
cat /etc/group
~~~

`id` reflects the actual process, whereas `/etc/group` describes the file in the image; they may differ. On clusters supporting the status field, you can inspect `status.containerStatuses[].user.linux`, keeping in mind that privileged processes can change identity after startup.

## 4. What Effect Does `fsGroup` Have on a PVC?

### 4.1. Two Effects to Separate

**Effect on the process:** `fsGroup` adds a group to the container process, enabling DAC permission checks when files have the matching GID.

**Effect on the volume:** for certain filesystem volume types, Kubernetes or the CSI driver adjusts group ownership/mount options and permissions so that the group can access the volume. This is not mandatory behavior across all PV types.

~~~mermaid
flowchart TD
    A["Pod securityContext<br/>fsGroup: 20001"]
    B["Process carries group 20001"]
    C{"Does Volume + CSI support<br/>fsGroup ownership/mount?"}
    D["Kubelet updates permissions<br/>per policy"]
    E["CSI driver mounts with group<br/>VOLUME_MOUNT_GROUP"]
    F["No automatic chown<br/>or backend disallows it"]
    G["Process accesses files<br/>per DAC/ACL/SELinux"]
    A --> B --> G
    A --> C
    C -->|"Kubelet-managed"| D --> G
    C -->|"CSI delegated"| E --> G
    C -->|"Unsupported"| F --> G
~~~

An application can succeed simply because its supplementary group matches data that **already has the appropriate group and group permissions**, even without any recursive ownership changes.

### 4.2. `fsGroupChangePolicy`: Reducing Overhead on Large Volumes

When kubelet is responsible for ownership, very large volumes with hundreds of thousands of files can cause **recursive** permission checks/adjustments to prolong volume mounting and Pod startup.

~~~yaml
spec:
  securityContext:
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
~~~

Two main values:

| Value | Behavior for Supported, Kubelet-Managed Volumes | Risks/Trade-offs |
|---|---|---|
| `Always` | On every mount, kubelet runs the ownership/permission adjustment process according to supported mechanisms | Can be slow on large datasets; not all volumes support it. |
| `OnRootMismatch` | Only performs recursive work when permissions/owner on the **root directory** do not match expected criteria | May skip child files with wrong permissions even if the root directory matches. |

`OnRootMismatch` is a **conditional optimization**, not a tool to repair corrupted permissions. If the root directory has the right group/mode while many files underneath have the wrong owner, this policy may not inspect all descendants. A controlled ownership migration or dedicated repair procedure is needed if data permissions are already mixed.

**Important limitation:** `fsGroupChangePolicy` only takes effect for volume types that **support fsGroup-managed ownership**; according to Kubernetes documentation, it **has no effect on ephemeral volumes such as `secret`, `configMap`, and `emptyDir`**, and **does not control** behavior when a CSI driver handles group mounting instead of kubelet.

### 4.3. CSI `VOLUME_MOUNT_GROUP` Delegation

A CSI driver can advertise the `VOLUME_MOUNT_GROUP` capability. When it does, kubelet **passes `fsGroup` to the CSI driver** and lets the driver handle mounting with the appropriate group, rather than recursively changing owner/mode on every file itself.

Consequences:

- `fsGroupChangePolicy` **is no longer the control knob for kubelet recursive chown** on this volume.
- Mount options, backend server, node OS, and driver implementation determine the actual result.
- If the app still gets `Permission denied`, check driver capabilities, mount options, actual owner/mode, and server policy; changing `fsGroupChangePolicy` will not fix driver-side issues.
- Read the **CSI driver release notes** and the StorageClass/PV documentation in use, not just Kubernetes API docs.

### 4.4. `CSIDriver.spec.fsGroupPolicy` Is Not `Pod.fsGroupChangePolicy`

Kubernetes has a cluster-scoped `CSIDriver` resource. Its `spec.fsGroupPolicy` field describes how kubelet decides whether to manage ownership for volumes provisioned by that CSI driver under applicable conditions.

| `CSIDriver.spec.fsGroupPolicy` | General Meaning |
|---|---|
| `ReadWriteOnceWithFSType` | Common default: considers whether access mode includes `ReadWriteOnce` and a filesystem type is present to decide whether to apply ownership. |
| `File` | Allows kubelet to attempt managing permissions for filesystem-based file volumes, not only the default case. |
| `None` | Kubernetes will not attempt to modify ownership/permissions based on `fsGroup` for that driver. |

This is a **cluster-level driver configuration**, not a field added by application teams in Pod YAML. If the driver supports `VOLUME_MOUNT_GROUP` delegation, the control flow differs as well: check the actual implementation rather than inferring solely from the policy name.

~~~bash
# Read-only; may require cluster admin permissions
kubectl get csidrivers
kubectl get csidriver DRIVER_NAME -o yaml
~~~

Do not modify `CSIDriver.fsGroupPolicy` on your own to fix a failing PVC without analysis from the platform admin or driver owner, as changes can affect **multiple workloads and namespaces** using that driver.

## 5. Why Can the Same `fsGroup` Config Work on One Disk and Fail on Another?

### 5.1. StorageClass/CSI and Actual Filesystem

Two PVCs both declaring `ReadWriteOnce` and `10Gi` but using different StorageClasses may have:

- Different drivers: block storage formatted as ext4/xfs, network filesystem, cloud file service, SMB/NFS, or specialized CSI drivers.
- Different formatting/mounting timing and mechanisms.
- Different filesystem owner/mode/ACL rules.
- Different mount options, `fsGroupPolicy`, and `VOLUME_MOUNT_GROUP` support.
- Storage server permissions that kubelet/nodes lack privileges to modify.

**Do not diagnose the issue by comparing Pod YAML alone.** Inspect the actual PVC/PV/StorageClass/CSIDriver within your permissions, along with logs and events.

### 5.2. NFS and Root-Squash

With NFS, the server may enable `root_squash`: operations from client UID 0 are not treated as true root by the server, and instead are mapped to an anonymous UID/GID. When a root init container tries to run `chown -R` on NFS:

~~~text
chown: changing ownership of '/data/...': Operation not permitted
~~~

That can be **intended protective behavior by the NFS server**, not a container missing `CAP_CHOWN`. Coordinate with the NFS administrator to:

- Pre-provision directories with standardized UID/GID.
- Assign appropriate permissions/ACLs on the server.
- Use managed export/mount policies so the application group has access.
- Avoid opening global permissions or disabling `root_squash` just to run one Pod.

If the server is NFSv4 with ACLs or complex identity mapping, `ls -ln` only shows part of the picture. Never run `chmod -R 777` on a multi-tenant share.

### 5.3. Volume Access Modes Are Not Unix File Permissions

| Access Mode on PVC | Meaning at Volume Layer | What It Does NOT Mean |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by **a single node** per backend/driver semantics | Does not guarantee only **one Pod** on that same node can read/write; does not replace file ACLs. |
| `ReadOnlyMany` (ROX) | Multiple nodes can mount read-only if supported by the backend | Does not make a `0600` file readable by every user. |
| `ReadWriteMany` (RWX) | Multiple nodes can mount read-write if supported by the backend | Does not automatically solve concurrent writes, locking, or group ownership. |
| `ReadWriteOncePod` (RWOP) | Only a single Pod can use the PVC where supported by CSI/Kubernetes | Does not fix UID/GID mismatches, and requires driver/version support. |

If a filesystem is mounted read-only, `fsGroup` will not let a process write. If an RWO PVC is already attached to another node, `Multi-Attach`/`FailedMount` errors are attachment/mount topology issues, **not** signs of a missing `fsGroup`.

### 5.4. `volumeMode: Block` Differs from Filesystem-Mounted PVCs

A PVC with `volumeMode: Block` exposes a **raw block device** to the container via `volumeDevices`; there is no directory tree mounted by kubelet like a Filesystem PVC, and no `/data` path on which to run `chown -R`.

In that case, the application or driver is responsible for reading/writing the raw block device appropriately, device access permissions, and runtime security constraints. Do not mechanically apply filesystem-volume solutions like `fsGroupChangePolicy: OnRootMismatch` to raw block workloads.

### 5.5. SELinux, Mount Options, Rootless Runtimes, and Node OS

A Pod with matching UID/GID can still fail to write files due to:

- SELinux labels failing access checks, especially when volumes are shared/relabeled on certain node OSes.
- The driver returning a **read-only** mount or backend-enforced RO.
- Filesystem out of space/inodes or hitting server quotas.
- User namespaces, idmapped mounts, or runtime identity mapping making UID/GID look different from the host.
- Windows platforms using Windows ACLs and identity models that differ from POSIX/Linux examples.

This lesson focuses on **Linux POSIX filesystems**. On Windows nodes, do not apply Linux `runAsUser`/`fsGroup` directly. For SELinux or idmapped mounts, consult version-specific documentation for Kubernetes, your CSI driver, and your node OS.

## 6. Compatibility with Applications and Container Images

### 6.1. An Application Needs More Than Just "Writable"

Depending on the software, validity checks may be stricter than `g+w`:

| Application Type | Potential Requirements | Why Verification Matters |
|---|---|---|
| Databases like PostgreSQL | Data directory requires matching owner UID; strict directory modes, init/startup may perform exact checks | `fsGroup` does not change owner UID to the database UID; overly permissive modes may even be rejected by the app. |
| JVM apps | Non-root user needs to write caches, heap dumps, temp files, logs at specific paths | `readOnlyRootFilesystem` and PVC mount paths can cause `java.io.tmpdir` or heap dumps to fail. |
| Web servers | Need to read content, write cache/pid files, and sometimes bind ports | Content often only needs RO; do not make the entire image/root filesystem RW. |
| Search/index engines | Many files, owner/group, mmap, file locks, disk performance | Recursive ownership changes across huge indexes can stall Pod startup; locking/topology risks also exist. |
| Batch processing jobs | Scratch workspace and persistent output, many files created by init/app | Mismatched UID/GID or `umask` can break downstream file-reading steps. |
| Upload/backup sidecars | Need file read and directory traverse permissions, not necessarily write access | Use supplementary groups/RO mounts as needed; avoid excessive sharing. |

Do not invent a single "Kubernetes standard UID" for every application. Obtain the real UID and data paths from **vetted images, software documentation, Helm charts/operators, and `id`/`stat` output**.

### 6.2. Images with `USER` and Pod Overrides via `runAsUser`

A Docker/OCI image may declare `USER 1000`, `USER app`, or default to root. When a Pod sets `runAsUser: 10001`, the runtime runs the process under UID 10001 if permitted. However, the image may have:

- Application directories created under owner UID 1000 in the Dockerfile.
- An entrypoint that runs `chown` on volumes and drops privileges, which fails if started directly under a non-root UID.
- Cache/log/pid files located in paths outside the mounted PVC.
- Username/home-directory lookup logic expecting an entry in `/etc/passwd`, whereas an arbitrary UID has no entry.
- Shell scripts checking specific owner permissions rather than accepting group write access alone.

Do not simply apply `runAsUser: 10001` across all applications without running **startup + readiness + read/write + restart** tests. If an image does not support arbitrary UIDs, prefer images designed for non-root execution rather than enabling privileged mode as a workaround.

### 6.3. For Databases, Owner UID Can Matter More Than fsGroup

Suppose legacy data was created under UID `999`/GID `999` with `0700` directory mode, and a new image version switches to UID `10001`:

~~~text
Before:
  /var/lib/db/data   999:999   0700

New Pod:
  runAsUser=10001
  runAsGroup=30001
  fsGroup=20001

Possible result:
  Permission denied / wrong ownership / unsafe permissions
~~~

`fsGroup` can help when both the filesystem and software accept **group-based access**; it does not force-change the owner UID of all files to match the new UID, and some applications reject group write permissions on data directories.

Proper approach:

1. Check container image/operator docs for the **official UID** and data directory ownership rules.
2. Inspect PV/PVC and data permissions with read-only tools; do not modify production data directly.
3. If owner UID/GID must be transitioned, plan a **data migration with backups, stopped writers, and a rollback plan**.
4. Test on a snapshot/cloned volume in staging using synthetic or authorized data.
5. Roll out the new version only after verifying startup, read/write, recovery, and permission checks.

### 6.4. `subPath`, Subdirectories, and Mounts Shadowing Image Content

Suppose a PVC is mounted using:

~~~yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app/state
    subPath: state
~~~

`subPath` points to a **subdirectory inside the PVC**, and that subdirectory may have a different UID/GID/mode from the volume's root directory. If `fsGroupChangePolicy: OnRootMismatch` sees the volume root has matching permissions while `state` does not, it may **not recursively fix subdirectories** in kubelet-managed cases.

Additionally, mounting a volume onto a path that already has content in the image **shadows the original content at that path**. If the entrypoint expects a pre-existing file from the image at `/var/lib/app/state`, mounting an empty PVC makes that file invisible even though it exists in the image.

Evaluate:

- Who creates the subdirectory and with what mode?
- Do the app and init container use the same `subPath` or different paths?
- Does the CSI backend support mount/chown semantics for that path?
- Should folders be prepared during provisioning/migration rather than runtime startup?

### 6.5. Multi-Container Pods: A Shared GID Does Not Replace Lock Semantics

A Pod has an app container with UID `10001` and a sidecar with UID `10002`, both belonging to `fsGroup=20001`. Both can read/write files with group `20001` and appropriate modes, but they **do not automatically get locks, transactions, or atomic writes**.

If the sidecar reads a file while the app is writing, it can observe partial data. Design for writing a temporary file -> `fsync`/rename -> reader consumes the completed file (when the filesystem supports the required semantics) and tracks processed state.

**If multiple Pods mount an RWX PVC**, the risk is even higher: separate directories/permissions by workload, and design locking, concurrent writers, recovery, and verify filesystem/server support. `fsGroup` does not resolve write conflicts.

### 6.6. `readOnlyRootFilesystem` with a Writable PVC

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
volumeMounts:
  - name: data
    mountPath: /var/lib/app
    readOnly: false
~~~

In principle, this configuration is valid: the image root filesystem is read-only, while the **separate PVC mount** can still be writable if Pod/volume/backend allow it. If the app needs temporary paths such as `/tmp`, provide an appropriate mount or configure the app not to write to the image root filesystem.

A `Read-only file system` error can come from:

- `volumeMounts` configured with `readOnly: true`.
- The PVC/PV/backend/CSI mounted RO.
- The app writing to the locked image root filesystem **rather than the PVC**.
- The node/storage remounting the filesystem read-only due to I/O errors.

Do not try to fix a truly RO mount just by adding `fsGroup`.

## 7. Permission Strategies from Safest to High Risk

### 7.1. Prefer Consistent Identity and Group at the Source

A typically stable strategy:

1. Choose a UID/GID **supported by the software** and standardize it in the image/chart/operator.
2. Use appropriate `runAsUser`/`runAsGroup` and a shared group if the volume needs sharing.
3. Provision volumes/directories with the right ownership from creation instead of `chown`-ing large file trees on every Pod start.
4. When CSI supports `fsGroup`, configure `fsGroup` and verify permissions on actual files.
5. For multiple Pods/namespaces, apply per-workload/tenant directory/volume/ACL isolation per multi-tenant design.

Getting file owner/group right from the start has **lower operational cost** than having every Pod alter permissions across the entire data tree at startup.

### 7.2. When to Use an Init Container to Fix Permissions

Some legacy applications require the data directory to have a specific owner UID that the storage backend and kubelet/CSI do **not** prepare automatically. A dedicated ownership-fixing init container can be considered **in approved environments**:

~~~yaml
# DESIGN SNIPPET ONLY — DO NOT APPLY TO PRODUCTION DATA.
initContainers:
  - name: prepare-permissions
    image: busybox:1.36
    command: ["sh", "-c", "chown 10001:20001 /data"]
    securityContext:
      runAsUser: 0
      allowPrivilegeEscalation: false
    volumeMounts:
      - name: data
        mountPath: /data
~~~

**Do not recommend this pattern by default.** It can:

- Be rejected by Pod Security Admission/RBAC/runtime policies.
- Fail on NFS `root_squash` or backends that disallow `chmod`/`chown`.
- Cause unintended ownership changes on shared data.
- Leave child files untouched if only the root directory is `chown`-ed.
- If changed to `chown -R` over millions of files, slow startup by minutes/hours and generate heavy I/O.
- Changing database UID/GID can violate app checks or break rollbacks to an older image.

Only use it with **approval, backup, path/data scoping, maintenance window, validation, and rollback**. Never switch the application container permanently to root just to work around a permission initialization step.

### 7.3. Why `chown -R` in `postStart` or Liveness Probes Is a Bad Idea

`postStart` is not a transactional migration mechanism with rollback; it can run concurrently as the main container starts and does not guarantee ordering relative to the entrypoint the way you might expect. `livenessProbe` must observe health, **not modify batches of files**.

If permissions must be repaired:

- Separate permission updates from request handling to avoid racing with writers.
- Budget IOPS/time and handle interruptions cleanly.
- Modify only the necessary subtrees/UID/GID/modes.
- Ensure idempotency: retrying after a crash does not corrupt state.
- Track progress and verify remaining mismatched files.

### 7.4. `fsGroupChangePolicy: OnRootMismatch` Does Not Replace a Migration Process

If the root directory matches while files underneath have mixed permissions:

~~~text
/data          root:20001 2770   (correct)
/data/a.db     999:999    0600   (wrong for UID 10001)
/data/sub/b    999:999    0600   (wrong)
~~~

`OnRootMismatch` may **skip fixing the subtree** because the root already matches. Switching to `Always` only helps if **kubelet actually manages volume permissions** under an eligible policy; for CSI delegated mounts, this field does not control permission changes. If the app requires **owner UID** rather than just group access, changing `fsGroup` may not resolve it either.

Therefore, check each layer: root dir, child files, process UID/GIDs, driver policy, and application requirements.

### 7.5. Do Not Use `chmod -R 777` or Disable Security Controls as a "Universal Fix"

Dangerous quick fixes:

| Action | Why You Should Not Do It | Safer Alternative |
|---|---|---|
| `chmod -R 777 /data` | Opens access to every UID on the volume, risking data exposure/deletion/corruption | Set proper owner/group and minimal modes/ACLs for actual users. |
| Running container as `privileged` | Grants broad host privileges to fix a file permission error | Use non-root and controlled migration only when required. |
| Running the app as UID 0 permanently | Reduces isolation and increases exploit impact | Design image/runtime for the proper UID and provision volumes accordingly. |
| Disabling NFS `root_squash` | Weakens multi-workload share protection | Provision permissions on the server with proper UID/GID mapping. |
| `chown`-ing an entire RWX PVC with multiple writers | Causes races, downtime, and breaks other tenants' permissions | Per-directory/tenant ownership strategy, scoped migration by owner group. |
| Arbitrarily changing `CSIDriver.fsGroupPolicy` cluster-wide | Can affect all PVCs using that driver | Involve platform/CSI owner for evaluation and version-specific testing. |
| Disabling SELinux/Pod Security Admission | Opens security gaps far beyond file access | Diagnose labels/policies and request minimal approved exceptions. |

## 8. Safe Lab with PVC: Non-Root Process, fsGroup, and Data Persisting Across Pod Replacement

### 8.1. Prerequisites and Guardrails

**Goal:** strictly within a lab namespace, use a dedicated PVC to demonstrate:

- A non-root process UID can write files **if** volume/driver/group permissions match.
- Actual UID/GID and modes must be observed with `id`, `ls -ln`, and `stat`, not assumed from YAML.
- A new Pod using the **same PVC** can read the existing file created by the old Pod — unlike `emptyDir`.
- If the storage backend does not support `fsGroup`, the lab may hit `Permission denied`; that is a diagnostic finding to record, **not a reason to run manual chown on nodes**.

**Prerequisites:** a lab cluster (kind/minikube or a platform-approved environment), a StorageClass supporting dynamic Filesystem PVCs, permissions to create namespace/PVC/Pod, sufficient capacity, and ability to pull the BusyBox image. Do not use production PVCs, do not inspect or modify other users' PVs/PVCs, and do not edit cluster-scoped CSIDriver/StorageClass objects.

**Important warning:** some StorageClasses have `reclaimPolicy: Delete`. Deleting a lab PVC can **delete the underlying volume and all files inside it**. Always create a **brand-new PVC exclusively for the lab** and only delete it after verifying claim/storage ownership. Never reuse a claim holding valuable data.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only if on the right lab cluster with granted permissions:

~~~bash
kubectl create namespace pvc-permissions-lab
kubectl auth can-i create pods -n pvc-permissions-lab
kubectl auth can-i create persistentvolumeclaims -n pvc-permissions-lab
kubectl -n pvc-permissions-lab get resourcequota,limitrange
~~~

If your organization pre-provisions a lab namespace, update the namespace **across all YAML/commands** instead of creating one or using a production namespace. Do not remove ResourceQuota/LimitRange/Pod Security policies just to make the lab pass.

### Step 2 — Verify an Approved StorageClass

~~~bash
# Read-only; may require cluster-level RBAC
kubectl get storageclasses
kubectl get storageclass YOUR_STORAGE_CLASS -o yaml
~~~

Replace `YOUR_STORAGE_CLASS` with a class approved by your administrator. Check:

- CSI provisioner/driver, support for Filesystem PVCs and `ReadWriteOnce`.
- `volumeBindingMode`: `Immediate` or `WaitForFirstConsumer`.
- `reclaimPolicy` (`Delete`/`Retain`), and organizational snapshot/backup capabilities.
- Node/storage topology and file permission requirements.

If the cluster has no default StorageClass, explicitly specify the real `storageClassName` in the PVC. **Do not create or edit StorageClasses** just to complete the lab. With `WaitForFirstConsumer`, the PVC may stay `Pending` before a Pod is scheduled — do not treat that as an error before the Pod is created.

### Step 3 — Declare a New PVC

Save as `pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: pvc-permissions-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 256Mi
  # If there is no default StorageClass or the platform requires explicit selection:
  # storageClassName: YOUR_STORAGE_CLASS
~~~

`256Mi` capacity is for demo purposes only, yet it can still consume quota or hit backend minimum sizes depending on the StorageClass (some cloud provisioners enforce larger minimums). Do not create volumes in billed environments without authorization.

~~~bash
kubectl apply --dry-run=server -f pvc.yaml
kubectl apply -f pvc.yaml
kubectl -n pvc-permissions-lab get pvc demo-data -o wide
~~~

If the claim is `Pending` due to `WaitForFirstConsumer`, proceed to create the Pod in Step 4; if there are quota/provisioning warnings, inspect Events before intervening.

### Step 4 — Declare a Non-Root Pod Using the PVC

Save as `pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: pvc-permission-demo
  namespace: pvc-permissions-lab
  labels:
    app: pvc-permission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 30001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          echo "process started"
          id
          echo "volume directory:"
          ls -ldn /data
          test -w /data
          sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: false
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: demo-data
~~~

Notes:

- The Pod uses a **dedicated PVC**, not `emptyDir`. Volume lifecycle follows PV/PVC storage policies and is not deleted merely because the Pod is deleted.
- UID `10001`, primary GID `30001`, and `fsGroup=20001` are intentionally distinct to observe supplementary group effects.
- `fsGroupChangePolicy: OnRootMismatch` only applies when backend/kubelet supports it; the lab **does not** guarantee every StorageClass will adjust permissions.
- `readOnlyRootFilesystem: true` does not block an RW PVC mount if driver/access/permissions are valid.
- `restartPolicy: Never` avoids long restart loops if `test -w /data` fails; the Pod transitions to `Failed` for observation instead of attempting unauthorized writes.
- `sleep 3600` keeps the Pod alive for roughly an hour for practice; if it times out, the Pod becomes `Succeeded` and you can recreate a new lab Pod after verifying the claim.

### Step 5 — Deploy and Inspect the Actual Filesystem

~~~bash
kubectl apply --dry-run=server -f pod.yaml
kubectl apply -f pod.yaml
kubectl -n pvc-permissions-lab get pvc,pods -o wide
kubectl -n pvc-permissions-lab wait --for=condition=Ready \
  pod/pvc-permission-demo --timeout=180s
~~~

Once the Pod is `Ready`:

~~~bash
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- id
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  ls -ldn /data
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  sh -c 'test -w /data && echo "PVC writable for process"'
~~~

**Expected result if the driver supports the config:** `id` shows UID 10001, primary GID 30001, and group 20001 among the groups. Folder `/data` has permissions/ownership allowing the process to write. Exact `ls -ldn` output may vary by CSI driver/mount options; do not require one rigid fixed mode/GID string.

If `wait` times out or the Pod is not Ready, **do not proceed to write files**. Refer to Section 9 regarding `FailedMount`, root-squash, CSI policy, and `Permission denied`.

### Step 6 — Write Synthetic Data and Verify UID/GID/Mode

~~~bash
# Only on lab Pod/volume; no real data.
kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  sh -c 'echo "pvc-marker-from-pod-A" > /data/persist-marker.txt'

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  cat /data/persist-marker.txt

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  ls -ln /data/persist-marker.txt

kubectl -n pvc-permissions-lab get pod pvc-permission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Do not stop at capturing a successful `kubectl apply`.** What matters is whether the non-root process can **actually create, open, and read back a file** on the mount, and what uid/gid/mode the new file receives.

### Step 7 — Delete Only the Lab Pod and Recreate It with the **Same PVC**

Before deleting, verify the context, Pod, and PVC:

~~~bash
kubectl config current-context
kubectl -n pvc-permissions-lab get pod pvc-permission-demo -o wide
kubectl -n pvc-permissions-lab get pvc demo-data
~~~

Only if this is the Pod and PVC **you created specifically for the lab**:

~~~bash
kubectl -n pvc-permissions-lab delete pod pvc-permission-demo --wait=true
kubectl apply -f pod.yaml
kubectl -n pvc-permissions-lab wait --for=condition=Ready \
  pod/pvc-permission-demo --timeout=180s
~~~

Read back:

~~~bash
kubectl -n pvc-permissions-lab get pod pvc-permission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'

kubectl -n pvc-permissions-lab exec pvc-permission-demo -c app -- \
  cat /data/persist-marker.txt
~~~

**Expected outcome:** the Pod has a new UID, yet the file still contains `pvc-marker-from-pod-A`, because the data belongs to the **PVC/PV**, not just the Pod UID. This reflects lab conditions where the storage backend provisions/mounts successfully and nothing else deletes the data; it does not mean PVCs are immune to accidental deletion or backend failures.

With `WaitForFirstConsumer`/topology-aware StorageClasses and CSI attach/detach, the new Pod may take extra time to mount the volume. Never force-delete node/volume attachments just to reduce wait time.

### Step 8 — Inspect Policy/Driver If Authorized

~~~bash
kubectl -n pvc-permissions-lab describe pvc demo-data
kubectl -n pvc-permissions-lab describe pod pvc-permission-demo
kubectl -n pvc-permissions-lab get events --sort-by=.lastTimestamp

# The following cluster-scoped commands require appropriate RBAC and are optional in the lab
kubectl get csidrivers
kubectl get storageclasses
~~~

Record:

| Question | Data to Record |
|---|---|
| Process UID/GID | `id` and supplementary groups from inside the container |
| Directory owner/mode | `ls -ldn /data` |
| File owner/mode after write | `ls -ln /data/persist-marker.txt` |
| PVC phase/storageClass/volumeName | `get pvc -o wide`, `describe pvc` |
| Pod UID before/after recreate | Both `metadata.uid` outputs |
| Read/write result after recreate | Marker content |
| Does the driver manage fsGroup? | Driver docs, Events, `CSIDriver.fsGroupPolicy` if authorized |

**Do not consider the lab successful just because you see a new Pod UID.** You must read the old file from the newly mounted PVC, ensuring no init/startup command recreated the marker file.

### Step 9 — Controlled Cleanup

~~~bash
kubectl config current-context
kubectl -n pvc-permissions-lab get pods,pvc
kubectl -n pvc-permissions-lab get events --sort-by=.lastTimestamp
~~~

Only when you created the namespace yourself, **it contains no resources/data belonging to anyone else**, you understand `reclaimPolicy`, and you agree to **purge the synthetic data on the PVC**:

~~~bash
kubectl delete namespace pvc-permissions-lab
~~~

**Deleting the namespace can delete PVCs and trigger PV/backend volume deletion depending on the reclaim policy.** If the cluster uses `Retain`, the PV/backend may remain and must be handled by the platform admin under data policies; do not delete cluster-scoped PVs or backend filesystems yourself. If you were assigned a shared namespace, delete **only your lab Pod/PVC** according to your permissions and procedures, never the entire namespace.

### 8.2. Expected Results Summary

| Time | Pod UID | PVC | File `persist-marker.txt` |
|---|---|---|---|
| After initial apply | A | `demo-data` | Not present yet |
| After writing marker | A | `demo-data` | Present |
| Pod deleted, PVC retained | Pod A gone | `demo-data` remains | Preserved in backend via PVC |
| New Pod created | B (different from A) | `demo-data` | **Readable again** if volume mounts successfully |

If the **filesystem permissions** of the new Pod differ from the old Pod and the application cannot read the file, address ownership/UID/GID and driver policy — that is the core topic of this lesson, **not** proof that PVC data disappeared.

## 9. Runbook for Handling `Permission denied` and Mount Errors

### 9.1. Layered Troubleshooting Flow

~~~mermaid
flowchart TD
    A["Pod has file write / startup error"]
    B{"Is PVC Bound?"}
    C["Check StorageClass,<br/>provisioning, quota, WaitForFirstConsumer"]
    D{"Is Pod scheduled and<br/>volume mounted?"}
    E["Check FailedMount / Multi-Attach,<br/>CSI/node/storage events"]
    F{"Is filesystem RW<br/>with remaining capacity?"}
    G["Check mount options,<br/>server RO, disk full, inodes"]
    H{"Do process UID/GIDs<br/>have access permissions?"}
    I["id, ls -ldn, stat, ACL,<br/>parent directories, fsGroup policy"]
    J{"Does app require specific<br/>owner or special mode?"}
    K["Check image/operator<br/>and migration design"]
    L["Focus on app logs,<br/>readiness, and data"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"No"| I
    H -->|"Yes"| J
    J -->|"Yes"| K
    J -->|"No"| L
~~~

Most important rule: **Do not start with `chmod`/`chown`**. A Pod `Pending` due to node/volume topology is a completely different issue from a Running app unable to create a file.

### 9.2. Read-Only Commands via the Kubernetes API

~~~bash
kubectl config current-context
kubectl -n NAMESPACE get pods,pvc -o wide
kubectl -n NAMESPACE describe pod POD_NAME
kubectl -n NAMESPACE describe pvc PVC_NAME
kubectl -n NAMESPACE get events --sort-by=.lastTimestamp

# If the Pod belongs to a StatefulSet/Deployment, inspect the live controller and template
kubectl -n NAMESPACE get statefulsets,deployments
~~~

Substitute names of objects you are **authorized** to investigate. Do not inspect PVs/CSIDrivers belonging to other namespaces/tenants, and never paste Secrets or credentials into tickets.

If granted appropriate permissions:

~~~bash
kubectl get pv
kubectl get storageclasses
kubectl get csidrivers
kubectl describe node NODE_NAME
~~~

Read whether Events indicate **volume failed to provision**, **volume attach conflict**, **filesystem mount error**, or **process permission error**. Each category requires a different solution.

### 9.3. Commands to Inspect Processes and Files Inside the Container

Only run when the Pod is Running, has a shell/tools, and you have `pods/exec` RBAC:

~~~bash
kubectl -n NAMESPACE exec POD_NAME -c CONTAINER_NAME -- id
kubectl -n NAMESPACE exec POD_NAME -c CONTAINER_NAME -- \
  ls -ldn /MOUNT_PATH
kubectl -n NAMESPACE exec POD_NAME -c CONTAINER_NAME -- \
  ls -ln /MOUNT_PATH
kubectl -n NAMESPACE exec POD_NAME -c CONTAINER_NAME -- \
  df -h /MOUNT_PATH
~~~

If the image includes `stat`:

~~~bash
kubectl -n NAMESPACE exec POD_NAME -c CONTAINER_NAME -- \
  stat -c '%u:%g %a %n' /MOUNT_PATH
~~~

If the container lacks a shell/`id`/`ls`, **inspect image build metadata or use an ephemeral debug container according to approved procedures**. A debug container may not have the **same UID/GIDs/`securityContext`** as the app: permission tests from a debug container **do not automatically represent the application's permissions**. Do not install packages or deploy privileged containers into production just to check modes.

### 9.4. Distinguishing Errors by Symptom

| Symptom | Likely Layer Involved | Check First |
|---|---|---|
| PVC `Pending` | StorageClass/provisioner/quota/`WaitForFirstConsumer` | PVC Events, StorageClass, and Pod scheduling. |
| Pod `Pending` with `FailedScheduling` | Node volume topology, CPU/memory, taints/affinity | Scheduler Events, PV node affinity, and capacity. |
| `FailedAttachVolume` / `Multi-Attach` | Volume attach/access mode or stale attachment | Pod/node currently using the volume, driver, and node health. |
| `FailedMount` in `ContainerCreating` | CSI mount, filesystem type, permission setup, backend, or SELinux | Events, CSI/node logs per permissions; do not start changing app files. |
| `Operation not permitted` on `chown` | Root-squash/ACL, missing capability, or unsupported filesystem | NFS export, driver fsGroup policy, executing UID. |
| `Permission denied` when creating a file | UID/GID, directory mode, ACL, SELinux, or server policy | `id`, `ls -ldn`, parent directories, mount/backend. |
| `Read-only file system` | RO mount or RO image root filesystem | `volumeMounts.readOnly`, backend/StorageClass, and target write path. |
| `No space left on device` | Out of bytes/inodes or server quota | `df -h`, `df -i` if available; PVC capacity/backend quota. |
| `CrashLoopBackOff` after image upgrade | App expects new owner/mode, entrypoint `chown` failed | App logs/`--previous`, image UID, and data dir. |
| Very slow Pod startup, stuck at mount | Recursive ownership on large PVC, CSI mount latency | Events, kubelet/CSI metrics, `fsGroupChangePolicy`, file count. |
| Only certain child files cannot be opened | Root folder is fine, but subtree UID/GID/mode is wrong | `OnRootMismatch`, restore/migration history, app-specific subpaths. |
| File permissions "flip-flop" between two replicas | Multiple processes/Pods sharing RWX data with different UID/GIDs | App identity, shared directory policy, and concurrent writer design. |

### 9.5. Slow Startup Due to Recursive Ownership

Symptom: Pod waits for a long time in `ContainerCreating` or mount setup after adding `fsGroup` to a volume with a huge number of files.

Investigation steps:

1. Determine whether the new Pod requests a different `fsGroup` than the volume's current permissions.
2. Check `fsGroupChangePolicy`; for kubelet-managed volumes, `OnRootMismatch` can reduce work when the root already matches.
3. Check whether the driver supports `VOLUME_MOUNT_GROUP` delegation; if so, changing `fsGroupChangePolicy` will not speed up kubelet `chown`.
4. Check whether internal data has inconsistent UID/GID/modes; `OnRootMismatch` can miss child files.
5. Inspect volume size/file count/inodes and actual backend mount duration.
6. If migration is needed, design a **dedicated** ownership-fix step using a volume clone/snapshot and maintenance window rather than hiding it inside every Pod startup.

Never trigger a simultaneous rollout across many large PVCs just to benchmark `chown` performance in production.

### 9.6. When `fsGroup` Does Not Behave as Expected

Check in order:

1. Is `fsGroup` placed under **Pod-level `spec.securityContext`** rather than container-level?
2. Does the actual process carry the expected supplementary group (`id -G`)?
3. Do the root directory and child files have the necessary group/mode/ACLs?
4. Is the PVC `volumeMode: Filesystem`, and is the volume mount RW?
5. Which CSI driver do the StorageClass/PV use? What is `CSIDriver.fsGroupPolicy`?
6. Does the driver use `VOLUME_MOUNT_GROUP` delegation? Who owns permission changes?
7. Is the volume an NFS/SMB/remote share with UID/GID mapping or root-squash?
8. Are SELinux labels, AppArmor, user namespaces/idmapped mounts, or server ACLs affecting access?
9. Does the application check **owner UID** instead of accepting group permissions?
10. Are multiple Pods/containers modifying group/permissions on an RWX volume concurrently?

Do not change `runAsUser`, `fsGroup`, `runAsGroup`, mount paths, and StorageClass all at once: it makes root-cause identification hard and increases data risk.

### 9.7. If Data Must Be Preserved but Cannot Be Mounted for Reading

For PVCs holding critical data, prioritize:

- **Stop new writes** following the application runbook if safe; avoid two writers while storage is unstable.
- Confirm PV/PVC binding, reclaim policy, backend volume ID, and snapshot/backup status.
- Involve the platform/storage operator to handle attachment/permissions; **do not** force-delete the PV or arbitrarily modify critical metadata.
- If image/UID must change, spin up a restore/clone environment and verify data first.
- Proceed with rollout only after application and storage owners sign off.

A `Bound` PVC means the API knows the claim-volume binding; it **does not guarantee the data is mounted with valid permissions or that the application will recover cleanly**.

## 10. Planning Safe Permission Changes for Workloads with Existing Data

### 10.1. Separate Two Distinct Problems

**Problem A — new data:** a new application creating a volume or using an empty PVC. Best to standardize UID/GID, mode, `fsGroup`, and provisioning from the start.

**Problem B — existing data:** the PVC already holds files created by an older image/UID. This is a risky **data migration**, even if the intended change is only a few YAML lines.

Never conflate A and B when planning a Deployment/StatefulSet rollout.

### 10.2. Controlled Ownership Migration Runbook

| Phase | Action | Gate Criteria |
|---|---|---|
| **Inventory** | Identify claims, PVs, storage backend, old/new UID/GID, file count, ACLs, app owner | Full visibility into all mounts/writers and dependencies. |
| **Backup** | Snapshot/backup using supported mechanisms; rehearse restore | A **readable** recovery copy exists, not just a job that "ran". |
| **Staging** | Restore/clone volume to lab, test permissions and new app startup | Read/write/recovery pass across restarts with zero data loss. |
| **Plan** | Choose among provisioning group at source, fsGroup/CSI, server ACLs, or offline migration | Complies with driver/security policies and app requirements. |
| **Quiesce** | Stop writers cleanly per app mechanism; for DBs use proper quiesce/failover | No concurrent writes to directories being re-permissioned. |
| **Migrate** | Update only required owner/group/mode/paths per approved runbook | Logging, verification, and resumability if interrupted. |
| **Validate** | Run app under new UID, verify read/write, ownership, readiness, and data | Confirm data integrity and SLO/latency. |
| **Cutover** | Ordered rollout, monitoring, canary if supported by the app | No `Permission denied`, 5xx errors, or health regressions. |
| **Rollback/closure** | Revert to planned image/UID/data snapshot, or close migration | Never leave data usable only by neither incompatible version. |

**Rollback risk:** if data is `chown`-ed to the new UID, rolling back to the old image running a different UID can also hit `Permission denied`. Therefore, rollback plans must cover **ownership + schema/data compatibility**, not merely `kubectl rollout undo`.

### 10.3. Limiting Blast Radius When Changing `securityContext`

In a Deployment:

- Modifying the Pod template triggers a RollingUpdate creating a new Pod with the new `securityContext`.
- With an **RWO PVC**, understand how old and new Pods behave on the same node/mount or attach/detach across nodes; never assume two replicas can write to one volume simultaneously.
- With a database StatefulSet, ordinals/PVCs retain stable identity, yet changing UID/GID/permissions can still prevent Pods from becoming Ready.
- `maxSurge`/`maxUnavailable` and PodDisruptionBudget do not replace database failover/quorum/backups.
- If CSI mount permission updates take a long time, rollout slows down; set realistic timeouts/alerts instead of repeatedly deleting Pods.

Roll out only after verifying a **single canary Pod or cloned volume**, with a plan to verify each PVC/ordinal for stateful workloads.

### 10.4. Recording Configuration in Declarative Sources

Parameters to manage via GitOps/Helm/operator (per your organization's chosen tooling):

~~~text
Application image/version
RunAsUser / RunAsGroup / fsGroup / supplementalGroupsPolicy
PVC name, StorageClass, volumeMode, accessModes, mount path/subPath
CSI driver/version/fsGroup behavior (platform-owned)
Required directory/file UID:GID:mode and ACL
Allowed init/migration steps and change approvals
Backup/restore plan, rollback path and testing evidence
~~~

Do not edit `securityContext` directly in production with `kubectl edit` while bypassing the source of truth; a GitOps controller can reconcile it back and cause thrashing.

## 11. Security and Multi-Tenancy: Group Permissions Are a Real Access Boundary

### 11.1. Overly Broad Shared GIDs Can Leak Data

Suppose two different applications both receive `fsGroup: 20001` and mount an RWX PVC with directory mode `0770`. If both processes carry group `20001` and the path allows it, they can read or modify each other's data even across different Kubernetes namespaces.

**Namespaces and RBAC do not automatically enforce file-level boundaries inside a shared storage backend.** You must:

- Segregate PVCs/directories per workload/tenant by trust domain.
- Grant minimal GIDs/ACLs; avoid one cluster-wide shared GID for all apps.
- Restrict workload create/patch and PVC mounting via admission/RBAC.
- Never allow untrusted containers to mount sensitive shared data.
- Verify encryption at rest, storage credentials/identity, and backup access per policy.

`fsGroup` is part of **Linux access control**, not merely a startup troubleshooting trick.

### 11.2. Supplementary Groups from Images Can Implicitly Expand Privileges

An image's `/etc/group` may place user `app` into unexpected groups. If the Pod uses `supplementalGroupsPolicy: Merge` (default), those groups can appear in the runtime process.

In environments with sensitive data:

- Check `id -G` and `status.containerStatuses[].user.linux` (if available).
- Verify Group IDs match authorized storage access.
- Consider `supplementalGroupsPolicy: Strict` where supported by cluster and runtime, after testing that the app does not rely on implicit groups.
- Never assign `fsGroup: 0` just to make writing easier; a broad root group can grant unintended access to other group-0 files.

**`Strict` does not fix PVC ownership**; it only restricts process supplementary groups. If the application needs a GID to access a volume, declare that exact GID via `fsGroup`/`supplementalGroups` and standardize permissions on the backend.

### 11.3. Pod Security and Privileged Init Containers

Pod Security Standards at the Restricted level generally require non-root processes and restrict privilege escalation, capabilities, and sensitive settings. An init container with `runAsUser: 0` to run `chown` can be **rejected by admission**.

Do not relax namespace Pod Security labels, grant `privileged`, or disable admission just to perform a file-administration task that belongs in the provisioning/migration stage. If backend permissions are needed, coordinate with the storage operator using a separate, auditable workflow.

### 11.4. Do Not Default Shared Data Directories to `0777`

Some deployment scripts include:

~~~bash
# ANTI-PATTERN — never run on real data
chmod -R 777 /data
~~~

This grants write permission to **every UID** able to reach the data through a mount. On shared PVCs, that can be a severe security vulnerability. Instead use:

- Proper owner UID and GID for the app/authorized group.
- Appropriate directory modes (e.g., `0770`, or `02770` when setgid is needed) and required file modes.
- POSIX ACLs or storage server ACLs if multiple groups need distinct permissions.
- `readOnly: true` mounts for read-only workloads.
- End-to-end testing of read, write, delete, directory creation, and recovery under the real UID.

**Do not run `chmod`/`chown` on production PVs solely based on mode examples in this guide.** Design data/ACL architecture appropriately for your application and backend.

### 11.5. Ownership Changes Can Count as Data Changes

Many backup, audit, file-integrity, or storage snapshot systems track inode metadata (UID/GID/mode/ctime). A bulk permission change alters no file contents yet can still:

- Trigger massive incremental backups/diffs/scans.
- Alter audit trails and access semantics.
- Generate significant metadata I/O or lock contention.
- Break the previous image's ability to read/write upon UID rollback.

Treat **permission migration** as a data-impacting change requiring review and testing, not a "pure Kubernetes configuration tweak."

## 12. Production Readiness Checklist for PVC-Backed Applications

### 12.1. Before Deployment

- [ ] Confirm the exact context, namespace, workload owner, and manifest/GitOps source.
- [ ] Identify data classification, RPO/RTO, backup/restore, and backend volume lifecycle.
- [ ] Check `StorageClass`, provisioner/CSI driver, `volumeMode`, `accessModes`, `reclaimPolicy`, and topology.
- [ ] Determine which UID and primary GID the image/container supports, and whether a specific owner UID is required.
- [ ] Inspect directory/file owner, group, mode, and ACLs on **real data or a clone**.
- [ ] Distinguish UID/GID issues from RO mounts, server ACLs, SELinux, and capacity errors.
- [ ] Verify `fsGroup`/`fsGroupPolicy`/`VOLUME_MOUNT_GROUP` behavior for the driver in use.
- [ ] If using `supplementalGroupsPolicy: Strict`, confirm node/runtime support.

### 12.2. During Configuration

- [ ] Set `runAsUser`, `runAsGroup`, `fsGroup`, and `supplementalGroups` to the required user/groups.
- [ ] Place `fsGroup` at the **Pod level**, not mistakenly at container level.
- [ ] Use `fsGroupChangePolicy: OnRootMismatch` only after understanding root-directory checks and volume support.
- [ ] Do not assume `fsGroupChangePolicy` governs all CSI delegated mounts.
- [ ] Avoid `chmod -R 777`, root/privileged execution, and disabling security policies to resolve permission errors.
- [ ] Verify `mountPath`/`subPath` does not shadow application files, and all parent directories allow traversal.
- [ ] Configure `readOnlyRootFilesystem` and PVC `readOnly` to match requirements.
- [ ] Prevent multiple writers to a single RWO/RWX PVC unless the application is designed for concurrency.
- [ ] Configure appropriate resource requests/limits and health probes; never use a liveness probe to modify permissions.

### 12.3. During Migration/Upgrade

- [ ] Have a usable backup or snapshot and rehearse restore.
- [ ] Test against cloned data under the new UID/GID; do not test only on an empty PVC.
- [ ] Measure startup/mount latency with a realistic file count.
- [ ] If `chown`/migration is needed, include writer quiescing and scoped paths, time windows, and IOPS limits.
- [ ] Evaluate rollback for **data ownership/mode as well**, not just Deployment revision.
- [ ] For StatefulSets/databases, account for PVC ordinals, quorum, failover, leader/replica roles, and storage topology.
- [ ] Verify the new Pod can read/write on the volume mount under its real identity.

### 12.4. During Troubleshooting

- [ ] Separate `PVC Pending`/`FailedMount`/`Multi-Attach` from process `Permission denied`.
- [ ] Capture `metadata.uid`, `spec.nodeName`, Events, container logs, and PVC status.
- [ ] Inspect `id`, `ls -ldn`, `stat`, `readOnly` mount flags, ACLs, and filesystem server policies.
- [ ] Do not assume root directory mode reflects all child files.
- [ ] Do not delete PVs/PVCs or edit backend volumes directly before verifying ownership.
- [ ] Escalate to the CSI/storage owner when the issue lies in the provisioner, mount options, NFS/SMB, or driver policy.
- [ ] Document root cause, changes made, and regression tests so subsequent rollouts do not reintroduce the issue.

## 13. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "`runAsUser: 10001` will `chown` the PVC to UID 10001." | It only sets the process UID; it does not change file owners. |
| "`runAsGroup` and `fsGroup` are the same." | `runAsGroup` sets the primary GID; `fsGroup` adds a supplementary group and participates in volume ownership where supported. |
| "Setting `fsGroup` makes every storage type writable." | Depends on CSI/volume type, driver delegation, ACLs, NFS/server policy, and application requirements. |
| "`fsGroupChangePolicy: Always` always runs `chown -R`." | Only on supported volume/kubelet paths; does not control CSI delegated mounts. |
| "`OnRootMismatch` verifies every child file." | It decides based on the root directory; subtrees can still have mismatched permissions. |
| "`CSIDriver.fsGroupPolicy: None` only affects one Pod." | It is a cluster-scoped driver policy affecting all related volumes. |
| "If a root container can't `chown` NFS, disable `root_squash`." | `root_squash` is often intentional protection; use server-side UID/GID/ACLs and proper provisioning. |
| "An RWO PVC means strictly one Pod can mount it." | RWO is a node attachment rule; use RWOP when single-Pod access is required and supported by the backend. |
| "A `Bound` PVC means the app definitely has write access." | `Bound` only shows claim-volume binding, not mount success or DAC/ACL permissions. |
| "`Read-only file system` can be fixed by setting `fsGroup`." | An RO mount or backend will not become RW through `fsGroup`. |
| "Mount a raw block PVC and `chown` the directory." | `volumeMode: Block` provides a raw block device, not a filesystem directory like a Filesystem PVC. |
| "One UID works for every image." | Images, entrypoints, and databases may require specific UIDs/modes. |
| "`runAsNonRoot` is a storage permission policy." | It blocks root at the runtime level; it does not grant DAC permissions on volumes. |
| "Changing storage permissions doesn't affect rollback." | An older image UID may no longer be able to read data after a permission migration. |
| "`chmod 777` is a safe compatibility fix." | It can expose or corrupt data across untrusted users/tenants. |
| "A read-only root filesystem makes every PVC read-only." | The image root filesystem and volume mounts are distinct targets. |
| "Process supplementary groups come only from Pod YAML." | Group memberships in the image can be merged under `Merge`; consider `Strict` where supported. |
| "`fsGroup` resolves concurrent writes on RWX PVCs." | Access permissions do not replace locking, transactions, and consistency mechanisms. |
| "A debug container accurately confirms the app's permissions." | A debug container may run with different UID/GIDs; compare against the real app identity. |
| "A new Pod on the same PVC means data is permanently safe." | PVCs still depend on reclaim policy, storage backend, backups, data errors, and permissions. |

## 14. Self-Check Questions

1. Can a process with UID `10001` and GID `30001` write to a directory owned by `0:20001` with mode `0770` if its supplementary groups include `20001`? Why?
2. A process with UID `10001` has `fsGroup: 20001`, while the directory is mode `0700` owned by UID `999`. When does it still hit `Permission denied`?
3. How do `runAsUser`, `runAsGroup`, and `fsGroup` differ regarding process permissions and data permissions?
4. Should `fsGroup` be placed in Pod-level or container-level `securityContext`?
5. When does `fsGroupChangePolicy: OnRootMismatch` improve mount times on large PVCs, and when does it miss child files with wrong permissions?
6. Why might changing `fsGroupChangePolicy` have no effect when a CSI driver supports `VOLUME_MOUNT_GROUP`?
7. How does `CSIDriver.spec.fsGroupPolicy: None` differ from `File` and `ReadWriteOnceWithFSType`?
8. Why can even a root init container fail to `chown` an NFS volume?
9. How do RWO and RWOP differ in terms of how many Pods/nodes may mount the volume?
10. Can `volumeMode: Block` use the same directory `chmod`/`chown` workflow as a Filesystem PVC?
11. When an app reports `Permission denied`, why should you check traverse permissions on parent directories?
12. Why can a file with mode `0660` still be unwritable if the mount/backend is read-only?
13. A PostgreSQL data directory requires an exact owner UID. Can `fsGroup` always replace a UID migration step?
14. What can happen if a new image changes UID while reusing an existing PVC containing `0600` files?
15. When multiple Pods share an RWX PVC, does group write permission prevent race conditions, file corruption, or broken transactions?
16. How does `supplementalGroupsPolicy: Strict` differ from `Merge` regarding sources of supplementary groups?
17. Why can `readOnlyRootFilesystem: true` still coexist with an RW-mounted PVC?
18. In the lab, why must you verify the **file contents from the old Pod** after recreating the Pod rather than just checking that the PVC is `Bound`?
19. What impact does deleting a lab PVC have when the StorageClass has `reclaimPolicy: Delete`?
20. If a Pod is `Pending` due to `Multi-Attach`, why won't adding or changing `fsGroup` solve it?
21. A Pod is stuck in `ContainerCreating` after changing `fsGroup` on a PVC with millions of files: what should you check before running bulk permission changes?
22. Why can running `chown -R` on an RWX volume with active concurrent writers introduce data risk?
23. Beyond reverting the image tag, what rollback plan is required for a rollout that changes owner UID?
24. With SELinux or storage server ACLs, why is seeing `0770` in `ls -l` insufficient to conclude the process can write?

## 15. References and Version Scope

Official Kubernetes references to consult before configuring a specific cluster/CSI driver version:

1. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, `fsGroupChangePolicy`, CSI delegated ownership, and `supplementalGroupsPolicy`.
2. [Kubernetes — CSIDriver API](https://kubernetes.io/docs/reference/kubernetes-api/storage/csi-driver-v1/): `fsGroupPolicy` and driver-related policies.
3. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, binding, access modes, and reclaim policy.
4. [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioners, `reclaimPolicy`, `volumeBindingMode`, and dynamic provisioning.
5. [Kubernetes — CSI Drivers](https://kubernetes.io/docs/concepts/storage/csi/): driver capabilities, mount/attach lifecycle, and storage system integration.
6. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): non-root boundaries, privileged restrictions, capabilities, and security context.
7. [Kubernetes v1.35 — Fine-grained Supplemental Groups Control GA](https://kubernetes.io/blog/2025/12/23/kubernetes-v1-35-fine-grained-supplementalgroups-control-ga/): `supplementalGroupsPolicy` and implicit group memberships.
8. [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stateful workload identity and PVCs across Pod recreation.

Examples in this lesson assume **Linux/POSIX semantics**; NFSv4, SMB, Windows, SELinux, user namespaces, CSI delegated mounts, and storage server ACLs may require different guidance. Actual results depend on the running versions of Kubernetes, CSI driver, container runtime, and node OS. **There is no single `fsGroup` or `chmod` configuration that is compatible and safe for every backend.**

**Key takeaway:** `runAsUser`/`runAsGroup` define process identity, while `fsGroup` adds a GID and may participate in volume permission setup **when supported by the backend**; `fsGroupChangePolicy` only optimizes eligible kubelet permission-handling paths and does not control every CSI driver. For reliable PVC operation, verify **UID/GID/mode/ACLs, root/`subPath` permissions, StorageClass/CSIDriver, application owner requirements, and actual read/write behavior**. For valuable data, any permission change requires **backups, testing on a clone, stopped writers, and data rollback planning**, rather than editing Pod YAML alone and hoping the error disappears.
