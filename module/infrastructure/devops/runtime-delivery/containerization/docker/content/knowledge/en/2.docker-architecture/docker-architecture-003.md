# Roles of containerd and Runtime in the Container Execution Chain

When running `docker run`, Docker does not directly turn an image into a process in a single operation. Docker Engine receives the request, prepares the container configuration, and delegates lifecycle management and process startup to lower-level components, notably **`containerd`**, **`containerd-shim`**, and an **OCI runtime** such as **`runc`**. Understanding these responsibility boundaries helps pinpoint root causes when a container fails to be created, exits unexpectedly, runs out of resources, or hits isolation errors.

> **Scope:** This lesson focuses on Linux containers orchestrated by Docker Engine. On Docker Desktop running Linux containers, management processes and the Linux kernel typically reside inside Docker Desktop's Linux VM. Windows containers use different runtime and isolation mechanisms.

## 1. Components in the Architecture

### 1.1. Overview Diagram

```mermaid
flowchart TD
    A["docker CLI / Docker Compose / API caller"] --> B["Docker Engine API: dockerd"]
    B --> C["containerd: manages container and task lifecycle"]
    C --> D["containerd-shim: monitors task and I/O"]
    D --> E["runc: low-level OCI runtime"]
    E --> F["Linux kernel: namespaces, cgroups, mounts, security"]
    F --> G["Application process inside container"]
    D -. "keeps connection, collects exit status" .-> G
    B -. "prepares network, volume, Docker config" .-> H["Docker networking / storage / logging"]
    C -. "when using containerd image store" .-> I["Content store and snapshotter"]
```

The arrows show **responsibility relationships**, not an assertion that every component is always a separate OS process. For example, Docker Engine has an experimental mode that embeds the containerd server inside the `dockerd` process; containerd and shim functions are still present. In common deployments, `dockerd`, `containerd`, the shim, and the application are distinct processes.

| Component | Primary Responsibility | Do Not Confuse With |
| --- | --- | --- |
| `docker` CLI, Compose | Sends requests to Docker Engine API; Compose translates multi-service descriptions into Docker operations | Does not directly create Linux namespaces or cgroups |
| `dockerd` (Docker daemon) | Exposes Engine API; manages Docker objects, container configuration, networks, volumes, and operational policies | Not a low-level OCI runtime |
| `containerd` | Provides API to manage containers/tasks; coordinates images/snapshots (depending on config), creates and orchestrates shims | Not the application program running inside the container |
| `containerd-shim` | Acts as bridge between containerd and runtime; maintains I/O, tracks processes, captures exit status, handles lifecycle operations | Not an image or Dockerfile; typically continues running after `runc` exits |
| `runc` (common default) | Reads OCI runtime configuration and performs create, run, `exec`, or stop process operations on request | Not a long-running daemon keeping all containers alive |
| Linux kernel | Executes processes, enforces resource controls and isolation via namespaces, cgroups, mounts, capabilities, seccomp, LSM | Containers share the Linux kernel of the Linux environment where they run |

A useful way to remember by duty: **Docker Engine decides what to run and how to configure it; containerd manages tasks; the shim keeps communication open and observes the task; runc performs the create/start process steps; the Linux kernel executes and enforces isolation.**

### 1.2. Distinguishing Two Meanings of "Runtime"

The term **container runtime** is used at two levels:

- **High-level runtime**: containerd provides management interfaces for lifecycle, images, and snapshots via its services.
- **Low-level OCI runtime**: runc takes an **OCI runtime bundle** (typically containing a root filesystem and `config.json`) and sets up the environment to run container processes.

In the common runtime v2 configuration, the `io.containerd.runc.v2` plugin causes containerd to launch a shim binary named `containerd-shim-runc-v2`. This shim then invokes `runc`. The containerd plugin name, shim name, and OCI runtime binary name are related but **not identical**.

## 2. What Happens When Running `docker run`?

Consider this example:

```bash
docker run -d --name runtime-demo --memory=128m --pids-limit=64 \
  --read-only --tmpfs /tmp \
  busybox:1.36 sleep 3600
```

