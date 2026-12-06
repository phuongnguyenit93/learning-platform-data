# Mount Path, `subPath`, and Data Access Permissions Across Containers

> **Chapter:** Ephemeral Volumes  
> **Scope:** Kubernetes provisions volumes at the **Pod** level, after which each container chooses which volume to attach and at what path using `volumeMounts`. With `emptyDir`, multiple containers in the same Pod can exchange data through an ephemeral storage area without sharing their entire filesystems. Fields such as `mountPath`, `subPath`, `subPathExpr`, and `readOnly`, together with UID/GID and `securityContext`, determine what each container sees and can manipulate. This lesson connects these concepts to Pod lifecycles, resource limits, security, and a lab observable via `kubectl`.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish each container's private filesystem from **Pod-level volumes**, and explain why two containers in the same Pod do not automatically share all files.
2. Accurately read the relationship between `spec.volumes[*].name`, `spec.containers[*].volumeMounts[*].name`, and `mountPath`.
3. Explain how the same volume can be mounted at **different paths** inside two containers.
4. Use `emptyDir` to share ephemeral data among init containers, app containers, and sidecars in the same Pod, understanding that data survives container restarts yet is lost when the Pod is deleted/replaced.
5. Use `subPath` to mount **a specific subdirectory or file** from a volume without exposing the entire volume to a container.
6. Use `subPathExpr` with environment variables such as `POD_NAME`, knowing you cannot combine `subPath` and `subPathExpr` on the same volume mount.
7. Understand that per-mount `readOnly`, `readOnlyRootFilesystem`, and POSIX file permissions are **distinct mechanisms**.
8. Explain UID, primary GID, supplemental groups, `fsGroup`, `umask`, setgid directories, and limits across volume types/CNI/CSI/OS.
9. Practice creating a multi-container Pod where an init container prepares directories, a writer writes logs/cache, and a reader is restricted to reading **a single `subPath`**.
10. Verify live mounts, permissions, read-only enforcement, and read data via `kubectl exec`/`kubectl logs`, avoiding confusion when `mountPath` shadows files in the image.
11. Analyze limits of disk-backed `emptyDir`, memory-backed `emptyDir`, the `ephemeral-storage` resource, eviction, and `No space left on device`.
12. Know when **not** to use `subPath` with ConfigMap/Secret because content updates will not automatically propagate into a `subPath` mount.
13. Distinguish `emptyDir` from generic ephemeral volumes, CSI ephemeral volumes, and persistent PVCs.
14. Troubleshoot `FailedMount`, `Permission denied`, `Read-only file system`, missing files, path conflicts, and data loss after Pod replacement.
15. Design ephemeral data sharing **safely, with least-privilege permissions, without mistaking `subPath` for an absolute security boundary**.

---

## 1. Foundational Model: Pods, Container Filesystems, and Volumes

When Kubernetes creates a multi-container Pod, the containers:

- Reside inside one Pod and typically share the network namespace: calling each other over `localhost` when apps listen on the right interface/port.
- Each have their **own root filesystem** built from their image plus a per-container writable layer, depending on runtime and security settings.
- **Do not automatically see** files written into a sibling container's private root filesystem.
- Can jointly attach one or more **Pod volumes** if each container's `volumeMounts` references the corresponding volume name.
- Do not automatically share an `emptyDir` with other Pods, even Pods in the same Deployment on the same node.

```mermaid
flowchart TB
    POD["Pod: shared-files-demo"] --> INIT["init container: prepares directories"]
    POD --> A["container writer: /work"]
    POD --> B["container reader: /observed"]
    POD --> VOL[("emptyDir volume: workspace")]
    INIT -->|"mounts /workspace"| VOL
    A -->|"mounts full /work"| VOL
    B -->|"mounts subPath logs readOnly /observed"| VOL
    VOL --> LOGS["logs/heartbeat.txt"]
    VOL --> CACHE["cache/state.txt"]
```

This is a **logical volume view** diagram. `/work`, `/observed`, and `/workspace` sit in **different filesystem views of each container**, yet map to the same Pod-owned volume object.

### 1.1. Three Related Configuration Layers

| Layer | Where is it? | Meaning |
| --- | --- | --- |
| Volume declaration | `spec.volumes` | Which data source is provided to the Pod (`emptyDir`, ConfigMap, Secret, PVC...) |
| Volume mount | `spec.containers[].volumeMounts` or `initContainers[]` | Which container mounts which volume, at what path, with optional `subPath`/`readOnly` |
| Filesystem permissions | Image, init logic, and `securityContext` | Whether processes inside the container can actually read/write/create files |

Having a volume in `spec.volumes` **does not** automatically make every container see that data. Each container requires a matching `volumeMounts` entry.

### 1.2. A Root Filesystem Is Not a Pod Volume

Suppose:

```text
container writer:
  /tmp/results.json in its own writable layer

container reader:
  /tmp/results.json does not exist
```

This is normal. Two containers do not automatically share `/tmp`.

If both mount the same volume:

```text
writer volumeMounts:
  name: workspace, mountPath: /work

reader volumeMounts:
  name: workspace, mountPath: /input
```

then:

```text
writer writes /work/results.json
reader reads /input/results.json
```

even though the two paths inside the containers differ.

### 1.3. Kubernetes Volumes Do Not Automatically Mean Durable Storage

A volume defines how data is supplied to a container. **Data lifecycle** depends on the `volume` type:

- `emptyDir`: lives with the Pod; data is lost when the Pod is removed from the node per Pod lifecycle.
- ConfigMap/Secret/projected: data provided by Kubernetes objects, usually read-only, with specific update semantics.
- PVC/PV: can retain data after Pod deletion if reclaim/lifecycle and storage backend allow.
- Generic ephemeral / CSI ephemeral volume: lifecycle tied to the Pod, though provisioning/driver mechanics differ from `emptyDir`.

Do not infer from a volume being mounted as `/data` that it is durable long-term storage.

---

## 2. Three Concepts to Distinguish: `volumes.name`, `volumeMounts.name`, `mountPath`

Concise Pod spec example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: simple-share
spec:
  containers:
    - name: producer
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /out/state.txt; sleep 3600"]
      volumeMounts:
        - name: exchange
          mountPath: /out
    - name: consumer
      image: busybox:1.36
      command: ["sh", "-c", "cat /input/state.txt; sleep 3600"]
      volumeMounts:
        - name: exchange
          mountPath: /input
  volumes:
    - name: exchange
      emptyDir: {}
```

| Field | Example value | Role |
| --- | --- | --- |
| `volumes[].name` | `exchange` | Logical volume name in the **Pod** |
| `volumeMounts[].name` | `exchange` | Reference to a declared volume |
| `volumeMounts[].mountPath` | `/out` or `/input` | Path **inside that specific container** |
| `volumes[].emptyDir` | `{}` | Kubelet-managed ephemeral volume source |
| `containers[].name` | `producer`, `consumer` | Target container for `kubectl exec -c`/`logs -c` |

**`mountPath` does not have to match across containers.** Two containers only need `volumeMounts[].name` pointing to the same volume to share contents, subject to appropriate `subPath` and permission settings.

### 2.1. `mountPath` Is an Absolute Path Inside the Container

Typically written as:

```yaml
mountPath: /var/app/output
```

This is a path in the container's filesystem view, **not a path on the host node**. Do not assume a Pod volume at `/var/app/output` means the host node has an identically named folder holding the data.

`mountPath` must follow path syntax matching the OS, image, and runtime; Linux labs use `/...` paths. For Windows containers, path syntax and several volume/security features differ.

### 2.2. Mounting Obscures Existing Content at the Destination

Suppose an image contains:

```text
/etc/myapp/
  defaults.yaml
  app.yaml
```

You mount a whole volume at:

```yaml
mountPath: /etc/myapp
```

When the container starts, the volume contents at the mount point **obscure `/etc/myapp` from the image**. `defaults.yaml` in the image is not automatically merged with files in the volume.

This is why many operators use `subPath` to mount only a single file at `/etc/myapp/app.yaml` rather than shadowing all of `/etc/myapp`.

**Note:** the image file is not modified inside the base image; it is **hidden by the container's mount view**. Removing the mount or running a container without it reveals the image contents again.

### 2.3. Mounting One Volume Multiple Times in a Container

A container can mount a volume at multiple distinct paths or via different `subPath` values as permitted by the runtime. However, overlapping or colliding mount paths can trigger validation errors or surprising views.

Avoid:

```text
mount A: /data
mount B: /data/logs
```

unless you genuinely need nested mounts and understand mount ordering. One mount can shadow a portion of the path provided by another mount. When you merely need logical separation, prefer clear, non-overlapping paths and verify them.

### 2.4. Relationship to `workingDir`

`workingDir` sets the process's working directory inside the container. It **does not declare a volume** or decide which volume gets mounted.

```yaml
workingDir: /work
volumeMounts:
  - name: exchange
    mountPath: /work
```

Combining them can be convenient for an application, yet `workingDir: /work` **alone** creates no shared storage.

---

## 3. `emptyDir`: Ephemeral Volume Tied to the Pod Lifecycle

A common declaration:

```yaml
volumes:
  - name: workspace
    emptyDir: {}
```

When the Pod is assigned to a node, the kubelet prepares an empty volume for the Pod. Containers mounting that volume can create, edit, and read files per actual permissions.

### 3.1. Core Facts

- Each Pod receives its **own `emptyDir`**.
- Containers in the **same Pod** can share the volume via `volumeMounts`.
- A container restart inside the **same Pod** usually does not destroy data in `emptyDir`.
- If the Pod is deleted, replaced, evicted, or recreated on another node → the old Pod's `emptyDir` is no longer a datastore available to the new Pod.
- Two replicas in the same Deployment → **two Pods, two separate `emptyDir` volumes**, even if the YAML and volume name are identical.
- `emptyDir` **is not designed for data that requires durability**.

### 3.2. Example: Two Pods in the Same Deployment

```text
Deployment worker (replicas=2)

Pod worker-aaa on Node A:
  emptyDir "cache" → data A

Pod worker-bbb on Node B:
  emptyDir "cache" → data B

The two emptyDirs do NOT automatically sync or share.
```

If business logic requires multiple Pods to read the same state file, use an appropriate API/service or storage (e.g., a PVC with a suitable access mode, object store, or database), not `emptyDir`.

### 3.3. Init Containers Preparing Data in a Volume

A common pattern:

```text
init container:
  creates /workspace/logs, /workspace/cache
  sets owner/mode, writes bootstrap file
  exits

app container:
  uses /work/logs, /work/cache
  writes runtime data

sidecar:
  mounts /observe → read-only /work/logs
```

Standard `initContainers` run sequentially and complete before main app containers start. This is the natural place to **create `subPath` directories before app containers mount them**, avoiding reliance on runtime auto-creation behavior.

### 3.4. What Is `emptyDir` Suitable For?

- Scratch workspace for temporary file processing.
- Caches rebuildable from network/object stores.
- Shared log buffer between an app and a log processor in the same Pod.
- File handoff from an init container to an app container.
- UNIX domain sockets between processes in different containers of the same Pod (if permissions/paths match).
- Rendering temporary config/templates from managed sources, without storing secrets unless properly controlled.

**Do not use** `emptyDir` as the sole storage for databases, backups, or user data that must survive Pod rescheduling.

---

## 4. Two `emptyDir` Variants: Disk-Backed and Memory-Backed

### 4.1. Disk-Backed (Default)

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 256Mi
```

Without `medium: Memory`, `emptyDir` is normally backed by node local storage per kubelet/runtime configuration.

Notes:

- Data may reside on the node's local filesystem.
- Data in disk-backed `emptyDir` typically contributes to **local ephemeral-storage usage**.
- The kubelet tracks usage and may evict the Pod if limits are exceeded or the node hits disk pressure, depending on setup/accounting.
- `sizeLimit` **does not reserve a dedicated storage area** on the node.
- Output of `df` inside the container does not necessarily show a filesystem sized exactly to `sizeLimit`, because enforcement/accounting depends on runtime and kubelet configuration.

