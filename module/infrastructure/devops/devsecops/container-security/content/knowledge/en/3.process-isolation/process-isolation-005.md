# IPC, UTS, and Cgroup Namespaces

## 1. Why Do We Need to Understand These Three Namespaces?

A Linux container does not own its own kernel. Processes inside a container share the kernel with other processes on the host, yet the kernel can present them with **different views of system resources** through *namespaces*. Thus, two containers can run the same application without necessarily seeing the same hostname, the same inter-process communication objects, or the same cgroup paths.

In the **Process Isolation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, three namespaces to distinguish are:

- **IPC namespace:** isolates certain inter-process communication mechanisms.
- **UTS namespace:** isolates the hostname and NIS domain name seen by processes.
- **Cgroup namespace:** isolates *the visible path and relative root of the cgroup hierarchy*, without imposing CPU/RAM limits on its own.

Understanding these three mechanisms accurately helps DevSecOps teams assess attack surfaces when designing images, configuring Kubernetes runtimes/Pods, restricting Linux privileges, protecting secrets, monitoring processes, and responding to incidents. They complement PID, mount, network, and user namespaces, as well as Linux capabilities, seccomp, AppArmor/SELinux, and **cgroups**.

### Learning Objectives

After studying this lesson, you will be able to:

1. Explain which resources are isolated by IPC, UTS, and cgroup namespaces.
2. Distinguish IPC namespaces from mount/network namespaces, UTS hostnames from DNS, and cgroup namespaces from cgroup controllers.
3. Read `/proc/<pid>/ns/*` links, interpret namespace inodes, and inspect Docker configurations.
4. Use Docker and Kubernetes to observe differences between isolated containers and containers sharing a Pod.
5. Propose risk-reduction measures for `hostIPC`, UTS sharing, cgroupfs, and privileged configurations.
6. Diagnose common errors involving shared memory, hostnames, CPU/memory limits, and cgroup metadata.

## 2. A Namespace Is a Visibility Boundary, Not a Virtual Machine

Linux namespaces wrap a class of system resources so that processes inside a namespace see a specific "instance" or scope of those resources. A process can belong to multiple namespaces simultaneously: IPC, UTS, PID, mount, network, user, cgroup, and others supported by the kernel.

~~~mermaid
flowchart TB
    K["Shared Linux kernel"]
    K --> P1["Container A: processes"]
    K --> P2["Container B: processes"]
    P1 --> A1["IPC ns A"]
    P1 --> A2["UTS ns A"]
    P1 --> A3["Cgroup ns A"]
    P2 --> B1["IPC ns B"]
    P2 --> B2["UTS ns B"]
    P2 --> B3["Cgroup ns B"]
    P1 --> CG["Cgroups: resource allocation and limits"]
    P2 --> CG
~~~

This diagram is a conceptual model: depending on configuration, containers may **share one or more namespaces** rather than always having a private set.

| Mechanism | What is separated? | What is **not** guaranteed? | Inspection indicators |
|---|---|---|---|
| IPC namespace | System V shared memory, semaphores, message queues; POSIX message queues | Does not automatically isolate all IPC types such as pathname Unix sockets or mounted POSIX shared memory | `/proc/self/ns/ipc`; `/proc/sysvipc/*` |
| UTS namespace | Hostname and NIS domain name | Does not separate DNS, IP addresses, ports, or network namespaces | `/proc/self/ns/uts`; `hostname`; `uname -n` |
| Cgroup namespace | Relative view and root of the cgroup hierarchy | Does not enforce CPU/memory/PID limits or grant cgroup admin rights | `/proc/self/ns/cgroup`; `/proc/self/cgroup` |
| Cgroups (not a namespace) | Accounting, allocation, and limits for CPU, memory, PIDs, I/O... per controller | Does not create separate IPC/UTS namespaces | Controller files under `/sys/fs/cgroup` |

**Rule of thumb:** *namespaces define what a process sees; cgroups govern how resources are tracked and constrained*. Effective access still depends on UID/GID, capabilities, mounts, kernel policies, and runtime configuration.

### 2.1. How Is a Namespace Created, Joined, and Identified?

At the Linux level, relevant APIs include:

- `clone(2)` or `clone3(2)` creates a process and can request new namespaces.
- `unshare(2)` moves the calling process into new namespaces for supported types.
- `setns(2)` allows joining an existing namespace when privilege conditions are met.
- `/proc/<pid>/ns/<type>` is a link representing the namespace to which the process belongs.

The corresponding flags are `CLONE_NEWIPC`, `CLONE_NEWUTS`, and `CLONE_NEWCGROUP`. Creating/joining namespaces typically requires appropriate privileges (such as `CAP_SYS_ADMIN` in the owning user namespace), depending on namespace type and kernel settings. Docker/containerd/CRI-O normally perform namespace setup on the application's behalf.

Example output:

~~~text
$ readlink /proc/self/ns/ipc
ipc:[4026532450]
$ readlink /proc/self/ns/uts
uts:[4026532451]
$ readlink /proc/self/ns/cgroup
cgroup:[4026532452]
~~~

These numbers are only examples. Two processes on **the same kernel** share a namespace of a given type when their corresponding links point to the same namespace object. Each type is compared independently. Do not conclude "the container is completely isolated" just because these three inodes differ: they could still share networking, mounts, volumes, or host privileges.

## 3. IPC Namespace: Scope of Inter-Process Communication

**Inter-Process Communication (IPC)** is the set of mechanisms processes use to exchange data and synchronize. Linux IPC namespaces isolate **System V IPC** and **POSIX message queues**.

### 3.1. Isolated Objects

| Mechanism | Conceptual APIs | Role | How IPC namespace affects it |
|---|---|---|---|
| System V shared memory | `shmget`, `shmat`, `shmctl` | Multiple processes attach to a shared memory region | Segments/identifiers are managed per IPC namespace |
| System V semaphores | `semget`, `semop`, `semctl` | Coordinate access to shared resources | Semaphore sets and keys are scoped to the IPC namespace |
| System V message queues | `msgget`, `msgsnd`, `msgrcv` | Exchange messages through queues | Queues/identifiers are visible only within the corresponding IPC namespace |
| POSIX message queues | `mq_open`, `mq_send`, `mq_receive` | Named queues with priorities and attributes | Queues bind to the IPC namespace; `/dev/mqueue` view requires an appropriate mount |

Two processes **in the same IPC namespace** can locate the same IPC objects of these types given the matching key/name and **granted access permissions**. Two processes in different IPC namespaces do not share those objects merely by using the same key.

The following are also IPC-namespace scoped:

- `/proc/sysvipc/shm`, `/proc/sysvipc/sem`, and `/proc/sysvipc/msg`.
- Certain System V IPC parameters in `/proc/sys/kernel`, such as `shmmax`, `shmmni`, `msgmax`, and `sem`.
- POSIX message queue parameters under `/proc/sys/fs/mqueue`.

When an IPC namespace is actually destroyed, IPC objects within its scope are cleaned up by the kernel. In practice, a namespace can persist as long as references keep it alive, so do not design data security around the assumption that "stopping the container instantly wipes all IPC data."

### 3.2. Mechanisms Easily Confused with IPC Namespaces

The term IPC covers many communication techniques, yet **an IPC namespace does not isolate every Linux IPC technique**:

- **POSIX shared memory** created via `shm_open` usually resides in a tmpfs filesystem at `/dev/shm`. Visibility of names/files depends on the **mount namespace, mounts, and filesystem permissions**, not just the IPC namespace.
- **POSIX named semaphores** on Linux normally rely on objects in `/dev/shm`; therefore, mount isolation must also be considered.
- **Pathname Unix domain sockets** depend on paths and permissions in the filesystem/mount namespace; Unix sockets in the **abstract socket namespace** tie to the network namespace instead.
- **TCP/UDP sockets** are governed by network namespaces and network policies, not IPC namespaces.
- **Signals and PID visibility** involve PID/user namespaces and permissions; IPC namespaces do not hide processes.

For instance, two containers with different IPC namespaces that bind-mount a shared directory containing a socket file can still communicate if other namespaces and permissions allow. Hence, "`--ipc=private`" does not mean "no communication channel can exist between two containers."

### 3.3. IPC Namespaces and Shared Memory

Docker typically creates a dedicated `/dev/shm` mount, commonly defaulting to **64 MiB**, adjustable via `--shm-size`. This is the size of the tmpfs region backing filesystem-based shared memory, **not** a total capacity of the IPC namespace and **not** the container's overall memory limit.

Example:

~~~bash
docker run --rm --ipc=private --shm-size=128m alpine:3.20 \
  sh -c 'df -h /dev/shm; readlink /proc/self/ns/ipc'
~~~

Three distinct questions:

1. `--ipc=private`: is the process in its own IPC namespace?
2. `--shm-size=128m`: what maximum size is allocated to the `/dev/shm` tmpfs?
3. `--memory=256m`: how is the container's memory usage capped by cgroups?

A workload can use **all three settings**, depending on need. Increasing `/dev/shm` size to fix an app error does not automatically raise the memory limit, nor does it solve every shared-memory issue.

### 3.4. Risks of Sharing IPC with the Host

Docker supports IPC modes such as `private`, `shareable`, `container:<id>`, and `host`; the default depends on daemon configuration. With `--ipc=host`, container processes join the host's IPC namespace. In Kubernetes, `spec.hostIPC: true` lets a Pod share the node's IPC namespace.

Potential impacts include:

- Container processes see host IPC objects belonging to namespace-controlled mechanisms.
- Object names/keys can collide, or allocating IPC resources can affect other workloads.
- Read/write access remains governed by UID/GID, modes, capabilities, and other kernel checks; **sharing a namespace does not automatically bypass all permission checks**.
- When a container is compromised and holds broad privileges, sharing IPC widens the scope of data and resources that can be impacted.

