# Namespaces and Isolated Scopes in Linux

In Docker, a container typically runs as normal Linux processes while seeing a **separate scope of resources**: its own process list, network interfaces, hostname, filesystem mount points, and certain other objects. The mechanism creating these views is **Linux namespaces**. Understanding namespaces explains why two containers can both use port 80, why PID 1 inside a container is not necessarily PID 1 on the host, and why sharing namespaces with the host changes isolation boundaries.

This lesson belongs to the **Docker Architecture** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. The focus is on the scopes isolated by the Linux kernel, how Docker Engine uses them, and how to inspect them in operations. These concepts form the foundation for further topics on images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource control, and supply chain security.

## 1. What Is a Namespace and What Problem Does It Solve?

A **namespace** is a Linux kernel mechanism that makes a group of processes see a different set of objects or resource identifiers than the rest of the processes. When a process is inside its own *network namespace*, it can see separate network interfaces and routing tables; when inside its own *PID namespace*, it sees a separate process numbering system.

Imagine two applications running on one host. If both see all processes, network configurations, and mounts, one application could accidentally affect the other's resources. Namespaces partition the **visibility and naming of resources** for each group of processes. Depending on the namespace type and other authorization mechanisms, actions across this boundary can be restricted.

A container does not correspond to a single namespace. A container process may simultaneously belong to namespaces of types `mnt`, `pid`, `net`, `uts`, `ipc`, `user`, `cgroup`, and `time`. Not all of them are always newly created for every container; some can be shared with the host or another container depending on configuration and runtime environment.

```mermaid
flowchart TB
    K["Shared Linux kernel"]
    subgraph A["Container A: process group"]
        AP["PID namespace A"]
        AN["Network namespace A"]
        AM["Mount namespace A"]
    end
    subgraph B["Container B: process group"]
        BP["PID namespace B"]
        BN["Network namespace B"]
        BM["Mount namespace B"]
    end
    K --- A
    K --- B
    S["Intentionally shared resources: network, bind mounts, volumes, kernel"]
    A --- S
    B --- S
```

The diagram only illustrates three typical namespace types. Processes still share a single Linux kernel and can share resources when configured to allow it. **A namespace is not a virtual machine with its own kernel**, nor does it automatically create all necessary security controls.

### Three Easily Confused Concepts

| Concept | Primary Effect | Example |
| --- | --- | --- |
| **Namespaces** | Isolates or virtualizes the scope of resources visible to processes | A container only sees PIDs within its PID namespace |
| **Cgroups** | Accounts for, schedules, and can limit compute resources | Capping memory or CPU for a group of processes |
| **Privileges and protection mechanisms** | Governs which operations are permitted | Linux capabilities, seccomp, AppArmor/SELinux, file permissions |

For instance, a **network namespace** gives a container a separate set of interfaces and ports; it does not automatically set network bandwidth limits or block all outbound connections. A **cgroup namespace** alters how cgroup hierarchy paths appear; it is not the mechanism directly enforcing CPU/RAM limits.

## 2. Eight Main Namespace Types in Linux

| Type | Common Name in `/proc/.../ns` | Isolated Scope | What It Does Not Automatically Guarantee |
| --- | --- | --- | --- |
| Mount | `mnt` | Set of filesystem mount points and mount view | Data on shared filesystems can still be shared |
| PID | `pid` | Process ID number space and process visibility | No separate kernel; processes in an ancestor namespace can view child namespaces |
| Network | `net` | Network interfaces, IP addresses, routes, ports, many network settings | Does not block external network access by default |
| UTS | `uts` | Hostname and NIS domain name | Does not isolate IP addresses or DNS |
| IPC | `ipc` | Certain inter-process communication objects | Does not prevent communication over network sockets or shared files |
| User | `user` | UID/GID mapping and scope of capabilities | Does not automatically make every container process unprivileged |
| Cgroup | `cgroup` | View of the cgroup directory hierarchy | Does not automatically set CPU or memory limits |
| Time | `time` | Offset for certain monotonic/boottime clocks | Does not provide an independent real-time wall clock |

Namespace types were added across different Linux kernel versions; for example, the time namespace arrived later than the foundational ones. Thus, the visible list and availability depend on kernel version, system policy, and the container runtime.

### 2.1. Mount Namespace: Each Group Has Its Own Filesystem View

The mount namespace isolates the mount table and where mounts appear in the directory tree. Containers usually have a **root filesystem** prepared from image layers and other mounts, so `/` inside the container differs from `/` on the host.