### 4.2. Memory-Backed `emptyDir` (tmpfs)

```yaml
volumes:
  - name: scratch-memory
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
```

This is a tmpfs volume backed by memory. Consequences:

- Data remains shared across containers mounting the volume in the **same Pod**.
- It does not become durable storage: removing the Pod loses the contents.
- Tmpfs data consumes **memory**, rather than counting like disk-backed `emptyDir` in local ephemeral-storage.
- Memory written by a container to tmpfs can be charged to that container's memory usage; writing too much can contribute to OOM/eviction when exceeding limits.
- `sizeLimit` does not add allocatable memory or raise the container's memory limit.

**Do not choose tmpfs merely because it is "faster"** while ignoring memory budgets, OOM risk, data nature, and application needs.

### 4.3. Quick Comparison

| Criterion | `emptyDir: {}` | `emptyDir.medium: Memory` |
| --- | --- | --- |
| Typical backend | Node local storage | tmpfs/memory |
| Data survives container restart in same Pod | Usually yes | Usually yes |
| Data retained after Pod deletion | No | No |
| Primary pressured resource | Disk / local ephemeral-storage | Memory |
| Best suited for | Scratch, file caches, temporary logs | Small buffers, RAM-speed scratch |
| Risks | DiskPressure, eviction, out of space | Memory pressure, OOM/eviction |
| Does `sizeLimit` guarantee pre-allocated space? | No | Adds no memory budget |

### 4.4. `emptyDir` vs. Container Writable Layer

An application writing `/tmp/a.txt` in its private writable layer is different from writing to an `emptyDir` mounted at `/work`.

Container writables can be wiped when the container is recreated, whereas a Pod volume can persist across container restarts. If an application needs data kept across restarts within the Pod lifecycle, **configure the right `mountPath`** instead of writing arbitrarily into the container's writable layer.

---

## 5. `subPath`: Mounting Only Part of a Volume

`subPath` is a **relative path inside the volume** so that a container only sees a selected subdirectory or file at `mountPath`.

Example volume layout:

```text
workspace volume root
├── logs/
│   ├── heartbeat.txt
│   └── errors.txt
├── cache/
│   └── state.txt
└── bootstrap.txt
```

Writer mounts the whole volume:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /work
```

Reader mounts only the `logs` directory:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /observed
    subPath: logs
    readOnly: true
```

This creates the view:

```text
writer:
  /work/logs/heartbeat.txt  → volume root/logs/heartbeat.txt
  /work/cache/state.txt     → volume root/cache/state.txt

reader:
  /observed/heartbeat.txt   → volume root/logs/heartbeat.txt
  /observed/errors.txt      → volume root/logs/errors.txt
```

Reader cannot see `/work/cache` **through the `/observed` mount**. However, if reader has another mount to the same volume root or access to another source, `subPath` does not create absolute isolation on its own.

### 5.1. `subPath` Is Not a New Volume

`subPath: logs` **does not create** an independent volume named `logs`. It selects a subdirectory inside the underlying volume. Data lifetime, capacity, I/O, inode budget, encryption, and backing storage are still governed by the **root volume**.

Two `subPath` mounts on one `emptyDir` share **one total effective quota/capacity**—each `subPath` does not get its own separate `sizeLimit`.

### 5.2. `subPath` Uses a Relative Path

```yaml
subPath: logs
```

or:

```yaml
subPath: logs/2026
```

Do not put an absolute path like `/logs` here. `mountPath` is the absolute path **inside the container**.

Never attempt to put `..` or symlinks pointing outside the volume to reach the host filesystem. The kubelet enforces validation/hardening against many `subPath` escapes; it is not an API to mount arbitrary paths outside the provisioned source.

### 5.3. Pre-Creating Directories

A fresh `emptyDir` starts empty. Let an init container create:

```bash
mkdir -p /workspace/logs /workspace/cache
```

before app containers mount `subPath: logs` or `subPath: cache`.

Kubernetes/runtimes handle certain missing `subPath` cases, yet you should not rely on auto-creation when you need **exact file vs. directory types, owner, group, mode**, and reproducible lifecycles.

### 5.4. Mounting a Specific File

A `subPath` can point to a file:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app.conf
    subPath: app.conf
    readOnly: true
```

In this case, `config/app.conf` in the source must be a file containing the desired content. The destination parent `/etc` exists in typical Linux images; if the parent path is missing or a file mount collides with a directory, `FailedMount`/container creation errors can occur.

**Do not mix up directory `subPath` and file `subPath`.** `subPath: logs` meant for a directory should not be mounted onto a target expected to be a JSON file.

### 5.5. `subPath` Does Not Block All Lateral Access

Consider the split:

```text
container A → workspace volume /work (full volume, RW)
container B → workspace volume /only-logs (subPath=logs, RO)
```

Container A can still edit/delete files under `logs`. Reader B sees those changes if filesystem and mount semantics allow. `readOnly` on B **does not prevent A from writing to the volume**.

To protect data from an untrusted process or tenant, use proper security boundaries: workload separation, storage permissions, RBAC/Pod Security, node isolation, and application controls; `subPath` is merely **a mount view scope**.

---

## 6. `subPathExpr`: Selecting a Subdirectory via Environment Variables

`subPathExpr` allows **expanding container environment variables** inside the `subPath` string, for example:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
volumeMounts:
  - name: workspace
    mountPath: /data
    subPathExpr: $(POD_NAME)
```

Suppose the Pod is named `report-123`; the `subPath` resolves to `report-123` inside the volume root. This is expansion in **mount configuration**, not a shell command executed inside the container.

### 6.1. Distinguishing `subPath` and `subPathExpr`

| Field | Value | How it resolves |
| --- | --- | --- |
| `subPath` | `logs` | Fixed relative path string |
| `subPathExpr` | `$(POD_NAME)/logs` | Relative path after expanding supported env vars |

**Do not declare both `subPath` and `subPathExpr` in the same `volumeMount`.** They are mutually exclusive alternatives.

### 6.2. `$(POD_NAME)` Is Not Shell Command Substitution

In Unix shells, `$(date)` runs the `date` command; in `subPathExpr`, Kubernetes uses `$(VAR)` syntax to reference an **environment variable declared on the container**.

Do not write:

```yaml
subPathExpr: $(date +%Y%m%d)
```

expecting the kubelet to execute `date`. Variables must already be populated via `env`, the Downward API, or valid Pod spec definitions.

### 6.3. Creating the Matching Directory Before Mounting

If an init container prepares a directory named after the Pod:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
command:
  - /bin/sh
  - -c
args:
  - mkdir -p "/bootstrap/$POD_NAME"
volumeMounts:
  - name: workspace
    mountPath: /bootstrap
```

the app container can use `subPathExpr: $(POD_NAME)` mounted at `/data`. Init and app containers share Pod metadata, yet **each container must declare its own `env` entry** when needed.

### 6.4. Should You Partition `emptyDir` by Pod Name?

It works well for learning variable expansion, but remember: **every Pod already has its own `emptyDir`**. Nesting a Pod-named subdirectory under `emptyDir` **adds no isolation across Pods** and does not make data durable.

`subPathExpr` is more practical on volumes shared by design across multiple objects (e.g., one backing volume holding multiple subdirectories), subject to access modes, storage drivers, and permissions. Never use `subPathExpr` to work around `ReadWriteOnce` limits or invent cross-node storage sharing.

---

## 7. Mount `readOnly` vs. File Permissions

Example:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /observed
    subPath: logs
    readOnly: true
```

`readOnly: true` requests that the mount inside that container be **read-only**. This restricts writes through **this mount view**, even if underlying file modes allow writes for that UID/GID.

Another container can still mount the volume **read-write**:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /work
    readOnly: false
```

and write to the exact same files. Therefore:

- `readOnly` is a property **of the `volumeMount`**, not a global lock across all containers.
- One `readOnly` mount does not make volume files immutable or write-protected from other writers.
- Kubernetes has inherently read-only or policy-restricted volume types (such as ConfigMap/Secret) that cannot be made writable merely by setting `readOnly: false`.
- File permissions (modes/ACLs) still matter for read-write mounts.

### 7.1. `readOnlyRootFilesystem` Is Different from `volumeMounts[].readOnly`

In a container's `securityContext`:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

mounts the container's root filesystem read-only. Separately attached Pod volumes can still be writable depending on type and `volumeMounts`:

```text
readOnlyRootFilesystem: true
  image rootfs /etc, /usr, /tmp ... read-only
  /work (emptyDir, readOnly:false) → writable
```

This is a useful hardening pattern: block arbitrary writes to the root filesystem while granting only the exact workspace volume needed.

If the app needs to write to `/tmp`, mount a dedicated `emptyDir` at `/tmp` or configure an alternative path; do not disable `readOnlyRootFilesystem` without verifying why.

### 7.2. `readOnly` Does Not Grant Read Access If OS Permissions Forbid It

A file with mode:

```text
-rw-------  UID=10001 GID=2000
```

allows only UID 10001 to read it. A container running as UID 10002 with a `readOnly: true` mount does not automatically gain read permission.

Conversely, a `0666` file inside a `readOnly: true` mount still cannot be written through that mount.

**Effective access** is the intersection of mount flags, filesystem permissions, process credentials, security policies, and storage backend behavior.

---

## 8. UID, GID, Mode, `umask`, and `setgid` Directories

Containers in the same Pod **do not have to run with the same UID**. On Linux, file permissions can determine whether container B can read/write files created by container A.

### 8.1. Basic POSIX Permissions

Example:

```text
drwxrws---  owner=10001 group=2000 /work/logs
-rw-rw----  owner=10001 group=2000 /work/logs/state.txt
```

- `d` indicates a directory.
- Owner `10001` has `rwx` permissions on the directory.
- Group `2000` has `rwx` permissions plus the `setgid` bit on the directory.
- Others have no permissions.
- `0660` on the file: owner/group read and write; others have no permissions.

A container running as UID 10002 with **GID 2000** can read/write `state.txt` if mounted read-write and no other policy blocks it. A container with UID 10003 not belonging to group 2000 normally gets `Permission denied`.

### 8.2. Directories Require Execute Permission to Traverse

On Linux, to `cat /work/logs/state.txt`, a process needs:

- Execute/search permission on parent directories.
- Read permission on the file.
- Read permission on the directory to list filenames via `ls`, though opening a file whose name is already known primarily depends on directory search/execute.

A `0644` file can still be **unreadable** if its parent directory is `0700` owned by a different UID.

### 8.3. `umask` Controls the Mode of Newly Created Files

For example, a process sets:

```bash
umask 0002
printf 'hello\n' > /work/logs/example.txt
```

Normally, new files start from `0666` minus `umask` → typically **0664**. New directories start from `0777` minus `umask` → typically **0775**, before considering `setgid`/ACLs.

If `umask 0077` is active, new files default to `0600`, blocking sidecars with a different UID from reading them even when `fsGroup` is configured.

**`fsGroup` does not rewrite every new file's mode to bypass the app's `umask`.** Align file-creation conventions, directory permissions, and group membership.

### 8.4. The `setgid` Bit on Shared Directories

A directory with mode `2770`:

```bash
chmod 2770 /work/logs
```

typically causes new entries created inside it to inherit the directory's group per Linux semantics. This helps when multiple UIDs create files and want to preserve group `2000` for group read/write.

However, group write permission on newly created files still depends on `umask` and application logic. Verify real outcomes with:

```bash
ls -ldn /work/logs
ls -ln /work/logs
id
```

### 8.5. `chmod 777` Is Not a Default Fix

In a simple lab, `chmod -R 777 /data` can make permission errors vanish, yet it opens unnecessary read/write access inside the Pod and masks ownership issues.

Better practice:

1. Run containers with non-root UIDs.
2. Pick a shared GID appropriately.
3. Set `fsGroup` on volume types that support it.
4. Create directories in an init container with restrictive modes.
5. Configure `umask` for newly created files.
6. Set `readOnly: true` on read-only consumers.
7. Verify UID/GID/mode on real files.

---

## 9. `securityContext` and Volume Permissions at Pod/Container Scope

Example for a Linux Pod:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  containers:
    - name: writer
      image: busybox:1.36
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 9.1. Fields with Distinct Roles

| Field | Meaning |
| --- | --- |
| `runAsUser` | UID of the running process inside the container |
| `runAsGroup` | Primary GID of the process |
| `fsGroup` | Supplemental GID applied to volume access under supported mechanisms |
| `supplementalGroups` | Additional GIDs added to process credentials |
| `fsGroupChangePolicy` | Kubelet policy for adjusting ownership/permissions on **certain volume types**, not every driver |
| `runAsNonRoot` | Requires processes not to run as root per policy/kubelet checks |
| `readOnlyRootFilesystem` | Container's root filesystem is read-only |
| `allowPrivilegeEscalation: false` | Restricts process privilege escalation mechanisms |
| `capabilities.drop` | Drops unnecessary Linux capabilities |
| `seccompProfile` | Selects a seccomp syscall policy where supported by the environment |

### 9.2. `fsGroup` Helps Sharing, Not Magic

For supported volume types, the kubelet can configure volume ownership/group access so processes in that group can access files. However:

- Behavior depends on volume plugin, filesystem, CSI driver, and implementation.
- Some drivers handle `fsGroup` differently, have limits, or ignore it.
- `fsGroupChangePolicy` does not apply identically across all volume types.
- `fsGroup` does not override a mount's `readOnly: true`.
- Files created by an app with mode `0600` can still block containers running under another UID.
- Windows containers do not use POSIX UID/GID the same way.

For Linux `emptyDir` in this lab, `fsGroup: 2000` paired with `runAsGroup: 2000`, mode `2770`, and `umask 0002` gives a clean demonstration. If admission or the container runtime overrides user/group, **run `id` inside the container** to confirm.

### 9.3. Process Credentials Can Differ Between Containers

Pod-level context:

```yaml
securityContext:
  runAsUser: 10001
  runAsGroup: 2000
  fsGroup: 2000
