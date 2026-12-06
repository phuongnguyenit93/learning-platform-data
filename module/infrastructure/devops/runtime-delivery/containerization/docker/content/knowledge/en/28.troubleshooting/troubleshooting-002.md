# CLI Cannot Connect to Daemon or Gets Socket Permission Denied

You just installed Docker, opened a terminal, and ran:

~~~bash
docker ps
~~~

Instead of a container list, Docker CLI returns an error like:

~~~text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock.
Is the docker daemon running?
~~~

Or:

~~~text
permission denied while trying to connect to the Docker daemon socket
at unix:///var/run/docker.sock
~~~

These two errors **do not have the same fix**. The first case may mean the daemon is not running, the Docker CLI is pointing to the wrong endpoint, or the transport is unreachable. The second case usually relates to **Unix socket permissions**, though you still need to check the path, user/group, ACLs, SELinux/AppArmor, and active session.

In Docker's architecture, **`docker` is a client** sending requests to **`dockerd` (the Docker Engine daemon)**. Client and daemon do not have to live on the same machine: the endpoint can be a Unix socket, Windows named pipe, SSH, or TCP/TLS. Therefore, a failing Docker command **does not by itself prove the daemon is dead**.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. An evidence-based approach—tracing from client config down to the host OS—helps you operate Docker Engine, Docker Compose/Buildx, and CI/CD without accidentally granting root-equivalent privileges or exposing the Docker API to the network just to make one command succeed.

## 1. Objectives and Safety Principles

After this lesson, you will be able to:

1. Distinguish **missing CLI**, **CLI pointing to the wrong daemon**, **daemon not running**, **unreachable transport**, **socket permission denied**, and **daemon-side errors**.
2. Use `docker context show/ls/inspect`, `docker version`, `docker info`, and `docker ps` to isolate the fault.
3. Understand the roles of `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, TLS variables, and `--context`/`-H`.
4. Read Unix socket permissions, owner/group, session groups, and ACL/LSM controls that can interfere.
5. Inspect `docker.service` and `docker.socket` on systemd systems without reflexively restarting services.
6. Distinguish **rootful Docker Engine** from **rootless Docker**, especially socket paths and user systemd services.
7. Diagnose Docker Desktop, WSL integration, Windows named pipes, and remote SSH/TLS endpoints.
8. Respect the privilege level of the Docker socket and recognize why `chmod 666`, `--privileged`, or exposing TCP `2375` are unsafe fixes.
9. Build a troubleshooting workflow with **before/after evidence**, minimal blast radius, and clear escalation criteria.

**Lab constraint:** most commands below are **read-only**. Commands that alter group membership, start/restart the daemon, edit configs, or escalate privileges are separated and used only with administrator approval. **Never experiment with Docker socket permissions on a production/shared host.**

## 2. Understanding the Path of a Docker Command

~~~mermaid
flowchart LR
    TERM["Terminal / CI / IDE"] --> CLI["Docker CLI<br/>docker ps"]
    CLI --> CONFIG["Context + env + flags<br/>select endpoint"]
    CONFIG --> TRANSPORT{"Transport"}
    TRANSPORT --> UNIX["Unix socket<br/>/var/run/docker.sock"]
    TRANSPORT --> PIPE["Windows named pipe"]
    TRANSPORT --> SSH["SSH transport"]
    TRANSPORT --> TLS["TCP/TLS transport"]
    UNIX --> DOCKERD["Docker daemon · dockerd"]
    PIPE --> DOCKERD
    SSH --> REMOTE["Remote host socket"] --> DOCKERD
    TLS --> DOCKERD
    DOCKERD --> CONTAINERD["containerd / runtime"]
    DOCKERD --> OBJECTS["Images, containers,<br/>networks, volumes"]
~~~

A request can fail at any step:

| Layer | Example error | Where to verify |
| --- | --- | --- |
| Shell/CLI | `docker: command not found` | PATH, binary, client installation |
| Client config | Nonexistent context; stale `DOCKER_HOST` | Context list, environment, flags |
| Transport | Missing Unix socket; SSH timeout; missing pipe | Actual endpoint, network/service |
| Authorization | `connect: permission denied` on socket | UID/GID, socket mode, ACL, LSM |
| Daemon lifecycle | `dockerd` stopped/failed | systemd/Docker Desktop diagnostics, logs |
| Daemon API | Server returns HTTP/protocol error | `docker version`, daemon logs, API compatibility |
| Workload | `docker ps` works but container exited | `docker ps -a`, container logs |

**Diagnostic rule:** find the **first layer that is not working**, then fix it at that exact layer. If the client cannot even reach the daemon, do not start by running `docker restart` on containers; the daemon is not yet ready to accept commands.

## 3. Recognize Clues from Error Messages Without Over-Inferring

| Message or symptom | Likely meaning | Next step |
| --- | --- | --- |
| `docker: command not found` | CLI not installed or wrong PATH | Check `command -v docker`, binary path |
| `Cannot connect ... unix:///var/run/docker.sock` | Local socket/daemon unreachable or wrong endpoint | `docker context`, socket, systemd |
| `dial unix ... no such file or directory` | Socket path does not exist in current namespace | Check daemon/rootless/WSL/context |
| `dial unix ... connect: permission denied` | OS denies the process opening the socket | Check owner/mode/group/ACL/LSM |
| `dial unix ... connection refused` | Path may exist but no listener is active | Daemon/socket activation status, logs |
| `Cannot connect ... tcp://... ` | Remote endpoint unreachable, wrong address/port | Route, firewall, daemon listener, TLS |
| `context deadline exceeded` / timeout | No response within deadline | Network, host state, proxy, hung daemon |
| `error during connect ... //./pipe/docker_engine ... file not found` | Windows pipe/engine not ready or wrong context | Docker Desktop/backend/Windows service |
| `open //./pipe/...: Access is denied` | Pipe permissions or Windows install mode | Docker Desktop identity/permissions |
| `ssh: connect ... timed out` | SSH channel cannot connect | SSH reachability/identity/port |
| `Permission denied (publickey)` | SSH auth failed | Key/agent, SSH config, and remote user |
| `x509: certificate ...` | TLS trust/name/expiry mismatch | CA, SAN, hostname, client/server cert |
| `docker compose: command not found` / unknown command | Compose plugin missing, distinct from daemon error | CLI/plugin installation |
| `docker buildx ...` missing | Buildx plugin absent/not loaded | Plugin install, CLI version |
| `docker version` shows Client but Server errors | CLI works; daemon/API unreachable | Focus on context/transport/daemon |

**Error messages are only clues.** An `EPERM`/`EACCES` can also come from ACLs or an LSM; a `connection refused` can involve a stale rootless socket. Inspect the endpoint and host state before finalizing the cause.

