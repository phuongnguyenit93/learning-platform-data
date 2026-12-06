# Isolation Mechanisms Using Linux Namespaces and Cgroups

## Mount Namespaces and How Containers See a Separate Filesystem Tree

A mount namespace is a Linux mechanism that allows a group of processes to have their own mount table. When a mount namespace is created, processes in that namespace can see a different filesystem tree than processes in other namespaces. Mount and unmount operations performed inside a namespace can remain scoped to that namespace, depending on the mount propagation type of the mounts involved.

For containers, mount namespaces allow the runtime to build a dedicated filesystem view: attaching the root filesystem created from the image, and mounting `/proc`, `/dev`, data directories, and other required paths. Processes inside the container see the mount tree prepared by the runtime. This mechanism is part of Linux's isolation architecture alongside PID, network, user, IPC, and UTS namespaces and cgroups.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package applications using images and layers, how runtimes launch processes, how namespaces isolate resource views, and how cgroups limit resource usage. Understanding mount namespaces helps explain why two containers can see different `/etc`, `/proc`, or `/data` directories, how bind mounts bring host data into a container, and why mount propagation settings can alter behavior between host and container.

### 1. What Is a Mount and Why Is a Separate Namespace Needed?

On Linux, the filesystem is organized as a single tree rooted at `/`. A filesystem or directory can be attached to a location in that tree via a mount operation. For example, a partition can be mounted at `/data`, a `proc` filesystem at `/proc`, or a host directory can be bind-mounted to another path.

A process's mount table determines which filesystem appears at each location in the tree seen by that process. If every process on the host shared one mount table, mount operations performed for a container could affect the view of other processes. A mount namespace creates a dedicated mount space so the runtime can assemble a filesystem tree for the container.

When a process creates a new mount namespace via `unshare(CLONE_NEWNS)` or `clone(CLONE_NEWNS)`, the kernel creates a copy of the current mount list for the new namespace. Subsequent mount/unmount operations in the new namespace can then occur independently, provided mount propagation does not forward events to other namespaces. Creating a namespace does not copy all data on disk; mounts still reference the underlying filesystems and actual storage objects.

For example, the host has `/srv/app/config.yml`. The runtime can bind-mount this file to `/etc/app/config.yml` inside the container. The container process sees the file at the destination path, while the host filesystem tree keeps its own path. If the mount is set read-only, the application can read the configuration without writing changes through that mount.

### 2. How Do Mount Namespaces Work?

Every Linux process belongs to a mount namespace. Processes created with `fork()` or `clone()` normally inherit the parent's mount namespace unless process creation requests a new namespace. Multiple processes can share a single mount namespace. You can create a new namespace or move a process into an existing namespace if permission and kernel requirements are met.

Commonly related operations:

- `unshare(CLONE_NEWNS)` creates a new mount namespace for the calling process.
- `clone(CLONE_NEWNS, ...)` creates a new process inside a new mount namespace.
- `setns(fd, CLONE_NEWNS)` moves a process into the mount namespace referenced by a file descriptor.
- `mount()` and `umount2()` modify the mount tree seen by the current process, according to propagation rules.

The diagram below illustrates two namespaces with separate mount trees. Both can reference the same underlying host data, yet their mount locations and additional mounts can differ.

```mermaid
flowchart TB
    K[Linux kernel]
    K --> H[Host mount namespace]
    K --> C[Container mount namespace]
    H --> HR[Host mount tree]
    HR --> H1[/ /]
    H1 --> H2[/srv/app]
    H1 --> H3[/var/log]
    C --> CR[Container mount tree]
    CR --> C1[/ / from rootfs]
    C1 --> C2[/etc/app from bind mount]
    C1 --> C3[/proc from procfs]
    C1 --> C4[/data from volume]
```

A namespace isolates the **visible mount tree**, while actual read/write permissions remain governed by Unix permissions, ACLs, mount options, user namespaces, LSMs such as SELinux/AppArmor, and runtime policies. If a path does not appear in the container's mount tree, the process normally cannot access it via that path; conversely, if a host directory is bind-mounted into the container, the source data remains real host data and can be read or modified according to the mount's permissions.

### 3. Mount Trees and the Container Root Filesystem

A mount namespace is not merely a flat list of independent paths. The kernel manages mounts as a tree with parent/child relationships. Each mount has a mount point, filesystem source, and mount options, and can have child mounts. A new mount can obscure previous contents at the same mount point in the process's visible tree.

