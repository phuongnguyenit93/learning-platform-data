# Mount Namespaces and the Limits of a Private Filesystem

When opening a terminal inside a Linux container, we usually see a directory tree starting at `/`, containing `/etc`, `/usr`, `/var`, and `/tmp`, as if it were an independent Linux machine. That feeling of a "private filesystem" comes primarily from the **mount namespace**, the way the container runtime sets up the **root filesystem** along with mounts, and other isolation mechanisms. However, **seeing a separate directory tree does not mean data, the Linux kernel, or access permissions are completely isolated**.

Within the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson in the **Process Isolation** chapter explains the mount namespace mechanism, its relationship to images/layers, bind mounts, and volumes, as well as security boundaries when operating workloads. This knowledge underpins protecting images from build time, setting Pod/Kubernetes policies, managing secrets, restricting Linux privileges, runtime monitoring, and scoping blast radius during incidents.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how a mount namespace isolates **the view of the mount table/tree**; distinguish it from filesystems, inodes, mount points, and underlying data.
2. Describe the roles of rootfs, OverlayFS, bind mounts, `pivot_root`, and `chroot` when running containers.
3. Distinguish **mount propagation** modes (`private`, `shared`, `slave`, `unbindable`) and evaluate how mount events propagate between host and container.
4. Identify the limits of a "private" filesystem: shared volumes, write access to host data, open file descriptors, `/proc`, `/sys`, devices, runtime sockets, and kernel privileges.
5. Inspect process mount metadata, review Pod/Kubernetes configurations without printing secret values, and select attack-surface reduction measures suited to application needs.

## 1. Foundational Concepts: What Is "Private" in a "Private Filesystem"?

### 1.1. Filesystem, Mount, and Namespace Are Three Different Concepts

A **filesystem** (such as ext4, XFS, tmpfs, or OverlayFS) defines how files, directories, and metadata are organized on a device or data source. Linux accesses them through the **Virtual Filesystem Switch (VFS)**: processes operate on paths, inodes, file permissions, and file descriptors, and the kernel connects those operations to the corresponding filesystem.

A **mount** attaches a filesystem or an existing subtree at a path within a namespace, called a **mount point**. For example, mounting a volume at `/data` makes the volume's contents appear at `/data` for processes that can see that mount. Mounting does not copy data.

A **mount namespace** is a Linux namespace that holds the **view of mounts** for a group of processes. One process sees a particular set of mounts and corresponding paths; a process in another namespace can see a different set of mounts. Namespaces can share certain mounts or be configured not to propagate mount/unmount events.

| Aspect considered | Directly controlled by mount namespace? | What still requires other mechanisms |
| --- | --- | --- |
| Which mounts appear at which paths | **Yes**, within the namespace scope and propagation rules | Authorization over who can create/modify mounts |
| File contents of a shared filesystem | **Does not automatically copy or isolate data** | VFS permissions, read-only mounts, MAC, storage encryption, volume separation |
| Process UID/GID and privileges | **No** | User namespace, credentials, Linux capabilities, DAC/LSM |
| PID lists and process information | **No** | PID namespace and how procfs is mounted |
| Network and connection ports | **No** | Network namespace, firewalls/NetworkPolicy |
| Ability to invoke syscalls | **No** | Seccomp, LSM, API/kernel design |
| CPU/memory resources | **No** | Cgroups, workload limits |
| Ability to read everything on the host | **Not by default**, though it can be opened via mounts/other permissions | Mount controls, hostPath, privileges, and host boundaries |

This is a **boundary over mount visibility**, not an independent copy of the entire filesystem.

### 1.2. Example: Two Paths, One Underlying Dataset

Suppose the host has a directory `/srv/shared-reports`. A container has that directory bind-mounted at `/reports` with write permission. To the container, it is the path `/reports`; to the host, it remains `/srv/shared-reports`. Both paths can point to **the exact same underlying data**. If the container creates `/reports/new.txt` and permissions allow, the corresponding file appears under the source directory on the host.

Conversely, two processes in different mount namespaces can both read a shared source filesystem without seeing each other's private mount points. Therefore, distinguish:

- **Path/mount topology isolation:** what a process sees at a given location.
- **Content isolation:** whether processes access the same underlying data.
- **Permission isolation:** whether a process is actually permitted to read/write that content.

### 1.3. Diagram of Two Mount Views

~~~mermaid
flowchart TB
    STORE[("Host storage: /srv/shared-reports")]
    HOST["Host mount namespace"]
    CONT["Container mount namespace"]
    HOST --> H1["/srv/shared-reports"]
    CONT --> C1["/reports (bind mount)"]
    H1 --> STORE
    C1 --> STORE
    CONT --> ROOT["/ (container rootfs)"]
    ROOT --> LOWER["Image lower layers + writable upper layer"]
~~~

The diagram emphasizes that **two different mount trees can still access a single storage location**. Security controls must examine the **mount destination**, **permissions on the source**, **read-only/read-write mode**, and the **effective privileges of the process**.

## 2. How Are Mount Namespaces Created and Inherited?

On Linux, the mount namespace is one of the namespace types a process can join. When a runtime creates a container, it sets up the required namespaces, mounts the rootfs/volumes, and starts the application process in the prepared space.

- **`clone()` / `clone3()`:** creates a process or thread; the `CLONE_NEWNS` flag requests a new mount namespace when permissions permit.
- **`unshare(CLONE_NEWNS)`:** detaches the calling process's mount namespace from the shared one when privilege and threading requirements are met.
- **`setns()`:** allows a process to join an existing namespace if permission conditions are met; typically requires appropriate privileges in the relevant user namespace.
- **`/proc/<pid>/ns/mnt`:** symbolic link representing the mount namespace identifier of the process. Two processes with the same namespace identifier share the *mount namespace* at the time of observation.
- **`/proc/<pid>/mountinfo`:** describes the mounts visible to the process, including mount ID, parent, mount point, options, source information, and propagation fields if present.

For example, processes A and B can have different mount namespaces while both see `/usr`. That does not prove `/usr` contains two independent copies: they may point to the same image layers, the same source mount, or two different sources.

