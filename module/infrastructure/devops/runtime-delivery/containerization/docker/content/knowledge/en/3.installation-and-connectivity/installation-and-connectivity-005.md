# Verifying the Environment with docker version, docker info, and hello-world

After installing Docker Engine or Docker Desktop, you must verify **three distinct things**: the machine has a suitable Docker CLI, the CLI can connect to Docker Engine (the daemon), and the Engine can actually create and run a container. The three commands `docker version`, `docker info`, and `docker run hello-world` progressively verify each of these layers.

This lesson belongs to the **Installation and Connectivity** chapter of the Docker module and serves as preparation before practicing Dockerfiles, BuildKit, Compose, images, networking, volumes, resource limits, and security. Examples target users running Docker on Linux or Docker Desktop with Linux containers; certain service-management commands apply only to Linux systems using systemd.

## 1. Objectives and Verification Diagram

Upon completing this lesson, learners will be able to:

1. Explain the differences between the **Docker CLI**, **Docker Engine API**, **daemon**, and a **running container**.
2. Use `docker version` to inspect Client/Server versions and detect when the CLI cannot connect to the daemon.
3. Use `docker info` to confirm the active context, Engine OS/architecture, runtime, and key operational settings.
4. Run `hello-world`, interpret the success message and exit code, and pinpoint the failing step if it does not succeed.
5. Safely check Docker socket permissions, Docker contexts, and environment testing caveats.

```mermaid
flowchart TD
    A["docker --version: CLI present?"] --> B["docker version: Client + Server present?"]
    B -->|Yes| C["docker info: reach and read Engine config?"]
    B -->|No| E["Check daemon, context, socket, permissions, or TLS"]
    C -->|Yes| D["docker run --rm hello-world: container runs?"]
    C -->|No| E
    D -->|Yes, prints Hello from Docker!| F["Basic container execution path verified"]
    D -->|No| G["Triage image pull / task creation / runtime error"]
```

**Rule for reading outputs:** one successful command verifies only the exact layer it checks. `docker --version` running does not prove a daemon is present; `docker info` succeeding does not prove any given image can start; `hello-world` running does not prove application networking, volumes, BuildKit, or Compose are configured properly.

## 2. Understanding Client, Engine, and Context Before Checking

Docker typically follows a **client–server** model:

| Component | Role | Examples |
| --- | --- | --- |
| Docker CLI | The `docker` binary invoked in the terminal; sends requests via the Docker Engine API | `docker version`, `docker ps` |
| Docker daemon / Engine | The server handling requests for images, containers, networks, volumes, and runtime execution | `dockerd` on Linux or Engine inside Docker Desktop |
| Docker context | A named connection profile pointing to an Engine; can target local, VM, or remote machines | `default`, `desktop-linux`, SSH context |
| Container runtime | The layer behind Engine that executes container processes, usually via containerd and `runc` | Launches the `hello-world` process |

The CLI and daemon **do not have to reside on the same machine**. For instance, Docker Desktop on Windows/macOS provides the Docker CLI on the desktop host while the Linux Engine runs inside a Linux VM. A CLI on a laptop can also be configured to control an Engine on a server. Consequently, **Client OS/Arch** and **Server OS/Arch** can differ without indicating an error.

Before proceeding further, inspect which context the CLI currently selects:

```bash
docker context ls
docker context show
```

In `docker context ls`, `*` marks the selected context. Environment variables such as `DOCKER_HOST` and `DOCKER_CONTEXT`, or flags like `--context` / `--host`, can override the endpoint a command actually uses. When diagnosing issues, check both environment variables and command-line flags; do not rely solely on the displayed context name.

## 3. Step 1 — Checking CLI and Connectivity with `docker version`

Run sequentially:

```bash
docker --version
docker version
```

These two commands answer different questions:

| Command | Question answered | Limitation |
| --- | --- | --- |
| `docker --version` | Can the terminal locate the Docker CLI and can the CLI print its version? | Checks **only** the CLI; does not contact the daemon |
| `docker version` | What version does the CLI report, and can it contact and retrieve the Engine version? | Does not test running a container |

Successful output from `docker version` typically splits into two sections, similar to the simplified example below. Placeholder strings illustrate structure, not required version numbers:

```text
Client: Docker Engine - Community
 Version:           <client-version>
 API version:       <client-api-version>
 OS/Arch:           linux/amd64
 Context:           default

Server: Docker Engine - Community
 Engine:
  Version:          <server-version>
  API version:      <server-api-version>
  OS/Arch:          linux/amd64
 containerd:
  Version:          <containerd-version>
 runc:
  Version:          <runc-version>
```

Fields to observe:

- **Client / Version:** version of the Docker CLI you are invoking.
- **Server / Engine / Version:** version of the Docker Engine the CLI connected to.
- **API version:** supported or negotiated Docker Engine API protocol version; Client and Server do not need matching product version numbers. The Docker CLI normally performs **API version negotiation** to pick a compatible API.
- **Context:** active connection context; may be local, Docker Desktop, or a remote Engine.
- **OS/Arch:** operating system and architecture for the Client or Server respectively.
- **containerd/runc:** if listed, shows versions of underlying execution components; exact entries depend on installation type.

To extract concise fields for operational notes:

```bash
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
docker version --format '{{.Server.Version}}'
```

`--format` templates use **Go templates**. Commands extracting Server fields require the CLI to reach the Engine.

### If Only Client Appears or a Connection Error Occurs

For example, the output may include:

```text
Client:
 ...
Server:
 ERROR: Cannot connect to the Docker daemon ...
```

This indicates the CLI is installed and runnable, yet failed to reach the Engine at the chosen endpoint. Causes include a stopped Docker daemon, Docker Desktop not ready yet, a mispointed context, missing socket permissions, or broken remote TLS/SSH connectivity. This error is **not evidence that images or applications are broken**.

If the terminal prints `docker: command not found` or `docker is not recognized`, the problem occurs **before** calling the Engine: the Docker CLI is not installed, is missing from `PATH`, or the terminal has not reloaded updated environment variables.

## 4. Step 2 — Checking the Engine Environment with `docker info`

Once `docker version` displays Server information, run:

```bash
docker info
```

`docker info` retrieves Engine configuration and state. Depending on version, image store type, and OS, the fields can vary. **Illustrative example** (not canonical output for every machine):

```text
Client:
 Context:    default

Server:
 Containers: 2
  Running: 1
  Paused: 0
  Stopped: 1
 Images: 8
 Server Version: <engine-version>
 Storage Driver: overlay2
 Cgroup Driver: systemd
 Cgroup Version: 2
 Runtimes: io.containerd.runc.v2 runc
 Default Runtime: runc
 Operating System: Ubuntu ...
 OSType: linux
 Architecture: x86_64
 CPUs: 4
 Total Memory: ...
 Docker Root Dir: /var/lib/docker
```

Some modern setups use the **containerd image store**, displaying storage/snapshotter details differently from the `overlay2` example above. Do not treat an illustrative storage driver name or data directory path as a mandatory requirement.

### Reading Key Information Groups

| Group | Fields you may see | What to verify |
| --- | --- | --- |
| Connection | `Client / Context`, `Server` | Which Engine the CLI successfully queried |
| Version | `Server Version` | Actual Engine version; helpful when matching docs and features |
| Operating system | `Operating System`, `OSType`, `Architecture`, `Kernel Version` | Whether the Engine runs Linux or Windows and the **Server's** architecture |
| Inventory | `Containers`, `Running`, `Paused`, `Stopped`, `Images` | Current container and image counts; counts alone do not measure Engine health |
| Storage | `Storage Driver` or snapshotter info, `Docker Root Dir` | Docker storage backend and data directory inside the Engine's environment |
| Runtime | `Runtimes`, `Default Runtime` | Configured runtimes and default runtime |
| Resources | `CPUs`, `Total Memory`, `Cgroup Driver`, `Cgroup Version` | Resources visible to Engine and how limits are enforced on Linux |
| Security / network | `Security Options`, `Registry Mirrors`, proxy settings if present | Active security mechanisms and registry/network settings |

Specifically with Docker Desktop, `Total Memory` and `CPUs` reflect the resources allocated to the **Docker Engine's Linux environment**, not necessarily all physical RAM/CPU on the Windows/macOS host.

You can print selected server fields for a checklist:

```bash
docker info --format 'Engine={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
docker info --format 'Runtime={{.DefaultRuntime}}'
```

Seeing `docker info` complete without error confirms the CLI can reach and read Engine state. However, `docker info` **does not launch a container**; the next step tests the real execution path.

> **Information security:** `docker info` output may contain hostnames, file paths, registry/proxy settings, registry mirrors, runtime details, and environment state. Before posting logs to public issues or discussions, review and redact internal details. Avoid exposing daemon configuration files or access keys.

## 5. Step 3 — Running the `hello-world` Test Container

Basic test command:

```bash
docker run --rm hello-world
```

`hello-world` is a tiny test image used in Docker's installation docs. If the image is not cached locally, the Engine must pull the appropriate image from the registry. Depending on network speed and registry settings, the first run may take longer or fail at the pull step.

Request flow:

```mermaid
sequenceDiagram
    participant U as Terminal / Docker CLI
    participant E as Docker Engine
    participant R as Registry
    participant C as containerd / runtime
    participant P as hello-world process
    U->>E: docker run --rm hello-world
    E->>E: Check local images
    opt Matching image not present
        E->>R: Pull image and required content
        R-->>E: Return image/layers
    end
    E->>C: Create and start container
    C->>P: Execute hello-world process
    P-->>U: Print confirmation message
    P-->>C: Exit cleanly
    C-->>E: Report completion
    E->>E: Remove container due to --rm
```