## 4. 60-Second Triage: Four Read-Only Commands

Start **in the exact terminal where the error occurred**, rather than opening a different terminal with different environment variables or identity:

~~~bash
# 1. Which context is currently selected?
docker context show

# 2. Which configured endpoints exist?
docker context ls

# 3. Can the client reach the Server API?
docker version

# 4. Does the daemon return system info?
docker info
~~~

**The order matters:**

- `docker context show` and `docker context ls` usually read client config **without requiring a running daemon**.
- `docker version` can print **Client** info and then error on the **Server** section.
- `docker info` calls the daemon; if it fails, focus on the endpoint and reachability.
- Do not run `docker run hello-world` in the first pass: that can pull an image and create a container, making it no longer read-only.

Next, record environment variables affecting the CLI:

~~~bash
# Bash/Linux/macOS/WSL
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
printf 'DOCKER_CONFIG=%s\n' "$DOCKER_CONFIG"
printf 'DOCKER_TLS_VERIFY=%s\n' "$DOCKER_TLS_VERIFY"
printf 'DOCKER_CERT_PATH=%s\n' "$DOCKER_CERT_PATH"
~~~

These variables can reveal internal hostnames or paths. **Never post raw output to public forums/issues without checking for sensitive data.** Do not use `env` to dump all CI environment secrets.

### 4.1. Capture Full Failure Context

When handing off an incident, record:

- Docker context name and **endpoint protocol** (`unix`, `npipe`, `ssh`, `tcp`) with sensitive details redacted.
- Docker CLI version, OS/shell/WSL distribution if applicable.
- Failing command and sanitized error message.
- Timestamp; executing user/session; local vs. remote daemon.
- Service/socket or Docker Desktop state, plus recent changes.
- `docker version`/`docker info` evidence before and after remediation.
- Any affected workloads and who approved service restarts or permission edits.

**Reproduce under the same user + shell + context.** If a VS Code integrated terminal fails while another terminal succeeds, that difference in environment/groups/WSL context can be the key clue.

## 5. Docker Contexts and Environment Variables That Select the Endpoint

The CLI does not automatically "hunt for any available Docker daemon." It connects to an endpoint determined by **flags, environment variables, and context configuration**.

Example contexts:

~~~text
NAME            DESCRIPTION           DOCKER ENDPOINT
default *                             unix:///var/run/docker.sock
desktop-linux                         unix:///home/.../.docker/desktop/docker.sock
staging                               ssh://deploy@staging.example.net
~~~

This is **illustrative output**, not mandatory default endpoints on every machine.

### 5.1. Precedence Rules to Know

- `docker --context CONTEXT_NAME ...` selects a context **for one command**, avoiding global session changes.
- `docker -H unix:///path/to/docker.sock ...` specifies an endpoint **for one command**.
- `DOCKER_CONTEXT` selects a context from the environment; per Docker CLI behavior, it **takes precedence over `DOCKER_HOST`** when both are set.
- `DOCKER_HOST` specifies an endpoint and can cause you to bypass the local daemon.
- `docker context use CONTEXT_NAME` **writes the default CLI configuration**, affecting other sessions sharing the same Docker config; do not change it haphazardly on an operational machine.
- `--context` and `--host` are alternative endpoint selection mechanisms; do not combine them arbitrarily in one command.

Example comparing **without changing the default context**:

~~~bash
docker context ls
docker --context default version
docker --context default info
~~~

If `default` does not represent the intended daemon (e.g., Docker Desktop/rootless), commands can still fail. The goal is to **check differences**, not assume `default` is always the answer.

### 5.2. Inspect Endpoints Without Exporting Credentials

~~~bash
docker context inspect
docker context inspect default
~~~

`docker context inspect` shows the endpoint and metadata; a context can contain or link to TLS/SSH configuration material. **Never run `docker context export` and send the exported file over the network**: an exported context may include credentials or sensitive paths.

### 5.3. Temporarily Clear Overrides for One Command

On Bash systems with `env -u`:

~~~bash
# Does not modify profiles or contexts saved on disk
env -u DOCKER_CONTEXT -u DOCKER_HOST docker context show

# Check default context without those two overrides
env -u DOCKER_CONTEXT -u DOCKER_HOST docker version
~~~

If the result differs sharply from before, environment variables are the investigative lead. **Do not delete those variables in a pipeline** if they are intentionally used to target a remote daemon; doing so could make CI operate on the wrong local host.

### 5.4. Other Important Variables

| Variable | Role | Common mistakes |
| --- | --- | --- |
| `DOCKER_HOST` | Daemon endpoint | Points to a stale socket/SSH/TCP endpoint |
| `DOCKER_CONTEXT` | Context override | Points to a remote daemon or deleted context |
| `DOCKER_CONFIG` | CLI config directory | A terminal/CI job reads a different context |
| `DOCKER_TLS_VERIFY` | Enables client TLS verification per matching setup | Mismatch with endpoint/certs |
| `DOCKER_CERT_PATH` | Location of client cert/key | Unreadable files, wrong certs |
| `XDG_RUNTIME_DIR` | User runtime directory, commonly used in rootless | Wrong user/session; rootless socket not found |

A successful `docker context show` **only tells you the CLI can read context configuration**; it does not prove the daemon behind that endpoint is alive.

## 6. Linux Rootful Docker: Inspecting Daemon and systemd

This section applies to Linux hosts running **rootful** Docker Engine with systemd. If you are using Docker Desktop on macOS/Windows, **do not** blindly apply Linux host `systemctl` commands to your desktop OS.

### 6.1. Check Services Without Altering the Host

~~~bash
# Read-only commands
systemctl is-active docker.service
systemctl status docker.service --no-pager
systemctl status docker.socket --no-pager

# Some systems run containerd.service separately
systemctl status containerd.service --no-pager

# Process/daemon logs
journalctl -u docker.service -b --no-pager -n 100
~~~

If not using systemd, check the actual init system (`service docker status`, process supervisor, distro docs); **do not assume `systemctl` exists**.

### 6.2. Distinguish Inactive Service from Socket Activation

On some systems, `docker.socket` can be active and use **systemd socket activation** to start the daemon when a client connects. Thus `docker.service` being inactive at a given moment **does not prove Docker is completely non-functional**.

Check **both the service and the socket**, then try `docker version` and check logs. Conversely, an existing socket file **does not guarantee** a process is listening or able to serve the API.

### 6.3. When the Docker Service Failed

Common causes:

- `/etc/docker/daemon.json` contains invalid JSON.
- A daemon option is declared **in both startup flags/systemd unit and `daemon.json`** (e.g., `hosts` / `-H`).
- Disk, inodes, or filesystem metadata are full or corrupted.
- Container runtime/storage backend failed to initialize.
- Socket path, mount permissions, or `/run` are unavailable.
- `containerd` service/storage dependency failed.
- Invalid TLS certificates, network listener, or proxy configuration.
- Incompatible Engine upgrade, kernel, or data migration.

Only edit daemon config **after finding specific evidence in logs** and having a backup/rollback plan. Never delete `/var/lib/docker`, `/var/lib/containerd`, or socket metadata arbitrarily.

### 6.4. When Should You Start/Restart the Daemon?

Only administrators with host privileges and approval for workload impact should run:

~~~bash
# ILLUSTRATIVE ONLY: do not run in a read-only lab
sudo systemctl start docker.service

# ONLY after impact assessment and maintenance/rollback plan
sudo systemctl restart docker.service
~~~

**Restarting `dockerd` on a host running workloads can disrupt connections, builds, container management, and even workloads depending on live-restore/runtime configuration.** Do not restart a production daemon just because one CLI user lacks socket permissions.

If `systemctl start` fails, inspect `journalctl` and configuration; do not loop restarts indefinitely.

## 7. Linux Unix Socket: Owner, Group, Mode, and Current Permissions

In a typical rootful Docker Engine setup, the Docker daemon listens on:

~~~text
unix:///var/run/docker.sock
~~~

On many distros, `/var/run` symlinks to `/run`. The socket is typically a Unix-domain socket owned by `root` with read/write access for the `docker` group, for example:

~~~text
srw-rw---- 1 root docker ... /var/run/docker.sock
~~~

However, **do not assume this owner/group/mode is fixed**. Daemon flags, systemd socket units, distro packaging, ACLs, and rootless mode can create different sockets.

### 7.1. Read-Only Commands to Inspect the Socket

~~~bash
# Does the socket exist and is it a socket type?
ls -l /var/run/docker.sock
test -S /var/run/docker.sock && echo "socket exists"

# Permissions and owner/group (GNU/Linux)
stat -c '%F %A %a %U:%G %n' /var/run/docker.sock

# Current terminal user/groups
id
id -un
id -nG

# Docker group on systems with NSS/getent
getent group docker
~~~

If the socket path does not exist, **do not run `touch docker.sock`**: a regular file will never become a listening Unix socket. Return to checking endpoint/context and daemon lifecycle.

### 7.2. Example of Permission Denied

Suppose output shows:

~~~text
srw-rw---- 1 root docker ... /var/run/docker.sock
uid=1001(learner) gid=1001(learner) groups=1001(learner)
~~~

User `learner` is neither owner `root` nor in group `docker`; the mode bits grant no access to "others," so connecting is denied.

Key distinction: **`getent group docker` shows the group database, while `id -nG` shows the effective groups of the current session/user**. After an admin adds you to a group, an existing login/terminal session may not yet reflect the new group.

### 7.3. Parent Directory Permissions Also Matter

If the socket resides inside a directory the user cannot traverse, the socket's own permissions can look right while connection still fails. Where available:

~~~bash
namei -l /var/run/docker.sock

# If ACL tools are installed and readable
getfacl -p /var/run/docker.sock
~~~

LSMs like SELinux/AppArmor can also deny access even when mode bits appear permissive. Inspect audit logs and policies only with proper evidence/host support; never switch the whole host to permissive mode just to "test."

### 7.4. Testing Whether Opening the Socket Is Allowed

~~~bash
# These shell tests only hint at DAC permissions;
# they do not prove the daemon is actually listening.
test -r /var/run/docker.sock && echo "readable"
test -w /var/run/docker.sock && echo "writable"

# Actual API test via Docker CLI:
docker version
~~~

`test -w` can provide a signal, but it does not replace an actual connection, especially with ACLs/LSMs and namespaces. Combine with service logs if `version` still errors.

## 8. The `docker` Group: High-Privilege Operational Solution

Docker Docs explicitly warns: **members of the `docker` group have privileges equivalent to root on the host** when allowed to control a rootful Docker daemon. Users can ask the daemon to create containers with host bind mounts and high-impact host access.

Therefore, "add the user to the docker group to clear the error" is a **privileged access decision**, not a harmless CLI trick.

### 8.1. Standard Practice When Authorized by the Organization

On a personal Linux development machine, once the administrator **has approved** Docker access for the user:

~~~bash
# PRIVILEGE-CHANGING COMMAND: run only with admin authorization
sudo usermod -aG docker "$USER"
~~~

Keep `-aG` so you do not overwrite existing supplementary groups. After changing group membership:

- Log out and log back in to pick up the new effective group.
- In some VM/SSH/desktop sessions, close the session completely.
- You can use `newgrp docker` for **a new subshell** when permitted; child processes of that shell inherit group access.
- Verify `id -nG` in the **exact shell running Docker**, then run `docker version`.

**Never add a service account or CI user to the `docker` group solely because a build needs Docker.** Determine what level of daemon control it should have and choose an appropriately isolated solution.

### 8.2. A New Shell May Still Lack the New Group

If `getent group docker` already lists the username yet `id -nG` in the failing terminal **lacks `docker`**, the session's effective groups have not updated.

Especially for long-lived IDEs/terminals, systemd user services, CI runner agents, SSH multiplexing, or already-started container processes, group membership **does not update automatically** just because the system database changed. Restart **only the authorized session/process** safely, without necessarily restarting the Docker daemon.

### 8.3. Never Arbitrarily `chmod 666` or Change Socket Ownership

~~~bash
# UNSAFE COMMANDS - DO NOT USE TO FIX ERRORS
sudo chmod 666 /var/run/docker.sock
sudo chown "$USER" /var/run/docker.sock
sudo chmod -R 777 /var/run/docker
~~~

Why?

- `chmod 666` allows many local users to access the rootful Docker API.
- Changing owner/mode on the socket can be overwritten when the daemon/systemd recreates it, making the "fix" vanish after a restart.
- Opening access this way bypasses organizational security policies and can lead to host compromise.
- `chmod -R` or `chown -R` on the Docker data-root risks corrupting storage metadata and causing data loss.

**Do not apply these dangerous illustrative commands in the lab.** If file modes are wrong due to service packaging/config, fix the **source configuration creating the socket** via admin/change control—never manually edit the running socket.

### 8.4. `sudo docker` Is Not a Long-Term Solution

Running a single `sudo docker info` **only when authorized to escalate and aware of daemon context** can distinguish user permission errors from a stopped daemon, but:

- It does not solve actual user/group permissions.
- It may use a **different Docker config/context** because `sudo` alters `HOME`/environment.
- It can create root-owned files inside `~/.docker`, causing config-read errors later.
- On rootless Docker, `sudo` can actually prevent the CLI from reaching the regular user's daemon.