For example, an application inside a container reads `/app/config.yaml`. That path might point to a file baked into the image, or to a host file attached via bind mount; looking at the path name alone is not enough to tell where the data is stored.

```bash
# Observe mounts inside a running container named "app"
docker exec app cat /proc/self/mountinfo

# View mount configurations attached by Docker to the container
docker inspect --format '{{json .Mounts}}' app
```

These two commands are inspection examples assuming a container named `app` exists. `/proc/self/mountinfo` describes the mount view of the process executing the command. `docker inspect` shows mounts declared by Docker, but does not replace the kernel's complete mount state.

**Key distinction:** the namespace isolates the **mount table**, while read/write permissions depend on the filesystem, UID/GID, file permissions, LSMs, and mount type. Two containers can mount the same volume and see the same data even though their mount namespaces differ. Conversely, an isolated directory inside a container's writable layer is normally not shared automatically. *Mount propagation* modes can also allow certain mount changes to propagate across configured boundaries.

### 2.2. PID Namespace: Process IDs and Process Lists

A PID namespace creates an isolated process numbering space. The first process of a new PID namespace carries **PID 1 within that namespace**, yet holds a different PID when observed from an ancestor namespace, such as the Linux host's namespace.

```text
Linux host view:              Container A view:
PID 2057  → app process       PID 1 → app process
PID 2091  → helper process    PID 7 → helper process
```

PID numbers are illustrative. One PID namespace can be nested inside another. Processes in an ancestor namespace can inspect child namespace processes given sufficient privileges, while processes in a child namespace cannot simply use PIDs to see every process in the ancestor.

PID 1 has a special role in container lifecycle: it is the initial process of the PID namespace and must handle signals and reap terminated child processes to avoid zombies. If an application is unsuitable as PID 1, depending on the case, a small init can be used, such as `docker run --init`. When PID 1 exits, other processes in the same PID namespace may be terminated by the kernel as that namespace shuts down.

Do not treat the PID namespace as the sole tool protecting processes: actual visibility and interaction still depend on privileges and configuration. When run with `--pid=host`, the container shares the Linux host's PID namespace, dramatically changing process visibility.

### 2.3. Network Namespace: Addresses, Ports, and Routing

Each network namespace has its own view of network interfaces, IP addresses, routing tables, ports, and much of the network state. Hence two independent containers can each have a process listening on **their own port 80** without colliding.

```text
Host: 127.0.0.1:8080 ──(Docker port publish)──> Container A: 0.0.0.0:80
Host: 127.0.0.1:8081 ──(Docker port publish)──> Container B: 0.0.0.0:80
```

Docker typically connects a container's network namespace to a bridge network via a `veth` virtual interface pair, while configuring routing and forwarding/NAT or proxying depending on the platform. Publishing ports to the host with `-p` is an explicit extra step; it does not happen automatically just because an app listens on port 80 inside the container.

**Distinguish Docker network from network namespace:** two containers attached to the same Docker bridge network still typically live in **two separate network namespaces**, each with its own IP. They communicate across virtual networking infrastructure. Only under special configurations like `--network container:<name>` do they share a single network namespace.

With `--network host` on Linux, container processes use the host's network namespace, so there is no isolated port space. The `-p` option loses its bridge-mode port-publishing meaning. Specific behavior on Docker Desktop may differ due to the Linux VM layer and network compatibility features.

### 2.4. UTS Namespace: Independent Hostname

The UTS namespace isolates the hostname and NIS domain name. When launched:

```bash
docker run --rm --hostname web-a alpine:3.20 hostname
docker run --rm --hostname web-b alpine:3.20 hostname
```

Expected output is `web-a` and `web-b` respectively. Changing the hostname inside a container does not change the Linux host's hostname if the processes are in an isolated UTS namespace with appropriate permissions.

**Hostname is not an IP address or DNS name.** Two containers having distinct hostnames does not mean they are configured to discover each other via DNS. Name resolution between services belongs to Docker/Compose networking and DNS configuration.

### 2.5. IPC Namespace: Inter-Process Communication Objects

The IPC namespace isolates **System V IPC** objects such as message queues, semaphores, shared-memory identifiers, and namespace-aware POSIX message queues. This prevents IPC identifier collisions across application groups.

Not all inter-process communication mechanisms are isolated by the IPC namespace. For example, two containers can communicate over TCP if networking permits, or both read a file/object mounted into both containers. With POSIX shared memory and named semaphores, the path and mount at `/dev/shm` also matter; the mount namespace, `/dev/shm` size configuration, and access permissions remain effective.

