# Docker Context and Identifying Which Daemon Receives Commands

In the **Preparing the Environment and Working with the Container Engine** chapter, this lesson explains how the Docker CLI chooses its target Docker daemon and how to verify which daemon is actually handling commands. When working across a personal laptop, staging server, production host, or Docker Desktop, the exact same `docker ps` command can query completely different environments. Docker context lets you store and switch connection configurations; environment variables and command-line options can override the default context.

This is a critical operational skill in the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module. Learners need to understand how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups; distinguish containers from virtual machines; and know how to build, distribute, and run images, as well as manage networking, storage, resources, security, and deployment lifecycles. Before performing those operations, make sure the CLI is connected to the right daemon to avoid modifying the wrong environment.

## Learning Objectives

After this lesson, learners will be able to:

- Explain how a Docker context stores connection information to a Docker daemon.
- Distinguish the default context, currently selected context, `DOCKER_HOST`, `DOCKER_CONTEXT`, and the `--context` flag.
- Create, list, inspect, switch, and delete Docker contexts.
- Identify the endpoint and identity of the daemon receiving commands using `docker context inspect`, `docker version`, and `docker info`.
- Connect to remote daemons over SSH or TLS-protected TCP and recognize the risks of exposing an unprotected Docker API.
- Understand how a remote daemon affects ports, volumes, bind mounts, and data.

## 1. The Docker CLI Sends Commands to a Specific Daemon

The Docker CLI is the program users invoke in the terminal. For commands that operate on the container engine, the CLI sends requests over the Docker Engine API to a Docker daemon (`dockerd`). The daemon receives requests and manages containers, images, networks, volumes, and related resources on the host where it runs.

The connection endpoint determines the target daemon. Depending on OS and installation, the endpoint can be:

| Endpoint type | Example | Meaning |
|---|---|---|
| Unix socket | `unix:///var/run/docker.sock` | Common local socket on Linux |
| Rootless Unix socket | `unix:///run/user/1000/docker.sock` | Rootless daemon socket; path varies by user and configuration |
| Windows named pipe | `npipe:////./pipe/docker_engine` | Common local communication channel on Windows |
| Unencrypted TCP | `tcp://server.example.com:2375` | API over TCP; should not be exposed to untrusted networks |
| TCP with TLS | `tcp://server.example.com:2376` | API over TCP protected by TLS when authentication is configured properly |
| SSH | `ssh://deploy@server.example.com` | Docker CLI uses SSH to access a daemon on a remote host |

When using Docker Desktop on macOS or Windows, the Linux daemon typically runs inside a Desktop-managed Linux environment. The CLI on the user's machine connects to that environment through a context configured by Docker Desktop. Thus, running a terminal on Windows does not mean Linux containers run directly on the Windows kernel.

If the CLI points to the wrong endpoint, familiar commands can still succeed while acting on a different server. For example, `docker rm`, `docker volume rm`, or `docker system prune` might delete resources in a remote environment. Verifying the connection target is the first step before any operation that modifies data or container lifecycles.

## 2. What Is a Docker Context?

A Docker context is a named connection configuration describing how the Docker CLI communicates with a Docker endpoint. A context typically contains the Docker daemon's endpoint and any TLS information required if the connection uses TLS. The Docker CLI stores contexts in the user's configuration directory for reuse.

A context is not a container, image, network, or virtual environment. Nor does it create a new daemon. A context merely tells the CLI which endpoint to send requests to and which connection details to use.

Docker usually has a `default` context. Its endpoint depends on the operating system and installation. On Linux, it typically points to the local Unix socket; on Windows, it may use a named pipe. Docker Desktop may create an additional context such as `desktop-linux` depending on version and platform.

A context can represent:

- A local Docker daemon on a development machine.
- A rootless Docker daemon belonging to a user account.
- A Docker daemon on a staging or production server.
- Docker Desktop's Docker daemon.

For example, a team might name contexts `dev-local`, `staging`, and `prod-asia`. The name is just a label chosen by the operator; the endpoint inside determines the target server.

## 3. How the Docker CLI Selects Context and Endpoint

The Docker CLI has multiple connection configuration sources. Check every source that could override another, because the context selected in configuration is not necessarily the final endpoint a command uses.

Key configuration sources include:

| Configuration source | Role |
|---|---|
| `docker --context NAME ...` flag | Explicitly specifies the context for that command; overrides the default context and `DOCKER_HOST` |
| `DOCKER_CONTEXT` variable | Selects a context via the environment; overrides `DOCKER_HOST` and the context set by `docker context use` |
| `DOCKER_HOST` variable | Directly specifies a Docker daemon endpoint, such as a socket or SSH/TCP endpoint |
| Context selected by `docker context use` | Default choice saved in Docker CLI configuration when no higher-priority override is set |
| `default` context | Initial default context when no other context is chosen and no override exists |

You can remember the practical precedence order as: explicit `--context` flag, `DOCKER_CONTEXT`, `DOCKER_HOST`, and then the saved default context. If using the `--host` (`-H`) flag directly, check the rules for your CLI version and avoid combining endpoint selection mechanisms in ways that obscure configuration.

For example, if you ran `docker context use staging` but the current terminal has `DOCKER_HOST` pointing to a different daemon, commands may go to the endpoint from the environment variable. If `DOCKER_CONTEXT` is set, that context can override `DOCKER_HOST`. Similarly, `docker --context prod-asia ps` specifies an explicit target for that invocation.

`docker context use` updates the default context stored in the Docker CLI configuration. It does not clear or disable environment variables already active in the terminal. Therefore, if `docker context show` displays one context name while command output appears to come from a different server, inspect `DOCKER_*` environment variables and the effective endpoint.

## 4. Listing, Viewing, and Inspecting Contexts

Basic commands:

```bash
# List contexts and see which one is currently selected
docker context ls

# Display the current context name
docker context show

# Inspect detailed configuration of a context
docker context inspect default

# Inspect the endpoint of the staging context
docker context inspect staging
```

In `docker context ls` output, an asterisk (`*`) typically marks the selected context in the CLI configuration. This is a useful indicator, but not sufficient to conclude the effective endpoint if `DOCKER_CONTEXT` or `DOCKER_HOST` is set in the terminal.

`docker context inspect NAME` displays metadata and endpoints. For a Docker context, look at `Endpoints.Docker.Host`; its value may be a Unix socket, named pipe, SSH, or TCP URL. If the endpoint uses TLS, related settings appear in the context's TLS fields and material paths.

To view the current context and its endpoint in one check in Bash or PowerShell, you can run:

```bash
docker context show
docker context inspect "$(docker context show)"
```

The example above uses Bash command substitution syntax. In PowerShell, you can use:

```powershell
$contextName = docker context show
docker context inspect $contextName
```

If using `DOCKER_HOST` to point directly to an endpoint, inspecting the saved context may not reflect the endpoint selected by the environment variable. Check environment variables and verify the daemon in the next step.

## 5. Identifying Which Daemon Actually Receives Commands

Do not rely solely on the context name. Combine client-side configuration with information returned by the daemon.

### Step 1: Check Docker Environment Variables

On Bash or similar shells:

```bash
env | grep '^DOCKER_'
```

In PowerShell:

```powershell
Get-ChildItem Env:DOCKER_*
```

Watch for common variables:

- `DOCKER_CONTEXT`: context selected via the environment.
- `DOCKER_HOST`: endpoint specified directly.
- `DOCKER_TLS_VERIFY`: enables TLS verification in Docker CLI configurations that use this variable.
- `DOCKER_CERT_PATH`: client certificate location in legacy TLS configurations.
- `DOCKER_CONFIG`: Docker CLI configuration directory replacing the default location.

`DOCKER_CONFIG` can make the CLI read a different set of contexts and credentials than another account or terminal. When comparing output between two terminal windows, check this variable alongside endpoint variables.

### Step 2: View the Context Reported by the CLI

```bash
docker context show
docker context ls
```

These commands show the saved context selection and the context reported by the CLI. Continue checking the endpoint because environment variables can alter the target connection.

### Step 3: Check the Configured Endpoint

If the selected context is `staging`, run:

```bash
docker context inspect staging
```

Look for `Endpoints.Docker.Host`. If `DOCKER_HOST` is set, compare that variable's value with the inspected endpoint. If `DOCKER_CONTEXT` is set, check which context it names. When absolute certainty is required, pass `--context NAME` explicitly in verification commands to eliminate ambiguity from the default context.

### Step 4: Query the Daemon for Identity and Version

```bash
# Display both client and server information
docker version

# Display details of the responding daemon
docker info

# Retrieve concise identifying fields
docker info --format '{{.Name}} | {{.ServerVersion}} | {{.DockerRootDir}}'
```

`docker version` has Client and Server sections. When the CLI connects successfully, Server reflects the engine answering requests. `docker info` provides details such as machine name, OS, kernel, storage driver, Docker root directory, container count, and image count. Combining these fields with the endpoint confirms the target daemon.