### 2.1. A New Namespace Does Not Start "Empty"

When a new mount namespace is created normally, the kernel provides a copy of the existing mount structure to the new namespace. The runtime then pivots the root, adds container-specific mounts, and applies propagation rules. **Copying the mount structure does not copy individual file contents**.

If mounts are configured as **shared**, certain mount/unmount events can continue propagating across linked namespaces. Hence, merely creating a new mount namespace without considering propagation is insufficient to know which changes are actually isolated.

### 2.2. Inspecting Namespace IDs and `mountinfo`

Inside a container or an authorized Linux lab VM, these read-only commands help with observation:

~~~bash
# Print the mount namespace identifier of the current shell process.
readlink /proc/self/ns/mnt

# View mounts from the current process's perspective.
head -n 20 /proc/self/mountinfo

# If available, display a readable mount tree.
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION

# View the namespace inode/identifier of an accessible PID.
readlink /proc/1234/ns/mnt
~~~

**How to interpret:** a string like `mnt:[402653xxxx]` identifies the mount namespace, **not how secure it is**. Two processes in different namespaces can still bind-mount the same host path; two processes in the same namespace can also have different permissions by UID/GID/capabilities.

`mountinfo` provides metadata that may reveal volume names, internal paths, or node structure. Read and store information only within authorized scope; do not paste raw sensitive paths into publicly shared documents. The `findmnt` command is not present in every minimal image.

### 2.3. Who Can Modify Mounts?

Mounting/unmounting typically requires kernel privileges, notably `CAP_SYS_ADMIN` in the appropriate user namespace. This is a broad privilege; production containers normally should **not** receive it just to run an application.

A user namespace can allow a process with administrative privileges *inside* that namespace to perform certain mount operations on kernel-supported filesystem types and namespace relationships. This **does not mean it can arbitrarily mount or write to any path on the host**; kernel policies, LSMs, seccomp, user namespace permissions, and runtime configuration still apply.

In Kubernetes, anyone who can create/edit a Pod can instruct the runtime to set up mounts via the Pod spec **without running `mount` commands from inside the container**. Therefore, permission to modify Pods/Deployments/volumes is also a critical part of the threat model: a Pod without `CAP_SYS_ADMIN` can still receive access to sensitive data if allowed to configure dangerous volumes.

## 3. Root Filesystem: Image, Writable Layer, and Volumes

The container runtime prepares a **root filesystem (rootfs)** for the process. It is typically constructed from read-only image layers plus a writable layer for the container's lifecycle, or an equivalent filesystem/storage driver mechanism depending on the runtime.

### 3.1. Image Layers and OverlayFS

In the common OverlayFS model:

- **Lower layer:** base filesystem layers (typically from the image), used read-only while the container runs.
- **Upper layer:** stores filesystem changes made by the container during execution, if the rootfs is writable.
- **Merged view:** the directory tree seen by processes in the container, combining lower and upper.
- **Whiteout/copy-up:** OverlayFS mechanisms representing deletions/overwrites of content from lower layers in the merged view; changes in upper do not erase the original image layer underneath.

~~~mermaid
flowchart TB
    APP["Process sees /etc /usr /app /tmp"]
    MERGED["Merged root filesystem"]
    APP --> MERGED
    MERGED --> UP["Writable upper layer"]
    MERGED --> LO["Read-only image layers"]
    VOL["Volume /data"] --> SRC["Separate source: PVC, tmpfs, or host path"]
    APP --> VOL
~~~

**Example:** an image contains `/app/config.json`. If the rootfs is writable and a process edits the file, the runtime may create a modified copy in the upper layer; the original image layer remains intact. If a secret file was added to an image during build and deleted in a later layer, **the contents of the earlier layer can still remain inside the artifact**. This is an image/build security risk, not solved by mount namespaces.

### 3.2. A "Private" Root Filesystem May Not Be Persistent

Changes in a container's writable layer are typically tied to that container's lifecycle; when a Pod/container is replaced, that layer must not be treated as persistent storage. Applications requiring persistent data must use storage designed for that purpose, such as a PersistentVolume.

Do not equate **ephemeral** with **confidential**: temporary files, caches, or recoverable data still require controls because they may hold tokens, PII, or incident artifacts. Deleting a container does not mean all copies of data are immediately wiped: image layers, CI caches, volumes, snapshots, logs, and backups have separate lifecycles.

### 3.3. Volume Mounts Can Obscure Existing Content

If a volume is mounted onto `/app/config`, existing content at that path in the rootfs can be **obscured from the process's view** while the mount is active. This does not delete the files in the underlying filesystem layer; unmounting or inspecting from elsewhere can reveal them again.

Security implications:

1. A misconfigured mount can replace configuration files or binaries that the application assumes come from the image.
2. A read-write mount at a sensitive location can permit modifying data that the image normally would not modify.
3. A file no longer appearing at a path after a mount **does not prove the data was deleted**.
4. A directory from the host may contain symlinks, files, or permissions differing from image assumptions; the actual source must be inspected.

### 3.4. What Does `readOnlyRootFilesystem` Restrict?

In Kubernetes, `securityContext.readOnlyRootFilesystem: true` requests that the container's root filesystem be read-only. It is a useful control to restrict processes from modifying rootfs paths.

**It does not automatically make all mounts read-only.** Separately mounted volumes—such as `emptyDir`, PVCs, or writable bind mounts—remain writable if configuration and permissions permit. Nor does it block network operations, database writes, API calls, or writes to directories separately configured by the runtime.

An application may need a writable directory to run (for example `/tmp`). A safer pattern is keeping the rootfs read-only and providing **the minimal writable mounts required**, while bounding capacity, setting permissions, and monitoring sensitive data on those mounts.

## 4. Bind Mounts and Volumes: Direct Links to External Data

A **bind mount** attaches an existing directory tree or file at another location within a mount namespace. For example, a container is given `/data` pointing to a host directory. This enables sharing data and configuration, while simultaneously creating a path outside the container rootfs.

### 4.1. Bind Mounts Do Not Create Isolated Copies

