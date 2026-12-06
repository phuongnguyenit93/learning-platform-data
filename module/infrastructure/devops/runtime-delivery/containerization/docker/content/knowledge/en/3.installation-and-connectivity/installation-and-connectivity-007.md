# Managing Multiple Environments with docker context

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **Docker context** is, and the relationship between the Docker CLI, Docker Engine, and the endpoint the CLI targets.
- Create, inspect, switch, update, export, import, and remove contexts; distinguish the saved default context from a single-command context.
- Connect to remote Docker Engines over **SSH** or **TCP with TLS**, identifying server-side prerequisites and authorization principles.
- Predict the effect of `DOCKER_CONTEXT`, `DOCKER_HOST`, `docker context use`, and the `docker --context ...` flag.
- Use the right context when running Docker Compose, inspecting resources, and troubleshooting connection errors without accidentally acting on production.

## 1. Why Manage Multiple Docker Engines?

Imagine a developer responsible for managing three environments:

| Environment | Actual Docker Engine | Tasks |
| --- | --- | --- |
| **Local** | Docker Engine on a Linux machine or inside Docker Desktop | Testing images, running apps during development. |
| **Staging** | Docker Engine on a staging Linux server | Testing deployment configs close to production. |
| **Production** | Docker Engine on an operational server | Inspecting containers, troubleshooting incidents, and deploying via approved processes. |

Without contexts, operators easily end up repeating daemon addresses and auth flags on every command. A leftover environment variable from an earlier shell session can send commands to an unintended server.

A **Docker context** assigns a name to a Docker daemon connection profile. A context typically stores a name, description, endpoint, and optional TLS details. The Docker CLI reads that profile to know **which Docker Engine it controls**.

Example:

~~~mermaid
flowchart LR
    U["User / CI<br/>Docker CLI"] --> C{"Select context"}
    C -->|"local"| L["Local Docker Engine<br/>Unix socket / named pipe"]
    C -->|"staging"| S["Staging Docker Engine<br/>SSH"]
    C -->|"production"| P["Production Docker Engine<br/>SSH or TLS"]
    L --> LC["Local containers, images,<br/>networks, volumes"]
    S --> SC["Staging resources"]
    P --> PC["Production resources"]
~~~

The Docker CLI is the **client**. Docker Engine (the daemon, typically `dockerd`) is the **server** managing containers, images, networks, and volumes on the machine where that daemon runs. **Switching contexts does not move containers, images, or volumes between daemons**; it changes which destination receives CLI requests.

> Running `docker ps` does not inherently mean "list containers on my laptop." It lists containers on the daemon selected by the CLI at execution time.

## 2. What Does a Context Store—and Not Store?

A context contains these primary fields:

| Component | Meaning |
| --- | --- |
| **Name** | A recognizable name, such as `dev-local`, `team-staging`, `team-prod`. |
| **Description** | Notes on owner, scope, or purpose to make selecting the right one easier. |
| **Endpoint** | Where the CLI connects: `unix://...`, `npipe://...`, `ssh://...`, or `tcp://...`. |
| **TLS configuration/material** | CA, client certificate, and key settings when the endpoint uses TLS. |

A context is a **Docker CLI-side configuration**, not a container, a new Docker daemon, or a copy of production. Docker CLI configuration typically resides under `~/.docker/` on Linux/macOS and the corresponding user profile folder on Windows; contexts are stored under `~/.docker/contexts/`, while the default selection is stored in client config.

Concepts not to conflate:

- **Docker context:** which daemon the CLI connects to.
- **Docker network:** how containers communicate within a daemon or designed network topology.
- **Docker Compose project:** a group of resources deployed by Compose **on the selected daemon**.
- **Docker registry:** where images are stored and distributed; sharing a registry does not mean two daemons have the same containers.
- **Buildx builder:** a separate builder configuration that may use a different backend/endpoint depending on the selected driver and builder; check separately when building images.

Contexts are typically used to target **one Docker endpoint** per command. They do not deploy simultaneously to multiple hosts and are not a centralized user-access-control system.

