# Request Flow from Docker CLI Through Docker Engine API to Container

When running `docker run`, a user is asking a multi-component system to collaborate in turning an image configuration into an isolated process on a host. The Docker CLI accepts the command, the Docker Engine API sends the request to the Docker daemon, the daemon orchestrates `containerd` and an OCI-compatible runtime, and the runtime relies on the Linux kernel to create the execution environment.

Understanding this flow helps DevOps containerization fundamentals learners pinpoint which component is responsible when a container fails to start, an image fails to pull, a port is unreachable, or resources are constrained. It also clarifies the boundary between the Docker Engine API and OCI standards in the container ecosystem.

## 1. The Big Picture

In a typical Docker Engine installation on Linux, the processing flow can be summarized as follows:

1. **Docker CLI** parses the command and selects a Docker context to identify the target Engine.
2. **Docker Engine API** provides an HTTP interface for the CLI to send requests to the daemon.
3. **Docker daemon (`dockerd`)** authenticates and validates the request, manages Docker objects, and orchestrates underlying components.
4. **containerd** manages the lower-level container lifecycle, image content, filesystem snapshots, and tasks.
5. **OCI runtime**, commonly `runc` via `containerd-shim-runc-v2`, sets up the execution environment according to the OCI configuration.
6. **Linux kernel** creates the process and enforces isolation, resource limits, and privilege controls.

```mermaid
flowchart TD
    A[User runs docker command] --> B[Docker CLI]
    B --> C[Docker Engine API<br/>HTTP over Unix socket, named pipe, or TCP TLS]
    C --> D[dockerd]
    D --> E[containerd]
    E --> F[containerd-shim]
    F --> G[OCI runtime: runc]
    G --> H[Linux kernel]
    H --> I[Process inside container]
    D --> J[Manage images, networks, volumes, and Engine config]
    E --> K[Content store, snapshotter, and tasks]
```

This is the common architecture model of modern Docker Engine. Process names, how certain responsibilities are split, and the runtime used can vary by version, platform, configuration, or installed runtime. On Windows, macOS, or when using Docker Desktop, the daemon usually runs inside a virtual machine or Linux backend; the CLI still sends requests to the Engine through the endpoint configured by the context.

## 2. Role of Each Component

### 2.1. Docker CLI: The Operator's Command-Line Interface

The Docker CLI is the program users interact with in the terminal, usually invoked via the `docker` command. The CLI accepts flags, validates client-side syntax, reads configuration, and translates operations into API requests. The CLI does not create namespaces, mount filesystems, or launch container processes itself.

Example:

```bash
docker run --name web -d -p 8080:80 nginx:alpine
```

The CLI parses the options:

- `--name web`: names the container `web`.
- `-d`: runs in detached mode, returning terminal control to the user.
- `-p 8080:80`: requests publishing container TCP port 80 to host port 8080.
- `nginx:alpine`: the image and tag used to create the container.

After parsing the command, the CLI selects the Docker Engine endpoint. This endpoint is determined by the Docker context and client configuration, such as the `DOCKER_HOST` environment variable. Thus, a command typed on a local workstation can control a daemon on a remote server.

### 2.2. Docker Engine API: The Communication Contract Between Client and Engine

The Docker Engine API is a REST-style HTTP interface enabling clients to ask the Engine to perform operations such as listing images, creating containers, starting, stopping, reading logs, or managing networks and volumes. The Docker CLI is one client of this API; other tools can also call the API if they conform to the protocol and permissions.

The API is typically accessed through one of the following endpoint types:

| Endpoint | How It Works | Common Use Case |
|---|---|---|
| Unix domain socket, typically `/var/run/docker.sock` | HTTP communication over a local socket | Docker Engine on Linux |
| Named pipe, typically `npipe:////./pipe/docker_engine` | Communication over a Windows pipe | Docker Engine on Windows |
| TCP with TLS | Sends HTTP over an encrypted, authenticated network connection | Controlling an Engine remotely |
| SSH context | CLI uses SSH to connect to a remote host and forward to the daemon socket | Server administration without exposing a public TCP API |

