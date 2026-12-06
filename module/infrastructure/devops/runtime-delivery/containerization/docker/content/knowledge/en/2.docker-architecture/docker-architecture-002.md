# Client-Server Mechanism and Communication via Docker API

## 1. Why Does Docker Use a Client-Server Architecture?

When typing `docker run nginx`, users may feel like the `docker` command creates containers directly. In reality, **Docker CLI is a client**: it accepts commands, constructs requests to send to the **Docker daemon (`dockerd`)**, and displays the results. The daemon is the server-side process managing the lifecycle of containers, images, networks, and volumes. Both sides communicate through the **Docker Engine API**, an HTTP interface that can be transported over a local socket or a remote connection.

This architecture separates *requesting an operation* from *executing the operation*. One computer can install the CLI to control Docker Engine on another machine; multiple clients such as the CLI, Docker Compose, SDKs, or CI/CD tools can also send requests to the same daemon, provided they have appropriate access permissions.

In the **Docker Architecture** section of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, the client-server mechanism is the foundation for understanding subsequent topics: building images with Dockerfile/BuildKit, running containers, managing networks/volumes, limiting resources, securing the supply chain, and troubleshooting deployment failures. For instance, when `docker build` fails, you need to distinguish whether the error is in the CLI, the connection path to the Engine, BuildKit, or the build steps themselves.

After this lesson, learners can:

- Identify the roles of the Docker CLI, Docker Engine API, `dockerd`, `containerd`, and the OCI runtime.
- Explain the path of a `docker` command and the difference between local and remote connections.
- Inspect the daemon, context, API version, and test calling the API at a basic level.
- Recognize the risks of the Docker socket/TCP API and troubleshoot common communication errors.

## 2. Participating Components

| Component | Role | Examples |
| --- | --- | --- |
| **Docker client** | Provides an interface for users or programs to send requests. Does not create containers itself. | `docker` CLI, Docker Compose, Go/Python SDKs |
| **Docker Engine API** | HTTP communication contract: paths, methods, parameters, JSON, status codes, and data streams. | `GET /containers/json`, `POST /containers/create` |
| **Docker daemon (`dockerd`)** | Server receiving API requests, coordinating management of images, containers, networks, volumes, and execution components. | `dockerd` process on the Docker host |
| **`containerd`** | Service managing container lifecycle and interacting with the low-level runtime per the Engine's mechanism. | Tracking running tasks/containers |
| **OCI runtime (typically `runc`)** | Creates/launches container processes with isolation settings per the OCI standard. | Setting up namespaces, cgroups, and executing processes |
| **Operating system/host** | Provides the kernel, memory, filesystem, and networking used by containers. | Linux kernel; on Docker Desktop typically the kernel inside a Linux VM |

> **Common confusion:** The Docker Engine API is **an interface of the daemon**, not a separate service that must be installed between the CLI and `dockerd`. `containerd` and `runc` belong to the server-side container execution path; the CLI normally does not send commands directly to `runc`.

```mermaid
flowchart TB
    User["User / CI/CD"] --> Client["Docker CLI / Compose / SDK"]
    Client -->|"HTTP over Unix socket, named pipe, SSH, or TLS"| Daemon["dockerd: Docker Engine API"]
    Daemon --> Objects["Manages images, networks, volumes"]
    Daemon --> Containerd["containerd"]
    Containerd --> Runtime["OCI runtime: runc"]
    Runtime --> Kernel["Linux kernel: processes, namespaces, cgroups"]
```

In the diagram, the **HTTP** label indicates the application protocol of the Docker Engine API. The socket or network connection is the **transport medium** for HTTP requests; it does not alter the meaning of the API operation. For certain functions such as building with BuildKit or managing images, the daemon also coordinates with specialized components. The diagram focuses on the typical path when creating and running a container.

## 3. How Is a `docker run` Command Processed?

Consider the command to run a web service:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

