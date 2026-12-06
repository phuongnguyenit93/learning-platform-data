# Roles of Docker CLI, Docker Engine, and Docker Daemon

## 1. Objectives and Context

In Docker, `docker run` looks like a single command, but in reality multiple components coordinate: the program receiving commands, the service managing Docker objects, and the components executing containers. Understanding the boundaries between them helps explain why a machine can have the `docker` command installed yet fail to run containers, why commands can control a remote machine, and where to inspect when errors occur.

This lesson belongs to **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: the foundation of Docker Engine architecture before diving into images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, resource optimization, and operational security.

After this lesson, learners can:

- Distinguish between **Docker CLI (client)**, **Docker Engine (platform)**, and **Docker daemon (`dockerd`, server-side process)**.
- Explain how a `docker run` or `docker ps` command travels from the terminal to a container.
- Identify the roles of the Docker Engine API, `containerd`, the OCI runtime, and the Linux kernel at an architectural level.
- Inspect the client, server, and Docker context; isolate connection errors and choose secure connection configurations.

## 2. Three Easily Confused Concepts

| Component | Nature | Primary Responsibility | Key Takeaway |
| --- | --- | --- | --- |
| **Docker CLI** | The `docker` command-line program running where the user types commands | Parses arguments, determines the Docker context, sends requests to the Docker Engine API, and presents results | The CLI is a **client**; the `docker` command itself is not the process that creates containers |
| **Docker Engine** | Client–server platform for building and operating containers | Provides the daemon, API, and communication ecosystem to manage images, containers, networks, and volumes | In product documentation, Engine includes the **daemon, API, and CLI**; in operational discussions, "Engine is running" usually refers to the **server-side Engine service** |
| **Docker daemon (`dockerd`)** | The server-side background process of Docker Engine | Serves the Engine API, manages Docker object state, and orchestrates tasks related to images, containers, networking, and storage | `dockerd` is **one component of Engine**, not synonymous with the entire Engine |

One way to visualize it: the CLI is the control panel, the daemon is the service that receives and processes requests, and the Engine is the system encompassing those interfaces and components. For example, `docker ps` run on a laptop can send a request to `dockerd` on a server in a data center if the user selects the appropriate Docker context.

> **Terminology distinction:** Docker CLI can be installed independently from where the daemon runs. Therefore, deployment diagrams often draw the CLI outside the Engine host, even though product documentation describing Docker Engine components lists the CLI.

## 3. Client–Server Architecture and Communication Flow

```mermaid
flowchart TB
    U["User / CI pipeline"] --> CLI["Docker CLI: docker ..."]
    CLI -->|"Engine API over Unix socket, named pipe, SSH, or TCP/TLS"| D
    subgraph Host["Machine running Docker Engine (Engine server)"]
        D["dockerd: Docker daemon"]
        D --> Obj["Manages image, network, volume, container metadata"]
        D --> CT["containerd"]
        CT --> OCI["OCI runtime, e.g., runc"]
        OCI --> CP["Processes inside container"]
    end
    CP --> K["Linux kernel: namespaces, cgroups, filesystem, network"]
```

The diagram is a conceptual model of a typical Docker Engine deployment on Linux; versions and configurations may differ in internal details. `containerd` and the OCI runtime perform low-level container lifecycle tasks, while `dockerd` is the entry point that receives client requests and manages Docker resources. Ultimately, containers are **processes** running on the kernel, isolated and resource-limited by operating system mechanisms; they do not carry their own kernel.

### 3.1 What Does the Docker CLI Do?

When running:

```bash
docker ps
```

The CLI parses the command, determines the currently selected endpoint, and calls the Engine API to retrieve the list of running containers. The CLI formats the response into a table in the terminal. If the CLI is installed properly but cannot connect to the server, the command still cannot list containers.

Some commands and their roles:

| Command | Meaning on Client/Server Side |
| --- | --- |
| `docker --version` | Prints the **CLI** version; does not prove the daemon is running |
| `docker version` | Prints the **Client** section and, if connection succeeds, the **Server** section |
| `docker info` | Requests the daemon to provide information about the Engine and the environment it serves |
| `docker ps` | Sends a request to the daemon to retrieve the list of running containers |
| `docker image ls` | Requests the daemon to list images in the selected Engine's repository/store |
| `docker context ls` | Lists the endpoint configurations the CLI can use |

