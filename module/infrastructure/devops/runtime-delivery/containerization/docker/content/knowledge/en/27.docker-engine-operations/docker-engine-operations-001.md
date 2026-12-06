# Managing the Daemon Service and Reading Host-Side Logs

An application is serving traffic normally when `docker ps` suddenly returns `Cannot connect to the Docker daemon`. The operator opens `docker logs api` to find the cause, but that command also fails because the client cannot reach the Engine. In another case, `docker ps` still works, but `docker run` reports an error creating the container, and the application process logs contain no information about the `containerd` or OCI runtime error.

Those scenarios show why it is necessary to distinguish between the **Docker CLI**, the **Docker daemon (`dockerd`)**, the **host daemon management service**, the **container runtime**, **host-side logs**, and **application logs**. When one layer fails, observability tools at another layer may not work or may not contain the evidence you are looking for.

This lesson belongs to the **Docker Engine Operations** chapter of the Docker module, focusing on checking the daemon service status, understanding how systemd and socket activation manage the Engine, reading `journalctl`/runtime logs within the right scope, diagnosing startup failures, managing changes safely, and maintaining the availability, security, and data integrity of a containerized system.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **Docker CLI**, **`dockerd`**, **`containerd`**, **`runc`**, the **systemd unit**, and the **Docker socket**.
2. Use **read-only** commands to verify whether the daemon is running, whether the service is enabled, whether you are connected to the right host/context, and whether socket activation is active.
3. Explain the differences between `systemctl start/stop/restart/reload`, `systemctl daemon-reload`, and enable/disable options, along with their impact on containers.
4. Read host logs using `journalctl -u docker.service`, `journalctl -u containerd.service`, time filters, boot filters, severity, follow mode, and timestamp formats.
5. Distinguish **daemon logs**, **container logs**, **Docker events**, and **kernel/host logs**; select the right source of evidence based on symptoms.
6. Investigate a daemon that fails to start, `daemon.json` errors, command-line flag conflicts, socket/permission issues, storage, network, and resource pressure.
7. Understand the differences when Docker runs **rootless**, uses **Docker Desktop**, runs on a remote Docker daemon, or runs on a system without systemd.
8. Practice a lab that creates only **a single short-lived demo container**, observing the application, events, and daemon journal **without restarting a real Docker Engine**.
9. Design a maintenance/recovery procedure with backups, a maintenance window, log evidence, and post-change verification.

## 1. Docker Engine Is a Host Service; Docker CLI Is Only a Client

When you type:

```bash
docker ps
```

The CLI sends a Docker Engine API request to the selected **daemon endpoint**. The CLI does not read kernel namespaces directly or list containers by inspecting files on the host.

On a typical Linux host:

```mermaid
flowchart TD
    A["docker CLI / docker compose"] -->|"Engine API via Unix socket / TLS / SSH"| B["dockerd"]
    M["systemd: docker.service / docker.socket"] -->|"Manages process/socket"| B
    B --> C["containerd"]
    C --> D["OCI runtime: runc"]
    D --> E["Container processes"]
    B --> F["Networks, images, volumes, API"]
    J["systemd-journald or host logging backend"] -. "Writes logs" .-> M
    J -. "Writes logs" .-> B
    J -. "Writes logs" .-> C
    E --> L["Container stdout/stderr via logging driver"]
```

The diagram illustrates operational relationships; shim processes, plugins, network components, and builders may be arranged differently depending on the Docker version and installation method.

| Component | Role | What do you usually see when it fails? |
| --- | --- | --- |
| **Docker CLI** | Translates commands into API requests | Wrong context, wrong `DOCKER_HOST`, client version or credential issue |
| **`dockerd`** | Docker Engine API, manages images, containers, volumes, networks | `Cannot connect`, daemon error, Docker API operations failing |
| **systemd `docker.service`** | Manages the daemon process lifecycle on Linux/systemd | Unit `failed`, `inactive`, restart loop, startup timeout |
| **`docker.socket`** | Socket activation depending on supporting package/unit | Daemon may be re-activated when a client connects |
| **`containerd`** | Manages container lifecycle, image/runtime per Engine integration | Failures creating/starting tasks, shim or runtime-related errors |
| **`runc` / OCI runtime** | Creates container processes according to OCI spec | Namespace, mount, capabilities, permission, seccomp errors |
| **Kernel/host** | Cgroups, namespaces, filesystem, network, resources | OOM, permission, driver, disk/inode, module/kernel errors |
| **Container process** | Application executing inside the container | Exit code, readiness/HTTP errors, application stdout/stderr |

**Do not equate `docker ps` failing with all containers having stopped.** The daemon or API path may be failing while some container processes are still running, depending on Engine/runtime conditions and configuration. However, also **do not assume** containers continue running safely when the daemon is disrupted; you must observe the actual state on the right host.

## 2. Identify the Right Docker Daemon Before Diagnosing

Before touching systemd or changing configs, you must answer: **Which daemon is the Docker CLI controlling?**

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} root={{.DockerRootDir}}'
```

In the `docker version` output, distinguish:

- `Client`: the CLI version on the machine running the command.
- `Server`: the daemon version accessed via the context/endpoint.
- If the daemon cannot be reached, the `Server` section may not appear and the CLI reports an error.

`docker context ...` commands can help identify the context name **without** requiring a running daemon; `docker ps`/`docker info` require a working API.

### Context and `DOCKER_HOST` Can Produce Unexpected Results

The Docker CLI can be configured via contexts, environment variables, CLI flags, or wrapper tools. When an operator is on host A but the context points to B, `docker ps` shows the state of **B**, not A.

Before concluding that daemon A is dead:

1. Check `docker context show` and the selected endpoint.
2. See whether `DOCKER_HOST`, `DOCKER_CONTEXT`, or CLI `--context`/`-H` affects the command.
3. Confirm you are reading logs **on the actual daemon host** for that endpoint.
4. If the daemon is remote, use an authorized host administration method to read service logs from **that machine**; `journalctl` on your laptop does not automatically fetch logs from the server.

**Warning:** Docker API endpoints, environment settings, or context metadata may contain system information or credential references. Do not print or paste raw sensitive configurations into public tickets.

## 3. Docker on Linux systemd: Two Key Units

Many Linux distributions use `systemd` to manage Docker via:

- `docker.service`: the unit managing `dockerd`.
- `docker.socket`: the socket activation unit, if provided/enabled by the package.
- `containerd.service`: a separate containerd unit in common installations.

**Read-only** checks:

```bash
systemctl status docker.service --no-pager -l
systemctl status docker.socket --no-pager -l
systemctl status containerd.service --no-pager -l

systemctl is-active docker.service
systemctl is-enabled docker.service
systemctl list-unit-files 'docker*'
```

Some units may not exist on the machine; do not conclude from that alone that every Docker installation is broken. Rootless, Desktop, manual binary installations, and non-systemd systems operate differently.

### Distinguishing Three Common States

| Field | Meaning | What it does NOT prove |
| --- | --- | --- |
| `active (running)` | systemd records that the service process is running | That the Docker API, container runtime, and all applications are healthy |
| `inactive (dead)` | The service is not currently running | That Docker was uninstalled or container data was lost |
| `failed` | The unit encountered a start/run error according to systemd | The specific root cause; you must read the journal |
| `enabled` | The unit is configured to auto-start under boot conditions | That the unit is running **right now** |
| `disabled` | The unit is not auto-enabled that way | That it cannot be started manually or via socket activation |
| `active (listening)` for socket | The socket unit is accepting connections | That `dockerd` was already running or will always start successfully |

`systemctl is-active` can return non-zero when a service is inactive; this is a status check result, not a "shell command error" to ignore when automating.

### Systemd Status Is Only One Layer of Evidence

A basic verification workflow:

```text
systemctl active?
    |
    +-- No  --> journalctl -u docker.service / containerd.service
    |
    +-- Yes --> docker version / docker info via the right context
                 |
                 +-- API error --> socket, permissions, endpoint, daemon logs
                 +-- API OK    --> check container lifecycle / network / storage
