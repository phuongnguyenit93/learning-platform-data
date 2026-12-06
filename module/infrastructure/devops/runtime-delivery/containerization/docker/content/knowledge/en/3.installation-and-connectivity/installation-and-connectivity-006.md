# Connecting the CLI to the Daemon via Socket or Remote Endpoint

The Docker CLI is the tool developers invoke with commands like `docker ps`, `docker build`, or `docker compose up`; the **Docker daemon** (`dockerd`) is the Docker Engine process that executes most requests to manage images, containers, networks, and volumes. The CLI can run on the same machine as the daemon or connect to a Docker Engine on another host. Therefore, **whether a `docker` command succeeds or fails depends first on which endpoint the CLI is using**.

This lesson belongs to the **Installation and Connectivity** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Alongside understanding Engine architecture, images, containers, networking, volumes, Dockerfiles, BuildKit, and Compose, learners need to verify the exact target daemon before deploying, optimizing builds, setting resource limits, checking supply chain security, or investigating operational incidents. This section focuses on the connection path from CLI to daemon and how to configure and inspect endpoints over **Unix sockets, Windows named pipes, SSH, and TLS-protected TCP**.

## 1. Distinguishing CLI, Daemon, and Endpoint

When you enter:

```bash
docker ps
```

The Docker CLI parses arguments, determines the active endpoint, sends a request over the **Docker Engine API**, receives the response from the daemon, and prints the container list. The CLI does not scan host processes by itself to discover containers; all returned data comes from the Docker Engine it connects to.

```mermaid
flowchart LR
    U["Terminal / shell"] --> CLI["Docker CLI"]
    CLI --> C["Select endpoint via context, env var, or CLI flag"]
    C -->|Unix socket / named pipe| L["Docker Engine in local environment"]
    C -->|SSH or TCP + TLS| R["Docker Engine on remote host"]
    L --> A["Images / containers / networks / volumes"]
    R --> B["Images / containers / networks / volumes"]
```

Key terminology:

| Term | Meaning | Examples |
| --- | --- | --- |
| **Client (Docker CLI)** | Executable invoked from the terminal that calls the Engine API | `docker version`, `docker ps` |
| **Daemon (`dockerd`)** | Server side of Docker Engine processing requests and coordinating the runtime | `docker` service on Linux |
| **Endpoint** | Address and protocol the CLI uses to connect to the daemon | `unix:///var/run/docker.sock`, `ssh://deploy@host` |
| **Transport** | Mechanism carrying requests across the client/server boundary | Unix socket, named pipe, SSH, TCP/TLS |
| **Docker context** | Named profile storing an endpoint and related connection settings | `default`, `desktop-linux`, `staging` |
| **Engine API** | Interface used by the CLI and other tools to control the daemon | API returning container info |

A machine can have the Docker CLI installed without running Docker Engine; in that case `docker --version` still prints the **client** version, while `docker info` or `docker ps` fails because it cannot reach the **server**. Conversely, a CLI on a laptop can send commands to a daemon on a remote server without needing a daemon running on the laptop.

**Rule to remember:** Docker commands act on the daemon the CLI is connected to, not automatically on the host where the terminal is open.

## 2. Common Connection Mechanisms

| Mechanism | Example endpoint | Use case | Notes to keep in mind |
| --- | --- | --- | --- |
| **Unix domain socket** | `unix:///var/run/docker.sock` | CLI connecting to a daemon in the same Linux environment | Permissions on the socket are highly sensitive |
| **Windows named pipe** | `npipe:////./pipe/docker_engine` | Windows Docker CLI connecting to an Engine exposed via named pipe | Pipe path and target Engine depend on Docker Desktop/Windows config |
| **SSH** | `ssh://deploy@engine.example.com` | Controlling a remote Linux Engine over SSH | Requires SSH auth and Docker access permissions on the target host |
| **TCP + verified TLS** | `tcp://engine.example.com:2376` | Systems needing network connections with TLS certificates | Server must configure TLS properly; verify CA and identity |
| **Unauthenticated TCP** | `tcp://engine.example.com:2375` | Referenced only to recognize risky configurations | Never expose a daemon this way to untrusted users or networks |

`2375` and `2376` are **conventional ports**, not guarantees that every system uses those exact ports. Actual endpoints are configured by Docker Engine, the environment, and administrators. Two endpoints pointing to the same daemon produce identical results; two endpoints pointing to different daemons display separate sets of containers.

### 2.1. Unix Sockets on Linux