```

Container-level override:

```yaml
containers:
  - name: reader
    securityContext:
      runAsUser: 10002
```

`reader` runs as UID 10002 while keeping the GID/`fsGroup` supplied by the Pod context, unless altered by policy/runtime. This demonstrates how **different UIDs can still read/write a shared volume via group membership**.

### 9.4. Init Container Permissions

An init container preparing directories needs sufficient permissions on the volume. Do not assume init containers **must run as root** and run `chown -R` across the entire volume.

Many environments enforce **restricted Pod Security**, prohibiting root, `privileged`, `hostPath`, or dangerous capabilities. Using `fsGroup`, non-root init, group permissions, and suitable volume drivers is far more policy-friendly.

If a volume does not support the permissions you need, redesign or provision per platform support rather than opening a privileged init container in production just to avoid investigating `Permission denied`.

---

## 10. Sharing Data Across Containers Does Not Mean Business Synchronization

A volume mount lets two processes see the same files, yet it does not automatically solve:

- Who is allowed to write.
- How many concurrent writers exist.
- Whether a reader sees a half-written file.
- Whether the app requires locking or transactions.
- How to recover if the producer crashes mid-write.
- Who cleans up temporary files and when.
- Whether data needs checksums, schema versions, or encryption.

### 10.1. Simple Handoff

A producer:

```bash
printf 'status=ready\n' > /work/logs/status.txt
```

Consumer:

```bash
cat /observed/status.txt
```

If the consumer reads right as the producer truncates and rewrites the file, it can observe an empty or incomplete state. A shared volume makes no promise of transactional updates.

### 10.2. Write to a Temporary File, Then Rename Within the Same Filesystem

A pattern that reduces reading partially written files:

```bash
printf 'status=ready\n' > /work/logs/status.tmp
mv /work/logs/status.tmp /work/logs/status.txt
```

On filesystems supporting POSIX atomic rename **within the same filesystem**, `rename` typically ensures readers see either the old or the new version rather than a half-written file. However:

- It does not solve uncoordinated concurrent writers.
- It does not guarantee data has been durably synced to storage.
- With `emptyDir`, deleting the Pod still loses the data.
- A cross-filesystem `mv` may not be atomic.
- Clients holding an open file descriptor to the old file continue reading the old inode.

For complex protocols, use IPC, queues, sockets, or application-level state handling rather than building a database out of temp files.

### 10.3. File Permissions Also Depend on Where New Files Are Created

A writer might `chmod` a directory properly, yet when using a `mv tempfile` pattern, a file created in another directory brings its original mode/group over. Create temp files **inside the shared directory** under the same permission policy, or set explicit mode/ownership before renaming.

### 10.4. Do Not Use `emptyDir` as Shared State Across Replicas

If Pod A writes `/work/state.json` and Pod B cannot see it, that is not a sync bug. Two Pods in the same Deployment or different Deployments have separate volume scopes unless backed by dedicated shared storage. `emptyDir` does not support cross-Pod replication.

---

## 11. Capacity: `emptyDir.sizeLimit`, `ephemeral-storage`, Memory, and Eviction

### 11.1. Three Limits to Understand

| Concept | Effect |
| --- | --- |
| `emptyDir.sizeLimit` | Limits/caps usage of an `emptyDir` per kubelet/volume implementation |
| Container `resources.requests.ephemeral-storage` | Local ephemeral storage amount used by scheduler for placement where accounting/resource support exists |
| Container `resources.limits.ephemeral-storage` | Local ephemeral-storage usage threshold that can contribute to kubelet Pod eviction when exceeded |
| `resources.requests/limits.memory` | Memory resource, strongly relevant to memory-backed `emptyDir` |
| Node `DiskPressure`/`MemoryPressure` | Can trigger Pod evictions even when the application itself is healthy |

### 11.2. Disk-Backed `emptyDir` Is Not Guaranteed 100% Reserved Capacity

Example:

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 200Mi
```

`sizeLimit: 200Mi` does not mean the node set aside an exclusive 200Mi for the Pod. If the node disk runs low or the kubelet lacks matching accounting, the Pod can still hit `ENOSPC`, eviction, or runtime-dependent behavior.

Monitor the node filesystem, total local `ephemeral-storage` requests/limits, and actual disk usage rather than relying solely on `du` inside one container.

### 11.3. Memory-Backed `emptyDir` Does Not Count Toward Disk `ephemeral-storage` the Same Way

Example:

```yaml
volumes:
  - name: fast-buffer
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

If the process fills 64Mi of tmpfs, that memory consumption still affects memory accounting. A container with a 32Mi memory limit can hit OOM or errors before ever reaching 64Mi depending on other memory usage.

**Do not treat memory-backed `emptyDir` as a way to "bypass" memory limits.**

### 11.4. What Does Local `ephemeral-storage` Include?

Depending on kubelet configuration and measurement support, local ephemeral storage typically covers:

- Container writable layers.
- Container logs.
- Disk-backed `emptyDir` volumes.
- Other local files and directories per kubelet accounting.

Measurement can differ when nodes use multiple filesystems, overlayfs, project quotas, or specific container runtimes. If `ephemeral-storage` metrics look unexpected, review your cluster's kubelet filesystem layout and docs.

### 11.5. Real-World Scenario

```text
writer writes 500Mi to disk-backed emptyDir
emptyDir.sizeLimit = 100Mi
node is experiencing DiskPressure
```

Possible consequences include write failure or eviction—not Kubernetes automatically spilling 400Mi onto a PVC. The application must:

1. Set realistic limits and requests.
2. Clean up temporary caches and logs.
3. Support retries after Pod replacement and data reloading.
4. Monitor usage and evictions.
5. Choose an appropriate persistent volume if data must not be lost.

---

## 12. `subPath` with ConfigMap/Secret: The Update Trap

A common reason to use `subPath` is **injecting a single file into an app directory** without obscuring the rest of the image contents.

Example:

```yaml
volumes:
  - name: app-config
    configMap:
      name: app-config
containers:
  - name: app
    image: busybox:1.36
    command: ["sh", "-c", "cat /etc/app.conf; sleep 3600"]
    volumeMounts:
      - name: app-config
        mountPath: /etc/app.conf
        subPath: app.conf
        readOnly: true
```

However, **there is an important limitation**: a container mounting a ConfigMap or Secret volume via **`subPath` will not receive automatic updates to that ConfigMap/Secret** under normal projected volume update mechanics.

### 12.1. Normal Directory Mount and Eventual Updates

With a ConfigMap volume mounted as an entire directory:

```yaml
volumeMounts:
  - name: app-config
    mountPath: /config
    readOnly: true
```

the kubelet updates the projected files **eventually** after the ConfigMap changes (assuming no immutable object or restricting policy/mechanism), subject to sync/cache intervals. Instant millisecond updates are not guaranteed, and the app still needs to **reload config** if cached in memory.

### 12.2. `subPath` Typically Remains Bind-Mounted to an Old Snapshot/File

When `subPath: app.conf` mounts only one file, the ConfigMap/Secret projected volume's atomic symlink swap does not automatically swap that bind-mounted file.

Hence:

```text
ConfigMap app.conf: version 1
Pod with subPath mount /etc/app.conf → version 1

ConfigMap updated to version 2
Full directory mount in one container → eventually sees version 2
SubPath file mount in another container → still sees version 1
```

**Especially important for TLS Secrets holding certificates/keys:** if an app mounts a TLS Secret via `subPath`, cert-manager rotating the Secret does not automatically update the certificate/key files inside the running container. You may need a Pod rollout/recreation or a different mount/reload model.

### 12.3. Do Not Assume `kubectl apply configmap` Reloaded the App

There are three separate steps:

1. ConfigMap/Secret API object is updated.
2. Kubelet projected volume mount reflects the new contents if the mount type supports it.
3. The application detects and re-reads the new file.

A gap at step 3 leaves the app running with old config even when the file changed. `subPath` can stop at step 2. Design restarts/rollouts or file-watch/reload behavior to match actual semantics.

### 12.4. When Is `subPath` Still Suitable for a Config File?

When you **intentionally** want an immutable per-Pod config snapshot for the Pod's lifetime and roll out Pods whenever config changes, `subPath` can fit. Or when you must avoid shadowing sibling files in an image directory and accept rollouts.

If live hot-reload from file updates is needed:

- Mount the ConfigMap/Secret **as a full directory** at an appropriate path.
- Update the app's config search path instead of overwriting a single file baked into the image.
- Use an approved sidecar/sync/reload controller when combining multiple sources.
- Test driver/controller/app behavior instead of assuming every projected volume updates with identical timing.

### 12.5. Environment Variables from ConfigMap/Secret Do Not Auto-Update Either

When using `envFrom` or `env.valueFrom` referencing a ConfigMap/Secret, environment variables of a **running process** do not automatically change when the object changes. That is a **separate** limitation from `subPath`; environments are generally initialized when the container starts.

Do not assume that because full directory mounts eventually update, process environment variables will update too.

---

## 13. `emptyDir`, Generic Ephemeral, CSI Ephemeral, and PVC

This chapter covers ephemeral volumes, yet **not every short-lived volume is an `emptyDir`**.

| Volume type | Where does data come from? | Lifecycle | Characteristics |
| --- | --- | --- | --- |
| `emptyDir` | Node local disk or memory | Same as Pod | Shared across containers in same Pod, non-persistent on Pod deletion |
| ConfigMap/Secret/projected | Kubernetes API or token/config sources | Same as mount/Pod; source objects live independently | Usually read-only, updates per projection semantics (except `subPath`) |
| Generic ephemeral volume | PVC template provisioned for the Pod, backed by StorageClass/CSI | PVC created/deleted with Pod under normal owner/lifecycle | Supports filesystem/block storage semantics and access modes |
| Inline CSI ephemeral volume | CSI driver configured for inline ephemeral usage | Tied to Pod | Driver-dependent; no PVC object for inline mode |
| Directly referenced PVC | PV and storage backend | Can outlive Pod | Used for data that must persist, per reclaim/access mode/storage |

### 13.1. Generic Ephemeral Volumes Use a PVC Under the Hood

Illustrative Pod spec snippet:

```yaml
volumes:
  - name: scratch-pvc
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes:
            - ReadWriteOnce
          storageClassName: fast-sc
          resources:
            requests:
              storage: 2Gi
