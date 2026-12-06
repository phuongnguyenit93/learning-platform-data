# Roles of containerd, Shim, and Low-Level Runtimes Such as runc or crun

Within the chapter **Container Ecosystem Architecture and OCI Standards**, the module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while also practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. To understand how a container is launched, it is necessary to distinguish the roles of the container engine, `containerd`, the shim, and the low-level runtime.

In a common architecture on Linux, **containerd** manages the container lifecycle and related resources; **containerd-shim** acts as an intermediary attached to the container process, allowing the process to keep running when the `containerd` daemon needs to restart; and **runc** or **crun** performs the steps to create the isolated environment according to OCI configuration and asks the kernel to start the process. These components work together to turn an image and configuration into a running process.

## 1. Overview of Container Execution Architecture

A command like `docker run` or a request from Kubernetes does not directly create namespaces, mount filesystems, and launch processes on its own. The request passes through management layers, each responsible for a set of tasks. The diagram below illustrates a common path when Docker Engine uses `containerd` on Linux:

```mermaid
flowchart TD
    A[Operator / Docker CLI] --> B[Docker Engine API]
    B --> C[containerd]
    C --> D[containerd-shim]
    D --> E[runc or crun]
    E --> F[Linux kernel]
    F --> G[Application process inside container]
    C --> H[Image store and content store]
    C --> I[Snapshotter and root filesystem]
    C --> J[Network / volume via integrated components]
```

In this diagram, `containerd` orchestrates work and stores management state; the shim maintains the management connection with the container process; the low-level runtime sets up the initial environment; and the kernel executes the process and provides isolation mechanisms. Implementation details vary depending on the container engine, runtime, version, and operating system. The diagram focuses on the Linux model with `containerd` and an OCI runtime.

When using Kubernetes, the path typically starts from `kubelet`. `kubelet` sends requests over the Container Runtime Interface (CRI) to the `containerd` CRI plugin. This plugin translates the requests into `containerd` operations, after which `containerd` and the shim coordinate with the low-level runtime to run workloads. Thus, Kubernetes does not need to invoke `runc` directly for each container; it works through the configured runtime interface.

```mermaid
flowchart TD
    A[Kubelet] --> B[CRI: RunPodSandbox / CreateContainer / StartContainer]
    B --> C[containerd CRI plugin]
    C --> D[containerd task and snapshot]
    D --> E[containerd-shim]
    E --> F[runc or crun]
    F --> G[Linux kernel]
    G --> H[Container process]
```

## 2. What Is containerd and What Does It Handle?

`containerd` is a high-level container runtime focused on managing the container lifecycle and the components required to distribute, prepare, and run containers. It is designed as a background service (daemon) with an API for other systems to integrate with. Docker Engine and Kubernetes can both use `containerd` as their execution management component.

`containerd` handles the following main groups of tasks:

- **Image and content management:** receiving images, storing metadata, managing content-addressed blobs, and preparing filesystem layers to build the container's root filesystem.
- **Snapshot management:** coordinating with snapshotters to create, mount, and manage filesystem snapshots. A snapshotter may use an overlay filesystem or another suitable storage mechanism.
- **Container and task management:** storing configuration, metadata, and management state; creating tasks to represent the process or group of processes being executed.
- **Runtime orchestration:** selecting the runtime handler, creating the shim, and instructing the low-level runtime to perform operations per the OCI specification.
- **Lifecycle management:** providing operations to create, start, pause, resume, terminate, and delete tasks/containers according to runtime and platform capabilities.
- **Platform integration:** exposing APIs and plugins for systems such as Docker Engine or the Kubernetes CRI plugin to consume.

`containerd` is not synonymous with the entire Docker platform. Docker Engine provides additional APIs and user experience, including the `docker` command, product-level management features, and other integrated components. `containerd` focuses on container lifecycle management at the underlying layer. A system can use `containerd` without Docker Engine.

### Container Records and Tasks

In `containerd`, it is important to distinguish a **container** object from a **task**:

| Concept | Meaning | Example State |
| --- | --- | --- |
| Container | Metadata describing the container: image, snapshot/root filesystem, runtime configuration, and management info | Can exist even before a process is running |
| Task | Execution entity attached to a container, representing the process launched by the runtime | Created, Running, Paused, Stopped depending on state |

This separation is useful because the container's configuration and filesystem can be prepared ahead of time, while the task is created and started at a different moment. When a task finishes, the container metadata may remain so operators can inspect or remove it according to procedures. Therefore, an existing container record does not necessarily mean the application is running.

### APIs and Plugins

`containerd` provides APIs for clients and integrating components. Its plugin architecture allows adding or selecting capabilities such as snapshotters, content services, runtimes, and other components. For example, a system might use the `overlayfs` snapshotter to manage filesystems on Linux; another configuration might use a snapshotter suited to the environment's storage backend.

In real-world deployments, choosing a snapshotter and runtime handler affects how filesystems are created, how workloads are launched, and which platform features can be used. Operators should inspect the `containerd` configuration of their actual environment rather than assuming every host has the same plugins or socket paths.

## 3. What Is a Shim and Why Is It Needed?

A **shim** is an intermediary process that sits between `containerd` and the container process. In the `containerd` runtime v2 architecture, `containerd` launches a shim corresponding to the runtime handler. The shim communicates with `containerd` over an internal protocol, typically `ttrpc`, and works with the low-level runtime to create or manage the container process.

The shim solves a critical lifecycle problem: the managing daemon should not become the sole parent process whose survival directly determines whether containers stay alive. When `containerd` must restart or be upgraded, the shim can continue managing the container process and reconnect execution state once `containerd` comes back up. As a result, restarting the `containerd` daemon does not automatically force all running containers to stop.

The shim typically handles the following responsibilities:

- Maintaining the management process attached to the container or workload according to the runtime handler.
- Communicating with `containerd` to receive requests and report task status.
- Monitoring the container process, capturing exit status, and assisting with child process reaping when needed.
- Managing or forwarding standard input, standard output, and standard error streams as configured.
- Invoking the low-level runtime to create, start, or execute initial lifecycle operations.
- Maintaining the ability to manage the container process while the `containerd` daemon is temporarily unavailable.

The shim should not be understood as another container or as a runtime that completely replaces `runc`/`crun`. The shim is a lifecycle maintenance and coordination layer; the low-level runtime executes the OCI environment setup steps. How shim processes are organized can vary by runtime handler: the common `runc` model uses one shim per container, whereas some specialized runtimes may organize shims per sandbox or workload group.

### How Does Shim Differ from dockershim?

Two similar-looking names are easily confused:

- **containerd-shim** is a component of the `containerd` architecture sitting between `containerd` and the container process.
- **dockershim** was a historical integration layer that allowed `kubelet` to talk to Docker Engine via CRI. Kubernetes removed the built-in `dockershim` from `kubelet` in version 1.24; that does not mean `containerd-shim` was removed. These are two different components at different places in the architecture.

When reading documentation or logs, identify which shim is being discussed. Confusing `dockershim` with `containerd-shim` can lead to misdiagnosing the request path of container creation.

## 4. Low-Level Runtimes: runc and crun

A low-level runtime takes a container configuration conforming to the OCI Runtime Specification and performs the operations needed to create a process in an isolated environment. On Linux, these operations typically include setting up namespaces, cgroups, mounts, root filesystem, credentials, capabilities, system call filters, and process settings before calling `exec` on the target program.

Two commonly encountered runtimes are `runc` and `crun`.

### runc

`runc` is an implementation of the OCI Runtime Specification widely used across the container ecosystem. It performs container create, start, terminate, and delete operations according to the runtime configuration. Many platforms rely on `runc` through `containerd` or other management layers.

In the typical model, `runc` is invoked to execute initial lifecycle operations and then exits; the shim continues running to monitor the container process and communicate with `containerd`. Therefore, do not assume a persistent `runc` process exists for the entire lifetime of a running container.

### crun

`crun` is also an OCI runtime implementation, written in C. It can be used in place of `runc` in supported environments and runtime handlers. `crun` is designed to be lightweight and may offer lower startup latency or memory consumption in some scenarios; actual results depend on workload, kernel configuration, storage, and integration.

