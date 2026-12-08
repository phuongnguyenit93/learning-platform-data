# Namespaces: Separating Processes, Networking, Mounts, and System Views

## 1. What Problem Do Namespaces Solve?

A Linux machine can run many applications simultaneously. If every process saw the same PID list, hostname, network interfaces, and mount tree, applications could accidentally or intentionally interfere with each other. For instance, one process could see another application's processes, bind a network port needed by another service, or view directories mounted on the host.

A **namespace** is a Linux kernel mechanism that gives a group of processes an isolated view of certain system resources or objects. Each namespace creates an observation scope: processes inside it can see a specific set of PIDs, network interfaces, mount points, hostnames, or IPC resources.

Linux containers typically combine multiple namespaces to create an execution environment that appears independent from other containers and from the host. For example, a container can have its own PID namespace, network namespace, and mount namespace. The application inside the container sees a system environment scoped by the namespaces created by the runtime.

In **Computer Science System Foundations**, namespaces connect knowledge of processes, operating systems, filesystems, networking, access permissions, and virtualization. They explain part of the mechanism containers use to isolate an application's view while still sharing the host kernel.

## 2. Namespaces Are Kernel-Managed Views

Namespaces do not create a new kernel. Processes inside a container still issue system calls to the Linux kernel running on the host. The kernel decides which objects each process can see based on the namespaces the process belongs to.

~~~mermaid
flowchart TB
    K["One Linux kernel on the host"]
    K --> H["Processes in host namespaces"]
    K --> C1["Container A process group"]
    K --> C2["Container B process group"]
    C1 --> N1["PID · NET · MNT · UTS · IPC · USER"]
    C2 --> N2["PID · NET · MNT · UTS · IPC · USER"]
~~~

This diagram illustrates the concept. Each namespace type is managed independently; two containers can share some namespaces or have different isolation configurations. There is no rule that every container must always have a new namespace of every type.

For example, if two containers share a network namespace, they see the same network interfaces, IP addresses, and port space of that namespace. If they have separate network namespaces, each container can have its own interfaces and network configuration.

Nor is a namespace equivalent to creating a virtual machine. A virtual machine typically emulates or virtualizes hardware to run a guest operating system with its own kernel. Containers usually isolate resource views using host kernel mechanisms and share that kernel.

## 3. Namespace Types in Linux

Linux provides several namespace types. Their names commonly appear in commands such as `unshare`, `lsns`, and under `/proc/<pid>/ns`.

| Type | Isolated object or view | Example effect |
|---|---|---|
| PID | Process identifier space | A container has its own PID list; the first process typically has PID 1 inside the namespace |
| Mount (MNT) | Mount point list and mount tree | A container can see its own root filesystem and mount points |
| Network (NET) | Network stack | Has its own interfaces, IP addresses, routes, firewall, and sockets |
| UTS | Hostname and NIS domain name | A container can have its own hostname |
| IPC | Certain kernel IPC mechanisms | Separates System V IPC and POSIX message queues per namespace |
| User | UID/GID mapping and user privileges | UID 0 inside can be mapped to an unprivileged UID on the host |
| Cgroup | View of the cgroup hierarchy | Processes can see a different cgroup root |
| Time | Certain kernel clocks such as monotonic and boottime | Allows setting time offsets for processes in the namespace |

Namespaces can be nested. A process in a child namespace usually sees only resources within its scope; a process in a parent namespace can observe part or all of the processes in the child namespace depending on namespace type and permissions. Therefore, "isolation" does not mean every object is completely invisible to the host.

### 3.1. PID Namespace: Separating the Process List

The PID namespace creates an isolated PID identifier space. A process can have different PIDs when observed from different namespaces. A process in a parent namespace can see a process in a child namespace by its PID in the parent's view; a process in a child namespace cannot see parent processes or processes outside its scope through standard PID listings.

When creating a new PID namespace, the first process created in that namespace gets PID 1. This process plays a special role:

- It is the root process of the new PID namespace.
- It can adopt orphaned processes when their parent processes exit.
- It must reap the exit status of terminated child processes to avoid zombies.
- It has special signal-handling semantics as PID 1 in the namespace.