1. **CLI parses arguments:** `-d` requests running in the background, `--name` assigns a name, and `-p 8080:80` publishes container port 80 on host port 8080.
2. **CLI determines the connection target:** from the active Docker context, connection flags, and relevant environment variables. The target can be a daemon on the machine where the command is typed or a daemon on a remote host.
3. **CLI sends Engine API requests:** if the image is not yet available locally, the client/daemon executes the image pull flow; then it proceeds to create and start the container. One high-level command may correspond to **multiple** API calls.
4. **`dockerd` processes the requests:** validates configuration, prepares required resources, and coordinates with `containerd` and the runtime to execute the container.
5. **Daemon returns the result:** the Engine API returns success or error info; the CLI turns that response into text visible to the user, such as a container ID or an error message.

A representative sequence of API calls (illustrative paths are placed after the `/vX.Y` version prefix):

| Purpose | API Method and Endpoint | Common CLI Command |
| --- | --- | --- |
| Check if daemon responds | `GET /_ping` | Part of connection check step |
| View daemon version | `GET /version` | `docker version` |
| Pull image from registry | `POST /images/create` | `docker pull nginx:alpine` |
| Create container config/object | `POST /containers/create` | A step in `docker create` or `docker run` |
| Start container | `POST /containers/{id}/start` | `docker start`, a step of `docker run` |
| List containers | `GET /containers/json` | `docker ps` |
| Inspect container details | `GET /containers/{id}/json` | `docker inspect` for a container |
| Stop container | `POST /containers/{id}/stop` | `docker stop` |
| Remove container | `DELETE /containers/{id}` | `docker rm` |

These endpoints describe the Engine interface; they **do not guarantee the CLI always calls exactly one endpoint per command**. Depending on version, context, and features, the CLI may additionally check state, negotiate API version, pull images, or send other requests. For `docker compose up`, the client may also create networks/volumes and manage multiple containers in a single run.

### What Do Requests and Responses Contain?

The Docker Engine API uses standard HTTP methods:

- `GET`: reads state, lists, or detailed information.
- `POST`: requests actions such as create, start, stop, pull image, or build.
- `DELETE`: deletes the specified object.

Many endpoints accept or return JSON. For example, a container creation request can carry a conceptual configuration like:

```http
POST /vX.Y/containers/create?name=web-demo HTTP/1.1
Content-Type: application/json

{
  "Image": "nginx:alpine",
  "ExposedPorts": { "80/tcp": {} },
  "HostConfig": {
    "PortBindings": {
      "80/tcp": [{ "HostPort": "8080" }]
    }
  }
}
```

`vX.Y` is a placeholder for the **actual API version** supported by the client/daemon; it is not a valid literal version to send. If container creation succeeds, the daemon returns info such as an ID; the client continues by calling the start endpoint. This sample config only illustrates port and image fields and does not cover all available container options.

HTTP status codes help the client classify outcomes. For example, `200 OK` usually accompanies a successful read; `201 Created` may appear when creating a resource; `204 No Content` when an operation succeeds with no body; `400` indicates a malformed request; `404` can mean a missing resource; `409` usually relates to a state conflict. Daemon-side errors may return `500` with a JSON message. **Do not infer root cause from the HTTP code alone**: always read the error body and cross-check daemon logs.

Some endpoints use **streaming** instead of a short JSON response. For example, monitoring events (`GET /events`), reading container logs, or attach/exec may keep the connection open, stream data continuously, or use a specially framed data stream. Thus, not every Docker API request finishes immediately after a single JSON response.

## 4. How Is the Docker API Transported?

### 4.1. Unix Domain Socket on Linux

In a standard Linux Docker Engine installation, the client connects to:

```text
unix:///var/run/docker.sock
```

A Unix socket is an OS-internal communication channel; two processes can exchange HTTP over the socket without opening a TCP port to the network. This is the typical model when the CLI and daemon run on the same host.