`crun` is not a container engine. It does not replace `containerd`'s image management, content store, snapshots, or high-level lifecycle management. It fulfills the low-level OCI runtime role, similar to the position `runc` holds.

### Role Comparison

| Component | Architectural Layer | Primary Responsibility | Typical Lifecycle |
| --- | --- | --- | --- |
| containerd | High-level runtime | Manage images, snapshots, metadata, tasks, and orchestrate runtimes | Long-running background service |
| containerd-shim | Intermediary layer per runtime handler | Maintain management link to container process, track state and I/O | Lives alongside the task/container lifecycle per runtime design |
| runc | Low-level runtime | Execute OCI lifecycle, set up isolated environment, and launch process | Typically invoked for an operation and exits |
| crun | Low-level runtime | Execute OCI lifecycle as an alternative to runc | Typically invoked for an operation and exits |

## 5. How Does the OCI Runtime Specification Connect These Components?

The Open Container Initiative (OCI) publishes specifications enabling different tools to exchange images and execute containers under a shared contract. For this topic, the key specification is the **OCI Runtime Specification**.

An OCI runtime bundle typically contains:

- `config.json`: describes runtime configuration, including process, root filesystem, mounts, namespaces, cgroups, hooks, Linux capabilities, and related settings.
- `rootfs` directory: the root filesystem used by the container process.

The runtime receives the bundle and performs operations following the OCI lifecycle. Common operations include:

1. `create`: creates the runtime container and prepares the process per the configuration, without yet executing the main program.
2. `start`: allows the created process to begin executing.
3. `state`: queries the runtime container state.
4. `kill`: sends a signal to the process inside the container.
5. `delete`: removes runtime state after the container has stopped as requested.

The low-level runtime does not need to know whether a user typed `docker run`, Kubernetes created a Pod, or another orchestrator sent the request. It receives configuration following the OCI contract and performs its part. The high-level management layer is responsible for preparing the image, filesystem, and configuration, and calling the runtime in the right sequence.

For example, a bundle might contain a simplified illustrative configuration like the following. This is only an excerpt to show structure; a real `config.json` requires mandatory fields and values suited to the environment:

```json
{
  "ociVersion": "1.0.2",
  "process": {
    "terminal": false,
    "args": ["/usr/bin/my-service"],
    "cwd": "/",
    "env": ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin"]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "linux": {
    "namespaces": [
      {"type": "pid"},
      {"type": "mount"},
      {"type": "network"},
      {"type": "uts"},
      {"type": "ipc"}
    ]
  }
}
```

The runtime translates configuration fields into system operations. For example, `process.args` specifies the program and arguments to run; `root.path` points to the root filesystem; namespaces instruct the runtime to create the corresponding isolated views. The runtime can also configure users, capabilities, seccomp, cgroups, and mounts per the full configuration.

## 6. Sequence of Creating and Running a Container via containerd

A general execution flow can be broken down into the stages below. Internal details vary by version and runtime handler, while responsibilities across layers remain relatively stable.

```mermaid
sequenceDiagram
    participant Client as Docker Engine / CRI plugin
    participant C as containerd
    participant S as containerd-shim
    participant R as runc / crun
    participant K as Linux kernel
    Client->>C: Request container and task creation
    C->>C: Prepare image, snapshot, rootfs, and metadata
    C->>S: Launch shim and send task config
    S->>R: create per OCI bundle
    R->>K: Set up namespaces, mounts, cgroups, credentials
    K-->>R: Process environment prepared
    R-->>S: Return create result
    S->>R: start
    R->>K: Execute application process
    K-->>S: Monitor process and exit status
    S-->>C: Report task state
    C-->>Client: Return operation result
```

Each stage can be explained as follows:

**Receiving the request.** Docker Engine or the CRI plugin sends a workload creation request to `containerd`. The request may specify the image, command, environment variables, mounts, resource limits, and runtime handler.

