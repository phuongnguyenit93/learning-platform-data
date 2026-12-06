# Relationship Between Container Processes and the Host Operating System

## 1. Do Processes Inside a Container Actually Run on the Host?

**Yes.** With Linux containers, the application inside a container is still a **Linux process scheduled and managed by the Docker host's kernel**. A container does not bring its own new kernel. The kernel manages that process using native Linux mechanisms, especially *namespaces* (visibility scope and isolation), *cgroups* (resource accounting and limits), and privilege control mechanisms.

The difference is that a process inside a container **sees a different operating system world** from what processes on the host see. For instance, it sees itself as PID 1 inside the container, sees only a subset of processes, has its own hostname, has its own network interfaces, and sees a filesystem assembled from image layers plus configured mounts. On a Linux Docker host, the kernel still assigns that very same process a PID within the host's PID space.

This directly connects knowledge of Docker Engine, images, and containers to application operations: an image supplies the files and metadata needed to start; a **container is the configured runtime environment**; and the **application process is the entity that actually consumes CPU and memory, opens sockets, writes files, and receives signals**.

```mermaid
flowchart TB
    CLI["docker run / Docker CLI"] --> E["Docker Engine"]
    E --> R["containerd + OCI runtime"]
    R --> A["Container A: application process"]
    R --> B["Container B: application process"]
    A --> K["Linux kernel of the Docker host"]
    B --> K
    H["Normal process on host"] --> K
    K --> HW["CPU / RAM / devices / network"]
```

The diagram depicts control and resource-consumption relationships, **not a fixed parent–child process tree**. Docker Engine coordinates with runtime components to create and manage containers; depending on version and configuration, this may involve `containerd`, `containerd-shim`, and an OCI runtime such as `runc`. Once the application process is created, the kernel directly schedules and executes it. Do not imagine that every CPU instruction of the app must pass through the Docker CLI or daemon.

> **Note on the word "host":** On Linux with Docker Engine installed directly, the Docker host is typically that Linux machine itself. On Docker Desktop for Windows/macOS running **Linux containers**, Docker Engine and Linux containers operate inside a Linux/VM environment managed by Docker Desktop. Therefore, "host kernel" in this lesson refers to the **Linux kernel of the environment running Docker Engine**, not the Windows/macOS kernel. Windows containers are a separate case, using Windows isolation mechanisms and a compatible Windows kernel.

## 2. Viewing the Same Process from Two Sides

Suppose Docker Engine starts a `python app.py` program inside container `web`. This process has two identifiers corresponding to two PID namespaces:

| Perspective | How the Process Is Seen |
| --- | --- |
| **Inside the container** | `python app.py` may be **PID 1** if it is the first process in the PID namespace and no intermediate init is used. `ps` inside the container normally lists only processes in that namespace. |
| **On the Linux Docker host** | It is the exact same Python process, but with a **different PID** assigned by the host's PID namespace, such as PID 4250. Host tools can see the process given sufficient privileges. |
| **Inside another container** | Normally cannot see `web`'s process, because the other container uses its own PID namespace. Special options exist to share namespaces. |

Illustrative example (PID numbers are hypothetical):

```text
View from Linux Docker host:              View from container web:

  PID 1    systemd                         PID 1  python app.py
  PID 4250 python app.py  <──────────────>  the exact same process
  PID 4300 app in another container        (does not see PID 4300)
```

This is **one process**, not two copies. A PID only has meaning within the scope of the PID namespace being observed. In the kernel, namespaces are hierarchical: a parent namespace can view processes belonging to child namespaces under parent-namespace PIDs; from a child namespace, processes normally cannot see all processes in the parent namespace.

Key distinctions:

- **Container ID** identifies the container object managed by Docker; **PID** identifies a process within a PID namespace. They are not interchangeable.
- **Image ID/digest** identifies image content. An image is data; it has no running process or PID.
- **`docker run -d`** detaches the Docker CLI from the terminal; the application process inside the container still runs normally, not as some "virtual" process type.
- One container can run multiple processes. "One process per container" is a frequently helpful design guideline, **not a technical limitation**.

## 3. Linux Namespaces Create Isolated Views

A namespace limits the slice of OS resources that a group of processes can see or manage. Docker combines multiple namespaces to build an isolated environment; which namespaces are actually created or shared depends on run flags and Docker Engine configuration.

