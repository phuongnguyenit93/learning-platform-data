# PID Namespaces and the Difference Between Container PIDs and Host PIDs

A Linux process can carry different PIDs when observed from different PID namespaces. Consequently, the same application can see itself as PID `1` inside a container while the host operating system sees that process as PID `28471`. This is normal behavior of Linux PID namespaces, the mechanism that creates a dedicated process identifier space for each group of processes.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications using images, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. The PID namespace is an important part of the isolation boundary: it controls how processes are numbered, seen, and managed within the process tree. Understanding PID mapping helps correctly interpret outputs from `ps`, `docker top`, and `docker inspect`, and diagnose process-related issues inside containers.

## 1. What Is a PID and What Problem Does a PID Namespace Solve?

A PID (Process Identifier) is a numeric identifier assigned by the kernel to a process within a PID namespace. Tools such as `ps`, `top`, `kill`, and various interfaces under `/proc` use PIDs to reference processes.

If every container shared the same PID space with the host, processes inside a container could see the process list of the host and other containers. Applications would also have to share a single PID number space. This reduces isolation and can cause conflicts when software assumes its main process has PID `1`.

A PID namespace allows the kernel to maintain a separate view of the process tree and PIDs. Each namespace has its own numbering space starting at PID `1`. A process belonging to a child namespace is still a process of the same Linux kernel; the kernel simply presents it with a different PID when observed from different namespaces.

```mermaid
flowchart TB
    H[Host PID namespace] --> C[Container PID namespace]
    C --> P1[Container PID 1<br/>main application]
    C --> P2[Container PID 2<br/>worker]
    H --> O[Other host processes]
    H --> V[Host sees main application<br/>PID 28471]
```

PID `28471` in the diagram is for illustration only. Actual PIDs are assigned by the kernel and can change each time a container is created.

## 2. A Single Process Can Have Multiple PIDs

PID namespaces are organized in a parent-child hierarchy. The system's starting namespace is usually called the initial PID namespace. When a child PID namespace is created, processes inside that namespace receive their own PIDs while also retaining corresponding PIDs in all ancestor namespaces.

A process in a child namespace has one identifier in its own namespace and one identifier in each ancestor namespace. Therefore, the same process can have:

- PID `28471` when viewed from the host's PID namespace.
- PID `1` when viewed from the container's PID namespace.

The following example describes the same process from two perspectives:

| Perspective | PID | Meaning |
|---|---:|---|
| Inside the container | `1` | First process of the container's PID namespace |
| On the Linux host | `28471` | PID of that process in the initial PID namespace |

PIDs in each namespace are allocated and managed independently. Having PID `1` in a container does not mean the host also gets a new PID `1` process. The host's PID `1` remains the system's init process, typically `systemd` on many modern Linux distributions.

### 2.1. Nested Namespaces

PID namespaces can be nested across multiple levels. For example, a process may reside in child namespace A, and namespace A may reside inside child namespace B of the host. That process has a distinct PID at all three levels. Each namespace displays only the processes belonging to itself and its descendant namespaces according to hierarchical rules.

```mermaid
flowchart TD
    H[Host PID namespace<br/>PID 28471] --> A[Container A PID namespace<br/>PID 12]
    A --> B[Nested inner PID namespace<br/>PID 1]
    B --> W[Worker process]
```

In this example, the worker process can be seen as PID `28471` from the host, PID `12` from namespace A, and PID `1` from namespace B. A process in a child namespace cannot look upward to list processes belonging to a parent namespace through its PID view.

### 2.2. PID and PPID Also Depend on Perspective

PPID (Parent Process ID) is the PID of the parent process. Because PIDs are mapped per namespace, the displayed PPID also depends on the observer's perspective. A process can show different parent PIDs when observed from the host versus from inside the container.

If the parent process resides outside the child process's PID namespace, the parent-child relationship still exists in the kernel, but inside the child namespace the PPID may display as `0` because the parent process has no visible identifier in that namespace. When the parent process exits, the kernel transfers the orphan process to the init process or an appropriate child subreaper within the namespace.

## 3. Process Visibility and Control Permissions

The PID namespace affects which processes a process can observe. When `/proc` is mounted appropriately for the container's PID namespace, tools like `ps` and `top` inside the container display only the processes within that namespace's view.