Docker offers IPC modes such as private namespace, using the host namespace (`--ipc=host`), or sharing with another container when supported by the runtime. Only share when the application has a specific communication requirement and the scope of visible data is understood.

### 2.6. User Namespace: Identity and Privilege Mapping

In a user namespace, UID/GID inside can be **mapped** to different UID/GID values in the outer namespace. An illustrative example:

```text
Inside user namespace: UID 0      → On host: UID 100000
Inside user namespace: UID 1      → On host: UID 100001
Inside user namespace: UID 1000   → On host: UID 101000
```

Actual mappings depend on configuration, and not every Docker Engine enables a mapping like this by default. A process can hold `CAP_SYS_ADMIN` inside **its own user namespace** without possessing equivalent capability in the host's initial user namespace. This reduces the blast radius of privileges across many operations; however, permissions on files, devices, kernel interfaces, and associated namespaces must still be evaluated.

Inspect a process's identity map:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Inside a container, you can run `docker exec <container-name> cat /proc/self/uid_map`. If containers show the same mapping or the same user namespace inode, do not assume Docker is broken: with Docker Engine running privileged in standard configuration, per-container user namespaces are **not necessarily enabled**. *userns-remap* and *rootless Docker* modes have different user namespace, permission, and operational models.

Furthermore, running an app with `--user 10001:10001` only selects the UID/GID for the process; this operation **does not create a new user namespace**. In operations, combine a non-root user, minimal capabilities, and user namespaces when appropriate.

### 2.7. Cgroup Namespace: View of the Cgroup Hierarchy

The cgroup namespace alters how a process perceives its root location in the cgroup tree, such as the paths shown in `/proc/self/cgroup`. It avoids exposing or relying excessively on the outer cgroup structure.

```bash
cat /proc/self/cgroup
```

Points to distinguish:

- **Cgroup namespace** determines the view of the cgroup tree.
- **Cgroup controllers** perform actual resource tracking and enforcement, such as CPU and memory.
- Options like `docker run --memory 256m ...` configure limits through the kernel's cgroup mechanism; the namespace is not that limiter.

Cgroup v1 and cgroup v2 differ in hierarchy organization and control interfaces. The ability to apply limits also depends on permissions and whether the host delegates controllers to the runtime.

### 2.8. Time Namespace: Offsets for Certain Clocks

The time namespace allows applying offsets to clocks such as `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME` within the relevant namespace, assisting scenarios such as process checkpoint/restore.

It **does not provide a separate `CLOCK_REALTIME`** to arbitrarily set calendar wall-clock time per container. Do not infer that each Docker container has an independent calendar time by default, or assume Docker CLI has standard options for adjusting time namespaces.

When diagnosing clock skew between host and container, check the clock of the Linux environment actually running Docker, timezone settings, how the application formats time, and time synchronization services. Different timezones do not imply different kernel time namespaces.

## 3. How Does Docker Engine Use Namespaces?

The Docker CLI sends requests through the Docker Engine API; the daemon coordinates with runtime components such as `containerd` and the OCI runtime to prepare the root filesystem, namespaces, cgroups, and process configuration. Creating or switching namespaces is handled by kernel mechanisms like `clone`/`clone3`, `unshare`, and `setns`, depending on the runtime and execution path.

```mermaid
flowchart LR
    CLI["docker run"] --> D["Docker Engine"]
    D --> RT["containerd / OCI runtime"]
    RT --> NS["Linux namespaces"]
    RT --> CG["Cgroups"]
    RT --> FS["Root filesystem and mounts"]
    NS --> P["Application process"]
    CG --> P
    FS --> P
```

From the user's side, `docker run` does more than "put a program in another folder." It creates a runtime configuration comprising appropriate processes, namespaces, resources, and mounts. Whether namespaces are newly created or shared can vary by Docker Engine, runtime, launch flags, and host policies.

| Docker Option | Effect to Understand |
| --- | --- |
| `--hostname app-1` | Sets the hostname inside the UTS namespace used by the container |
| `--network bridge` or a user-defined network | Container usually gets its own network namespace, connected to the Docker network |
| `--network host` | Shares the Linux host's network namespace |
| `--network container:app-1` | Shares the network namespace of container `app-1` |
| `--pid host` | Shares the Linux host's PID namespace |
| `--ipc host` | Shares the Linux host's IPC namespace |
| `--userns host` | Requests using the host's user namespace in supported configurations |
| `--cgroupns host` | Uses the host's cgroup namespace view when supported by the runtime |

