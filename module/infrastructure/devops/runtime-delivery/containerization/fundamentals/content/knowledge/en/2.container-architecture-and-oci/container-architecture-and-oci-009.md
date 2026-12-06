# Runtime Processes on the Host and Application Processes in the Container

> **Chapter:** Container Ecosystem Architecture and OCI Standards

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. To understand how a container actually runs, it is essential to distinguish two groups of processes: **runtime service processes running on the host** and **application processes created inside the container environment**.

These two groups have a control and lifecycle-management relationship, yet hold distinct responsibilities. The runtime on the host receives requests, prepares the isolated environment, and launches the process. The application then runs as a normal Linux process, managed by the same kernel, while placed inside the namespaces, cgroups, filesystem, and security policies configured by the runtime.

## 1. The Runtime Is a System of Processes on the Host

The term "runtime" can refer to a specific component or the entire software layer responsible for creating and managing containers. When operating Docker Engine or Kubernetes, administrators routinely encounter multiple distinct processes: CLI, daemon, container manager, shim, and OCI runtime. They collaborate to turn a container creation request into a running application process.

In the common Docker Engine architecture on Linux, the main components are:

- **Docker CLI (`docker`):** the program users invoke from the terminal. The CLI sends requests via the Docker Engine API to the daemon.
- **Docker daemon (`dockerd`):** a service process on the host providing the API and orchestrating operations such as creating containers, managing images, networks, volumes, and integrating with `containerd`.
- **containerd:** the daemon managing container lifecycles and related tasks such as images, snapshots, and tasks. It provides an interface for upper components and uses a shim and OCI runtime at the execution layer.
- **containerd-shim:** an intermediary process attached to a container or task group depending on the implementation. The shim maintains the link to the container process, handles I/O and exit status, and keeps the container lifecycle less directly dependent on the `containerd` daemon process.
- **OCI runtime, typically `runc`:** an execution tool conforming to the Open Container Initiative Runtime Specification. It configures the execution environment and creates the process with the requested namespaces, cgroups, root filesystem, and security settings.
- **Linux kernel:** performs process creation and scheduling, and manages memory, filesystems, networking, namespaces, cgroups, and system calls.

The diagram below depicts a typical path when running a container with Docker on Linux:

```mermaid
flowchart TB
    U["Operator"]
    CLI["docker CLI"]
    D["dockerd"]
    C["containerd"]
    S["containerd-shim"]
    R["runc / OCI runtime"]
    K["Linux kernel"]
    A["Application process in container"]
    U --> CLI
    CLI -->|"Docker Engine API"| D
    D --> C
    C --> S
    S -->|"create / start task"| R
    R -->|"configure namespaces, cgroups, rootfs"| K
    K --> A
    S -. "monitor task and I/O" .-> A
```

This is a common architectural model to explain component responsibilities. Exact process details, protocols, and shim grouping may vary by Docker, `containerd`, runtime version, and operating system.

## 2. Flow of Creating and Launching an Application Process

When a user runs the command:

```bash
docker run --name web-demo -d -p 8080:80 nginx:stable
```

The CLI does not directly create the Nginx process with a single system call. It sends a request to the Docker daemon. Runtime components sequentially prepare resources and instruct the kernel to create the application process.

The generalized flow consists of these steps:

1. **CLI sends request.** The Docker CLI parses flags and sends a container create/run request to the Docker Engine API.
2. **Daemon processes request.** `dockerd` validates the request, checks configuration, and coordinates with `containerd` to manage the container.
3. **Prepare image and filesystem.** If the image is not present, the system pulls the required layers from the registry. The snapshotter prepares the container filesystem by combining image layers and a writable layer as supported by the runtime.
4. **Prepare execution configuration.** The runtime receives configuration for command, environment, user, mounts, networking, resource limits, namespaces, and security policies.
5. **Create shim and invoke OCI runtime.** `containerd` launches the shim. The shim uses an OCI runtime like `runc` to create and start the task per the configuration.
6. **Kernel creates process.** The kernel applies the requested settings, places the process in the appropriate namespaces and cgroups, and sets up the root filesystem, permissions, and other attributes.
7. **Application begins running.** The application process executes the image's entrypoint or command. Once creation and startup complete, the `runc` process normally exits; the shim remains alive to manage the task.
8. **Runtime tracks lifecycle.** The shim and `containerd` expose status, I/O, and exit results to upper management layers.

