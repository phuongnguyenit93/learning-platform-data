# Checking Docker Access Permissions and Execution Identity

When working with Docker Compose, being able to run the `docker` command is not enough to conclude the environment is ready. The Docker CLI might exist yet fail to connect to the Docker daemon; a host user might have permission to call the Docker API while a process inside the container lacks permission to write to a mounted directory. Before spinning up a multi-service stack, you need to determine **under which identity the command runs**, **which daemon the CLI connects to**, and **under which UID/GID or account the container executes**.

This lesson belongs to the **Installation and Environment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its goal is to validate the Docker Compose execution environment, distinguish connection errors from permission errors, and teach you how to verify access permissions before running a stack with services, networks, volumes, and persistent data.

## 1. Three Layers to Distinguish

```text
Host user (terminal/CI)
       │ runs docker / docker compose
       ▼
Docker CLI + Compose plugin
       │ selects context, endpoint, credentials
       ▼
Docker daemon (local or remote)
       │ creates networks, volumes, and containers
       ▼
Container process (USER, UID, GID)
       │ reads/writes data in container filesystem or bind mount
       ▼
Files and directories the process is permitted to access
```

| Layer | Question to answer | How to check | Common confusion |
| --- | --- | --- | --- |
| **Host user** | Who is running the command from the terminal, IDE, or CI? | `id`, `whoami`, `whoami /user` | The login account may differ from the CI job account or a `sudo` session. |
| **Docker CLI/daemon** | Which endpoint is the CLI calling, and does the daemon connect and accept it? | `docker context show`, `docker version`, `docker info`, `docker ps` | Having the Compose plugin does not prove permission to access the daemon. |
| **Container process** | Which user runs the service inside the container, and does it have access to data? | `docker compose run ... id`, `docker compose exec ... id` | UID 0 inside a container does not always equal root on the host; it depends on rootless/user namespaces and mount configuration. |

Docker Compose V2 is a Docker CLI plugin. `docker compose ...` commands are invoked from the host and delegate creating services, networks, and volumes to the selected Docker daemon. **Control over the Docker daemon is highly sensitive**: in common rootful Docker Engine setups on Linux, access to the Docker socket typically grants privileges equivalent to host root.

## 2. Quick Checks Before Running a Stack

On Linux/macOS (Bash, Zsh, or similar shell):

```bash
# Identity of the active terminal session
whoami
id

# Are Docker CLI and Compose V2 plugin present?
docker --version
docker compose version

# Which context is selected, and what endpoints are configured?
docker context show
docker context ls

# Can the client handshake with the Docker daemon?
docker version
docker info

# Request a read-only operation via the Docker API
docker ps
```

On Windows PowerShell:

```powershell
# Current Windows user and groups
whoami
whoami /user
whoami /groups

# Docker CLI, plugin, and daemon
docker --version
docker compose version
docker context show
docker context ls
docker version
docker info
docker ps
```

**How to read the output:**

1. `docker --version` succeeding only confirms the CLI is installed and in `PATH`.
2. `docker compose version` succeeding only confirms the Compose V2 plugin is ready. If you see `docker: 'compose' is not a docker command`, check plugin installation and Docker version—it is not yet a daemon permission error.
3. `docker context show` reports the selected context name; `docker context ls` lists declared contexts and endpoints. A context may point to Docker Desktop, a Linux Docker Engine socket, a rootless daemon, or a remote host.
4. `docker version` succeeds when both **Client** and **Server** details appear. If only Client appears with a Server connection error, check the endpoint, daemon status, and access permissions.
5. `docker info` and `docker ps` succeeding proves the current account can send these requests to the selected daemon. They do not guarantee write access to every bind mount, pull access to private registries, or ability to launch every project service.

You do not need to create a container at this stage. `docker ps` returning an empty list is still a valid result if no error is reported.

### Context and environment variables can skew results

The Docker CLI can obtain its endpoint from the selected context or from environment variables like `DOCKER_HOST` and `DOCKER_CONTEXT`. When `DOCKER_CONTEXT` is set, it takes precedence over `DOCKER_HOST`; the `--context` flag on a command can also specify the target explicitly. Consequently, two terminals on the same machine may talk to two different daemons.

On Linux/macOS:

```bash
printf 'DOCKER_HOST=%s\n' "${DOCKER_HOST:-<unset>}"
printf 'DOCKER_CONTEXT=%s\n' "${DOCKER_CONTEXT:-<unset>}"
docker context show
docker context ls
```

On PowerShell:

```powershell
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
docker context show
docker context ls
```

If the result points to an unexpected daemon, check variables inherited from the terminal, IDE, CI runner, or Docker Desktop configuration. Only switch contexts via `docker context use <context-name>` after verifying the target; changing contexts can cause `up`, `down`, or `volume rm` to affect a different daemon. When sharing diagnostic output, mask internal hostnames, remote addresses, certificate paths, and sensitive data.

## 3. Docker Engine Permissions on Linux

### 3.1. Rootful Docker Engine with Unix socket