API paths are typically versioned, such as `/v1.47/containers/create`. The version number in this example is illustrative; client and daemon can negotiate or select a compatible API version depending on configuration. The API version is distinct from both the image version and the OCI runtime version.

When calling the API, the client receives an HTTP status code along with response data. A container creation request may return a container ID; a failed request may return an error indicating the image does not exist, invalid parameters, daemon unavailability, or insufficient permissions.

### 2.3. Docker Daemon (`dockerd`): Orchestrating Docker Engine

`dockerd` is the background process receiving requests from the Docker Engine API. It validates input, manages state, and orchestrates Engine-level features, including:

- Managing metadata and lifecycles of Docker objects such as containers, images, networks, and volumes.
- Handling build, pull, push, and image-related requests.
- Coordinating network setup, port mappings, and volumes when creating a container.
- Calling underlying components to prepare the filesystem and launch the process.
- Returning results, status, and events to the client.

The daemon normally runs continuously to accept requests. If the daemon stops or the CLI cannot connect to the endpoint, management commands can fail even if some running container processes still remain alive. Continuity and recovery behavior depend on Engine, `containerd`, and operating system configuration.

### 2.4. containerd: Managing Container Lifecycle at the Runtime Layer

Modern Docker Engine delegates many low-level lifecycle operations to `containerd`. `containerd` manages image content, downloads and unpacks filesystem layers, works with snapshotters, creates tasks, and coordinates with the runtime to run processes.

Key concepts:

- **Content store** stores image contents by digest, such as manifests, configs, and layer blobs.
- **Snapshotter** prepares the container's root filesystem by combining image layers and a writable snapshot. Specific implementation depends on the snapshotter and storage backend.
- **Task** represents a running container process managed at the `containerd` layer.
- **Runtime handler** specifies the runtime used to create and run the container.

`containerd` does not replace all Docker Engine capabilities. Docker still provides the interface and higher-level concepts such as CLI commands, network configuration, port publishing, volumes, and operator APIs.

### 2.5. containerd-shim and OCI Runtime

With the common `runc` runtime, `containerd` typically works through a shim such as `containerd-shim-runc-v2`. The shim assists in managing the container process, standard input/output streams, exit status, and communication between `containerd` and the running process. It keeps the container process lifecycle independent of the lifespan of a short-lived `runc` process.

`runc` is an OCI runtime. It takes a runtime bundle consisting of a `config.json` configuration and a root filesystem, then instructs the kernel to set up the execution environment per that configuration. Operations may include creating namespaces, setting up mounts, configuring users and capabilities, applying cgroup limits, configuring seccomp or specified security mechanisms, and then launching the process.

`runc` typically participates during the container creation and start phases; once the main process is launched, the shim continues tracking and managing its state. Therefore, `runc` should not be thought of as a persistent daemon sitting between every user command and the container.

### 2.6. Linux Kernel: Where Isolation and Limits Are Enforced

A container is not a virtual machine with its own kernel. Container processes use the host's kernel, while the kernel provides mechanisms to separate and control processes:

| Mechanism | Role in Containers |
|---|---|
| Namespaces | Create isolated views of PIDs, networks, mounts, IPC, UTS, users, and other supported namespace resources |
| cgroups | Track and limit resources such as CPU, memory, I/O, and process count |
| Capabilities | Split special privileges traditionally belonging to root into separate privilege sets |
| Seccomp | Filter system calls that a process is allowed to make |
| Linux Security Modules (e.g., AppArmor or SELinux) | Enforce additional access control policies |

These mechanisms are applied according to container configuration and host capabilities. A container running with elevated privileges, privileged mode, or broad capabilities can significantly weaken the isolation boundary.

## 3. Tracing a `docker run` Command

Consider the command:

```bash
docker run --name web -d -p 8080:80 nginx:alpine
```

`docker run` is a high-level operation. In lifecycle terms, it combines preparing the image, creating the container, and starting the container. The process can be divided into the following stages.

### Stage 1: CLI Selects Engine and Sends Request

The CLI reads the command, client configuration, and Docker context. After determining the endpoint, the CLI connects to the daemon. In a common local Linux installation, the connection goes through a Unix socket; for a remote Engine, it may go through TCP/TLS or an SSH context.