```

Do not rely solely on `systemctl status docker` to conclude that all services are ready to receive traffic.

## 4. Systemd Operations: start, stop, restart, reload, and enable

Commands that alter services require administrative privileges, a maintenance plan, and the **right host**. The following table is a reference, **not a list of commands to run in the lab**:

| Command on Linux systemd | Purpose | Risk/impact |
| --- | --- | --- |
| `sudo systemctl start docker.service` | Request starting the Docker daemon unit | May start the daemon and reprocess saved state |
| `sudo systemctl stop docker.service` | Stop the daemon service | May affect container management/running containers; socket may still re-activate it |
| `sudo systemctl restart docker.service` | Stop then start the daemon service | Risk of downtime; does not keep running containers by default |
| `sudo systemctl reload docker.service` | Request a reload via the unit if supported | Only updates daemon settings that are reloadable; not a restart |
| `sudo systemctl enable docker.service` | Configure auto-start per unit dependencies/boot policy | Does not necessarily start the daemon immediately |
| `sudo systemctl disable docker.service` | Remove enablement via the service unit | Does not necessarily stop the daemon immediately; socket may remain active |
| `sudo systemctl enable --now docker.service` | Enable and start immediately | Changes both boot policy and runtime state |
| `sudo systemctl daemon-reload` | Force **systemd** to re-read unit/drop-in definitions | **Not** a command to reload Docker daemon config |
| `sudo systemctl mask docker.service` | Prevent starting the unit via systemd until unmasked | Can cause severe disruption; use only with a specific plan |

**Two different things:** "Enabled at boot" and "Running now." Running `enable` alone does not guarantee the service is started; running `start` alone does not guarantee the service will auto-start after a reboot.

### Do Not Restart the Daemon to "See If the Error Goes Away"

On a production host, a daemon `restart` can disrupt container management, socket/API access, logging, and even running workloads, depending on the Engine/platform and configuration. On a host running an API/DB stack with Compose, this can cause a system-wide outage.

Before a planned change:

1. Lock in a maintenance window and an owner.
2. Check traffic/draining and HA/failure domains.
3. Back up critical data and verify the restore plan.
4. Record a baseline of `docker version`, container inventory, and daemon config.
5. Test unit/config changes in staging.
6. Identify an emergency access path in case the Docker API fails to come up after restart.
7. Execute the approved change, then verify runtime and applications.

## 5. Socket Activation: Why Does Running `docker` After Stopping the Service Bring the Daemon Back Up?

Some systemd packages use socket activation: `docker.socket` opens the Unix socket and activates `docker.service` when a client connects.

For example, on a host supporting this model, an administrator might:

1. Stop `docker.service` while leaving `docker.socket` active.
2. Run `docker version`.
3. Connecting to the socket causes systemd to re-activate `docker.service`.

This behavior **depends on the actual unit/package**, not every platform.

### Observing the Socket Unit

```bash
systemctl status docker.socket --no-pager
systemctl is-active docker.socket
systemctl cat docker.socket
systemctl show docker.service -p TriggeredBy -p Triggers
```

With units that use socket activation, when you want to **stop it completely** during maintenance, the administrator must address both the socket and the service according to the installation's documentation. Do not simply conclude the daemon "restarted itself because of a broken restart policy."

### State-Changing Example Commands — Do Not Run in the Lab

```bash
# ILLUSTRATION ONLY inside an approved maintenance window.
sudo systemctl stop docker.service docker.socket

# When the plan allows recovery:
sudo systemctl start docker.socket
sudo systemctl start docker.service
```

**Do not run these commands on a shared or production machine without authorization and a recovery plan.** If Docker Engine is managed by Desktop/another manager, the systemd unit on the CLI host may not be the target to act on.

## 6. Docker `reload` and systemd `daemon-reload` Are Completely Different

This is a particularly common operational confusion:

```bash
sudo systemctl daemon-reload
```

This command tells **systemd to reload unit files and drop-ins**. It does not automatically tell the Docker daemon to re-read all options in `/etc/docker/daemon.json`, nor does it cause applications/containers to pick up new environment variables.

Meanwhile:

```bash
sudo systemctl reload docker.service
```

requests a **service reload** via the behavior defined by the unit. The Docker daemon can support reloading **a specific subset of settings** (typically via SIGHUP), but not every option is reloadable and not every package/unit provides `ExecReload`.

### Check Before Relying on Reload

```bash
systemctl show docker.service -p CanReload -p ExecReload
systemctl cat docker.service
```

If `CanReload=no` or the unit has no suitable reload mechanism, `systemctl reload` is not a way to apply configuration. Read the version documentation and choose a controlled maintenance restart when needed.

### Different Examples of Reload Targets

| Change | Which action reads the change? |
| --- | --- |
| Edit `docker.service` drop-in `ExecStart` or `Environment` | systemd `daemon-reload` updates the unit definition; usually requires a service restart for the process to pick up new values |
| Edit a Docker daemon option that supports reload | Supported Docker service reload via unit/daemon after validation |
| Edit a Docker daemon option that does **not** support reload | May require restarting the daemon during a maintenance window |
| Edit container `environment` in Compose | Requires recreating the service container; `systemctl reload docker` does not apply |
| Edit Dockerfile/base image | Requires rebuilding the image and rolling out/recreating the container, not reloading the daemon |

**Do not use `reload`/`restart` as a blind fix.** You must identify which file changed, which process will re-read it, and whether containers need to be recreated.

## 7. The Daemon Configuration File and How to Check It Without Breaking Services

On a standard Linux Engine installation, the Docker daemon can use:

```text
/etc/docker/daemon.json
```

An **illustrative example only**—do not overwrite the real file:

```json
{
  "log-level": "info",
  "live-restore": false
}
```

Options in this file must match the Docker version and how the daemon starts. The Docker daemon can also receive flags from the unit's `ExecStart` or other configurations.

### Viewing the Unit and Sources of Command-Line Flags

```bash
systemctl cat docker.service
systemctl show docker.service -p FragmentPath -p DropInPaths
systemctl show docker.service -p ExecStart
```

`systemctl cat` displays the original unit and systemd drop-ins. Check `-H`, `--host`, `--containerd`, `--config-file`, proxy variables, or overrides configured on the service.

### Conflicts Between Flags and `daemon.json`

A classic risk example:

- systemd `ExecStart` already sets the Docker socket via `-H fd://`.
- The administrator adds `"hosts": ["unix:///var/run/docker.sock"]` to `daemon.json`.
- Docker may refuse to start because the same directive is declared in both flags and JSON, depending on the installation.

Do not fix this by blindly deleting `ExecStart`/`docker.socket`. You need to understand socket activation, unit dependencies, and the configuration supported by the package.

### Validate Config Before Applying

On supported Docker Engine versions, you can use:

```bash
# Validate only; does not start a second daemon:
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Verify the syntax supported by your installed version:

```bash
dockerd --help
```

**Note:** Config validation helps catch some JSON/setting/flag errors, but it **does not prove** the daemon will start successfully, plugins will work, networks have sufficient permissions, or applications will be ready. Nor does it replace staging testing. If the tool reports an error due to an option that only exists in unit flags, cross-check against the actual startup configuration.

### Do Not Expose the Docker API to the Internet for "Easy Monitoring"

The Docker socket/API carries high privileges. Avoid configuring `tcp://0.0.0.0:2375` without TLS/authentication protection. If remote daemon administration is needed, use authenticated SSH/TLS solutions, network restrictions, auditing, and least privilege appropriate for the environment.

## 8. What Are Daemon Logs and Why Do They Differ from `docker logs`?

Three data sources are easily confused:

| Source | Who generates it? | When to use it? |
| --- | --- | --- |
| **Docker daemon logs** | `dockerd`, systemd unit, host logging backend | Daemon start/stop, image/network/storage/API errors, plugin/bridge |
| **Container logs** | Application stdout/stderr via Docker logging driver | Application stack traces, request logs, business errors |
| **Docker events** | Docker Engine event stream (create/start/die/oom/health_status...) | Lifecycle transition sequence and certain Engine events |
| **Containerd/runtime logs** | `containerd`, runtime/shim/system service | Container/task creation, OCI runtime failure, shim/namespace |
| **Kernel/host logs** | Kernel/system services on the host | OOM, filesystem errors, device/driver, firewall or network |
| **Gateway/database logs** | External dependent services | TLS/auth, HTTP routing, DB/queue latency or backend errors |

### An Example of Distinguishing Them

`docker run` fails before the application process is created:

```text
Error response from daemon:
failed to create task for container: ...
```

In that case, **you cannot expect `docker logs APP` to contain an app stack trace**, because the app may not have started yet. You need to inspect the API/CLI output, the daemon journal, containerd service logs, and host/kernel evidence.

Conversely, if the container started successfully but the API returns HTTP 500 due to an application logic bug, `docker logs`/APM is usually more useful than the daemon journal.

## 9. `journalctl`: How to Read Docker Daemon Logs on Linux systemd

If the Engine is managed by systemd and daemon stdout/stderr goes to journald per unit, the common approach is:

```bash
sudo journalctl -u docker.service --no-pager -n 100
```

Important flags:

| Option | Meaning | Example |
| --- | --- | --- |
| `-u docker.service` | Only the Docker unit's journal | `journalctl -u docker.service` |
| `-u containerd.service` | Add/read the containerd unit when run separately | `journalctl -u containerd.service` |
| `-b` | Limit to the **current boot** | `journalctl -u docker.service -b` |
| `-b -1` | View the previous boot **if the journal still retains that boot's data** | `journalctl -u docker.service -b -1` |
| `-n 100` | View the most recent 100 lines | `journalctl -u docker.service -n 100` |
| `--since` | Filter from a point in time | `--since "30 minutes ago"` |
| `--until` | Filter up to a point in time | `--until "2026-11-30 12:00:00"` |
| `-f` | Follow continuously until Ctrl+C | `journalctl -fu docker.service` |
| `-p warning` | Filter by journald priority level | May hide informational context lines at `info` level |
| `-o short-iso` | Display ISO timestamps for easier comparison | `journalctl -o short-iso ...` |
| `--utc` | Display times in UTC | Useful when correlating logs across multiple hosts |
| `--no-pager` | Print directly without a pager | Convenient in triage/scripts |

### Three Commands Usually Sufficient for Initial Investigation

```bash
# Docker daemon logs in the current boot:
sudo journalctl -u docker.service -b -n 150 --no-pager

# By time window near the incident:
sudo journalctl -u docker.service \
  --since "30 minutes ago" --no-pager -o short-iso

# Also read containerd service if the system is installed in this model:
sudo journalctl -u containerd.service -b -n 100 --no-pager
```

If you lack journal permissions, `sudo`/`systemd-journal` group membership and access policies depend on your organization. Do not change system log permissions yourself just to make reading easier.

### System Logs May Not Survive a Reboot

Some Linux distributions configure journald as **volatile** rather than persistent; logs from a previous boot may be gone after a restart. Log retention also depends on disk quotas, log rotation/vacuuming, forwarders, and organizational policy.

If forensic/production investigation evidence is needed, forward/collect logs into a protected logging system before losing the host. Do not delete/vacuum the journal during an incident investigation just because the disk is nearly full.

## 10. Reading the Timeline of a Docker Daemon Startup

Suppose `journalctl` outputs (illustrative, **not real logs**):

```text
10:11:02 systemd[1]: Starting Docker Application Container Engine...
10:11:03 dockerd[1234]: Starting up
10:11:03 dockerd[1234]: Loading containers: start.
10:11:04 dockerd[1234]: Loading containers: done.
10:11:04 dockerd[1234]: Daemon has completed initialization
10:11:04 dockerd[1234]: API listen on /run/docker.sock
10:11:04 systemd[1]: Started Docker Application Container Engine.
```

**Reading layer by layer:**

1. `systemd[1]` receives the request to start the unit.
2. `dockerd` begins initializing subsystems, metadata, and containers.
3. The daemon reports initialization complete and opens the API endpoint.
4. systemd marks the service as started.
5. **Nothing in this timeline proves that HTTP/DB applications inside containers are ready.** Separate healthchecks and smoke tests are required.

If the timeline stalls during `Loading containers` or shows storage/network errors, look for the **earliest log line describing the cause**, not just `Start request repeated too quickly` at the end.

### Do Not Infer "Docker Exhausted CPU Because the Logs Have Many Lines"

High log frequency may indicate retries, but you need metrics/resource/host evidence to conclude a bottleneck. The `debug` log level produces much more output than `info` even when there is no incident.

## 11. Finding the First Error Message When the Daemon Fails to Start

A failure sequence typically has two parts:

```text
dockerd: failed to start daemon: <specific cause>
systemd: docker.service: Main process exited, code=exited, status=1/FAILURE
systemd: docker.service: Failed with result 'exit-code'.
systemd: docker.service: Start request repeated too quickly.
```

The trailing systemd lines describe **the consequence of the start failure**. The real cause lies in the earlier `dockerd` or `containerd` line, which may appear many lines above.

### Ordered Reading Procedure

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b --no-pager -n 200
sudo journalctl -u containerd.service -b --no-pager -n 200
```

If you need to widen the time range:

```bash
sudo journalctl -u docker.service \
  --since "2 hours ago" --no-pager -o short-iso
