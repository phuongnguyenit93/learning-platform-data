# Isolation Mechanisms Using Linux Namespaces and Cgroups

## What Changes When Sharing Namespaces with the Host or Another Container

Linux namespaces create separate views for processes over resources such as PIDs, networking, mounts, IPC, hostnames, users, and cgroups. Containers are usually launched inside dedicated namespaces to reduce visibility and direct interaction with the host or other containers. However, in certain cases, an application needs to share a namespace with the host or with another container. When that happens, participating processes share a single resource space and can observe or use objects belonging to that namespace.

Namespace sharing is often used to build sidecars, monitoring tools, debug containers, or applications that need to use the host's network stack. In exchange, the isolation boundary across the shared namespace narrows. A container sharing a network namespace can share IP addresses and port space with its peer; a container sharing a PID namespace can observe the shared process tree; a container sharing a mount namespace can see the same mount tree and mount changes subject to propagation.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how images, runtimes, namespaces, and cgroups work together to package, isolate, and operate applications. Understanding the impact of sharing namespaces helps choose the right isolation level per workload, design inter-container communication, and assess risks when granting access to host resources.

### 1. What Does Sharing a Namespace Mean?

A Linux process always belongs to a namespace for each namespace-supported resource type. Multiple processes can join the same namespace. When two containers share a namespace, they see the same view for that resource type. This does not mean both containers automatically share all resources or the same filesystem.

For example:

- Sharing a **network namespace** causes processes to share interfaces, IP addresses, routing tables, sockets, and port space.
- Sharing a **PID namespace** causes processes to appear in the same PID tree and observe each other according to granted permissions.
- Sharing an **IPC namespace** lets processes access the same IPC objects belonging to that namespace, such as System V IPC and POSIX message queues.
- Sharing a **mount namespace** makes processes see the same mount tree. Mount/unmount operations can affect the view of other processes in the namespace, depending on privileges and mount propagation.
- Sharing a **UTS namespace** makes processes share the hostname and NIS domain name.

Sharing a namespace with the host means the container joins the namespace used by host processes for that resource type. Sharing with another container means the new container joins an existing namespace of the target container. A container can use the host namespace for networking while keeping its own PID namespace; options are configured independently per namespace type.

Conceptual diagram:

```mermaid
flowchart TB
    K[Linux kernel]
    K --> H[Host namespace]
    K --> N[Dedicated namespace of container A]
    N --> A[Container A]
    A --> B[Container B joins A's namespace]
    H --> C[Container C joins host namespace]
```

Container B and A see the same namespace for the shared resource type. Container C uses the host namespace for that resource type. Any unshared namespaces of B and C can remain independent.

### 2. Impact by Namespace Type

| Namespace | When Shared with Host | When Shared with Another Container | Key Impacts to Consider |
|---|---|---|---|
| PID | Container sees the host's process tree within the joined PID namespace | Containers see each other's processes in the same PID tree | Process observation, signals, `/proc` access, debugging, and process info exposure risk |
| Network | Uses the host network stack: interfaces, IPs, routes, sockets, and port space | Shares IPs, interfaces, and port space with the peer container | Port conflicts, route/interface changes, shared localhost, and weakened network boundary |
| IPC | Can access IPC objects in the host namespace | Can share shared memory, semaphores, and message queues | IPC data leakage, object name collisions, and mutual interference |
| Mount | Sees the host mount tree; mount events may propagate depending on propagation | Sees the same mount tree as the peer container | Filesystem access, mount/unmount affecting other processes, and host impact risk |
| UTS | Uses the host's hostname and domain name | Shares hostname/domain name with the peer container | Changing hostname can affect all processes in the same namespace |
| User | Uses the host's UID/GID mapping instead of a separate user namespace mapping | Shares the same ID mapping with the target namespace | Root privileges inside may correspond to privileged host IDs if unmapped |
| Cgroup | Sees cgroup hierarchy from the host's namespace view | Sees the cgroup view of the shared namespace | Exposes resource hierarchy details; sharing view does not automatically grant cgroup admin rights |
| Time | Uses the clock view of the joined namespace | Can share time offsets configured in the namespace | Changing clock view can affect clock-sensitive applications |