| Configuration | What the process sees | Important limitations |
| --- | --- | --- |
| **Read-write** bind mount | Same source data, writable per permissions | Changes can affect the host or other Pods sharing the source |
| **Read-only** bind mount | Existing source, writes blocked via this mount | Does not encrypt or stop reading sensitive data; must check submounts and alternate paths |
| Shared PVC/volume | Data from storage backend per granted access mode | Not isolated between Pods merely because they have different mount namespaces |
| `emptyDir` | Directory tied to Pod lifecycle, shareable within the Pod | Can be read/written by multiple containers in the same Pod; not persistent storage |
| `tmpfs` | Data held via kernel memory-backed mechanism | Can be exposed via access/memory dumps and is bounded by resource limits |
| Secret/ConfigMap volume | Files provided by kubelet/projected volume | Secret read permissions must be protected; ConfigMap is not a secret store |

**Read-only is a property of the access path through that mount, not a guarantee that the underlying source asset cannot be modified elsewhere.** Another process with write access through a different mount can still modify the data. In addition, distinguish a read-only mount from a filesystem/source mounted read-only.

### 4.2. `hostPath` in Kubernetes

A `hostPath` volume provides a Pod with a path on the **node where the Pod is scheduled**. It is useful for certain system workloads (e.g., node agents that genuinely need host files), but it expands the attack surface because:

- A Pod can access host content outside its image layers.
- Impact scope depends on the **path**, **mount type**, **`readOnly`**, **UID/GID**, **capabilities**, and **host protections**.
- Mounting a container management socket or credential directory can yield far greater control than reading ordinary files.
- A Pod rescheduled to another node may see different data or a missing path; this is also an operational risk.

**Do not assume every `hostPath` enables host compromise.** You must verify where the mount points and actual permissions. However, avoid `hostPath` for normal applications when other volume mechanisms meet the need; constrain exceptions using Admission policies and designated approvers.

### 4.3. Shared Volumes Between Containers in a Pod

Containers in the same Kubernetes Pod typically have **separate mount namespaces** created by the runtime, yet can be configured to mount **the same volume** at different paths. Therefore, do not assume "same Pod" means "automatically shares all mounts" or "different containers" means "no shared data."

For example, an init container writes a file to an `emptyDir`, and the main container reads it. Sharing works because **the volume is mounted into both containers**, without requiring them to share the same mount namespace.

### 4.4. Special Paths Requiring Review

| Path / category | Why it warrants attention |
| --- | --- |
| `/var/run/docker.sock` or CRI endpoint | A socket can permit daemon/runtime operations depending on permissions and API; do not treat it like an ordinary data file |
| `/proc` | Virtual files reflecting kernel/process info; scope depends on PID namespace, procfs mount setup, and permissions |
| `/sys`, `/sys/fs/cgroup` | Kernel, device, and cgroup interfaces; write access can be dangerous if permissions/mounts allow |
| `/dev`, device mounts | Can interact directly with devices or kernel interfaces, depending on device and permissions |
| `/etc` or `/var/lib` from host | May contain node configuration, keys, or operational state |
| `/run/secrets`, Secret mount paths | Contain credentials whose readable processes must be restricted |

**Do not mount an entire system directory just to retrieve one file.** Prefer mounting the exact required file/volume, setting appropriate permissions, and restricting where the Pod can run.

## 5. Mount Propagation: Which Changes Cross the Boundary?

Creating a new mount namespace does not necessarily isolate all mount operations. Linux defines **mount propagation** types that govern whether mount/unmount events on related mounts propagate to the other side.

### 5.1. Four Propagation Types in Linux

| Type | Meaning | Security relevance |
| --- | --- | --- |
| **`private`** | Neither receives nor propagates mount events from/to related groups | Usually appropriate when limiting cross-boundary effects |
| **`shared`** | Mount belongs to a peer group; mount/unmount events can propagate to related peers | Useful when systems need mount propagation, but can alter mount trees elsewhere |
| **`slave`** | Receives events from its master, does not propagate back up to the master | Used when a container needs to see new mounts from the host without propagating upward |
| **`unbindable`** | Like private for propagation, and cannot itself be bind-mounted directly | Reduces creating bind mounts from that mount; does not replace data permissions |

**Recursive** operations like `rprivate`, `rshared`, or `rslave` apply to a mount tree and eligible submounts. Changing propagation only at the root mount while missing submounts can produce unexpected results. Actual behavior must be checked on **live mounts**, because mounts may belong to different master/peer groups.

### 5.2. Visual Example

~~~mermaid
flowchart LR
    HOST["Host /plugins"]
    A["Container A: rprivate"]
    B["Container B: rslave"]
    C["Container C: rshared"]
    HOST -->|"does not propagate"| A
    HOST -->|"can propagate one-way"| B
    HOST <-->|"can propagate two-way"| C
~~~

The diagram illustrates propagation relationships **when source and destination mounts have already been configured with the corresponding relationship**. Assigning a mode name alone without checking peer/master groups, the source mount, and submounts is not enough to conclude whether propagation actually occurs.

### 5.3. Mount Propagation in Kubernetes

In `volumeMount.mountPropagation`, Kubernetes offers these common values:

| Kubernetes | Approximate Linux interpretation | Behavior |
| --- | --- | --- |
| `None` (default) | Typically corresponds to `private`/`rprivate` for the volume mount | Does not intentionally propagate new submounts between host and container |
| `HostToContainer` | `rslave` | Container can see mounts appearing on the related host side, without propagating back to master |
| `Bidirectional` | `rshared` | Mount events can propagate in both directions; broad capability, must be tightly restricted |

`Bidirectional` is generally reserved for infrastructure workloads that genuinely manage mounts, such as certain storage components; Kubernetes requires appropriately privileged containers and should only be used in trusted environments. **It can affect host mounts** when configured with the proper relationship. Removing or altering mounts from a privileged Pod can impact outside the Pod.

Foundational note: setting propagation may depend on the runtime, host source mount, supported features, and node configuration. Do not infer security guarantees solely from a YAML field; **inspect `mountinfo` and execution conditions** in an authorized environment.

