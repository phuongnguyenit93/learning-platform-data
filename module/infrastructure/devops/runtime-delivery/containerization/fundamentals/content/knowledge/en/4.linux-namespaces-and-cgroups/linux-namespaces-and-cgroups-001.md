# Linux Processes, Process Trees, and Their Relationship to Containers

In the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter, this lesson explains how Linux creates, manages, and links processes, and then connects those concepts to how containers operate. A container is not a miniature computer with its own kernel. Fundamentally, it is one or more Linux processes running on the host kernel, given an isolated view via namespaces and having their resources managed via cgroups.

This is the foundation of the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module: learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. To understand what a container actually does, one must first understand the processes managed by the kernel.

## Learning Objectives

After this lesson, learners can:

- Explain Linux processes, PIDs, PPIDs, threads, and the process tree.
- Describe the basic process lifecycle from creation to termination and status collection.
- Distinguish orphan processes from zombie processes.
- Explain how PID namespaces create a separate PID view for a container.
- Identify the special role of the PID 1 process inside a container and its impact on signals and child processes.
- Relate container runtimes, namespaces, and cgroups to actual application processes.
- Use Linux commands to observe processes on the host and inside containers.

## 1. What Is a Linux Process?

A process is an instance of a program being managed by the kernel for execution. A process has a virtual address space, execution state, identity information, access permissions, open file descriptors, and other associated resources. The kernel schedules the process's execution threads on CPUs and manages access to memory, devices, filesystems, and system services.

When a program is launched, the operating system creates a process with a PID (Process ID). A PID is a numeric identifier for a process within a PID namespace. On a typical Linux system, users usually observe PIDs in the host's initial PID namespace.

Some important attributes:

| Attribute | Meaning |
|---|---|
| PID | Process identifier within the observed PID namespace |
| PPID | PID of the parent process within the same namespace view |
| UID/GID | User and group identities used for permission checks |
| State | Current state such as running, sleeping, stopped, or zombie |
| Command | Program and arguments used to launch the process |
| File descriptors | References to open files, sockets, pipes, and I/O resources |
| Namespaces | Isolated views of PIDs, networking, mounts, users, and other resources |
| Cgroups | Grouping and control of resource usage such as CPU, memory, and I/O |

A PID is not a permanent global identifier. After a process terminates and is reaped, its PID can be reused. Therefore, when investigating an incident, you should combine the PID with the timestamp, command, parent, container, or associated cgroup.

## 2. Programs, Processes, and Threads

A **program** is code and data stored on a filesystem, for example `/usr/bin/nginx`. A **process** is a single execution instance of a program with its own state and resources. One executable file can be run multiple times to create multiple distinct processes.

A process can consist of one or more **threads**. Threads within the same process typically share an address space and many process resources, but each thread has its own stack, CPU state, and task identifier. In Linux, the kernel manages execution entities through tasks; threads are created with `clone()` flags to share certain resources with other threads.

For example, a web server may run a main process and spawn multiple threads to handle requests. Observation tools may display threads as separate lines depending on the flags used. Thus, the number of lines in `ps` does not always equal the number of applications or containers.

Some useful commands:

```bash
# List processes in full format
ps -ef

# Display the process tree
pstree -p

# View PID, PPID, state, and command
ps -eo pid,ppid,stat,user,comm,args --sort=ppid

# Display threads of a process
ps -T -p 1234

# View process information from procfs
cat /proc/1234/status
```

In these examples, replace `1234` with an actual PID. `pstree` may require installing an additional utility package on some distributions.

## 3. How Linux Creates and Terminates Processes

On Unix-like systems, new processes are typically created using system calls such as `fork()`, `vfork()`, or `clone()`. The child process initially inherits or shares certain state with the parent process depending on the mechanism used. Afterward, the process often calls `execve()` to replace the running program with a new executable.

Common model in a shell:

1. The shell is running with a PID.
2. When the user types a command, the shell creates a child process.
3. The child process calls `execve()` to run the requested program.
4. The shell may wait for the child process to finish using `wait()` or `waitpid()`, or return the prompt immediately if the command runs in the background.
5. When the child process exits, the kernel retains its exit status until the parent process reaps it via a wait operation.

```mermaid
flowchart TD
    A[Shell process] -->|fork/clone| B[Child process]
    B -->|execve| C[Program running]
    C -->|exit/_exit| D[Exited child state]
    D -->|wait/waitpid| E[Status collected]
    A -->|wait/waitpid| E
```

`fork()` creates a child process based on the calling process; `execve()` replaces the program image of the current process without creating a new PID. This is an important point: when a shell runs a command, the child process typically keeps the PID created during the fork even though the executing program has changed.