A process in a child PID namespace:

- Sees processes in its own namespace and descendant namespaces according to hierarchical rules.
- Cannot list processes belonging only to parent or sibling namespaces via its PID view.
- Cannot use a PID from its child namespace to directly reference a process that exists only in a parent namespace.
- Can manage processes within its visible scope if other permission checks and security policies allow it.

Processes in a parent namespace can see processes in child namespaces. The ability to send signals or act on a process remains subject to Linux permission rules, capabilities, user namespaces, and other security mechanisms. A PID namespace establishes an identifier and visibility boundary; it does not replace the entire authorization model.

The kernel exposes the namespace interface via `/proc/<pid>/ns/pid`. This is a symbolic link to the PID namespace object. You can compare these paths to determine whether two processes belong to the same PID namespace: the same namespace object has the same inode identifier in the kernel's representation.

## 4. The Special Role of PID 1 Inside a Container

When a new PID namespace is created, the first process created in that namespace receives PID `1`. Inside a container, the PID `1` process is usually the image's `ENTRYPOINT` or `CMD`, or a small init program started by the runtime.

PID `1` holds important responsibilities:

1. **Acting as the root process of the namespace:** other processes in the namespace are spawned from it or from the process tree beneath it.
2. **Adopting orphan processes:** when a parent process exits, orphaned child processes are reparented to the namespace's init or an appropriate child subreaper.
3. **Reaping zombie processes:** init must call `wait()` or appropriate variants to collect the exit status of terminated child processes.
4. **Handling stop signals:** PID `1` follows special kernel signal-handling rules, so an application running directly as PID `1` must actively handle stop signals.

### 4.1. Why Should an Application Running as PID 1 Handle Signals?

The init process of a PID namespace has special behavior regarding signals with default actions. Certain signals do not cause PID `1` to terminate via their default action as they would for an ordinary process, apart from special cases such as `SIGKILL` and `SIGSTOP`. Therefore, an application running directly as PID `1` should install handlers for the signals it needs to process, especially stop signals.

When an operator runs:

```bash
docker stop web
```

Docker sends a stop signal (by default `SIGTERM`, unless a different stop signal is configured) to the container's main process. If the PID `1` process does not handle the signal appropriately, the container may keep running until the timeout expires; the Engine then sends `SIGKILL` to terminate the container.

Thus, the application should handle `SIGTERM`, stop accepting new work, complete or cancel in-flight work cleanly, close connections, and exit. If the application is wrapped by a shell script, the script must forward signals properly.

### 4.2. Using the Exec Form So the Application Process Receives Signals

In a Dockerfile, the exec form makes the application process become the main process instead of running beneath a shell wrapper that does not forward signals:

```dockerfile
FROM alpine:3.20
COPY server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

With the shell form, for example:

```dockerfile
ENTRYPOINT /usr/local/bin/server
```

Docker typically runs the command via `/bin/sh -c`. In that case, the shell can become PID `1`; if the script does not `exec` the application or forward signals, the application may not receive the stop signal as intended.

If a container needs to manage multiple child processes, you can use a lightweight init:

```bash
docker run --init --name web my-web-image
```

The `--init` option instructs Docker to run a small init process as PID `1`. This init forwards signals and reaps exited child processes, while the main application runs at a subsequent PID, typically PID `2`. The application should still handle stop signals properly.

### 4.3. What Happens When PID 1 Exits?

If the init process of a PID namespace terminates, the kernel sends `SIGKILL` to the remaining processes in the namespace. That namespace can no longer create new processes. In Docker, when the main process exits, the container transitions to the stopped state; the Engine and runtime clean up associated resources according to the container lifecycle.

## 5. How PID Namespaces Are Created and Used

Linux provides system calls to create or join namespaces. When a PID namespace is created, new child processes are placed into the new namespace. Two common mechanisms at the kernel level are:

- `clone()` with the `CLONE_NEWPID` flag: creates a child process in a new PID namespace.
- `unshare()` with the `CLONE_NEWPID` flag: creates a new PID namespace for subsequent child processes of the calling process; the calling process itself remains in the old namespace.

A process can join another PID namespace using `setns()`, but the PID namespace change applies to child processes created afterward; the calling process's own PID does not change mid-execution.

The container runtime coordinates creating namespaces before launching the container process. The runtime also prepares the filesystem, mounts a `/proc` instance reflecting the PID namespace, and configures other isolation mechanisms such as mount, network, and user namespaces and cgroups.

Docker normally creates a separate PID namespace for each container. There are two PID namespace sharing configurations to know:

| Configuration | Behavior |
|---|---|
| Default | Container has its own PID namespace |
| `--pid=host` | Container uses the host Engine's PID namespace |
| `--pid=container:<name-or-id>` | Container shares the PID namespace with the specified container |

Example of running a container sharing the host's PID namespace on Linux:

```bash
docker run --rm --pid=host alpine ps
```

The container can see the host Engine's process tree. This configuration can be useful for monitoring or system diagnostics tools, though it reduces isolation and must be granted appropriate permissions.

Example of two containers sharing a PID namespace:

```bash
docker run -d --name app alpine sleep 600
docker run --rm --pid=container:app alpine ps -ef
```

The second container sees the processes of container `app` because both share the same PID namespace. When sharing a PID namespace, containers can observe and interact with each other's processes according to kernel permissions and active security policies.

On Docker Desktop, `--pid=host` refers to the PID namespace of the Linux backend environment running the Engine. Those PIDs are not necessarily PIDs of corresponding processes on the Windows or macOS host.

## 6. Observing PIDs from Inside the Container and from the Host

Hands-on observation is the easiest way to see the same process carrying two different PIDs. The example below creates a container running `sleep` in the background:

```bash
docker run -d --name pid-demo alpine sleep 600
```

### 6.1. Viewing the PID Inside the Container

Run:

```bash
docker exec pid-demo ps -o pid,ppid,comm
```

Illustrative output:

```text
PID   PPID  COMMAND
1     0     sleep
```

The `sleep` command is the first process of the container's PID namespace, so it has PID `1`. A PPID of `0` indicates that its parent process does not have a visible PID within this namespace.

You can inspect PID `1` process details via procfs:

```bash
docker exec pid-demo sh -c 'cat /proc/1/status | grep -E "^(Name|Pid|PPid|NSpid):"'
```

The `Pid`, `PPid`, and `NSpid` fields help observe process identifiers. Exact `NSpid` output depends on the procfs view and kernel.

### 6.2. Getting the PID Seen by the Host

On a Linux host, retrieve the PID of the container's init process:

```bash
host_pid="$(docker inspect --format '{{.State.Pid}}' pid-demo)"
echo "$host_pid"
```

The `.State.Pid` field in Docker Engine's inspect output on Linux is the PID of the container init process as seen from the host. For example, the output might be `28471`.

View that process from the host:

```bash
ps -o pid,ppid,comm -p "$host_pid"
docker top pid-demo -eo pid,ppid,comm
```

Illustrative output:

```text
PID     PPID    COMMAND
28471   28390   sleep
```

Inside the container, the `sleep` process has PID `1`; on the host, the same process has PID `28471`. `docker top` displays processes from the host view of the Engine managing the container.

### 6.3. Viewing PID Mapping via NSpid

On a Linux host, read the process status file:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$host_pid/status"
```

On modern Linux kernels, the `NSpid` field lists the process's PIDs across each PID namespace layer in the namespace tree. Illustrative output when observed from the host:

```text
Name:   sleep
Pid:    28471
PPid:   28390
NSpid:  28471  1
```

In this example, the process has PID `28471` in the host's PID namespace and PID `1` in the container's PID namespace. `NSpid` is very useful when a process resides across multiple nested PID namespaces.

### 6.4. Comparing PID Namespace Identifiers

On a Linux host, you can inspect the namespace of the container process and that of the current shell:

```bash
readlink "/proc/$host_pid/ns/pid"
readlink /proc/self/ns/pid
```

The two paths usually appear in the form `pid:[402653xxxx]`. If two processes belong to the same PID namespace, their namespace identifiers will match. If different, the inode numbers in the symbolic links will normally differ.

You can list PID namespaces on the system with:

```bash
lsns -t pid
```

Or filter by process:

```bash
lsns -t pid -p "$host_pid"
```

These commands require running on a Linux host with the appropriate `util-linux` tools. In Docker Desktop, `/proc` paths and PIDs returned by Docker Engine belong to the Linux backend; direct inspection from the host OS may not apply.