This command requests running a `sleep` process in the background, capping memory and PIDs, setting the root filesystem to read-only, and creating a writable `tmpfs` at `/tmp`. The conceptual flow is:

1. **Client sends request.** The CLI calls the Docker Engine API. `dockerd` receives the image, startup command, resource limits, security settings, container name, and other parameters.
2. **Resolve image and root filesystem.** If the image is not yet available, Engine pulls it from the registry per configuration. Image layers are prepared into a filesystem with a container-specific writable layer; details depend on the active image store and snapshotter/storage driver.
3. **Prepare Docker configuration.** Engine merges image configuration (`ENTRYPOINT`, `CMD`, environment variables, user, working directory) with `docker run` flags; coordinates setting up networking, bind mounts/volumes, and resource limits.
4. **Hand off to containerd.** Engine asks containerd to orchestrate creation/startup of the container and its corresponding **task**. In containerd terminology, container metadata and the executing task are two distinct concepts.
5. **Shim is initialized.** Containerd uses the selected runtime plugin to launch a shim, such as `containerd-shim-runc-v2`. The shim receives lifecycle commands over an internal protocol and prepares to invoke the OCI runtime.
6. **OCI runtime sets up the container.** The shim invokes runc with the OCI configuration. runc works with the kernel to create or join namespaces, set up mounts/root filesystem, cgroups, privileges, syscall filters, and the process according to supported config.
7. **Application process starts running.** The `sleep` process becomes the container's main process. `runc` completes its work and can exit; the container does not require a continuously running `runc` process.
8. **Shim and upper management layers continue working.** The shim monitors process lifecycle, retains needed I/O streams, and reports exit events to containerd; Docker Engine exposes `logs`, `exec`, `stop`, and `inspect` at the high-level API.
9. **When the container terminates**, exit code and events propagate up the management layers. Removing the container and releasing snapshots/mounts, networking, and resources follow Docker policies and commands such as `docker rm` or `--rm`.

> `docker run` can be understood as combining **creating** and **starting** a container. Splitting it into `docker create` followed by `docker start` clearly reveals a container that has been declared without a running process yet.

### Three Common Misconceptions

**An image is not a running container.** An image holds filesystem contents along with startup metadata. One image can instantiate multiple independent containers; each container has its own state, processes, resources, and writable layer.

**`runc` is not the application's PID 1 process.** `runc` typically only executes create, start, or auxiliary operations and exits. PID 1 *inside the container's PID namespace* is the process determined by the image configuration/run command. That PID may differ from the PID visible on the Linux host.

**"Creating namespaces" alone does not create complete isolation.** Network namespaces and Docker bridge/network drivers, bind mounts/volumes, seccomp policies, AppArmor/SELinux, and cgroup controllers must all be configured properly. The kernel is what enforces those boundaries.

## 3. How Do containerd, Shim, and the OCI Runtime Coordinate?

### 3.1. containerd: Managing Containers, Tasks, and Events

containerd is a daemon/service suite with an API focused on container lifecycle management. Useful concepts:

| Concept | How to Understand It |
| --- | --- |
| **Container metadata** | Identity and specification needed for a container object; existing does not mean running |
| **Task** | Execution entity containing the main process and related `exec` processes |
| **Content store** | Stores content by digest, such as image blobs, when used by the image store/snapshotter |
| **Snapshotter** | Prepares filesystem snapshots from layers, backing the container's root filesystem |
| **Events** | Emits events like task start and exit; upper layers can observe and update state |
| **containerd namespace** | Logical partition separating metadata, objects, and tasks between clients of containerd |

**A containerd namespace is not a Linux namespace.** For example, the name `moby` may appear in a Docker-managed containerd instance; that is a partitioning scope for containerd objects. By contrast, **PID**, **mount**, **network**, **IPC**, **UTS**, **user**, and **cgroup namespaces** are isolation mechanisms provided by the Linux kernel.

When Docker Engine enables the **containerd image store**, containerd manages image content and filesystems via its content store/snapshotter. With Engine 29.0 and later on *fresh installations*, Docker uses this backend by default; systems upgraded from older versions may still use the **classic image store** with a graph driver like `overlay2` until explicitly migrated. Therefore, you cannot conclude "Docker always uses containerd snapshotters to store images" merely from seeing a `containerd` process. The two responsibilities—**image storage** and **runtime lifecycle**—must be checked separately.