When inspecting a specific context, use:

```bash
docker --context staging version
docker --context staging info
```

To verify with a read-only operation:

```bash
docker --context staging ps
```

If the daemon is unreachable, the command may return a connection or authentication error. That error signals an issue with network path, permissions, or daemon state; it does not prove the context is configured properly.

### Step 5: Cross-Check with Environment Inventory

In multi-server systems, `Name` or `Operating System` alone may not be unique enough. Cross-check endpoint, hostname, Docker Root Dir, Server Version, and inventory or configuration confirmed by the administration team. Adopt clear context naming conventions, such as `prod-sg-01`, rather than generic names like `remote`.

Before any destructive or data-modifying operation, re-verify in the exact terminal and command about to be executed. A context can be changed by environment variables, shell startup scripts, or wrapper tools between commands.

## 6. Creating and Switching Docker Contexts

### Creating a Context for a Remote Daemon via SSH

SSH is a convenient option for accessing a remote daemon without exposing the Docker API directly over TCP. Example:

```bash
docker context create staging \
  --description "Docker daemon on staging" \
  --docker "host=ssh://deploy@staging.example.com"
```

This creates a context named `staging` pointing to the Docker daemon on `staging.example.com` via SSH as the `deploy` account. The SSH user from the client machine must be able to authenticate to the remote host; the remote account must also have access to the Docker socket. On many systems, Docker socket access or `docker` group membership equates to high administrative privilege on the host, so grant permissions in a controlled manner.

After creation:

```bash
docker context ls
docker context inspect staging
docker --context staging info
```

### Switching the Default Context

```bash
docker context use staging
docker context show
docker ps
```

From that point on, Docker commands without another override will use the default context `staging`. To return to the `default` context:

```bash
docker context use default
```

### Specifying a Context for a Single Command

When you only need to run one command on a specific daemon, use `--context`:

```bash
docker --context staging ps
docker --context prod-asia info
docker --context dev-local images
```

This makes the target connection explicit right in the command and is useful in scripts targeting multiple environments. In automated pipelines, specify the context or endpoint explicitly rather than relying on the pipeline account's default context.

### Deleting a Context

```bash
docker context rm staging
```

This removes the context configuration on the Docker CLI side. It does not remove the daemon, containers, images, or volumes on the server that the context pointed to. You cannot remove the currently active context; switch to another context first. Also note whether other scripts or users rely on that context in a shared configuration directory.

## 7. Remote Connections: SSH and TCP with TLS

### Connecting via SSH

With an SSH context, the Docker CLI uses SSH to execute requests against the daemon on the remote host. This leverages SSH's authentication and encryption mechanisms. Operators should use SSH keys or organization-approved authentication methods, verify host keys, and limit remote account permissions as needed.

SSH does not remove Docker authorization requirements on the server. If an account can control a rootful Docker daemon, that account generally holds very high capabilities on the host. Treat socket access as sensitive privilege.

### Connecting via TCP with TLS

Some environments require the Docker daemon to listen on TCP. In that case, configure TLS with appropriate client authentication, certificates, and CA. A context can store the TCP endpoint and TLS details for the CLI to use.

Never expose an unauthenticated or unencrypted Docker API to public or shared networks. An unprotected TCP endpoint can allow anyone able to reach it to control the daemon, create privileged containers, mount the host filesystem, and take over the host. Enable a listener only when clearly justified, and restrict it by network address, firewall, mutual TLS authentication, and access monitoring.

## 8. Which Resources Does a Context Affect?

When a context points to a remote daemon, Docker management operations execute on the remote server. This affects how you interpret filesystems, ports, and resources:

| Operation | What to keep in mind when the daemon is remote |
|---|---|
| `docker ps`, `docker images` | Displays containers and images on the target daemon |
| `docker pull` | Pulls images into the target daemon's image store |
| `docker run -p 8080:80` | Publishes the port on the host running the daemon; you must reach that host or corresponding network path |
| `docker run -v /data:/data` | Bind mount paths are interpreted on the host running the daemon, not automatically on the machine running the terminal |
| `docker volume create` | Creates the volume within the target daemon's storage scope |
| `docker system prune` | Cleans up resources on the target daemon and can cause data loss if pointed at the wrong environment |
| `docker build` | Build is executed by the builder attached to the endpoint; build context from client is sent per builder mechanism, while cache and output image belong to the corresponding builder/daemon environment |