If PID 1 exits, the kernel terminates all remaining processes in that PID namespace. Therefore, the program running as PID 1 in a container must handle signals and reap child processes properly. Some images use a minimal init such as `tini` for this job.

One easy point of confusion: an existing process cannot simply switch its own PID namespace in the usual way. When a process enters a new PID namespace, that namespace applies to child processes created afterward. This is why tools creating namespaces often combine the operation with a `fork`.

### 3.2. Mount Namespace: Separate Mount Tree

The mount namespace gives each group of processes its own list of mount points. Processes in the namespace can see a different filesystem tree, such as the container's root filesystem instead of the host's root filesystem.

~~~mermaid
flowchart TB
    subgraph HOST["Host mount namespace"]
      HR["/"]
      HVAR["/var"]
      HDATA["/data"]
      HR --> HVAR
      HR --> HDATA
    end
    subgraph CONT["Container mount namespace"]
      CR["/"]
      CAPP["/app"]
      CPROC["/proc"]
      CR --> CAPP
      CR --> CPROC
    end
~~~

A mount namespace creates an isolated view of mount points, but it does not automatically copy the contents of every storage device. A bind mount can make the same directory or file on the host appear at a path inside the container. In that case, both sides see the same data contents even though their mount trees differ.

Pay attention to **mount propagation** (propagation of mount events). If mounts are configured as `shared`, certain mount changes can propagate to other namespaces. Runtimes usually configure appropriate propagation modes to prevent mount changes inside a container from inadvertently affecting the host. Common modes include `shared`, `slave`, and `private`; the exact choice depends on the mount-sharing goal.

A mount namespace also does not imply unrestricted access or absolute safety. A process still needs appropriate permissions to mount or access objects. Root filesystem configuration, bind mounts, ownership permissions, and other protection mechanisms all matter.

### 3.3. Network Namespace: Separate Network Stack

The network namespace isolates many kernel network objects. Each network namespace can have:

- Its own list of network interfaces and IP addresses.
- Its own routing table.
- Its own neighbor table and related network configuration.
- Its own TCP/UDP port space.
- Its own per-namespace firewall/netfilter rules.
- Sockets and network state belonging to that namespace.

A new network namespace typically starts with its loopback interface in the `down` state. If `127.0.0.1` or `::1` is needed, loopback must be brought up in that namespace.

Containers that require network connectivity typically use a **veth** (virtual Ethernet) pair. One end of the veth pair is placed in the container's network namespace, and the other end resides in another namespace, usually the host or a bridge. The two ends act like two ends of a virtual network cable.

~~~mermaid
flowchart LR
    APP["Application in container"]
    V1["veth0<br/>container"]
    V2["veth-host<br/>host"]
    BR["Linux bridge"]
    OUT["External network / gateway"]

    APP --> V1
    V1 --- V2
    V2 --> BR --> OUT
~~~

The veth pair provides a link between two namespaces; bridges, routes, NAT, and firewalls determine how traffic flows onward. A separate namespace does not automatically provide Internet connectivity. The runtime or administrator must configure interfaces, addresses, routes, DNS, and filtering rules appropriately.

### 3.4. UTS Namespace: Separate Hostname

The UTS namespace isolates the hostname and NIS domain name. A container can have its own hostname without changing the hostname seen by host processes.

For example, an application can read the hostname via the `hostname` command or system call and receive the container's name. Setting the hostname does not automatically create DNS records or a network-reachable domain name; those are separate functions that must be configured separately.

### 3.5. IPC Namespace: Separating IPC Mechanisms

The IPC namespace separates IPC objects such as System V IPC identifiers and POSIX message queue namespaces. This allows process groups to use certain IPC names or identifiers without seeing objects belonging to another group.

Not all IPC mechanisms are isolated by the IPC namespace. Pipes tied to file descriptors are shared across processes. Pathname Unix domain sockets depend on filesystem paths and the mount namespace; abstract sockets on Linux are scoped to the network namespace. Therefore, you must examine the exact endpoint type and descriptor sharing when analyzing visibility.

### 3.6. User Namespace: UID and GID Mapping