A container usually starts with a root filesystem prepared from an image. An image consists of multiple layers; the engine merges those layers into a single filesystem usable as a rootfs, often via a storage driver such as OverlayFS. The runtime receives the rootfs path from the bundle, configures the mount namespace, and mounts that root filesystem as the `/` seen by container processes.

High-level process:

1. The engine pulls the image and prepares its layers.
2. The storage driver produces a unified filesystem for the container.
3. The runtime creates a mount namespace and sets up appropriate propagation.
4. The runtime mounts the rootfs, system filesystems such as `/proc`, `/dev`, and `/sys` per configuration, plus bind mounts, volumes, or tmpfs.
5. The runtime switches the process's root to the container rootfs, cleans up the old root mounts according to runtime procedures, and launches the program.

In the OCI Runtime Specification, the `root.path` field points to the bundle's root filesystem; the `root.readonly` field can require the root filesystem to be read-only. The `mounts` array describes required mounts, including `destination`, `type`, `source`, and `options`. The runtime uses this information to construct the filesystem tree before running the process.

Example of what a container might see:

| Path in Container | Common Source | Purpose |
|---|---|---|
| `/` | Unified rootfs from image | Application binaries and libraries |
| `/proc` | procfs in the PID/mount namespace | Allowed process and kernel information |
| `/dev` | tmpfs or runtime-provisioned devices | Required device nodes |
| `/etc/app` | Bind mount from host or provided config | Application configuration |
| `/var/lib/app` | Volume or bind mount | Data that needs to persist across the container lifecycle |
| `/tmp` | Rootfs or tmpfs | Temporary data |

The mount namespace and rootfs complement each other: the rootfs supplies the underlying content; the mount namespace defines how filesystems and directories are attached to the tree seen by the process.

### 4. Distinguishing Mount Namespaces from `chroot` and `pivot_root`

`chroot()` changes the directory treated as `/` when resolving paths for a process. It does not create a new mount namespace, does not isolate the mount table, and is not a complete security boundary. A process with appropriate privileges or an open file descriptor pointing outside can escape the view created by `chroot` in certain situations.

`pivot_root()` changes the root filesystem of a mount namespace: the new root becomes `/`, while the old root is moved to a location beneath the new root so it can be unmounted. Container runtimes typically use `pivot_root` or an equivalent mechanism to switch a process to the container rootfs and then detach the old root. This call operates on the mount tree and imposes specific requirements on mount points, target directories, and permissions.

| Mechanism | Primary Effect | Creates a New Mount Namespace? |
|---|---|---|
| `chroot()` | Changes the root directory used during path resolution | No |
| `unshare(CLONE_NEWNS)` | Creates a new mount namespace with an initially copied mount tree | Yes |
| `pivot_root()` | Swaps the root mount of the current mount namespace | No |
| `setns()` | Joins an existing namespace | Does not create a new one; moves the process to the selected namespace |

Therefore, `chroot` does not replace mount namespaces. A typical container combines namespaces with a dedicated rootfs, controlled mounts, restricted user/capabilities, and other safeguards.

### 5. Mount Propagation: Do Mount Events Propagate to Other Namespaces?

Mount namespaces create separate mount trees, yet Linux also provides *shared subtrees* to control the propagation of mount and unmount events between mounts with a propagation relationship. This mechanism is crucial when the host and container need to share certain mount changes, such as dynamically attached devices or filesystems.

There are four basic propagation types:

| Type | Behavior | Use Case |
|---|---|---|
| `shared` | Mount/unmount events propagate to peer mounts in the same shared peer group; propagation can be bidirectional between peers | When namespaces need to receive mount changes mutually |
| `slave` | Receives events from its master, but does not propagate events back to the master | When a container needs to see new mounts from the host without affecting the host |
| `private` | Does not propagate mount/unmount events to or from other mounts | When mount changes need to stay isolated |
| `unbindable` | Does not propagate events and prevents bind-mounting this mount | When preventing this mount tree from being bind-mounted further |

The `r` prefixes in commands such as `rshared`, `rslave`, `rprivate`, and `runbindable` indicate recursive operations across the mount and its child mounts underneath. Without `r`, the operation applies only to the specified mount; child mounts can retain their own propagation states.

Simple diagram of propagation direction:

```mermaid
flowchart LR
    subgraph Shared[Shared peer group]
      A[Mount A] <--> B[Mount B]
    end
    M[Master mount] --> S[Slave mount]
    P[Private mount]
    U[Unbindable mount]
```

