# IPC Namespaces and Isolating Inter-Process Communication Resources

In the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter, this lesson explains how IPC namespaces isolate inter-process communication resources on Linux. The content focuses on which IPC types fall within the namespace scope, how Linux manages System V IPC objects and POSIX message queues, how to inspect namespaces, and how to share IPC intentionally between containers.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. When practicing building, distributing, and running images, learners need to understand that each container can have its own IPC space, share an IPC space with another container, or join the Linux host's IPC namespace. This decision affects IPC object visibility, application compatibility, resource limits, and the security surface.

## 1. What Is IPC?

IPC (Inter-Process Communication) is the set of mechanisms that allow processes to exchange data and coordinate activity. An application can use IPC to pass messages, share memory regions, synchronize operations, or signal between processes.

On Linux, common IPC mechanisms include:

- **Shared memory:** multiple processes map the same memory region to read or write data. This is a fast way to exchange data when processes need access to the same content.
- **Semaphores:** synchronize access to shared resources, for example ensuring only one process writes to a data structure at a time.
- **Message queues:** send and receive messages via a queue, allowing processes to exchange data without sharing a memory region directly.
- **Pipes and FIFOs:** transfer byte streams between related processes or via a filename in the filesystem.
- **Sockets:** exchange data locally or over a network, commonly used in client/server architectures.
- **Signals and file descriptors:** notify events or transfer access to open resources.

An IPC namespace does not isolate all of the mechanisms above. It has a specific scope in the Linux kernel; therefore, you must identify which type of IPC resource is in use before predicting whether two processes in different namespaces can communicate with each other.

## 2. What Does an IPC Namespace Isolate?

An IPC namespace is a Linux namespace used to separate certain IPC resources between groups of processes. Each IPC namespace has its own set of objects and identifiers for:

1. **System V shared memory:** segments created with `shmget()` and attached with `shmat()`.
2. **System V semaphores:** semaphore sets created with `semget()` and operated on with `semop()`.
3. **System V message queues:** queues created with `msgget()` and used via `msgsnd()`/`msgrcv()`.
4. **POSIX message queues:** queues opened with `mq_open()` and operated on using `mq_send()`/`mq_receive()` APIs.

These objects have separate identifier spaces in each IPC namespace. A process in namespace A cannot locate System V IPC objects that exist only in namespace B via A's IPC identifiers. Corresponding tables displayed under `/proc/sysvipc` and kernel IPC parameters are also scoped to the relevant namespace.

The following diagram illustrates two containers with separate IPC namespaces and two containers intentionally sharing the same namespace:

```mermaid
flowchart TB
    K[Linux kernel]
    K --> N1[IPC namespace A]
    K --> N2[IPC namespace B]
    N1 --> A1[Container A]
    N1 --> AOBJ[System V SHM / semaphore / queue]
    N2 --> B1[Container B]
    N2 --> BOBJ[System V SHM / semaphore / queue]

    K --> NS[Shared IPC namespace]
    NS --> C1[Container C]
    NS --> C2[Container D]
    NS --> SOBJ[Shared IPC objects]
```

When A and B have separate namespaces, their System V IPC objects are managed independently. When C and D join the same IPC namespace, both can find the IPC objects belonging to that namespace, provided object permissions allow it.

### 2.1. Resources Not Scoped by IPC Namespaces

Do not view an IPC namespace as a boundary for all forms of inter-process communication. Several common mechanisms are managed by other kernel subsystems:

| Mechanism | Primary Boundary or Managing Mechanism |
|---|---|
| Pipes and anonymous pipes | File descriptors created and passed between processes; not separated solely by IPC namespaces |
| FIFOs | Filesystem objects; visibility depends on mount namespaces and path permissions |
| TCP/UDP sockets | Network namespaces manage the network stack and network sockets |
| Path-based Unix domain sockets | Filesystem and mount namespaces determine socket path visibility; file permissions also apply |
| Abstract Unix domain sockets on Linux | Network namespaces manage the abstract socket name space |
| Signals | Kernel process management and permission mechanisms; not isolated by IPC namespaces |
| POSIX shared memory (`shm_open`) | On Linux, typically backed by tmpfs at `/dev/shm`; visibility depends on mounts and how mounts are shared |
| Named POSIX semaphores (`sem_open`) | On Linux, typically use objects in `/dev/shm`; requires checking mount namespaces and filesystem configuration |