Actual impact also depends on user IDs, Linux capabilities, filesystem permissions, LSMs, seccomp, runtime settings, and kernel version. Seeing a process or mount does not automatically imply permission to read, modify, or terminate it. However, sharing namespaces generally expands visibility and interaction scope, so it must be evaluated alongside additional privileges.

### 3. Sharing the PID Namespace

A PID namespace creates a process identifier space. When a container has its own PID namespace, the first process usually sees itself as PID 1 and the internal process tree is separated from the host. If it uses the host's PID namespace, container processes appear in the host's PID tree and can see more host processes via `/proc`.

With Docker, you can use:

```bash
# Join the host's PID namespace
docker run --rm --pid=host alpine ps -ef

# Join a running container's PID namespace
docker run --rm --pid=container:app-main alpine ps -ef
```

The second command assumes container `app-main` exists and the runtime supports PID namespace sharing via Docker syntax. The new container can see `app-main`'s processes and vice versa within the shared namespace.

**Benefits:** monitoring or debugging tools can inspect workload processes without running in the same filesystem. A companion container can check process status, collect telemetry, or assist diagnostics.

**Trade-offs:** process information can contain program names, command lines, states, and sensitive metadata. Sufficiently privileged processes can send signals to other processes; that capability still depends on UID/GID, capabilities such as `CAP_KILL`, permission check rules, and kernel protections. When using the host PID namespace, tools in the container can affect host processes if granted suitable privileges.

An important note is that PID 1 has special signal-handling and child-reaping behaviors. When multiple containers share a PID namespace, clarify which process serves as init and how child processes are reaped. Do not assume each container has an independent PID 1 when they share one namespace.

In Kubernetes, `shareProcessNamespace: true` at the Pod level allows containers in the Pod to share a PID namespace per platform settings. This helps monitoring or debugging sidecars, yet increases cross-container visibility. Unless this option is enabled, do not assume containers in a Pod see the same PID tree.

### 4. Sharing the Network Namespace

A network namespace isolates a process's network stack: network devices, IP addresses, routing tables, per-namespace firewalls, sockets, and port space. When a container uses the host network namespace, it directly uses the host machine's network stack. The container does not get a separate bridge-style `eth0` interface; the IP addresses and ports used are those of the host.

```bash
# Run a container in the host's network namespace (Linux)
docker run --rm --network host nginx:alpine

# Run a container sharing another container's network namespace
docker run --rm --network container:app-main alpine ip addr
```

With `--network host`, if the application listens on port 8080, that port opens on the host's network stack. Standard bridge-style `-p` port mappings are unnecessary; port publishing does not apply the way it does when a container has its own network namespace. If another host process already holds that port, the containerized application may fail to bind.

When using `--network container:app-main`, both containers share the IP, interfaces, routes, and port space of `app-main`'s namespace. They can communicate over `localhost`, fitting sidecar proxies, agents, or helper processes needing direct access to the main application. Both must coordinate port assignments to avoid conflicts.

**Benefits:** host networking can bypass an intermediate network layer for workloads needing raw throughput or direct host interface access. Sharing a network namespace between containers lets sidecars use localhost, avoids separate network plumbing, and suits processes forming a single service unit.

**Trade-offs:** a host-networked container loses its separate IP boundary, can reach services listening on host loopback per network policy, and can open ports directly on the host. Sharing a network namespace with another container means a fault or misconfiguration in one process can affect all processes in that namespace, such as altering routes, interfaces, or port bindings. Network policies and firewalls must be designed around the shared namespace rather than assuming each container has a distinct IP.

### 5. Sharing the IPC Namespace

An IPC namespace isolates certain inter-process communication mechanisms. On Linux, this scope covers System V IPC identifiers and POSIX message queues; shared memory segments, semaphores, and message queues created in the namespace can be accessed by other processes in the same namespace if permissions allow.

Docker provides modes such as:

```bash
# Use the host's IPC namespace
docker run --rm --ipc=host alpine ipcs -a

# Use another container's IPC namespace
docker run --rm --ipc=container:app-main alpine ipcs -a
```

Sharing IPC helps when applications are built to exchange data via shared memory or semaphores across processes in multiple containers. Data-intensive workloads may use shared memory to avoid repeated data copying.