Docker CLI also supports plugins such as `docker compose` and `docker buildx`. They extend client-side functionality; each plugin should not be viewed as a separate Docker daemon. Compose translates multi-service descriptions into Engine API operations. Buildx orchestrates builders using BuildKit; where the builder runs depends on the driver and configuration.

### 3.2 What Does the Docker Engine API Do?

The **Engine API** is the communication contract between client and server. The CLI does not need to directly modify image directories or launch container processes. It sends requests over the API; the daemon processes them and returns status or errors.

On a Linux machine using a local daemon, the endpoint is typically the Unix socket `/var/run/docker.sock`. On Windows, a named pipe can be used; Docker Desktop also provides a context routing commands to the Engine inside the Desktop-managed Linux environment. For a remote daemon, the CLI can connect via SSH or TCP with TLS, depending on configuration.

**Do not confuse the endpoint with the command:** the `docker ps` command can be identical on two machines, but if their Docker contexts differ, the results come from **two different daemons**. Images or containers on daemon A do not automatically appear on daemon B.

### 3.3 What Does the Docker Daemon Do?

`dockerd` is the process that receives requests from the Docker Engine API, maintains management state, and orchestrates tasks such as:

- Managing container lifecycle: creating, starting, stopping, removing, and querying status.
- Managing images: pulling from registries, tagging, listing, and removing when appropriate.
- Setting up runtime resources such as networks, volumes, mounts, and resource limit policies.
- Coordinating with `containerd`, the OCI runtime, and other components to run container processes.
- Returning results, errors, and operational events to clients.

One daemon can serve multiple clients. Conversely, one CLI can switch between multiple daemons via contexts; at any single time, each command targets the selected or explicitly specified endpoint.

### 3.4 Where Do containerd, the OCI Runtime, and the Kernel Fit?

`dockerd` does not directly perform every kernel-level operation itself. In a typical system:

1. **`dockerd`** receives requests and orchestrates Docker operations.
2. **`containerd`** manages low-level container lifecycle tasks and communicates with the runtime.
3. **OCI runtime** such as `runc` creates the container execution environment according to the OCI specification.
4. **Linux kernel** provides namespaces to isolate resource views, cgroups to manage/limit resources, along with networking, mount, and security mechanisms.

These layers explain why it is necessary to distinguish "CLI calling API", "daemon managing", and "container actually running". You do not need to call `containerd` or `runc` directly to operate standard Docker applications.

## 4. What Happens When Running `docker run`?

Assuming the right Engine is selected and you run:

```bash
docker run --rm hello-world
```

The high-level processing flow:

1. **CLI reads arguments:** the image name is `hello-world`; the `--rm` option requests automatic removal of the container after it exits.
2. **CLI sends requests over the Engine API:** the target daemon receives the request to create and run the container. One CLI operation may correspond to multiple API requests.
3. **Daemon prepares the image:** if the required image is not yet present on the target Engine, Docker locates and pulls it from a registry per configuration. This step can fail due to networking, access permissions, or the image name.
4. **Daemon prepares the runtime environment:** handles the filesystem, metadata, and container configuration; coordinates with `containerd` and the OCI runtime to create an isolated process on the kernel.
5. **Application inside the container runs:** the `hello-world` image's program prints a message and exits. The CLI relays the output to the terminal.
6. **Cleanup:** because `--rm` was used, Docker automatically removes the container object after the process finishes; the pulled image may still be retained for reuse.

**Images differ from containers:** an image is a package of content and configuration used as the basis to create containers; a container is a running (or stopped) instance created from an image. The CLI only requests operations; the target Engine holds its own images and container objects.

Similarly, `docker build` handles building an image from a Dockerfile, usually via BuildKit; `docker run` creates and runs a container from an image. These are two related flows, not the same operation. In environments with an external builder outside the daemon, the build may take place in a different location from where the final image is used.