```

**Do not repeatedly press restart** when the failure is deterministic, such as invalid JSON, an unmountable storage driver, or a full disk. A restart loop obscures the root cause, increases log/disk usage, and can destabilize dependencies.

## 12. Reference Table of Causes That Prevent the Daemon from Starting

| Log symptom | Hypothesis to check | Next step |
| --- | --- | --- |
| `invalid character`, JSON parse error | Invalid `daemon.json` | Validate JSON/config, review change diff |
| `the following directives are specified both as a flag and in the configuration file` | Option declared in both unit flags and JSON | Inspect `systemctl cat docker.service` and config, intentionally fix one source |
| `failed to start daemon` related to network/bridge | Bridge/VPN/firewall/iptables/nftables conflict | Inspect logs and network policy; do not flush the firewall yourself |
| `failed to create NAT chain` | Firewall backend/driver/permissions or chain policy | Check OS kernel modules and iptables/nftables configuration |
| `overlay2`/mount operation not permitted | Backing filesystem, storage driver, userns/rootless compatibility | `docker info` when API is up, host kernel/fs logs |
| `no space left on device` | Disk bytes or inodes exhausted | `df -h`, `df -i` on the daemon host |
| `permission denied` on socket/data path | Unix permissions, security module, rootless context | UID/GID/ACL/SELinux/AppArmor, socket unit |
| `failed to start containerd` | containerd service/socket/runtime incompatibility | `journalctl -u containerd.service`, package versions |
| TLS/certificate invalid or client auth error | Remote endpoint cert/time/CA mismatch | Check cert chain, access permissions, and clock |
| `start-limit-hit` / repeated too quickly | Systemd blocked restart loop after initial failure | Find the **root error** before intervening on restart rate limit |
| Docker daemon PID/socket occupied | Another daemon or duplicate unit/socket config | Observe processes/listeners; do not kill blindly |
| Driver/namespace permission errors | Kernel/runtime/cgroup/LSM changed after update | Check versions, distro support, host journal |

Exact log phrases vary by Docker version and platform; this table provides **recognition hints**, not exact character-by-character search strings.

## 13. When Docker CLI Reports It Cannot Connect to the Daemon

For example:

```text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock.
Is the docker daemon running?
```

Do not assume for certain that `dockerd` has stopped. Possibilities include:

1. The daemon genuinely is not running or failed to start.
2. The Unix socket does not exist yet, unit/socket config is broken, or the path is wrong.
3. The client is using a different context/`DOCKER_HOST` than expected.
4. The user lacks permission to access the socket.
5. A rootless daemon is running on a socket owned by another user.
6. The Docker Desktop backend has not started.
7. Remote SSH/TLS/proxy/network cannot reach the daemon.
8. Version/API compatibility or credential error in the client.

### Decision Tree

```mermaid
flowchart TD
    A["docker ps: Cannot connect"] --> B["docker context show / docker version"]
    B --> C{"Local Linux systemd endpoint?"}
    C -->|"No"| D["Check remote context, Desktop, or rootless"]
    C -->|"Yes"| E["systemctl status docker.service/docker.socket"]
    E --> F{"Service active?"}
    F -->|"No"| G["journalctl docker/containerd to find start error"]
    F -->|"Yes"| H["Socket/path/permission/client env"]
    H --> I["docker version / docker info on right endpoint"]
    G --> J["Fix cause with a plan, then verify"]
    D --> J
    I --> K["Check container lifecycle and app readiness"]
```

### Checking the Socket Without Changing Configuration

```bash
# On the Linux daemon host:
ls -l /var/run/docker.sock
systemctl status docker.socket --no-pager

# Check endpoint info on the client:
docker context show
docker version
```

`/var/run` on many Linux systems is an equivalent path/symlink to `/run`. Socket permissions are typically managed by root and the appropriate group; do not use `chmod 666` as a "quick fix."

**Access to the Docker socket is nearly equivalent to high administrative privileges on the host** in common rootful Docker setups. Adding a user to the `docker` group is not a low-risk permission grant; it must follow policy.

## 14. Daemon Is `active`, Yet Creating New Containers Fails

If `docker ps` works but `docker run` reports a runtime error, the investigation path differs from a complete loss of the daemon API.

### Choosing the Right Observation Layer

```bash
docker version
docker info
docker ps -a

sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 150 --no-pager

# On the daemon host itself:
df -h
df -i
```

If the new container has an object but the process did not start, `docker inspect CONTAINER` may contain `State.Error`, `ExitCode`, `OOMKilled`, or mount/restart metadata to help isolate the issue.

```bash
docker inspect CONTAINER \
  --format 'status={{.State.Status}} error={{.State.Error}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

Not every runtime error comes from the daemon. For example:

- App entrypoint does not exist or file is not executable.
- Architecture mismatch, `exec format error`.
- Wrong bind mount source path, or volume backend lacks permissions.
- Container lacks sufficient resources under cgroup limits.
- SELinux/AppArmor/seccomp policy denies a syscall.
- Network bridge or port binding conflict.

**Do not disable all seccomp/SELinux/AppArmor or run `--privileged` as a default solution** just to get a container to start. Find the specific policy and make a narrow adjustment.

## 15. Kernel/Host Logs: Signs Not Found in Application Logs

Docker uses kernel features: cgroups, namespaces, overlay filesystem, veth/bridge, netfilter. Many incidents leave evidence in the kernel journal.

On a Linux systemd host:

```bash
sudo journalctl -k -b --no-pager -n 150
sudo journalctl -k --since "30 minutes ago" --no-pager
```

Events you may encounter:

- OOM killer terminating a process/container.
- I/O errors, read-only filesystem, ext4/xfs/overlay warnings.
- Network link state, firewall/kernel module errors.
- Cgroup/resource controller errors or kernel denials.
- Audit/LSM denials if the system logs them per policy.

### Distinguishing OOM from a Daemon Error

A container can die from OOM while `dockerd` stays active. Check:

```bash
docker inspect CONTAINER \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} state={{.State.Status}}'
docker stats --no-stream
```

`docker stats` requires a running daemon and shows point-in-time usage, not history. Kernel logs/metrics at the time of the OOM are additional evidence. Avoid raising memory limits indefinitely just to mask a memory leak.

## 16. `docker events`: Lifecycle Event Stream Differs from Daemon Logs

`docker events` returns the event stream from Docker Engine, for example:

```bash
docker events
```

Events can relate to `create`, `start`, `die`, `stop`, `destroy`, `health_status`, `oom`, or network/volume updates depending on type and version.

### Filtering Events for a Specific Container

```bash
# Run in a separate terminal; press Ctrl+C to stop watching.
docker events --filter 'container=engine-ops-logs-lab'
```

Then from another terminal, start/stop **only the lab demo container** to generate events.

**Three limitations to remember:**

1. Events require a working Docker API; if the daemon is dead, `docker events` cannot replace `journalctl`.
2. The Engine event stream and its history lookback are limited; it is **not a permanent audit log**.
3. A `start` event proves the container was started via the API; it **does not prove the application inside is ready**.

In production environments, you need a long-term events/logs/metrics collection system with appropriate retention and access control.

## 17. `docker logs`: Reflects Only Container Output per the Logging Driver

Example:

```bash
docker logs --timestamps --tail 100 api
docker logs -f --since "10m" api
```

This is the **container process stdout/stderr** captured through the configured Docker logging driver. It is not the log file of the `dockerd` daemon.

### The Logging Driver Affects Retrievability

A Docker daemon has a default logging driver; a service/container can override it. Drivers may write locally, use `json-file`, `journald`, or send data to an external backend depending on the environment.

```bash
docker info --format 'default_logging_driver={{.LoggingDriver}}'
docker inspect CONTAINER \
  --format '{{json .HostConfig.LogConfig}}'
```

Some drivers/backends do not allow `docker logs` to read full data in the usual way, or use dual logging/local caching depending on configuration and version. If logs do not appear, check the logging driver and log collection system—**do not conclude the application is not logging**.

### Containers Using `journald` Still Do Not Merge Daemon Logs and App Logs

If the container logging driver is `journald`, container stdout/stderr can appear in the journal with distinguishing metadata. However:

- `journalctl -u docker.service` typically reads logs of the **daemon unit**, not all container logs.
- App logs may carry fields like container name/ID depending on how the driver attaches metadata.
- Engine events, unit logs, and container logs remain distinct sources.

**Do not change the logging driver on a production host just to make "`docker logs` easier to run"** without evaluating retention, performance, and the observability pipeline.

## 18. Comparing Three Timelines in an Incident

Suppose an API returns HTTP 503 and then the container restarts:

| Timestamp | Source | Example information | Question answered |
| --- | --- | --- | --- |
| 10:00:01 | Docker events | `container start` | When was the container started? |
| 10:00:03 | Container logs | `Application booting` | What is the application process doing? |
| 10:00:10 | Container health | `health_status: unhealthy` | Did the probe fail enough times? |
| 10:00:10 | Daemon journal | May have no corresponding log | Did the daemon have a management error? |
| 10:00:12 | Gateway logs | `upstream returned 503` | What error did the user actually receive? |
| 10:01:00 | Container logs | `DB connection timeout` | Business/dependency root cause |
| 10:02:00 | Events | `die` or `restart` if process lifecycle changes | Did a container process transition occur? |

**Do not map one Docker event to a single journal entry**; the sources have different scopes, and timestamps can drift when hosts lack clock synchronization.

### Time Synchronization

When correlating logs across hosts:

- Check the local timezone and UTC setting of the journal/log collector.
- Verify NTP/time synchronization between hosts.
- Record explicit deployment/change timestamps.
- Use a correlation ID/request ID if supported by the application/gateway.
- Do not infer causality solely from two log lines having timestamps within a few seconds of each other.

## 19. Rootless Docker: A User Daemon, Not a Rootful Service

With rootless Docker Engine installed in a supported way, the daemon may run under a **systemd user service**, not the system-wide `docker.service`.

Typical observation commands:

```bash
systemctl --user status docker.service --no-pager -l
systemctl --user is-active docker.service
journalctl --user -u docker.service -n 100 --no-pager
```

The socket may reside at a path like:

```text
/run/user/<UID>/docker.sock
```

and the CLI typically uses the appropriate rootless context/endpoint. Do not assume `/var/run/docker.sock` is always the socket in use.

### Operational Differences

| Configuration | Common Rootful Engine | Per-User Rootless Engine |
| --- | --- | --- |
| Service management | `sudo systemctl ... docker.service` | `systemctl --user ... docker.service` |
| Journal | `sudo journalctl -u docker.service` | `journalctl --user -u docker.service` |
| Socket | `/run/docker.sock` or equivalent path | `/run/user/<UID>/docker.sock` when configured |
| Process privilege | Daemon typically runs as root | Daemon runs as user, namespace mapping per config |
| Enable at boot | Unit/system boot policy | User session/linger policy when configured |
| Network/storage limits | Per host/daemon | May have different limits due to rootless mode |

Rootless does not mean "no need to patch the kernel/daemon" and does not eliminate the need for log/backup management. It reduces certain privileges, but you still must control users, namespaces, and host connections.

### Do Not Use `sudo systemctl restart docker` to Control a User's Rootless Daemon

That command may affect **a different rootful daemon**, or find no unit at all. Check the context/socket and run `systemctl --user` under the exact account owning the daemon.

If a rootless service needs to run when the user is not logged in, systemd **linger** may be involved; this is a system policy requiring proper authorization/approval, not something to enable automatically for every user.

## 20. Docker Desktop: No Default systemd Service on the CLI Host

Docker Desktop on Windows/macOS typically runs Docker Engine inside a backend/VM with its own management mechanism. You cannot assume:

```bash
sudo systemctl restart docker
```

on a Windows/macOS host will control the Docker Desktop Linux Engine.

When troubleshooting:

1. Determine whether Docker Desktop is running or the backend is stopped.
2. Check Docker Desktop version, Docker context, and Engine client/server.
3. Use the **Troubleshoot / diagnostics / log collection** UI for your Desktop version.
4. Read release notes and check related WSL/VM/file sharing/proxy/VPN components.
5. Verify images, containers, and volumes before choosing any reset operation.

**Reset to factory defaults** or Desktop data-wipe actions can destroy resources. Do not use them as a first step when `docker ps` loses connection.

### Docker Engine on Windows Server Is a Different Case

Windows Server can run Docker Engine/Windows container runtime as a Windows service with its corresponding logging backend. The workflow differs from `systemctl` on Linux; use Windows service management tools and Event Viewer/Windows Event Log per installation. Do not apply this lesson's systemd instructions verbatim as a recipe for Windows Server.

## 21. Docker Daemon Without systemd: Check the Right Service Manager

Some environments use OpenRC, SysV init, supervisord, or a custom process manager, such as on certain Linux distributions.

In those cases:

- `systemctl` may not exist or may not manage the Docker daemon.
- Logs may live in syslog, host log files, centralized logging, or process manager output.
- Daemon configuration may use different flags/files than the Linux Docker CE systemd package.
- Do not start a **second `dockerd`** via shell on a host that already has a daemon just because `docker.service` is missing.

### Why Is `dockerd -D` Not a Safe Log-Viewing Command?

`dockerd -D` runs the Docker daemon in debug/foreground mode in certain development/diagnostic scenarios; if run directly on a host with an active daemon, it can contend over the socket, network, storage directory, or managed resources.

To **view logs of the current daemon**, read output from the **process manager managing it**. Only run a separate debug daemon in an isolated environment with distinct sockets/data dirs when you have a clear plan.

## 22. Log Volume Depends on Log Level and Retention

The daemon supports logging levels depending on configuration/version. The `debug` level generally produces many more lines than `info`, which is useful for deep diagnosis but carries risks:

- Large log volume consuming disk or journal quota.
- Containing metadata about registries, networks, requests/paths, or sensitive details.
- Increasing noise, making the root error harder to spot.
- Increasing collection/logging pipeline costs.
- Without retention limits, pushing the host into disk pressure.

### How to Handle Short-Term Debugging Needs

1. Confirm the error is hard to reproduce and why `info`/`warning` is insufficient.
2. Choose staging or a lower-risk node first.
3. Know whether your Docker daemon/version supports reloading the log level; verify beforehand.
4. Timebox enabling debug, restrict who can read logs, and protect secrets.
5. Collect data, restore the standard level, and document findings.
6. Check disk/journal usage and retention.

Do not edit `daemon.json` to enable debug permanently and restart production uncontrollably.

### Viewing Journal Usage Read-Only

```bash
journalctl --disk-usage
df -h
df -i
docker system df -v
```

`journalctl --disk-usage` only accounts for journals managed by journald, not total Docker image layers, volumes, container logs, and bind mounts. Likewise, `docker system df -v` does not cover every byte from host-side journald, bind mounts, or external storage. You must look at both sides.

## 23. Log Security: Logs Are Both Evidence and Sensitive Data

Daemon/kernel/container logs can contain:

- Hostnames, paths, image repositories, network topology, service labels.
- Traces of registry endpoints, image tags/digests, and request metadata.
- TLS/credential/auth errors, command or environment details if software logs improperly.
- Business data in application stdout/stderr.
- User/session details or PII in request logs.

**Principles:**

- Grant read access to host journals and the Docker socket only to those who truly need it.
- Do not post unfiltered `docker info`, `journalctl`, or `docker inspect` output to public issues.
- Redact secrets while preserving necessary timestamps, error codes, versions, and correlation IDs.
- Configure retention/rotation and log forwarding per data policies.
- Protect log integrity when used for audit/incident response.
- Do not delete journals or reset the Docker data store before collecting critical evidence.
- When sharing stack traces, strip tokens, session cookies, private keys, and database URLs containing passwords.

### The `docker` Group Is Not a Harmless Log-Viewing Permission

A user authorized to call the rootful Docker API on a host can typically create containers with very powerful mounts/privileges. Do not expand the `docker` group to everyone just to read daemon logs; grant **separate** journal read access per policy and use an observability system instead of host administrative privileges.