The user namespace provides a mapping between UIDs/GIDs inside the namespace and UIDs/GIDs outside. This allows a process to have UID 0 (root) inside the user namespace while corresponding to an unprivileged UID on the host.

For example, a container can see its own process running as UID 0, while the host maps that UID to a regular UID. Special capabilities inside a user namespace apply within that namespace and child namespaces it owns according to kernel rules; they do not automatically grant root privileges on the host.

User namespaces help reduce the need to run containers under the real root account on the host. Even so, UID/GID mappings, filesystem permissions, capabilities, and kernel policies must still be configured properly. Some Linux distributions may restrict unprivileged user namespace creation.

### 3.7. Cgroup Namespace: View of Cgroups

The cgroup namespace alters a process's view of paths and the root of the cgroup hierarchy. It prevents processes in a container from necessarily seeing the same cgroup paths as the host.

Do not confuse this namespace with **cgroups**. Cgroups are the mechanism for grouping processes and limiting/accounting resource usage such as CPU, memory, I/O, and process counts. The cgroup namespace mainly adjusts the view of the hierarchy; by itself it does not set CPU or RAM limits. To limit resources, the runtime must configure the corresponding cgroups.

### 3.8. Time Namespace: Clock Views

The time namespace allows setting offsets for certain kernel clocks, specifically `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME`. It is useful in scenarios where a process group's view of time needs to be simulated or adjusted.

The time namespace is not a complete separate real-time clock. It does not make all time sources, devices, or external services automatically use a different wall-clock time. Distributed applications still need to handle timestamps, clock synchronization, and time zones according to proper protocols.

## 4. Creating and Inspecting Namespaces

Linux provides command-line tools to experiment with namespaces. The examples below target a Linux environment; required privileges and availability depend on the kernel, distribution, and security configuration. Do not run privileged commands on production machines without understanding their impact.

### 4.1. Inspecting a Process's Namespaces

Each process has namespace links in `/proc/<pid>/ns`. You can view the namespaces of the current shell:

~~~sh
readlink /proc/$$/ns/pid
readlink /proc/$$/ns/mnt
readlink /proc/$$/ns/net
readlink /proc/$$/ns/user
~~~

Output typically looks like `pid:[402653xxxx]`. The inode number in brackets identifies the namespace; processes with the same namespace type and same inode usually belong to that same namespace.

The `lsns` command lists namespaces known to the system:

~~~sh
lsns
~~~

You can filter by a single process:

~~~sh
lsns -p "$$"
~~~

Access to `/proc` and namespace information may be restricted by system configuration. Not every existing namespace has an easily visible process; a namespace can be kept alive by a file descriptor or bind mount.

### 4.2. Creating a Test PID Namespace

On Linux with `util-linux`, you can create a PID namespace and remount `/proc` so the process list reflects the new namespace:

~~~sh
sudo unshare --fork --pid --mount-proc sh
~~~

Inside the new shell:

~~~sh
echo "$$"
ps -ef
readlink /proc/self/ns/pid
~~~

The new shell is typically PID 1 in the PID namespace. Depending on the environment, the command may be blocked by security policy or lack tools. Exit the shell to end the test session.

The `--mount-proc` option creates a mount namespace and mounts a `proc` filesystem matching the new PID namespace. If you only create a PID namespace while still using a `/proc` mounted from another namespace, inspection tools may show a PID list that does not match the expected view.

### 4.3. Creating a Test Network Namespace

You can create a temporary network namespace:

~~~sh
sudo unshare --net sh
~~~

Inside the new shell, view interfaces:

~~~sh
ip link
~~~

Normally only loopback is shown. Bring up loopback and inspect:

~~~sh
ip link set lo up
ip addr
~~~

This is an isolated network namespace; it has no path to the host network or the Internet yet. To connect it, additional veth, bridge, or route configuration is needed. When exiting the shell, the namespace can be freed if no process or reference holds it open.

### 4.4. Creating a Test Mount Namespace

~~~sh
sudo unshare --mount sh
~~~

In the new shell, you can view mount points:

~~~sh
findmnt
~~~