Check connectivity with the CLI:

```bash
docker version
docker info
docker ps
```

`docker version` normally prints both **Client** and **Server**. If only the Client section appears along with a Server connection error, the CLI binary itself may be working properly but cannot communicate with the daemon. `docker info` shows server information upon successful access. `docker ps` is a simple test of calling the container listing API.

On **rootless** Docker systems, the socket may live at `unix://$XDG_RUNTIME_DIR/docker.sock` rather than the rootful daemon's default path. On Docker Desktop, the Engine typically operates through a Desktop-managed Linux environment; contexts and endpoints are configured by Desktop, so do not assume every machine uses the exact same socket.

### 4.2. Named Pipe on Windows

Docker CLI on Windows can communicate with the Engine via a named pipe, typically represented by the URI:

```text
npipe:////./pipe/docker_engine
```

A named pipe plays a role similar to a Unix socket as a local communication channel. With Docker Desktop running Linux containers, the actual daemon may reside inside a Linux/VM environment behind Desktop's connection mechanism. Do not use Linux Unix socket paths as the default for checks run directly in PowerShell on Windows.

### 4.3. SSH or TCP/TLS for Remote Control

A Docker client can control a daemon on another host. Two common practices:

- **SSH:** The CLI establishes an SSH connection to the remote host and forwards communication to the Docker socket there. Uses SSH authentication without exposing a Docker API port to the Internet.
- **TCP with TLS:** The client connects to the Docker API over HTTPS with appropriate certificates; the daemon must be configured with TLS and corresponding access restrictions. Port `2376` is conventionally used for TLS, though actual configurations may differ.

Plain TCP, often associated with port `2375`, is **not encrypted or authenticated simply by using that port**. Never enable an unprotected TCP API on an accessible network interface. This is an access path with very high control over the host.

| Connection Channel | Scenario | Points to Check |
| --- | --- | --- |
| Unix socket | CLI ↔ daemon on same Linux machine | Socket path, user permissions, whether daemon is running |
| Named pipe | CLI ↔ Engine via Windows local IPC | Docker Desktop/Engine, context, named pipe |
| SSH | Admin machine/CI ↔ remote Docker host | SSH account, host, Docker socket permissions on target host |
| TCP/TLS | Client/API service ↔ remote daemon | Certificates, authentication, firewall, address and port |

## 5. Docker Context: Which Daemon Is the Client Talking To?

A **Docker context** stores endpoint configurations and related info so the CLI selects a target Docker Engine. When a machine has Docker Desktop, a local Engine, or a remote host, contexts help avoid sending commands to the wrong place.

```bash
# Display available contexts and the currently selected one
docker context ls

# View configuration of the current context
docker context inspect

# See the actual client/server communicating
docker version

# Specify a context for a single command
docker --context default ps
```

Example creating a context over SSH (replace `deploy@docker-host.example` with a real account and host):

```bash
docker context create prod-ssh --docker "host=ssh://deploy@docker-host.example"
docker --context prod-ssh version
docker --context prod-ssh ps
```

The remote login user must have permission to access the Docker daemon on the target host. Using `docker --context prod-ssh ...` in sensitive workflows makes the target explicit. Switching the default context via `docker context use prod-ssh` is only appropriate when you genuinely want subsequent commands to target that host.

Beyond contexts, Docker CLI also supports selecting endpoints via flags or environment variables, such as `-H`/`--host`, `DOCKER_HOST`, and `DOCKER_CONTEXT`. **Command-line arguments and environment variables can affect the connection target**, so whenever results are unexpected, check the active context, passed flags, and active environment variables. Avoid mixing multiple target-selection mechanisms in the same script unnecessarily.

## 6. Calling the Docker Engine API Directly to Understand Communication

The following example uses Bash and `curl` on **Linux with the Docker Engine socket at `/var/run/docker.sock`**. The runner needs socket access permissions; if Docker uses rootless mode or a remote context, adjust the endpoint accordingly. These commands only read daemon/container state.