### 5.4. Propagation Differs from Read/Write Permissions

**Mount propagation** controls propagation of *mount events*, whereas **`readOnly`** controls write operations through a mount. A mount can be `rprivate` yet still read-write to host data; or `rshared` yet read-only along certain access paths. Protecting data requires evaluating **both axes** and process privileges.

Example of an accurate statement:

> "The Pod is configured with `HostToContainer` to see host submounts appearing after the Pod starts; the mount also allows writing to data the process has permissions on. Therefore, we still must check the source path, write permissions, admission policies, and owner."

Incorrect statement: "Choosing `None` means the container cannot touch host data." `None` refers only to propagation; it does not remove a provisioned bind mount or `hostPath`.

## 6. `chroot`, `pivot_root`, and the Limits of Visible Paths

To launch a container, the runtime needs the process to view a target directory as root `/`. Two Linux mechanisms frequently mentioned are `chroot` and `pivot_root`. Distinguish **changing the root path** from **creating a new mount namespace**.

### 6.1. `chroot` Changes the Root Used for Path Resolution

`chroot()` changes the root directory used when resolving certain paths for a process; it **does not create a mount namespace**, does not drop privileges, does not isolate the network, and does not create a PID namespace. Linux did not design standalone `chroot` as a strong security boundary for privileged processes.

Factors worth evaluating:

- **Working directory:** changing root does not always clean up all working directory states. A misconfiguration can retain a reference to areas outside the new root.
- **Open file descriptors:** a process may retain access to files/directories opened before the root or mount view changed; changing root does not revoke all descriptors.
- **Process privileges:** with sufficient privileges, a process can interact with the kernel and mounts via other mechanisms; `chroot` does not replace capability drops, LSMs, or seccomp.
- **Other entry points:** sockets, APIs, volumes, or provisioned mounts can reach resources outside the area an administrator assumes the application sees.

Do not rely on `chroot` alone to isolate adversarial workloads. Modern runtimes combine multiple namespaces, rootfs, mount setup, user/capability controls, cgroups, and additional policy layers.

### 6.2. `pivot_root` Changes the Root Mount Location

`pivot_root()` manipulates the mount structure to switch the active root filesystem to a new root and place the old root at a designated location beneath the new root, under kernel-defined conditions. Runtimes can perform follow-up steps to detach the old root from the process's view.

**Key takeaway:** `pivot_root` does not automatically create a security boundary around data bind-mounted into the new root, nor does it alter permissions on resources the process already holds open. Special mounts and file descriptors must still be intentionally configured and restricted.

### 6.3. Why You Cannot Assess Security by Path Names Alone

Suppose a container shell cannot see `/var/lib/kubelet` in its normal rootfs tree. That is **not enough** to conclude there is no way to read host data:

1. The Pod may have a sensitive host subtree mounted at a different path.
2. The container may have been granted a socket or API that operates on the node.
3. A process may hold an open file descriptor pointing to an already-opened resource.
4. The container may hold overly broad privileges to perform mount or kernel operations if runtime/policy permits.
5. An application vulnerability or another highly privileged service may create an indirect path to the data.

**Technical conclusion:** you must inventory **actual mount sources, process privileges, file descriptors, and IPC/API channels**, rather than looking only at path names or the presence of a separate `/`.

## 7. Key Security Limits of a Private Filesystem

### 7.1. Shared Kernel and Virtual Filesystems

A mount namespace does not give a container its own kernel. Mounts such as `procfs`, `sysfs`, `cgroupfs`, and `devtmpfs` or sets of device nodes expose interfaces to the kernel and system state. What data is visible and what operations are permitted depend on **PID namespace, mount setup, user namespace, capabilities, LSMs, seccomp, and runtime configuration**.

For instance, `/proc` displays process information according to PID namespace relationships and how a procfs instance is mounted. A Pod running with `hostPID: true` (if permitted) changes the scope of processes the container can observe. That is an effect of the **PID namespace**, yet it must be examined alongside how `/proc` is mounted.

Similarly, `/sys` or device nodes can be sensitive interfaces. Mounting them read-only helps restrict certain write operations, but does not prevent all syscalls or access to the same resource via another interface.

### 7.2. Filesystem Permissions Remain Decisive

The VFS enforces Linux access control mechanisms such as DAC (UID/GID, mode bits, ACLs), capability-based check overrides, and MAC (SELinux/AppArmor). A read-write bind-mounted directory **does not mean anyone can write to it**: the process must still satisfy the relevant access permissions unless a mechanism allows bypassing them.

Equally, do not assess permissions solely by `root`/`non-root` labels inside the container:

- When using a **user namespace**, a UID inside the container may map to a different UID on the host.
- When **not** using a user namespace, many permission checks on bind mounts depend on the actual UID/GID seen by the kernel; a UID 0 process with appropriate capabilities may have broader access than expected.
- **`fsGroup`** in Kubernetes can affect group ownership on supported volumes; enforcement depends on volume type, CSI, and related policies.
- A mount's read-only mode **does not** replace restricting read access to secrets or PII.

If multiple Pods access the same volume, examine permissions at the storage backend and identity mapping rather than assuming each mount namespace equals a "private data vault."

### 7.3. Volumes and Secrets Are Real Data, Not "Harmless" Config

Kubernetes Secrets can be delivered via environment variables or files in a volume; ConfigMaps can be delivered similarly for non-confidential configuration. Even though Kubernetes separates these resource types, **secret values mounted into a Pod can still be read by authorized processes inside the Pod**. Mount namespaces do not isolate sensitive data from the application granted access to it.

Items to record in your threat model:

| Question | Reason |
| --- | --- |
| Into **which container** of the Pod is the Secret mounted? | Containers in the same Pod should not default to receiving identical secrets |
| How long should the value remain readable? | Bound access scope/duration and design rotation/revocation |
| What are the read permissions on the file/mount path? | Other processes in the same container may access it if permissions allow |
| Is the entire Secret tree mounted instead of a single required key? | Expands the number of secrets a single process can read |
| Could the Secret be written to logs, traces, or dumps? | Data can leave the mount into external systems |
| Does the app use `subPath` or environment variables? | Update behavior when a Secret changes differs from standard volume mounts |