Do not put `sudo docker` into CI/default scripts just to paper over a permission error.

### 8.5. When `~/.docker/config.json` Gets Permission Denied

If you previously ran Docker with `sudo`, Docker Docs notes the error:

~~~text
WARNING: Error loading config file: /home/user/.docker/config.json:
stat /home/user/.docker/config.json: permission denied
~~~

This is a **CLI config file permission error in home**, not necessarily a `/var/run/docker.sock` permission error.

Diagnose first:

~~~bash
id -un
ls -ld "$HOME/.docker"
ls -l "$HOME/.docker/config.json"
~~~

If wrong ownership is confirmed and the user is authorized to fix files in **their own home**, ask an admin (or adjust within policy) for **minimal owner/perms on that exact path**. Do not delete `~/.docker` or run `chmod -R 777`: it may hold Docker contexts, credential helper config, and sensitive metadata.

## 9. Rootless Docker: User-Owned Socket Rather Than Rootful Daemon

**Rootless mode** runs the Docker daemon and containers inside user namespaces under a non-root account. It differs from **userns-remap**, where the rootful daemon can still run as root.

Common rootless socket:

~~~text
unix:///run/user/1001/docker.sock
~~~

`1001` is only an **illustrative UID**; the actual path typically comes from `$XDG_RUNTIME_DIR/docker.sock`.

### 9.1. Why Does `docker ps` Still Try `/var/run/docker.sock`?

If you installed a rootless daemon yet the CLI still uses the `default` (rootful) context or a wrong `DOCKER_HOST`, it may report:

~~~text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock
~~~

**The rootless daemon may be running fine**; only the client is pointing to the wrong socket.

### 9.2. Check Rootless Status for the User

~~~bash
id -u
printf 'XDG_RUNTIME_DIR=%s\n' "$XDG_RUNTIME_DIR"

docker context ls
docker context show

# Only meaningful if rootless daemon runs via user systemd
systemctl --user status docker.service --no-pager

# Avoid guessing paths; inspect the actual socket
ls -l "$XDG_RUNTIME_DIR/docker.sock"
~~~

If `XDG_RUNTIME_DIR` is empty or the user systemd manager is not running in the current session, checking the socket path may fail. That is a signal to check the login session/rootless setup—**never manually create the socket or change ownership**.

### 9.3. Select the Rootless Context for One Command

If `docker context ls` has a context named `rootless`:

~~~bash
docker --context rootless version
docker --context rootless info
~~~

Or specify the socket explicitly for one command after verifying the path:

~~~bash
docker -H "unix://$XDG_RUNTIME_DIR/docker.sock" version
~~~

Both illustrate selecting **the same endpoint**; do not combine `-H` and `--context` in one command.

### 9.4. Do Not Fix Rootless via the `docker` Group

A rootless daemon does not use the rootful `/var/run/docker.sock` to serve its user, so adding the user to the `docker` group **is not the right fix**. It could even inadvertently grant access to another rootful daemon on the same host.

If the rootless daemon is not running, inspect the **user service**, `XDG_RUNTIME_DIR`, linger/session, `dockerd-rootless` logs, filesystem permissions, and prerequisites. Never enable `loginctl enable-linger` unapproved on a machine managed by others: it changes user service lifecycle and requires review.

## 10. Docker Desktop on Windows and macOS

Docker Desktop manages a Docker Engine (typically a Linux backend inside a VM/WSL or virtualization layer). Therefore Linux `systemctl status docker` commands on a **Windows/macOS host** do not describe the Engine inside Desktop.

### 10.1. Windows: Named Pipe and Docker Desktop

Windows Docker CLI can connect via a named pipe:

~~~text
npipe:////./pipe/docker_engine
~~~

Errors like:

~~~text
open //./pipe/docker_engine: The system cannot find the file specified
~~~

or:

~~~text
open //./pipe/docker_engine: Access is denied
~~~

must be distinguished across:

- Docker Desktop is not running or has not finished starting its backend.
- The **wrong context** or Linux/Windows containers mode is selected.
- The corresponding named pipe does not exist under the current configuration.
- Windows user permissions or privileged helper mismatch.
- Desktop engine/backend actually errored; check Desktop diagnostics.

### 10.2. Read-Only Commands in PowerShell

~~~powershell
Get-Command docker
docker context show
docker context ls
docker version
docker info

# Check WSL distributions and versions when using WSL backend
wsl.exe --list --verbose
~~~

If Docker Desktop is not running, launch the app normally and check UI status and `docker version`. If Docker Desktop fails to start, consult official diagnostics/troubleshooting. **Never delete VM disks or run "Reset to factory defaults" on a machine with images/volumes you need to keep.**

### 10.3. Do Not Assume Every Windows User Needs `docker-users`

Docker Desktop supports multiple install modes and backends. Per Docker Docs, **per-user installation** differs from **all-users installation** and the privileged helper; with Linux containers using WSL 2, the **`docker-users` group is not unconditionally required**. That group plays a role for certain privileged features, Windows containers, or Hyper-V depending on install mode.

**Do not add every user to `docker-users` reflexively to fix every named-pipe error.** Identify the installation mode, backend, Desktop session owner, and required permissions first. Group membership can grant sensitive system access.

### 10.4. macOS: Desktop Socket and Context

On macOS, Docker Desktop runs an endpoint/VM and a Desktop-managed context, commonly `desktop-linux`. A stale `DOCKER_HOST` pointing to a nonexistent `/var/run/docker.sock`, or a `default` context not pointing to Desktop, can break CLI commands even while the Desktop engine is healthy.

Check:

~~~bash
docker context ls
docker context inspect
docker --context desktop-linux version
~~~

Only run the last command if the `desktop-linux` context actually exists. Avoid `sudo docker` on macOS; it typically creates a separate configuration and does not fix the Desktop backend.

## 11. WSL 2: Docker Desktop Integration and Multiple-Engine Conflicts

WSL 2 is a separate Linux environment from the Windows host. You might have:

- Windows Docker CLI installed by Docker Desktop.
- Docker CLI inside the WSL distro.
- A standalone Docker Engine you installed inside WSL.
- Docker Desktop Engine integrated into WSL via Settings.

If two daemons coexist or `DOCKER_HOST` is overridden, the exact same command can yield different results in Windows PowerShell vs. an Ubuntu/WSL terminal.

### 11.1. Inspection Commands from Windows and WSL

In Windows PowerShell:

~~~powershell
wsl.exe --list --verbose
docker context ls
docker version
~~~

Inside the WSL distribution:

~~~bash
command -v docker
docker context ls
docker context show
docker version
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
~~~