**Preparing the image and filesystem.** `containerd` checks whether the image is already in the content store; if needed, the upper layer pulls the image. The snapshotter prepares the root filesystem from the image layers. Container configuration is stored in metadata.

**Creating the shim and task.** `containerd` selects the runtime handler and launches the appropriate shim. The shim receives task details, the bundle, and required I/O settings.

**Low-level runtime execution.** The shim invokes `runc` or `crun` to perform the OCI operations. The runtime sets up the root filesystem, mounts, namespaces, cgroups, and security attributes before launching the application process.

**Process monitoring.** Once the main process starts, the shim monitors its state, detects when the process exits, and reports back to `containerd`. `containerd` updates management state and responds to the client.

**Stopping and cleanup.** When a stop request arrives, the management layer sends signals via the shim/runtime. After the process exits, the runtime and shim finish cleanup; metadata and snapshots are removed according to requests and management layer policies.

## 7. What Happens When containerd Restarts?

A key benefit of the shim is decoupling the container process lifecycle from the `containerd` daemon lifecycle. If `containerd` is stopped for an upgrade or restart, the shim can continue keeping the container process running. When `containerd` starts again, it can reconnect to surviving shims and recover the required state information.

This does not mean every `containerd` failure leaves workloads unaffected. The kernel, shim, application process, filesystem, network, and dependent services can still fail independently. The shim mechanism only reduces the direct dependency between container processes and the managing daemon.

For example, suppose container `orders-api` is serving requests. An operator restarts the `containerd` service to apply a configuration change. In a proper `containerd-shim` setup, the container's shim remains alive and the `orders-api` process keeps running. After `containerd` finishes restarting, the daemon can reconnect and resume managing the task. API downtime does not necessarily occur just because the `containerd` daemon restarted, although management operations during that interval may be temporarily unavailable.

This is why troubleshooting requires distinguishing the state of the `containerd` daemon from the state of container processes. An inactive `containerd` does not automatically prove all container processes have stopped; check the actual state and logs of the relevant components.

## 8. Choosing runc or crun?

For standard applications, operators generally do not need to pick a low-level runtime for each container run command. The choice is configured at the container engine or runtime handler level. Any change should be based on compatibility requirements and benchmark/test results in the target environment.

Criteria to consider:

- **Compatibility:** check runtime version, kernel, `containerd`, OCI specification, and features required by the workload.
- **Performance:** measure container creation time, CPU/memory usage, and behavior under concurrent container startups. Do not infer performance solely from the implementation language.
- **Linux features:** verify support for namespaces, cgroups v1/v2, rootless mode, seccomp, SELinux, AppArmor, hooks, and related security requirements.
- **Platform support:** ensure Docker Engine, `containerd`, the Kubernetes CRI plugin, or your distribution provides the corresponding runtime handler.
- **Operations:** consider logging, diagnostic tools, documentation, update workflows, and team expertise.

`runc` is a popular choice widely supported across ecosystems. `crun` can be suitable when the platform supports it and measurements demonstrate benefits in resource usage or startup time. Both must be securely configured and kept updated according to the environment's software management policy.

## 9. Layer-by-Layer Observation and Diagnosis

When a container fails to start, determine which layer produced the error. Common indicators include:

| Indicator | Layer to Check First | Investigation Direction |
| --- | --- | --- |
| Client cannot connect to daemon | Docker Engine or containerd API/socket | Check service, socket, permissions, and configured endpoint |
| Image not found or pull failed | Image/content store and registry | Check image name, tag, registry auth, DNS, and network connectivity |
| Failed to create root filesystem | Snapshotter and storage | Check snapshotter plugin, disk space, filesystem, and mounts |
| Task failed to create | containerd, shim, or runtime handler | Check runtime config, daemon logs, and shim logs |
| Namespace, mount, or cgroup error | Low-level runtime and kernel | Check kernel, permissions, cgroups, mount config, and security policies |
| Container starts then exits immediately | Application process and process config | Check exit code, command, entrypoint, environment variables, and app logs |
| Cannot reach service | Network and application | Check network namespace, port mapping, routes, DNS, and listening state |

On a machine running Docker Engine, basic commands help inspect the engine layer:

```bash
# Check Docker Engine and containerd status
docker info
systemctl status docker
systemctl status containerd

# List containers and view application logs
docker ps -a
docker logs <container-name>
docker inspect <container-name>
```

In environments using `containerd` directly, `ctr` is a useful low-level CLI for diagnosing and inspecting `containerd` objects:

```bash
# List loaded plugins
sudo ctr plugins ls

# List images, container records, and tasks
sudo ctr images ls
sudo ctr containers ls
sudo ctr tasks ls
```

`ctr` primarily serves `containerd`-level operations and diagnostics; its interface and experience are not designed as a user-friendly Docker-equivalent CLI for all operational workflows. In Kubernetes environments, `crictl` is generally better suited for inspecting CRI objects, while `kubectl` provides visibility at the Kubernetes layer.

`containerd` daemon logs can be viewed via the service manager, for example:

```bash
sudo journalctl -u containerd --since "15 minutes ago"
```

Log paths, service names, and access permissions vary by Linux distribution. Before concluding a runtime is broken, identify exactly which daemon, shim, runtime handler, and workload are involved.

## 10. Example: containerd Running a Container with runc

Suppose a Linux machine has `containerd`, `runc`, and the `ctr` tool installed. An operator wants to pull an Nginx image, create a container record, and launch a task:

```bash
# Pull the image into ctr's default namespace
sudo ctr images pull docker.io/library/nginx:alpine

# Create a container record from the image
sudo ctr containers create \
  docker.io/library/nginx:alpine \
  nginx-demo

# Create and start the task
sudo ctr tasks start --detach nginx-demo

# View running tasks
sudo ctr tasks ls

# Stop the task and delete task/container records
sudo ctr tasks kill nginx-demo
sudo ctr tasks delete nginx-demo
sudo ctr containers delete nginx-demo
```

This example illustrates the `containerd` flow at a low level. It does not automatically configure full port publishing, application networking, data volumes, or production deployment policies. Syntax and permission requirements may vary by `containerd` version. In practice, Docker Engine or the CRI plugin usually provides a more suitable configuration layer and experience for application systems.

When `ctr tasks start` is called, `containerd` uses the default or configured runtime handler, creates a shim, and coordinates with the low-level runtime to start the Nginx process. The operator sees the task via `ctr tasks ls`; the actual Nginx process is scheduled by the kernel like a host process, while running inside the configured isolated environment.

## 11. Common Misconceptions

**"containerd is a low-level runtime like runc."** `containerd` is a high-level runtime managing images, snapshots, metadata, and tasks. `runc` or `crun` is the low-level runtime executing OCI configuration to launch processes.

**"The shim is just an unimportant helper process."** The shim maintains the lifecycle and management state of the container process, especially when the `containerd` daemon needs to restart. It is an intentional part of the runtime architecture.

**"runc runs continuously the entire time a container is active."** In the common model, `runc` is invoked to execute OCI operations and exits; the shim monitors the container process during runtime.

**"crun is another container engine."** `crun` is a low-level OCI runtime. It does not replace `containerd` or Docker Engine for managing images, snapshots, and high-level APIs.

**"Docker, containerd, and Kubernetes call the runtime directly in the same way."** These systems have different API layers and responsibilities. Docker Engine can use `containerd`; `kubelet` communicates with a CRI runtime; `containerd` then orchestrates the shim and low-level runtime.

**"Restarting containerd definitely stops all containers."** The shim can keep container processes running while the `containerd` daemon restarts. Check actual task and shim states instead of inferring solely from daemon state.

## Conclusion

`containerd`, the shim, and low-level runtimes solve different parts of container execution. `containerd` manages images, snapshots, metadata, and tasks; the shim maintains the management link to container processes and supports a lifecycle more independent of the daemon; `runc` or `crun` executes OCI configuration so the kernel creates the isolated environment and runs the application.

When you properly understand these layers, you can trace the path from Docker Engine or Kubernetes down to the actual process, choose an appropriate runtime handler, read container state, and diagnose errors at the right component. This is essential groundwork for building, distributing, and operating containers reliably in DevOps systems.