If successful, the terminal prints a message beginning with:

```text
Hello from Docker!
This message shows that your installation appears to be working correctly.
```

This message confirms the **basic container execution pipeline**: the CLI sent the command, the daemon received it, the image was available, the runtime created and ran the process, and stdout returned to the terminal. Do not expect this container to stay running: the test program prints its message and **exits immediately by design**.

In the command above, `--rm` automatically removes the **container object** once it finishes. It does not remove the newly pulled `hello-world` image. Because the container exited and was removed, `docker ps` shows nothing for it—this is normal behavior.

### Observing Lifecycle and Exit Code

To inspect the container after it runs, test **without** `--rm`:

```bash
docker run --name docker-check-hello hello-world
docker ps -a --filter name=docker-check-hello
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' docker-check-hello
docker logs docker-check-hello
docker rm docker-check-hello
```

Expected observations after a successful run:

- `docker ps -a` shows the container exited, normally with status `Exited (0)`.
- `docker inspect` reports `status=exited exit=0`: the main process exited cleanly.
- `docker logs` reprints the output from `hello-world`.
- `docker rm` removes the test container. Reusing the same name without removing it first causes a **name conflict** error.

**Exit code 0** indicates the container's program completed successfully. If `docker run` fails **before** the process starts (for instance, image pull fails), there may be no valid container to inspect `docker logs` or `State.ExitCode`.

## 6. Diagnosing Failures Across the Three Checks

### 6.1. Decision Tree When Checks Fail

```mermaid
flowchart TD
    A["docker --version"] --> B{"CLI version printed?"}
    B -->|No| C["Check Docker CLI installation and PATH"]
    B -->|Yes| D["docker version"]
    D --> E{"Server section present?"}
    E -->|No| F["Check context, daemon, socket, permissions, SSH/TLS"]
    E -->|Yes| G["docker info"]
    G --> H{"Server info retrieved?"}
    H -->|No| F
    H -->|Yes| I["docker run --rm hello-world"]
    I --> J{"Prints Hello from Docker!?"}
    J -->|Yes| K["Baseline: PASS"]
    J -->|No| L["Distinguish image pull, permissions/cgroups/mount, and runtime errors"]
```

| Symptom | Where to check first | Evidence-based remediation |
| --- | --- | --- |
| `docker: command not found` / `docker is not recognized` | CLI install and `PATH` | Check Docker CLI/Docker Desktop package; open a new terminal after installing |
| `Cannot connect to the Docker daemon` | Engine, context, endpoint | Check Docker Desktop status or Linux Docker service; verify `docker context ls` |
| `permission denied ... docker.sock` | Unix socket permissions | Inspect user, socket, and permission model; use `sudo` only for appropriate diagnostics |
| `npipe` connection error on Windows | Docker Desktop / Windows Engine endpoint | Verify Docker Desktop started, Docker Engine is ready, and context matches |
| SSH/TLS handshake, certificate error | Remote daemon endpoint | Check context, DNS/SSH, CA/TLS certificates, and system clock |
| `pull access denied`, auth/rate-limit error | Registry/image | Check image name, pull permissions, Docker Hub policy, and login credentials |
| Timeout, DNS, proxy, TLS during image pull | Registry connectivity | Check DNS, proxy, registry mirrors, firewall, and trusted certificates |
| `no matching manifest for ...` | Image and Engine platform | Compare `docker info` `OSType`/`Architecture` against image platforms |
| `OCI runtime create failed` / `failed to create task` | containerd, shim, OCI runtime, mounts/cgroups | Read the full error message and daemon logs; check kernel, runtime, and permissions |
| Shows `Exited (0)` and missing from `docker ps` | `hello-world` lifecycle | Normal behavior: the process finished and exited |

Do not jump to a root-cause conclusion from a generic phrase like `OCI runtime create failed`. It only narrows down the phase. The detailed error suffix (e.g., missing mount path, missing permissions, missing cgroup controller) is the real evidence for fixing it.

### 6.2. Minimal Diagnostic Snippet

Works on any OS with the Docker CLI:

```bash
docker --version
docker context ls
docker context show
docker version
docker info
docker run --rm hello-world
```

If the daemon is not ready on Linux **with Docker Engine installed as a systemd service**, inspect:

```bash
sudo systemctl status docker
sudo systemctl status containerd
```

Once you confirm the Docker service is installed but stopped, on a machine you are authorized to administer you can start it:

```bash
sudo systemctl start docker
docker version
```