For example, if a terminal on a laptop connects to the `staging` daemon, `docker run -v /home/user/data:/data ...` looks for `/home/user/data` on the staging host. It does not automatically mount the same-named directory on the laptop. For bind mounts from a client machine, verify paths and accessibility on the daemon host before running.

Similarly, publishing `-p 8080:80` listens on the remote host. Users must reach that host's network address, and firewalls/security groups must permit the corresponding traffic.

## 9. Docker Context vs. Kubernetes Context

The word "context" also appears in Kubernetes, but the two concepts belong to two different tools and two different management layers.

| Concept | Tool | What target does it select? |
|---|---|---|
| Docker context | Docker CLI | Docker daemon endpoint for managing containers, images, networks, and volumes |
| Kubernetes context | `kubectl` and kubeconfig | Default cluster, user, and namespace for Kubernetes commands |

`docker context show` does not tell you which cluster `kubectl` is operating on. Conversely, `kubectl config current-context` does not determine which Docker daemon `docker run` uses. When working with both ecosystems, check each tool's context separately before taking action.

## 10. Where Are Context Configurations Stored?

The Docker CLI stores user configuration in the Docker config directory. By default on Linux and macOS this is usually `~/.docker`; on Windows it is the `.docker` folder inside the user profile. If `DOCKER_CONFIG` is set, the CLI uses the specified directory instead of the default location.

Context metadata is typically stored under the `contexts` directory within Docker config, along with endpoints and necessary TLS material. Users generally do not need to edit these files directly; use `docker context` commands to create and manage contexts to avoid corrupting structure or permissions.

You can export and import contexts with:

```bash
docker context export staging --output staging.dockercontext
docker context import staging-copy staging.dockercontext
```

Exported files may contain sensitive configuration or connection material depending on the context. Protect the file, restrict recipients, do not commit credentials to repositories, and follow organizational secret distribution practices.

## 11. Safe Verification Procedure Before Operations

Before running state-changing commands, perform a brief verification:

1. Check `DOCKER_CONTEXT`, `DOCKER_HOST`, and `DOCKER_CONFIG` environment variables.
2. Run `docker context show` to see which context the CLI reports.
3. Inspect the endpoint with `docker context inspect NAME` and check for overrides.
4. Run `docker version` and `docker info` to identify the responding daemon.
5. Use `docker --context NAME ps` if you want to pin the daemon explicitly for an inspection or command.
6. Proceed only when hostname, endpoint, and environment match the intended target.

When troubleshooting, record the context name, endpoint, Server Version, and related host information along with the timestamp. These facts help the team reproduce the connection path and spot cases where two terminals are using different configurations.

## 12. Common Misconceptions

### The context marked with `*` is definitely the daemon being used

The `*` indicates the selected context in the list, but `DOCKER_CONTEXT`, `DOCKER_HOST`, or `--context` can change the effective target. Always verify both environment variables and daemon information.

### `docker context use` changes the daemon or moves containers

This command only changes the CLI's default connection configuration. It does not migrate containers, images, volumes, or data between hosts. Each daemon continues managing its own resources.

### A Docker context is a container or isolation namespace

A context is a client-side configuration for selecting an endpoint. Container isolation is still enforced by the kernel, runtime, and daemon configuration.

### With a remote context, bind mounts still read files from the laptop

Bind mounts are evaluated on the host running the daemon. The source path must exist with appropriate permissions on that host. Distinguish bind mounts from the build context sent from the client to the builder.

### Docker context and Kubernetes context are the same thing

The two concepts select targets for two different CLIs. Docker context selects a daemon; Kubernetes context selects a cluster, user, and namespace in kubeconfig.

### Opening a Docker TCP port is a simple and safe remote connection method

The Docker API holds extensive host-control privileges. TCP listeners require TLS client authentication, network restrictions, and access control. Never leave an unauthenticated daemon API exposed on a network.

## Self-Check

1. A terminal ran `docker context use staging`, yet `DOCKER_HOST` points to a different endpoint. What should you inspect to know which daemon commands will reach?
2. What is the difference between `docker context show`, `docker context inspect`, and `docker info`?
3. Why might `docker run -v /data:/data` fail when the CLI connects to a remote daemon even though `/data` exists on your laptop?
4. When should you use `docker --context staging ps` instead of switching the default context with `docker context use staging`?
5. Why does the Docker API over TCP require TLS and strict access control?
6. Which management targets do Docker context and Kubernetes context each select?

Being able to trace connection configuration sources, inspect endpoints, and verify daemon details ensures learners know exactly which server Docker commands affect. This is a foundational step for managing images, containers, networks, volumes, and deployment lifecycles intentionally.