Mount changes in a properly configured namespace will only change that namespace's mount view. However, if mount propagation is set to shared, certain events can propagate to other namespaces. Therefore, never assume every mount namespace is completely private without checking its propagation configuration.

## 5. Joining Namespaces and `nsenter`

Namespaces can be referenced via file descriptors or paths in `/proc`. `unshare` creates new namespaces for a process or child processes created afterward; `nsenter` uses the kernel's `setns` mechanism so a new process joins an existing namespace, provided the caller has sufficient privileges. For a PID namespace, joining affects child processes created afterward rather than changing the calling process's own PID namespace.

For example, to run a shell using the network namespace and mount namespace of a process whose PID is stored in `$PID`:

~~~sh
sudo nsenter -t "$PID" --net --mount -- sh
~~~

To check a process's PID, mount, or network namespace, you can compare `/proc/<pid>/ns/<type>` paths or use `lsns`. `nsenter` has many options; joining user namespaces, PID namespaces, and other namespaces is subject to specific permission rules.

Do not confuse "entering a namespace view" with "owning the process." `nsenter` creates a new process with the selected namespace views; it does not turn that process into the original process or automatically grant access to every resource.

## 6. How Namespaces Work with Container Runtimes

A container runtime such as `containerd`, Docker, or a similar tool typically coordinates multiple kernel mechanisms:

1. Prepare the container's root filesystem, such as unpacking an image into filesystem layers.
2. Create or select the required namespaces such as PID, mount, network, UTS, IPC, and user.
3. Set up mount points, bind mounts, permissions, and filesystem settings.
4. Set up networking, such as creating veth pairs, attaching bridges, and configuring addresses/routes.
5. Configure cgroups to limit or measure CPU, RAM, I/O, and process counts.
6. Apply protection layers such as Linux capabilities, seccomp, and Linux Security Modules (LSM).
7. Launch the main process in the configured environment.

~~~mermaid
flowchart TD
    R["Container runtime"]
    R --> NS["Create namespaces"]
    R --> FS["Prepare root filesystem and mounts"]
    R --> CG["Configure cgroups"]
    R --> SEC["Capabilities · seccomp · LSM"]
    R --> NET["Configure network"]
    NS --> P["Launch container process"]
    FS --> P
    CG --> P
    SEC --> P
    NET --> P
~~~

This is a high-level model. Exact ordering and implementation details depend on the runtime, container configuration, and kernel version. A container may share the host network namespace, share an IPC namespace, or not create a new user namespace; do not assume every container has the exact same configuration.

## 7. How Do Namespaces Differ from Cgroups?

Namespaces and cgroups solve two different problems but are commonly used together.

| Mechanism | Primary question | Example |
|---|---|---|
| Namespace | Which objects can a process see? | PID namespace restricts the PID list; network namespace has separate network interfaces |
| Cgroups | How much of a resource may a process group use, and how is it measured? | Limiting CPU, RAM, I/O, or process count |

A container with its own PID namespace but no CPU limit can still use substantial CPU if the host has spare capacity and policy permits. Conversely, a process group with a RAM-limiting cgroup that shares the host's PID namespace still sees the shared namespace's PID list.

To understand containers fully, you must combine view isolation with resource management. Namespaces help define object visibility scope; cgroups help control resource consumption.

## 8. Namespaces and Security

Namespaces contribute to container isolation, but they are not the sole security boundary. Containers share the host kernel, so a kernel vulnerability can affect beyond a single container's scope. A misconfiguration can also expose data or grant overly broad privileges.

Commonly applied protection principles:

- **Run with least privilege:** avoid running applications as host root when unnecessary; consider user namespaces and UID/GID mapping.
- **Reduce Linux capabilities:** grant only the capabilities required by the application's functionality.
- **Use seccomp:** restrict the set of system calls a process is allowed to make.
- **Use an LSM:** apply policies such as AppArmor or SELinux depending on the system.
- **Set cgroup limits:** configure appropriate CPU, RAM, I/O, and process limits.
- **Restrict sensitive mounts:** avoid bind-mounting critical host paths into containers when unnecessary; use read-only mode when appropriate.
- **Keep the kernel and runtime updated:** reduce the risk of exploitation via known bugs.