| Namespace | Role for Processes | Observation Example |
| --- | --- | --- |
| **PID** | Isolates visible PID table; first process in namespace becomes PID 1 of that namespace. | `ps` inside container does not show other host services by default. |
| **Mount** | Provides an isolated view of mounts and the filesystem tree. | `/app` can contain code from the image; a volume can be mounted at `/data`. |
| **Network** | Isolates network interfaces, addresses, routing tables, and listening ports. | App can bind `0.0.0.0:8080` inside container without automatically publishing ports to host. |
| **UTS** | Isolates system hostname and domain name. | `hostname` inside container can differ from Docker host's hostname. |
| **IPC** | Isolates certain IPC mechanisms such as System V IPC and POSIX message queues. | Processes in other containers do not share the IPC namespace by default. |
| **User** | Maps UID/GID and privilege scope between namespace and host when enabled. | UID 0 inside a user namespace can map to an unprivileged UID on the host. |
| **Cgroup** | Isolates view of the cgroup tree when cgroup namespaces are used. | Cgroup paths seen by the app may differ from the host's view. |

The **PID namespace** produces the most striking difference for this lesson. When a process calls `getpid()`, the kernel returns the PID appropriate for the process's namespace. When reading `/proc`, tools like `ps` rely on a procfs mounted for the current namespace. Thus the exact same application can appear as PID 1 inside the container and a four-digit PID when viewed from the Linux host.

The **mount namespace** does not turn the filesystem into a "private disk." A container's filesystem typically combines read-only image layers with the container's writable layer and any bind mounts/volumes. Ultimately, read/write operations are still carried out by the kernel and the Docker host's storage system, subject to relevant permissions and limits.

The **network namespace** isolates network addresses and sockets. Two different containers can both listen on port `8080` **inside their own namespaces**, while publishing both to the exact same host address and port will collide. Containers can communicate over configured Docker networks; a private network does not mean all traffic is blocked.

Namespaces are not the only security boundary. Permissions such as Linux capabilities, seccomp, AppArmor/SELinux (when present), filesystem permissions, user namespaces, and host policies still govern what processes are permitted to do.

## 4. Cgroups Help the Kernel Control Process Resources

Namespaces primarily answer **"what can processes see?"**. Control groups (*cgroups*) answer **"how many resources can a group of processes consume?"**. The Linux kernel tracks and enforces these policies on actual processes.

Common Docker examples:

| Run Option | Primary Effect | What to Understand |
| --- | --- | --- |
| `--memory 256m` | Sets a memory limit for the container. | When exceeding the limit and insufficient memory can be reclaimed, processes may be OOM-killed. |
| `--cpus 0.5` | Limits CPU usage through scheduler quota mechanisms. | Does not mean permanently pinning the container to exactly "half a physical core." |
| `--pids-limit 64` | Caps processes/tasks allowed inside the PID cgroup scope. | Useful for curbing excessive process or thread spawning; not a host-wide maximum PID limit. |
| `--cpuset-cpus 0,1` | Restricts execution to specific logical CPUs. | Requires knowing CPU topology and which CPUs are available to Docker Engine. |

```bash
docker run -d --name process-demo \
  --memory 128m --cpus 0.5 --pids-limit 64 \
  alpine:3.20 sleep 600
```

This command creates a container running `sleep 600` with illustrative limits applied. It does not conjure a separate physical "container CPU" or "container RAM": the kernel still allocates the Docker host's real CPU and RAM. Docker normally uses cgroups to track resources for the entire associated process group, including child processes. Details of cgroup files, available controllers, and metric calculations vary between **cgroup v1** and **cgroup v2** as well as across Linux distributions.

When diagnosing resource exhaustion, you can inspect:

```bash
docker stats --no-stream process-demo
docker inspect --format '{{.State.OOMKilled}}' process-demo
docker inspect --format '{{.HostConfig.Memory}}' process-demo
```

`docker stats` gives an instant snapshot of resource consumption; `OOMKilled=true` indicates Docker recorded that the container was killed due to out-of-memory conditions. Do not conclude every exit with code `137` is an OOM: that code can also appear whenever a process receives `SIGKILL` for another reason.

## 5. PID 1 and Container Lifecycle

PID 1 in a PID namespace has a special role. In a typical Linux container, the main process launched by the runtime becomes PID 1; the container normally exits when this main process exits. This explains why a container running a program that prints output and finishes immediately exits right away, even though its image and filesystem remain valid.