```

This is a **configuration snippet**, not a standalone runnable manifest. `fast-sc` is a placeholder you must replace with a StorageClass provided by your platform team. Generic ephemeral uses a PVC created by Kubernetes for the Pod; the StorageClass/CSI can impose its own topology, quotas, cost, and mount permissions.

**Do not think of a generic ephemeral PVC as a "faster `emptyDir`"** or assume data is kept when the Pod is deleted. The volume/PVC lifecycle is managed by controllers under ephemeral semantics. For long-term retention, use an independently managed PVC.

### 13.2. CSI Ephemeral Volumes

Inline CSI ephemeral volumes depend on a supporting driver and valid configuration. They can provide scratch or node-specific secrets/data, yet **semantics are not identical across drivers**. Always check driver docs for access, `subPath` support, `fsGroup`, sharing, and cleanup.

### 13.3. Choosing the Right Volume Type for the Goal

| Goal | Recommendation |
| --- | --- |
| Writer and reader in same Pod exchange a few temp files | `emptyDir` |
| Data should vanish when Pod is deleted yet needs a CSI StorageClass | Generic/CSI ephemeral where supported |
| App receives ConfigMap/Secret updates | Full projected directory mount + appropriate app reload |
| Each Pod replica gets an independent scratch workspace | `emptyDir` in Pod template |
| Stateful workload must preserve data across Pod recreation | PVC/PV, StatefulSet `volumeClaimTemplates` as appropriate |
| Multiple Pods need the same filesystem | Storage backend/access mode that genuinely supports it, or a service API |
| Large data needing backups/durability | Persistent storage or object store |

`subPath` never turns a temporary volume into a persistent one. It only changes **which portion of the path** is mounted into the container.

---

## 14. Mount Safety: Data Scope, Paths, and Permissions

### 14.1. `subPath` Selects a Path, Not Multi-Tenant Authorization

If container A has:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /all
```

and container B has:

```yaml
volumeMounts:
  - name: workspace
    mountPath: /logs
    subPath: logs
    readOnly: true
```

container B only sees `/logs`, yet container A can still edit/delete everything under `logs` if permissions allow. Containers in the same Pod are generally treated as a tightly coupled trust group, not strongly isolated tenants.

**Do not use `subPath` to protect secrets between untrusted containers in the same Pod.** Separate workloads, scope credentials properly, and use network/API auth and formal storage permissions.

### 14.2. Do Not Mount Over Unnecessary System Directories

Mount paths can cause confusing failures if placed over:

```text
/etc
/usr
/bin
/lib
/var/run
```

For instance, mounting an empty `emptyDir` over `/etc` can obscure DNS resolver configuration, certificates, or system files needed by the image. Mounting over `/usr` can hide binaries and runtime libraries.

Prefer explicit application paths such as:

```text
/work
/cache
/var/app/tmp
/run/app
/config
```

If you genuinely need to inject a single file under `/etc`, use a file `subPath` **with awareness of update limitations and target file type**, or adjust the application's config search path.

### 14.3. Do Not Use `hostPath` Instead of `emptyDir` for Debugging Convenience

`hostPath` gives the Pod access to node paths, introducing far higher security risk and lacking `emptyDir`'s portability.

When you merely need to share scratch data between two containers **in the same Pod**:

```yaml
volumes:
  - name: workspace
    emptyDir: {}
```

is the right choice, not:

```yaml
# DO NOT use just to create shared scratch between containers
volumes:
  - name: workspace
    hostPath:
      path: /var/lib/my-shared-data
```

`hostPath` may be banned by Pod Security policies and impacts node security/cleanup. Do not deploy it in production without a vetted technical requirement and approval.

### 14.4. `mountPropagation` Is Not Data Sharing

`mountPropagation` controls how **mount events** propagate from host to container or vice versa (under supported modes), typically needed by specialized components such as storage drivers or privileged agents.

It is **unnecessary** for two containers in the same Pod to read shared files in an `emptyDir`.

Never enable `Bidirectional` just to fix "reader cannot see writer's file," as it can propagate mount events to the host or other containers and faces strict platform/security restrictions.

### 14.5. Symlinks, Path Traversal, and Kubelet Hardening

`subPath` has historically required substantial kubelet hardening against path-traversal and symlink attacks. Modern Kubernetes performs path/`subPath` validation during mounting, yet:

- Keep kubelet and runtimes updated per security advisories.
- Never use `..` to escape the volume root.
- Never rely on symlinks created by untrusted applications to select mount sources.
- Restrict permissions to modify input paths if untrusted containers exist.
- Never try to bypass validation checks when a lab reports an error.

**An existing path inside an image does not guarantee it can be mounted over by every volume type and Pod Security context.** When errors occur, read logs/Events instead of blindly raising privileges.

---

## 15. Lab Preparation: Cluster, Namespace, and Permission Boundaries

> **Lab goal:** Prove that two main containers in the same Pod can view the same files via different `mountPath` values; `reader` mounts **only `subPath: logs` in read-only mode**, while `writer` mounts the full `emptyDir` to write logs/cache. An init container pre-creates the directories. All operations stay inside a dedicated `volume-mount-lab` namespace without modifying StorageClasses, CNI, node filesystems, kubelet, or shared namespaces.

### 15.1. Check Kubeconfig Context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

If the context points to production or a cluster where you lack permission to create learning resources, **do not run the lab there**. The steps below create/delete Pods and ConfigMaps, with no PVCs or public Services.

### 15.2. Check RBAC

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n volume-mount-lab
kubectl auth can-i get pods -n volume-mount-lab
kubectl auth can-i create pods/exec -n volume-mount-lab
kubectl auth can-i create configmaps -n volume-mount-lab
kubectl auth can-i delete pods -n volume-mount-lab
```

If you lack permission to inspect nodes or other namespaces, the lab can still run inside an assigned namespace. Never escalate privileges via ServiceAccounts or privileged Pods.

### 15.3. Create the Namespace

```bash
kubectl create namespace volume-mount-lab

kubectl get namespace volume-mount-lab
```

If the namespace already exists and you **do not** know its owner, do not reuse or delete it. Pick another approved lab namespace and replace the name consistently across all YAML and commands.

### 15.4. Check Runtime Policies

The lab uses:

- `busybox:1.36` image for init/writer/reader; cluster must allow pulling it.
- Linux containers, UID 10001/10002 and GID 2000.
- `fsGroup: 2000`, non-root runtime, `readOnlyRootFilesystem: true`.
- `emptyDir` with a small `sizeLimit`; each container has small requests/limits.
- Two continuously running app containers; reader output via `kubectl logs`.

If admission requires image digests, restricts registries, or mandates other security settings, adapt to approved policies **while preserving the mount/permission design**. POSIX permission examples may not apply verbatim to Windows containers.

### 15.5. What This Lab Does Not Prove

- Does not prove data persists after Pod replacement.
- Does not prove sharing across multiple Pods.
- Does not prove RBAC/tenant isolation.
- Does not benchmark production storage IOPS/latency.
- Does not test CSI drivers or PVCs.
- Does not grant host filesystem access.
- Does not guarantee every Kubernetes version/OS/runtime handles edge cases identically.

---

## 16. Complete Manifest: Init Container, Writer, and Reader

Save `shared-files-demo.yaml` **on your lab workstation**, not in any curriculum metadata directory.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-files-demo
  namespace: volume-mount-lab
  labels:
    app: shared-files-demo
    lab: volume-mounts
spec:
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault

  initContainers:
    - name: prepare-directories
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          mkdir -p /workspace/logs /workspace/cache
          chmod 2770 /workspace/logs /workspace/cache
          printf 'prepared by init container\n' > /workspace/logs/init.txt
          ls -ldn /workspace /workspace/logs /workspace/cache
      volumeMounts:
        - name: workspace
          mountPath: /workspace
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          umask 0002
          counter=0
          while true; do
            counter=$((counter + 1))
            printf 'tick=%s pod=%s\n' "$counter" "$HOSTNAME" \
              > /work/logs/heartbeat.txt
            printf 'cache-tick=%s\n' "$counter" > /work/cache/state.txt
            sleep 5
          done
      volumeMounts:
        - name: workspace
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if [ -f /observed/heartbeat.txt ]; then
              cat /observed/heartbeat.txt
            else
              echo "Waiting for heartbeat.txt"
            fi
            sleep 10
          done
      volumeMounts:
        - name: workspace
          mountPath: /observed
          subPath: logs
          readOnly: true
      securityContext:
        runAsUser: 10002
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"

  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 64Mi
```

### 16.1. Volume Breakdown

The Pod declares:

```yaml
volumes:
  - name: workspace
    emptyDir:
      sizeLimit: 64Mi
```

`workspace` is **one Pod-level volume object**; there are not three volumes just because three containers mount three paths.

All three containers reference:

```yaml
name: workspace
```

Yet they mount:

| Container | `mountPath` | `subPath` | Read/write via mount |
| --- | --- | --- | --- |
| `prepare-directories` | `/workspace` | None | RW |
| `writer` | `/work` | None | RW |
| `reader` | `/observed` | `logs` | RO |

### 16.2. Why Does the Init Container Create the Directories?

When `emptyDir` is freshly prepared, it is empty. The init container runs:

```bash
mkdir -p /workspace/logs /workspace/cache
chmod 2770 /workspace/logs /workspace/cache
```

ensuring `logs` and `cache` **actually exist** with usable mode and group in the Linux lab environment. Main container `reader` mounts only `logs`, avoiding reliance on the runtime auto-creating `subPath` targets.

### 16.3. Why Does `reader` Use a Different UID from `writer`?

Pod-level UID 10001 applies to `writer` and `init`. `reader` overrides:

```yaml
securityContext:
  runAsUser: 10002
```

When `fsGroup: 2000` is supported by the volume, `reader` still holds group membership allowing it to read `logs`. `writer` uses `umask 0002` so newly created files normally grant group read. This proves **you do not need identical UIDs** to share files.

If your cluster/volume driver does not apply `fsGroup` as expected, the lab may fail with `Permission denied`. That is a signal to inspect real permissions, not an excuse to `chmod 777` regardless of policy.

### 16.4. Why Does `writer` See `cache` While `reader` Does Not?

`writer` mounts the **volume root**:

```text
/work/logs/heartbeat.txt
/work/cache/state.txt
```

`reader` mounts **only the `logs` `subPath`**:

```text
/observed/heartbeat.txt
/observed/init.txt
```

`reader` has no `/observed/cache/state.txt` through that mount because `/observed` maps to the volume's **`logs/`** directory, not the volume root.

### 16.5. Why Does `readOnlyRootFilesystem` Not Stop `writer` from Writing?

`writer`:

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: workspace
    mountPath: /work