After practicing, remove the test container:

```bash
docker rm -f pid-demo
```

## 7. PID Namespaces and Cgroups Solve Two Different Problems

PID namespaces and cgroups are commonly used together in containers, yet serve separate purposes:

| Mechanism | Primary Question | Example |
|---|---|---|
| PID namespace | How are processes seen and numbered? | The container sees its main process as PID `1` |
| cgroups | How many resources can a process group consume at most? | Limiting CPU, memory, or task count |

A PID namespace isolates the view of processes and the PID space. Cgroups track, group, and enforce resource limits for processes. The `pids` cgroup controller can limit the number of tasks a cgroup is allowed to create.

For example, limiting the number of processes/tasks in a container:

```bash
docker run --rm --pids-limit 100 alpine sh -c 'sleep 300 & wait'
```

Depending on the Engine version and host cgroup configuration, this limit is enforced via the pids controller. It limits the number of tasks; it does not determine what number process PIDs start from, nor does it replace the PID namespace.

Similarly, memory or CPU limits are configured using options such as `--memory` and `--cpus`. A container with its own PID namespace can still consume large amounts of CPU or memory without appropriate resource limits.

## 8. A PID Namespace Is Not a Virtual Machine

Both containers and virtual machines can create environments where applications see a separate process tree, yet their underlying mechanisms differ.

| Characteristic | Container with PID Namespace | Virtual Machine |
|---|---|---|
| Kernel | Shares the Linux host kernel | Has its own kernel inside the guest OS |
| PIDs | PIDs are mapped per namespace on the same kernel | PIDs belong to the guest OS; the host hypervisor does not share the same PID space |
| Process isolation | Relies on namespaces, cgroups, and kernel security mechanisms | Relies on VM boundaries and hypervisor mechanisms, plus guest security layers |
| Startup | Creates namespaces and processes on the running kernel | Boots a guest operating system |
| Operational overhead | Typically lighter because no separate guest kernel is needed | Typically requires additional resources for the guest OS and kernel |

A PID namespace does not create a new kernel. It only changes the view and process identifiers on the same Linux kernel. Therefore, kernel bugs or host security misconfigurations can affect multiple containers simultaneously.

## 9. Security and Operational Considerations

A PID namespace adds a useful layer of isolation, but ultimate protection depends on the entire container and host configuration.

- Avoid using `--pid=host` if the application does not need to observe the host's process tree.
- Exercise caution when sharing a PID namespace between containers because processes in those containers can observe and interact with one another according to granted permissions.
- Do not mount `/proc` from the host into a container in a way that exposes the host process view beyond evaluated needs.
- Combine PID namespaces with user namespaces, least-privilege capabilities, seccomp, AppArmor or SELinux, and appropriate cgroups.
- Ensure the PID `1` process handles stop signals and reaps child processes; use `--init` when an application requires a small init process.
- Use `docker top`, `docker inspect`, and `/proc/<pid>/status` to correlate host and container views when diagnosing issues.
- Remember that host PIDs can change when a container is recreated; do not store ephemeral PIDs as long-lived container identifiers.

A PID namespace also does not hide information exposed through bind mounts, sockets, devices, or other host interfaces. Mount configurations and access permissions must be reviewed alongside namespaces.

## 10. Key Takeaways

- A PID is a process identifier within a PID namespace; the same process can have different PIDs on the host and inside a container.
- PID namespaces are organized in a parent-child tree; a process in a child namespace has corresponding PIDs in ancestor namespaces.
- Inside a container, the main process usually has PID `1`; the host sees that process under a different PID.
- PID `1` is responsible for handling signals and reaping child processes; if it exits, the kernel terminates the remaining processes in the namespace.
- `/proc`, `NSpid`, `docker top`, `docker inspect`, and `/proc/<pid>/ns/pid` help observe and correlate PIDs.
- `--pid=host` and `--pid=container:<name-or-id>` change how a container shares a PID namespace.
- PID namespaces control process visibility; cgroups control and limit resources.
- Containers still share the Linux kernel with the host, so a PID namespace is not equivalent to a virtual machine.

By distinguishing container PIDs from host PIDs, operators can read process trees accurately, send signals to the right targets, and verify the isolation boundaries applied to a container.