```mermaid
flowchart LR
    A["docker run"] --> B["Create namespaces, cgroups, filesystem"]
    B --> C["Start main process"]
    C --> D{"Is main process alive?"}
    D -->|Yes| E["Container running"]
    E --> D
    D -->|No| F["Container exited"]
```

Several operational consequences:

1. **Stop signals:** `docker stop` sends the configured stop signal (default `SIGTERM`) to the main process, waits for a timeout, and then may send `SIGKILL`. Applications must handle signals to close connections, flush data, and exit cleanly.
2. **PID 1 has special signal-handling semantics on Linux:** signals whose default action is process termination may not terminate PID 1 unless the application registers an appropriate handler. Thus you must test how the app handles `SIGTERM`, rather than assuming every program stops the same way it does in an interactive shell.
3. **Reaping child processes:** when child processes terminate, the parent or designated reaper process must call `wait()` to collect exit status. Otherwise, zombie processes can accumulate. An appropriate minimal init can handle signal forwarding and child reaping.
4. **Multiple processes inside a container:** an app can spawn worker/child processes. PID 1 exiting remains the event governing the container's PID namespace lifetime; child processes do not keep the container alive independently after the namespace's init process terminates.

Good Dockerfile example for a single application process:

```dockerfile
# Exec form: the application becomes the main process directly.
CMD ["python", "app.py"]
```

Compared to:

```dockerfile
# Shell form: may spawn an extra /bin/sh -c intermediate process.
CMD python app.py
```

The exec form is usually clearer for signals and identifying the main process. If a program must use a shell script to start up, use `exec` inside the script to replace the shell with the application:

```sh
#!/bin/sh
set -e
exec python app.py
```

For apps that spawn many child processes or handle signals poorly, Docker provides `--init` to run a minimal init as PID 1 that forwards signals and reaps zombies. When using `--init`, **PID 1 is the init process**, while the app holds another PID; hence stating "the app is always PID 1" no longer holds.

```bash
docker run --rm --init alpine:3.20 sleep 5
```

This command merely illustrates enabling init when launching a container. Whether init is needed depends on how the app initializes, manages children, and handles signals, not just the number of instructions in a Dockerfile.

## 6. Hands-On: Finding a Container Process from Inside and Outside

### 6.1. Lab Prerequisites

Have a running Docker Engine, a CLI connected to the daemon, and ability to pull `alpine:3.20`. The Docker CLI commands below work in Linux/macOS terminals and in PowerShell when Docker Desktop is ready. Commands reading `/proc/<pid>` on the **host** apply directly only when you have a shell on the actual Linux Docker host; on Windows/macOS using Docker Desktop, remember the Docker host for Linux containers is the Linux environment inside Docker Desktop.

### 6.2. Create a Container with an Easily Observable Process

```bash
docker run -d --name process-demo \
  --memory 128m --cpus 0.5 --pids-limit 64 \
  alpine:3.20 sleep 600
```

The command above wraps lines with `\`, meant for POSIX shells (Linux/macOS). In PowerShell, use a single line:

```powershell
docker run -d --name process-demo --memory 128m --cpus 0.5 --pids-limit 64 alpine:3.20 sleep 600
```

`sleep 600` is chosen because it keeps the main process alive long enough to observe without opening ports or running a web server. If the name `process-demo` is already in use, inspect the existing container with `docker ps -a --filter name=process-demo` before choosing a new name or cleaning up prior lab containers.

### 6.3. Inspect PIDs from Inside the Container

```bash
docker exec process-demo ps
docker exec process-demo cat /proc/1/comm
docker exec process-demo sh -c 'echo "Shell PID inside container: $$"; ps'
```

Sample output (different PIDs may appear):

```text
PID   USER     TIME  COMMAND
  1   root     0:00  sleep 600
 27   root     0:00  ps