```

The image's root filesystem is locked against writes, **yet `/work` is a separate read-write mount**. Writes by `writer` under `/work` still succeed. If `writer` attempts to write `/tmp/rootfs-proof.txt` without a separate `/tmp` mount, a read-only filesystem error is expected.

### 16.6. Limitations of This Example

- `emptyDir.sizeLimit: 64Mi` only illustrates a small cap and does not guarantee the node reserved 64Mi.
- A Pod with two long-running containers is not a production design for every workload.
- BusyBox was chosen for simplicity; organizational images may have different commands/tools.
- `fsGroup` behavior depends on volume implementation.
- `reader` only reads logs; `writer` can modify them.
- `heartbeat.txt` is an overwritten state file, not an append-only log or durable record.
- If `writer` crashes/restarts, `counter` resets to 0 while the volume retains old files until overwritten.

---

## 17. Deploying and Verifying: Which Files Are Actually Shared?

### 17.1. Validate Before Applying

```bash
kubectl apply --dry-run=client -f shared-files-demo.yaml

kubectl apply --dry-run=server -f shared-files-demo.yaml
```

Server dry-run catches schema/admission/RBAC issues, yet **does not create the real volume** and does not prove filesystem permissions or Pod scheduling will succeed.

### 17.2. Apply and Wait for Ready

```bash
kubectl apply -f shared-files-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/shared-files-demo \
  --timeout=180s
```

Observe:

```bash
kubectl -n volume-mount-lab get pod shared-files-demo -o wide

kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl -n volume-mount-lab get events \
  --sort-by=.lastTimestamp
```

If the Pod is not Ready, check `initContainerStatuses`, container statuses, Events, and Pod Security admission first. A mount error in an init container prevents the entire Pod from starting main containers.

### 17.3. Inspect Init Container Logs

```bash
kubectl -n volume-mount-lab logs shared-files-demo \
  -c prepare-directories
```

Expect to see `/workspace`, `/workspace/logs`, and `/workspace/cache` with modes/groups. Exact formatting may vary slightly depending on BusyBox filesystem behavior.

### 17.4. Inspect Reader Logs

```bash
kubectl -n volume-mount-lab logs shared-files-demo \
  -c reader --tail=20
```

Expected updating lines:

```text
tick=1 pod=shared-files-demo
tick=3 pod=shared-files-demo
tick=5 pod=shared-files-demo
```

Exact tick numbers and timing are illustrative. `reader` reads the current file state and will not necessarily see every write since `writer` loops every 5s while `reader` loops every 10s. This also demonstrates the **difference between shared file state and an event queue**.

### 17.5. Check Actual ID and Permissions in `writer`

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'id; ls -ldn /work /work/logs /work/cache; ls -ln /work/logs; cat /work/cache/state.txt'
```

Observe:

- `writer`'s UID is typically `10001`.
- Primary GID and/or supplemental groups include `2000`.
- `heartbeat.txt` is owned by UID 10001.
- `logs`/`cache` directories have group 2000 and the `setgid` bit if supported as designed.
- `state.txt` exists inside `cache` even though `reader` mounts only `logs`.

### 17.6. Check Actual ID and Permissions in `reader`

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'id; ls -ldn /observed; ls -ln /observed; cat /observed/heartbeat.txt'
```

Expect `reader`'s UID to be `10002` while still successfully reading `heartbeat.txt`. This is the result of the shared volume, group permissions, and read-only mount—not `reader` having its own copy from the image.

### 17.7. Create a New File in `writer`, Read It in `reader`

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'umask 0002; printf "from-writer\n" > /work/logs/manual.txt'

kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- \
  cat /observed/manual.txt
```

Expect `reader` to display:

```text
from-writer
```

Proof:

```text
Writer /work/logs/manual.txt
    ⇅ same emptyDir volume, subPath logs
Reader /observed/manual.txt
```

### 17.8. Test Read-Only Mount via Intentional Failure

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'touch /observed/should-not-write.txt && echo UNEXPECTED_WRITE || echo WRITE_BLOCKED'
```

When `readOnly: true` is in effect, `touch` must fail. Look for **`Read-only file system`** or an equivalent error; printing `WRITE_BLOCKED` alone does not distinguish a read-only mount from a permission error or missing path.

If `UNEXPECTED_WRITE` appears, stop and inspect the live Pod spec, exact container/`mountPath`, admission mutations, and runtime—do not mark the test passed.

### 17.9. Distinguish RO Rootfs from RW Volume

`writer` has a read-only rootfs yet a writable shared volume. Compare:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'touch /work/logs/volume-write-ok && echo VOLUME_WRITE_OK'

kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'touch /tmp/rootfs-write-test && echo UNEXPECTED_ROOT_WRITE || echo ROOTFS_WRITE_BLOCKED'
```

Normally `/tmp` belongs to the BusyBox image's rootfs with no separate mount in this lab, so writing is blocked. Some runtimes/admissions inject extra mounts; inspect the container's mount list if results differ.

### 17.10. Verify `subPath` in the Applied YAML

```bash
kubectl -n volume-mount-lab get pod shared-files-demo \
  -o yaml
```

Inspect `spec.containers[].volumeMounts` and `spec.volumes`:

- `reader` has `subPath: logs`, `readOnly: true`.
- `writer` has no `subPath`, mounting the volume root at `/work`.
- `prepare-directories` mounts the root at `/workspace`.
- All three share `name: workspace`.

You do not need to run `mount` inside the container to verify the **desired spec**; when dataplane verification is needed, compare mount info/permissions using permitted tools inside the container.

---

## 18. Lifecycle: Container Restart Preserves Data, Pod Recreation Wipes `emptyDir`

### 18.1. What Happens When an App Container Restarts?

Suppose the Pod keeps the **same UID and is not deleted**, yet `writer` crashes and kubelet restarts the process:

```text
Pod shared-files-demo (same Pod UID)
  emptyDir workspace still exists
  old writer container instance exits
  new writer container instance is created
  reader continues mounting workspace/logs
```

`manual.txt` written to `emptyDir` persists. The in-memory `counter` in `writer` resets to 0, yet the volume data stays until overwritten or the Pod's lifetime ends.

**Do not confuse container restart with Pod replacement**: a Deployment can replace the whole Pod on rollout/reschedule, in which case the new `emptyDir` starts empty.

### 18.2. Intentionally Verify Pod Recreation in the Lab

Before deleting, create a distinct marker:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c writer -- sh -c \
  'printf "from-old-pod\n" > /work/logs/old-pod-marker.txt'
```

Read the marker from `reader`:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- \
  cat /observed/old-pod-marker.txt
```

Then, **strictly inside the lab namespace you own**, delete the Pod:

```bash
kubectl -n volume-mount-lab delete pod shared-files-demo

kubectl apply -f shared-files-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/shared-files-demo --timeout=180s
```

Verify:

```bash
kubectl -n volume-mount-lab exec shared-files-demo \
  -c reader -- sh -c \
  'if [ -e /observed/old-pod-marker.txt ]; then echo UNEXPECTED_OLD_DATA; else echo OLD_DATA_GONE; fi'
```

Expect `OLD_DATA_GONE`: the new Pod has a new `emptyDir` volume. A fresh init file and fresh heartbeat still appear because `init` and `writer` ran again.

### 18.3. Why Use a Standalone Pod Instead of a Deployment for the Lab?

A standalone Pod's lifecycle is easy to observe: you explicitly delete it, then re-apply the manifest. With a Deployment, the controller immediately creates a replacement Pod with a new name/UID, making marker comparisons harder to follow.

In production, a Deployment template with `emptyDir` will have Pods replaced during:

- Image/spec rolling updates.
- Node drains/rescheduling.
- Scale-down followed by scale-up.
- Pod evictions.
- Manual Pod deletions.
- Cluster failures forcing Pod replacement.

**Any critical state stored solely in `emptyDir` is lost upon Pod replacement.** Applications must handle cache-miss regeneration and keep primary state in external storage.

### 18.4. What Does This Result Not Prove?

Seeing files persist after a container restart only proves the Pod volume survived at that moment. It **does not** guarantee:

- Data survives node failure.
- Data survives Pod eviction.
- Data survives Deployment rolling updates.
- Data is replicated across Pods.
- Data is persisted to an object store/PVC.

---

## 19. Supplemental Lab: Using `subPathExpr` with Pod Name

`subPathExpr` is helpful when a mount path depends on an environment variable. The example below has no special storage behavior; it simply tests how kubelet expands `$(POD_NAME)`.

### 19.1. File `subpath-expr-demo.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: subpath-expr-demo
  namespace: volume-mount-lab
spec:
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  initContainers:
    - name: prepare
      image: busybox:1.36
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          mkdir -p "/entire/$POD_NAME"
          printf 'seed for %s\n' "$POD_NAME" \
            > "/entire/$POD_NAME/from-init.txt"
      volumeMounts:
        - name: scratch
          mountPath: /entire
  containers:
    - name: app
      image: busybox:1.36
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /data/from-init.txt
          printf 'app=%s\n' "$POD_NAME" > /data/result.txt
          sleep 3600
      volumeMounts:
        - name: scratch
          mountPath: /data
          subPathExpr: $(POD_NAME)
  volumes:
    - name: scratch
      emptyDir: {}
```

### 19.2. Run the Lab

```bash
kubectl apply --dry-run=server -f subpath-expr-demo.yaml

kubectl apply -f subpath-expr-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/subpath-expr-demo \
  --timeout=180s

kubectl -n volume-mount-lab logs subpath-expr-demo -c app

kubectl -n volume-mount-lab exec subpath-expr-demo -c app -- \
  sh -c 'echo "POD_NAME=$POD_NAME"; ls -ln /data; cat /data/result.txt'
```

Expected:

```text
seed for subpath-expr-demo
POD_NAME=subpath-expr-demo
... from-init.txt
... result.txt
app=subpath-expr-demo
```

Lines do not necessarily appear in this exact order in a single command; this is a combined illustration of `logs` and `exec` output.

### 19.3. Why Declare `POD_NAME` in Both Containers?

Environment variables are scoped **per container**, not shared automatically between init and app containers. `init` needs the variable to create the matching directory; `app` needs it so Kubernetes expands `subPathExpr` and the script writes output.

### 19.4. Limitations and Cleanup

- If `POD_NAME` does not expand as expected, `subPath` may not point to the intended directory. Check Downward API fields, syntax, and Pod Events.
- Never use `subPath` **at the same time** as `subPathExpr` on one mount.
- This Pod's `emptyDir` **is not shared** with `shared-files-demo`'s `emptyDir`, even in the same namespace.
- Using `subPathExpr: $(POD_NAME)` on `emptyDir` only demonstrates expansion—**it adds no persistence**.

Delete only the lab Pod:

```bash
kubectl -n volume-mount-lab delete pod subpath-expr-demo \
  --ignore-not-found
```

---

## 20. Supplemental Lab: ConfigMap Updates Do Not Propagate Through File `subPath`

This is a valuable test to prevent production incidents where a ConfigMap or Secret is rotated yet files inside the container stay unchanged.

> Apply only inside namespace `volume-mount-lab`. Never use real Secrets or touch shared configurations. Containers only read the ConfigMap.

### 20.1. File `config-subpath-demo.yaml`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: mount-demo-config
  namespace: volume-mount-lab
data:
  settings.ini: |
    mode=blue
---
apiVersion: v1
kind: Pod
metadata:
  name: config-subpath-demo
  namespace: volume-mount-lab
spec:
  containers:
    - name: full-directory-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
    - name: file-subpath-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: config
          mountPath: /etc/settings.ini
          subPath: settings.ini
          readOnly: true
  volumes:
    - name: config
      configMap:
        name: mount-demo-config
```

Note `mountPath: /etc/settings.ini`: Linux BusyBox images normally have `/etc`. CNI/Pod Security/admission may change image requirements; file mounts need valid parent paths.

### 20.2. Apply and Inspect Both Initial Mounts

```bash
kubectl apply --dry-run=server -f config-subpath-demo.yaml
kubectl apply -f config-subpath-demo.yaml

kubectl -n volume-mount-lab wait \
  --for=condition=Ready pod/config-subpath-demo --timeout=180s

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c full-directory-reader -- cat /config/settings.ini

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c file-subpath-reader -- cat /etc/settings.ini
```