### 3.2. Shim: Keeping the Container Alive and Observable

The shim normally remains alive while the task runs, even after the `runc` invocation finishes. It helps:

- Hold and forward required process I/O and terminal streams.
- Monitor task status, collect exit codes, and handle child process reaping per runtime design.
- Execute lifecycle requests, such as launching additional processes inside the container, via the runtime v2 interface.
- Decouple task lifecycle from the containerd management process; enabling containerd to reconnect after restarts in supported scenarios.

The number of shims and how tasks are organized can vary by plugin/runtime. In standard Docker + runc configurations, you typically observe a shim serving each container.

**Do not deduce that containers definitely stay running if `dockerd` stops.** Whether containers remain running when the Docker daemon is unavailable also depends on operational mode, especially the `live-restore` option. Shim behavior explains the underlying mechanism, but does not replace high-availability planning for Docker Engine.

### 3.3. runc: Turning OCI Config into a Linux Process

**OCI (Open Container Initiative)** standardizes several independent interfaces, including:

- **OCI Image Specification**: format for describing images, manifests, configurations, and content layers.
- **OCI Runtime Specification**: how to describe a container's execution environment and lifecycle, including `config.json`.
- **OCI Distribution Specification**: protocol for exchanging images with registries.

Inside an OCI runtime bundle, `config.json` typically describes the program to run, environment variables, user, root directory, mounts, namespaces, and resource/privilege restrictions. A **shortened example to illustrate structure, not a complete runnable bundle**:

```json
{
  "ociVersion": "1.2.0",
  "process": {
    "terminal": false,
    "args": ["/bin/sleep", "3600"],
    "cwd": "/",
    "env": ["PATH=/usr/bin:/bin"]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "linux": {
    "namespaces": [
      {"type": "pid"},
      {"type": "mount"},
      {"type": "network"}
    ]
  }
}
```

Docker Engine/containerd generates the appropriate runtime config; normal operators **do not need to hand-write OCI bundles**. runc takes the config and executes lifecycle steps such as creating and starting the process. When `docker exec` is invoked, the management layers use the runtime mechanism to spawn **an additional process inside an existing container**; that operation does not create a new container.

### 3.4. What Does the Kernel Enforce?

| Linux Mechanism | Practical Effect Example |
| --- | --- |
| PID namespace | Processes see an isolated PID tree; PID 1 in the container may be a different PID on the host |
| Mount namespace and root filesystem | Container sees a mount hierarchy matching the image plus granted bind mounts/volumes |
| Network namespace | Isolates interfaces, IP addresses, routing tables, and sockets; Docker configures corresponding network connectivity |
| Cgroups | Accounts for and limits resources like memory, CPU, and process count when controllers and configuration allow |
| Capabilities | Reduces process privileges compared to traditional full root privileges |
| Seccomp, AppArmor/SELinux, and LSMs | Filters syscalls and/or enforces mandatory policies depending on host and configuration |

This is why a container is **not automatically equivalent to a virtual machine**: container processes remain processes executed by the same Linux kernel. VMs have a virtualization layer with their own guest kernel; runtimes such as Kata Containers can use VMs as an isolation layer, so you should not apply the exact same shared-kernel model to every alternative runtime.

## 4. Who Handles What in Operations?

| Scenario | Primary Component | Indicator or Command |
| --- | --- | --- |
| Build image from Dockerfile | Docker Build/BuildKit | `docker build`; creates an image before running |
| Launch multiple services | Compose calls Engine API; Engine/containerd/runtime run each container | `docker compose up -d` |
| Pull, store, and unpack images | Engine's image store, possibly containerd store/snapshotter | `docker pull`, `docker info` |
| Create and run container processes | Engine → containerd → shim → OCI runtime → kernel | `docker run`, `docker start` |
| Add a process to a container | Engine/containerd/shim/runtime | `docker exec` |
| Control memory, CPU, PIDs | Docker flags passed down to runtime; kernel cgroups enforce | `docker stats`, `docker inspect` |
| Connect container to bridge network | Docker networking coordinating with runtime/kernel network namespace | `docker network inspect` |
| Mount volumes/bind mounts | Docker Engine manages mappings; runtime/kernel sets up mounts | `docker inspect` `Mounts` field |
| Collect process exit code | Shim/containerd reports state up to Engine | `docker inspect` `State` field |