A key point is that `runc` is typically a short-lived process during container creation or startup. It is not the application process and normally does not remain in the process tree as a parent process throughout Nginx's lifetime. The shim is typically the host process that lives alongside the container task to provide necessary management functions.

## 3. Which Processes Run on the Host, Which Run in the Container?

A Linux container is not a mini virtual machine booting a full guest operating system. The application process inside a container is still a Linux process managed by the host kernel. The runtime gives it an isolated view and set of limits using kernel mechanisms.

They can be distinguished by location and responsibility:

| Component / Process | Where It Runs | Primary Responsibility |
|---|---|---|
| `docker` CLI | User's terminal environment | Sends container management requests |
| `dockerd` | Host running Docker Engine | Receives API calls and orchestrates operations |
| `containerd` | Host | Manages images, snapshots, and task lifecycle |
| `containerd-shim` | Host | Bridges runtime and task, manages I/O and task state |
| `runc` | Host, typically short-lived | Creates or starts containers per OCI |
| `nginx`, `java`, `node`, or other app | Host process table, inside container namespaces | Performs application work |
| Linux kernel | Host kernel or backend VM kernel | Manages all processes and resources |

The application process has a PID in the container's PID namespace as well as a PID visible to the host. These two PIDs can differ. For instance, the application may see itself as PID 1 inside the container, while the host sees that exact process as PID 24871.

```text
View from the host (initial PID namespace)
----------------------------------------
PID 1       systemd
  ├─ 820    dockerd
  │   └─ 1160   containerd
  │       └─ 24010  containerd-shim
  │           └─ 24871  nginx
  └─ 900    sshd

View inside the container
----------------------------
PID 1       nginx
```

This is an illustrative example, not a fixed process tree. On a real host, shims may be organized differently; the application process may spawn workers, child processes, or use multiple processes. Exact structure also depends on the runtime and configured PID namespace.

In Linux, PID namespaces form a hierarchy. A single process can have multiple PID values represented at different namespace levels. The host in a parent namespace sees the container process by its host PID; processes inside see only PIDs within their namespace. On Linux, the `NSpid` field in `/proc/<host-pid>/status` can display the PID chain across namespace levels.

## 4. How Are Namespaces and cgroups Attached to the Application Process?

The runtime on the host creates or joins namespaces and places the application process into the right scopes. Namespaces govern what the process can see; cgroups organize and limit the resources the process uses.

### 4.1. Namespaces Shape the Process's View

When a container is created, the runtime can configure namespaces such as:

- **PID namespace:** the process has its own PID space, typically seeing the main process as PID 1.
- **Mount namespace:** the process has its own mount tree, where the image's root filesystem is presented as `/`.
- **Network namespace:** the process uses interfaces, IP addresses, routes, and ports belonging to the configured network namespace.
- **UTS namespace:** the process can see a dedicated hostname.
- **IPC namespace:** scopes certain inter-process communication mechanisms.
- **User namespace:** can map UIDs/GIDs inside the container to different UIDs/GIDs on the host.
- **Cgroup namespace:** can provide a dedicated view of the cgroup hierarchy.

Not every container creates a separate namespace for every resource type. For instance, a container can share a network namespace with another container or with the host when configuration requests it. Therefore, inspect actual configuration rather than inferring full isolation purely from the label "container."

### 4.2. Cgroups Constrain Process Groups

The runtime places the application process into a configured cgroup. A cgroup can enforce limits on CPU, memory, PID count, and I/O. If the application spawns child processes, child processes generally inherit membership in the same cgroup unless explicitly moved by configuration or another operation.

Distinguish their roles: namespaces adjust resource visibility and naming; cgroups track, group, and regulate resource usage. Both are enforced by the kernel. They are not standalone processes running inside the container.

For example, a container's memory limit applies to the process group in the cgroup. If the main application spawns multiple workers, group consumption can be accounted together per cgroup configuration. When the limit is exceeded, the kernel may trigger memory pressure handling or OOM termination within the relevant scope.