These options represent only what is needed for this lesson, not an exhaustive list. On Docker Desktop for macOS/Windows, Linux containers generally run inside a Linux VM; "host namespace" in Linux mechanisms refers to that Linux environment and may receive additional integration behavior from Docker Desktop.

### A Namespace Can Be Shared Intentionally

When running two services on the same user-defined Docker network, they do **not** share a network namespace: each service usually has its own interface/IP and reaches the other over the virtual network.

By contrast, configuring `--network container:...` causes two containers to share one network namespace, thus sharing interfaces, addresses, and ports. If both processes attempt to listen on the same IP/port with the same protocol without socket sharing support, a port conflict occurs. This relationship commonly appears in sidecar patterns that need to share a network stack.

Compose also supports service-level networking options, where `network_mode` can alter network namespace usage. For typical application services, Compose networks and service-name DNS are the standard communication approach; sharing a network namespace is not required for services to call one another.

## 4. Observing Namespaces on Linux

The kernel represents a process's namespaces via symlinks in `/proc/<PID>/ns/`. Reading a link typically reveals a string like:

```text
net:[4026533120]
pid:[4026533117]
mnt:[4026533114]
```

These numbers are illustrative. On the **same kernel**, if two processes have links of the same namespace type pointing to the same inode identifier, they reference the same namespace object. That number is not a PID, is not persistent across new runs, and should not be compared across two different hosts.

Read namespaces of your current Linux shell:

```bash
ls -l /proc/self/ns
readlink /proc/self/ns/net
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
```

Also, inspect namespaces of a specific process:

```bash
# Replace 12345 with an actual PID on the Linux host
ls -l /proc/12345/ns
```

Note: Docker Desktop runs Linux containers inside a Linux VM environment. The PID reported by Docker for a container process may not correspond to PIDs visible in `/proc` on a macOS/Windows host. For namespace inode inspection exercises, using `docker exec` to run commands inside the container is easier to reproduce.

### Hands-On: Namespace Isolation and Intentional Sharing

**Prerequisites:** Docker Engine or Docker Desktop ready; terminal with permission to run `docker`; ability to pull `alpine:3.20`. Examples use short-lived containers only. Commands use fixed names `ns-a`, `ns-b`, and `ns-shared`; if those names are already taken, choose other names or clean up only test containers you own.

**Step 1 — Create two independent containers.**

```bash
docker run -d --name ns-a --hostname node-a alpine:3.20 sleep 600
docker run -d --name ns-b --hostname node-b alpine:3.20 sleep 600
```

**Step 2 — Observe hostnames and namespaces from inside.**

```bash
docker exec ns-a hostname
docker exec ns-b hostname

docker exec ns-a readlink /proc/self/ns/uts
docker exec ns-b readlink /proc/self/ns/uts

docker exec ns-a readlink /proc/self/ns/pid
docker exec ns-b readlink /proc/self/ns/pid

docker exec ns-a readlink /proc/self/ns/net
docker exec ns-b readlink /proc/self/ns/net
```

Expected result: hostnames are `node-a`/`node-b`; the `uts`, `pid`, and `net` namespace identifiers of the two containers are usually **different** in default Docker mode. You can inspect PID 1 processes:

```bash
docker exec ns-a ps
docker exec ns-b ps
```

In each container, `sleep` is typically PID 1; the `ps` command invoked via `docker exec` gets its own PID. PIDs displayed inside do not necessarily match PIDs on the Linux host.

**Step 3 — Create a third container sharing `ns-a`'s network namespace.**

```bash
docker run -d --name ns-shared --network container:ns-a alpine:3.20 sleep 600

docker exec ns-a readlink /proc/self/ns/net
docker exec ns-shared readlink /proc/self/ns/net

docker exec ns-a readlink /proc/self/ns/pid
docker exec ns-shared readlink /proc/self/ns/pid
```

Expected result: both `net:[...]` values are **identical** because the two containers share the network namespace. The `pid:[...]` values are typically **different**, illustrating that sharing one namespace type does not mean sharing all namespaces.

**Step 4 — Check user namespaces and clean up.**

```bash
docker exec ns-a cat /proc/self/uid_map
docker exec ns-b cat /proc/self/uid_map

docker rm -f ns-shared ns-b ns-a
```

The `uid_map` values may match; this is normal when Docker does not use a separate user namespace per container. With rootless Docker or remap configurations, the mapping contents may differ. These examples let you observe *actual state* rather than guessing from container names.

## 5. Common Misconceptions When Diagnosing Docker