Docker Docs instructs enabling **Docker Desktop → Settings → Resources → WSL Integration** for the target distro when using the WSL 2 backend. Under other configurations (such as Docker VMM), integration/socket behavior can differ.

### 11.2. WSL 2 and Docker VMM Special Case

Docker Desktop now offers multiple backends. With **Docker VMM**, Docker documentation describes interop invoking Windows `docker.exe` from WSL in certain setups, **without exposing a Unix socket inside the distro as full WSL 2 integration does**. Consequently:

- A Linux SDK or Testcontainers inside WSL might fail to find `/var/run/docker.sock` even when `docker.exe` works.
- Passing environment variables from WSL to the Windows CLI can behave differently.
- Do not create fake `/var/run/docker.sock` symlinks or spin up a second daemon to "fix" it before understanding the backend.

**Identify the Docker Desktop backend before applying old WSL runbooks.**

### 11.3. Avoid Unplanned Dual Docker Engines

If you installed an independent Docker Engine inside WSL while also enabling Docker Desktop integration, you can hit endpoint, service, port, or data-store conflicts. Docker recommends clarifying which model you use; do not stop or remove either engine before backing up and inventorying workloads/volumes.

`docker ps` returning a different container list in Windows than in WSL usually means **you are talking to two different daemons**, not that Docker deleted your containers.

## 12. Remote Daemon: SSH, TLS, and Network

If your context shows:

~~~text
ssh://deploy@build.example.net
tcp://engine.example.net:2376
~~~

then `docker ps` sends requests to a **remote** daemon. Checking `/var/run/docker.sock` on your laptop will not explain a remote socket unless remote access tunnels through that socket.

### 12.1. SSH Context

Docker CLI supports SSH transport:

~~~bash
docker context ls
docker context inspect REMOTE_CONTEXT_NAME

# Select an existing context for a single command:
docker --context REMOTE_CONTEXT_NAME version
~~~

`REMOTE_CONTEXT_NAME` is a placeholder for an organization-provisioned context. Over SSH, you need:

1. Network/DNS reachability to the SSH server and the right host key.
2. Identity/SSH key/agent authorized to log in.
3. The SSH user authorized to access the **Docker socket on the remote host**.
4. The remote daemon running with the proper listener.
5. Remote shell/PATH having Docker CLI or supported forwarding mechanism.

Test the SSH host with a read-only command:

~~~bash
# Only against an authorized host with a trusted host key
ssh -T deploy@build.example.net docker version
~~~

This command is illustrative only; do not run it against the sample hostname. If SSH succeeds yet Docker output reports `permission denied` on the remote Unix socket, **the fault lies with the user/socket on the remote host**; changing local groups on your laptop will not help.

Never use `StrictHostKeyChecking=no` or pass private keys on the command line to "bypass" SSH errors.

### 12.2. TCP/TLS Context

Docker supports TCP/TLS endpoints, commonly by convention:

~~~text
tcp://engine.example.net:2376   # TLS per daemon/client configuration
tcp://engine.example.net:2375   # convention for insecure/non-TLS
~~~

To connect securely over TCP, TLS and **server certificate/CA** verification are required; when configured on the daemon, a client certificate is also required. Docker Docs warns that **a client TLS key can be equivalent to administrative control over the Docker daemon**, so protect it like a privileged credential.

When failing:

- `connection refused`: wrong host/port, daemon not listening, firewall rejecting.
- `timeout`: DNS/routing/security group/firewall dropping packets, unresponsive host.
- `x509`: CA/hostname/SAN/expiry or clock mismatch.
- `remote error: tls ...`: client/server TLS settings or authentication mismatch.

Never disable TLS verification "just to see if it works" and leave it disabled. Never paste private keys into tickets or chat logs.

### 12.3. Never Expose Docker TCP API 2375 to the Network

Commands like:

~~~bash
# DANGEROUS CONFIGURATION - DO NOT DEPLOY
dockerd -H tcp://0.0.0.0:2375
~~~

can expose Docker API access over the network **without TLS or client authentication**. On a rootful daemon, this creates an immediate path to host takeover.

Prefer **SSH contexts or mTLS** with access policies. If a TCP listener is required, enforce network isolation, firewalls, and full authentication per organizational policy. Never set up an unauthenticated port proxy to the Unix Docker socket as a CLI workaround.

## 13. Docker Compose and Buildx Use the Same Docker Endpoint

When the CLI cannot reach the Engine:

~~~bash
docker compose ps
docker compose up -d
docker buildx build .
~~~

these can also fail to connect, because Compose or the builder must call the Docker API depending on driver/exporter.

Still, distinguish:

| Command | Requires daemon? | Meaning |
| --- | --- | --- |
| `docker context ls` | Usually no | Reads client config |
| `docker compose config` | Usually no when only resolving YAML/env | Checks effective Compose model |
| `docker compose ps` | Yes | Lists project containers |
| `docker compose up` | Yes | Creates/starts/updates workloads |
| `docker buildx ls` | May list configured builders; some states require backend | Checks builder context/driver |
| `docker buildx build` | Requires corresponding builder/backend | Builds workload |
| `docker images` | Yes | Queries image store via daemon |

If `docker compose config` succeeds while `docker compose ps` fails, **the YAML parser is working while the daemon remains unreachable**. Do not conclude Compose itself is broken just because `up` fails.

### 13.1. CI Containers and Docker Socket Mounts

A runner/container might mount:

~~~yaml
# SYNTAX ILLUSTRATION ONLY; DO NOT USE FOR UNTRUSTED WORKLOADS
services:
  ci-job:
    image: example/ci-image:latest
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Mounting the socket into a container can grant **control over the host's rootful Docker daemon**. Container UID/GID, socket mode, and user namespaces also affect connectivity; a non-root container can get `permission denied` due to a GID mismatch. However, fixing it with `privileged`, `chmod 666`, or broader mounts is not the right solution.

Prefer isolated builders/runners, rootless BuildKit, or policy-controlled build services where appropriate; only mount the Docker socket for trusted, governed workloads with matching privilege controls.

### 13.2. Docker-in-Docker vs. Docker-outside-of-Docker

- **Docker-in-Docker (DinD):** a dedicated daemon running inside a job environment with its own lifecycle, TLS/certs, and isolation.
- **Docker-outside-of-Docker (DooD):** CLI inside a container connects to the host's Docker daemon via a mounted socket or remote endpoint.

`Cannot connect` in DinD can stem from the job daemon not yet being ready, wrong `DOCKER_HOST`, or wrong service DNS/certs. In DooD, it can stem from missing host socket mount, mode/GID mismatch, or a stopped daemon.

**Do not "fix" it by enabling `privileged` across the entire runner if policy forbids it.** Determine which builder model and risk profile you need first.