These `systemctl` commands do not apply to Docker Desktop, non-systemd hosts, or rootless Docker setups running under user services. For rootless Docker, `systemctl --user status docker` and a user socket may apply; consult the guide for that installation mode.

### 6.3. Specific Diagnostic Scenarios

**Scenario A — Client present, Server missing.** `docker --version` prints a version, while `docker version` fails to connect. Check `docker context ls` and daemon/Desktop status. If the context points to a remote host, starting local Docker Desktop will not fix the remote endpoint error.

**Scenario B — Switched context and "lost" old images.** Previously `docker images` showed `hello-world`, but after switching contexts it vanished. Each Engine has its own image store; switching contexts means you may be querying a different daemon. Verify with `docker context show` and `docker info`.

**Scenario C — `docker info` succeeds, but `hello-world` fails to pull.** The CLI → Engine path works; investigate DNS, proxy, TLS, Docker Hub/registry access, and network policies. Do not rush to uninstall/reinstall Docker.

**Scenario D — `hello-world` finishes and `docker ps` is empty.** `docker ps` defaults to listing running containers only. Run `docker ps -a` after running without `--rm`, or check `docker logs` before cleaning up.

**Scenario E — Linux reports `permission denied` on the Docker socket.** First inspect socket ownership and the active user. The `docker` group generally grants very broad daemon control (effectively equivalent to root on hosts running a rootful daemon). Do not make the socket world-writable via `chmod 666`. If your organization enforces access policies, use an admin-approved method or an appropriate rootless setup.

## 7. Recording Results in an Environment Checklist

A concise checklist sufficient for others to review the environment before exercises:

| Step | Command | Pass criteria |
| --- | --- | --- |
| 1. CLI | `docker --version` | CLI prints its version |
| 2. Client ↔ Server | `docker version` | Shows both Client and Server without connection errors |
| 3. Right Engine selected | `docker context show` | Context/endpoint matches where containers are expected to run |
| 4. Engine info | `docker info` | Reads Server details, OS/Arch, runtime, and core settings |
| 5. Real container | `docker run --rm hello-world` | Prints `Hello from Docker!` and exits cleanly |

To capture condensed output for an inspection report:

```bash
docker context show
docker version --format 'CLI={{.Client.Version}} Engine={{.Server.Version}}'
docker info --format 'OS={{.OSType}} Arch={{.Architecture}} Runtime={{.DefaultRuntime}}'
docker run --rm hello-world
```

**Never fabricate or assume output in a report.** Versions, OS, architecture, runtime, context, and container state must come from the actual machine. In CI checks, scripts should fail fast when any step fails and report the failing command and exit code; never treat having only the Docker CLI as proof of deployment readiness.

### What `hello-world` Does Not Prove

Even when all three commands succeed, these areas still require dedicated tests matched to deployment goals:

- **Build:** `docker build`/BuildKit can fail on Dockerfile syntax, caching, resource limits, or registry access.
- **Compose:** `docker compose version` and a multi-service run are needed to verify the plugin and Compose config.
- **Networking:** test `-p`, internal DNS, container-to-container, and external access; `hello-world` opens no ports.
- **Storage:** test bind mounts and volumes with proper read/write permissions; `hello-world` does not verify data persistence.
- **Resources/security:** test CPU/RAM/PID limits, rootless mode, user permissions, read-only filesystems, and organizational policies per workload.

## 8. Self-Check Questions and Exercise

1. Why can `docker --version` succeed while `docker version` still fails? What would you check next?
2. In `docker version`, are differing **Client OS/Arch** and **Server OS/Arch** values necessarily an error? Give an example.
3. `docker info` succeeds, yet `docker run hello-world` times out while pulling. Should you inspect the daemon or the path to the registry first? Explain.
4. After running `hello-world`, `docker ps` lists no containers. How can you prove the container ran and exited cleanly?
5. Why should you never set Docker socket permissions to `chmod 666` just to bypass a permission denied error?

**Hands-on exercise:** Run the checklist steps in an authorized lab environment. Record the context name, Client/Server versions, `OSType`, `Architecture`, `DefaultRuntime`, `hello-world` output, and exit code (using the inspection approach in Section 5). Explain what each piece of evidence reveals about the Docker execution path and the limits of what it verifies.

## References

- [Docker CLI — docker version](https://docs.docker.com/reference/cli/docker/version/): Client/Server sections, API version negotiation, output formatting.
- [Docker CLI — docker system info](https://docs.docker.com/reference/cli/docker/system/info/): `docker info` contents and options.
- [Docker Engine — Quick install / Check the installation](https://docs.docker.com/get-docker/engine/): verifying installation with the `hello-world` image.
- [Docker Engine — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): Docker socket permissions and Linux practices.
- [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): secure daemon connections over SSH or TLS.
- [Docker CLI — docker context](https://docs.docker.com/reference/cli/docker/context/): managing Engine connection contexts.