Secret volumes are managed by kubelet via node-specific mechanisms; on Linux, Kubernetes typically uses `tmpfs` to hold Secret volume contents. This is **not** an automatic guarantee that tokens won't end up in logs, memory dumps, backups, observability systems, or other misconfigurations. **ConfigMaps are not for secrets.** Base64 encoding in API/YAML is not security encryption.

### 7.4. `subPath` and "Mounting Only What's Needed" Still Require Checks

`volumeMount.subPath` allows mounting a specific file or subdirectory from a volume to a target path. It is handy when you do not want to obscure an entire target directory, though it increases path resolution and mount management complexity. Historical path/symlink handling vulnerabilities in older software versions underscore the need to keep runtimes/kubelet patched and follow mount-source review policies.

In addition, Secrets/ConfigMaps mounted via `subPath` **do not receive automatic updates via normal projected volume refresh**. If secret rotation is needed, you must understand how the application reloads config and how Pods are redeployed. Never assume a file presented via `subPath` always contains the latest content.

### 7.5. Read-Only Does Not Stop Unauthorized Reads

Disabling writes to the rootfs reduces the ability to modify files or image contents at runtime, yet a compromised process can still:

- Read mounted configuration files or secrets if permissions allow.
- Exfiltrate data to reachable network endpoints.
- Use a token to call Kubernetes/cloud APIs if its identity has permissions.
- Write to separately provisioned volumes or memory.
- Interact with another service that has write permissions on its behalf.

Thus, **`readOnlyRootFilesystem: true` is an integrity/surface-reduction control**, not a comprehensive data-exfiltration prevention mechanism.

### 7.6. What Mount Namespaces Do Not Solve by Themselves

| Goal | Additional mechanisms to examine |
| --- | --- |
| Restrict process execution privileges | `runAsNonRoot`, UID/GID, capabilities, user namespace, `allowPrivilegeEscalation` |
| Reduce callable syscalls | Seccomp and kernel/runtime patching |
| Enforce mandatory file access policies | SELinux/AppArmor and enforced profiles |
| Restrict network access to internal/external systems | NetworkPolicy/CNI, host firewalls, egress policies |
| Limit Kubernetes API calls | ServiceAccounts, RBAC, token lifecycle |
| Reduce risk of images containing files/secrets | Build hardening, `.dockerignore`, secret handling, scanning, SBOM, and artifact verification |
| Protect shared nodes | Pod Security Admission, hostPath/socket controls, host hardening, runtime monitoring |
| Prevent data loss | Backups, snapshots, retention, access policies, recovery procedures |

**No single control replaces an end-to-end security boundary.** A clean image can still be given a risky volume mount; a Pod with a read-only rootfs can still leak a token; a private mount namespace can still point to a shared filesystem.

## 8. Kubernetes: Designing Pods to Reduce the Filesystem Surface

### 8.1. Example Manifest Using Read-Only Rootfs and Minimal Writable Mount

The following example is for lab practice, **not a complete production configuration**. Assume the application only needs to write temporary files to `/tmp`, does not call the Kubernetes API, and needs no host data mounts.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-fs-demo
  namespace: lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/isolated-fs-demo:v1
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
~~~

**Important explanation:**

1. `readOnlyRootFilesystem: true` requests the root filesystem in read-only mode.
2. `emptyDir` provides an explicit scratch space at `/tmp`, shared within the Pod if mounted into other containers. Setting `medium: Memory` backs the volume with `tmpfs`; data and memory consumption must still be managed.
3. `sizeLimit` helps cap volume capacity where supported, but **does not replace** evaluating memory limits, out-of-memory behavior, and node resource constraints.
4. `automountServiceAccountToken: false` avoids automatically mounting an API token when the workload does not need it; it does not affect other explicitly declared secrets.
5. Dropping capabilities, `allowPrivilegeEscalation: false`, and seccomp reduce ways a process can interact with the kernel; these complement the mount namespace.
6. The image reference in the example is an illustrative placeholder domain and cannot be pulled as a real artifact. In real deployments, use an authorized source, pin digests / verify provenance per policy, and test whether the app needs additional CAs, configuration data, or writable paths.

The manifest above **has no `hostPath`, no `Bidirectional` propagation, and no `privileged` mode**, yet still requires workload testing: an app might attempt to write to `/var/log`, `/app`, or library cache directories and fail under a read-only rootfs.

### 8.2. Example Referencing a Secret via a Scoped Volume

If the application needs a key provided by a Secret, you can configure the specific volume and mount as shown below. This is a **snippet** that must be placed correctly under `spec.containers[].volumeMounts` and `spec.volumes` in a Pod:

~~~yaml
# Under the container's volumeMounts:
- name: api-credential
  mountPath: /var/run/app-credential
  readOnly: true

# Under the Pod's volumes:
- name: api-credential
  secret:
    secretName: app-credential
    items:
      - key: token
        path: token
    defaultMode: 0400
~~~

No secret contents **appear in the sample manifest**. `defaultMode` sets the default file mode for projected keys; note that **mode `0400` binds to the file owner**, often root depending on how the mount is set up. If the process runs as UID 10001, you must **verify actual readability** and how the runtime/volume handles permissions; do not assume non-root can read a `0400` file.

Depending on requirements, use an appropriate group mode or another verified secret-delivery method, avoiding world-readable permissions. Never put real secrets into training materials or investigation outputs. The goal of this example is to highlight decision points, **not to claim this configuration works verbatim for every Pod**.

### 8.3. Controls to Enforce at Admission

When an organization manages many workloads, manually reviewing every manifest is insufficient. You can apply:

- **Pod Security Standards / Pod Security Admission** at an appropriate level (e.g., `Restricted` for standard workloads) to block dangerous privileges per the applicable rule set and version.
- Supplementary admission policies to restrict `hostPath`, `Bidirectional` mount propagation, `privileged` access, allowlist volume types, and require `readOnlyRootFilesystem` for suitable application classes.
- **RBAC** over permissions to create/modify Pods, Deployments, DaemonSets, and workloads capable of requesting sensitive mounts; someone allowed to edit Pods poses a different risk profile than someone who can only view them.
- **Node pool separation** and exception governance for system daemons that genuinely require host mounts or operations.
- **Auditing** Pod spec changes and alerting on unexpected `hostPath`, privileged settings, socket mounts, or bidirectional propagation.