## 14. Safe Lab: Distinguish an Intentionally Nonexistent Endpoint from a Real Daemon

This lab **does not restart Docker**, **does not chmod/chown sockets**, **does not change the default Docker context**, and **does not create containers or volumes**. The goal is to observe how the CLI reports an endpoint error without modifying the host.

**Requirements:**

- A Linux/macOS/WSL terminal with Docker CLI.
- Understanding of the difference between Docker CLI and daemon.
- Do not run inside a CI job unauthorized to read context info.
- Uses Bash/`env -u`; Windows PowerShell has different syntax and does not apply Unix socket commands verbatim.

### 14.1. Baseline: Identify Current Endpoint

~~~bash
docker context show
docker context ls
docker version
~~~

If the daemon is running and accessible, `docker version` shows both Client and Server. If it fails, record the exact error line after removing sensitive details; the lab can still proceed to observe endpoint switching.

### 14.2. Target an Intentionally Nonexistent Unix Socket for One Command

~~~bash
SOCKET="/tmp/docker-lesson-unreachable-002.sock"

# Run only if path does not exist; avoid touching a real socket.
if test -e "$SOCKET"; then
  printf 'Path already exists; choose another unique lab path.\n'
else
  env -u DOCKER_HOST -u DOCKER_CONTEXT \
    docker -H "unix://$SOCKET" version
fi
~~~

**Expected result:** CLI prints Client info followed by a Server error such as `no such file or directory` / `Cannot connect`. The command fails intentionally; that is the learning objective.

**Why is this safe?** It does not modify the default configured endpoint, create a daemon, or alter permissions/files. If the path already exists, the script refuses to connect to it.

### 14.3. Verify the Context Remained Unchanged

~~~bash
docker context show
docker context ls
~~~

The current context did not change because `-H` applies to a single command. **Do not use `docker context use` to induce a demo error**, as that persistently modifies config.

### 14.4. Do Not Simulate Permission Denied by Breaking a Real Socket

To "test" a permission error, **never**:

- Remove/edit the user's `docker` group on a real host.
- Run `chmod 000` or `chmod 666` on `docker.sock`.
- Change ownership of `/var/run/docker.sock`.
- Stop/restart the Docker service on a machine with active workloads.
- Mount the Docker socket into an arbitrary container just to observe an error.

Use **example logs, file modes read via `ls -l`/`stat`, and the Unix permission model** to explain the permission-denied branch; live connection tests require authorization and zero host impact.

## 15. Real-World Scenarios and Remediation Paths

### 15.1. Scenario A: Daemon Stopped on an Ubuntu Server

**Signs:**

~~~text
docker version:
  Client: ...
  Server: Cannot connect to Docker daemon at unix:///var/run/docker.sock

systemctl is-active docker.service:
  inactive
~~~

Investigation steps:

1. Check `docker context ls` and `DOCKER_HOST` to confirm the client targets the **intended local daemon**.
2. Check `systemctl status docker.service docker.socket`.
3. Check `journalctl -u docker.service -b`.
4. If the daemon stopped due to bad config or full disk, fix the root cause first.
5. Only when an admin authorizes it, start the service; do not restart the whole daemon during business hours just because one user lacks permissions.
6. Verify `docker version`, `docker info`, and `docker ps` under the right user/context.

**Never use `sudo docker` to work around a daemon that is genuinely not running.**

### 15.2. Scenario B: Daemon Active, User Not in `docker` Group

**Signs:**

~~~text
systemctl is-active docker.service:
  active

ls -l /var/run/docker.sock:
  srw-rw---- 1 root docker ...

id -nG:
  learner sudo
~~~

Resolution path:

- Confirm it is the local rootful daemon and socket permissions are standard.
- If organizational policy **does not allow root-level Docker privileges for the user**, use a controlled runner or rootless alternative rather than adding the group.
- If approved, an admin adds the user to `docker` via group management; log in again to update effective groups.
- Verify `id -nG` and `docker version`.
- Never make the socket world-writable.

### 15.3. Scenario C: User Already in `docker` Group, Yet Still Denied

Possibilities:

- Shell/IDE/SSH process has not picked up the new group membership.
- Socket belongs to a different group or has an ACL/LSM denial.
- CLI points to **another socket** via `DOCKER_HOST`.
- CI container user has a GID different from the host socket's GID.
- Rootless/Desktop uses an endpoint unrelated to the rootful `docker` group.

Inspect `id`, `ls -l`, `stat`, `namei`, `getfacl`, context/env, and audit logs instead of running `chmod 666`.

### 15.4. Scenario D: Docker Desktop Running, WSL Terminal Reports No Such File

Possibilities:

- WSL Integration is not enabled for that distro.
- Engine is using a different backend (Docker VMM, Windows containers mode).
- The WSL distro has a separate Docker CLI/daemon installed and selected the wrong context.
- WSL's `DOCKER_HOST` is set to a stale socket.
- The terminal is invoking an unsupported Linux Docker CLI against the current backend.

Check `wsl.exe --list --verbose`, Docker Desktop Settings → WSL Integration, Docker Desktop backend, and `docker context ls` in each environment. **Do not create fake socket symlinks or edit shell profiles haphazardly.**

### 15.5. Scenario E: SSH Connection Succeeds, Yet Remote `docker ps` Is Denied

If `ssh user@host` works but `docker --context remote ps` gets Unix socket permission denied, **it is no longer a local SSH key problem**. Docker CLI/forwarder reached the remote host; the remote user lacks access to the daemon or the daemon socket differs.

Investigate **the user/group/socket on the remote host** per policy; do not add local groups or open `2375`.

### 15.6. Scenario F: Only the CI Job Fails While Laptop Works

Possibilities:

- CI runner lacks a daemon or socket mount.
- `DOCKER_HOST`/TLS certs in CI differ from the laptop.
- Runner container user lacks permission for the socket GID.
- Docker-in-Docker sidecar is not yet healthy.
- Service alias/cert rotation mismatch.
- CI platform intentionally withholds the Docker socket as a security boundary.

Record **redacted** Docker context, endpoint, runner identity, builder driver, and TLS/setup metadata. Design the builder with appropriate privilege/identity rather than adding `--privileged` or a world-writable socket.

## 16. Consolidated Decision Tree