In the diagram, events on A can propagate to B and vice versa; events on the master can reach the slave, but events from the slave do not propagate back to the master. Private and unbindable mounts do not participate in propagation. This is a conceptual model; real relationships can involve multiple peer groups and nested mounts.

#### 5.1. Inspecting Propagation on Linux

The `findmnt` command helps inspect the mount tree and related attributes:

```bash
# View the mount tree of the current process
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION

# View mounts of the current process from procfs
cat /proc/self/mountinfo

# View mount namespaces of processes
lsns -t mnt
```

You can change a mount's propagation using the `mount` command (typically requiring administrative privileges in the corresponding namespace):

```bash
# Set a mount and its child mounts to private
mount --make-rprivate /mnt/work

# Set a mount and its child mounts to shared
mount --make-rshared /mnt/work

# Set a mount and its child mounts to slave
mount --make-rslave /mnt/work

# Set a mount and its child mounts to unbindable
mount --make-runbindable /mnt/work
```

These commands change mount propagation in the current namespace. Before running them on a real host, understand which mounts are currently shared and their impact on other workloads. Many runtimes actively switch certain mounts to private or slave to prevent changes inside a container from leaking onto the host.

#### 5.2. Bind Mounts and Propagation in Docker

Docker supports bind propagation options on Linux. For example:

```bash
# Mount a configuration directory from the host into the container in read-only mode
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  nginx:alpine

# Mount a host directory with rslave propagation
docker run --rm \
  --mount type=bind,src=/mnt/devices,dst=/mnt/devices,bind-propagation=rslave \
  alpine:latest \
  sh -c 'findmnt /mnt/devices; sleep 60'
```

The second example assumes the host has prepared `/mnt/devices` and has mounts that need to propagate into the container. `rslave` allows the container to receive mount events from the master according to the propagation relationship, without propagating changes back to the master. The propagation setting must align with the mount's state on the host; setting an option only on the container side does not automatically turn a host-side private mount into a shared mount.

Commonly used values are `private`, `rprivate`, `shared`, `rshared`, `slave`, and `rslave`. In Docker, bind propagation applies to bind mounts on Linux; do not assume identical behavior across all operating systems or container backends.

### 6. Observing Mount Namespaces via `/proc`

Linux exposes namespace and mount information for processes through procfs:

- `/proc/<pid>/ns/mnt` is a magic link representing the process's mount namespace.
- `/proc/<pid>/mountinfo` describes the mounts in that process's mount namespace.
- `/proc/self/ns/mnt` and `/proc/self/mountinfo` refer to the namespace and mount table of the reading process.

Examples:

```bash
# View the mount namespace identifier of the current shell
readlink /proc/self/ns/mnt

# Compare the namespaces of two processes
readlink /proc/1/ns/mnt
readlink /proc/$$/ns/mnt

# View the mount table of PID 1
cat /proc/1/mountinfo

# View the mount table of the current process in a more readable format
findmnt -R /
```

If two processes show the same namespace identifier (the same inode in the `mnt:[...]` representation), they participate in the same mount namespace at the time of inspection. If they differ, each process has its own mount namespace. Permissions to read `/proc/<pid>` may be restricted by user namespaces, system permissions, or security policies.

A line in `/proc/<pid>/mountinfo` has the general structure:

```text
mount-id parent-id major:minor root mount-point mount-options optional-fields - fs-type mount-source super-options
```

Where:

- `mount-id` and `parent-id` describe mount relationships within the namespace.
- `major:minor` identifies the device or filesystem source as represented by the kernel.
- `root` indicates the root directory of the mount within the source filesystem.
- `mount-point` is the mount location in the process's filesystem tree.
- `mount-options` includes options such as `ro`, `rw`, `nosuid`, `nodev`.
- `optional-fields` may contain `shared:X`, `master:X`, `propagate_from:X`, or `unbindable` to indicate propagation relationships.
- Following the `-` separator are the filesystem type, mount source, and superblock options.

This information is helpful when a container fails to see a new mount, sees an unexpected mount, or behaves differently from the host. Compare `mountinfo` for the exact PID at the exact time, and inspect the propagation of parent mounts.

### 7. Practice: Creating a Separate Mount Namespace

On a test Linux machine supporting user/mount namespaces and `util-linux` tools, you can use `unshare` to create a new namespace. The following example requires appropriate privileges to perform mounts:

```bash
# Create a new mount namespace and open a shell inside it
sudo unshare --mount --fork bash

# Inside the new shell: prevent mount changes from propagating to outside namespaces
mount --make-rprivate /

# Create test directories in the new namespace
mkdir -p /tmp/mnt-lab/source /tmp/mnt-lab/target
printf 'file created in the mount namespace\n' > /tmp/mnt-lab/source/example.txt

# Bind mount the source directory onto target
mount --bind /tmp/mnt-lab/source /tmp/mnt-lab/target

# Verify contents via the destination path
cat /tmp/mnt-lab/target/example.txt
findmnt /tmp/mnt-lab/target

# Exit the shell to terminate the process in the namespace
exit
```

After exiting, the bind mount exists only inside the test mount namespace and is cleaned up by the kernel once no processes or references hold the namespace. Directories and files created on a shared filesystem may remain on the host; a mount namespace isolates how filesystems are attached, rather than copying data automatically. You can remove the test directories after confirming no mounts are still in use.

If you want to observe an active namespace, open the `unshare` shell in one terminal and use another terminal to find that shell's PID, then compare `/proc/<pid>/ns/mnt` and `/proc/<pid>/mountinfo` with host processes. Some container or virtual machine environments restrict `CAP_SYS_ADMIN`, user namespaces, or mount syscalls; in such cases, this exercise requires a Linux machine with suitable privileges.

### 8. Entering Another Process's Mount Namespace

`nsenter` lets you run a program in an existing namespace. For example, to view the mount tree of a running container on a Linux host, first determine the container process's PID on the host using your container management tool, then run:

```bash
# Replace <PID> with the host PID of the container process
sudo nsenter --target <PID> --mount -- findmnt -R /

# Read that namespace's mountinfo
sudo cat /proc/<PID>/mountinfo
```

`nsenter` requires appropriate privileges to enter the target process's namespace. Entering the mount namespace does not mean your working root has automatically switched to the container's root directory; if you need to run a command with the container's root directory, consider `--root` or `--wd` depending on your needs and `nsenter` version, and understand the impact of the command being run.

### 9. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Mount namespaces create a copy of data | Namespaces provide a separate view and mount table; underlying source filesystems may still be shared |
| Having a mount namespace makes accessing the host impossible | A host path bind-mounted into the container can still be accessed according to mount and file permissions |
| `chroot` is equivalent to a mount namespace | `chroot` changes a process's root directory without creating a separate mount table |
| All mount events are blocked between namespaces | Shared/slave propagation can transmit mount events according to established relationships |
| `rprivate` and `private` are identical | `rprivate` applies recursively to child mounts; `private` applies only to the selected mount |
| Bind mounts only share static files | If a mount is writable, content modifications can directly affect the source data on the host |
| `readonly` protects the entire container | Read-only applies only to the specified mount; other mounts remain writable if permitted |
| Volumes and mount namespaces are the same concept | Volumes are a storage/data management mechanism; mount namespaces determine how mounts appear in a process's filesystem tree |

### 10. Mount Namespace Security and Operations

Mount namespaces are an important isolation layer, but must be combined with other controls:

- Bind-mount only the host directories that the application genuinely needs; avoid mounting `/`, `/etc`, `/var/run`, or host administrative sockets without clear justification and controls.
- Use read-only mounts for configuration and reference data; grant write permissions only to necessary data directories.
- Combine `nosuid`, `nodev`, and `noexec` where appropriate for the data type and application requirements.
- Choose `rprivate` propagation as the safe default when mount event sharing is not needed; use `rshared` or `rslave` only with a specific requirement and a clear understanding of propagation direction.
- Restrict `CAP_SYS_ADMIN`, as this capability encompasses many kernel administrative operations including mounting; avoid running privileged containers unless the workload requires it.
- Combine user namespaces, unprivileged UIDs/GIDs, seccomp, and SELinux/AppArmor to limit impact if the application is compromised.
- Monitor the mount table, bind mount changes, and volume access permissions; include mount paths in deployment configuration reviews.
- Test mount behavior when containers are restarted, recreated, or moved across hosts; data that must persist should reside on properly managed volumes or storage.

A well-configured mount namespace ensures container processes see only the filesystem tree required for their workload. Even so, effective isolation depends on the rootfs, granted mounts, propagation, file permissions, and other kernel mechanisms. By understanding the relationship between the host and container mount trees, operators can design bind mounts, volumes, read-only filesystems, and propagation intentionally while avoiding inadvertently exposing sensitive host resources to containers.