Both should initially read:

```text
mode=blue
```

### 20.3. Intentionally Update the ConfigMap

On Bash/Linux/macOS:

```bash
kubectl -n volume-mount-lab patch configmap mount-demo-config \
  --type=merge \
  -p '{"data":{"settings.ini":"mode=green\n"}}'
```

This modifies only the lab ConfigMap key. Never patch shared production ConfigMaps.

### 20.4. Re-Read Both Views

```bash
kubectl -n volume-mount-lab exec config-subpath-demo \
  -c full-directory-reader -- cat /config/settings.ini

kubectl -n volume-mount-lab exec config-subpath-demo \
  -c file-subpath-reader -- cat /etc/settings.ini
```

Expected once the kubelet has synced the projected volume:

```text
full-directory-reader: mode=green
file-subpath-reader:   mode=blue
```

**Do not expect instant updates.** Kubernetes has sync/cache intervals when propagating ConfigMaps/Secrets. If `full-directory-reader` still shows `mode=blue`, wait through a sync interval and verify the update, kubelet status, volume type, and restrictions such as immutable objects.

The `subPath` file retains the old version as long as the Pod is not recreated. This is why you should **never** use a file `subPath` mount for configs or certificates requiring live hot-updates without an appropriate rollout mechanism.

### 20.5. Clean Up the Config Lab

```bash
kubectl -n volume-mount-lab delete pod config-subpath-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete configmap mount-demo-config \
  --ignore-not-found
```

If a ConfigMap shares labels with another app or is shared, do not delete it. Here the names belong strictly to the lab namespace you own.

---

## 21. Layer-by-Layer Troubleshooting

### 21.1. Classify the Error Before Fixing

There can be four independent error layers:

1. **Kubernetes API/manifest:** missing volume name, invalid `mountPath` schema, missing fields, invalid volume type.
2. **Scheduling/provisioning:** Pod unscheduled, missing PVC/CSI driver, insufficient resources, volume topology.
3. **Kubelet/runtime mount setup:** `FailedMount`, `subPath` type mismatch, missing parent path, setup permissions.
4. **Application filesystem access:** Pod Running yet process receives `Permission denied`, `Read-only file system`, ENOSPC, or reads a different path.

Never apply one blanket action (like restarting all Pods) to every error layer.

### 21.2. Standard Diagnostic Commands

```bash
kubectl config current-context

kubectl -n volume-mount-lab get pods -o wide

kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl -n volume-mount-lab get events \
  --sort-by=.lastTimestamp

kubectl -n volume-mount-lab get pod shared-files-demo -o yaml
```

If the Pod is Running:

```bash
kubectl -n volume-mount-lab exec shared-files-demo -c writer -- \
  sh -c 'id; ls -ldn /work /work/logs; ls -ln /work/logs'

kubectl -n volume-mount-lab exec shared-files-demo -c reader -- \
  sh -c 'id; ls -ldn /observed; ls -ln /observed'

kubectl -n volume-mount-lab logs shared-files-demo \
  -c prepare-directories

kubectl -n volume-mount-lab logs shared-files-demo \
  -c reader --tail=30
```

Substitute the real Pod/container names of your lesson or workload; do not mistake `NotFound` for a mount error on an already-deleted Pod.

### 21.3. Symptom → Remediation Table

| Symptom | Likely cause | Evidence / remediation |
| --- | --- | --- |
| API rejects invalid `volumeMounts.name` | No volume with that name declared | Compare against `spec.volumes[].name` |
| API rejects invalid path | Invalid absolute/relative path or schema | Check `mountPath`, `subPath`, `subPathExpr` |
| Pod `Pending` with no node | Scheduling requests/taints/affinity | Pod `FailedScheduling` Events |
| Init container waiting/failing | Could not create directories, image pull, permissions | `initContainerStatuses`, init logs, Events |
| `FailedMount` on `subPath` | Source file/directory missing or wrong type | Pre-create in init, verify path type |
| `not a directory` | File-vs-directory mount mismatch, parent path | Check image path and volume source |
| File from writer missing in reader | Different volume names, wrong path/`subPath` | Compare `volumeMounts`, `mountPath`s, `ls` |
| Pod B cannot see Pod A's `emptyDir` | `emptyDir` is Pod-scoped | Use storage/API suited to the goal |
| Container `Permission denied` | UID/GID/mode, parent search permission, ACL/SELinux | `id`, `ls -ln`, `stat`, `securityContext` |
| `Read-only file system` | `readOnly: true` or `readOnlyRootFilesystem` | Identify which mount covers the target |
| Reader sees file yet cannot write | Read-only mount by design | Do not remove RO if only reads are needed |
| `fsGroup` set yet still denied | File mode/`umask`, unsupported driver | Check owner/mode, CSI docs |
| File mode `0600` | Tight writer `umask` or app file mode | Use shared GID and valid permission policy |
| ConfigMap changed yet `subPath` file stays stale | Updates do not propagate through `subPath` | Roll out Pod or change mount strategy |
| ConfigMap full mount not updated instantly | Kubelet sync/cache delay, immutable object | Check live ConfigMap, wait for sync |
| `No space left on device` | Disk/`emptyDir` usage, inode pressure | `du`, `df`, node `DiskPressure`, resource limits |
| Pod `Evicted` | `DiskPressure`/`MemoryPressure`/`ephemeral-storage` | Pod Events/status, node conditions |
| tmpfs `emptyDir` causes OOM | Memory-backed volume consumes memory | Memory limit/usage, `sizeLimit` |
| Old files lost after rollout | Pod replacement created new `emptyDir` | Check Pod UID/owner, use PVC if needed |
| Container restarted yet files remain | Pod volume survives container restart | Expected lifecycle |
| Reader sees half-written file | Concurrent write/read, non-atomic update | Handoff protocol, proper temp+rename |
| Mount hides image files | Directory mount over image path | Pick another path or file `subPath` with trade-offs |
| Filesystem differs between Linux/Windows | OS-specific security/path semantics | Check node OS and volume driver |
| Logs expose sensitive data | Reader printed whole file to stdout | Limit data/logging, RBAC, and retention |

### 21.4. Check Step 1 — Matching Volume Source and Mount Name?

```text
volumes:
  - name: workspace

writer.volumeMounts:
  - name: workspace

reader.volumeMounts:
  - name: workspace
```

If two containers mount two differently named `emptyDir` volumes, they **do not** share the same volume, even if both use `mountPath: /data`.

### 21.5. Check Step 2 — Matching View and `subPath`?

```text
Volume root: /logs/a.txt, /cache/b.txt

writer mounts volume root at /work:
  /work/logs/a.txt
  /work/cache/b.txt

reader mounts subPath logs at /observed:
  /observed/a.txt
  /observed/b.txt  ← NO, this is cache/b.txt in volume root
```

Because `/observed` maps specifically to `logs`, reading `cache/b.txt` from `reader` requires **another authorized mount**. Never assume `cache/b.txt` appears under `/observed/b.txt`.

### 21.6. Check Step 3 — Mount Mode or File Permissions?

```mermaid
flowchart TD
    A["Process wants to read/write /path/file"] --> B{"Path matches right mount view?"}
    B -->|No| C["Fix mountPath/subPath or application path"]
    B -->|Yes| D{"Does mount allow that operation?"}
    D -->|No| E["readOnly mount / rootfs / volume type"]
    D -->|Yes| F{"Do UID/GID/mode/ACL/SELinux allow?"}
    F -->|No| G["runAsUser, runAsGroup, fsGroup, umask, directory mode"]
    F -->|Yes| H{"Capacity available and app writes properly?"}
    H -->|No| I["emptyDir sizeLimit, memory, ephemeral-storage, ENOSPC"]
    H -->|Yes| J["Check read/write logic, races, file content"]
```

Do not jump to "just `chmod 777`" when the cause is a read-only mount or a `subPath` pointing into the wrong part of the volume.

### 21.7. Check Step 4 — Did a New Pod Replace the Old Pod?

Check:

```bash
kubectl -n volume-mount-lab get pod shared-files-demo \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}'
```

When a Deployment replaces a Pod, the Pod name gets a new hash/suffix and a different UID. The new `emptyDir` starts empty per lifecycle, even though `volumes[].name` in YAML did not change.

### 21.8. Check Step 5 — Is It a Resource Issue?

```bash
kubectl -n volume-mount-lab describe pod shared-files-demo

kubectl get nodes -o wide
```

Inspect Events, `ephemeral-storage` resource usage, and node conditions if authorized. Do not rely on `df -h` inside one container as your sole measurement to conclude `emptyDir.sizeLimit` is enforced at that exact byte count.

### 21.9. Avoid Risky Actions While Troubleshooting

**Never** arbitrarily:

- Run `chmod -R 777` on production data.
- Run a `privileged`/UID 0 init container just to change permissions without review.
- Edit `/var/lib/kubelet/...` directly on a node.
- Use `hostPath` to bypass volume configuration.
- Delete stateful Pods without backups/replication.
- Copy Secrets/credentials from volumes into logs/tickets.
- Alter PVC reclaim policies or StorageClasses because of an `emptyDir` error.
- Delete a shared namespace to "reset mounts."

---

## 22. Design Patterns: When to Mount the Root vs. `subPath`?

### 22.1. Pattern A — Producer/Consumer in the Same Pod

```text
Producer mount: /workspace (RW)
Consumer mount: /readable (RO, subPath=output)
Init mount:     /bootstrap (RW, full volume)
```

Best when:

- Data is small, temporary, and Pod-scoped.
- Apps explicitly support file handoff.
- Consumer needs only a subset of the volume.
- No durability across Pod replacement is required.

Risks:

- Half-written files if producer lacks a handoff protocol.
- Writer can overwrite/delete data the reader is reading.
- `subPath` provides no security isolation against the writer.
- Data is lost on Pod deletion.

### 22.2. Pattern B — Rebuildable Temporary Cache

```yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 512Mi
```

Container mount:

```yaml
volumeMounts:
  - name: cache
    mountPath: /var/app/cache
```

App design requirements:

- Recover from cache misses via the primary source.
- Appropriate disk/memory budget.
- Cleanup/TTL.
- Metrics for cache hits, disk usage, and evictions.
- Never store unique source-of-truth data in the cache.
- Never let startup fail if the cache is empty after rollout.

### 22.3. Pattern C — Separate Scratch Subdirectories per Container in One Pod

One `emptyDir` can host multiple `subPath`s:

```text
workspace/
  compiler/
  extractor/
  analyzer/
```

Each container mounts its own `subPath` to avoid seeing the entire volume. However, if you truly need isolated quotas, permissions, or security policies, consider **separate volumes** rather than multiple `subPath`s on one volume.

An `emptyDir.sizeLimit` on the root volume does not enforce per-`subPath` quotas. One container can consume almost all capacity and trigger `ENOSPC` for another container.

### 22.4. Pattern D — Single Config File Overlay, Accepting Rollouts

An app has `/etc/app/defaults.yaml` in the image and needs one config file replaced by a ConfigMap:

```yaml
volumeMounts:
  - name: config
    mountPath: /etc/app/application.yaml
    subPath: application.yaml
    readOnly: true
```

Suitable **when**:

- `application.yaml` exists in the ConfigMap.
- Parent `/etc/app` fits the mount type.
- The team accepts Pod recreation/rollout whenever config changes.
- Transparent dynamic hot-updates are not required.

If hot reload is required, mounting a dedicated `/config` directory and pointing the app's search path there is much easier to operate.

### 22.5. Pattern E — Read-Only App Rootfs with Bounded Workspace

```yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /work
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 100Mi
```

This pattern narrows where the app can write, yet:

- Does not make the Pod immutable or bulletproof.
- Paths such as `/tmp` or `/run` may need their own mounts.
- `emptyDir` can still fill up.
- Credentials and input validation must still be protected.

### 22.6. Pattern F — Shared App Logs: stdout Is Usually First Choice