### Step 1: Check That the Daemon Responds

```bash
curl --unix-socket /var/run/docker.sock http://localhost/_ping
```

The typical output is `OK`. Here, `localhost` in the URL is an HTTP syntax element; actual communication goes through the selected **Unix socket**, not HTTP over TCP to localhost port 80.

### Step 2: View Server/API Version

```bash
curl --unix-socket /var/run/docker.sock http://localhost/version
```

The JSON response contains Engine version, API version, and other environment details. To extract just the API version received by the Docker client from the server:

```bash
docker version --format '{{.Server.APIVersion}}'
```

### Step 3: Call a Version-Prefixed Endpoint

```bash
API_VERSION="$(docker version --format '{{.Server.APIVersion}}')"

curl --unix-socket /var/run/docker.sock \
  "http://localhost/v${API_VERSION}/containers/json?all=1"
```

The endpoint returns the container list as JSON. The `all=1` parameter requests including stopped containers; if omitted, the list endpoint usually returns only running containers. Compare with:

```bash
docker ps -a
```

The CLI provides human-friendly formatting, whereas the API returns structured data for software processing. A program using a Docker SDK goes through the same API contract, even though the library wraps HTTP request construction, response parsing, version selection, or stream handling.

### API Version and Compatibility

**Docker Engine version** (product version) differs from **Docker Engine API version** (interface version). A newer client and older server may support different API versions. Standard Docker CLI/SDKs negotiate an appropriate API version upon connecting; however, a new feature still cannot be used if an older daemon does not support it.

When encountering incompatibility errors:

1. Check both **Client** and **Server** with `docker version`.
2. Check the API versions supported by each side.
3. Upgrade client/server per your environment's compatibility matrix, or use an API version compatible with the server in custom tools.
4. Only use `DOCKER_API_VERSION` to pin an API version when there is a specific, verified reason. Setting this variable can bypass Docker CLI's automatic negotiation and cause errors if the wrong version is chosen.

Do not hard-code `/v1.xx/` from online examples into production scripts without checking the running daemon. The two basic check endpoints `/_ping` and `/version` are commonly called without a version prefix.

## 7. Securing the Docker API Channel

Access to the Docker API generally equates to **very powerful container administration privileges on the host**. A client with unrestricted access can ask the daemon to create privileged containers, mount the host filesystem, or perform operations that significantly affect the system. On a typical rootful Docker system, write access to `/var/run/docker.sock` or membership in the `docker` group must be treated as equivalent to host administrative privileges in terms of risk.

Key principles:

1. **Restrict who can access the socket.** Grant Docker daemon access only to accounts/processes that genuinely need it; do not mount `/var/run/docker.sock` into application containers as a convenience shortcut to control the host.
2. **Prefer SSH or tightly configured TCP/TLS** when remote administration is required. With TLS, verify both server and client certificates according to deployment design; restrict source IPs with firewalls.
3. **Never expose the Docker API over unprotected TCP**, especially on `0.0.0.0` or public networks. Adding TLS does not replace authorization and narrowing access scope.
4. **Separate administrative privileges from application privileges.** CI/CD should use accounts, hosts, and deployment policies with only the necessary scope. When fine-grained authorization is needed, look into Docker authorization plugins or an appropriate intermediary control layer; do not assume the API has granular per-operation RBAC out of the box.
5. **Audit operations and configuration.** Record changes to endpoints, contexts, certificates, and signs of anomalous daemon access; store credentials in a secret manager rather than committing them to a repository.

Note: Serving the Docker API over a Unix socket **does not automatically make every local client safe**. Risk depends on which processes can open the socket and what privileges the daemon holds on the host.

## 8. Troubleshooting When the Client Cannot Communicate with the Daemon

Trace errors along the chain **client → endpoint/context → transport/auth → daemon → container operation**. Common scenarios:

| Symptom | Likely Cause | First Verification Step |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon not running, wrong context, or socket/host missing | `docker context ls`, `docker version`; on systemd-based Linux hosts check `systemctl status docker` |
| `permission denied` connecting to Unix socket | User lacks permission on the Docker socket | Check socket path/permissions and account privileges; choose an access method matching host policy |
| Command affects the wrong machine / expected containers missing | CLI is using a different context or endpoint | `docker context ls`, `docker context inspect`, `docker info`, and `DOCKER_HOST`, `DOCKER_CONTEXT` variables |
| Certificate or SSH errors with remote Docker | Network connectivity, host key, certificate, or account mismatch | Test SSH/TLS reachability to target; verify Docker access permissions on remote host |
| `client version ... too new` or unsupported API version | Client-server mismatch or misconfigured pinned API | `docker version`; check `DOCKER_API_VERSION` if set |
| API returns `404`, `409`, or `500` | Wrong path/ID, state conflict, or daemon-side error | Read error body, verify object ID and state, inspect daemon logs as needed |

Short diagnostic workflow on Linux:

```bash
# (1) Check the currently selected context
docker context ls

# (2) Check Client and Server sections, API version
docker version

# (3) If server connects, inspect daemon state
docker info

# (4) Test a read operation via API client
docker ps -a

# (5) On systemd-based Linux hosts, if daemon appears stopped
systemctl status docker
```

If only `docker run` fails while `docker ps` succeeds, the API connection path may still be fine. Move on to checking the image, host resources, port bindings, filesystem permissions, networking, runtime config, or container logs. A "container failed to run" message does not mean "Docker API is disconnected."

## 9. Operational Scenario: CI Deploys to the Wrong Docker Host

Suppose a CI runner has two Docker contexts: `staging-ssh` and `prod-ssh`. The pipeline intends to deploy to staging, but the environment has `DOCKER_CONTEXT=prod-ssh` set. The command:

```bash
docker compose up -d
```

can send requests creating networks, volumes, and containers to the **production Engine** if the endpoint is selected by that environment variable. The commands still succeed technically, because the client-server mechanism has no awareness of the pipeline's business intent.

Prevention requires specifying the endpoint intentionally, verifying environment identity, and enforcing deployment permissions before operating. For example, in a pipeline verification step:

```bash
docker --context staging-ssh version
docker --context staging-ssh info
docker --context staging-ssh compose config
```

`compose config` validates the resolved Compose configuration; it does not verify permissions or the actual Docker target on its own by deploying. When executing the deployment, continue passing the context explicitly:

```bash
docker --context staging-ssh compose up -d
```

This scenario shows that understanding contexts, the API, and the daemon is a direct operational requirement, not just theoretical knowledge of Docker's structure.

## 10. Knowledge Self-Check

1. When running `docker ps` on a laptop and seeing containers from a remote server, which configurations should you check first?
2. Why does `curl --unix-socket /var/run/docker.sock http://localhost/_ping` not necessarily open a TCP connection to `localhost:80`?
3. Why might a single `docker run` command require multiple Engine API requests?
4. If `docker version` displays the Client section but cannot connect to the Server, what have you established and what can you not yet conclude?
5. Why should you not mount the host's Docker socket into an untrusted application container?

**Suggested hands-on exercise:** On an authorized test Docker environment, run `docker context ls`, `docker version`, `docker ps -a`, then try the three `curl` calls in Section 6. Compare the data fields returned by the API with the CLI output. Record the connected endpoint, API version, and results to explain specifically which daemon the client communicated with.

**Remember:** CLI/Compose/SDK create requests; Docker Engine API defines the exchange contract; `dockerd` receives and orchestrates execution; `containerd`/runtime participate in running containers. When connections fail, investigate from the client and endpoint first; when container operations fail, proceed to inspect resources and daemon-side components.