| Observation | Common Explanation | How to Verify |
| --- | --- | --- |
| Two containers both use port 80 without conflict | Separate network namespaces; conflicts occur only on truly shared network resources | Compare `/proc/self/ns/net` and `-p` settings |
| Two containers reach each other yet have different `net:[...]` | Both sit on a Docker network, communicating over the virtual network | Check `docker network inspect`, Compose config, and DNS |
| App is PID 1 inside container while host shows a different PID | PID namespace maps PID numbers by scope | Compare `docker exec ... ps` with `docker inspect --format '{{.State.Pid}}' ...` on the Linux Engine host |
| Changing hostname does not change DNS name | UTS hostname differs from DNS name or network alias | Check `hostname`, Docker network, and name resolution config |
| Removing container leaves files in volume intact | Mount namespace differs from lifecycle and data storage location | Inspect mounts via `docker inspect` and volume list |
| Running as UID 0 yet bind-mounted file reports "permission denied" | File permissions, user namespace mapping, or LSM mismatch | Check `id`, `uid_map`, host file permissions, LSM policies |
| Sees fewer cgroup paths yet still hits RAM limit | Cgroup namespace only alters view; controllers still enforce limits | Check `docker inspect`, `docker stats`, and corresponding cgroups |
| Container reports different time despite sharing kernel | Timezone/time formatting, Linux VM clock, or app config | Compare timezone, epoch, and time sync source |

When checking via `docker inspect`, remember it reflects the **configuration recorded by Docker**. For the actual namespace state of running processes, `/proc/<PID>/ns` on the right Linux kernel provides more direct evidence.

## 6. Security Limitations of Namespaces

Namespaces reduce the resources visible to a process, but **do not replace authorization mechanisms and security policies**. A container with its own mount namespace can still modify host data if a sensitive directory is bind-mounted with write permissions. A container with its own network namespace can still make outbound network connections if routes and firewalls permit.

Boundaries that must be evaluated together:

1. **Namespaces:** which resources are isolated, and which types are shared with the host or other containers?
2. **UID/GID and capabilities:** under which identity and privileges does the process execute, and is user namespace/remapping enabled?
3. **Cgroups:** are CPU, memory, process count, and controller-supported resources capped?
4. **Seccomp and LSM:** which syscalls and resource actions are restricted by policy?
5. **Mounts and devices:** does the app have write access to the root filesystem, bind mounts, volumes, or access to any devices?
6. **Network policy:** where is the app allowed to connect, and must ports be published to the host?

Example of a reduced-privilege configuration for **a compatible application**, when applied in operations:

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 256m \
  --pids-limit 100 \
  alpine:3.20 true
```

The example runs `true` to illustrate the flags; real applications may require temporary writable mounts, specific capabilities, or other permissions and must be tested accordingly. `--read-only` relates to the root filesystem, `--cap-drop` drops capabilities, `no-new-privileges` restricts privilege escalation via program execution, while `--memory` and `--pids-limit` use appropriate host resource controls. They have distinct responsibilities and are not variants of namespaces.

Be especially cautious with `--privileged`, host namespace sharing modes like `--pid=host` and `--network=host`, sensitive bind mounts, and the Docker socket. These options can expand host interaction capabilities, so use them only for specific technical reasons. When strong boundaries are needed between mutually untrusted workloads, evaluate adding a VM layer, sandbox, or appropriate isolation solution.

## 7. Knowledge Self-Check

1. How do namespaces and cgroups differ in purpose? Why are namespaces alone insufficient to limit memory?
2. Two containers both have processes listening on port 80. What condition prevents them from conflicting, and in what case do they conflict?
3. Why does a process have PID 1 inside a container yet a different PID when viewed on the Linux host?
4. If the same directory is bind-mounted into two containers with separate mount namespaces, is the data necessarily separated?
5. Why does `--user 10001` not equate to enabling a user namespace? What does `uid_map` help observe?
6. If two containers share the same `net:[...]` identifier but have different `pid:[...]` identifiers, what can you conclude?
7. Why are different hostnames not enough to prove two services can discover each other via DNS?
8. Is the cgroup namespace the feature that directly enforces `--memory`? Which mechanism handles that?
9. Does the time namespace turn `CLOCK_REALTIME` into an independent calendar clock per container?
10. What risks arise when a container uses `--privileged` or shares host namespaces?

**Remember:** Linux namespaces organize **resource visibility scopes** for processes. Docker combines multiple namespaces with a root filesystem, cgroups, authorization controls, and runtime configuration to build the container environment. When designing or debugging, determine **which namespace types are isolated and which are shared**, then inspect actual permissions and network/storage mechanisms rather than assuming every container is completely isolated.
