# Checking Client Version, Server Version, and Engine Status

Before building images, creating containers, or troubleshooting, operators need to know which Docker CLI version is running, which Docker Engine it is connected to, and whether the daemon is responding. These three pieces of information are related but answer different questions: the client version describes the command-line tool, the server version describes the Engine on the other end of the connection, and the Engine status indicates whether the container management service is ready to accept requests.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how images, layers, runtimes, namespaces, and cgroups work together to package and isolate applications, while practicing building, distributing, running, and operating containers. Checking Engine versions and status is an essential preparation step: it helps identify the execution environment, detect mismatches between client and server, and isolate errors before deployment.

## 1. Distinguishing Docker Client, Docker Server, and Docker Engine

The Docker CLI (`docker`) is the program running in the terminal. It parses commands, selects the Docker context, and sends requests via the Docker Engine API. The Docker daemon (`dockerd`) runs on the server side, receives those requests, and orchestrates images, containers, networks, volumes, and runtime components.

In common usage, **Docker Engine** refers to the server-side platform comprising the daemon and the components required to manage containers. Documentation and command output often refer to the daemon version as the server version. Client and server can run on the same machine or on two different machines.

```mermaid
flowchart LR
    A[Terminal] --> B[Docker CLI<br/>Client]
    B --> C[Docker Engine API]
    C --> D[dockerd<br/>Server / Engine]
    D --> E[containerd and OCI runtime]
    E --> F[Container]
```

For example, when running the Docker CLI on a laptop with a context pointing to a Linux server, the client version is the CLI version on the laptop, while the server version is the Docker Engine version on the remote server. Updating the CLI on the laptop does not automatically update the daemon on the server.

Docker Desktop should also be understood through this model. The CLI may be installed on the host machine while Docker Engine runs inside the Linux backend managed by Docker Desktop. Thus, the server information reflects the Engine to which the context is connected, not necessarily a native daemon running directly on the host OS.

## 2. Checking the Docker CLI Version

The shortest command to view the installed Docker program version is:

```bash
docker --version
```

Illustrative example output:

```text
Docker version 27.x.y, build abcdef0
```

This command only verifies the CLI version. It does not need to connect to the daemon, so it can still run when Docker Engine is stopped, not installed, or when the machine has no connection to the server.

To view more detailed client information, use:

```bash
docker version
```

This command displays the `Client` section, which typically includes:

- **Version:** Docker CLI version.
- **API version:** the Docker Engine API version supported by the client or used during this connection.
- **Go version:** the Go version used to build the program.
- **Git commit:** the commit hash identifying the build.
- **Built:** build timestamp, if provided by the distribution.
- **OS/Arch:** operating system and architecture of the client binary.

Some Docker CLI distributions include additional plugin information under `Client`. CLI plugins such as `buildx` or `compose` have their own versions; do not confuse plugin versions with the Engine server version.

## 3. Checking the Docker Engine Server Version

The `docker version` command also sends a request to the daemon and displays the `Server` section when the connection succeeds. This section usually contains information parallel to the client, such as Engine version, API version, Go version, Git commit, and server OS/Arch.

Abbreviated example output, solely to illustrate structure:

```text
Client:
 Version:           27.x.y
 API version:       1.xx
 OS/Arch:           windows/amd64

Server: Docker Engine - Community
 Engine:
  Version:          27.a.b
  API version:      1.yy (minimum version 1.zz)
  OS/Arch:          linux/amd64
```

In this example, the CLI runs on Windows while the Engine server runs on Linux. That is common when using Docker Desktop or connecting to a Linux host from a Windows machine. Specific version numbers and field names vary by release.

You can extract the client and server versions separately using output formatting:

```bash
docker version --format '{{.Client.Version}}'
docker version --format '{{.Server.Version}}'
```

Retrieving the server version requires the daemon to respond. If the daemon is unreachable, the server field may be absent and the command may return an error. In that case, `docker --version` still reveals the CLI version, but the Engine version has not yet been confirmed.

### 3.1. Reading Version Fields Properly