## 5. Hands-On: Correctly Identifying Each Component

**Prerequisites:** Docker CLI and permission to connect to a running Docker Engine. Example commands can be run from a Linux/macOS terminal or PowerShell, except where explicitly noted as Linux-only.

### Step 1 — Check the CLI and Selected Endpoint

```bash
docker --version
docker context ls
docker context show
```

- `docker --version` returns the client version even when the Engine is not running.
- `docker context ls` shows configured endpoints; `*` marks the currently selected context.
- `docker context show` prints the name of the active context. The `default` context does not automatically mean the daemon is on a physical Linux machine; Docker Desktop and environment variables can affect the command's actual endpoint.

### Step 2 — Verify Connectivity to the Daemon

```bash
docker version
docker info
```

In `docker version`, check both the **Client** and **Server** sections. If Client info is shown but the Server section reports a connection error, the CLI works but has not successfully communicated with the daemon. `docker info` only retrieves server info when the target daemon responds.

The `docker context inspect` command can be used to view a context's endpoint configuration, though exercise caution before sharing its output as it contains connection details.

### Step 3 — Create and Observe a Container

The following example runs Nginx in the background, mapping port **127.0.0.1:8080 on the configured Engine/host machine** to port 80 inside the container:

```bash
docker run -d --name architecture-demo -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs architecture-demo
docker inspect architecture-demo
```

Explanation:

- `-d` runs the container in the background; `run` returns the container ID if creation succeeds.
- `--name` assigns an easy-to-query name; `docker ps` displays running containers on the target Engine.
- `-p` publishes the port on the specified loopback interface. If using a **remote Engine**, the port belongs to the **machine running the Engine**, not the laptop running the CLI; accessing `localhost:8080` on the laptop may not reach that service.
- `docker logs` reads application logs through the Engine; `docker inspect` returns metadata, network, mounts, and container state.

If the daemon runs locally and the environment has an appropriate port path, opening `http://localhost:8080` shows the default Nginx page. This example can fail if the image cannot be pulled or port 8080 is already in use.

Clean up the exact object created:

```bash
docker rm -f architecture-demo
```

This command tells the daemon to stop and remove the test container; it does not delete the `nginx:alpine` image or modify daemon configuration.

### Step 4 — Identify the Daemon Service on Linux

On Linux where Docker Engine is installed as a systemd service, you can check:

```bash
systemctl status docker
```

This command checks the status of the service managing `dockerd` on the current Linux machine. It does **not** check a remote daemon selected by the CLI. On Docker Desktop for macOS/Windows, the Engine runs inside a Docker Desktop-managed environment, so checking `systemctl` on the host does not directly apply.

## 6. Remote Connections, Docker Context, and Trust Boundaries

The CLI can send commands to a local or remote daemon. Docker context stores a set of endpoint configurations so users can switch between them.

```bash
docker context ls
docker context use default
docker context show
```

`docker context use default` changes the CLI's currently selected default context. In production systems, do not run commands that modify or delete resources without verifying you are connected to the right Engine. Besides contexts, flags like `--context` or Docker environment variables can also affect the target endpoint; check the effective configuration whenever results are unexpected.

Example syntax to create a context accessing a daemon over SSH, assuming valid SSH setup and permissions:

```bash
docker context create staging --docker "host=ssh://deploy@staging.example.com"
docker --context staging ps
```

Here `staging.example.com` is an illustrative name only, not a real server. `docker --context staging ps` targets the remote daemon; it does not start a new daemon on the laptop. SSH requires appropriate authentication and the remote side must permit access to Docker Engine.

**Security directly tied to architecture:**

- Access to the Docker Engine API can lead to control over containers, mounts, and sensitive host resources. On a typical rootful Linux daemon configuration, access to `/var/run/docker.sock` or membership in the `docker` group carries risk equivalent to very high host privileges.
- Do not expose the Docker socket to a public network or use unencrypted/unauthenticated TCP connections. When remote access is needed, prefer SSH or TLS with proper identity control and authorization.
- Do not change socket permissions to `chmod 666` to fix permission errors. Use admin-approved access mechanisms or consider **rootless Docker** when it meets requirements; rootless has its own networking, resource, and feature limitations.
- Docker Desktop runs Linux containers inside a Desktop-managed Linux environment. Permissions on the machine running the CLI, permissions inside the container, and permissions on the host running the daemon are three distinct contexts.