Pod Security Admission does not cover every desired filesystem security policy and does not verify images, volume contents, or application-level permissions. Custom policies must be evaluated independently against cluster capabilities.

## 9. Lab A: Observing a Read-Only Rootfs in Docker

**Objective:** demonstrate that paths on the rootfs are not writable, while a separate `tmpfs` mount remains writable. Run this lab on an authorized lab machine/VM with Docker; use no production data, no host path mounts, and no `--privileged` or `CAP_SYS_ADMIN`.

**Prerequisites:** the illustrative image `busybox:1.36` must be present locally or pulled from an organization-approved source. In production, pin digests and verify images per policy. The commands do not depend on a specific internal registry.

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  busybox:1.36 \
  sh -c '
    echo "Mount namespace:"
    readlink /proc/self/ns/mnt
    echo "Try writing under rootfs:"
    if touch /etc/should-fail 2>/dev/null; then
      echo "UNEXPECTED: /etc is writable"
    else
      echo "EXPECTED: rootfs is read-only"
    fi
    echo "Try writing under /tmp:"
    touch /tmp/works && echo "EXPECTED: tmpfs is writable"
    echo "Read a few mount records:"
    head -n 8 /proc/self/mountinfo
  '
~~~

**Expected observations:**

- `touch /etc/should-fail` fails because there is no write permission on the rootfs (assuming no separate writable mount at `/etc`).
- `touch /tmp/works` succeeds because `/tmp` was given a read-write `tmpfs` mount.
- `/proc/self/mountinfo` displays the root mount and secondary mounts from the container's perspective, though mount order and sources depend on the engine and kernel; line-for-line matching is not required.
- No persistent data is intentionally shared to the host; `--rm` requests container cleanup on exit. This does not prove all data is instantaneously wiped from everywhere on the machine.

**Security remark:** `--read-only` shrinks the writable area of the rootfs, yet still does not prevent reading already-permitted files or sending data over other channels. The lab disabled networking (`--network none`) to focus on observing the filesystem.

### 9.1. Post-Lab Questions

1. Why is `/tmp` writable even though the container has `--read-only`? Specify the mount point and data source.
2. If `tmpfs` were replaced with a writable bind mount to a host directory, which files outside the container could be affected?
3. If a secret is mounted read-only at `/run/secret`, can a process with read permission send it elsewhere? What additional controls are needed?
4. Why is reading `mountinfo` only an observation of configuration, not proof that the container cannot cross boundaries?

## 10. Lab B: Inventorying Mounts in Kubernetes

**Hypothetical context:** the team owning the `lab` namespace wants to identify which Pods can write to the host filesystem or use non-default mount propagation. Execute only in an authorized environment. Prioritize **reading Pod configurations and mount metadata**; do not print `Secret.data` values.

### 10.1. Safe Observation Commands

~~~bash
# List Pods and nodes, helping determine where hostPath volumes would point.
kubectl -n lab get pods -o wide

# View container names and declared image lists.
kubectl -n lab get pods \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'

# If permitted to view YAML, review output carefully before sharing:
# Pod specs may contain environment variables with plaintext values.
# Select only specific fields, e.g., a Pod's volume list:
kubectl -n lab get pod isolated-fs-demo \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.emptyDir}{"\n"}{end}'

# Check which ServiceAccount the Pod uses; do not fetch the token.
kubectl -n lab get pod isolated-fs-demo \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

**Limitations:** the JSONPath example prints volume names and `emptyDir` info; for other volume types, select **specific metadata fields** and avoid dumping entire Secret/projected values or environment variables. Some `jsonpath` outputs may be empty when fields are omitted; defaults must be interpreted against the API and active policies.

If you need to inspect namespaces from inside a container and have `exec` permissions, you can run read-only commands:

~~~bash
# Run only on a lab Pod and a container that has the required utilities.
kubectl -n lab exec isolated-fs-demo -c app -- \
  readlink /proc/self/ns/mnt

kubectl -n lab exec isolated-fs-demo -c app -- \
  cat /proc/self/mountinfo
~~~

`kubectl exec` requires `pods/exec` permissions, generates audit events, and minimal images may lack `readlink` or `cat`. If policy prohibits `exec`, **do not try to bypass policy**; use Pod specs, authorized runtime telemetry, or an alternative lab environment. Mount metadata can reveal infrastructure structure.

### 10.2. Collecting Evidence in a Table

| Field to record | Example metadata | Question to answer |
| --- | --- | --- |
| Pod / container / node | `orders-api` / `app` / `worker-01` | On which node does the actual mount source reside? |
| Rootfs write mode | `readOnlyRootFilesystem: true` | Are any volumes writable outside the rootfs? |
| Volume type | `emptyDir`, PVC, Secret, `hostPath` | Where does the data reside and who administers it? |
| Mount path | `/tmp`, `/data`, `/run/secrets` | Does this path obscure image files? |
| Read-only | `volumeMount.readOnly: true` | Are effective permissions and submounts aligned? |
| Propagation | `None` / `HostToContainer` / `Bidirectional` | Can mount events propagate in/out from the host? |
| Identity | UID/GID, ServiceAccount, capabilities | Who has permission to read/write data and alter mounts? |
| Policy and owner | Admission, exception-approving team | Who approves, monitors, and revokes the access? |

**Deliverable:** a table of at least 5 mounts/data sources with access-permission notes, at least 2 conditional risk hypotheses, and 2 control recommendations tied to evidence. Do not perform live write tests on real volumes or production nodes to prove risk.

## 11. Analyzing Conditional Threat Scenarios

When modeling a container's filesystem, identify **inputs, boundaries, privileges, and assets** rather than merely noting "mount namespace is enabled."

### Scenario 1 — Writable Bind Mount into Host Data