~~~mermaid
flowchart TD
    START["docker ps fails"] --> CLI{"Does docker CLI exist?"}
    CLI -->|No| INSTALL["Check PATH, right Docker CLI installation"]
    CLI -->|Yes| CTX["docker context ls<br/>DOCKER_HOST/CONTEXT + version"]
    CTX --> TYPE{"Endpoint protocol?"}
    TYPE -->|unix| SOCKET{"Does socket exist at right path?"}
    TYPE -->|npipe| DESKTOP["Docker Desktop/backend<br/>Windows permissions"]
    TYPE -->|ssh/tcp| REMOTE["Remote reachability,<br/>SSH/TLS/cert/daemon"]
    SOCKET -->|No| HOST["Rootless vs rootful?<br/>daemon/service/context"]
    SOCKET -->|Yes| PERM{"Is user allowed to connect?"}
    PERM -->|No| ACL["Owner/group/session/ACL/LSM<br/>NO chmod 666"]
    PERM -->|Yes| LIVE["dockerd listener + logs<br/>socket activation"]
    HOST --> FIX["Fix verified cause with approval"]
    ACL --> FIX
    LIVE --> FIX
    DESKTOP --> FIX
    REMOTE --> FIX
    FIX --> VERIFY["docker version + info + ps<br/>with right user/context"]
~~~

**A failure may have more than one cause.** For example, the local Docker daemon might be stopped *and* `DOCKER_CONTEXT` might point remotely. Resolve layer by layer and verify each branch rather than changing multiple variables at once until you can no longer tell what fixed it.

## 17. Detailed Troubleshooting Table

| Symptom | Possible cause | Read-only checks first | Avoid doing |
| --- | --- | --- | --- |
| CLI missing | PATH / Docker CLI not installed | `command -v docker`, `docker --version` | Reinstalling daemon when only CLI is missing |
| CLI prints Client, Server errors | Endpoint/daemon/transport | `docker context ls`, `docker version` | Concluding images/containers are corrupt |
| Context on staging instead of local | Default context or env override | `context show`, `DOCKER_CONTEXT` | Running `context use default` blindly |
| `DOCKER_HOST` is a stale remote endpoint | Shell profile/CI config | Read env + context | Exposing public Docker API port |
| Unix socket path missing | Daemon stopped/rootless/WSL | `ls`, systemd, `XDG_RUNTIME_DIR` | `touch docker.sock` |
| Socket exists but connection refused | No listener/stale socket | service/socket status and logs | Deleting socket/data dir blindly |
| Unix socket permission denied | Group/mode/ACL/LSM | `id`, `stat`, `namei`, `getfacl` | `chmod 666 docker.sock` |
| `id -nG` lacks `docker` after being added | Session groups not refreshed | Login/session, NSS groups | Restarting daemon to fix group |
| `getent group docker` shows user yet CLI denied | Effective groups or socket group differs | `id -nG`, `stat` | Chmodding entire Docker data-root |
| Rootless daemon running yet CLI tries `/var/run` | Wrong context/`DOCKER_HOST` | `XDG_RUNTIME_DIR`, rootless context | Adding `docker` group unnecessarily |
| `systemctl --user` fails | No user systemd session | login session/rootless docs | Starting rootful `dockerd` instead |
| Docker service failed after editing `daemon.json` | JSON/flag conflict | `journalctl`, change diff | Deleting `/var/lib/docker` |
| Windows pipe missing | Desktop/backend/context not running | Desktop UI, context, version | Deleting Docker Desktop VM disk |
| Windows pipe Access denied | User/installer/backend permissions | Desktop permission requirement docs | Adding every user to `docker-users` |
| WSL sees Docker CLI but no socket | Integration/backend or CLI interop | Desktop backend, WSL integration | Creating fake socket symlinks |
| Mac Desktop GUI healthy, CLI fails | Wrong context/env | `context ls`, `DOCKER_HOST` | Using `sudo docker` by default |
| SSH remote auth failed | Key/agent/host access | SSH test, host key, identity | Disabling SSH host key checking |
| SSH works yet remote socket denied | Remote user lacks daemon access | Remote `id`/socket/daemon | Adding group on local laptop |
| TLS x509 error | CA/SAN/expiry/time mismatch | Host, CA, cert metadata | Disabling TLS verification |
| TCP 2375 only works without TLS | Insecure Docker API | Protect daemon, SSH/mTLS | Public `0.0.0.0:2375` |
| Compose config OK, `up` fails | YAML valid, daemon unreachable | `docker compose config`, `docker version` | Editing Compose YAML blindly |
| CI DooD permission denied | Socket mount/GID mismatch | inspect mount, user/group | Privileged runner / `chmod 666` |
| CI DinD cannot connect | Sidecar daemon/endpoint/TLS not ready | Service logs, Docker vars | Disabling TLS pipeline-wide |
| `~/.docker/config.json` permission denied | Wrong CLI config owner | `ls -ld ~/.docker` | Deleting config/credentials without backup |
| Switching context "loses" containers | Viewing a different daemon | `context show`, `docker info` | Pruning or recreating without checking |

### 17.1. Minimal Checklist to Copy into a Runbook

~~~bash
# Run on Linux/macOS/WSL; read-only command set.
docker --version
docker context show
docker context ls
docker version
docker info

printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"

# Only when the actual endpoint is this Unix socket:
ls -l /var/run/docker.sock
id
id -nG

# Only on a rootful Linux host using systemd:
systemctl status docker.service --no-pager
systemctl status docker.socket --no-pager
journalctl -u docker.service -b --no-pager -n 100
~~~

**Do not run the whole list mechanically on every platform.** If the endpoint is `ssh://`, `tcp://`, `npipe://`, or a rootless user socket, pick the corresponding branch.

### 17.2. Recovery Verification Criteria

Do not just look for `docker ps` returning exit code 0 once. Confirm:

- Client and daemon use the **right authorized endpoint/context**.
- Server version/API displays in `docker version`/`docker info`.
- User/session/CI runner has **only the required permissions**, no broader.
- Service health/daemon logs are stable; no restart loops.
- Read-only `docker ps` succeeds; if Compose/Buildx is needed, verify those exact workflows.
- Containers/images/volumes in the **right daemon/project** remain present and operational.
- No public TCP Docker API, world-writable Unix socket, or exposed private keys were introduced.
- Root cause, changes made, and rollback/security review are documented.

## 18. Administrator Guidance When Configuration Changes Are Required

This section is **not an automatic lab step**. These are high-impact decisions requiring approval from the host owner.

| Action | Impact | Prerequisites before acting |
| --- | --- | --- |
| `systemctl start docker` | Starts daemon if stopped | Confirm right host, logs, workloads, and ownership |
| `systemctl restart docker` | Can disrupt daemon/workloads | Maintenance/incident plan, live-restore/runtime semantics |
| Add user to `docker` group | Grants root-level rootful Docker API access | Access control approval, audit |
| Change daemon `hosts`/`-H` | Alters Docker API channel, risks conflicts/start failure | TLS/network policy and rollback |
| Change socket permissions/ACL | Affects all clients that can connect | Socket source unit, least privilege, audit |
| Modify rootless session/linger | Changes user daemon lifecycle | User service owner, security policy |
| Change Docker Desktop backend/WSL integration | May switch visible VM/daemon | Image/volume backup, backend awareness |
| Import/export context | May carry TLS materials | Secrets management and file permissions |
| Mount Docker socket into CI | Grants job control over host daemon | Isolation, trust level, runtime policy |