```

The `sleep` process has PID 1 from the container's perspective. `docker exec` asks Docker Engine to launch **a new process inside the running container** with its associated namespaces and settings; it is **not** creating a new container. Therefore `ps` itself also appears in the list while running. In this example, `cat /proc/1/comm` typically prints `sleep`.

### 6.4. Inspect PIDs from Docker Engine and the Linux Host

```bash
docker top process-demo
docker inspect --format '{{.State.Pid}}' process-demo
```

`docker top` asks Docker to display the container's processes. `State.Pid` in inspect output is the PID of the main process **from the perspective of the OS where Docker Engine is running**. It normally differs from PID 1 seen inside the container. On a direct Linux Docker host, you can cross-check via shell:

```bash
HOST_PID=$(docker inspect --format '{{.State.Pid}}' process-demo)
ps -o pid,ppid,comm -p "$HOST_PID"
```

For example, the host might report `PID=4250`, while `docker exec process-demo ps` still reports `PID=1` for `sleep`. Both PID numbers point to the same process under different namespaces. On Docker Desktop for Windows/macOS, PID 4250 (if present) belongs to the Linux host/VM inside Docker Desktop and cannot be used directly with Windows/macOS `ps` tools to locate that process.

### 6.5. View the Same PID Namespace from Another Container

Docker allows specifying PID namespace sharing in certain cases:

```bash
docker run --rm --pid=container:process-demo alpine:3.20 ps
```

This auxiliary container has its own image and lifecycle, yet is configured to use `process-demo`'s PID namespace. As a result, `ps` can also see the target container's `sleep` process. Only share namespaces when there is a clear reason such as debugging; this is not the default isolation setup.

The `--pid=host` option even lets a container use the Docker host's PID namespace. This changes the scope of observable processes and can raise security risk, so never use it as a "quick fix" when monitoring tools cannot see processes. Sharing a PID namespace also **does not automatically** grant all privileges required to read or manipulate other processes: Linux permissions and other protection mechanisms remain in effect.

### 6.6. Stop and Observe State

```bash
docker stop --time 5 process-demo
docker ps -a --filter name=process-demo
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' process-demo
docker rm process-demo
```

Docker sends a stop signal and waits up to the specified timeout before forcing termination if needed. After the main process exits, the container enters the stopped state; its writable layer remains until deleted with `docker rm`. `docker rm` does not delete the `alpine:3.20` image.

## 7. Relationship Between Processes, Filesystem, Networking, and Privileges

An HTTP request to a containerized app typically involves multiple host resources at once:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant H as Docker host / port publishing
    participant P as Web process in container
    participant K as Linux kernel
    participant FS as Filesystem / volume
    U->>H: Connect to published port
    H->>K: Forward to container network
    K->>P: Wake process when socket is ready
    P->>K: read(), open(), write()
    K->>FS: Check permissions and access data
    FS-->>K: Data / I/O result
    K-->>P: Return syscall result
    P-->>U: HTTP response over network connection
```

The diagram is a conceptual flow: the application invokes **system calls** to the kernel to perform I/O, allocate memory, spawn processes, or use sockets. The kernel applies namespaces, permission policies, and cgroups before touching actual resources. Different runtime and network drivers can be configured, so exact packet paths are not identical in every environment.

For instance, a process executing `open('/data/result.json')` does not imply `/data` is a standalone physical directory:

- If `/data` lies in the **container's writable layer**, the data depends on that layer's lifecycle and is normally lost when the container is removed.
- If `/data` is a **volume**, reads/writes go to a Docker-managed volume resource; data can persist after container removal.
- If `/data` is a **bind mount**, the container process accesses a Docker host file location mounted there, within configured permissions and mount options. On Docker Desktop, host paths may traverse file-sharing mechanisms between the workstation and Linux VM.

Attaching mounts can expose data or allow modifying host files if overly broad permissions are granted. Therefore, provide exact paths, read-only permissions where suitable, and run apps under a least-privileged UID/GID.

Another misconception is thinking `USER root` inside an image equals full administrative control over the entire host. In reality, process permissions are also shaped by user namespaces, capabilities, seccomp, security policies, and filesystems. However, on rootful Linux Docker **without user namespace remapping enabled**, UID 0 inside the container usually maps to UID 0 on the host. Other isolation mechanisms can block many operations, yet running as root inside a container should never be treated as safe by default. Running non-root, dropping capabilities, restricting mounts, and using user namespaces/rootless where suitable reduce impact if an app is exploited.

## 8. Comparing Containers and Virtual Machines at the Process Level

| Criterion | Linux Container | Traditional Virtual Machine |
| --- | --- | --- |
| Kernel handling app system calls | Linux kernel of the Docker host. | Separate guest OS kernel inside the VM. |
| Process view | Namespaces create isolated PID tables and visible resources. | Guest OS has its own process manager on the guest kernel. |
| CPU/RAM limits | Typically uses host cgroups and Docker runtime limits. | Hypervisor/VM manages resources allocated to VM, then guest kernel schedules further. |
| Filesystem | Image layers, writable layer, volumes, and mounts managed by host. | Typically has guest OS filesystems on virtual disks. |
| Kernel isolation level | Linux containers share the host kernel. | VMs have a virtualization boundary between guest and host kernels. |