## 7. Troubleshooting by Architectural Layer

| Symptom | Layer to Check | How to Isolate |
| --- | --- | --- |
| `docker: command not found` or command not recognized | **CLI** | Check CLI installation and `PATH` environment variable; cannot yet conclude the daemon has an error |
| `docker --version` works but `docker ps` reports cannot connect to daemon | **Endpoint/API/daemon** | Run `docker context ls`, `docker version`; check whether target daemon is running and context/endpoint is correct |
| `permission denied` connecting to `/var/run/docker.sock` | **Engine API permissions** | Check socket access permissions per host policy; avoid opening socket permissions indiscriminately |
| CLI sees containers or images "disappear" after switching context | **Context/target Engine** | Run `docker context show`, `docker info`; verify which daemon is connected |
| `pull access denied`, DNS, or registry errors during `docker run` | **Image/registry/network** | Verify image name, registry permissions, and network path of the relevant daemon/builder |
| Container is created but exits immediately | **Application inside container** | Run `docker ps -a`, `docker logs <container>`, `docker inspect <container>`; the daemon may be completely healthy |
| Cannot reach published port when using a remote Engine | **Networking and host location** | Identify which host the port is bound on (the daemon host), routing/firewall, and actual endpoint; do not assume CLI's `localhost` is that host |

A short diagnostic sequence is often effective:

```bash
docker --version
docker context show
docker version
docker info
docker ps -a
```

Interpret in order: **Does the CLI exist?** → **Where is it pointing?** → **Does the server respond?** → **What state is the server in?** → **Are containers running or stopped?** Do not start by deleting images/volumes or restarting all services before determining whether the error lies in the client, API, daemon, or application.

## 8. Connection to Upcoming Docker Topics

| Topic | Role of CLI, Engine, and Daemon |
| --- | --- |
| **Dockerfile, BuildKit** | CLI/`buildx` requests a builder to create an image; BuildKit processes the build graph and cache. Builders may run under different drivers/locations; not every build step runs inside the `dockerd` process. |
| **Images and registries** | Engine manages images in the target daemon's environment; when needed, it interacts with registries to pull or push images. |
| **Containers and resource limits** | Daemon receives configuration via the API; the runtime and kernel apply corresponding execution/isolation/limit mechanisms. |
| **Networks and volumes** | CLI sends requests to declare/attach resources; daemon manages resources on the host running the Engine. |
| **Docker Compose** | `docker compose` is a client-side plugin that reads multi-service configurations and orchestrates commands via the Engine API. |
| **Supply chain security** | Securing images, builds, and registries must go alongside protecting the Engine API and daemon access; having a safe image alone is not enough. |

## 9. Self-Check

1. Machine A has `docker --version` working, but `docker ps` reports a connection error. What does this prove? **It only proves the CLI is present; it does not prove the target daemon is running or reachable.**
2. Running `docker --context staging ps` on a laptop lists containers belonging to which machine? **They belong to the Engine pointed to by the `staging` context, not automatically the laptop.**
3. Is the Docker CLI the component that directly uses namespaces and cgroups to create container processes? **No.** The CLI calls the Engine API; the daemon and runtimes coordinate, and the kernel enforces isolation and resource management mechanisms.
4. Why might `docker ps` succeed while the application in the container still fails to work? **Because a healthy daemon does not mean the application process is healthy.** Check container status, logs, healthcheck (if configured), networking, and ports.
5. Why should access to `docker.sock` not be granted carelessly? **Because anyone with permission to call the API can control Docker resources carrying very high privileges on the host**, especially in rootful daemon setups.

**Remember:** Docker CLI is the client entry point; Docker Engine is the client–server platform; `dockerd` is the server-side service receiving the Engine API and managing Docker objects. Every operational analysis should begin by identifying **which CLI is calling which Engine**, and only then inspecting the containers, images, networks, or volumes of that Engine.