The client may query daemon information and negotiate the API version before calling specific endpoints. Data is sent over HTTP, even when the underlying transport is a Unix socket or named pipe.

### Stage 2: Engine Ensures the Image Is Ready

The daemon checks whether `nginx:alpine` is already present in the local image store. If not, the Engine performs a pull flow from the registry using available configuration and credentials.

Conceptually, the pull flow consists of:

1. Resolving the requested registry, repository, and tag.
2. Fetching the manifest to learn the config and required layer list.
3. Downloading missing layer blobs and configuration data.
4. Verifying content against digests, storing the content, and preparing filesystem layers.
5. Marking the image ready for container creation.

In modern Docker Engine, `containerd` typically participates in managing the content store and unpacking images. Specific download, authentication, and storage behavior depends on the registry, credential helper, Engine version, and snapshotter configuration. If the image already exists and is valid in the local cache, the daemon can skip the download step.

### Stage 3: Engine Creates the Container

Once the image is ready, the CLI requests container creation. At the API level, this corresponds to the container creation endpoint, typically formatted as:

```http
POST /v1.47/containers/create?name=web
```

The path and version here are examples. The request body includes image configuration, startup command, environment variables, mounts, resource limits, network settings, and host options. For the sample command, the port mapping `8080:80` is translated into port publishing configuration.

The daemon validates the configuration, creates metadata, and coordinates with `containerd` to prepare the container filesystem. The filesystem seen from inside the container typically combines read-only image layers with a container-specific writable layer. The Engine also prepares necessary network configurations and mounts. At this moment, the container has been created, though the main process is not yet running.

### Stage 4: Engine Requests Starting the Container

The CLI next sends a start request, typically formatted as:

```http
POST /v1.47/containers/{container-id}/start
```

The daemon coordinates setting up remaining configurations such as network endpoints, IP addresses, routes, DNS, port publishing, and required mounts. Implementation depends on the network driver and platform. On Linux, a bridge network commonly uses a veth pair to connect the container's network namespace to a host bridge; firewall or NAT rules may be configured to publish ports.

Next, the daemon asks `containerd` to create a task. `containerd` prepares the runtime bundle and works with the shim/runtime handler. With `runc`, the runtime reads the OCI configuration, asks the kernel to create namespaces, mounts the root filesystem, applies cgroups and security policies, and starts the process specified by the image or container configuration.

### Stage 5: Process Runs and Status Is Returned

When the main process starts successfully, the container transitions to the `running` state. The shim continues monitoring the process, forwarding I/O streams, and reporting state to `containerd`. The daemon updates the Docker object's state and responds to the CLI.

With `-d`, the CLI typically prints the container ID and returns the terminal to the user. When running in foreground mode, the CLI may attach to output and input streams as configured. Logs can be retrieved via `docker logs`, depending on the logging driver.

If the main process exits, the container transitions to the `exited` state. The container can remain as a stopped object until removed. `docker stop web` asks the Engine to stop the container via signal and timeout mechanisms; `docker rm web` removes the container object after it has stopped, subject to Engine rules.

## 4. Typical API Calls

A single high-level CLI command can trigger multiple API calls. The table below describes common operations; endpoint names may vary by API version and not every command triggers only a single request.

| User Intent | Example CLI Command | Common API Operation |
|---|---|---|
| Inspect Engine | `docker version`, `docker info` | Retrieve version or daemon system info |
| List containers | `docker ps -a` | List containers |
| Pull image | `docker pull nginx:alpine` | Trigger image pull request |
| Create container | Create phase in `docker run` | `POST /containers/create` |
| Start container | Start phase in `docker run`, `docker start` | `POST /containers/{id}/start` |
| View logs | `docker logs web` | Fetch container logs |
| Stop container | `docker stop web` | Send container stop request |
| Remove container | `docker rm web` | Delete stopped container |

To illustrate, the two core requests for creating and starting a container can be represented as follows:

```http
POST /v1.47/containers/create?name=web
Content-Type: application/json

{
  "Image": "nginx:alpine",
  "ExposedPorts": {
    "80/tcp": {}
  },
  "HostConfig": {
    "PortBindings": {
      "80/tcp": [
        { "HostPort": "8080" }
      ]
    }
  }
}
```

The API returns a container ID. The client uses that ID for the start request:

```http
POST /v1.47/containers/{container-id}/start
```

This example focuses on communication structure. A real request may include additional network configuration, mounts, restart policies, environment variables, commands, user settings, health checks, or other fields depending on the application.

## 5. Request Sequence Diagram

The diagram below shows the general sequence when running a container from an existing or successfully pulled image:

```mermaid
sequenceDiagram
    actor User as Operator
    participant CLI as Docker CLI
    participant API as Docker Engine API
    participant D as dockerd
    participant C as containerd
    participant S as containerd-shim
    participant R as runc
    participant K as Linux kernel

    User->>CLI: docker run --name web -d -p 8080:80 nginx:alpine
    CLI->>API: Connect endpoint per Docker context
    API->>D: Request image check/pull if needed
    D->>C: Fetch content and prepare image snapshot
    C-->>D: Image and filesystem ready
    D-->>API: Image preparation result
    API-->>CLI: Proceed to container creation
    CLI->>API: POST /containers/create
    API->>D: Configure container
    D->>C: Prepare rootfs and task metadata
    C-->>D: Container created successfully
    D-->>CLI: Return container ID
    CLI->>API: POST /containers/{id}/start
    API->>D: Start container
    D->>C: Create task with OCI config
    C->>S: Create shim and invoke runtime
    S->>R: Create and start container
    R->>K: Set up namespaces, mounts, cgroups, and process
    K-->>R: Process launched
    R-->>S: Launch result
    S-->>C: Monitor task
    C-->>D: Task running
    D-->>API: Running state
    API-->>CLI: Start result
    CLI-->>User: Print container ID in detached mode
```

In practice, the CLI may perform additional auxiliary requests such as inspecting the image, negotiating the API version, or fetching container info. Image pulling may happen before the create request, and some internal steps execute asynchronously. The diagram focuses on responsibility relationships rather than detailing every network request.

## 6. How Do Docker Engine API and OCI Standards Relate?

Docker Engine API and OCI address different layers of concern. The Docker Engine API is the management interface provided by Docker for clients. OCI defines open specifications so images and runtimes can interoperate via shared contracts.

| Specification | Scope | Role in the Flow |
|---|---|---|
| Docker Engine API | HTTP interface of Docker Engine | CLI requests the daemon to pull images, create, run, stop, and inspect containers |
| OCI Image Specification | Image structure, manifest, config, and layers | Describes images so tools can distribute and unpack them in a uniform format |
| OCI Distribution Specification | Protocol for distributing artifacts via registry | Defines how clients exchange manifests and blobs with registries |
| OCI Runtime Specification | Runtime bundle configuration and execution environment | Describes how a runtime creates containers, processes, mounts, and isolation attributes |

When pulling an image, the system interacts with registries and image data using the corresponding formats and protocols. When running a container, the Engine and `containerd` translate the required configuration into a runtime bundle conforming to the OCI Runtime Specification for a runtime like `runc` to execute.

This helps distinguish three frequently confused concepts:

- **Image**: a filesystem template and metadata used to create a container; an image is not yet a running process.
- **Container**: an execution environment created from an image with specific configuration, having its own filesystem, namespaces, resource limits, and process.
- **Runtime**: the component that sets up and launches that execution environment according to configuration; runtime is not synonymous with the entire Docker Engine.

OCI promotes interoperability between tools and runtimes. However, OCI compliance does not mean all tools share the exact same CLI, management API, network configuration approach, or operational experience.

## 7. Where Do Networking, Storage, and Resources Fit in the Flow?

When a container is created and started, multiple configurations flow along coordinated paths. Together they produce a fully functioning container.

**Networking:** Docker Engine handles network configuration and port publishing through network drivers. On Linux, a common bridge network can use network namespaces, veth pairs, bridges, and NAT/firewall rules. With host networks, overlay networks, or other drivers, the path differs. Whether `-p 8080:80` works depends on port publishing configuration, firewalls, bind addresses, and the network driver.