Kubernetes logging encourages writing application logs to **stdout/stderr** so the runtime/kubelet/collector gathers them under standard operational architecture.

Use `emptyDir` as an intermediate log buffer between an app and a sidecar only for concrete reasons such as binary formats or custom file processing.

Do not add a file-reading sidecar just to replace standard stdout logging without evaluating complexity, resource overhead, and disk pressure risks.

### 22.7. Pattern G — Data That Must Survive Pod Replacement

When data **must be kept**, choose a PVC/PV, object store, or managed database—never simply raise `emptyDir.sizeLimit`.

Design:

- `accessModes` and CSI/StorageClass.
- Topology and node scheduling.
- Backups/recovery.
- Consistency/locking.
- StatefulSet `volumeClaimTemplates` where appropriate.
- Security controls on persistent data.

`subPath` can be used on PVCs with specific caveats, yet **it does not replace storage backend or access-mode guarantees**.

---

## 23. Operational Scenarios and Correct Decisions

### 23.1. Scenario A — Writer Writes File, Yet Reader Reports Missing File

Writer manifest:

```yaml
volumeMounts:
  - name: shared
    mountPath: /out
```

Reader manifest:

```yaml
volumeMounts:
  - name: shared
    mountPath: /input
    subPath: results
```

Writer writes:

```text
/out/file.txt
```

Reader looks for:

```text
/input/file.txt
```

**Cause:** Reader mounted `volume root/results`; writer wrote `volume root/file.txt`. The two paths do not point to the same file.

**Fix:** Have writer write `/out/results/file.txt`, or have reader mount the full volume if appropriate. Verify the actual layout and create directory `results` before mounting.

### 23.2. Scenario B — Reader with Different UID Hits `Permission denied`

Writer UID 10001 creates a `0600` file; reader UID 10002 has `fsGroup: 2000` and mounts RO. Reader cannot read it.

**Cause:** File mode grants access only to owner; group lacks read permission. `fsGroup` does not automatically turn a `0600` file into `0660` as the app creates it.

**Fix:** Set `umask 0002` if policy allows, create files with group-readable mode, use a `setgid` directory, or adjust app output permissions. Do not remove reader's RO flag if it only needs to read.

### 23.3. Scenario C — `readOnlyRootFilesystem: true`, App Fails Writing `/tmp`

Pod uses:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

App writes `/tmp/upload.tmp`, yet no volume is mounted at `/tmp`.

**Cause:** `/tmp` still lies inside the read-only rootfs.

**Fix:** If the app truly needs scratch, mount a dedicated `emptyDir` at `/tmp` or configure the app's temp directory to `/work`. Do not re-enable a fully writable rootfs without reviewing the design.

### 23.4. Scenario D — ConfigMap Rotated, Yet App Keeps Seeing Old File

App mounts ConfigMap:

```yaml
subPath: app.yaml
mountPath: /etc/app/app.yaml
```

The team updates the ConfigMap, yet reading the file inside the container still returns old contents.

**Likely cause:** ConfigMap/Secret `subPath` mounts do not receive updates under projected volume mechanics.

**Fix:** Perform a controlled Pod rollout/recreation or redesign with a full directory mount + app reload. With cert-manager/Secret rotation, verify the process actually reloads certificates; updating the Secret object alone is insufficient.

### 23.5. Scenario E — `emptyDir` Loses All Files After Deployment Rollout

Deployment uses scratch `emptyDir` holding temporary output; a rolling update creates new Pods.

**Cause:** Data is tied to the old Pod, not the Deployment name.

**Fix:** If it is a cache, allow regeneration; if data must be kept, switch to an appropriate persistence mechanism before rolling out. Never infer from identical `volumeMounts.name` that the new Pod inherits the old volume.

### 23.6. Scenario F — Memory-Backed `emptyDir` Causes `OOMKilled`

App has a 128Mi memory limit yet uses a memory-backed `emptyDir` with `sizeLimit: 256Mi`; the process writes many files while also consuming memory.

**Cause:** tmpfs uses memory and pushes the container past its memory budget.

**Fix:** Shrink buffers, adjust memory requests/limits to match capacity, set realistic `sizeLimit`, and monitor OOMs; where appropriate, switch to disk-backed `emptyDir` with proper policies.

### 23.7. Scenario G — One `subPath` Fills Up Space for Another `subPath`

Shared volume `emptyDir.sizeLimit: 1Gi`:

```text
/logs: writes 900Mi
/cache: tries to write 300Mi more
```

**Issue:** Both consume the same volume capacity. `subPath` does not grant independent quotas.

**Fix:** Use separate volumes if resource isolation or individual `sizeLimit`s are needed, or enforce quotas at an appropriate storage layer; add cleanup and metrics.

### 23.8. Scenario H — Sidecar Reads Unstable File Values

Writer overwrites a file every second using `>`, while reader reads concurrently.

**Cause:** Race condition between truncate/write and read.

**Fix:** Write a temporary file in the same filesystem and atomically rename per backend semantics, or use IPC/queues/transactions. Never treat a shared volume as an exactly-once messaging bus.

### 23.9. Scenario I — Another Pod on the Same Node Cannot See `emptyDir`

Two Pods run on `worker-a`, both declaring `name: shared`, `mountPath: /work`. One Pod cannot read the other's data.

**Cause:** `emptyDir` is **Pod-specific**. Matching node, name, and path does not create a single underlying volume.

**Fix:** Use a Service or appropriate persistent/shared storage. **Never use `hostPath`** as an unapproved sharing shortcut.

### 23.10. Scenario J — Mounting Over `/etc` Breaks DNS for the App

An empty volume mounted over `/etc` obscures `/etc/resolv.conf` and system files.

**Cause:** The mount shadows image contents/paths at the destination.

**Fix:** Mount at a dedicated path like `/config`, or use a file `subPath` while accounting for update semantics; avoid mounting over whole system directories.

---

## 24. Practical and Analytical Exercises

### Exercise 1 — Two Containers, Same Volume, Different Paths

Configuration snippet:

```text
container A: volume workspace, mountPath=/producer
container B: volume workspace, mountPath=/consumer
```

A writes `/producer/result.json`.

**Question:** Where does B read it?

**Guided answer:** `/consumer/result.json`, provided both mount the full volume and permissions allow.

### Exercise 2 — What Does `subPath: logs` Mean?

Volume root:

```text
logs/a.txt
cache/b.txt
```

Reader mounts `subPath: logs` at `/view`.

**Question:** Which file is visible?

**Answer:** `/view/a.txt`, not `/view/logs/a.txt` and not `/view/b.txt`.

### Exercise 3 — Read-Only Mount

Writer RW and reader RO share the same volume.

**Question:** Can the writer still change files seen by the reader?

**Answer:** Yes. RO only blocks writes **through the reader's mount**; it does not lock data against the writer.

### Exercise 4 — Different UID, Same GID

Writer UID 10001/GID 2000 creates file `0660`; reader UID 10002/GID 2000 mounts RW.

**Question:** Can the reader edit the file?

**Answer:** Usually yes on Linux if parent directories allow traversal, filesystem/ACL/policies permit it, and the mount is writable.

### Exercise 5 — Does `fsGroup` Fix `0600`?

Writer creates a `0600` file; reader has a different UID yet matching `fsGroup`.

**Answer:** Not guaranteed. The file mode denies group reads; an appropriate permission policy is required.

### Exercise 6 — `readOnlyRootFilesystem` and `/work`

Container has `readOnlyRootFilesystem: true` while mounting an RW `emptyDir` at `/work`.

**Question:** Can it write `/work/cache.json`?

**Answer:** Yes, because `/work` is a separate RW mount, subject to file/directory permissions and capacity.

### Exercise 7 — Container Restart vs. Pod Deletion

**Question:** Does `emptyDir` data survive both events?

**Answer:** Container restarts in the same Pod usually preserve it; when the Pod is deleted/replaced, the old Pod's `emptyDir` data is not kept for the new Pod.

### Exercise 8 — Deployment Replicas

A Deployment has 4 Pods, each declaring an `emptyDir` named `cache`.

**Question:** Is there a single shared cache volume?

**Answer:** No, each Pod gets its own cache.

### Exercise 9 — `subPathExpr` with Downward API

Pod named `runner-abc`, env `POD_NAME=runner-abc`, `subPathExpr: $(POD_NAME)`.

**Question:** Which path does the kubelet select?

**Answer:** Relative subdirectory `runner-abc` inside the root volume, provided the variable is validly declared and expanded.

### Exercise 10 — `$(date)` in `subPathExpr`

**Question:** Does it execute the `date` command?

**Answer:** No. `subPathExpr` expands Kubernetes environment variables, not shell command substitution.

### Exercise 11 — ConfigMap Updates

One container mounts `/config` as a full directory; another uses a `subPath` file `/etc/config.yaml`.

**Question:** After the ConfigMap changes, who sees the new content?

**Answer:** The full directory mount updates eventually; the `subPath` file mount does not automatically receive updates in the running container.

### Exercise 12 — TLS Secret via `subPath`

An app mounts `tls.crt` and `tls.key` via `subPath`; cert-manager updates the Secret.

**Question:** Can you rely on certificate files inside the app updating immediately?

**Answer:** No. `subPath` mounts do not receive projected updates; Pod recreation/rollout or another hot-reload model is required.

### Exercise 13 — Volume `sizeLimit` and Quotas

Two `subPath` mounts share one `emptyDir.sizeLimit: 100Mi`.

**Question:** Does each `subPath` get 100Mi?

**Answer:** No. Both consume space from the same single volume.

### Exercise 14 — Memory-Backed `emptyDir`

A Pod has a 128Mi tmpfs `emptyDir` and a 64Mi memory limit.

**Question:** Can it definitely write 100Mi without memory issues?

**Answer:** Not guaranteed; memory-backed data counts toward memory usage per process/container accounting.

### Exercise 15 — Mount Shadowing Image Files

Image has `/etc/app/default.yaml`; container mounts a full ConfigMap directory at `/etc/app`.

**Question:** Is `default.yaml` still visible?

**Answer:** Original content can be obscured by the mount. Use a different path or file-specific mount, along with its update trade-offs.

### Exercise 16 — `Permission denied` When Reader Reads

**Question:** Which three pieces of information should you gather first?

**Answer:** Process `id`; owner/group/mode of the file and directories; mount flags plus Pod/container `securityContext`.

### Exercise 17 — `No space left on device`

Writer uses disk `emptyDir`, and kubelet reports `DiskPressure`.

**Question:** Should you raise the memory limit or inspect which resource?

**Answer:** Inspect local `ephemeral-storage`/disk usage/`emptyDir.sizeLimit` and node capacity rather than arbitrarily raising memory limits.

### Exercise 18 — Critical Data

An app saves user files into `emptyDir` and then performs a rolling update.

**Question:** What is the consequence and alternative design?

**Answer:** Files can be lost when Pods are replaced; use a PVC/PV, object storage, or an appropriate durable storage system.

### Exercise 19 — Non-Existent Mount Parent Path

A container wants a file `subPath` at `/opt/application/config.yaml`, yet the image lacks the parent directory and the runtime reports a mount error.

**Question:** What should you do?

**Answer:** Fix the image/layout so the parent path is valid or mount at an existing path; do not assume the runtime automatically creates every arbitrary directory/file target.

### Exercise 20 — A Container Only Needs Logs

Writer has RW access to the entire workspace; reader only needs to read `logs`.

**Question:** Why is `subPath: logs` paired with `readOnly: true` useful?

**Answer:** It narrows the mount view and blocks writes through the reader's mount, reducing accidents; however, it does not create an absolute security boundary against other access paths.

---

## 25. Self-Assessment Questions and Answers

**1. What does `mountPath` declare?**  
The path inside the **container's** filesystem view where the volume or `subPath` is attached.