Risks include reading or modifying IPC data when permissions allow, object name collisions, shared IPC resource exhaustion, and affecting other applications' stability. When using host IPC, container processes can see IPC objects of host workloads. Enable only with a clear requirement and proper IPC permission controls.

### 6. Sharing the UTS Namespace

A UTS namespace isolates the hostname and NIS domain name. By default, a container can be assigned its own hostname. If a container joins the host's UTS namespace, it shares the hostname/domain name with the host. Any hostname change performed by a sufficiently privileged process in that namespace is seen by all processes sharing the namespace.

Docker supports host UTS mode:

```bash
docker run --rm --uts=host alpine hostname
```

This can be useful for management tools needing to read the host's true hostname. Most applications do not need to share the UTS namespace. If a workload holds `CAP_SYS_ADMIN` or sufficient privileges to modify UTS, it can alter the hostname seen by host processes in the same namespace. Therefore, do not grant privileges to change UTS if the container only needs to read metadata.

### 7. Sharing the User Namespace

A user namespace maps UIDs/GIDs inside the namespace to UIDs/GIDs on the host. A process can see UID 0 inside the user namespace while mapping to an unprivileged UID on the host. This enables rootless containers and limits impact if a process is compromised.

If a container joins the host's user namespace or disables daemon user namespace remapping, IDs used by processes can correspond directly to host IDs. In that case, UID 0 inside the container can be real root on the host if the process also holds matching privileges/capabilities. Exact privilege levels depend on rootful vs. rootless daemon mode, mappings, and granted capabilities.

Docker example when the daemon enables user namespace remapping:

```bash
# Use the daemon's default user namespace mapping
docker run --rm alpine id

# Request the container to use the host's user namespace instead of default mapping
docker run --rm --userns=host alpine id
```

`--userns=host` overrides user namespace mapping according to Docker configuration; exact behavior depends on the daemon and engine version. Do not use this option merely to avoid fixing file permissions. Check UID/GID mappings, volume permissions, and host process privileges before deploying.

### 8. Sharing the Cgroup Namespace

A cgroup namespace controls a process's view of the cgroup hierarchy. In a private namespace, cgroup paths seen by processes are normally presented relative to the container's cgroup root. When using the host's cgroup namespace, processes can see the cgroup tree from the host perspective.

```bash
# Use the host's cgroup namespace on supported platforms
docker run --rm --cgroupns=host alpine cat /proc/self/cgroup

# Use a private cgroup namespace (if supported by runtime/daemon)
docker run --rm --cgroupns=private alpine cat /proc/self/cgroup
```

A cgroup namespace primarily changes how the cgroup hierarchy is viewed; it does not grant permission to control all cgroups and does not replace resource limits. CPU, memory, PIDs, and I/O remain governed by cgroups and runtime configuration. Sharing the host view can make details about other workloads easier to observe. Operations modifying cgroups still require appropriate permissions, delegation, and kernel settings.

### 9. Sharing the Mount Namespace

When processes participate in the same mount namespace, they see the same mount tree at that point in time. Mount or unmount operations executed by one process can affect the view of remaining processes in the namespace. The ability to execute these operations depends on permissions, capabilities, user namespaces, mount options, and filesystem state.

Sharing the host's mount namespace carries high risk because container processes can see more host paths. If a process holds `CAP_SYS_ADMIN` along with matching kernel conditions, it can mount or alter the mount tree inside the shared namespace. Such changes can impact host services and other containers sharing that namespace.

Sharing a mount namespace with another container is occasionally used in custom workload managers or runtimes. However, the Docker CLI does not expose a `--mount=container:...` flag analogous to `--network=container:...` for general use; joining a mount namespace depends on the runtime, OCI bundle, and management tools. In the OCI Runtime Specification, the `linux.namespaces` section can specify a `path` to an existing namespace for the runtime to join, if permitted by the runtime and configuration.

Example illustrating the OCI configuration concept (showing only the namespace snippet, not a complete `config.json`):

```json
{
  "linux": {
    "namespaces": [
      {
        "type": "mount",
        "path": "/proc/1234/ns/mnt"
      }
    ]
  }
}
```

The `/proc/1234/ns/mnt` path is illustrative; replace it with a valid target namespace and ensure the process invoking the runtime has permission to join. When sharing a mount namespace, account for mount propagation, write permissions, and sensitive mounted filesystems.