## 24. Safe Lab: Correlating Container Logs, Docker Events, and Daemon Journal

This lab **does not require modifying units**, enabling debug, changing `daemon.json`, or restarting a real daemon. It creates only **a single test Alpine container** and observes three log sources.

Requirements: a working Docker Engine or Docker Desktop, permission to pull `alpine:3.21` if not already present, and permission to create a demo container in the right daemon context. For the `journalctl` part, run it only if you are actually on a **Linux host using systemd** and have journal read access; otherwise refer to the Desktop/rootless guidance above.

**Safety:** The name `engine-ops-logs-lab` must not belong to another container. If it already exists, do not delete or replace it; pick a new demo name and substitute it consistently across commands.

### 24.1. Identify Endpoint and Status (Read-Only)

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
docker ps --filter name=engine-ops-logs-lab
```

If `docker version` cannot connect to the daemon, **do not run the lab**; diagnose per Section 13.

### 24.2. Run a Container That Only Prints Logs

```bash
docker run -d \
  --name engine-ops-logs-lab \
  --label training.scope=engine-log-lab \
  --network none \
  alpine:3.21 \
  sh -c 'echo "APP_STDOUT: demo started"; echo "APP_STDERR: demo sample" >&2; sleep 900'
```

The container simply prints two lines and sleeps temporarily. It publishes no ports, mounts no host paths, has no volumes, and needs no extra capabilities. `--network none` avoids unnecessary outbound connections; the initial image pull is performed by the daemon and may require network access.

### 24.3. View Container stdout/stderr

```bash
docker logs --timestamps --tail 50 engine-ops-logs-lab

docker inspect engine-ops-logs-lab \
  --format 'id={{.Id}} image={{.Image}} status={{.State.Status}}'
```

Illustrative log output:

```text
2026-11-30T09:00:00.000000000Z APP_STDOUT: demo started
2026-11-30T09:00:00.000000000Z APP_STDERR: demo sample
```

Actual timestamps will vary. This is the output of the `sh` command **inside the container**, not `dockerd` reporting socket status.

### 24.4. View Daemon Journal If on a Linux systemd Host

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 80 --no-pager
sudo journalctl -u containerd.service -b -n 60 --no-pager
```

You may see daemon/service events distinct from the two `APP_STDOUT` and `APP_STDERR` lines.

**There is no guarantee** that normal container creation will emit a separate daemon journal line: log levels and how the Engine records data can differ. The goal is **knowing how to read the right source**, not forcing a fixed string match.

If running Docker Desktop or a remote daemon, `journalctl` on the CLI laptop is not the right journal source; skip this part or access server-side logs through an authorized channel.

### 24.5. Watch Events While Stopping and Starting Only the Demo Container

In the first terminal:

```bash
docker events --filter 'container=engine-ops-logs-lab'
```

Keep this terminal open during the test, and press **Ctrl+C** when finished.

In the second terminal, after confirming `engine-ops-logs-lab` is indeed the demo container:

```bash
docker stop engine-ops-logs-lab
docker start engine-ops-logs-lab

docker ps --filter name=engine-ops-logs-lab
docker logs --tail 10 engine-ops-logs-lab
```

The events terminal typically shows `stop`, `start`, and related events depending on version. The container may reprint the `APP_STDOUT` line when the process restarts. Event counts/order and output depend on Engine/platform.

**What this demonstrates:** `docker events` reflects the container lifecycle; `docker logs` reflects app stdout/stderr; the journal reflects unit/daemon activity. The three sources **do not replace one another**.

### 24.6. Clean Up Only the Lab Object

After confirming the ID/label belongs to the lab and the log data is no longer needed:

```bash
docker inspect engine-ops-logs-lab \
  --format '{{index .Config.Labels "training.scope"}}'

# Remove only the demo container once the label is confirmed as engine-log-lab:
docker rm -f engine-ops-logs-lab
```

Do not run `docker system prune` or `docker volume prune`. Since the demo has no named volumes, removing the container does not affect other projects' data volumes.

## 25. Sample Incident A: Daemon Fails After Editing Configuration

Suppose an engineer edits `/etc/docker/daemon.json`, and then the Docker API loses connection. The goal is to **diagnose the cause before retrying**.

### Symptoms

```text
docker ps
→ Cannot connect to Docker daemon ...

systemctl status docker.service
→ failed / exit-code
```

### Collecting Evidence

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 200 --no-pager
systemctl cat docker.service
```

If the journal shows invalid JSON or duplicate directives:

1. Compare the most recent changes to `daemon.json` and unit drop-ins.
2. Check the config using the installed version's validator.
3. Evaluate whether systemd `ExecStart` is supplying the same option.
4. Restore a **verified config**, rather than deleting the entire daemon configuration.
5. Restart/reload only per plan and verify the API after the change.

**Do not fix this by deleting `/var/lib/docker`.** The image store, container metadata, and volumes are data assets; a JSON syntax error does not require wiping the entire Docker data root.

## 26. Sample Incident B: Kernel Upgrade, Daemon Active but Containers Fail to Start

After an OS/kernel update, `systemctl is-active docker` reports `active`, yet container starts fail with overlay/cgroup or OCI runtime errors.

### Isolation Procedure

```bash
# On the Linux daemon host:
uname -r
cat /etc/os-release
systemctl status docker.service --no-pager

# Via the right Docker context:
docker version
docker info
docker ps -a

# On the daemon host:
sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 150 --no-pager
sudo journalctl -k -b -n 150 --no-pager
```

Cross-check:

- Whether the booted kernel matches the expected kernel/package after maintenance.
- Docker Engine/containerd/runc versions and compatibility.
- Storage driver/backing filesystem.
- Cgroup version/controllers.
- Security module denials or mount permissions.
- Ability to roll back from a host snapshot/previous kernel per runbook.

**Do not switch all containers to `--privileged`** just to bypass an uninvestigated cgroup/namespace error. That grants broad privileges without guaranteeing the root cause is resolved.

## 27. Sample Incident C: Docker Daemon Running, but Disk or Journal Is Full

When the host disk is nearly full, Docker may fail to write metadata/container writable layers/logs or pull new images. Large journals can also consume significant host space.

### Observe Before Cleaning

```bash
df -h
df -i
journalctl --disk-usage
docker system df -v
docker ps --size
```

Compare:

- `df -h`: filesystem capacity.
- `df -i`: inode usage, helping detect **free bytes remaining but inodes exhausted**.
- `journalctl --disk-usage`: host-side journal usage.
- `docker system df -v`: images/containers/volumes/build cache per the Engine.
- `docker ps --size`: writable layer/container size per the Engine, **excluding all volumes or logging backends**.

### Protect Evidence and Data

Do not impulsively run:

```text
rm -rf /var/lib/docker
docker system prune --all --volumes
journalctl --vacuum-time=1s
truncate -s 0 /var/log/...
```

on a system under investigation. Those actions can destroy data, backup/log evidence, or break image rollback. Identify the consumer, retention policy, owner, and impact before cleaning up any specific object.

When log rotation is needed for applications, prefer configuring the logging driver and retention at container creation; changing the daemon's default logging config **does not retroactively apply to all previously created containers**. Check the driver policy and roll out containers properly.

## 28. Preparing Controlled Daemon Maintenance

A proactive change such as upgrading Docker Engine, updating daemon config, or rebooting the host requires multi-layer verification.

```mermaid
flowchart TD
    A["Approved change request"] --> B["Inventory daemon/containers/volumes"]
    B --> C["Backup + restore plan + maintenance window"]
    C --> D["Staging validation / compatibility"]
    D --> E["Drain traffic if possible"]
    E --> F["Stop/reload/restart/update per plan"]
    F --> G["Docker service + API + runtime checks"]
    G --> H["Health, logs, network, storage, smoke tests"]
    H --> I{"Criteria met?"}
    I -->|"Yes"| J["Restore traffic + monitor"]
    I -->|"No"| K["Collect evidence + recovery/rollback"]