**Assumption:** an application in a Pod accepts network input; the Pod is granted a read-write `hostPath` pointing to a host directory containing agent configuration.

**Threat path:** if the application is compromised and UID/permissions permit modifying files in the mount, an attacker can alter agent configuration, affecting the node or operational software. **No assumption of container namespace escape is needed**; access was already granted via the mount.

**Verification:** `volumeMounts` and `volumes` lists, `hostPath` location, `readOnly` flag, actual ACLs/modes, UID/GID, capabilities, and how the agent consumes that directory.

**Mitigation:** remove the mount if not genuinely needed; switch to a dedicated volume; use read-only when only reads are needed; restrict source paths, UIDs, admission, change monitoring, and exception ownership.

### Scenario 2 — Bidirectional Mount Propagation

**Assumption:** a privileged mount-management Pod uses `mountPropagation: Bidirectional` to manipulate volumes for applications.

**Threat path:** if the process is compromised and mount privileges remain active, mount events can propagate to the host mount tree via the appropriate shared relationship, impacting other processes or workloads.

**Verification:** Pod privileged status, mount source, propagation mode on Pod and host, peer/master groups in `mountinfo`, the daemon's true function, and protective policies.

**Mitigation:** scope the capability to trusted system components, isolate node pools, minimize privileges/mount scope, enforce change controls, and monitor mount events. Never assign `Bidirectional` to ordinary web applications.

### Scenario 3 — Read-Only Rootfs Yet Secret Still Exposed

**Assumption:** a Pod has `readOnlyRootFilesystem: true`, yet the application reads an API token from a Secret volume and has Internet egress.

**Threat path:** if an application flaw allows unintended data reads or code execution under the application identity, tokens the application is permitted to read can still be exfiltrated over permitted connections. A read-only rootfs does not block reading tokens.

**Verification:** types and number of mounted Secrets, file permissions, related IAM/RBAC, egress paths, log redaction, and rotation cadence.

**Mitigation:** mount only needed secrets, minimize token permissions, restrict egress, patch application vulnerabilities, and add runtime visibility plus rotation/revocation processes.

### Scenario 4 — Two Containers Appear Separate Yet Share Data

**Assumption:** an init container writes configuration data to an `emptyDir`, and the app container consumes that volume. A less-trusted step could write files that the app trusts.

**Threat path:** if a less-trusted side with write access modifies files loaded by the app as configuration, code, or integrity-critical data, this creates a trust handoff despite the two containers having separate mount namespaces.

**Verification:** each container's `volumeMount`, write paths, ownership permissions, how the app parses/loads files, and content approval workflows.

**Mitigation:** restrict write access, separate directories/resources, validate data format and provenance before consumption, and avoid treating shared files as an implicit privilege-transfer channel.

### Scenario 5 — Image Contains Secrets in Hidden Layers

**Assumption:** in a legacy Dockerfile, the build copied a credential file and deleted it in a subsequent command. The running container does not show the file in the merged rootfs.

**Threat path:** if someone has permission to pull and inspect image layers, the data can still exist in the artifact even though the file was hidden or deleted from the container's runtime view.

**Verification:** Dockerfile, build history, layer contents inspected under secure secret-handling procedures, registry permissions, image/cache lifecycle, and when the credential was revoked.

**Mitigation:** never put secrets into the build context or image layers, use proper build-secret mechanisms, publish clean artifacts, revoke/rotate exposed credentials, and restrict pull permissions and retention of old artifacts.

**General lesson:** the same mount namespace can expose low-privilege or highly sensitive data depending on how mounts are configured. Model **actual data access rights**, not just path-name isolation.

## 12. Runtime Monitoring and Response When Mount Boundary Abuse Is Suspected

Mount namespaces also matter for incident detection. Not every new mount is suspicious: certain agents, CSI drivers, or system workloads legitimately create mounts. What warrants monitoring is **unexpected deviation from approved privileges and functions**.

### 12.1. Signals Worth Investigating

- A new Pod/DaemonSet with a `hostPath` pointing to sensitive node paths, especially runtime sockets or credential directories.
- A container switching to `privileged`, gaining `CAP_SYS_ADMIN`, or changing propagation to `Bidirectional` outside approved exceptions.
- Sensitive node files read or modified by a process/identity outside the baseline.
- Unusual mount/unmount events occurring on node pools running standard application workloads.
- An image/workload suddenly introducing new mount paths, changed rootfs mode, or Secret read permissions after a deployment.
- A sudden spike in egress after a workload receives a volume containing sensitive data.
- Audit logs showing changes to Pod specs, RoleBindings, or admission policies related to mounts and privileges.

Do not rely on **a single** syscall event alone: containers and the kernel generate legitimate operations depending on the runtime. Correlate **time, workload identity, node name, Pod spec, acting user, and network/file activity** to decide whether an incident occurred.

### 12.2. Safe Response Workflow

1. **Verify scope:** which Pods/namespaces/nodes are affected, where is the volume source, is it mounted read-write or read-only, is propagation active, and which workloads share the data?
2. **Preserve evidence:** capture Pod/Deployment metadata, admission events, Kubernetes audit logs, related registry/CI logs, and runtime telemetry per procedure; do not print Secret values or alter the source path without a plan.
3. **Contain impact:** coordinate with operations to revoke risky Pod creation permissions, block unnecessary flows, isolate affected workloads/nodes as appropriate, and evaluate service impact.
4. **Recover safely:** fix manifests/policies, redeploy from verified images, address potentially modified data, rotate/revoke exposed credentials, and replace nodes if node trust can no longer be assured.
5. **Verify controls:** prove new Pods no longer have risky mounts, policies actively block the old configuration, and auditing/alerts operate properly.
6. **Update threat model:** add the attack path, owner, blast radius, evidence, and release-process lessons learned.

During a node incident, **do not arbitrarily unmount (`umount`), delete source files, or edit the host directly** to "clean up" before assessing impact: doing so can disrupt other workloads' volumes, destroy data, or erase evidence. Follow your organization's incident management procedure.

## 13. Common Mistakes and How to Correct Them