A common Linux setup uses a rootful daemon and the socket `/var/run/docker.sock`. The CLI needs access to this socket, either directly or through an administrator-configured permission mechanism.

```bash
id -un
id -nG
ls -l /var/run/docker.sock

# Applies only on systems using systemd and a service named docker
systemctl status docker --no-pager
```

Common socket output example:

```text
srw-rw---- 1 root docker ... /var/run/docker.sock
```

In this example, the owner `root` and members of the `docker` group have read/write access to the socket based on permission bits. `id -nG` displays groups **currently active in this session**, which is more reliable than only checking groups declared in system databases. ACLs or different socket configurations may also apply, so do not draw conclusions from group names alone.

If the daemon is running but `docker ps` reports `permission denied while trying to connect to the Docker daemon socket`, verify the permissions of the active session itself. When permitted by organizational policy, an administrator can grant access via the `docker` group; afterward, the user must open a new login session or refresh groups and re-test with `id -nG` and `docker ps`. Example of an **administrator-approved** action:

```bash
sudo usermod -aG docker <username>
# Log out and log back in, then verify:
id -nG
docker ps
```

Never use `chmod 666 /var/run/docker.sock` as a quick fix: that can open daemon control to every local user account. Nor should you automatically add everyone to the `docker` group: with a rootful daemon, that confers privileges equivalent to machine administration. If policy forbids granting that access, use a rootless environment or an endpoint properly configured by an administrator.

### 3.2. Rootless Docker

With rootless Docker Engine, the daemon runs under an unprivileged user account, typically using a socket like `/run/user/<uid>/docker.sock` and possibly a `rootless` context. This alters socket location, UID mapping, and host privilege scope; do not assume `/var/run/docker.sock` must exist.

```bash
id -u
docker context ls
docker info --format '{{json .SecurityOptions}}'

# When the system runs rootless Docker as a systemd user service:
systemctl --user status docker --no-pager
```

Inspect `SecurityOptions` to look for `rootless` when reported by the daemon. If the context or `DOCKER_HOST` points to the wrong socket, the error may resemble a stopped daemon. Running `sudo docker ...` typically changes the CLI's identity, environment variables, and context; it is not the default fix in a rootless environment.

## 4. Windows, macOS, and CI Environments

**Docker Desktop on Windows/macOS:** Ensure Docker Desktop is started and the engine is running before trying `docker version`/`docker ps`. The host CLI typically connects via a context managed by Docker Desktop; the actual Docker daemon may run inside a VM or WSL2 environment. Consequently, UIDs/GIDs and filesystems inside a Linux container do not map 1:1 to Windows/macOS host accounts.

On Windows, you can run `whoami /groups` to view current login groups; depending on Docker Desktop configuration and policy, the local `docker-users` group relates to certain privileged operations. After group membership changes, you must sign out and sign back in for the login token to refresh. Do not treat membership in this group as proof that the Docker daemon is running; still verify with `docker version` and `docker ps`.

**WSL2:** Clarify whether the terminal invokes Docker Desktop's WSL integration or a separate Docker Engine installed inside the distro. `docker context ls`, `docker info`, and Docker environment variables help identify the target; do not assume you should fix a Linux socket when the CLI actually connects to Docker Desktop.

**CI/CD:** Jobs often run under a service account, container runner, or VM different from a developer's account. Include non-secret environment checks in job diagnostics: `whoami`/`id`, `docker compose version`, `docker context show`, `docker version`, `docker ps`. If CI uses Docker-in-Docker, a remote daemon, or a bind-mounted Docker socket, verify the endpoint, TLS configuration, and effective job permissions. Never infer CI permissions from success on a personal laptop.

## 5. Practice with Docker Compose: Who Actually Runs Inside the Container?

Create a dedicated practice directory and place the following `compose.identity.yml` file inside it:

```yaml
services:
  identity-check:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        echo 'Identity inside container:'
        id
        echo 'Working directory:'
        pwd
```

Run from the directory containing the file:

```bash
# Parse Compose configuration; does not require daemon connection to create containers
docker compose -f compose.identity.yml config --quiet

# Run a short-lived container via the selected daemon
docker compose -p identity-lab -f compose.identity.yml run --rm identity-check

# Clean up the network/project resources for this practice exercise
docker compose -p identity-lab -f compose.identity.yml down
```

On PowerShell, these three `docker compose` commands keep the exact same syntax. If the image is not cached locally, Docker may need registry access to pull `alpine:3.20`. Thus, DNS, proxy, or registry authentication errors during pull are **distinct** from Docker socket permission errors.

In the default Alpine image, `id` typically outputs something like `uid=0(root) gid=0(root)`. This is the default identity **inside the container**. Running `whoami` or `id` on the host beforehand still returns the host account; the two results are independent.

### Changing the service identity and testing a bind mount (Linux)

A common Compose issue is a service creating root-owned files in the project directory through a bind mount. To verify this, pre-create a `data` directory on your Linux machine using your development account:

```bash
mkdir -p data
printf 'HOST_UID=%s\nHOST_GID=%s\n' "$(id -u)" "$(id -g)"
```

Then replace the service in `compose.identity.yml` with:

```yaml
services:
  identity-check:
    image: alpine:3.20
    user: "${HOST_UID}:${HOST_GID}"
    working_dir: /work
    volumes:
      - ./data:/work
    command:
      - sh
      - -c
      - |
        id
        touch identity-check.txt
        ls -ln identity-check.txt
```

Pass the Linux session's UID/GID to Compose before running (these two variables apply only to that command line):

```bash
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -f compose.identity.yml config --quiet
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -p identity-lab -f compose.identity.yml run --rm identity-check
ls -ln data/identity-check.txt
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -p identity-lab -f compose.identity.yml down
```

Expected: `id` inside the container reports the passed UID/GID, `touch` succeeds, and the file under `data/` has matching ownership in standard rootful Linux Docker Engine setups. If `touch` fails with `Permission denied`, check the owner, mode, and ACLs of `data/`, mount options, SELinux/AppArmor, and whether Docker uses rootless mode or user namespace remapping. In those setups, host UID mapping may differ from what is observed inside the container. On Docker Desktop for Windows/macOS, VM file-sharing mechanisms may also produce different ownership results than native Linux.

Delete the test file using an OS-appropriate command if you do not need to keep it. For example on Linux, from the practice directory: `rm -f data/identity-check.txt`.

**Why use `user:`?** Compose's `user` attribute sets the identity of the main process in a service. This is useful for services writing logs, caches, artifacts, or data to bind mounts. However, UID/GID values should fit the deployment target; do not blindly apply a laptop's UID to all production environments or daemon-managed volumes.

### If a container is already running

For an existing service in a project, you can check:

```bash
docker compose ps
docker compose exec <service-name> id
```

`exec` requires the service's container to be running; if the service is stopped or not yet created, use `docker compose run --rm <service-name> id` to launch a temporary container with the service's configuration. The `run` command may create networks, pull images, attach volumes, or start dependencies per the Compose file, so understand the project configuration before running it against live systems.

## 6. Isolating Errors by Symptom

| Symptom | Likely cause | Checks and next steps |
| --- | --- | --- |
| `docker: command not found` or CLI not recognized | Docker CLI not installed, incorrect `PATH` | Verify Docker CLI installation and open a new terminal if `PATH` was just updated. |
| `docker: 'compose' is not a docker command` | Missing Compose V2 plugin or improper installation | Verify `docker compose version`; install the appropriate plugin for your environment. |
| `Cannot connect to the Docker daemon` | Daemon stopped, wrong context/endpoint, or unreachable | Check `docker context show`, `DOCKER_HOST`/`DOCKER_CONTEXT`, Docker Desktop/Engine status, and network connectivity for remote hosts. |
| `permission denied ... docker.sock` | Account lacks permission on the active socket | Check `id -nG`, `ls -l` on the exact socket, ACLs, and permission policies; ask an administrator to grant proper access. |
| `docker ps` succeeds but `docker compose up` fails | Image pull, registry, port, bind mount, network, volume, or Compose config issue | Run `docker compose config --quiet`, read the exact error line, and verify the requested resources. |
| `Permission denied` when service writes to `/work` | Container permissions or bind mount mapping mismatch | Check `docker compose exec <service> id`, host directory owner/permissions, and `user:` on the service. |
| Works locally but fails in CI | Runner uses a different identity, context, or daemon | Safely print identity and Docker info in CI logs; compare with local environment. |
| Command affects the wrong machine | Context/environment variables point to another daemon | Stop write operations, verify context and endpoint before retrying. |

A helpful troubleshooting order is: **CLI/Compose exists → which daemon is selected → can client connect → does host user have API permissions → does service have permissions on internal resources**. This avoids trying to fix a mount permission issue by escalating Docker daemon privileges, or fixing a registry error by modifying socket permissions.

## 7. Pre-Operation Readiness Checklist

- [ ] Identified the exact account/runner executing Docker Compose commands.
- [ ] `docker --version` and `docker compose version` work.
- [ ] `docker context show`, `DOCKER_HOST`, and `DOCKER_CONTEXT` point to the intended daemon.
- [ ] `docker version` shows Server; `docker info` and `docker ps` report no permission or connection errors.
- [ ] Know whether the daemon is rootful, rootless, remote, or in Docker Desktop to assess permissions and data paths.
- [ ] Compose file validates with `docker compose config --quiet` and required interpolation variables are verified.
- [ ] For services writing data, verified the container's UID/GID or user and directory/volume permissions.
- [ ] Socket permissions have not been widened recklessly; secrets and sensitive endpoints are excluded from diagnostic logs.

**Knowledge self-check:** If `docker compose version` succeeds but `docker ps` reports a socket error, which layer is failing? If `docker ps` works but the application cannot write files to `./data`, which layer should you inspect next? The answers are **daemon connection/access permissions** and **container process identity along with mount permissions**, respectively.

Once all the checks above pass, you have a reliable foundation to move on to declaring and running multi-service Docker Compose stacks, configuring networks, volumes, healthchecks, and service dependencies without confusing environment issues for application configuration bugs.