**2. Which field does `volumeMounts[].name` match?**  
`spec.volumes[].name` in the same Pod.

**3. Can two containers with different `mountPath` values share files?**  
Yes, if they mount the same volume/matching `subPath` and permissions allow.

**4. Does `emptyDir` belong to the container or the Pod?**  
The Pod. Multiple containers in the Pod can mount it simultaneously.

**5. Do two Pods on the same node automatically share an `emptyDir`?**  
No. Each Pod gets its own `emptyDir`.

**6. Does a container restart necessarily delete `emptyDir`?**  
No; `emptyDir` can survive container restarts inside the same Pod.

**7. When a Pod is deleted, does its `emptyDir` remain for a new Pod?**  
No. The new Pod receives a fresh ephemeral volume.

**8. Is `subPath` an absolute or relative path?**  
A relative path **inside the volume root**.

**9. If `mountPath: /observed` and `subPath: logs`, where is volume file `logs/x` inside the container?**  
`/observed/x`.

**10. Does a `subPath` have its own volume `sizeLimit`?**  
No. It uses the backing volume and capacity of the parent volume.

**11. What is `subPathExpr` used for?**  
Expanding environment variables to select a relative subpath inside a volume.

**12. Can you declare `subPath` and `subPathExpr` simultaneously on one mount?**  
No.

**13. Does `readOnly: true` on container B stop container A from writing to the same volume?**  
No; that is a mount flag specific to B.

**14. Does `readOnlyRootFilesystem: true` forbid writing to all `volumeMount`s?**  
No. Writable volume mounts can still be written to per permissions/capacity.

**15. Can a `0600` file be read by another UID solely via matching `fsGroup`?**  
Not guaranteed. The file's group permission must still allow it.

**16. What does a `setgid` directory help with?**  
Typically helps files/subdirectories created inside inherit the directory's group on Linux, supporting shared-group workflows.

**17. What error can `umask 0077` cause?**  
New files default to `0600`, leaving other-UID containers without read/write access even in the same group.

**18. Is a privileged init container required to `mkdir` inside `emptyDir`?**  
Usually no, if volume permissions/`fsGroup` allow and init runs with a matching UID/group.

**19. Does a ConfigMap mounted via file `subPath` auto-update when the ConfigMap changes?**  
Not under projected volume update semantics; Pod recreation or a different mount strategy is needed.

**20. Does a full ConfigMap directory mount update instantaneously?**  
Not guaranteed immediately; kubelet sync/cache and application reload still apply.

**21. Is `emptyDir` `medium: Memory` counted like disk-backed `ephemeral-storage`?**  
No. It consumes memory and can contribute to OOM/pressure.

**22. Does `sizeLimit` pre-allocate capacity?**  
No.

**23. How do `Permission denied` and `Read-only file system` differ?**  
One can stem from UID/GID/mode/ACLs, the other from a read-only mount/rootfs; fixes differ.

**24. Is `subPath` a security boundary between two tenants in the same Pod?**  
No. It selects a mount view and does not replace formal workload/tenant isolation.

**25. Should `hostPath` replace `emptyDir` to share scratch between two containers?**  
Usually no; it exposes the node filesystem and increases security risk.

**26. Is `mountPropagation` required for a reader to see files written by a writer in the same `emptyDir`?**  
No. File sharing via the same volume needs no mount event propagation.

**27. What happens when mounting a volume onto a directory with existing files in the image?**  
The mount can obscure the image files at the destination without automatic merging.

**28. Does a shared `emptyDir` replace application-level locking?**  
No. Concurrent reads/writes still require protocols, atomic writes, or locks when needed.

**29. Why can a Deployment rollout lose cached data?**  
New Pods get fresh `emptyDir` volumes; ephemeral volumes do not follow Deployment lifecycles.

**30. If data must survive Pod deletion, what should you choose?**  
Persistent storage/PVC, object store, or database per requirements; do not rely on `emptyDir`.

---

## 26. Manifest Review Checklist

### 26.1. Volume Configuration Checks

| Item | Question |
| --- | --- |
| Volume ownership | Are `spec.volumes[].name` and type accurate? |
| Mount selection | Which containers genuinely need the volume mounted? |
| Paths | Is `mountPath` absolute and avoiding shadowing system directories? |
| Subdirectory | Is `subPath` relative and pre-created by an init container? |
| Dynamic subPath | Does `subPathExpr` have the env var in that container without combining `subPath`? |
| Mount mode | Do read-only consumers have `readOnly: true`? |
| Rootfs security | Can `readOnlyRootFilesystem: true` be enabled with separate scratch mounts? |
| UID/GID | Are `runAsUser`, `runAsGroup`, `fsGroup`, and ACL/modes valid? |
| Group writes | Are `umask`, `setgid` directories, and group-write permissions needed? |
| Special filesystems | Do the CSI driver/OS support `fsGroup` and `subPath`? |
| Config/Secret | Is it acceptable that `subPath` will not receive automatic updates? |
| Lifetime | Is it acceptable to lose this data on Pod deletion/eviction? |
| Capacity | Are disk/tmpfs/`ephemeral-storage`/memory budgets appropriate? |
| Security | Not using `subPath` as tenant isolation or `hostPath` as a workaround? |
| Concurrency | Are handoff/locking/atomic updates appropriate for the workload? |
| Observability | Are logs/events/metrics available to verify mounts and capacity? |
| Recovery | Is there a plan for rebuilding caches or using persistence where required? |

### 26.2. Practical Verification Sequence

```text
1. Confirm cluster/context and namespace
2. Read Pod YAML spec.volumes and each container's volumeMounts
3. Verify initContainers succeeded and created paths with expected types/modes
4. Inspect Pod Events if FailedMount/permission errors occur
5. In writer: id, ls -ldn, create a verification file
6. In reader: id, ls -ldn, read file via expected mountPath/subPath
7. Attempt writing through readOnly mount (expect rejection)
8. Compare full-volume view vs. subPath view
9. Observe container restart vs. Pod replacement by UID
10. For ConfigMap/Secret: check update strategy and app reload
11. Inspect capacity/evictions, disk and memory usage
12. Document data lifetime and safe cleanup procedures
```

---

## 27. Safe Lab Namespace Cleanup

### 27.1. Confirm Exact Objects Before Deleting

```bash
kubectl config current-context

kubectl -n volume-mount-lab get pods

kubectl -n volume-mount-lab get configmaps

kubectl -n volume-mount-lab get persistentvolumeclaims
```

Do not rely solely on `kubectl get all` to assume a namespace is empty: that command omits several resource types, and Secrets/PVCs may hold important data.

### 27.2. Delete Individual Lesson Resources

```bash
kubectl -n volume-mount-lab delete pod shared-files-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete pod subpath-expr-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete pod config-subpath-demo \
  --ignore-not-found

kubectl -n volume-mount-lab delete configmap mount-demo-config \
  --ignore-not-found
```

This **deletes only the lab Pods/ConfigMap**. Deleting a Pod with `emptyDir` also wipes that Pod's ephemeral data; never delete other workloads without understanding their data lifecycles.

### 27.3. Delete the Namespace If and Only If It Belongs Exclusively to the Lab

If you created `volume-mount-lab` and confirmed it contains no one else's resources or data to keep:

```bash
kubectl delete namespace volume-mount-lab
```

Never delete a shared or production namespace. Deleting a namespace deletes every namespaced resource inside it, including types hidden from `get pods`.

### 27.4. Why Should You Not Clean Up `emptyDir` by Logging into a Node?

The kubelet manages the lifecycle of Pod-attached volumes. There is no need to SSH onto a node to manually delete kubelet folders when cleaning up a lab. Doing so can corrupt other Pods' volumes, break metadata, and cross permission/security boundaries.

If orphaned volumes or node disk leaks occur, those are platform/kubelet/CSI lifecycle issues handled via dedicated runbooks, not per-lesson manual cleanup.

---

## 28. Summary and References

### 28.1. Summary of Key Relationships

```mermaid
flowchart TB
    P["Pod"] --> V[("Volume workspace: emptyDir")]
    P --> C1["Writer container UID 10001"]
    P --> C2["Reader container UID 10002"]
    P --> IC["Init container: mkdir/chmod"]
    IC -->|"Mount volume root at /workspace"| V
    C1 -->|"RW mount /work"| V
    C2 -->|"RO subPath logs at /observed"| V
    V --> DIR["logs/, cache/"]
    DIR --> LOG["logs/heartbeat.txt"]
    DIR --> CACHE["cache/state.txt"]
    LOG -. "Reader sees /observed/heartbeat.txt" .-> C2
    CACHE -. "Writer sees /work/cache/state.txt" .-> C1
```

| Term | Key point to remember |
| --- | --- |
| `spec.volumes[].name` | Pod-level volume name |
| `volumeMounts[].name` | Reference to the volume mounted by the container |
| `mountPath` | Path inside the container; can differ per container |
| `subPath` | Relative file/directory inside the volume root |
| `subPathExpr` | Relative path after expanding container environment variables |
| `readOnly` | Read-only mount view; does not lock the volume for other containers |
| `readOnlyRootFilesystem` | Container's root filesystem is RO; volume mounts have their own flags |
| `emptyDir` | Pod-scoped temporary storage, shareable across containers in the Pod |
| `fsGroup` | Shared group for volume access where supported by the volume driver |
| UID/GID/`umask`/mode | Govern actual file read/write permissions on Linux filesystems |
| ConfigMap/Secret via `subPath` | Does not receive automatic projected updates when the object changes |
| `emptyDir.medium: Memory` | Tmpfs consuming memory, non-persistent |
| `emptyDir.sizeLimit` | Volume cap; does not pre-allocate storage or grant per-`subPath` quotas |
| Container restart | Same Pod's `emptyDir` typically survives |
| Pod replacement | Fresh `emptyDir`, old data is not inherited |
| Generic/CSI ephemeral volume | Pod-scoped lifecycle with different provisioning semantics from `emptyDir` |
| PVC/PV | Used when durable data backed by storage is required |

### 28.2. Conclusion

**`mountPath` answers "where does the container see the volume?"; `subPath` answers "which part of the volume does the container see?"; `readOnly` and Linux filesystem permissions answer "what can the container do on that view?"** Meanwhile, data source and lifecycle are decided by `spec.volumes`.

With **`emptyDir`**, a writer and reader in the **same Pod** can exchange files across different `mountPath` values. An init container prepares directories first, `subPath` narrows the mount scope, `fsGroup` and group permissions let multiple UIDs read/write together, and `readOnly: true` constrains read-only consumers. Yet **`subPath` creates neither a new storage volume nor an absolute security boundary**, and `emptyDir` **is not persistent across Pod deletion/replacement**.

When using ConfigMaps/Secrets—especially for configuration or TLS credentials requiring rotation—remember that **files mounted via `subPath` do not automatically receive updates**. In production, combine proper storage lifecycle design, access permissions, resource budgets, atomic file handoffs, and end-to-end verification via `kubectl describe`, `logs`, `exec`, Pod UID, mount modes, and event evidence.

### References

- [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — Volume types, `emptyDir`, `mountPath`, `subPath`, `subPathExpr`, ConfigMap/Secret updates.
- [Configure a Pod to Use a Volume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/) — Pod volume mounts and hands-on examples.
- [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) — ConfigMap volume mounts and `subPath` update behavior.
- [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — Secret mounts and credential handling.
- [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `runAsGroup`, `fsGroup`, file ownership, and policies.
- [Kubernetes Ephemeral Volumes](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes/) — `emptyDir`, generic ephemeral, CSI ephemeral, and lifecycles.
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — Requests/limits and kubelet accounting.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Container restarts and Pod replacement.
- [Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/) — Preparing workspaces before main containers start.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/non-root and `hostPath` controls.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Cases requiring durable storage.
- [Kubernetes API Reference: Pod](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/) — `volumes`, `volumeMounts`, and `securityContext` fields.