POSIX message queues belong to IPC namespaces, whereas POSIX shared memory and named POSIX semaphores on Linux are commonly accessed via `/dev/shm`. `/dev/shm` is a tmpfs mount; container runtimes typically provide a dedicated mount for each container. Therefore, when analyzing whether two containers see the same POSIX shared memory data, inspect both the mount namespace and how Docker/the runtime configures `/dev/shm`, rather than looking only at the IPC namespace.

## 3. Types of System V IPC

### 3.1. Shared Memory

System V shared memory allows multiple processes to map the same segment into their address spaces. A process creates a segment with `shmget()`, then attaches it to its memory with `shmat()`. Once finished, it can detach the memory with `shmdt()` and control the segment's lifecycle with `shmctl()`.

For example, one data-processing process can write results into shared memory; another process in the same IPC namespace can read those results without sending copies over a socket. This approach is fast, yet requires careful synchronization design to avoid reading incomplete data or overwriting data currently in use by another process.

System V shared memory segments belong to the IPC namespace that created them. Processes in another namespace cannot use local IDs to access that segment. Ownership, user/group IDs, mode bits, and kernel permission checks still determine whether processes in the same namespace are permitted access.

### 3.2. Semaphores

System V semaphores are organized into semaphore sets. Applications create a set using `semget()` and operate on it using `semop()`. Semaphores can be used to synchronize processes, such as locking a shared data region before updating it.

Semaphores do not automatically protect data. Processes must agree on a locking protocol, error handling, and recovery if a process terminates abnormally. IPC namespaces separate semaphore sets between namespaces, but do not replace application synchronization design.

### 3.3. Message Queues

System V message queues allow processes to send messages onto a queue via `msgsnd()` and receive messages via `msgrcv()`. Each queue has its own ID, access permissions, and capacity limits. One process can send a message and exit; a receiving process can read the message afterward if the queue still exists and permissions allow.

IPC namespaces separate queues between namespaces. Two processes in the same IPC namespace can use the appropriate queue ID to exchange messages. Two processes in separate namespaces do not see the same set of System V queues merely because they run on the same Linux host.

## 4. POSIX Message Queues and `/dev/mqueue`

POSIX message queues provide named APIs such as `mq_open()`, `mq_send()`, `mq_receive()`, and `mq_unlink()`. On Linux, these queues belong to the IPC namespace. The `mqueue` filesystem is typically mounted at `/dev/mqueue` so existing queues can be observed.

Example inspection in a Linux environment supporting POSIX message queues:

```bash
mount | grep mqueue
ls -la /dev/mqueue
```

If `/dev/mqueue` is not mounted, filesystem-based inspection may be unavailable even though the kernel supports POSIX message queues. Mounting the `mqueue` filesystem and isolating the IPC namespace are two related yet distinct parts: the namespace defines the set of queues, while the mount exposes the filesystem interface for accessing and observing them.

Limits such as maximum message size, number of queues, and total messages are controlled by kernel IPC parameters. Several of these parameters are scoped per IPC namespace, allowing environments to configure separate IPC quotas.

## 5. IPC Namespaces, Mount Namespaces, and `/dev/shm`

A common source of confusion is treating `/dev/shm` as though it were completely isolated by the IPC namespace. On Linux, POSIX shared memory objects are represented through a tmpfs filesystem, typically mounted at `/dev/shm`. Named POSIX semaphores also commonly use objects in this filesystem.

This creates a relationship across mechanisms:

- **IPC namespace** separates System V IPC and POSIX message queues.
- **Mount namespace** creates a separate mount view, which can provide a dedicated `/dev/shm` mount for the container.
- **Filesystem permissions** and user namespaces continue to govern read, write, and object-mapping permissions.