Only permit host IPC when there is an evaluated technical justification, restricted privileges, and concrete controls. For most standard application workloads, keep IPC private.

## 4. UTS Namespace: Hostname from the Process's Perspective

UTS stands historically for **UNIX Time-Sharing System**. A UTS namespace isolates:

1. **Hostname** (node name) returned by APIs like `gethostname(2)` and `uname(2)`.
2. **NIS domain name** accessed via `getdomainname(2)` and `setdomainname(2)`.

When a new UTS namespace is created, the kernel initially copies the hostname/domain name from the creating namespace; subsequent changes inside one namespace do not propagate to others.

### 4.1. Hostname, Domain Name, and DNS Are Not the Same

| Concept | Example | Governing mechanism |
|---|---|---|
| Kernel hostname | `checkout-api-1` | UTS namespace |
| Kernel NIS domain name | Historical NIS domain name | UTS namespace |
| DNS name / FQDN | `checkout.default.svc.cluster.local` | DNS records, resolvers, network policies, and Kubernetes config |
| IP address / routes | `10.244.1.20`, default route | Network namespace and actual network |
| `/etc/hosts`, `/etc/resolv.conf` | Name mappings and resolver config | Files/mounts provided by runtime/Kubernetes |

Changing a hostname via UTS namespace **does not** alter IP addresses, DNS records, cluster access permissions, TLS certificate identities, or network policies. Commands like `hostname -d` may pull DNS domain info from an FQDN; do not confuse that with the NIS domain name isolated by UTS namespaces.

In Kubernetes, the hostname visible inside a Pod is usually derived from the Pod name, or from `spec.hostname` if specified. `subdomain` and DNS configuration can produce a fully qualified name when cluster conditions are met. None of this is proof of network isolation.

### 4.2. Scope of Protection and Limits

UTS namespaces are useful to:

- Give workloads their own hostname for logging, internal node naming, or legacy application compatibility.
- Reduce the risk of a privileged process altering the host's hostname.
- Separate hostname identity seen within the container environment.

However, they do not:

- Isolate networking, filesystems, or processes.
- Protect secrets, certificates, or authentication contexts.
- Prevent DNS poisoning, network spoofing, or outbound connections to external services.
- Independently govern permission to call `sethostname`; changing a hostname still depends on privileges/capabilities in the relevant user namespace.

Docker uses a separate UTS namespace by default for Linux containers; `--hostname` sets the container's name. Subject to privilege configuration, `--uts=host` places the container in the host's UTS namespace, increasing sharing. Docker does not allow combining `--hostname` with `--uts=host`.

### 4.3. Hostname Diagnostic Example

~~~bash
docker run --rm --hostname app-a alpine:3.20 \
  sh -c 'hostname; uname -n; readlink /proc/self/ns/uts'
~~~

Both `hostname` and `uname -n` typically output `app-a`; the UTS namespace inode changes per run. Different hostnames across containers prove distinct UTS views, **not** that the two containers cannot communicate over the network.

## 5. Cgroup Namespace: Virtualizing the Resource Hierarchy Path

This is the easiest part to confuse: **cgroup namespaces** and **cgroups** share a name, yet do two different jobs.

### 5.1. What Are Cgroups?

Control groups (**cgroups**) are a kernel mechanism for organizing processes into groups, accounting resource usage, and enforcing resource management policies. Depending on cgroup v1/v2 and kernel/runtime setup, controllers manage CPU, memory, PIDs, I/O, and other resource types.

Examples of what certain Docker settings do:

| Option | Practical effect | Depends on |
|---|---|---|
| `--cpus=0.5` | Sets CPU quota equivalent to roughly half a CPU per period | CPU controller |
| `--memory=128m` | Sets maximum memory the container may use | Memory controller |
| `--pids-limit=64` | Caps the number of tasks/PIDs in the container's cgroup | PIDs controller |
| `--cgroupns=private` | Gives the container its own cgroup path view | Cgroup namespace |

**The first three options are resource policies; the last option is a cgroup-view policy.** Enabling a private cgroup namespace without setting limits does not restrict CPU or RAM.

### 5.2. What Does a Cgroup Namespace Virtualize?

In Linux, a cgroup namespace creates a **relative cgroup root** for member processes. When a process reads:

- `/proc/<pid>/cgroup`: membership paths are displayed relative to the root of the reading process's cgroup namespace.
- `/proc/<pid>/mountinfo`: certain cgroup-related mount entries reflect the namespace.
- **New** cgroup filesystem mounts can receive a root matching the cgroup namespace.

Illustrative example on a **cgroup v2** system:

~~~text
# Host perspective (illustrative, exact path depends on runtime):
0::/system.slice/docker-abcdef.scope

# Perspective from a process inside a private cgroup namespace:
0::/
~~~