## 5. Special Role of PID 1 Inside a Container

Within the container's PID namespace, the first process created in that namespace typically receives PID 1. This process is usually the main application, such as Nginx, Java, or a launcher script. PID 1 inside a container is not PID 1 of the host.

PID 1 carries special responsibilities:

- **Receiving stop signals:** when the runtime requests stopping a container, signals are typically sent to the main process. The application must handle signals like `SIGTERM` to close connections, flush writes, and release resources.
- **Reaping orphaned processes:** PID 1 is responsible for adopting and reaping the exit status of orphaned child processes reparented to it. Without proper handling, zombie processes can accumulate.
- **Determining container lifecycle:** when the main process exits, the container task normally transitions to an exited state. The runtime records the exit code so the management layer can decide whether to restart it.

An application written to run directly as PID 1 might not handle signals or child processes the way a full init system does. For workloads spawning many child processes, a lightweight init such as `tini` or the runtime's init option can be used to forward signals and reap orphaned processes.

The following Dockerfile example runs a Java application directly in exec form:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Exec form lets the runtime start the Java process as the main process instead of placing an intermediate shell as parent. When the container receives a stop signal, the signal can be delivered directly to the Java process per the runtime's mechanism. The application still needs appropriate shutdown handling logic.

If writing an entrypoint as a shell script, use `exec` to replace the shell with the application:

```sh
#!/bin/sh
exec java -jar /app/app.jar
```

If the shell simply invokes `java -jar ...` without `exec`, the shell may remain alive as the parent process. Depending on how the shell and application handle signals, the main process might not receive stop signals as operators expect.

## 6. Runtime and Application Have Different Lifecycles

Runtime daemons normally stay up long-term to accept many management requests. Application processes are created per container and can exit while the daemon continues running.

Illustrative scenarios:

| Event | Runtime Processes on Host | Application Process in Container |
|---|---|---|
| Create container | Daemon, `containerd`, and shim perform create operations | Not running yet until task is started |
| Container running | Runtime services continue serving containers | Application and child processes are running |
| Application exits | Runtime records state and exit code | Main process exited; container task transitions to exited state |
| Stop container | Runtime requests task stop and collects result | Receives stop signal; may be forcefully killed after timeout |
| Restart container | Runtime creates or starts task per policy | A new application process is created; PID may change |
| Management daemon restarts | Depending on architecture, shim may keep task running and daemon can reconnect | Application process may keep running |

When running `docker stop`, Docker typically sends `SIGTERM` to the main process, waits for a configured grace period, and then sends `SIGKILL` if the process has not exited. The timeout can be adjusted with the appropriate command flag. Applications should handle `SIGTERM` and complete shutdown within that window.

A container with a restart policy can be restarted after the main process exits. When that happens, the runtime creates a new execution; do not assume the old process's PID or in-memory state is preserved. Data that must survive across runs should be placed in volumes or suitable storage systems.

## 7. When Running Kubernetes, How Are Runtime Processes Organized?

Kubernetes uses the Container Runtime Interface (CRI) for `kubelet` to communicate with the runtime on each node. Two common choices are `containerd` and CRI-O. They can use an OCI runtime such as `runc` to execute containers.

Generalized flow:

```mermaid
sequenceDiagram
    participant K as kubelet
    participant CRI as CRI runtime service
    participant S as containerd-shim / runtime shim
    participant O as OCI runtime
    participant L as Linux kernel
    participant A as Container application
    K->>CRI: Request container creation and startup
    CRI->>S: Prepare task and shim
    S->>O: Create container per OCI
    O->>L: Set up namespaces, cgroups, rootfs
    L->>A: Launch application process
    O-->>S: Launch operation complete
    S-->>CRI: Task status and result
    CRI-->>K: Return result via CRI
```

In a Kubernetes configuration using `containerd` directly, the Docker daemon is not on the mandatory container execution path. `kubelet` sends requests over CRI to the runtime service. The runtime service and shim manage the task, after which the OCI runtime configures the environment and launches the application process.

This explains why a Kubernetes node can run containers without needing `dockerd`. The Docker CLI can still be useful in development environments or when working with Docker Engine, yet Kubernetes does not need the Docker daemon to run containers when nodes use another CRI runtime.