In Docker, each container normally gets its own `/dev/shm` configuration. You can adjust this tmpfs size with `--shm-size`, for example:

```bash
docker run --rm --shm-size=256m nginx:alpine
```

This option changes the size of the container's `/dev/shm`. It does not create an IPC namespace, nor does it set limits for all System V IPC. If an application heavily uses POSIX shared memory, determine `/dev/shm` sizing requirements clearly; if an application uses System V shared memory, check the corresponding IPC quotas.

## 6. How to Create, Observe, and Join IPC Namespaces

Linux provides system calls and tools to create or join namespaces:

- `clone()` with the `CLONE_NEWIPC` flag creates a process in a new IPC namespace.
- `unshare()` with `CLONE_NEWIPC` detaches the calling process from its current IPC namespace and moves it to a new namespace.
- `setns()` lets a process join an existing namespace via a file descriptor representing the namespace, provided permission requirements are satisfied.

Commonly used utility commands:

| Command | Purpose |
|---|---|
| `lsns -t ipc` | Lists IPC namespaces observable by the system |
| `readlink /proc/<PID>/ns/ipc` | Displays the IPC namespace identifier of a process |
| `ipcs -a` | Lists System V IPC objects visible in the current namespace |
| `ipcs -m` | Lists System V shared memory segments |
| `ipcs -s` | Lists System V semaphore sets |
| `ipcs -q` | Lists System V message queues |
| `ipcrm` | Removes a System V IPC object by ID |
| `ipcmk` | Creates a System V shared memory segment, semaphore set, or message queue |

### 6.1. Comparing the Namespaces of Two Processes

On a Linux host, you can compare the IPC namespaces of two processes by reading links in `/proc`:

```bash
readlink /proc/1234/ns/ipc
readlink /proc/5678/ns/ipc
```

The output typically takes the form `ipc:[402653xxxx]`. If two processes display the same namespace inode, they reference the same IPC namespace. If the inodes differ, they belong to two different IPC namespaces. Replace the sample PIDs with actual PIDs of the processes to inspect.

You can check the current process's namespace:

```bash
readlink /proc/self/ns/ipc
lsns -t ipc
```

Permission to read process information depends on `/proc` settings, user namespaces, and user privileges. On multi-user systems, some PIDs may not be visible or readable.

### 6.2. Creating a New IPC Namespace with `unshare`

The following command opens a shell inside a new IPC namespace:

```bash
sudo unshare --ipc --fork sh
```

Inside the new shell, inspect System V IPC objects:

```bash
ipcs -a
readlink /proc/self/ns/ipc
```

The new namespace has its own set of IPC objects. If you create a shared memory segment or message queue inside this shell, processes in the initial IPC namespace will not see that System V object. Once you exit the shell and no processes or references remain holding the namespace, the kernel can reclaim the namespace and its IPC objects.

Creating or joining an IPC namespace normally requires `CAP_SYS_ADMIN` in the relevant user namespace. On systems using user namespaces, privileges and UID/GID mappings must be considered alongside IPC namespaces; do not assume every process with UID 0 inside a container has host administrative privileges.

## 7. IPC Namespaces in Docker Containers

Docker Engine can create a dedicated IPC namespace for a container or configure multiple containers to share one namespace. Common modes:

| `--ipc` Option | Meaning |
|---|---|
| `private` | Creates a dedicated IPC namespace for the container; this is typically the default mode |
| `shareable` | Creates a dedicated IPC namespace while allowing other containers to join and share it |
| `container:<name or ID>` | Joins the IPC namespace of the specified container |
| `host` | Uses the IPC namespace of the host environment running Docker Engine |

After building the `ipc-lab` image in the practice section below, you can launch a container with a dedicated IPC namespace and inspect System V IPC objects:

```bash
docker run --rm --ipc=private ipc-lab ipcs -a
```

Example sharing an IPC namespace between two containers:

```bash
docker run -d --name ipc-owner \
  --ipc=shareable \
  debian:bookworm-slim sleep infinity

docker run --rm \
  --ipc=container:ipc-owner \
  ipc-lab ipcs -a
```

The second container uses `ipc-owner`'s IPC namespace. This is appropriate when two components are designed to exchange data using the same IPC mechanism and need to share that identifier space.

`--ipc=host` uses the IPC namespace of the host on which Docker Engine is running. On Docker Desktop, Docker Engine runs inside a Linux VM, so "host" in this context is Docker Desktop's Linux VM environment, not the Windows or macOS kernel. On a Linux server running Docker Engine directly, host usually refers to that Linux host's IPC namespace.

Do not enable `--ipc=host` just to work around an application error without understanding the root cause. This mode exposes IPC objects in the host namespace to the container and can increase the risk of name collisions, data access, or interference with other workloads. Access to individual objects remains subject to kernel permission checks, yet the visibility scope is wider.

## 8. Practice: Verifying System V Shared Memory Sharing Between Two Containers

The following exercise builds a small image containing `ipcmk` and `ipcs`, then demonstrates how two containers sharing an IPC namespace can see the same System V shared memory segment.

### 8.1. Build the Utility Image

Create a practice directory and save the following Dockerfile inside it:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends util-linux \
    && rm -rf /var/lib/apt/lists/*
CMD ["sleep", "infinity"]
```

Build the image:

```bash
docker build -t ipc-lab .
```

### 8.2. Create the Container Owning the IPC Namespace

Start a container in `shareable` mode:

```bash
docker run -d --name ipc-a \
  --ipc=shareable \
  ipc-lab
```

Create a 4096-byte System V shared memory segment and list segments:

```bash
docker exec ipc-a ipcmk -M 4096
docker exec ipc-a ipcs -m
```

The `ipcmk` command prints the new segment's ID. The `ipcs -m` command shows the segment in container `ipc-a`'s IPC namespace.

### 8.3. Join the Namespace and Observe

Launch a second container joining `ipc-a`'s IPC namespace:

```bash
docker run --rm \
  --ipc=container:ipc-a \
  ipc-lab ipcs -m
```

The listing will include the segment `ipc-a` just created. This proves both containers see the same System V IPC namespace.

Run another container with a private namespace:

```bash
docker run --rm --ipc=private ipc-lab ipcs -m
```

This container does not see the segment belonging to `ipc-a`'s namespace. The output may show only headers or an empty list.

### 8.4. Clean Up

Remove the test container:

```bash
docker rm -f ipc-a
```

Once no processes or references keep the IPC namespace alive, the kernel reclaims the namespace and its IPC objects. Do not run IPC removal commands arbitrarily on the host, as doing so can affect other applications.

## 9. IPC Quotas and the Role of Cgroups

An IPC namespace provides an identifier scope and several separate IPC parameters. On Linux, parameters observable under `/proc/sys/kernel` include:

| Parameter | General Meaning |
|---|---|
| `kernel.shmmax` | Maximum size of a single System V shared memory segment |
| `kernel.shmall` | Total memory pages usable for System V shared memory |
| `kernel.shmmni` | Maximum number of System V shared memory segments |
| `kernel.msgmax` | Maximum size of a single System V message |
| `kernel.msgmnb` | Default maximum capacity of a System V message queue |
| `kernel.msgmni` | Maximum number of System V message queues |
| `kernel.sem` | Configuration limits for System V semaphores |

You can view current values with:

```bash
sysctl kernel.shmmax kernel.shmall kernel.shmmni
sysctl kernel.msgmax kernel.msgmnb kernel.msgmni
sysctl kernel.sem
```

Appropriate IPC parameters are managed per IPC namespace, allowing a namespace to have separate limits. However, that does not mean IPC namespaces replace cgroups.

| Mechanism | Primary Responsibility |
|---|---|
| IPC namespace | Separates System V IPC objects and POSIX message queues; scopes certain IPC sysctls |
| Mount namespace | Separates the mount view, such as the `/dev/shm` filesystem |
| cgroups | Tracks and limits resource consumption such as CPU, memory, PIDs, and I/O for a process group |
| User namespace and permissions | Maps identities and controls object access permissions |

For example, an application can create too many shared memory segments within IPC namespace limits and still consume substantial memory. You must monitor and set memory limits using cgroups to manage actual resource consumption. Conversely, setting a memory limit does not create a dedicated IPC namespace and does not stop processes from seeing IPC objects in the namespace they participate in.

## 10. Choosing an IPC Model for Containerized Applications

### Use a Dedicated IPC Namespace

This is the right choice for most independent containers. Each workload has its own set of System V IPC objects, reducing identifier collisions and limiting visibility into other containers' IPC resources.

### Share IPC Between Containers

Share only when containers genuinely need to share System V IPC or POSIX message queues. For example, one process creates shared memory and semaphores so a companion process can read data from that memory region. Processes must agree on data structures, access permissions, synchronization protocols, and object lifecycles.

### Use the Host IPC Namespace

Consider this only when an application has a specific compatibility requirement with host IPC and the security impact has been evaluated. This mode expands the container's visibility scope; permissions, identities, IPC objects, and process lifecycles must be controlled.

Before choosing, answer these questions:

1. Is the application using System V IPC, POSIX message queues, POSIX shared memory, sockets, or pipes?
2. Which processes need to see the same IPC objects?
3. Can you use a dedicated IPC namespace and share selectively between containers?
4. Is `/dev/shm` sized adequately and mounted the way the application expects?
5. Are IPC quotas, memory limits, and access permissions appropriate?
6. If containers share an IPC namespace, which other processes could be affected if one container is compromised?

## 11. Common Errors When Working with IPC Namespaces

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Container cannot find System V shared memory | Two processes belong to different IPC namespaces | Compare `/proc/<PID>/ns/ipc`, inspect `docker inspect`, and check `--ipc` mode |
| Two containers do not see the same message queue | They use separate IPC namespaces or the queue was deleted | Check `ipcs -q`, `/dev/mqueue`, and each container's IPC mode |
| POSIX shared memory is not visible in another container | `/dev/shm` is a separate mount or mount namespaces differ | Check `mount`, `df -h /dev/shm`, paths, and mount configuration |
| Application reports out of shared memory space | `/dev/shm` is too small or System V IPC quotas were reached | Distinguish POSIX shm from System V shm; check `--shm-size`, `df -h /dev/shm`, and `sysctl kernel.shm*` |
| Cannot create IPC namespace | Missing capability or restricted by runtime/security policy | Check `CAP_SYS_ADMIN` privileges, user namespace, seccomp, and runtime config |
| Cannot remove IPC object | Another process is using it or missing ownership/admin rights | Check `ipcs -a`, UID/GID, mode bits, and object owner |
| IPC object persists after application exits | Processes or references remain holding the namespace; application did not delete object | Inspect processes in the namespace, namespace lifecycle, and IPC object state |

When debugging, identify the IPC type first, then inspect namespaces, mounts, permissions, and quotas according to the corresponding mechanism. This avoids adjusting `--shm-size` when the actual problem lies in System V IPC, or switching to `--ipc=host` when the cause is simply two containers using separate namespaces by default.

## 12. Conclusion

IPC namespaces isolate System V shared memory, semaphores, message queues, and POSIX message queues between groups of processes on Linux. They give containers a separate IPC space while still allowing intentional IPC namespace sharing when multiple containers need to coordinate. Mechanisms such as pipes, network sockets, POSIX shared memory, and named POSIX semaphores are also governed by file descriptors, network namespaces, mount namespaces, and filesystems.

To operate containers safely, choose the right IPC type, identify which processes need to share, configure namespaces appropriately, verify permissions and quotas, and use cgroups to manage actual resources. Understanding the boundaries between IPC namespaces, mount namespaces, and cgroups helps diagnose communication errors accurately and avoid over-broad IPC sharing permissions.