Standard Docker Engine installations on Linux typically listen at the socket:

```text
/var/run/docker.sock
```

The corresponding endpoint syntax is:

```text
unix:///var/run/docker.sock
```

The three slashes after `unix:` denote a URI pointing to an absolute path. The Docker CLI may use this endpoint when contexts and environment variables do not specify another target.

```bash
# Check permissions and file type of the socket on Linux
ls -l /var/run/docker.sock

# Verify an explicitly specified endpoint
docker --host unix:///var/run/docker.sock version
```

`ls -l` typically shows a leading `s` character if the path is a Unix socket. The socket file existing does not guarantee the daemon is responsive; `docker version` returning a `Server` section is a clearer communication check.

**Regarding permissions:** many installations permit `root` and members of the `docker` group to access the socket. Permission to control a privileged Docker daemon on a host typically equates to achieving very high privileges on that host. Therefore, do not run `chmod 666 /var/run/docker.sock` to fix errors for all accounts, and do not casually bind-mount the Docker socket into containers.

For **rootless Docker**, the daemon runs under an unprivileged account and the socket typically resides at a path like:

```text
unix:///run/user/1000/docker.sock
```

`1000` is merely an example UID; the actual path usually tracks `XDG_RUNTIME_DIR`, such as `$XDG_RUNTIME_DIR/docker.sock`. You cannot deduce the active socket solely from a username; inspect the current context/endpoint.

### 2.2. Named Pipes on Windows

The Docker CLI running directly on Windows can use a **named pipe** instead of a Unix socket:

```text
npipe:////./pipe/docker_engine
```

A named pipe is a Windows inter-process communication mechanism. When using Docker Desktop with Linux containers, the Linux Engine normally runs inside the Docker Desktop-managed Linux environment while the software exposes the appropriate endpoint for the Windows CLI. When running the CLI inside WSL, the endpoint may appear as a Unix socket via Docker Desktop's WSL integration.

Example in PowerShell:

```powershell
docker version
docker context ls
docker context show
```

Do not run `ls -l /var/run/docker.sock` in Windows PowerShell to check whether a named pipe exists. First determine whether **the CLI is running on Windows, WSL, or a Linux VM**.

### 2.3. Docker Desktop on macOS and Windows

Docker Desktop provisions and manages the appropriate Engine environment, particularly for Linux containers on macOS/Windows. The user-side CLI interacts with the Engine via the Desktop-managed socket, named pipe, or integration point.

Some installations use a context named `desktop-linux`; some environments also have a `default` context. A context name **is not proof** that Docker always uses `/var/run/docker.sock` or a fixed path.

Verify in practice:

```bash
docker context show
docker context ls
docker context inspect "$(docker context show)"
docker version
```

The final command should display both `Client` and `Server` when connected. When reviewing output on Docker Desktop, confirm the daemon belongs to the active Desktop environment to avoid confusing it with another Linux Engine on the machine or inside WSL.

## 3. Docker Context: Choosing the Right Daemon Before Running Commands

**Docker context** is a Docker CLI mechanism for saving named endpoint profiles. This lets you switch between development and staging/test machines without memorizing long connection strings.

Basic commands:

```bash
# List contexts and mark the active context with *
docker context ls

# Print the currently selected context name
docker context show

# Inspect endpoint details of the default context
docker context inspect default

# Inspect all contexts as JSON
docker context inspect
```

In `docker context ls` output, the `DOCKER ENDPOINT` column shows which Engine each context points to. The `*` indicates the active context in CLI config, though environment variables or command-line flags can override the endpoint for a specific invocation. Do not rely solely on the `*` marker when troubleshooting.

### 3.1. Creating an SSH Context for a Remote Server

Suppose an organization's staging server has SSH at `engine.example.com`, the `deploy` account is authorized to use Docker on that host, and Docker Engine is installed there.

```bash
docker context create staging \
  --description "Docker Engine on staging server" \
  --docker "host=ssh://deploy@engine.example.com"
```

This creates a context named `staging` in local CLI config; it **does not install or start Docker Engine** on the remote machine. To inspect it or test connectivity without changing your default context:

```bash
docker context inspect staging
docker --context staging version
docker --context staging info
docker --context staging ps
```

Using `docker --context staging ...` is a safe practice when you only need to inspect a specific Engine. Most commands such as `docker ps` or `docker images` with this context interact with the **staging server**, not your laptop.

If you want to switch the active context in CLI config:

```bash
docker context use staging
docker context show
```

Once finished, switch back to your local context when appropriate:

```bash
docker context use default
docker context show
```

`default` does not automatically guarantee a local Engine is active, especially if environment variables or Desktop settings changed. Verify the endpoint before running high-impact commands.

### 3.2. Using Environment Variables or Flags Instead of Context

The Docker CLI can accept an endpoint directly via `DOCKER_HOST` or `--host`/`-H`. Example on Linux:

```bash
# Set DOCKER_HOST for a single Bash command
DOCKER_HOST=unix:///var/run/docker.sock docker version

# Specify the endpoint on the command line
docker --host unix:///var/run/docker.sock info
```

In PowerShell:

```powershell
# Inspect variables in the current PowerShell session, if set
$env:DOCKER_HOST
$env:DOCKER_CONTEXT
```

`DOCKER_CONTEXT` selects a context by name and takes precedence over `DOCKER_HOST` and the context set by `docker context use`. The `--context` flag selects a context for **one specific command** and overrides `DOCKER_CONTEXT`/`DOCKER_HOST`. Therefore, if the CLI connects to the "wrong machine," check command flags, `DOCKER_CONTEXT`, `DOCKER_HOST`, and the selected context.

**Do not combine `--host` and `--context` in the same command** unless you know the exact behavior of your CLI version; the two target specifiers express conflicting intent. For regular work across multiple environments, named contexts are usually easier to audit than a `DOCKER_HOST` set by scripts or shell profiles.

Example setting context via environment variable for **one Bash command**:

```bash
DOCKER_CONTEXT=staging docker ps
```

Example switching context for **one command** without modifying stored configuration:

```bash
docker --context staging ps
```

### 3.3. Mapping Contexts to Real Actions

| Need | How to perform | Rationale |
| --- | --- | --- |
| Check connected Engine | `docker version` and `docker info` | Distinguish `Client` from `Server` |
| Identify selected context | `docker context show` | See the current profile name |
| Inspect context endpoint | `docker context inspect staging` | See which target Docker has saved |
| Query a remote host for one command | `docker --context staging ps` | Avoid changing default context |
| Switch environment for a session | `docker context use staging` | Convenient across consecutive commands |
| Check overriding variables | `DOCKER_HOST`, `DOCKER_CONTEXT` | Find why terminals or pipelines behave differently |

Commands like `docker context inspect` and `docker context ls` only show **saved configuration**; they do not prove the daemon is reachable. Run an actual connection check such as `docker --context staging version` or `docker --context staging info` to separate configuration from live operational state.

## 4. Connecting to a Remote Daemon Over SSH

SSH is a practical choice for remote administration because it leverages existing user accounts, SSH keys, and encrypted transport.

```mermaid
sequenceDiagram
    participant CLI as Local Docker CLI
    participant SSH as SSH to target host
    participant Dockerd as Remote Docker daemon
    CLI->>SSH: Connect to deploy@engine.example.com
    SSH->>Dockerd: Forward Engine API requests via socket on target host
    Dockerd-->>SSH: Engine API response
    SSH-->>CLI: Return output for docker ps / version
```

Many modern CLI versions rely on SSH and a remote API forwarding helper (`docker system dial-stdio`) on the target host. Having only an SSH server without Docker Engine and the required CLI/daemon components on the target is not sufficient.

Typical prerequisites:

1. From the machine running the Docker CLI, you must be able to SSH to the host, verify a trusted host key, and authenticate via SSH key or permitted method.
2. The remote side has an active Docker Engine and a Docker CLI supporting the forwarding mechanism.
3. The SSH account has valid permissions to access the Docker daemon on the target host.
4. Network/firewall rules permit SSH connections to that host.
5. Remote Engine administration is authorized by the organization, because daemon control affects host resources.

Standalone SSH check:

```bash
ssh deploy@engine.example.com
```

Log in solely to verify access, then exit the shell. If using an SSH agent or multiple keys, configure OpenSSH so the Docker CLI can use the same credentials. Never disable host key verification to "quickly fix" connection errors; doing so bypasses a vital SSH security safeguard.

After creating the `staging` context:

```bash
docker --context staging version
docker --context staging ps --all
```

**Limitations to understand:** an SSH context is not an account management tool, does not grant Docker permissions to `deploy`, does not open firewalls, and does not install the Docker daemon remotely. Nor does the Docker CLI run arbitrary commands over an SSH shell to reconfigure the target OS.

## 5. Connecting Over TCP with TLS