## 8. Observing Processes from the Host and from Inside the Container

Both perspectives complement one another. The in-container perspective shows what processes and resources the application sees. The host perspective lets operators see the actual kernel-scheduled processes and managing runtime processes.

Common commands with Docker:

```bash
# View processes belonging to the container from Docker's perspective
docker top web-demo

# View detailed container configuration and state
docker inspect web-demo

# Open a shell inside the container to observe the PID namespace
docker exec -it web-demo sh

# Inside container: view processes visible to the current namespace
ps -ef
```

On a Linux host, system tools can be used:

```bash
# View process tree with parent-child relationships
ps -eo pid,ppid,stat,comm,args --forest

# View common runtime processes
pgrep -a 'dockerd|containerd|containerd-shim|runc'

# For a specific host PID, inspect PIDs across namespace levels
grep '^NSpid:' /proc/24871/status
```

The commands above are examples; exact process names, access permissions, and available tools vary by environment. PID `24871` is illustrative only—replace it with an actual PID. Some systems may not have `pgrep`, `ps`, or `grep` installed with the exact flags shown.

When analyzing output, note:

- `docker top` displays processes associated with the container according to runtime-collected data; it is not the full process tree of the entire host.
- `ps` inside a container usually displays only processes visible within its PID namespace.
- `ps` on the host can display the application process with its host PID, even when that process is PID 1 inside the container.
- `docker inspect` describes the container object's configuration and state; it does not replace checking the process table, namespaces, and cgroups on the host.
- Not seeing `runc` in the list of running processes does not mean the container is not using an OCI runtime. `runc` normally exits after finishing startup operations.

## 9. Common Operational Scenarios

**Container is running but application is unresponsive.** Check container status, logs, main process, workers, and resources. The runtime may be operating normally while the application is hung or failing to listen on the expected port.

**Container exits immediately after starting.** Check exit code and logs. A container normally ends when its main process exits; if the command finishes immediately or the entrypoint is misconfigured, the container stops even though the image is valid.

**Application does not stop when given a stop command.** Check whether the application receives and handles `SIGTERM`, whether an intermediate shell is present in the entrypoint, and whether shutdown exceeds the grace period. A lightweight init can be used if the application spawns child processes without reaping them.

**Host sees more processes than the container.** This can be normal because the host sees runtime processes, shims, and applications in the host namespace; the container only sees its own PID scope.

**The `containerd` or Docker daemon is restarted.** Impact depends on version, deployment setup, and runtime shim. Shims are designed to reduce running tasks' direct dependency on the `containerd` daemon; however, verify recovery behavior and actual platform state before assuming every container will always continue uninterrupted.

## 10. Misconceptions to Avoid

**"The application process runs inside its own virtual machine."** Native Linux containers run processes on the host kernel. Namespaces and cgroups create an isolated environment for the process without creating a guest kernel.

**"runc is a process that runs for the entire application lifetime."** `runc` normally performs create or start operations and then exits. The shim and other management components maintain the link to the task.

**"Every container process has the same PID on the host and inside the container."** PIDs are mapped across PID namespace levels. PID 1 inside the container can carry a different PID on the host.

**"Docker daemon is the application process inside the container."** `dockerd` is a management service on the host. Applications like Nginx or Java are separate processes launched by the runtime.

**"Containers stop when the runtime daemon stops."** Task lifecycles can be sustained via the shim depending on runtime and configuration. Distinguish a management daemon failure from the application process actually exiting.

**"Just having the application running means the container is operating properly."** Monitor application health, child processes, shutdown signals, resource limits, and host-side observability as well.

## 11. Conclusion

Runtime processes on the host are responsible for accepting requests, preparing images and filesystems, configuring namespaces/cgroups, launching tasks, and tracking container lifecycles. Application processes are created by the kernel as genuine Linux processes; they run inside configured namespaces and cgroups while holding their own container PID and a corresponding host PID.

When operating containers, distinguish the management daemon, shim, OCI runtime, and application process. Understanding these relationships properly helps read process trees, troubleshoot startup failures, investigate resource issues, design safe shutdowns, and explain why containers still depend on the host kernel.