Responsibility for **networks** and **volumes** illustrates a key point: runc receives the environment configuration to construct, but that does not mean runc itself decides DNS, IP addresses, Docker network rules, or the full lifecycle of Docker volumes.

## 5. Hands-On: Observing the Runtime Chain

The following commands run on a machine with a working Docker Engine and permission to use the Docker CLI. Examples use the Linux container `busybox:1.36` and do not require publishing network ports.

### Step 1: Check Default Runtime and Create a Container

```bash
docker info --format '{{.DefaultRuntime}}'
docker run -d --name runtime-demo --memory=128m --pids-limit=64 \
  --read-only --tmpfs /tmp \
  busybox:1.36 sleep 3600
docker ps --filter name=runtime-demo
```

On a standard Linux system, the default runtime is typically `runc`. If an alternative runtime is configured, the output may differ. `docker run` returns the container ID; `docker ps` shows the container and its running state.

### Step 2: Read State and PID Reported by Docker

```bash
docker inspect --format '{{.State.Status}}' runtime-demo
docker inspect --format '{{.State.Pid}}' runtime-demo
docker inspect --format '{{.State.OOMKilled}}' runtime-demo
docker top runtime-demo
docker stats --no-stream runtime-demo
```

- `State.Pid` is the PID of the main process from the perspective of the Linux host running Engine; on Docker Desktop Linux containers, that is the PID inside the Linux VM, not necessarily a PID on your personal computer's OS.
- `docker top` lists processes belonging to the container; `docker stats` displays resource usage.
- `State.OOMKilled` indicates whether Docker recorded the container being OOM-killed. Exit code `137` alone only tells you the process received `SIGKILL` in many cases, which is insufficient to conclude memory exhaustion as the cause.

### Step 3: Spawn a New Process *Inside the Same Container*

```bash
docker exec runtime-demo sh -c 'echo "PID inside container: $$"; ps'
docker inspect --format '{{.State.Pid}}' runtime-demo
```

`docker exec` adds a process within the existing container's isolated environment. It does not create another Docker container object and does not change the PID of the main process. On an actual Linux host, you can inspect management processes with this read-only command:

```bash
ps -eo pid,ppid,comm,args | grep -E 'dockerd|containerd|shim|runc'
```

You will normally see `dockerd`, `containerd`, and related shims. You will likely **not** see `runc` because `runc` processes are short-lived. With Docker Desktop, you must inspect inside the Engine's Linux environment to see this process chain; on Engine versions with embedded containerd, a separate `containerd` process may not exist.

### Step 4: Stop and Clean Up

```bash
docker stop runtime-demo
docker inspect --format '{{.State.Status}} (exit={{.State.ExitCode}})' runtime-demo
docker rm runtime-demo
```

`docker stop` by default sends an appropriate stop signal to the main process and waits for a period before forcing termination if needed. After removing the container, the `busybox:1.36` image may still remain in the local image store.

## 6. Layer-by-Layer Troubleshooting

Instead of treating every container failure as a "Docker error", identify which layer the command reached:

| Symptom | Layer to Check First | How to Verify |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | CLI ↔ Engine API; daemon or socket permissions | `docker info`, Docker service status, Docker context |
| Registry auth, DNS, TLS error pulling image | Registry/network/image store | `docker pull <image>`, registry/proxy config, network connectivity |
| `failed to create task`, `OCI runtime create failed` | containerd/shim/OCI runtime plus mount, privilege, and cgroup config | Read full error message, `docker inspect`, relevant daemon/containerd logs |
| Container created but exits immediately | Main process and `ENTRYPOINT`/`CMD` config | `docker ps -a`, `docker logs`, `docker inspect` `State` field |
| Container gets killed or misses resource targets | Kernel cgroups, Docker limits, host load | `docker stats`, `docker inspect` `HostConfig` / `State.OOMKilled` |
| App runs but port is unreachable | Docker networking, port publishing, firewall, app config | `docker port`, `docker network inspect`, check which address the app listens on |
| Cannot read/write data through mount | Bind mount/volume, filesystem permissions, read-only setting | `docker inspect` `Mounts` field, permissions on host/container path |