Do not treat UID 0 inside a container as always equivalent to host root; nor should you treat UID 0 inside as always harmless. Actual privileges depend on user namespaces, capabilities, mounts, LSM, seccomp, and runtime configuration.

## 9. Common Misconceptions

**"Every container has its own kernel."** Standard containers share the host kernel. Namespaces and cgroups create an OS-level isolated environment; virtual machines are what typically run a separate guest kernel.

**"PID 1 in a container behaves identically to a normal process."** PID 1 has special semantics regarding signals and adopting orphaned processes. If the main process does not handle signals or reap child processes, the container can have shutdown issues or accumulate zombies.

**"Mount namespaces copy all data."** They create a separate mount view. Bind mounts can still reference the same content on the host; data changes can be visible in both places.

**"A network namespace automatically provides Internet access."** It isolates the network stack. Additional configuration of interfaces, routes, gateway, DNS, and NAT or appropriate network connectivity is needed.

**"The cgroup namespace limits CPU and RAM."** The cgroup namespace changes the view of the cgroup hierarchy. Resource limiting is performed by cgroups and their corresponding configurations.

**"Namespaces alone are enough for container security."** Namespaces are one layer of isolation. Security also requires least privilege, capabilities, seccomp, LSM, filesystem configuration, cgroups, and kernel updates.

## 10. How to Inspect a Running Container

When you need to understand how a container sees the system, check in sequence:

1. **PID:** which process is PID 1 inside? Does it reap child processes and handle signals?
2. **Mount:** what is the root filesystem? Are there bind mounts pointing to the host? How is mount propagation configured?
3. **Network:** does the container have its own network namespace? How are interfaces, IPs, routes, DNS, and ports configured?
4. **User:** how do UIDs/GIDs in the container map to the host? Which capabilities does the process have?
5. **IPC and UTS:** does the container share an IPC namespace with another group? What hostname is visible?
6. **Cgroups:** what limits exist on CPU, RAM, I/O, and process count? Are there signs of throttling or OOM?
7. **Security:** are seccomp, LSM, read-only mounts, and restricted privileges applied?

An observation inside a container can differ from an observation on the host without contradiction: two processes are simply viewing different namespaces. When investigating, identify the process's PID and namespaces before concluding that a network interface, mount point, or process "does not exist."

## 11. Connection to System Foundations

Namespaces demonstrate how an operating system can provide different views over the same kernel. This mechanism relies on processes and kernel data structures while interacting with:

- **Processes and threads:** each task participates in namespaces; child creation and namespace switching follow kernel rules.
- **Memory and filesystems:** mount namespaces alter the visible mount tree; the root filesystem and bind mounts determine what data appears in the container.
- **Networking:** network namespaces separate network objects; veth pairs and bridges connect namespaces together.
- **Permissions and security:** user namespaces, capabilities, seccomp, and LSM work together to control process actions.
- **Resource management:** cgroups track and limit resources that namespaces do not limit themselves.
- **Virtualization:** containers share the kernel, whereas virtual machines typically provide virtualized hardware and a separate guest kernel.

Understanding namespaces explains why a container can see its own PID 1, hostname, filesystem tree, and network configuration while running on the same kernel as other containers. This is the foundation for reading container configurations, isolating failures, and evaluating a system's isolation boundaries.

## 12. Key Takeaways

- Namespaces are a Linux kernel mechanism that separates a process group's view of certain system resources and objects.
- PID, mount, network, UTS, IPC, user, cgroup, and time namespaces manage different scopes.
- The PID namespace creates an isolated PID space; the first process is PID 1 and needs to handle signals and reap child processes.
- The mount namespace separates mount point lists; bind mounts can still share the same data with the host.
- The network namespace separates the network stack; veth pairs, bridges, and routes connect namespaces.
- The user namespace maps UIDs/GIDs; UID 0 inside is not automatically host root.
- Namespaces differ from cgroups: namespaces determine visibility, while cgroups manage and measure resource usage.
- Container runtimes combine namespaces with a root filesystem, cgroups, networking, and security mechanisms.
- Namespaces are an important isolation layer, but they do not replace other security measures.