## 3. Viewing Contexts and Verifying Which Daemon You Are Connected To

First confirm the Docker CLI is installed:

~~~bash
docker --version
docker context ls
~~~

Illustrative output:

~~~text
NAME              DESCRIPTION            DOCKER ENDPOINT
default           Local Docker           unix:///var/run/docker.sock
team-staging *    Staging via SSH        ssh://deploy@staging.example.internal
team-prod         Production via SSH     ssh://deploy@prod.example.internal
~~~

The `*` marks the context currently selected in CLI config. The lines above are **illustrative, not defaults present out of the box** on every machine. Different Docker Desktop setups and OSes may show different names/endpoints; on Windows, for instance, you may see `npipe://...`.

Useful commands:

~~~bash
# Currently selected context name
docker context show

# Context list; * shows current selection
docker context ls

# View endpoint, TLS details, and metadata path
docker context inspect team-staging

# Verify by querying the daemon (read-only)
docker --context team-staging version
docker --context team-staging info --format 'Engine={{.Name}} Version={{.ServerVersion}}'
docker --context team-staging ps
~~~

`docker context inspect` checks only **saved connection configuration**. Only `docker --context team-staging info` actually contacts the daemon and returns server details. If the daemon is stopped or auth fails, the context still appears in the list even though `info` fails.

Important habit: **verify both context name and daemon identity** before running impactful commands such as `run`, `compose up`, `stop`, `rm`, `volume rm`, or `system prune`.

## 4. Creating a Remote Context Over SSH

SSH is often a convenient option for remotely managing a Linux Docker Engine because it uses existing SSH login and host-verification mechanisms.

Suppose an organization runs a Docker daemon on `staging.example.internal` with SSH user `deploy`. Prerequisites:

1. Docker Engine is running on the staging machine.
2. The client machine has the Docker CLI, SSH client, and network reachability to the staging machine's SSH port.
3. User `deploy` authenticates over SSH and **is authorized to access the Docker daemon on the server**. For instance, socket permissions or an appropriate rootless Docker setup.
4. The SSH host key is verified, and login keys are managed securely.