| Field | Meaning | What it is used for |
|---|---|---|
| Client Version | Docker CLI version | Knowing which tool is running on the management machine |
| Server / Engine Version | Docker daemon version at the connected endpoint | Knowing which Engine actually manages containers |
| Client API Version | API version supported on the client side | Evaluating CLI communication capability |
| Server API Version | API version supported on the daemon side | Evaluating Engine communication capability |
| Minimum API Version | Lowest API version the server still accepts, if shown | Detecting clients that are too old |
| OS/Arch | Operating system and architecture of each side | Distinguishing client and server environments |

Software version and API version are two distinct concepts. Two Docker Engine releases may have different software versions yet still communicate over a compatible API version. Conversely, seeing two close software version strings is not enough to conclude all API features are compatible.

## 4. Understanding Client and Server Compatibility

The Docker CLI communicates with the daemon via the Docker Engine API. The API is versioned so client and server can evolve across releases while maintaining compatibility within supported bounds.

When connecting, modern Docker CLIs typically negotiate the API version with the daemon to select a suitable common version. If the client is newer than the server, negotiation usually allows the client to use an API version the server supports. However, commands or features introduced only in newer servers remain unavailable on older servers.

Common scenarios include:

- **Client and server compatible:** commands and API features supported by both sides work normally.
- **Client newer than server:** most basic operations work thanks to API negotiation, though new features may be unavailable.
- **Client too old:** the client may request an API version lower than the minimum accepted by the server.
- **API negotiation overridden:** configurations forcing the client to use a fixed API version can cause errors even when the two components could otherwise negotiate.

Error messages may state that the client is too new or that the API version is unsupported, such as:

```text
client version ... is too new. Maximum supported API version is ...
```

Or the daemon may reject an API version that is too old. When an error occurs, read the full message, inspect both the Client and Server sections of `docker version`, and compare API versions rather than just comparing product version numbers.

### 4.1. Checking Forced API Version Configuration

The `DOCKER_API_VERSION` environment variable can be used to force the Docker CLI to call a specific API version. When set, automatic API version negotiation is disabled. This is usually a configuration for testing or compatibility with a special environment and should not be set permanently without a clear reason.

Check the environment variable on Linux or macOS:

```bash
printenv DOCKER_API_VERSION
```

In PowerShell:

```powershell
$env:DOCKER_API_VERSION
```

If the variable was set unintentionally, unset it in the current terminal session and retry. On Linux or macOS:

```bash
unset DOCKER_API_VERSION
```

In PowerShell:

```powershell
Remove-Item Env:DOCKER_API_VERSION -ErrorAction SilentlyContinue
```

Then run `docker version` again. If the variable is declared in a shell profile, IDE configuration, or CI/CD pipeline, fix it where it is declared to avoid repeated errors in future sessions.

## 5. Identifying Docker Context and Target Engine

Before concluding the server has an issue, confirm that the CLI is connecting to the intended Engine. A Docker context stores endpoint and connection configuration for a Docker environment.

List contexts:

```bash
docker context ls
```

The currently selected context is typically marked with `*`. Display the current context name:

```bash
docker context show
```

Inspect the context endpoint and details:

```bash
docker context inspect
```

If you need to inspect a specific context without changing the default context:

```bash
docker --context default version
docker --context default info
```

Replace `default` with the name of the context to check. This is useful when a machine has multiple Engines, such as a local Engine, Docker Desktop, and a remote deployment server.

The connection endpoint can also be affected by client configuration or environment variables such as `DOCKER_HOST` and `DOCKER_CONTEXT`. If results do not match the expected environment, check these settings, TLS configuration, and the active context. In particular, never assume the `docker` command always controls a daemon on the same machine as the terminal.

## 6. Checking Docker Engine Status

No single command displays every aspect of Engine status. Combine OS-level service checks with an actual request over the Docker Engine API.

### 6.1. Using `docker info` to Verify Daemon Responsiveness

Run:

```bash
docker info
```

If the command returns server information, the CLI connected to the daemon and the daemon processed the info request. Useful fields include:

| Field in `docker info` | Meaning |
|---|---|
| Server Version | Version of the responding daemon |
| Containers | Total number of containers managed by the Engine |
| Running / Paused / Stopped | Container counts by state |
| Images | Number of images in the Engine's store |
| Storage Driver | Mechanism managing filesystem layers and image/container data |
| Cgroup Driver / Cgroup Version | How the Engine integrates with cgroups on Linux |
| Kernel Version | Kernel version of the server environment |
| Operating System, Architecture | Platform of the Engine server |
| CPUs, Total Memory | Resource information reported by the server environment |
| Docker Root Dir | Docker data directory on the server |
| Runtimes | Runtimes recognized by the Engine |
| Security Options | Configured security mechanisms |

Displayed fields depend on Docker version, operating system, and configuration. `docker info` provides a snapshot at query time; it does not replace continuous monitoring of CPU, memory, I/O, or application availability.

### 6.2. Using `docker ps` to Check Container Management Operations

Run:

```bash
docker ps
```

This command asks the Engine to list running containers. If the daemon responds and returns output, basic API operations are working. However, an empty table does not mean the Engine is stopped; the Engine may simply have no running containers.

To see stopped containers as well:

```bash
docker ps -a
```

To display only name, image, and status:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

`docker ps` verifies the ability to query the container list. It does not prove every container is healthy or that the application inside is serving requests properly.

### 6.3. Checking the Daemon Service on Linux

For Docker Engine installed as a standard systemd service:

```bash
sudo systemctl status docker --no-pager
sudo systemctl is-active docker
```

`systemctl status` provides service status, PID, start time, and recent log lines. `systemctl is-active` typically returns `active`, `inactive`, or `failed`.

If the daemon fails to start, inspect the logs:

```bash
sudo journalctl -u docker -n 50 --no-pager
```

For Docker Engine running in rootless mode, the daemon belongs to the user session and is typically managed as a user service:

```bash
systemctl --user status docker --no-pager
journalctl --user -u docker -n 50 --no-pager
```

Unit names and startup methods may differ if the system uses custom packages or deployment methods. A service in the `active` state indicates systemd considers the service process running; you should still test `docker info` to confirm the API is accessible through the endpoint the CLI is using.

### 6.4. Checking on Windows and Docker Desktop

On Windows, if using Docker Engine running as a Windows service, you can inspect related services in PowerShell:

```powershell
Get-Service *docker*
```

Service names depend on the installation type. Docker Engine on Windows Server typically has a service named `docker`; Docker Desktop may use the backend service `com.docker.service` along with separate components. Do not conclude the daemon is ready based solely on the status of a backend service.

With Docker Desktop on Windows or macOS:

1. Open Docker Desktop and confirm the application has started and the backend/container engine is ready.
2. Check the selected Docker context using `docker context ls` and `docker context show`.
3. Run `docker version` to inspect both Client and Server.
4. Run `docker info` to confirm the daemon returns Engine information.

On macOS, Docker Desktop usually provides a Linux backend for Linux containers; there is no native Docker systemd service to inspect as on a Linux server. Docker Desktop's application status and the response from `docker info` are the two signals to cross-check.

## 7. Quick Pre-Work Verification Procedure

You can use the following procedure when starting a work session, after updating Docker, or when switching to a new host:

```bash
# 1. Verify the CLI binary is installed
docker --version

# 2. Identify the active context
docker context ls
docker context show

# 3. Check both client and server versions
docker version

# 4. Inspect daemon details and Engine configuration
docker info

# 5. Check the container list
docker ps -a
```

If using Linux systemd and you also need to inspect the service:

```bash
sudo systemctl is-active docker
sudo systemctl status docker --no-pager
```

This sequence answers in order: whether the CLI works, where the CLI is pointing, whether the server responds and with which version, how the Engine is configured, and which containers the Engine is managing.

### Example of Reading the Output

Suppose the commands return the following results:

- `docker --version` succeeds and prints the CLI version.
- `docker context show` returns `desktop-linux`.
- `docker version` displays both Client and Server.
- `docker info` returns `Server Version`, storage driver, and container counts.
- `docker ps -a` shows one container in the `Exited` state.

You can conclude that the CLI is working, the context is connected to Docker Desktop's Engine, and the daemon responds to info requests. The `Exited` container is the state of that workload; it does not mean Docker Engine has stopped. Inspect `docker logs <container>` and `docker inspect <container>` to find why the container process terminated.