In cgroup v2, the prefix `0::` denotes the unified hierarchy, followed by the membership path after the colons. On cgroup v1, `/proc/self/cgroup` can contain multiple lines formatted as `hierarchy-ID:controllers:path`, so do **not** assume every system prints `0::/`.

These values demonstrate *virtualized paths*. Actual resource limits are still governed by cgroup controllers and write permissions on cgroupfs.

### 5.3. Why Is Isolating the Cgroup View Useful?

- **Limits host structure disclosure:** processes do not need to see ancestor cgroup path names or node runtime layout.
- **Simplifies the container environment:** software inside sees a more consistent cgroup root when moving across hosts.
- **Supports isolation when paired with proper mounts and permissions:** appropriately mounted/delegated cgroupfs can prevent processes from accessing ancestor cgroup directories outside their permitted scope.

Crucially: a cgroup namespace **is not simulated root**, does not grant write access to `/sys/fs/cgroup`, and cannot override node-level resource limit policies. Mount permissions, capabilities, cgroup delegation, and writable mounts all affect real protection.

### 5.4. Cgroup v1 and v2: Reading Information Accurately

| Feature | Cgroup v1 | Cgroup v2 |
|---|---|---|
| Hierarchy | Can have multiple hierarchies/controllers | Unified hierarchy |
| `/proc/self/cgroup` | Multiple lines per controller and path | Usually a `0::/path` line |
| CPU quota files | Typically `cpu.cfs_quota_us`, `cpu.cfs_period_us` | `cpu.max` |
| Memory limit file | Typically `memory.limit_in_bytes` | `memory.max` |
| PIDs limit file | `pids.max` when controller is mounted | `pids.max` |

On cgroup v2, for example:

~~~text
# cat /sys/fs/cgroup/cpu.max
50000 100000
# cat /sys/fs/cgroup/memory.max
134217728
# cat /sys/fs/cgroup/pids.max
64
~~~

`50000 100000` means a CPU quota of 50,000 microseconds per 100,000-microsecond period, roughly **0.5 CPU** under load; `134217728` bytes is **128 MiB**. Some files may display `max`, indicating no direct limit at that cgroup level. Actual paths and values depend on cgroup v1/v2, runtime, nested cgroups, and resource policies.

If `/sys/fs/cgroup/cpu.max` does not exist, do not jump to concluding the container has no CPU limit. Check the cgroup version, mounts, and active controller paths.

## 6. Placing These Three Namespaces Alongside Remaining Mechanisms

~~~mermaid
flowchart LR
    R["Application in container"] --> IPC["IPC namespace<br/>System V IPC / POSIX mqueue"]
    R --> UTS["UTS namespace<br/>hostname / NIS domain"]
    R --> CGNS["Cgroup namespace<br/>relative cgroup paths"]
    R --> MNT["Mount namespace<br/>/dev/shm / cgroupfs mounts"]
    R --> NET["Network namespace<br/>IP / route / network sockets"]
    R --> PID["PID namespace<br/>PID view"]
    R --> UID["User namespace + capabilities<br/>identity / special privileges"]
    CGNS --> CG["Cgroup controllers<br/>CPU / RAM / PIDs / I/O"]
    MNT --> CG
~~~

Analyzing **"container A cannot see container B's shared memory"** requires asking all of:

1. Does the data use System V shared memory or POSIX shared memory in `/dev/shm`?
2. Are IPC namespaces separate?
3. Is `/dev/shm` mounted separately or bind-mounted from a shared location?
4. What are the UID/GID, file/IPC object modes, and capabilities?
5. Are the containers in the same Pod or different Pods, and is host IPC enabled?

Similarly, seeing `0::/` only tells you the container views cgroup paths relative to a given root—**it does not prove** its CPU is capped.

## 7. Lab A: Observing the Three Namespaces with Docker

### 7.1. Preparation

Requires Docker Engine running **Linux containers**, either on a Linux host or Docker Desktop using a Linux VM. The two lab containers only run `sleep`, open no network ports, and write nothing to the root filesystem.