Create the context (run on the operator's machine):

~~~bash
docker context create team-staging \
  --description "Staging Docker Engine via SSH" \
  --docker "host=ssh://deploy@staging.example.internal"

docker context inspect team-staging
docker --context team-staging info
docker --context team-staging ps
~~~

`staging.example.internal` is merely an **example**. Substitute an actual host you are authorized to administer. `context create` only writes client configuration; `info` and `ps` then verify live connectivity.

Request path:

~~~text
docker --context team-staging ps
    -> Docker CLI reads endpoint ssh://deploy@staging.example.internal
    -> SSH authenticates to staging host
    -> Docker API is forwarded to an accessible Docker socket on staging
    -> Staging Docker daemon lists staging containers
~~~

If an alias exists in your SSH config, you can use it:

~~~sshconfig
# ~/.ssh/config on the client machine (illustrative)
Host staging-docker
    HostName staging.example.internal
    User deploy
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
~~~

Then:

~~~bash
docker context create team-staging-alias \
  --docker "host=ssh://staging-docker"

docker --context team-staging-alias info
~~~

If you only need one context, choose either the full SSH endpoint **or** the alias and name it clearly; there is no need to create both. The SSH key authenticates the SSH layer. Access to the Docker daemon on staging must still be evaluated separately; **granting control over a Docker daemon typically grants broad administrative authority on that host**.

### When the Server Uses a Non-Default SSH Port

Configuring the port in the client's `~/.ssh/config` is easy to maintain:

~~~sshconfig
Host staging-docker
    HostName staging.example.internal
    User deploy
    Port 2222
    IdentityFile ~/.ssh/id_ed25519
~~~

The context endpoint then stays `ssh://staging-docker`. Ensure both SSH and Docker on the remote host actually support this setup.

## 5. Contexts Using Docker Engine Over TCP with TLS

When infrastructure requires TCP rather than SSH, the Docker daemon can be configured for TLS with certificate verification. Port `2376` is conventionally used for Docker API over TLS. This requires coordinated configuration on both the **daemon** (listen address, server cert, CA, firewall) and **client** (CA, cert, key).

Example creating a context once infrastructure has issued all certificates:

~~~bash
docker context create team-staging-tls \
  --description "Staging Docker API over TLS" \
  --docker "host=tcp://staging.example.internal:2376,ca=/path/to/ca.pem,cert=/path/to/cert.pem,key=/path/to/key.pem"

docker --context team-staging-tls info
~~~

`/path/to/...` are **placeholders**, not literal paths to run verbatim. They refer to file paths on the **client machine** at context creation time; those files may contain sensitive auth material. Verify the server certificate, protect private keys, and restrict which hosts/clients may connect.

**Never expose an unauthenticated plain-TCP Docker API on the network** (often associated with port `2375`). Anyone able to reach the Docker API can control containers and perform high-impact operations on the host. In smaller environments, SSH often eliminates managing separate TLS PKI for the Docker API.

| Option | Auth and encryption | When appropriate |
| --- | --- | --- |
| `unix:///var/run/docker.sock` | Linux host Unix socket permissions | CLI and daemon on the same host or same Linux environment. |
| `npipe://...` | Windows named pipe permissions | Docker Engine/Desktop on Windows, depending on execution mode. |
| `ssh://user@host` | SSH host key + SSH auth mechanisms | Remote Linux Docker Engine administration tied to SSH access. |
| `tcp://host:2376` + TLS | CA/server certificate check and client auth per config | Environments requiring a secured TCP Docker API. |

Docker contexts **do not enable an SSH server, configure TLS, or open daemon ports by themselves**; server-side connectivity must be prepared first.

## 6. Selecting a Context: One Command, Shell Session, or Persistent Default?

There are three common ways to switch the target daemon:

### 6.1. One Command Only — Preferred for Production

~~~bash
docker --context team-prod ps
docker --context team-staging image ls
docker --context default info
~~~

`--context` is a **global option** of the Docker CLI, placed before the subcommand: `docker --context team-prod ps`. It applies only to that invocation and **does not alter the default selection for future commands**.

### 6.2. Selecting for a Shell Session via Environment Variable

Bash/Zsh:

~~~bash
export DOCKER_CONTEXT=team-staging
docker context show
docker info

# Clear the environment variable override
unset DOCKER_CONTEXT
~~~

PowerShell:

~~~powershell
$env:DOCKER_CONTEXT = 'team-staging'
docker context show
docker info

# Remove the variable in the current PowerShell session
Remove-Item Env:DOCKER_CONTEXT -ErrorAction SilentlyContinue
~~~

`DOCKER_CONTEXT` overrides the default context selected with `docker context use`. It also takes priority over `DOCKER_HOST`.

### 6.3. Changing the Default Context Saved in CLI Config

~~~bash
docker context use team-staging
docker context show
docker ps

# Switch back to the appropriately named local context
docker context use default
~~~

`docker context use` **persists the choice in Docker CLI configuration**, so other terminals sharing that client config may be affected afterward. If you use Docker Desktop, your local context may be named something other than `default`; check `docker context ls` for the exact name. If `DOCKER_CONTEXT` remains set, `docker context use` will not change the **effective target** in that shell until the variable is cleared.

### 6.4. Precedence and the `DOCKER_HOST` Trap

| Selection method | Scope | How to inspect |
| --- | --- | --- |
| `docker --context NAME ...` | Single CLI invocation; explicit for that command. | `docker --context NAME info` |
| `DOCKER_CONTEXT=NAME` | Process/shell environment; overrides default context and `DOCKER_HOST`. | `docker context show`, `docker info` |
| `DOCKER_HOST=ssh://...` or `tcp://...` | Direct endpoint selection unless overridden by higher-precedence context settings. | `docker info` |
| `docker context use NAME` | Persistent default saved in Docker CLI config. | `docker context show` |
| Default config without overrides | Default Docker endpoint of the current environment. | `docker context ls`, `docker info` |

Avoid carelessly combining `-H/--host` with `--context` or conflicting environment variables; depending on CLI version, it may be rejected or select an unexpected endpoint. When unsure, inspect the shell environment:

~~~bash
# Bash/Zsh
printf 'DOCKER_CONTEXT=%s\nDOCKER_HOST=%s\n' "$DOCKER_CONTEXT" "$DOCKER_HOST"
docker context show
docker info --format 'Engine={{.Name}}'
~~~

In PowerShell:

~~~powershell
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
docker context show
docker info --format 'Engine={{.Name}}'
~~~

For any critical command, specify the target explicitly via `docker --context env-name ...`, while confirming the endpoint in `docker context inspect` and server identity via `docker info`.

## 7. Using Docker Compose Across Multiple Environments

Compose is a **Docker CLI subcommand** (`docker compose`). It inherits daemon selection, including the global `--context` flag and Docker environment variables.

Suppose you have `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
    restart: unless-stopped
~~~

Inspect both environments using read-only commands:

~~~bash
docker --context team-staging compose -f compose.yaml ps
docker --context team-prod compose -f compose.yaml ps
~~~

Run a test deployment on staging after validating configuration:

~~~bash
docker compose -f compose.yaml config
docker --context team-staging compose -f compose.yaml -p demo-staging up -d
docker --context team-staging compose -f compose.yaml -p demo-staging ps
~~~

The project name `demo-staging` organizes Compose resources clearly on the **selected daemon**. It does not replace contexts and does not isolate networks from production on its own. Run `up -d` only against a test daemon you own; that command creates or updates resources on the target daemon.

### Three Points to Understand When Running Compose Remotely

1. **The Compose file is read from the machine running the CLI**, whereas containers, networks, and volumes are created on the target daemon. When the context is staging, the staging Docker Engine runs the workload.
2. **Bind mounts point to paths on the daemon host**. For example, `/srv/app-data:/data` against a staging daemon refers to `/srv/app-data` on **staging**, not a same-named directory on your laptop; Docker Desktop's file sharing applies specifically to local Desktop environments.
3. **Published ports reside on the daemon host**. In `8080:80`, port 8080 is published on the staging host according to bind address and firewall rules. Whether your laptop browser can open `localhost:8080` depends on where the daemon runs and whether tunnels exist; a Docker context **does not automatically perform application port forwarding**.

When building images with Compose on a remote daemon, verify which builder is selected and where the built image lands. Context chooses the Docker endpoint, while Buildx maintains its own builder config; `docker buildx ls` checks the active builder before build/push workflows.

## 8. Safe Operating Workflow for Staging and Production

When a single workstation can connect to multiple environments, a critical habit is **verifying the target before any impactful operation**.

Suppose production is named `team-prod` and staging is `team-staging`:

~~~bash
# 1. List contexts on the client
docker context ls

# 2. Check configured endpoint for each context
docker context inspect team-staging
docker context inspect team-prod

# 3. Verify daemons with read-only commands
docker --context team-staging info --format 'Name={{.Name}} Version={{.ServerVersion}}'
docker --context team-prod info --format 'Name={{.Name}} Version={{.ServerVersion}}'

# 4. Inspect containers on the targeted environment
docker --context team-staging ps
docker --context team-prod ps
~~~

Once verified and changes are approved, invoke the command with an explicit context:

~~~bash
# Illustrative example, only for an authorized staging environment
docker --context team-staging compose -f compose.yaml -p demo-staging up -d
~~~

In CI/CD, avoid relying on a job runner's default context. Configure endpoints and credentials per environment, name them clearly, verify the target daemon, and invoke Docker/Compose with an explicit context. Provide credentials through the CI platform's secret manager rather than embedding private keys in repositories.

Especially for production, enforce appropriate user permissions, SSH host key/TLS verification, auditing, and change-approval workflows. Docker context is a **command-routing tool**; it does not enforce whether a user is "authorized to deploy to production."

## 9. Updating, Backing Up, Migrating, and Deleting Contexts

### 9.1. Updating Descriptions or Endpoints

~~~bash
docker context update team-staging \
  --description "Staging Docker Engine - backend team"

docker context update team-staging \
  --docker "host=ssh://deploy@new-staging.example.internal"

docker context inspect team-staging
~~~

`docker context update` **modifies client configuration**; it does not migrate a Docker Engine or data from an old host to a new one. If an endpoint changes, the same context name can point to an entirely different daemon, so re-verify with `docker --context team-staging info` afterward.

### 9.2. Exporting and Importing

~~~bash
# On the source machine
docker context export team-staging team-staging.dockercontext

# On the target machine, after transferring over a secure channel
docker context import team-staging team-staging.dockercontext

# Verify configuration and connectivity
docker context inspect team-staging
docker --context team-staging info
~~~

Export creates a **context configuration bundle**, not a backup of Engine images, containers, or volumes. Depending on context configuration, an exported bundle may contain **sensitive TLS material**; control read permissions, storage, and transport of the file. An SSH context still requires the target machine's user to have matching SSH config/keys and remote access; importing does not grant access to an unauthorized machine.

If a context with the same name already exists on the destination machine, choose a new name or resolve the collision deliberately. Never overwrite production connection profiles automatically.

### 9.3. Removing Unused Contexts

~~~bash
# Switch to local or another valid context
docker context use default

# Remove an unneeded context profile
docker context rm team-staging-alias

docker context ls
~~~

Run this only when `team-staging-alias` exists and **is not the currently active context**. Replace `default` with your machine's exact local context name if different. `docker context rm` removes only **client-side context configuration**; it **does not delete containers, networks, volumes, or the daemon** on the remote host.

## 10. Common Diagnostic Scenarios

| Symptom | Causes to check | Verification or resolution |
| --- | --- | --- |
| `docker: context "X" does not exist` | Typo, context never created/imported, or different `DOCKER_CONFIG`. | `docker context ls`, check name and CLI config location. |
| `Cannot connect to the Docker daemon` | Daemon stopped, wrong endpoint, firewall/port, socket permissions, or TLS/SSH error. | `docker context inspect`, `docker --context X info`, check server-side daemon. |
| SSH reports `Permission denied (publickey)` | Wrong user, SSH key, agent, or server policy. | Test `ssh user@host`, check `~/.ssh/config`, key permissions, and host key. |
| SSH succeeds, yet Docker reports `permission denied` on socket | SSH user lacks Docker socket rights or unexpected rootless setup. | Check socket permissions and how the daemon runs on host; grant rights per org policy. |
| TLS reports `x509` or certificate errors | Wrong CA, hostname mismatch, expired cert, or clock skew. | Check server certificate, CA, and cert/key files attached to the context. |
| `docker context use staging` still targets production | `DOCKER_CONTEXT` or endpoint override active; multiple shells share config. | Print Docker env vars, run `docker context show`, then query `docker info`. |
| `docker ps` differs from SSHing directly to host | Docker CLI targets a different context/daemon, or SSH user hits a separate rootless daemon. | Compare endpoint, engine name, socket, and user permissions. |
| Compose runs, but app missing at `localhost:8080` | Port published on remote daemon host, or firewall/app not listening. | Check `docker --context X compose ps`, staging IP, port binding, and network path. |
| Compose bind mount lacks expected data | Mount path resolved on daemon host, not CLI workstation. | Check path on remote host and Compose mount declaration. |
| `docker buildx build` uses unexpected builder | Builder selected independently or set in environment. | `docker buildx ls` and `docker buildx inspect`; verify builder before building. |

Diagnostic sequence:

1. Check **configuration**: `docker context ls` and `docker context inspect NAME`.
2. Check **overrides**: `DOCKER_CONTEXT`, `DOCKER_HOST`, global flags, `DOCKER_CONFIG`.
3. Check the **actual daemon**: `docker --context NAME version` and `docker --context NAME info`.
4. Check **connectivity and permissions**: SSH/TLS/socket, firewall, remote host.
5. Only then check the **application**: images, Compose project, container logs, volumes, and ports on the target daemon.

Separating these layers prevents editing Compose files or Dockerfiles when the actual fault is the CLI connecting to the wrong Docker Engine.

## 11. Practice Without a Remote Server: Cloning a Context

You can practice listing and selecting contexts on a single working Docker Engine without a real staging server. This exercise **creates no new containers** and moves no data between daemons.

On Bash/Zsh:

~~~bash
# Check active context and ensure daemon responds
docker context show
docker info --format 'Name={{.Name}}'

# Create a new context copying the active context's endpoint
docker context create --from "$(docker context show)" practice-local \
  --description "Context copy for practice"

# Inspect the newly created context
docker context ls
docker context inspect practice-local

# Query the same daemon via explicit context without changing default
docker --context practice-local info --format 'Name={{.Name}}'
docker --context practice-local ps

# Clean up the practice profile when done
docker context rm practice-local
~~~

Prerequisites: the Docker CLI is connected to a valid daemon; `practice-local` does not already exist; you are running Bash/Zsh or adjust command substitution syntax for your shell. In PowerShell, the creation step can be written as:

~~~powershell
$originalContext = docker context show
docker context create --from $originalContext practice-local --description "Context copy for practice"
docker --context practice-local info
docker context rm practice-local
~~~

If `DOCKER_HOST`/`DOCKER_CONTEXT` overrides are set in the environment, check them beforehand to make sure the intended context is copied. Because this exercise uses `--context` for queries and avoids `docker context use practice-local`, your default selection stays intact.

### Self-Check Questions

**1.** Two contexts named `staging-a` and `staging-b` point to the same Docker Engine. When switching contexts, are images duplicated?

*Answer:* No. Both contexts are client profiles pointing to the same daemon; no resources are copied.

**2.** An operator runs `docker context use team-staging`, but previously ran `export DOCKER_CONTEXT=team-prod`. Which daemon will `docker ps` query?

*Answer:* `DOCKER_CONTEXT=team-prod`, unless overridden at the command level. `docker context use` only updates the saved default in CLI config.

**3.** A Compose file defines bind mount `/srv/files:/data` and runs via an SSH context to staging. Which machine owns `/srv/files`?

*Answer:* The bind path resolves on the **staging Docker daemon host**; it does not point to the path on the laptop running the command.

**4.** Why shouldn't you rely solely on the `*` marker in `docker context ls` to verify connectivity?

*Answer:* Contexts store metadata without proving the daemon is reachable. Environment overrides can also change the target. Run `docker --context NAME info` to verify the daemon responds.

**5.** Does removing a context with `docker context rm` delete production containers?

*Answer:* No. It deletes only the client-side connection profile on the machine running the command.

## 12. Takeaways When Operating Multiple Environments

Effective use of Docker contexts combines three habits:

1. **Name by purpose**: local, staging, production, plus owner/infrastructure hints if helpful.
2. **Select targets explicitly**: prefer `docker --context NAME ...` for critical commands, and check `docker info` before making changes.
3. **Protect the connection path**: SSH/TLS, Docker daemon access rights, key files, deployment policies, and safe error handling.

Core insight: Docker contexts manage **how the Docker CLI connects to a Docker Engine**. Once you clearly know each command's target, you can apply the same Docker commands, Dockerfiles, Compose files, and inspection tools across environments while keeping blast radius firmly under control.

## Official References

- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): concepts, structure, creating, selecting, exporting, and importing contexts.
- [Docker CLI — docker context](https://docs.docker.com/reference/cli/docker/context/): syntax and context management commands.
- [Docker CLI — docker context use](https://docs.docker.com/reference/cli/docker/context/use/): scope of default context, `--context`, and `DOCKER_CONTEXT`.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): remote connections via SSH/TLS and securing the Docker API.
- [Docker Compose — Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): how Compose honors Docker CLI environment variables.