**Never bundle multiple changes at once.** Fixing an error by opening all permissions is a security regression, not a successful root cause analysis.

## 19. Self-Check Questions

1. **Is the Docker CLI the daemon?** No; the CLI is a client sending requests to the Docker daemon.
2. **Does `docker context ls` usually require a running daemon?** No; it primarily reads client configuration.
3. **What does `docker version` showing Client but failing on Server tell you?** The CLI works, but the endpoint/daemon is unreachable.
4. **Does `permission denied` on the Unix socket prove the daemon is stopped?** No.
5. **What should you check for `no such file or directory` at the socket?** Endpoint path, daemon state, rootless/WSL/context.
6. **What does `docker context use` do?** Changes the persistent default context in CLI config.
7. **How do you select a context for just one command?** `docker --context CONTEXT_NAME ...`.
8. **What happens when both `DOCKER_CONTEXT` and `DOCKER_HOST` are set?** `DOCKER_CONTEXT` takes precedence under Docker CLI rules.
9. **Why can the same laptop show different container lists?** The CLI is connecting to different Docker daemons.
10. **Who can connect to `srw-rw---- root docker`?** Owner `root` and group `docker` under DAC, assuming other controls allow it.
11. **Why is `id -nG` more important than only checking `getent group`?** It reflects the effective groups of the checked user/session.
12. **Why can access still be denied right after `usermod -aG docker`?** The login session/process has not refreshed its group list.
13. **What privilege level does the rootful `docker` group carry?** Control over the Docker daemon nearly equivalent to root on the host.
14. **Why shouldn't you `chmod 666 /var/run/docker.sock`?** It can grant rootful Docker API access to unauthorized local users.
15. **Why doesn't `touch docker.sock` fix a missing socket?** A regular file is not a daemon's listening Unix socket.
16. **What can `sudo docker info` mask?** User permissions and a different CLI `HOME`/context.
17. **Is `~/.docker/config.json` permission denied the same as `docker.sock` denied?** No; one is the CLI config file, the other is the daemon socket.
18. **Is an inactive `docker.service` enough to conclude the daemon is unavailable?** Not yet; check socket activation and daemon context.
19. **What command reads systemd daemon logs?** `journalctl -u docker.service -b`.
20. **Where does rootless Docker typically place its socket?** `$XDG_RUNTIME_DIR/docker.sock`, not `/var/run/docker.sock` by default.
21. **Is adding the user to the `docker` group the right fix for a wrong rootless daemon endpoint?** No.
22. **What transport does Windows Docker CLI commonly use?** Named pipe `npipe://...` or configured context endpoint.
23. **Is `docker-users` mandatory for every Docker Desktop Linux-WSL user?** No; it depends on backend and installation mode.
24. **What can Docker Desktop backend/WSL integration determine?** Which endpoint/socket the CLI and SDKs use.
25. **If an SSH context authenticates yet the remote socket is denied, where must the fix happen?** User/daemon/socket on the remote host.
26. **Is TCP port 2375 safe to expose publicly?** No, when the Docker API is unprotected.
27. **How must a TLS private key controlling a Docker daemon be protected?** Like a privileged administrative credential.
28. **If `docker compose config` passes, does `docker compose up` necessarily work?** No; `up` requires an accessible daemon.
29. **How do Docker-in-Docker and Docker-outside-of-Docker differ?** One runs an isolated daemon; the other uses a host/remote daemon.
30. **Why shouldn't you mount the socket into untrusted CI jobs?** It can grant control over the host Docker daemon.
31. **Is `connection refused` the same as `permission denied`?** No; check the listener/transport vs. ACLs respectively.
32. **Can restarting `dockerd` affect containers?** Potentially yes, depending on runtime/live-restore and host setup.
33. **Should you run `docker system prune` when the Docker CLI errors?** No; it does not fix connectivity and can delete artifacts/data.
34. **What should go into an incident report?** Endpoint/context, user/session, error, host logs, root cause, changes, and verification.
35. **What defines a good fix?** The CLI connects to the right daemon with least privilege, without compromising host security.

## 20. Official References

- [Docker Docs – Troubleshoot the Docker daemon](https://docs.docker.com/engine/daemon/troubleshoot/): daemon status, `DOCKER_HOST`, startup failures, and logs.
- [Docker Docs – Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): context list/inspect, endpoints, and overrides.
- [Docker Docs – docker context use](https://docs.docker.com/reference/cli/docker/context/use/): persistent default context vs. one-off commands.
- [Docker Docs – Docker CLI reference](https://docs.docker.com/reference/cli/docker/): `--host`, `--context`, Unix/SSH/TCP/npipe endpoints.
- [Docker Docs – Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): daemon socket, `docker` group, and root-level privilege risks.
- [Docker Docs – Rootless mode](https://docs.docker.com/engine/security/rootless/): rootless daemon, user namespaces, and rootless socket.
- [Docker Docs – Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): user services, environment, and rootless diagnostics.
- [Docker Docs – Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): SSH/mTLS, TLS certificates, and security boundaries.
- [Docker Docs – Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): `daemon.json`, CLI flags, and conflicts.
- [Docker Docs – Docker Desktop WSL 2](https://docs.docker.com/desktop/features/wsl/): WSL integration, Docker VMM, and daemon socket differences.
- [Docker Docs – Docker Desktop Windows permissions](https://docs.docker.com/desktop/setup/install/windows-permission-requirements/): installer mode, `docker-users`, and privileged helpers.
- [Docker Docs – Docker Desktop troubleshooting](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/topics/): Desktop issues, Windows access, and diagnostics.
- [Docker Docs – Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): Compose using Docker contexts and daemon API.
- [Docker Docs – Docker Engine API](https://docs.docker.com/reference/api/engine/): the API that Docker CLI sends to the daemon.

**Mental model:** Docker CLI failures must first be classified along **CLI → context/environment → endpoint/transport → socket permissions → daemon service/API**. `docker context ls` tells you **where the client intends to connect**, `docker version`/`docker info` tests **whether the daemon responds**, and `stat`/`id`/systemd logs distinguish **socket permissions** from a **stopped daemon**. Rootless Docker, Docker Desktop/WSL, and remote SSH/TLS **do not share the same default socket**. The safe remediation is **fixing the verified cause with least privilege**—no `chmod 666 docker.sock`, no public Docker TCP API 2375, and no `--privileged` to work around access failures.