Distinguish two failure stages:

1. **Failed to create task**: the application likely never ran, so `docker logs` may be empty; check errors returned from the Engine, daemon, containerd/shim, or OCI runtime.
2. **Task ran and then exited**: prioritize application logs, exit code, OOM, healthcheck, and stop signals. `docker inspect` and `docker logs` are usually far more useful than tracing back into runc.

For example: `OCI runtime create failed: ... permission denied` can stem from a mount, executable, security policy, or host privilege issue. The phrase "OCI runtime" locates the **stage** of failure; the detailed cause following it determines the fix. Do not reflexively disable seccomp or run with `--privileged`.

## 7. Implications for Performance, Security, and Reliability

**Performance.** containerd and shims offload direct process management work from the Engine; the snapshotter determines how image layers are accessed. Container startup time also depends on image pulling, unpacking/snapshotting, mount and network setup, and application startup time. Changing runtimes will not necessarily speed up containers if the bottleneck lies in the registry, filesystem, or application.

**Resources.** Flags like `--memory`, `--cpus`, and `--pids-limit` are interpreted by Docker and passed down to the appropriate system mechanism; cgroups actually enforce the limits. Enforcement authority and level of support depend on the kernel, cgroups version, and Docker environment.

**Security.** The OCI runtime sets up namespaces, filesystems, and privilege-restricting mechanisms, but does not guarantee absolute safety by itself. Measures to combine include trusted and scanned images, running as an unprivileged user, dropping unnecessary capabilities, using a read-only filesystem where suitable, limiting CPU/memory/PIDs, and restricting Docker socket access. Anyone with full control over a rootful Docker daemon generally holds very broad privileges on the host.

**Availability.** Shims decouple running tasks from certain management processes, yet overall reliability still depends on the Docker daemon, `live-restore` configuration, restart policies, storage/network health, and application process liveness. These factors must be verified independently in production operations.

**Runtimes other than runc.** Docker Engine supports configuring alternative runtimes, such as `crun` (an OCI runtime), or solutions like gVisor and Kata Containers through appropriate integration mechanisms. Not every runtime yields the exact same isolation model; switching runtimes can change performance, kernel compatibility, and security boundaries. Check `docker info` and the runtime's documentation before choosing.

## 8. Self-Check Questions

1. Why can a container keep running after the `runc` invocation finishes? What does the shim do during that time?
2. An image exists, yet the container cannot create its task. Would you inspect Docker Engine, containerd/shim, or application logs first, and why?
3. What is the difference between a **containerd namespace** and a **Linux PID/network namespace**?
4. Two Docker hosts both use containerd to run tasks. Why might the way they store images and use snapshotters differ?
5. A container returns exit code `137`. What additional evidence is needed before concluding the container was OOM-killed?

**Extension exercise:** Split `docker run` into `docker create` and `docker start`. Compare the output of `docker inspect --format '{{.State.Status}}'` at each point. Explain the difference between **container metadata** and a **running task** based on your observations.

## References

- [Docker Docs — Alternative container runtimes](https://docs.docker.com/engine/daemon/alternative-runtimes/): default runtime and integrating alternative runtimes.
- [Docker Docs — containerd image store](https://docs.docker.com/engine/storage/containerd/): distinguishing containerd image store from classic store, snapshotters, and image storage.
- [Docker Docs — Run containerd in the Docker daemon](https://docs.docker.com/engine/daemon/embedded-containerd/): experimental embedded containerd mode.
- [containerd — Runtime v2](https://containerd.io/docs/main/runtime-v2/): boundaries between containerd, shim, and runtime engine.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) and [runc](https://github.com/opencontainers/runc): runtime spec and standard OCI runtime implementation.