**Storage:** Image layers are generally used as a read-only base. A container gets its own writable layer to store changes occurring during its lifecycle. If data must persist independently of the container, operators should declare volumes or bind mounts. The snapshotter prepares the root filesystem; volume drivers and mount mechanisms handle data attached to the container.

**Resources:** Limits for CPU, memory, PIDs, and I/O are expressed in container configuration, passed by the Engine down to the runtime layer, and enforced via kernel-supported cgroups. Declaring a limit does not guarantee an application will always consume its full allocation; it sets thresholds or weights enforced by the kernel depending on controller type and host configuration.

**Security:** Settings for user, capabilities, seccomp, AppArmor/SELinux, read-only root filesystems, and mount permissions are translated into runtime settings. Each option has its own scope. Using trusted images and limiting container privileges remain necessary even when the runtime supports kernel isolation mechanisms.

## 8. Layer-by-Layer Troubleshooting

When a Docker command fails, identify at which layer the request stopped. Some common symptoms:

| Symptom | Layer to Check First | Investigation Direction |
|---|---|---|
| `Cannot connect to the Docker daemon` | Endpoint, context, daemon | Check `docker context ls`, active context, service status, and socket/pipe endpoint |
| `permission denied` accessing socket | API access permissions | Check socket permissions and user group; control over a rootful daemon is typically equivalent to very high host administrative privilege |
| `manifest unknown` or auth failure on pull | Registry and image | Check repository name, tag, registry, credentials, and network connectivity |
| Container created but not running | Container config, containerd, runtime | Use `docker inspect`, `docker logs`, and Engine events to view state, exit code, and error messages |
| Container running but port unreachable | Network, port publishing, firewall, and app | Check `docker port`, network inspect, bind address, and whether the app listens on the right port inside the container |
| Container stopped due to out of memory | cgroup and application | Check memory limits, OOM status, system logs, and process memory usage |

A basic diagnostic workflow can begin with:

```bash
docker context ls
docker version
docker info
docker ps -a
docker inspect web
docker logs web
docker events
```

These commands help distinguish client-daemon connection errors, image errors, container configuration errors, and errors occurring after the process starts. When deeper inspection is needed, administrators can examine daemon, `containerd`, and kernel logs on the host, depending on permissions and deployment platform.

### Security Notes for the Docker Engine API

The API endpoint is a host administration gateway. On a rootful Linux setup, anyone with write access to `/var/run/docker.sock` can typically instruct the daemon to create containers with high privileges and access the host filesystem. Therefore:

- Grant socket access only to users and processes that genuinely need to administer the Engine.
- Do not expose the Docker API over unencrypted, unauthenticated TCP, commonly configured on port 2375.
- When remote access is needed, use TLS with proper authentication or an SSH context, and control access identities.
- Consider rootless mode when compatible with operational requirements; this mode changes the privilege model and has certain feature limitations.
- Restrict capabilities, mount permissions, device access, and container privileges according to application needs.

## 9. Key Takeaways

- The Docker CLI is a client; it translates user actions into requests sent to the Docker Engine API.
- The Docker Engine API is the HTTP interface for administering the daemon; endpoints can be a local socket, named pipe, TCP/TLS, or SSH connection.
- `dockerd` orchestrates Engine-level objects and features, then coordinates with `containerd` for many low-level lifecycle operations.
- `containerd` manages content, snapshots, and tasks; the shim monitors the container process; a runtime like `runc` sets up the execution environment per the OCI Runtime Specification.
- The Linux kernel provides namespaces, cgroups, and security mechanisms to isolate and constrain container processes.
- `docker run` typically encompasses preparing the image, creating the container, and starting the container; creation succeeding does not imply the process is running successfully.
- The OCI Image, Distribution, and Runtime Specifications standardize different parts of the ecosystem; they are not alternate names for the Docker Engine API.

When you can trace the path from CLI to API, daemon, `containerd`, runtime, and kernel, you can isolate failures more accurately and understand which component needs inspection or configuration.