Commands below use Docker CLI syntax; line continuations `\` are suited for Unix shells. In PowerShell, execute each `docker run` command on **one line** or use PowerShell's line continuation character.

Before running, understand:

- Each container gets a private IPC namespace via `--ipc=private`.
- Each container gets a private cgroup namespace via `--cgroupns=private`.
- Docker uses a separate UTS namespace by default; `--hostname` sets distinct hostnames.
- `--network=none` removes network connectivity for the lab container.
- `--memory`, `--cpus`, and `--pids-limit` are cgroup limits, **distinct** from the cgroup namespace.

### 7.2. Create Two Isolated Containers

~~~bash
docker run -d --rm --name ns-lab-a \
  --hostname lab-a \
  --ipc=private --cgroupns=private \
  --network=none --read-only --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=128m --cpus=0.5 --pids-limit=64 \
  alpine:3.20 sleep 300

docker run -d --rm --name ns-lab-b \
  --hostname lab-b \
  --ipc=private --cgroupns=private \
  --network=none --read-only --cap-drop=ALL \
  --security-opt no-new-privileges \
  --memory=128m --cpus=0.5 --pids-limit=64 \
  alpine:3.20 sleep 300
~~~

Docker may need to pull the image from a registry before starting the containers. A `--network=none` container has no application networking once started; image pulling is handled by the Docker daemon. Observe before `sleep 300` finishes; if containers exit, relaunch with the commands above.

### 7.3. Read Hostnames and Namespace Inodes

~~~bash
docker exec ns-lab-a sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts; readlink /proc/self/ns/cgroup'

docker exec ns-lab-b sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts; readlink /proc/self/ns/cgroup'
~~~

**Expected findings:**

- Hostname in A is `lab-a`, and in B is `lab-b`.
- Namespace inodes for IPC, UTS, and cgroup in A differ from B for each respective namespace type.
- Numeric inodes are allocated by the kernel at runtime; do not hardcode specific numbers into configuration docs or policies.

Different namespace identifiers between two containers prove they are not in the same namespace of that type. They do not verify permission policies, mounts, volumes, or resource limits.

### 7.4. Check SysV IPC and Cgroup Paths

~~~bash
docker exec ns-lab-a sh -c 'cat /proc/sysvipc/shm; cat /proc/self/cgroup'
docker exec ns-lab-b sh -c 'cat /proc/sysvipc/shm; cat /proc/self/cgroup'
~~~

`/proc/sysvipc/shm` may show only the header row if no System V shared memory objects have been created. Seeing no objects in either container **does not by itself prove** an object in A would be invisible to B; comparing namespace inodes in the previous step proved the two processes are in different IPC namespaces.

On cgroup v2 with a private cgroup namespace, `/proc/self/cgroup` usually shows `0::/`. On cgroup v1 or different mount setups, output may vary. Do not use that path as a measure of CPU limits.

### 7.5. Observe Actual Cgroup Limits

If the Docker host uses **cgroup v2**, read:

~~~bash
docker exec ns-lab-a sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/pids.max'
~~~

Given the creation flags, you should see a CPU quota equivalent to 0.5 CPU, memory max around 128 MiB, and PIDs max of 64. If files do not exist, check the cgroups version and how the runtime mounts controllers; do not alter host cgroupfs to force lab output.

### 7.6. Inspect Docker Configuration and Clean Up

~~~bash
docker inspect ns-lab-a --format '{{json .HostConfig.IpcMode}}'
docker inspect ns-lab-a --format '{{json .HostConfig.CgroupnsMode}}'
docker inspect ns-lab-a --format '{{json .HostConfig.Memory}}'

docker stop ns-lab-a ns-lab-b
~~~

`--rm` lets Docker delete the containers once stopped. If containers already stopped after 300 seconds, `docker stop` may return a not-found error; this does not mean namespaces were shared or the lab failed.

## 8. Lab B: Intentionally Sharing IPC Between Two Containers

To observe the difference between **private** and **shared**, we can have a second container join the first container's IPC namespace. Use only the lab container name, **never `--ipc=host`**.

~~~bash
docker run -d --rm --name ipc-lab-primary \
  --ipc=shareable --network=none --read-only --cap-drop=ALL \
  alpine:3.20 sleep 180

docker exec ipc-lab-primary readlink /proc/self/ns/ipc

docker run --rm --ipc=container:ipc-lab-primary \
  --network=none --read-only --cap-drop=ALL \
  alpine:3.20 readlink /proc/self/ns/ipc

docker stop ipc-lab-primary
~~~

Both `readlink` commands in the example should point to the same **IPC namespace inode** while the primary container is running. The second container can still remain in separate UTS, PID, network, and cgroup namespaces. Sharing IPC does not mean sharing all container attributes.

**Security lesson:** if two containers share an IPC namespace, their System V IPC / POSIX message queues reside in the same identifier space. Sharing may be justified by business needs, yet requires reviewing IPC object permissions, secrets, lifecycles, and whether an untrusted container could impact the other.

## 9. Kubernetes: Differences Between Pod and Container

### 9.1. Namespaces Commonly Shared in a Pod

Kubernetes uses the **Pod** as the unit of deployment. Containers in the **same Pod** share the Pod's network environment and can communicate via IPC mechanisms such as System V semaphores or POSIX shared memory under appropriate mount/permission conditions. They also observe the Pod's hostname per runtime configuration.

Therefore:

- Two containers in the same Pod can share IPC scope for coordination.
- Two different Pods normally do not share OS-level IPC unless specially configured.
- The PID namespace **is not always shared by default** between containers in a Pod; `shareProcessNamespace` is a separate setting.
- Cgroup namespace behavior depends on kubelet/runtime/node configuration; do not assume cgroup namespaces are identical or different solely because two containers share a Pod.

When strong isolation is needed between components of differing trust levels, **placing them in separate Pods with appropriate permissions, networking, and resource limits** is usually clearer than sharing a Pod and hoping all IPC mechanisms are isolated.

### 9.2. Example Pod with Two Containers Sharing Hostname and IPC

The following example creates a Pod in a lab namespace. Illustrative image/version references should be replaced with organization-approved images pinned by digest in real deployments.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: namespace-demo
  namespace: isolation-lab
spec:
  hostIPC: false
  hostname: demo-host
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: first
      image: alpine:3.20
      command: ["sh", "-c", "sleep 600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "50m", memory: "16Mi"}
        limits: {cpu: "200m", memory: "64Mi"}
    - name: second
      image: alpine:3.20
      command: ["sh", "-c", "sleep 600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: "50m", memory: "16Mi"}
        limits: {cpu: "200m", memory: "64Mi"}
~~~

Save the manifest as `namespace-demo.yaml` on your **lab machine**. This is a lab file learners create in their own environment; authoring this lesson creates no extra files.

~~~bash
kubectl create namespace isolation-lab
kubectl apply -f namespace-demo.yaml
kubectl -n isolation-lab wait --for=condition=Ready pod/namespace-demo --timeout=90s

kubectl -n isolation-lab exec namespace-demo -c first -- sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts'
kubectl -n isolation-lab exec namespace-demo -c second -- sh -c 'hostname; readlink /proc/self/ns/ipc; readlink /proc/self/ns/uts'
~~~

Observations:

1. Both containers see `demo-host` as the Pod's hostname.
2. In standard Pod/runtime configurations, both containers in the same Pod share IPC and UTS at the Pod scope; compare inodes to verify on your actual cluster.
3. Even while sharing IPC, each container retains its own security context, resource requests/limits, and process lifecycle.

After finishing, delete the Pod and namespace **only if this namespace was created solely for the lab**:

~~~bash
kubectl delete -f namespace-demo.yaml
kubectl delete namespace isolation-lab
~~~

If the namespace already existed before the lab and contains other workloads, **do not run the delete-namespace command**. Adjust the namespace name appropriately and clean up only the objects you created.

### 9.3. Which Kubernetes Settings Are Involved?

| Field/mechanism | Meaning | Common confusion to avoid |
|---|---|---|
| `spec.hostIPC` | If true, Pod uses host's IPC namespace; normal default is false | Not a hostname setting |
| `spec.hostname` | Sets hostname inside the Pod | Does not unconditionally create DNS records |
| `spec.subdomain` | Works with DNS/services per Kubernetes rules | Not the NIS domain name |
| `spec.hostNetwork` | Lets Pod use host's network namespace | Does not automatically enable host IPC/UTS |
| `spec.shareProcessNamespace` | Shares PID namespace among containers in a Pod | Not the IPC namespace |
| `securityContext` | User, privileges, seccomp, and container/Pod protections | Does not replace cgroup limits |
| `resources.requests/limits` | Scheduling and managing CPU, memory, etc. | Not "cgroup namespace configuration" |
| Runtime/kubelet cgroup settings | Determine cgroup layout and how runtime creates namespaces | There is no universal standard PodSpec field named `cgroupNamespace` like `hostIPC` |

Pod Security Standards at **Baseline/Restricted** restrict risky host namespace sharing, including `hostIPC: true`. Organizations can enforce them via Pod Security Admission and/or other admission policies.

## 10. Threat Modeling for IPC, UTS, and Cgroup Namespaces

### 10.1. Critical Assets and Boundaries

| Asset | Boundary to protect | Consequence of misconfiguration |
|---|---|---|
| System V IPC data/synchronization locks | Container/Pod ↔ host or other workloads | Data exposure per permissions, synchronization interference, key/identifier collisions |
| Shared memory filesystem | Private mount ↔ shared volume | Unauthorized read/write via shared mount |
| Host hostname | Separate UTS namespace ↔ host UTS | Privileged app could alter the host's hostname |
| Host cgroup structure | Cgroup namespace + cgroupfs mount | Exposes ancestor paths or increases out-of-scope cgroup manipulation risk |
| Node CPU/RAM/PIDs | Cgroup controllers / quota policies | Noisy neighbor, resource exhaustion, OOM, or denial of service |
| Identity/network connectivity | Network namespace, DNS, permissions | Separate machine name causes false assumptions about networking or auth |

### 10.2. Scenario 1: Pod Granted Unnecessary `hostIPC`

A data analytics Pod needing only intra-Pod IPC is configured with `hostIPC: true`. When the app is exploited, an attacker gains added ability to observe or interact with System V IPC objects on the host **if process permissions permit**. A buggy workload can also cause key collisions or exhaust shared IPC object quotas.

**Controls:** mandate `hostIPC: false` by policy, review exceptions, restrict UID/GID and capabilities, use AppArmor/SELinux and proper runtime policies. Avoid designing sensitive data-sharing channels that rely on broad host IPC permissions.

### 10.3. Scenario 2: Private Hostname Mistaken for a "Private Machine"

Operations sees `api-prod` inside a container and concludes it is isolated from the network/host. Yet the Pod may still mount sensitive `hostPath`s, run privileged, or use the host network namespace. A distinct hostname reflects only the **UTS view**.

**Controls:** verify all namespaces, mounts, kernel privileges, networking, and user/service accounts. Never use hostname as authentication evidence or proof of workload security boundaries.

### 10.4. Scenario 3: Private Cgroup Namespace Without Limits

A container has `--cgroupns=private` and sees `0::/`. Operations assumes the container is CPU/RAM-limited. In reality, without proper quotas, processes can over-consume resources and impact the node.

**Controls:** configure requests/limits, namespace quotas, monitor CPU throttling/OOM/PID pressure, and verify actual controller files. Cgroup namespaces do not enforce resource limits.

### 10.5. Scenario 4: Writable Cgroupfs Mounted with Overly Broad Privileges

A container is granted elevated privileges and sees a writable host cgroupfs. Having a private cgroup namespace **does not guarantee** it cannot affect out-of-scope cgroups, especially if mounts, ownership, or delegation are misconfigured.

**Controls:** never bind-mount host cgroupfs writable into ordinary workloads, avoid unnecessary `privileged`/`CAP_SYS_ADMIN`, use official delegation mechanisms where legitimately required, and maintain hierarchical cgroup limits.

### 10.6. Defense Matrix Across DevSecOps Stages

| Stage | Controls | Evidence |
|---|---|---|
| Image build | No embedded secrets, vetted base images, minimal packages/default privileges | Scan results, SBOM, provenance, image digest |
| Registry | Least-privilege push/pull, tag protection, signing and verification rules | Registry audit, signatures/attestations |
| Kubernetes admission | Deny `hostIPC` unless exempted, control `privileged`/`hostPath`, resources, users | Pod Security Admission/admission logs |
| Runtime | Proper IPC/UTS/cgroup namespaces, cgroup limits, seccomp, capabilities | `docker inspect`, Pod spec, container/runtime metadata |
| Operations | Alert on unusual IPC objects, unauthorized hostname changes, CPU/PID/OOM pressure | Audits, events, metrics, runtime alerts |
| Response | Isolate workload, revoke tokens, investigate mounts/namespaces, deploy clean image | Timeline, Pod UID, container ID, image digest |

A security control matters only when **enforced and verified**. For example, a design stating "forbid `hostIPC`" without an admission policy or check process can still be misconfigured at deploy time.

## 11. Common Failures and Diagnostics

| Symptom | Diagnostic question | Commands / evidence |
|---|---|---|
| Two containers cannot exchange System V shared memory | Do they share an IPC namespace and valid IPC object permissions? | `readlink /proc/self/ns/ipc`, `/proc/sysvipc/shm`, UID/GID |
| App reports "No space left on device" using shared memory | Does `/dev/shm` have sufficient capacity/inodes; which mount is used? | `df -h /dev/shm`, `df -i /dev/shm`, mounts, `--shm-size` |
| Container hostname does not match expectations | Separate UTS namespace or using runtime/Pod-assigned hostname? | `hostname`, `uname -n`, Docker inspect / Pod YAML |
| DNS queries fail despite hostname being set | Are resolver and networking valid? | `/etc/resolv.conf`, DNS logs, Service/EndpointSlice, network policies |
| Container sees host cgroup paths | Is cgroup namespace in host mode; is cgroupfs mounted properly? | `readlink /proc/self/ns/cgroup`, `/proc/self/cgroup`, runtime inspect |
| Container consumes too much CPU despite private cgroup namespace | Are CPU quotas/controllers configured? | `cpu.max` or cgroup v1 files, CPU usage/throttling |
| Container is `OOMKilled` | What are memory limit, working set, and exit reason? | `kubectl describe pod`, events, `memory.max`, metrics |
| Pod rejected when requesting `hostIPC` | Which admission or Pod Security Standard applies? | API error, namespace policy, admission audit |

### Warning About Reading Namespace Inodes

Namespace inodes are meaningful only when comparing live processes **on the same kernel at the time of observation**. Docker Desktop on Windows/macOS runs a Linux VM, so you cannot directly compare container namespace inodes with namespaces of the desktop OS. Once a namespace is destroyed, its inode number can be reused by the kernel; do not use it as a long-term business identifier.

## 12. Self-Check Scenarios

**Scenario 1.** Two containers have different IPC namespaces, yet still exchange data over a Unix socket in a shared bind-mounted directory. Does this contradict IPC isolation?

**Hint:** No. An IPC namespace isolates only the IPC mechanisms defined for it; pathname sockets depend on filesystems/mounts and permissions, while abstract Unix sockets depend on network namespaces.

**Scenario 2.** A Pod has two containers. Both print the same hostname and can use the same System V semaphore. Does that mean they share the entire PID namespace and CPU quota?

**Hint:** No. A Pod can share IPC/UTS, while PID namespaces and resource limits have independent scopes/settings. Read `shareProcessNamespace` and resource settings.

**Scenario 3.** A container sees `0::/` when reading `/proc/self/cgroup`. An administrator asserts the container is capped at 1 CPU. What additional evidence is needed?

**Hint:** Check the CPU controller and actual quota (e.g., `cpu.max` on cgroup v2), Docker `HostConfig`, or Kubernetes limits; `0::/` only describes the membership path.

**Scenario 4.** An ML application reports insufficient shared memory. The team increases `--memory` from 512 MiB to 1 GiB, yet the error persists. What might have been overlooked?

**Hint:** The `/dev/shm` tmpfs region may still be small; check `--shm-size`, mounts, inodes, and how the app uses IPC/POSIX shared memory.

**Scenario 5.** A Pod does not use the Kubernetes API yet has `hostIPC: true`, an auto-mounted service account, and broad Linux privileges. Propose three risk-reducing changes.

**Hint:** Disable host IPC sharing; set `automountServiceAccountToken: false`; run non-root, drop capabilities, enable `allowPrivilegeEscalation: false` and seccomp; add admission/policies to maintain the configuration.

**Scenario 6.** A process can change the hostname inside a container without changing the node's hostname. What does that illustrate? Does it prove the container cannot read secrets via `hostPath`?

**Hint:** UTS namespaces separate hostnames. It does not prove safety for `hostPath` or secrets; mounts and permissions must be evaluated separately.

## 13. Pre-Deployment Checklist

- [ ] Verified a genuine technical need to share System V IPC / POSIX mqueue across processes or containers.
- [ ] Checked Docker IPC mode or Kubernetes `hostIPC`; never use host IPC without an approved exception.
- [ ] Identified where POSIX shared memory `/dev/shm` is used and sized/permissioned the mount appropriately.
- [ ] Checked UTS mode/hostname and distinguished hostname from DNS/service discovery.
- [ ] Did not infer network/PID/mount isolation strength from a separate hostname.
- [ ] Verified actual runtime cgroup namespace behavior; avoid unnecessary exposure of host cgroup paths.
- [ ] Applied CPU/memory/PID and ephemeral-storage limits/requests based on operational telemetry; did not substitute cgroup namespaces for limits.
- [ ] Avoided `privileged`/`CAP_SYS_ADMIN`, `hostPath`, and writable cgroupfs mounts unless required by the workload.
- [ ] Used non-root, seccomp, dropped capabilities, and appropriate AppArmor/SELinux policies.
- [ ] Restricted service accounts/RBAC, secrets, and egress; configured Pod Security Admission / admission policies.
- [ ] Monitored CPU/memory/OOM/PID, IPC objects, Pod events, and abnormal process changes.
- [ ] During incidents, traced Pod UID/container ID, image digest, runtime configuration, namespaces, and actual resources.

## 14. References

Authoritative sources useful for verifying kernel, Docker, and Kubernetes version specifics:

1. Linux man-pages — [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespace types and related APIs.
2. Linux man-pages — [ipc_namespaces(7)](https://man7.org/linux/man-pages/man7/ipc_namespaces.7.html): scope of System V IPC and POSIX message queues.
3. Linux man-pages — [uts_namespaces(7)](https://man7.org/linux/man-pages/man7/uts_namespaces.7.html): hostname and NIS domain name.
4. Linux man-pages — [cgroup_namespaces(7)](https://man7.org/linux/man-pages/man7/cgroup_namespaces.7.html): virtualized root and cgroup paths.
5. Docker Docs — [docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--ipc`, `--uts`, `--cgroupns`, and resource constraints.
6. Kubernetes Docs — [Pods](https://kubernetes.io/docs/concepts/workloads/pods/): resource-sharing model across containers in a Pod.
7. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): restrictions on host namespace sharing and risky settings.
8. Linux kernel documentation — [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): semantics of cgroup controllers and interface files.

## 15. Summary

**IPC namespaces** define the scope of System V IPC / POSIX message queues; **UTS namespaces** determine the visible hostname and NIS domain name; **cgroup namespaces** determine the relative view of the cgroup hierarchy. **Cgroups** themselves are the mechanism that accounts for and caps CPU/RAM/PID/I/O. Separating these concepts helps read configurations accurately, pick the right fixes for application errors, and avoid falsely believing a private namespace automatically protects all resources.

In DevSecOps container security, protection does not stop at enabling these three namespaces. Evaluate the full **image → registry → Pod/runtime → kernel → running workload** boundary, control privileges, mounts, secrets, and Kubernetes permissions, set resource limits, monitor behavior, and preserve sufficient evidence to respond when any layer is bypassed.