| Misconception | Accurate interpretation |
| --- | --- |
| "Mount namespaces create filesystem copies." | They separate the mount view; underlying data may be shared or organized via image layers/volumes. |
| "A container seeing its own `/` means it cannot read the host." | Bind mounts, sockets, other namespaces, and privileges can still open paths to the host. |
| "`chroot` is a complete security sandbox." | `chroot` only changes the path-resolution root; it does not isolate mounts, privileges, kernel, or open descriptors. |
| "An image file deleted in a later layer is gone." | Contents of prior layers can still remain in artifacts and caches. |
| "`readOnlyRootFilesystem` makes all files read-only." | Separate mounts/volumes can remain writable; read access to data does not disappear. |
| "`rprivate` means data is protected." | It limits mount event propagation, not write permissions to the source. |
| "Different mount namespaces mean no shared volumes." | Multiple namespaces can mount the same source filesystem. |
| "`hostPath` is automatically a container escape vulnerability." | Must examine the source path and permissions; it is a risk surface to control, not proof of exploitation. |
| "A Secret volume is in the Pod, so only the main app can read it." | Check which container mounts it, UID/GID/mode, process permissions, and data-copying paths. |
| "`readOnly: true` guarantees nobody else can alter the data." | It blocks writes through that mount; another party with write access to the source can still modify it. |
| "Checking `kubectl get pods` is sufficient." | Must verify mount sources, policies, runtime, node, identity, and data paths. |

## 14. Self-Check Questions and Reasoning Exercises

**Q1.** Two containers belong to two different mount namespaces, yet both attach the same read-write PVC. When container A modifies a file, can container B see the change?  
**Answer:** Yes, possibly, because both mounts point to the same data source; the exact outcome depends on the storage mechanism, synchronization, and permissions. Mount namespaces do not duplicate volumes.

**Q2.** Why does a process seeing a `/data` path not tell you where the data is stored?  
**Answer:** It could be a directory in the writable layer, a `tmpfs` mount, a PVC, a host bind mount, or another source. You must cross-check `mountinfo`, the Pod spec, and the storage backend.

**Q3.** If a Pod already has `readOnlyRootFilesystem: true` yet mounts a read-write `emptyDir` at `/tmp`, is that configuration contradictory?  
**Answer:** No. The root filesystem and the volume mount are two separate access paths; you should cap capacity, permissions, and data at `/tmp`.

**Q4.** A volume has propagation `None` but is mounted read-write from the host. Can an actor running in the container modify host files?  
**Answer:** Possibly, if filesystem/LSM permissions and mount settings allow; `None` does not block file writes, it only governs mount event propagation.

**Q5.** How does `HostToContainer` differ from `Bidirectional`?  
**Answer:** Given an appropriate propagation relationship, `HostToContainer` propagates mount events from the host into the container side without propagating back; `Bidirectional` can propagate in both directions and requires very strict controls.

**Q6.** If a secret file disappears from view inside a container after mounting another volume over the same path, can the secret be considered permanently deleted?  
**Answer:** No. The new mount merely obscures the path inside the namespace; content in the underlying filesystem or artifact/build layers may still remain.

**Q7.** When practicing in production, should you mount the node's `/var/lib` to test whether a Pod can read it?  
**Answer:** Unnecessary and risky. You can evaluate Pod specs, policies, permissions, and authorized metadata; tests affecting nodes should only run under controlled procedures or dedicated lab VMs.

**Q8.** Why might setting `defaultMode: 0400` on a Secret volume not guarantee an app running as UID 10001 can read it?  
**Answer:** File permissions also depend on actual file owner, group, and how the volume is provisioned; a root-owned file with mode `0400` normally denies reads to UID 10001. Inspect and design explicit permissions.

**Scenario exercise:** Pod A runs a web application and mounts hostPath `/srv/shared` read-write; Pod B in a different namespace also mounts that source read-only. Answer: (1) does having different namespaces prevent Pod B from seeing files newly written by Pod A; (2) does Pod B's read-only mount stop Pod A from modifying the source; (3) what measures should be added if the two applications belong to different trust boundaries?

**Solution hint:** (1) Not prevented by default, as they share the source and depend on the storage backend; (2) No, read-only only restricts B's write path; (3) prefer separating volumes/data sources along trust boundaries, least privilege, admission controls, UID/GID/LSM, and backend access control.

## 15. Checklist for Real Systems

Before considering a container filesystem design sound, gather evidence for:

- **Mount map:** identified rootfs, image layers, volumes, mount points, host/backend sources, and where data is shared.
- **Mount namespaces:** know which Pod/container participates in which namespace, where host namespaces are used, and why.
- **Rootfs and writes:** rootfs is read-only where appropriate; writable paths are explicitly provisioned with reasonable size and permissions.
- **Volumes:** no `hostPath`/socket/device mounts except with an owner, approval, and scoped permissions; know which Pods read/write the same source.
- **Propagation:** default/exception modes are understood and verified on the runtime/host, especially `HostToContainer` and `Bidirectional`.
- **Identity:** verified UID/GID, user namespaces, capabilities, seccomp, LSMs, ServiceAccounts, and Secret file read permissions.
- **Image/build:** no secrets packaged in images/layers/caches; images have controlled provenance and components, with proper scanning/SBOM workflows.
- **Admission:** Pod/Kubernetes policies restrict risky configurations and are enforced in relevant environments.
- **Observability:** Pod change auditing, abnormal mount alerting, and incident response procedures when node/volume trust is lost.
- **Evidence:** conclusions are grounded in running configurations, permission checks, and authorized logs; unverified assumptions are explicitly marked.

### Core Takeaway

**A mount namespace gives a process its own mount tree, but it does not make the data those mounts point to private.** Protection depends on **mount sources, access modes, propagation, process privileges, node permissions, and orchestration policies**. When evaluating a workload, ask: *"What is the container allowed to see, which sources can it read or modify, can mount events cross boundaries, and who has permission to change these settings?"*

From these questions, DevSecOps practitioners can connect process isolation to image hardening, Kubernetes volume/secret management, host protection, and runtime monitoring—avoiding misjudging security just because a container displays a separate directory tree.