## 8. Diagnosing Common Errors

| Symptom | Possible cause | Next check |
|---|---|---|
| `docker --version` works but `docker version` shows only Client or reports cannot connect to daemon | CLI is present on the machine, but Engine is not running, endpoint is wrong, or connection is blocked | Check context, endpoint, service status, and daemon logs |
| `Cannot connect to the Docker daemon` | Daemon is stopped, socket does not exist, context points elsewhere, or insufficient permissions | Run `docker context ls`, `docker context inspect`, check service and socket permissions |
| `permission denied` when accessing `/var/run/docker.sock` | User lacks permission to access the socket or system policy blocks it | Check socket permissions, user groups, and rootless/rootful setup |
| Client reports API version too new | Client requests an API unsupported by the server or API negotiation is overridden | Read API versions in both sections of `docker version`, check `DOCKER_API_VERSION` |
| Server reports API version too old | Client or calling tool no longer supports the API level provided by the server | Update client/tooling according to environment compatibility policy |
| `docker info` succeeds but `docker ps` fails | A specific API operation or permission has an issue, or daemon encounters an error querying containers | Read the error message, inspect daemon logs, and verify client permissions |
| `systemctl` reports active but CLI cannot connect | CLI uses another context or endpoint; daemon has not opened the expected socket; permission or TLS error | Compare context, endpoint, and the socket used by the service |
| `docker ps` returns an empty table | Engine is running, but no containers are in the running state | Use `docker ps -a` to view stopped containers |
| Server version differs from expected version | CLI is connected to a remote context or different backend | Check `docker context show` and `docker context inspect` |

Some error messages can have multiple causes. Preserve the full message, identify the endpoint, and inspect logs on the exact host running the daemon before changing configuration.

## 9. Mistakes to Avoid

**Assuming `docker --version` confirms the Engine is running.** This command only checks the CLI. You need `docker version` or `docker info` to verify connectivity to the server.

**Assuming Client and Server always share the same version.** CLI and daemon can be installed, updated, and operated independently. When using a remote context, they often reside on two different machines.

**Equating API version with Docker software version.** API version is a communication contract. Check both the software version and the API version when investigating compatibility errors.

**Assuming an active service means every Engine capability is healthy.** Service status comes from the OS. Test the API and required management operations; workloads can also fail independently even when the daemon works normally.

**Assuming an empty `docker ps` output means the Engine is stopped.** By default, it lists only running containers. Use `docker ps -a` to see stopped containers as well.

**Forgetting to check the context.** A succeeding command might be operating on a different server than intended. Always confirm the context before running commands that affect deployment environments.

## 10. Safety When Inspecting and Administering the Engine

The Docker Engine API is an administrative interface with powerful control over the host. On rootful Linux, anyone with write permission to the Docker socket can typically instruct the daemon to create highly privileged containers and access the host filesystem. Therefore, checking status should not lead to granting broad administrative privileges to every user.

- Grant Docker socket access only to necessary users and processes.
- Never expose the Docker API over unencrypted, unauthenticated TCP.
- When accessing a remote Engine, use TLS or an SSH context and control identity.
- Confirm the context before running commands that modify containers, images, networks, or volumes.
- Avoid placing sensitive information from `docker info` output, context configuration, or logs into public places if the environment contains internal metadata.

## 11. Key Takeaways

- `docker --version` reports the CLI version and does not require a daemon.
- `docker version` displays Client information and, if connected, Server information along with API versions.
- `docker info` queries the Engine server's configuration and informational status.
- `docker context ls`, `docker context show`, and `docker context inspect` help identify the target Engine.
- On Linux, `systemctl` and `journalctl` help inspect the daemon service and logs; Docker Desktop should be checked via its backend and API responsiveness.
- Client version, server version, and API version have separate compatibility relationships; do not infer compatibility from software version numbers alone.
- Daemon status, container status, and application health are three distinct scopes of inspection.

By verifying the CLI, context, API, daemon, and containers, operators can confirm which Docker environment they are using, detect connection or incompatibility issues early, and proceed safely to building and deploying applications.