A terminating process can return an exit status. This value lets the parent process or shell know the execution result. By shell convention, an exit code of `0` usually indicates success, while a non-zero value indicates an error or a special state defined by the program.

## 4. Process Tree and Parent-Child Relationships

Linux processes have parent-child relationships. A process that creates another process is called the parent; the created process is the child. This relationship forms a process tree, with system processes at the root and application processes on the branches below.

On a Linux system, the userspace initialization process is usually PID 1 in the initial PID namespace. Depending on the distribution and boot setup, PID 1 may be `systemd`, `init`, or another init program. It launches or manages services and is responsible for adopting orphan processes that need reparenting.

Illustrative example:

```text
PID 1  systemd
  ├─ PID 700  sshd
  │    └─ PID 910  sshd: user session
  │         └─ PID 940  bash
  │              └─ PID 1010 sleep 300
  ├─ PID 820  containerd
  │    └─ PID 860 container-shim
  │         └─ PID 900 app
  └─ PID 1000 cron
```

This is only a simplified example; actual PIDs and process structures depend on the system. On a machine running systemd, you can view the process tree with `systemd-cgls` to better understand how systemd groups services by cgroup.

Parent-child relationships matter for lifecycle management. A parent can wait for a child to exit and collect its status. If the parent exits before the child, the child becomes an orphan and must be assigned to a process responsible for adopting it.

### Orphan Processes

An orphan is a process that is still running after its parent process has terminated. The kernel reassigns the orphan process to an appropriate process so that it can be managed and have its status collected upon exit. Typically this is the init process of the corresponding PID namespace; if a child subreaper is registered in the process tree, that process may adopt it first.

An orphan is not necessarily an error. Some daemonizing programs or supervisor models intentionally create child processes that outlive the initial parent. What matters is that every process tree has a process responsible for reaping the exit status of its children.

### Zombie Processes

A zombie is a process that has terminated, but its parent has not yet called `wait()` or `waitpid()` to collect its exit status. A zombie process no longer executes code and does not continue consuming CPU like a running process, yet it still retains an entry in the process table along with a small amount of information for the parent to read the exit status.

Zombies typically appear with state `Z` in `ps`. If the parent fails to reap exit statuses, zombies can persist for a long time and exhaust available PIDs or process count limits when many zombies accumulate. The proper fix is usually to update the parent to call wait, send an appropriate signal, or restart the supervisor according to procedure. Sending `SIGKILL` directly to a zombie does not resolve the issue because the process has already exited; you must address the parent holding its status.

## 5. How PID Namespaces Create a Separate PID View for Containers

A Linux namespace is a mechanism that isolates a process's view of certain system resources. A PID namespace creates a separate process identifier space. A single process can have different PIDs when observed from nested PID namespaces.

Example:

```text
Host PID namespace
  PID 1      systemd
  PID 2400   container runtime shim
  PID 2410   container init / app
  PID 2411   worker process

Container PID namespace
  PID 1      app
  PID 2      worker process
```

The `app` process may have PID `2410` when observed from the host, while having PID `1` inside the container's PID namespace. The worker process may have PID `2411` on the host and PID `2` inside the container. These are the exact same processes, viewed through two different namespaces.

PID namespaces are hierarchical. Processes in a child namespace are still visible from the parent namespace under the PIDs assigned by the parent namespace. Conversely, processes in a child namespace generally cannot see processes that exist only in the parent or sibling namespaces. The parent namespace can send signals to processes in the child namespace subject to Linux permission and signal rules.

A process can belong to multiple nested PID namespaces, holding one PID identity at each level. The `NSpid` field in `/proc/PID/status` helps observe the sequence of PIDs across namespaces from the appropriate view. For example:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' /proc/2410/status
```

`NSpid` can display multiple values, from the PID in the current observation namespace down to the PID in the innermost child namespace. The specific output depends on which namespace context the command reads `/proc` from.

## 6. The Special Role of PID 1 Inside a Container

In a new PID namespace, the first process created normally receives PID 1 and acts as the init process for that namespace. Inside a container, the main process configured via the image's `ENTRYPOINT` and `CMD`, or an overridden command when running the container, usually becomes PID 1 in the container namespace.

Example Dockerfile:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
CMD ["sh", "-c", "while true; do sleep 30; done"]
```

When running this image, the launched shell can become the PID 1 process in the container. If the shell spawns `sleep` as a child, the shell is responsible for reaping the child's status when it exits.

PID 1 has several special behaviors in Linux:

- It is the init process of the PID namespace and is responsible for adopting orphans in the namespace when no other suitable subreaper exists.
- It must handle signals deliberately. PID 1 does not necessarily follow the default termination behavior for certain signals the way regular processes do; applications should install signal handlers or use a lightweight init as an intermediary process.
- It needs to reap exited children via `wait()`/`waitpid()` to prevent zombies from accumulating.
- When the PID 1 process of a PID namespace terminates, the kernel terminates the remaining processes in that namespace; the container is typically considered stopped.

Therefore, running an application directly as PID 1 is suitable if the application properly handles signals and child processes. If the application does not do so, you can use a lightweight init such as `tini` or Docker's `--init` option to forward signals and reap zombies.

### Signals and Container Stop Commands

When running `docker stop`, Docker sends a stop signal (by default usually `SIGTERM`, configurable via image settings or options) to the container's main process and then waits for a grace period. If the process has still not stopped, Docker sends `SIGKILL` to terminate it. Podman uses a similar stop mechanism with configurable signal and timeout options.

An application running as PID 1 should catch the stop signal, finish necessary work, close connections, and exit within the allowed time. If an image uses a shell wrapper, the shell must forward signals to the application process. Using the exec form of `ENTRYPOINT`/`CMD` usually allows the application process to become the main process directly.

Example:

```dockerfile
# Prefer the exec form so the application process receives signals directly
ENTRYPOINT ["/usr/local/bin/server"]
```

If you need a shell to handle startup logic, use `exec` to replace the shell with the main program once finished:

```sh
#!/bin/sh
set -e

prepare-config
exec /usr/local/bin/server
```

## 7. How a Runtime Turns an Image into Container Processes

An image is an immutable filesystem template and metadata used to create a container. The container runtime receives the run configuration, prepares the filesystem, namespaces, cgroups, networking, mounts, and security constraints, and then launches the initial process.

A high-level flow:

```mermaid
flowchart TD
    A[Container image and config] --> B[Container engine]
    B --> C[Prepare root filesystem]
    C --> D[Create namespaces]
    D --> E[Attach cgroups and resource limits]
    E --> F[Configure mounts, network, and security]
    F --> G[Launch first process]
    G --> H[PID 1 in container namespace]
    H --> I[Child processes and threads]
```

On Linux, a low-level runtime such as `runc` typically executes the configuration according to the OCI Runtime Specification. A higher-level engine or runtime such as containerd manages the lifecycle, images, and coordinates invoking the low-level runtime. The exact sequence and components depend on the engine, runtime, and system configuration.

A container can hold multiple processes. For example, the main process may launch workers, helpers, or subprocesses. These processes share certain container namespaces and cgroups as configured, while still having their own PIDs and states. A container is typically managed as a single lifecycle unit; when the main process exits, the engine generally considers the container stopped and handles any remaining processes according to runtime mechanics.

### A Container Is Not Necessarily a Single Process

Some simple examples run only a single process inside a container, but that is not a technical limit. A container can run multiple processes and threads. What matters is that container design clearly defines the main process and how child processes, signals, logs, and shutdown are managed.

The `docker exec` command creates an additional process inside a running container. The exec process does not replace the main process and does not become PID 1. It is typically created within the namespaces and cgroups associated with the container, according to engine configuration.

## 8. PID Namespaces and Cgroups Solve Two Different Problems

A PID namespace controls process identifier visibility and which processes can be seen. Cgroups group processes to account for, allocate, or limit resources. The two mechanisms are typically used together in containers, yet serve distinct purposes.

| Mechanism | Question Answered | Example Impact |
|---|---|---|
| PID namespace | Which PIDs does a process see, and which processes can it observe? | The application sees itself as PID 1 inside the container |
| Mount namespace | Which mount tree does the process see? | The container has its own root filesystem and mount points |
| Network namespace | Which network interfaces, routes, and ports does the process see? | The container has its own network interfaces and IP address |
| User namespace | How are UIDs/GIDs mapped? | UID 0 inside the container can map to an unprivileged UID on the host |
| Cgroups | How many resources can a group of processes consume? | Limiting the container's CPU and memory |

Cgroups do not create separate PIDs and do not hide processes from `ps`. Conversely, a PID namespace does not by itself limit CPU or memory. A container can have its own PID namespace and still require cgroups to enforce resource limits.

Linux cgroups v1 and v2 have different organizational models. Cgroups v2 uses a unified hierarchy with controllers enabled according to kernel configuration. The runtime places container processes into the appropriate cgroup to track or limit CPU, memory, I/O, and process count. The exact configuration depends on systemd, the kernel, the runtime, and host permissions.

## 9. Observing Processes from the Host and Inside the Container

### On the Host

The following commands help observe processes and parent-child relationships:

```bash
# Host-wide process tree
pstree -ap

# Processes with PID and PPID
ps -eo pid,ppid,stat,user,comm,args --forest

# View a process's namespaces
ls -l /proc/2410/ns

# View PIDs across namespaces
grep -E '^(Pid|PPid|NSpid):' /proc/2410/status

# View a process's cgroup
cat /proc/2410/cgroup
```

Replace `2410` with the host PID of the process to inspect. The symlinks under `/proc/PID/ns` indicate namespace IDs; two processes with the same namespace inode for a given namespace type typically share that namespace.

### Inside the Container

You can run a shell or inspection commands inside the container:

```bash
docker exec -it web sh
ps -ef
cat /proc/1/status
```

Minimal images may not include `ps`, `pstree`, or a shell. In that case, use `docker top` from the host or an appropriate debugging tool:

```bash
docker top web
docker inspect --format '{{.State.Pid}}' web
```

`docker inspect` returns the main process's PID from the host perspective (on a suitable Linux environment). You can then inspect `/proc/PID/status` or the namespaces of that PID on the host.

With Podman, the equivalent commands are typically:

```bash
podman top web
podman inspect --format '{{.State.Pid}}' web
podman exec -it web sh
```

The displayed output depends on tooling, permissions, and rootless/rootful environments. When using Docker Desktop on macOS or Windows, the host PID of a Linux container belongs to the Linux environment managed by Desktop, not necessarily a PID directly inspectable in the desktop OS's `/proc`.

## 10. Example: Tracing the Process Tree in a Container

Suppose a web application launches a server process, and the server spawns two workers:

```text
Host view
PID 1       systemd
  └─ PID 3100 containerd-shim
       └─ PID 3110 server
            ├─ PID 3111 worker-1
            └─ PID 3112 worker-2

Container PID namespace view
PID 1       server
  ├─ PID 2 worker-1
  └─ PID 3 worker-2
```

An operator sees host PIDs `3110`, `3111`, `3112`, while the application inside the container sees `1`, `2`, `3`. When running:

```bash
docker exec web ps -ef
```

the `ps` command runs as a new process inside the container. It may appear with another PID inside the namespace and have a parent matching how the engine creates exec processes. It does not replace `server`, which remains PID 1.

If `server` exits, the container typically transitions to a stopped state. If `server` spawns workers but fails to reap exited workers, zombies can appear in the container namespace. If `server` exits before the workers, the workers may be adopted by the namespace's PID 1 or an appropriate subreaper. This illustrates how the design of the main process directly impacts a container's ability to shut down cleanly.

## 11. Common Misconceptions

### A container is a virtual machine with its own PID 1

A separate PID 1 is simply a view created by the PID namespace. Containers still share the host kernel; container processes are scheduled and managed by the host kernel.

### Every container has exactly one process

A container is typically organized around one main process, but that process can spawn multiple child processes and threads. `docker exec` also creates additional processes in a running container.

### PIDs inside a container match PIDs on the host

PID namespaces allow the same process to have different PIDs across nested namespaces. Use `/proc/PID/status`, the `NSpid` field, `docker top`, or `docker inspect` to correlate them.

### A zombie is a running process that needs SIGKILL

A zombie has already terminated and is no longer executing. The parent must call wait to collect its exit status. Sending SIGKILL to a zombie does not address the root cause.

### Orphan processes and zombie processes are the same

An orphan is still running after losing its original parent; a zombie has terminated but has not yet been reaped by its parent. The two states have different causes and remedies.

### PID 1 in a container always handles signals like a regular process

PID 1 has special rules in Linux. The main application must handle signals and reap children properly; otherwise, use a lightweight init or a wrapper with signal forwarding.

### PID namespaces also limit CPU and memory

A PID namespace isolates the process view. Cgroups are the mechanism that groups, accounts for, and limits resources. Containers usually need both mechanisms.

## Self-Check

1. When a shell runs an external command, what are the roles of `fork()`, `execve()`, and `waitpid()`?
2. What is the difference between an orphan and a zombie? Which component is responsible for adopting or reaping their status?
3. Why can a process be PID 1 inside a container while having a larger PID on the host?
4. What can happen if the PID 1 process in a container does not forward signals or reap child processes?
5. How does `docker exec` create a new process, and why does that process not replace PID 1?
6. What two different problems do PID namespaces and cgroups solve?
7. When a container process encounters an issue, which tools can you use to correlate PID, PPID, namespaces, and cgroups from the host?

By understanding the process tree, PID namespaces, and the role of PID 1, learners can explain which processes a container is running, how the kernel views them, and why the runtime must coordinate namespaces with cgroups to provide a controlled execution environment.