Docker Engine can also expose the Engine API over TCP. Because this API can control containers, host mounts, and privileged resources, exposing an unauthenticated TCP daemon is a severe risk. **When remote TCP is necessary, use TLS with server verification and client authorization**, and restrict network access to the endpoint.

The example below illustrates **the client side only**. It assumes an administrator already configured the daemon at `engine.example.com:2376` to require TLS, supplied a trusted CA, and issued client certificates to authorized users. Nothing in this command enables TLS on the daemon itself.

```bash
docker \
  --host tcp://engine.example.com:2376 \
  --tlsverify \
  --tlscacert "$HOME/.docker/remote-tls/ca.pem" \
  --tlscert "$HOME/.docker/remote-tls/cert.pem" \
  --tlskey "$HOME/.docker/remote-tls/key.pem" \
  version
```

| Flag | Role |
| --- | --- |
| `tcp://engine.example.com:2376` | Pre-configured TCP address of the daemon |
| `--tlsverify` | Require TLS and verify peer certificates per CLI config |
| `--tlscacert` | Trusted CA used to verify the server certificate |
| `--tlscert` | Client identity certificate for mutual TLS when required by server |
| `--tlskey` | Private key matching the client certificate; protect as a secret |

TLS verification checks hostname/IP match against the server certificate, validity period, CA chain, certificate key usage, and system clock. Validation failures can stem from the wrong CA, missing SAN hostnames, expired certificates, mismatched cert/key pairs, or server policy rejecting the client.

`DOCKER_TLS_VERIFY` and `DOCKER_CERT_PATH` are environment variables that affect CLI TCP connections. When using them, check them alongside `DOCKER_HOST` and `DOCKER_CONTEXT` to avoid mixing settings from two different machines.

**Do not disable TLS verification**, never share client private keys in repositories or images, and never treat port 2376 as inherently "safe" unless the server actually enforces and validates TLS. Even an encrypted TCP connection requires proper identity verification, authorization, and network restrictions.

## 6. Layer-by-Layer Connection Verification Workflow

When `docker ps` fails, determine whether the fault lies in **target selection, transport, authentication, access permissions, or daemon health**. The workflow below avoids editing the wrong config.

### Step 1 — Identify Client and Server

```bash
docker --version
docker version
docker info
```

- `docker --version` prints only the CLI version; it does not prove the daemon is running.
- `docker version` attempts to return both `Client` and `Server`; a `Server` error points to connectivity or daemon issues.
- `docker info` shows Engine details when connected, helping confirm which environment is in use.

### Step 2 — Inspect the Selected Endpoint

```bash
docker context ls
docker context show
docker context inspect
```

If output shows an SSH endpoint when you intended to work locally, a wrong context or `DOCKER_CONTEXT`/`DOCKER_HOST` set by a shell profile, IDE, or CI environment may be responsible. On Linux/macOS, inspect:

```bash
printenv DOCKER_HOST
printenv DOCKER_CONTEXT
printenv DOCKER_TLS_VERIFY
printenv DOCKER_CERT_PATH
```

`printenv` returns a non-zero exit code if a variable is unset; that is not a Docker error. In PowerShell, check `$env:DOCKER_HOST`, `$env:DOCKER_CONTEXT`, and related variables.

### Step 3 — Check the Transport

**If using a Linux Unix socket:**

```bash
ls -l /var/run/docker.sock
id
docker --host unix:///var/run/docker.sock version
```

If the socket does not exist, inspect the daemon and how Docker was installed. On Linux with `systemd`, administrators can check service status:

```bash
systemctl status docker
```

For rootless Docker, inspect the user-level daemon service such as `systemctl --user status docker` and the socket in the user runtime directory. Do not start or stop services on shared hosts without understanding that host's operational policy.

**If using an SSH endpoint:**

```bash
ssh deploy@engine.example.com
docker --context staging version
```

Testing SSH standalone separates DNS, routing, firewall, host key, and SSH account failures from Docker permissions or daemon failures. If SSH works but the CLI still cannot connect to the Engine, check the remote Docker CLI, socket permissions, and `dockerd` status.

**If using TCP/TLS:** verify hostname/IP and port, network path, CA certificate, certificate expiration, SANs, and client key. `connection refused` differs from `x509: certificate ...`: the former suggests nothing is listening or traffic is rejected, whereas the latter indicates TLS validation failed.

### Step 4 — Check Permissions Without Widening Access Recklessly

Example error:

```text
permission denied while trying to connect to the Docker daemon socket
```

This can occur when the CLI process is not permitted to open the Unix socket. Check socket owner, group, mode, current user identity, and which daemon the context targets. Members of the `docker` group generally have host-level impact equivalent to root when the daemon runs privileged; grant access strictly per organizational policy.

Running `sudo docker ...` may succeed yet cause the CLI to read **a different user's (`root`'s) context and credentials**. Thus, "it works with sudo" does not prove the regular user's CLI configuration is fixed.

## 7. Common Errors and Resolution Guide

| Symptom | Likely causes | Evidence to inspect | Resolution |
| --- | --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon stopped, wrong endpoint, missing socket/pipe | `docker version`, `docker context inspect`, service status | Select the right Engine or restore the service per procedure |
| `permission denied` on Unix socket | File/socket permissions or account lacks access | `ls -l`, `id`, daemon permissions | Grant access per policy; consider rootless |
| `connect: connection refused` | No daemon/forwarder listening at chosen endpoint | Endpoint, port, firewall, daemon | Verify service and address; never assume server is up |
| `no such host` or DNS resolution error | Wrong hostname or broken DNS | SSH/TCP endpoint name and client DNS | Fix endpoint hostname or DNS configuration |
| `Permission denied (publickey)` over SSH | Invalid SSH key, user, or agent | Standalone SSH, key config, remote permissions | Fix SSH authentication |
| SSH logs in, but Docker fails | Missing remote CLI, stopped daemon, or user lacks socket rights | `docker --context ... version`, remote permissions/service | Fix remote configuration with admin rights |
| `x509`, `unknown authority`, `certificate expired` | Wrong CA, SAN, expired cert, or clock skew | Cert chain, hostname, system time | Issue/use valid certificates while keeping TLS verification enabled |
| `client version ... is too old` | CLI and daemon API mismatch | `docker version` Client/Server sections | Update client or manage supported API versions |
| `docker ps` shows unfamiliar or missing containers | CLI switched to a different Engine | Context, endpoint, `docker info` | Verify and re-select the intended Engine |
| `docker compose` runs, but app isn't reachable on laptop | Compose ran on remote daemon; port published on remote host | Context, port mappings, host network | Access the right host or establish an intentional tunnel/proxy |

Error strings vary across Docker versions and operating systems. Read full stderr output and cross-check context, transport type, and target daemon before making changes.

## 8. Crucial Differences When Using a Remote Engine

When moving from local Docker to a remote Engine, several concepts commonly cause confusion:

### 8.1. Whose `localhost` Is It?

Suppose your local workstation has the Docker CLI, with the context pointing to an Engine on `engine.example.com`. If you run:

```bash
docker --context staging ps
```

It lists containers on the **remote server**. If you deploy an app via that context with `-p 8080:80`, port 8080 is published on the **host running the remote Engine**, not automatically on your laptop. If the port binds to `127.0.0.1` on the remote host, reaching it from your laptop browser requires an explicit access mechanism such as an intentionally configured SSH tunnel.

### 8.2. Bind Mounts Belong to the Daemon Host's Filesystem

If you instruct a remote daemon to create a container with bind mount `/srv/data:/data`, `/srv/data` is normally resolved on **the machine running the daemon**, not `/srv/data` on the machine where you typed the command. This is especially important in Compose:

```yaml
services:
  app:
    image: nginx:alpine
    volumes:
      - /srv/shared-site:/usr/share/nginx/html:ro
```

With a remote Engine, `/srv/shared-site` must exist on the remote host with read permissions; having that folder only on your laptop will not make the mount succeed. Docker Desktop file sharing is a specific local integration behavior that must be verified per environment.

### 8.3. Build Context and Data Sent to the Daemon

When running `docker build` against a remote Engine, builds depend on the Docker CLI, selected BuildKit/builder, and how the build context is transferred. Local build context files may be uploaded to the remote builder/daemon. Therefore:

- Use `.dockerignore` to exclude unnecessary files.
- Keep `.env`, private keys, tokens, or sensitive data out of the build context when unneeded.
- Use BuildKit secret mounts for secrets needed during build rather than `ARG`, `ENV`, or image layers.
- Confirm the target builder and Engine before building; `docker context` and `docker buildx` may have related yet non-identical builder configurations across workflows.

If your work involves supply chain security or build reproducibility, record the builder, image digest, Dockerfile source, and registry alongside the context used.

### 8.4. Docker Compose Also Targets a Specific Daemon