### 10. Comparing Sharing with the Host vs. Sharing Between Containers

| Aspect | Sharing with the Host | Sharing with Another Container |
|---|---|---|
| Resource scope | Shares resources belonging to the host namespace | Shares resources belonging to the target container's namespace |
| Exposure surface | Can expand observation/interaction to host workloads and resources | Focused on the related group of containers |
| Common use cases | Host networking, host monitoring/debugging tools, admin agents | Sidecar proxies, monitoring agents, apps sharing network/PID/IPC |
| Key risks | Direct impact on the host if privileges are broad enough | Bugs or unsafe behavior in one container can affect peer containers in the namespace |
| Mitigation | Enable only necessary namespaces; restrict capabilities and host privileges | Limit participating containers, enforce least privilege, and coordinate lifecycles |

No single sharing mode suits every workload. Choose based on specific application requirements and evaluate impact per namespace rather than using host mode broadly for convenience.

### 11. Example: Sidecar Sharing a Network Namespace

A web service can run in container `web`, while a sidecar proxy or agent runs in container `metrics-agent`. The sidecar needs to call the application's internal endpoint over `localhost`, or inspect the application's sockets. Both containers can share a network namespace:

```bash
# Launch the application container with its own network namespace
docker run -d --name web nginx:alpine

# Launch the sidecar inside container web's network namespace
docker run --rm --name metrics-agent \
  --network container:web \
  alpine sh -c 'ip addr; sleep 300'
```

In this example, `metrics-agent` shares the IP address and port space with `web`. It can connect to services listening on `localhost` inside that namespace. If the sidecar attempts to bind the same port Nginx is already using, the operation fails with a port conflict.

Both containers still keep separate filesystems. If the sidecar needs to read `web`'s config files or logs, grant an appropriate volume or bind mount. Sharing a network namespace does not automatically share filesystems, PIDs, or IPC namespaces. If process observation is required, configure PID namespace sharing separately and assess the corresponding risks.

### 12. Questions to Ask Before Sharing a Namespace

1. **Which exact resource does the application need to share?** Does it only need localhost, process visibility, shared memory, or mount tree access?
2. **Who is it sharing with?** The host hosts many critical workloads; does the target container have a clear lifecycle and owner?
3. **What privileges are granted to the process?** Check UID/GID, capabilities, `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_SYS_PTRACE`, socket rights, and LSMs.
4. **Can it be replaced by an explicit communication channel?** Unix sockets, TCP, volumes, log collectors, or metrics endpoints can reduce the need to share namespaces.
5. **Who is responsible when the shared namespace malfunctions?** Can one process occupy a port, alter routes, exhaust IPC, or terminate another process?
6. **Can changes be audited?** Ensure logs, audits, metrics, and runbooks identify which container modified a shared resource.
7. **Is behavior stable across restarts/recreations?** The target namespace must exist before joining containers start; define startup ordering and handling if the owner container stops.

### 13. Security and Operational Principles

- Keep namespaces isolated by default; share only the namespace types an application truly needs.
- Prefer sharing among containers sharing the same purpose and trust boundary rather than joining host namespaces.
- Do not grant `--privileged` or `CAP_SYS_ADMIN` merely to work around a minor namespace sharing need; grant the minimal capability if needed.
- For host networking, control port bindings, firewalls, and host services reachable by the container.
- For host PIDs, evaluate exposed process metadata, signal-sending privileges, and `/proc` access.
- For IPC, control permissions on shared memory/semaphore objects and avoid leaving sensitive data around longer than necessary.
- For mounts, restrict bind mounts, prefer read-only, and configure propagation deliberately.
- For user namespaces, verify UID/GID mappings on the host and data access rights.
- For cgroup namespaces, distinguish the cgroup view from cgroup management rights and actual resource limits.
- Document shared namespaces in deployment configs, review changes, and test restart behavior.

Namespace sharing is a useful architectural tool when multiple processes need to coordinate on the same kernel resource. It also alters a container's isolation boundary. By clearly understanding which resources are shared, the observation scope, permitted actions, and how container lifecycles depend on one another, teams can build effective sidecars and administrative tools while preserving appropriate isolation for the host and workloads.