```

### Before the Change

- Confirm the **exact Docker context and daemon host**.
- Check Engine, OS/kernel, containerd/runc, Compose/Buildx versions.
- List critical containers, restart policies, healthchecks, volumes, and networks.
- Verify backups of critical data and restore capability.
- Read Docker/OS release notes and config compatibility.
- Check disk/inode headroom for images, logs, and temporary files.
- Lock in the maintenance window, notify service owners, and monitor SLOs.
- With multiple nodes, drain traffic and update one failure domain at a time.
- Document whether to use live-restore based on **actual supported conditions**.

### After the Change

```bash
# On the Linux systemd daemon host:
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 100 --no-pager

# Via the daemon's right context:
docker version
docker info
docker ps -a
```

Then verify:

1. A test container can be started on the new runtime.
2. App services are in the right state with normal mounts/volumes/ports/DNS.
3. Health/readiness and business smoke tests pass.
4. Images/digests, configs, and secrets match the release target.
5. No new errors appear in kernel/containerd/daemon journals.
6. Logging/metrics/alerts and disk utilization are normal.
7. A rollback/recovery path exists if regression occurs after restoring traffic.

**Do not declare maintenance successful just because `docker version` prints the new version number.** You must verify that the application can actually serve traffic and that data is intact.

## 29. `live-restore` Does Not Guarantee Disruption-Free Daemon Restarts

Docker provides the **live restore** option to keep certain standalone container processes running while the daemon becomes unavailable, subject to supported versions and conditions.

Reference example:

```json
{
  "live-restore": true
}
```

However:

- It does not protect against a **host reboot or kernel reboot**.
- It is not guaranteed to work across all incompatible daemon upgrades.
- It does not replace load balancing, readiness probes, or multi-host failover.
- Creating or managing new containers will not work normally until the daemon returns.
- If the daemon stops reading stdout/stderr for too long, log buffers can fill up and affect processes writing logs.
- Differences exist between standalone containers and Swarm-managed services.

Therefore, **test in staging** with your exact Docker version; do not treat `live-restore` as a zero-downtime promise to skip maintenance windows/backups.

## 30. CI/CD and Automation: Safe Status Reads, Conditional Changes

Some automation jobs need to know which daemon is running and its health. Do not use automated `systemctl restart docker` loops when the API is slow; they can trigger cascading outages.

### Safer Checks During Investigation

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} driver={{.Driver}}'
docker ps --format '{{.Names}} {{.Status}}'
```

If results show the daemon is down, the pipeline should:

1. Separate endpoint/context/auth/network errors from daemon failures.
2. Collect events/status or send appropriate alerts; if the API is down, use a host journal agent/monitor.
3. Never auto-reset `daemon.json` or delete volumes.
4. Separate service health checks from business application checks.
5. Perform remediation/restart only when backed by a runbook, owner, retry limit, and safety conditions.

### Do Not Place the Docker Socket Inside Every CI Container

Mounting `/var/run/docker.sock` into a build/test container grants high privileges over the host daemon. If a pipeline needs to build images, consider isolated builders, dedicated runners, rootless/remote build services, or privilege-controlled alternatives.

**Auditing daemon changes** should record who applied the config/update, before/after versions, log evidence, and post-rollout results.

## 31. Symptom-Based Diagnostic Matrix

| Symptom | Check first | Hypothesis group | Action direction |
| --- | --- | --- | --- |
| `docker ps` reports Cannot connect | Context/client + host `systemctl`/journal | Daemon stopped, socket, permissions, remote endpoint | Verify right daemon, read startup errors |
| `systemctl active` but CLI cannot connect | Socket/context/TLS/client metadata | Different context, socket access, API endpoint | Check `docker version`/endpoint |
| Docker daemon crashes at start | `journalctl -u docker.service` | JSON config, duplicate flags, disk, runtime | Read root error, validate config |
| `Start request repeated too quickly` | Preceding journal lines | Repeated startup failures, systemd rate limiting | Fix root cause before restarting |
| `docker run` fails to create container | CLI output + daemon/containerd journal | OCI runtime, mount, network, cgroup | Inspect container state, host kernel |
| API container HTTP 500 | `docker logs`, APM, gateway logs | App logic, dependency | Debug application; do not restart daemon blindly |
| Container unhealthy yet running | `docker inspect .State.Health` | Probe, startup, dependency | Check readiness/liveness contract |
| Container OOMKilled | `docker inspect` + kernel journal | Memory limit/host pressure | Resource profiling and tuning |
| Container `docker logs` empty | `HostConfig.LogConfig`/logging backend | Driver, collector, app not writing stdout | Check the right log pipeline |
| `journalctl -u docker` lacks `APP_LOG` lines | Daemon/unit journal is not app stdout | Looking at the wrong source | Use `docker logs`/container logging backend |
| Container starts then dies | `docker events` + `docker logs` | Entrypoint exit/crash | Inspect exit code and app errors |
| Daemon restarts after `docker stop` | `docker.socket`/unit triggers | Socket activation | Check socket/service scope |
| Edited `daemon.json` not applied | Reload support/daemon restart | Change not yet read by daemon | Check `CanReload` and maintenance plan |
| Still old config after `systemctl daemon-reload` | Unit reload vs daemon reload | Wrong target | Identify config and apply at the right layer |
| No `docker.service` on laptop | Desktop/rootless/remote/non-systemd | Wrong platform/host | Use the right backend/service manager |
| Container does not come up after kernel reboot | Host/kernel/daemon journal | Service enablement/restart policy/mounts | Verify boot + storage/network |
| Docker pull/build TLS/DNS errors | Daemon logs + network/proxy/cert | Host proxy, CA, registry auth | Test from the right daemon endpoint |
| Disk full despite small `docker system df` | Host journal, bind mounts, filesystem, inodes | Logger/disk consumers outside Docker accounting | `df`/`journalctl --disk-usage` |
| Port publishing failure | Daemon journal + host listener/firewall | Host port conflict, rootless network policy | Choose right port/network; do not flush firewall |
| Rootless Docker has no logs in system journal | `journalctl --user` | Per-user service | Read the right user unit |
| New Docker context shows old volumes "missing" | Context + volume inventory | Using a different daemon/backend | Do not create a new volume and assume data loss |
| Journal grows rapidly after enabling debug | Daemon log level/journal usage | High log verbosity | Timebox debug, enforce rotation policy |

## 32. Exercises and Self-Check Questions

**Exercise 1 – Client and server.** `docker version` displays the `Client` section but no `Server` and reports `Cannot connect`. Can you conclude all containers have stopped? What are the next three checks?

**Exercise 2 – Systemd state.** `systemctl is-enabled docker.service` returns `enabled` while `is-active` returns `inactive`. How do the meanings of these two results differ?

**Exercise 3 – Socket activation.** You stop `docker.service`, but running `docker version` afterward brings the daemon back up. What mechanism could cause this, and which unit should you inspect?

**Exercise 4 – Reload.** An operator edits `ExecStart` via a drop-in, runs `systemctl daemon-reload`, and concludes the daemon is now using the new flags. Where is this reasoning wrong? What are the verification steps?