`docker compose` orchestrates multi-service stacks, yet its actions still target the selected Docker Engine. For example:

```bash
docker --context staging compose ps
```

This queries the stack on the matching remote Engine when Compose supports that context. Created resources such as networks, volumes, and containers also live in the remote Engine's environment. Using the same project name on two daemons does not mean they share data.

## 9. Safe Practice: Comparing Local and Remote Contexts

This exercise **does not create, modify, or delete any containers**. Its goal is to practice proving which daemon a command targets.

**Prerequisites:** Docker CLI installed; for the remote portion, an authorized host with SSH access and an available Docker Engine. Replace `deploy@engine.example.com` with an actual account/host in your lab environment; addresses in docs are examples only.

**Part A — Inspect current configuration:**

```bash
docker --version
docker context ls
docker context show
docker context inspect
docker version
docker info
```

Record the active context, endpoint, `Server` section of `docker version`, and Engine info in `docker info`. If `docker version` shows only Client, do not conclude Docker Engine is running.

**Part B — Create a remote SSH context:**

```bash
docker context create lab-ssh \
  --description "Docker lab over SSH" \
  --docker "host=ssh://deploy@engine.example.com"

docker context inspect lab-ssh
docker --context lab-ssh version
docker --context lab-ssh ps
```

If no remote host is available, stop after Part A; do not open TCP services or create root-privileged accounts just to complete this step. In an environment with a real remote host, compare container lists or Engine info between the original context and `lab-ssh` to observe two distinct daemons.

**Part C — Optional: remove the lab context when finished:**

```bash
docker context rm lab-ssh
```

This command only removes the context profile **on the client**; it does not stop Docker Engine, delete containers, or revoke SSH accounts on the remote host. Delete only contexts you created for this exercise.

**Result to explain:** Why can `docker context inspect lab-ssh` succeed even when `docker --context lab-ssh version` fails? Because the first reads local config while the second requires a live connection to the daemon.

## 10. Security Principles When Granting Connection Access

The Docker daemon is a sensitive resource-management interface. Before granting access to users or automation, check:

1. **Right endpoint:** confirm contexts by both name and endpoint; in CI/CD, specify the target Engine/builder explicitly to avoid deploying to the wrong target.
2. **Secure transport:** prefer SSH with host key verification or TCP with verified TLS and network policies; never expose an unauthenticated daemon.
3. **Practical least privilege:** the `docker` group on a rootful daemon typically grants very high privilege; manage accessing accounts as privileged accounts.
4. **Keys and certificates:** protect SSH private keys, client TLS keys, and secrets; never bake them into Docker images or commit them to repositories.
5. **Auditing and lifecycle:** track who uses which endpoints, manage account/certificate issuance and revocation, and keep Engine/CLI updated.
6. **Keep sockets out of untrusted workloads:** bind mounting the Docker socket into a container or granting broad API access lets that container control the host daemon.
7. **Consider rootless or isolation:** rootless mode can reduce the impact of a privileged daemon in appropriate scenarios, though accessible resources still require control.

## 11. Self-Check Questions

1. Why can `docker --version` succeed while `docker ps` reports it cannot connect to the daemon?
2. When the Docker CLI runs on a laptop using a remote context, which machine's containers does `docker ps` list?
3. How do Unix domain sockets and Windows named pipes differ from SSH/TCP connections in data transport scope?
4. Why must access to `/var/run/docker.sock` on a rootful Docker Engine be treated as high privilege?
5. Does `docker context inspect staging` prove the remote Engine is running? Which command actually verifies that?
6. How can `DOCKER_HOST` and `DOCKER_CONTEXT` change the endpoint used when running `docker ps`?
7. Why should you never expose the Docker daemon over unauthenticated TCP, even on port 2375?
8. If SSH login succeeds yet the Docker CLI errors when connecting remotely, which layers should you inspect?
9. When using a remote Engine, which machine owns the host paths in bind mounts and published ports?
10. When using a remote context to build images, why do `.dockerignore` and BuildKit secrets still matter?

**Key takeaway:** The Docker CLI is a client sending Engine API calls to a **specific daemon** over a socket, named pipe, SSH, or TCP/TLS. Contexts and connection options determine **which target a Docker command acts upon**. To deploy and debug safely, identify the endpoint, verify the Server section, check permissions and transport, and remember that networks, volumes, containers, and bind mounts belong to the daemon's environment—not automatically to the machine where your terminal sits.