Docker Desktop on Windows/macOS uses a Linux environment to run Linux containers, meaning an extra virtualization layer sits underneath. Viewed from **inside that Linux VM**, container processes are still Linux processes sharing the VM's Linux kernel. That is why `docker inspect .State.Pid` is not a native PID you can look up in Windows Task Manager or macOS Activity Monitor.

## 9. Operational Diagnostic Scenarios

| Symptom | Connection to Host OS | Approach |
| --- | --- | --- |
| `docker ps` shows container exited | Main process terminated, crashed, or was killed. | `docker ps -a`, `docker logs`, `docker inspect` fields `State.ExitCode`, `State.Error`, `State.OOMKilled`. |
| Container is `running` yet not serving HTTP | Main process is alive, yet app may not be bound to the right socket, is hung, or not ready. | Check logs, healthcheck, internal ports, `-p` mapping, connectivity, and timeouts; do not equate `running` with `ready`. |
| `ps` inside container does not show a host process | PID namespace limits visibility. | Compare `docker exec ... ps`, `docker top`, and `State.Pid`; share namespaces only when truly necessary. |
| App spawns many processes, zombies appear | Parent/PID 1 is not reaping child processes properly. | Inspect process tree, `wait()` handling, and consider `--init` or fixing the app. |
| Container gets killed under load | Kernel enforces memory limit or other OOM conditions trigger. | Check `docker stats`, cgroup limits, `OOMKilled`, and app logs; cross-check host metrics. |
| Files in container have unexpected permissions | UID/GID, user namespace, or bind mount maps permissions differently than expected. | Check `id` in container, ownership/mode, mount config, and UID/GID mapping. |
| PID visible via Docker yet missing on Windows/macOS | Linux container runs inside Docker Desktop's Linux environment. | Identify the actual Docker host and distinguish Linux VM PIDs from workstation native PIDs. |
| Container runs normally yet feels slow | CPU quota, I/O, memory, or resource contention on Docker host or VM layer. | Observe `docker stats`, app logs/metrics, and Docker host load; check cgroup limits before optimizing code. |

Inspecting mounts, namespaces, or cgroups directly under `/proc`/`/sys/fs/cgroup` requires understanding the Linux distro and cgroup version in use. Paths and formatting are not always identical across machines. Inspecting via `docker inspect`, `docker top`, and `docker stats` is generally a more consistent starting point for application operators.

## 10. Self-Check Exercises

1. A program has PID 1 inside a container and PID 4250 on the Linux Docker host. Is this one process or two? Which kernel mechanism explains the two PIDs?
2. Why is an application inside a container still affected when the Docker host runs out of RAM, even though the container has its own filesystem and hostname?
3. If `docker run -d` returns a container ID and then the container vanishes from `docker ps`, what behavior of the main process could explain this?
4. How do `--memory 256m`, `--pids-limit 64`, and the PID namespace perform different jobs?
5. When should `--init` be used? What changes regarding identifying PID 1?
6. Why does `docker inspect --format '{{.State.Pid}}'` on Docker Desktop not yield a PID you can look up directly in Windows Task Manager?
7. How does bind-mounting a host directory into a container affect the scope of data the app can access? What permission measures should be applied?
8. Why can enabling `--pid=host` merely so `ps` sees more processes weaken isolation?

### Reference Answers

- Question 1: **One process**, assigned PIDs in two PID namespaces.
- Questions 2 and 4: **cgroups and physical host resources** remain managed by the shared kernel; namespaces isolate visibility, not creating separate RAM or CPU.
- Questions 3 and 5: **the main process/PID 1 lifecycle** governs whether the container continues running; `--init` inserts an init process at the top of the namespace.
- Question 6: Docker Desktop runs Linux containers using a **Linux kernel inside a virtualized environment**.
- Questions 7 and 8: Mounts and PID namespace sharing can expand the scope of visible or accessible resources; apply **least privilege** based on actual needs.

Understanding this relationship helps learners read PIDs accurately, explain container exits, separate application bugs from kernel limits, and make sound decisions when operating Docker Engine, configuring resources, managing data, and securing the runtime environment.