**Exercise 5 – Container logs vs. daemon journal.** The API process prints a stack trace from a database timeout. `journalctl -u docker.service` has no stack trace. Where should you look and why?

**Exercise 6 – Daemon failed.** The last log line says `Start request repeated too quickly`. Should you just run `systemctl reset-failed docker` and keep restarting? Which line must you find first?

**Exercise 7 – JSON config.** The Docker service fails to start after adding `hosts` to `daemon.json`. `systemctl cat docker.service` shows `-H fd://`. Why might this conflict?

**Exercise 8 – Rootless.** User A runs rootless Docker, yet an admin runs `sudo journalctl -u docker.service` and sees no errors. What checks would you use for the right user service?

**Exercise 9 – Docker Desktop.** On a Windows laptop running Docker Desktop, `systemctl status docker` does not work. Which components should you identify before resetting the backend?

**Exercise 10 – Event stream.** A container `start`s and then `die`s after two seconds. What respective questions do `docker events` and `docker logs` answer?

**Exercise 11 – Daemon API healthy but `run` fails.** `docker ps` works, while `docker run` returns `OCI runtime create failed`. Which logs and metadata should you collect before trying to disable seccomp?

**Exercise 12 – Kernel OOM.** A container exits with code 137. Can you conclude for certain it was an OOM? Which `docker inspect` field and log source should you use to verify?

**Exercise 13 – Remote context.** The CLI on machine A uses a context pointing to host B. `journalctl -u docker.service` on A shows none of B's errors. Why, and how do you collect the right logs?

**Exercise 14 – Disk full.** `docker system df -v` shows a small image store, yet `df -h` reports the filesystem is nearly full. Name at least four data sources that may fall outside that report.

**Exercise 15 – Maintenance.** You need to upgrade Docker Engine on a host running an API and DB. Why is an unapproved daemon restart risky? List at least six pre/post conditions to verify.

**Exercise 16 – Live restore.** Does `live-restore=true` keep containers running across a host reboot and across every major Engine upgrade? What limits must be checked?

**Exercise 17 – Security.** A staff member proposes `chmod 666 /var/run/docker.sock` so everyone can read daemon logs. Why is this dangerous, and what lower-privilege alternative exists?

**Exercise 18 – Lab.** In the lab, `docker logs engine-ops-logs-lab` shows `APP_STDOUT`, while `journalctl -u docker` does not have that line. Is this a Docker bug? Explain.

### Answer Key

1. No. The daemon API/context/permissions may be failing while container processes still exist. Check context/endpoint, unit/socket if on the right Linux host, and daemon/containerd journals.
2. `enabled` describes the unit's auto-start policy; `inactive` describes the current running state.
3. `docker.socket` with socket activation; inspect `systemctl status/cat docker.socket` and the relevant `TriggeredBy`/`Triggers` properties.
4. `daemon-reload` only tells systemd to re-read unit definitions; the running process does not automatically change flags. Check `systemctl show ExecStart` and the daemon runtime, then apply a restart per the maintenance plan if needed.
5. `docker logs API` or the container logging backend/APM; the daemon journal reflects `dockerd`, not application stdout/stderr by default.
6. No. Find the initial `dockerd`/`containerd` error (JSON, flags, storage, network...) and fix it first. Rate limiting is a consequence of startup failures.
7. The same host listening option may be declared in both flags and JSON; Docker rejects the conflict. Resolve it according to the actual socket activation/unit configuration.
8. `systemctl --user status docker.service` and `journalctl --user -u docker.service` under the right user; confirm socket/context.
9. Desktop/backend VM/WSL, Docker context, Client/Server, diagnostics/logs, and volume state before any reset.
10. Events show the create/start/die timeline; container logs show what the app printed and what errors occurred.
11. Daemon/containerd service journals, `docker inspect .State.Error`, host/kernel journal, mounts/cgroup/LSM versions; do not disable security controls while unclear.
12. No. 137 can result from SIGKILL for many reasons; check `.State.OOMKilled`, kernel OOM logs, and metrics/history.
13. `journalctl` runs locally on A while the daemon is on B; access host B via an authorized administrative channel or centralized logging.
14. Host journald, bind mounts, external storage, container logs on backends not fully accounted for, other host files, inode exhaustion.
15. Requires backup/restore, inventory, readiness, maintenance window, on-call owner, compatibility, capacity, and rollback; afterward verify Engine API, runtime, network, mounts, app health, and data consistency.
16. No. A reboot stops processes; version/config/logging constraints limit live-restore, and it does not provide multi-host HA.
17. The Docker socket carries high privileges; instead of opening the socket to everyone, use restricted journal read access, observability tooling, and policy-based access control.
18. No. Those two lines belong to container stdout/stderr and are read via `docker logs`/the container backend; the daemon journal is not the container log stream.

## References

- [Docker Docs – Docker daemon overview](https://docs.docker.com/engine/daemon/): `dockerd`, configuration, and operating Docker Engine.
- [Docker Docs – Daemon configuration file](https://docs.docker.com/engine/daemon/): config file, flags, and validation by version.
- [Docker Docs – Docker daemon logs](https://docs.docker.com/engine/daemon/logs/): daemon log sources by platform.
- [Docker Docs – Configure the daemon to use a proxy](https://docs.docker.com/engine/daemon/proxy/): Docker daemon proxy configuration and systemd drop-in examples.
- [Docker Docs – Start the Docker daemon](https://docs.docker.com/engine/daemon/start/): starting Docker Engine via the OS service manager.
- [Docker Docs – Docker rootless mode](https://docs.docker.com/engine/security/rootless/): user service, socket, and rootless Engine limitations.
- [Docker Docs – Docker logging drivers](https://docs.docker.com/engine/logging/configure/): container stdout/stderr and logging drivers.
- [Docker CLI – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): `docker logs`, timestamps, and follow mode.
- [Docker CLI – docker system events](https://docs.docker.com/reference/cli/docker/system/events/): Engine event stream and filters.
- [Docker Docs – Live restore](https://docs.docker.com/engine/daemon/live-restore/): keeping containers running when the daemon is unavailable and its limitations.
- [Docker Docs – Docker context](https://docs.docker.com/engine/manage-resources/contexts/): selecting the daemon endpoint when running Docker CLI.
- [systemd manual – systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): unit status, enable, start/stop, reload, and daemon-reload.
- [systemd manual – journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): filtering and reading logs by unit, boot, time, and priority.

## Conclusion

**Managing the Docker daemon means managing a host service, not merely restarting containers.** On Linux systemd, `docker.service` and sometimes `docker.socket`/`containerd.service` determine the Engine's state; `systemctl start/stop/restart/reload` has different effects from `systemctl daemon-reload`. On rootless, Desktop, and remote daemons, the service manager/socket/log backend may differ, so the first step is always **identifying the right context and host**.

When an incident occurs, look at the right source of evidence: **`journalctl -u docker.service` for the daemon**, **`journalctl -u containerd.service` for the runtime service**, **`docker logs` for application stdout/stderr**, **`docker events` for lifecycle**, and the **kernel/host journal** for OOM/filesystem/network issues. Find the root error before restarting, and never loosen Docker socket permissions or wipe the Docker data root as an instinctive fix.

For every daemon/config change, apply a maintenance window, a backup/restore plan, compatibility checks, health/readiness verification, log retention, and post-change service verification. Knowing how to read host-side logs alongside controlled administrative procedures is the foundation for operating Docker Engine safely, minimizing downtime, and diagnosing failures that container logs alone cannot explain.
