# Live Restore Capabilities and Limits During Daemon Interruptions

A containerized API does not necessarily have to stop just because the Docker Engine daemon (`dockerd`) receives a patch, crashes, or restarts. Docker provides the **live restore** option (`live-restore`) to **keep standalone running containers alive while the Docker daemon is temporarily unavailable**, then attempt to reconnect and resume managing them when the daemon returns. However, **a living process does not automatically mean the service remains available**, nor does it mean `docker` CLI commands will work during the daemon outage.

This lesson belongs to the **Docker Engine Operations** chapter within module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` covering Docker Engine architecture, images, containers, networks, volumes, BuildKit, Compose, resource controls, and deployment security. Its direct focus is **live restore capabilities and limits during daemon interruptions**: distinguishing daemon/host/container layers, enabling and verifying the setting, conditions for daemon reconnection, networking and logging risks, controlled interruption testing, recovery runbooks, and application operational strategies.

**Learning objectives:** After this lesson, you can explain why containers can continue running while `docker ps` fails; distinguish `live-restore` from `restart: always/unless-stopped`, container healthchecks, and host reboots; identify support constraints across platforms, upgrades, and daemon settings; recognize **FIFO log buffer exhaustion**, Docker API loss, and network/input disruption risks; design a test observing process continuity independently of the daemon; and decide when to require maintenance windows/HA/backups instead of relying on one flag.

> **Safety scope:** Standard observation steps and container labs can run on an authorized Docker Engine. **Never stop or restart the Docker daemon on someone else's machine, a shared CI runner, or production just to "test" live restore.** The daemon-interruption exercise is an **optional lab** meant solely for a private Docker Engine VM/host with admin privileges, out-of-band console access, and a recovery plan. Modifying a daemon is not required to complete the lesson.

## 1. The Docker Daemon Differs from Container Processes

On Linux Docker Engine, the `docker` CLI talks to the Docker daemon via the Docker API; the daemon manages images, networks, volumes, and container lifecycles. Containers are launched by the runtime stack using Linux processes and appropriate runtime/shim mechanisms. Once a container is running, **application code is not continuously executed as a function inside `dockerd`**; the container runs its own process and can often keep running even if the Docker daemon process dies, **provided the runtime, kernel, host, mounts, and supporting components remain intact**.

```mermaid
flowchart TB
    CLI["Docker CLI / Compose / SDK"] --> API["Docker Engine API socket"]
    API --> DAEMON["dockerd (management plane)"]
    DAEMON --> RUNTIME["containerd / runtime shim"]
    RUNTIME --> A["Container A: app PID 1"]
    RUNTIME --> B["Container B: worker PID 1"]
    RUNTIME --> C["Container C: database PID 1"]
    HOST["Linux host kernel / cgroups / namespaces"] -.-> RUNTIME
    HOST -.-> A
    HOST -.-> B
    HOST -.-> C
```

**Key distinction:** The Docker daemon is a core part of the **management plane**; container PID 1 is the **workload process**; external clients, networks, and storage systems form the **serving plane**. Live restore does not turn all of these layers into a single fault-proof unit.

### 1.1. Four Questions During a Daemon Interruption

1. **Is container PID 1 still alive?** Possibly yes when live restore is active; requires non-CLI evidence while the API is unresponsive.
2. **Does the app keep serving business requests?** Only while its process, dependencies, network, volumes, and resources stay healthy.
3. **Does the Docker API respond?** While the daemon is stopped/unreachable, `docker ps/inspect/exec/logs/start/stop` normally fail.
4. **Can the new daemon reattach and manage old containers?** Depends on versions, state, network/storage drivers, and daemon options; never guaranteed in every case.

### 1.2. An Easy-to-Confuse Example

```text
Before interruption:
  dockerd: UP
  Container PID 1: UP
  Docker CLI: works
  HTTP endpoint: works

During dockerd interruption (live restore active):
  dockerd: DOWN
  Container PID 1: MAY STAY UP
  Docker CLI/API: UNAVAILABLE
  HTTP endpoint: MAY CONTINUE, NOT GUARANTEED

After daemon recovers and reconnects cleanly:
  dockerd: UP
  Container PID 1: if alive, still the old instance
  Docker CLI/API: works again
  HTTP endpoint: verify directly
```

A successful `curl` while the daemon is unresponsive proves **the application and measured network path still serve traffic**, not that every container or host dependency is healthy.

## 2. What Does Live Restore Do—and What Does It NOT Do?

Docker Docs define **live restore** as an option keeping **running standalone containers** alive when the Docker daemon becomes unavailable, reducing disruption during daemon crashes, maintenance, or compatible daemon patch upgrades.

| Capability | Provided by live restore? | Explanation |
| --- | --- | --- |
| Keep running containers alive during brief `dockerd` downtime | **Possible**, when enabled and runtime/host conditions fit | Primary purpose |
| Use Docker CLI to manage containers while daemon is down | **No** | API socket cannot serve requests |
| Recreate/restart a container if the app process dies | **No** | Requires restart policy/monitor/orchestrator |
| Auto-start containers after a host reboot | **Not via live restore** | Host/VM reboot stops processes; uses restart policies/recovery |
| Guarantee zero HTTP/TCP traffic drops | **No** | Networking, forwarding, and input can still be disrupted |
| Guarantee zero log loss or zero log blocking | **No** | FIFO buffer/log path is bounded |
| Guarantee compatibility across all daemon upgrades | **No** | Docker Docs support **patch releases** under conditions |
| Keep all daemon objects manageable normally | **No** | Control plane is down while daemon is down |
| Protect named volume data during daemon outage | **Not its job** | Volumes have independent lifecycles/backing stores; not backups |
| Manage Swarm service tasks under live restore | **No** | Swarm uses its own mechanism |
| Create multi-host HA automatically | **No** | One host remains one failure domain |

**Guiding rule:** live restore lets **certain workloads avoid restarting** when the daemon blips; it **never turns Docker Engine into a high-availability platform** or replaces external application monitoring.

## 3. Distinguishing Live Restore, Restart Policy, and Healthcheck

These three mechanisms often appear side by side yet address **three different types of events**.

### 3.1. Live Restore Is a Daemon-Level Configuration

```json
{
  "live-restore": true
}
```

When the daemon becomes temporarily unavailable, already-running containers can stay alive. This setting does not instruct Docker to start a new container if PID 1 exits on its own.

### 3.2. Restart Policy Is a Container-Level Configuration

```bash
docker run -d --name demo-worker \
  --restart unless-stopped \
  alpine:3.23 sh -c 'while :; do sleep 60; done'
```

The example uses `demo-worker`; **do not run on a daemon with an existing container of the same name**. `--restart unless-stopped` tells Docker to restart the workload if the container exits while the daemon enforces policies and conditions match; it never prevents the process from dying in the first place. Docker docs also specify rules for manual stops and short-lived startup failures.

### 3.3. Healthcheck Measures Application Condition

```yaml
services:
  web:
    image: example/web:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
```

This is a **configuration example**, not a runnable manifest without a real image/`curl`. Healthchecks require the test command to exist inside the image. Health status reports observed condition; on standard Docker Engine, **becoming `unhealthy` does not trigger automatic restarts via restart policy**. When the daemon stops, Engine healthcheck scheduling itself stops acting as a reliable observer; external monitoring is essential.

### 3.4. Incident Tool Selection Matrix

| Incident | Live restore | Restart policy | Healthcheck | What else is needed |
| --- | --- | --- | --- | --- |
| `dockerd` restarts, host stays up | Helps keep existing PID alive | Applies if container needs restart post-recovery | Resumes once daemon manages container | Probes outside the daemon |
| App PID 1 crashes | Does not prevent crash | May restart per policy | May lack process to check | Logs, backoff, root cause |
| App hangs yet PID 1 remains | No | Does not restart just for `unhealthy` | Can report `unhealthy` if check catches hang | Watchdog/orchestrator or process recovery |
| Host reboot / power failure | Does not survive reboot | May start container once Engine boots per policy | Re-check after start | Multi-host HA, restore, monitoring |
| Broken network path | Does not fix networking | Restart may not solve it | Can detect failed connectivity | Network troubleshooting, routing, ingress |
| Daemon fails to reconnect old container | Not guaranteed | Cannot fix state mismatches | API lacks accurate state | Controlled reattach/recovery runbook |
| Disk/volume full or corrupt | No | Does not protect data | May detect partial failure | Storage monitoring, backups, remediation |

**Never check "enable both live restore and `restart: always`" and consider HA solved.** They assist in narrow scenarios yet never replace network, storage, and application resilience.

## 4. Scenario Matrix: Daemon, containerd, Host, and Orchestrator

| Scenario | What stays alive? | How much does live restore help? |
| --- | --- | --- |
| Brief `dockerd` process crash | Host/kernel/runtime shims stay | Can keep running standalone containers alive |
| Planned `dockerd` stop/start | Depends on service manager and runtime components | Reduces downtime if config/conditions match |
| Reload `dockerd` config (`SIGHUP`) | Daemon stays running per option | No daemon interruption for supported reload options |
| Compatible Docker Engine patch upgrade | Host/runtime and metadata remain consistent | Can keep containers alive and reconnect post-upgrade |
| **Major** upgrade or skipping many releases | Daemon/runtime/metadata may be incompatible | **Reconnect not guaranteed** |
| Changing bridge IP or graph-storage driver on restart | Network/storage state changed | Live restore **may fail to restore management** |
| Linux host reboot / power-off | Kernel and all processes stop | **Cannot keep PIDs alive across reboot** |
| Docker Desktop backend VM restart | Linux VM/containers may stop | Never rely on live restore across VM reboots |
| OOM killer kills app process | Container process is gone | Cannot revive a dead process |
| OOM killer kills daemon while runtime/app remain | Containers may survive, yet host is out of RAM | Chance to keep workload, **does not fix OOM** |
| `containerd`/runtime shim, mount, or network stopped | Components needed to run/manage workload are gone | Continuation or reconnect not guaranteed |
| Swarm manager loses quorum | Swarm tasks follow orchestration rules | Live restore **does not apply to Swarm services** |

### 4.1. Swarm Services Are Not Standalone Containers

Docker Docs state clearly that **live restore applies only to standalone containers, not Swarm services**. Swarm managers and workers orchestrate tasks; if manager quorum is lost, running tasks may continue on workers yet **cannot be fully managed until quorum returns**. That is Swarm behavior, not proof that `live-restore` provides Swarm HA.

### 4.2. Compose Is a CLI, Not Daemon HA

`docker compose up` creates containers via Docker Engine. Once Compose CLI exits, runtime containers continue running under Engine management. When `dockerd` is unavailable, `docker compose ps/logs/exec/up/down` **have no Docker API to call**. If Compose-created containers are **standalone containers**, they fall under live restore when conditions match; being "created by Compose" does not turn them into Swarm services.

## 5. Configuring Live Restore on the Right Docker Daemon

`live-restore` belongs to the **Docker daemon**, not Dockerfiles, Compose services, or container flags. Enabling `restart: always` in Compose **does not enable** live restore. Conversely, editing `daemon.json` on **another machine** has no effect on your active Docker context.

### 5.1. First Identify Which Docker Engine Will Be Affected

```bash
# Read-only commands:
docker context ls
docker context show
docker version
docker info
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker info --format 'server={{.ServerVersion}} name={{.Name}}'
```

If the server is unreachable, `docker info` fails; that alone does not prove containers died. `.LiveRestoreEnabled` is the daemon info field reflecting active live restore state **when the daemon responds**. Never confuse a value in a config file with active runtime state.

Record **context, daemon identity/version, live restore status, timestamp, and workload scope** before changing anything. A context named `default` does not guarantee it is local or production; `docker context inspect` confirms the endpoint.

### 5.2. Rootful Linux Daemon: `/etc/docker/daemon.json`

Docker Docs recommend configuring via JSON:

```json
{
  "live-restore": true
}
```

This is an **illustrative config snippet**, not an instruction to overwrite all of `/etc/docker/daemon.json`. On a real host, the file may already hold `data-root`, `log-driver`, registry mirrors, DNS, networking, and other options: **preserve all existing keys**, adding/updating only `live-restore` under change management.

Rootful Linux typically uses:

```text
/etc/docker/daemon.json
```

In rootless Docker Engine, the default daemon config file is usually:

```text
~/.config/docker/daemon.json
```

or `$XDG_CONFIG_HOME/docker/daemon.json` if `XDG_CONFIG_HOME` is set. **Never use `sudo` to edit rootful config by mistake when the Docker context targets a user's rootless daemon.**

### 5.3. Check JSON and Option Conflicts Before Applying

On an authorized private Linux host, if the daemon binary supports `--validate`:

```bash
# READ-ONLY config check; does not start/restart the daemon:
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

`dockerd --validate` checks the config against the current daemon version; it **does not prove containers will survive an outage**. Also confirm the option is not **duplicated** between `daemon.json` and daemon flags: Docker can refuse to start or reload on option conflicts. Inspect systemd units/overrides and active flags with admin rights.

**Never run `sudo systemctl restart docker` just to see if JSON is valid.** If the config is broken, the daemon may fail to start while critical containers still need management.

### 5.4. Reload Linux Daemon Instead of Restarting Just to Enable the Option

Docker Docs note `live-restore` can be **reloaded via `SIGHUP`**. On a rootful host with systemd, authorized admins following a maintenance plan can run:

```bash
# AFFECTS DAEMON: only admins on an approved private VM/host.
sudo systemctl reload docker

# Once the daemon responds, verify again:
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
```

`systemctl reload` tells the daemon to reload supported options, unlike `systemctl restart` which actually stops `dockerd`. On non-systemd hosts, Docker Docs permit sending **`SIGHUP` to the exact `dockerd` process**, though **never guess an unverified PID** or signal another process.

**If status fails to flip to `true`**, check daemon logs and option conflicts rather than trying repeated restarts/kills on a host with live workloads. If your distro's systemd unit lacks `reload` support, follow your environment's documentation and runbook.

### 5.5. Enabling via Flag, and Why It Is Discouraged

The Docker daemon offers `--live-restore`:

```bash
# SYNTAX ILLUSTRATION ONLY; DO NOT launch a second daemon on a host with workloads:
dockerd --live-restore
```

Docker Docs discourage launching `dockerd` manually as a routine deployment method because it may **miss systemd/process manager settings, sockets, environment variables, `data-root`, and cgroups** of the real service. Never run two daemons sharing `data-root`, network/firewall rules, or sockets.

### 5.6. Compose Has No Per-Service `live_restore: true`

A service like:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
```

only declares the container's restart policy. **Never add `live_restore: true` under `services.api`** expecting Compose to enable the daemon feature; that is not a valid service property for this configuration.

## 6. Platform and Version Limitations

### 6.1. Linux Containers vs. Windows Containers

Docker live restore docs state clearly: **Windows containers are not supported**, whereas it **can work for Linux containers on Docker Desktop for Windows**. That still does not mean every Docker Desktop app/WSL 2 backend/VM restart keeps containers alive: **if the Linux VM/kernel restarts, Linux processes stop**.

On Docker Desktop for Mac/Windows, daemon settings are managed via **Settings → Docker Engine** in the Desktop UI—**never edit `/etc/docker/daemon.json` on the Windows/macOS host** expecting it to configure the backend. UI and settings paths may vary across Desktop versions.

### 6.2. Docker Engine Daemon Upgrades

Per official guidance, live restore is **supported only across patch releases** (documented with `YY.MM.x`-style examples), **not guaranteed across major/minor upgrades**. Skipping multiple versions can leave the daemon **unable to reconnect** to running containers.

If the daemon fails to reconnect:

- Container PIDs may persist, yet the Docker API cannot manage them.
- Operations like `inspect`, `exec`, `logs`, `stop`, `attach`, or `update` may fail.
- Never keep launching different daemon versions against existing data "to try your luck."
- Follow a recovery runbook with an owner, maintenance window, and plan to stop containers manually **when genuinely necessary** per host policy.

### 6.3. Daemon Settings Must Remain Compatible on Reconnect

Docker Docs warn live restore may fail if you alter daemon-level options such as:

- **Bridge network IP addresses** or major network/bridge parameters.
- **Graph/storage drivers** managing filesystem/container state.
- Other runtime/daemon configs rendering the new instance's state incompatible with the old instance.

Not every minor metadata edit breaks things. The practical rule is **separate live restore changes from network/storage changes**, verify against exact version docs, take backups, and test in a matching staging/VM environment first.

### 6.4. Live Restore Does Not Migrate Workloads to Another Host

If a host/VM loses power, kernel-panics, reboots, or is destroyed, container processes **cannot keep their PIDs running across the event**. Higher availability requires **multi-host replication/orchestration, load balancing, application retries, data durability/backups, and failure testing**.

**Live restore addresses daemon-process faults**, not **entire host infrastructure failures**.

## 7. The Biggest Limitation: Loss of the Docker API and Management Plane

While `dockerd` is unresponsive:

```text
docker ps                 -> typically errors connecting to Engine
docker inspect <id>       -> cannot call API
docker exec <id> ...      -> cannot create exec session
docker logs <id>          -> cannot read logs via API
docker stop/start         -> cannot control lifecycle via API
docker compose ps/up/down -> cannot orchestrate project
docker events             -> cannot subscribe via daemon
```

Daemon downtime also impacts **CI build/push jobs, container image pulls, Engine-API service discovery, daemon-managed health events, monitoring agents reading `docker.sock`, and automated rollbacks**. Depending on the app, the data plane may keep serving or fail, yet **you cannot use `docker ps` as your sole health signal during the outage**.

### 7.1. What Can You Observe Outside the Docker API?

- **Clients outside the host/daemon:** HTTP health endpoints, gRPC readiness, designed network metrics.
- **Host process observations** (with permission): `ps`, process trees, `/proc`, systemd journal; note PID namespace mappings.
- **Network-level probes:** measure connectivity/latency from independent clients without assuming port mapping works flawlessly.
- **Application logging/telemetry:** ship to independent collectors if networking/collectors remain up; never assume Docker-API logs are available.
- **Storage/DB metrics:** track volumes, disk errors, and transactional health outside the daemon.

Never build a monitoring script that **calls only the Docker socket** and claim it measures application uptime when the daemon/socket itself goes down.

### 7.2. Re-Verify After the Daemon Recovers

```bash
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a
docker inspect --format \
  'id={{.Id}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  CONTAINER_ID
```

These fields become readable **only after the daemon recovers and reclaims management**. Container ID/PID/`StartedAt` and app instance markers confirm whether workloads are the original instances or restarted; **seeing `Up` alone does not prove uninterrupted execution**.

## 8. FIFO Logging Buffer Risk: Container Alive, Yet Application Blocked

This is the most overlooked limitation of live restore. Docker Docs explain that while `dockerd` is paused, running containers **keep writing logs into the FIFO/pipe normally drained by the daemon**. If the daemon fails to drain data long enough, **the buffer can fill**, causing processes writing stdout/stderr **to block**.

### 8.1. Backpressure Diagram

```mermaid
flowchart TD
    APP["App writes stdout/stderr"] --> FIFO["Container log FIFO / pipe"]
    FIFO --> D{"Daemon/log reader draining?"}
    D -->|Yes| DRIVER["Logging driver / collector"]
    D -->|No| FILL["Buffer fills up"]
    FILL --> FULL{"Full?"}
    FULL -->|No| APP
    FULL -->|Yes| BLOCK["write() may block<br/>app stalls at log statement"]
    REC["Daemon reconnects, drains logs"] -.-> FIFO
```

Per Docker live restore docs, the **default buffer is roughly 64 KiB** in this scenario. Do not confuse 64 KiB with "total logs stored by every driver," nor with `max-buffer-size` in non-blocking logging driver mode; those are **two distinct buffering layers**.

### 8.2. Symptoms When the FIFO Fills

- Container process **still has a PID**, yet HTTP requests hang or stall because request threads try to log before returning responses.
- Synchronous logging apps writing heavy stdout/stderr become **unresponsive** even with spare CPU/memory.
- As soon as the daemon reconnects, app latency improves once the buffer drains.
- `docker ps` provides no clues while the daemon is down; afterward, logs/events may lack enough detail to reconstruct every request.

**This does not mean live restore failed to preserve the PID:** the PID stayed alive, yet application availability dropped due to **backpressure**.

### 8.3. Estimated Time to Fill the FIFO

For illustration, assume a container writes continuously into the pipe with no reader and exactly 64 KiB available buffer:

| Continuous write rate | Theoretical time to fill 64 KiB | Condition |
| --- | --- | --- |
| 1 KiB/s | ~64 seconds | Excluding other overhead/buffers |
| 8 KiB/s | ~8 seconds | Continuous writes, no consumer |
| 64 KiB/s | ~1 second | Latency depends on kernel/runtime |
| 256 KiB/s | ~0.25 seconds | Can block almost immediately |

This is an **illustrative calculation**, not an SLA across Linux distros. Pipe capacity, app flushing, logging drivers, runtime shims, and extra buffering change real timing; Docker Docs describe the buffer issue and default in live restore contexts.

### 8.4. Should You Increase `/proc/sys/fs/pipe-max-size`?

Docker Docs mention Linux's **`/proc/sys/fs/pipe-max-size`** for configuring kernel pipe buffer limits. **Never assume raising this setting enlarges every existing FIFO** or eliminates all log backpressure. Changing kernel limits affects host memory and other processes; Docker Desktop Mac/Windows does not expose arbitrary tuning this way.

**Never put `sysctl -w` or `echo > /proc/sys/...` into a default lab.** If log-heavy workloads require long live-restore outages, admins must test buffer behavior on the target kernel/runtime, check memory budgets, test in isolation, and curb log emission during daemon downtime.

### 8.5. Does `mode=non-blocking` Solve It?

Docker logging drivers offer a **non-blocking** mode with an intermediate buffer; when full, **log messages may be dropped** rather than blocking the process. That mechanism operates at a different layer from the live-restore FIFO described in docs. It can reduce backpressure when the log driver path is active, **yet you must never claim enabling `mode=non-blocking` eliminates FIFO blocking across every daemon outage**.

Example logging config:

```yaml
services:
  web:
    image: example/web:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

This snippet illustrates **log rotation/disk usage**, not a fix for the 64 KiB FIFO; the image is a placeholder. For mandatory unlosable audit logs, evaluate the tradeoff: **blocking can hurt availability**, while non-blocking can **drop logs** under overload. Design alerting, log shedding, async app logging, and independent collectors based on your threat model.

### 8.6. Why Does the Lab Limit Logging?

The lab's HTTP server avoids printing per-request logs and runs no infinite log-spam loops. **Never try filling the FIFO just to prove it** on a host with critical workloads; log-buffer stress tests belong solely in dedicated VMs with resource caps and host monitoring.

## 9. Networking and I/O: PID Alive Yet Serving Paths Can Break

Docker Docs on restart policies and live restore state clearly that **networking and user input may be interrupted** during daemon upgrades/downtime. Evaluate this alongside application architecture:

| Data path | What can happen | Verification |
| --- | --- | --- |
| Process listening on `0.0.0.0:8080` in container | Process keeps listening if alive | HTTP probe to application endpoint |
| Published host port | May keep working or drop depending on NAT/proxy/runtime/platform | Probe from designated client |
| Existing TCP connections | May continue or reset/timeout | Test long-lived connections/retries |
| DNS / container network | Some traffic continues; daemon-dependent config/systems may glitch | App-level DNS/connectivity checks |
| Docker bridge / NAT / iptables | If daemon network settings or host firewall change, traffic can break | Admin inspection of network routes/firewall |
| `docker exec` / `docker attach` | API unavailable | Never use these as service continuity probes |
| Interactive TTY/stdin sessions | Can disconnect; CLI attached to daemon stops working | Prefer detached workloads |
| Volume-backed I/O | Can continue while mounts/backends stay healthy | Separate file/DB I/O checks |
| Host-mounted external services | If dependencies/network/storage break, app still fails | End-to-end external health checks |

### 9.1. Never Claim "HTTP Is Always Up" Just Because the Container Is Alive

Docker may preserve the container process while the daemon is down, yet host routing, Docker Desktop forwarding, userland proxies, firewall rules, and rootless networking are separate layers. A service can keep the same process instance while **individual requests fail**. Track two distinct metrics:

1. **Process continuity:** identical container ID/PID, application `instance_id`, and start timestamp.
2. **Service availability:** HTTP/gRPC probe success rates, connection errors, latency/SLOs from external clients.

### 9.2. Distinguish Docker HTTP Healthchecks from External Probes

Docker `HEALTHCHECK` is declared in Dockerfiles/Compose, yet tracking and scheduling its state is the Docker daemon's job. When the daemon is down, **never treat the last `docker inspect .State.Health` as current proof**.

An independent monitor sends requests directly to the app over network/ingress. If networking drops, the monitor reports failure; that measures **availability**, without by itself answering whether container PID 1 died.

### 9.3. App-Level Resilience Is Still Necessary

Mitigate network outage impacts using:

- Client/dependency retries with jittered backoff and proper idempotency.
- Connection timeouts, circuit breakers, bounded queues, and deadlines.
- Session/connection recovery for WebSockets/streaming/gRPC where needed.
- Durable state stored in purpose-built systems with backups and replication per RPO/RTO.
- External load balancers/ingress routing traffic to healthy nodes when HA is required.
- Avoiding heavy synchronous logging on request paths if buffers could block.

Live restore is **one downtime-reduction layer**, never a replacement for distributed-systems resilience.

## 10. Storage and Data Integrity While the Daemon Is Down

Running containers can continue accessing named volumes, bind mounts, or external storage while **mounts and backing storage remain healthy**, yet this does not guarantee data safety:

- **Named volumes** do not turn into backups or RAID just because live restore is enabled.
- **Bind mounts** depend on host paths/file sharing; if the host loses a disk or mount, container I/O fails.
- **Remote volume plugins/NFS/CIFS** may depend on daemon/plugin/network stability; test and verify driver support contracts.
- **Application databases** still require crash recovery/consistency/replication even without PID restarts.
- **Tmpfs** stays ephemeral; live restore never turns RAM durable across reboots.
- **Full disks** from logs/data can fail services even when the daemon is alive or live restore is on.

### 10.1. `docker compose down` Differs from Daemon Downtime

`docker compose down` intentionally instructs Docker Engine **to stop and remove containers**. Live restore **does not stop `down` from removing containers**; it applies only to daemon unavailability. Similarly, `docker stop`/`docker kill` are explicit container lifecycle commands, not daemon outages.

### 10.2. Backups Remain Mandatory

For real data, maintain consistent snapshots/backups, restore drills, RPO/RTO targets, and recovery procedures when databases/mounts fail. **Never substitute live restore for backups.**

## 11. Pre-Checks Before Daemon Maintenance

On hosts with critical workloads, perform these steps **before** restarting/upgrading `dockerd`:

| Category | Verification questions |
| --- | --- |
| **Scope** | Which Docker context/daemon/version? Native host or Docker Desktop backend? Any Swarm services? |
| **Authority** | Who is allowed to edit daemon config? Do change approval and a maintenance window exist? |
| **Workloads** | Which containers are running? Do any PID 1 processes rely on stdin/TTY or non-detached mode? |
| **Feature state** | Does `docker info` show `LiveRestoreEnabled=true`? Which config enabled it? |
| **Compatibility** | Patch release or major upgrade? Changing bridge IPs, storage driver, or runtime settings? |
| **Serving path** | How are networks/ports/ingress tested? Do external probes exist? |
| **Logging** | Log rates, FIFO risk, collectors, rotation, retention; any blocking log paths? |
| **Storage** | Valid backups/snapshots? Do drivers/mounts/plugins depend on the daemon? |
| **Recovery** | If the daemon fails to reconnect, do console access, binary/config rollback, and safe manual stop runbooks exist? |
| **Evidence** | Before/after: container IDs, PIDs, start times, app instance markers, uptime responses, and event logs? |
| **Communication** | How informed are operators and customers of residual outage risk? |

### 11.1. Read-Only Pre-Checks

```bash
docker context show
docker version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
docker info --format 'driver={{.Driver}} name={{.Name}}'

# On Linux hosts using systemd, if authorized to read:
systemctl status docker --no-pager
systemctl cat docker
```

`systemctl cat docker` shows units/overrides to reveal how the daemon launches; **do not edit it blindly**. Admins must check whether other services share systemd transactions with `docker.service` that impact `containerd`/runtime/network.

### 11.2. When Should You Abort Maintenance?

- Target Docker context or host is unconfirmed.
- `LiveRestoreEnabled=false` while the plan assumes zero container disruption.
- Upgrade exceeds confirmed compatibility scope.
- Changing `data-root`, bridge network IPs, or storage drivers simultaneously.
- No external probes and no out-of-band console recovery.
- Log-heavy workloads lack a backpressure plan.
- Critical data lacks backups/restore tests.
- Shared or production host without explicit authorization.

**Preserving manageability and data matters more than a theoretical experiment.** Choose a maintenance window with controlled graceful stop/restart if live restore cannot meet workload requirements.

## 12. Lab Prep: An HTTP Server with a Process Fingerprint

To measure **process continuity**, never rely solely on an endpoint returning `OK`. Even after a container/app restart, it still returns `OK`. We build a server exposing:

- `instance_id`: UUID **generated once when the Python process starts**.
- `started_at`: Unix timestamp when the Python process started.
- `pid`: process ID **inside the container**.
- `uptime_seconds`: elapsed process runtime.
- `request_count`: total requests handled by the process.

If the daemon drops yet the app process **truly continues**, `instance_id` and `started_at` remain unchanged. If the process restarts, both change even when container/service names stay identical.

**Prerequisites:** Docker Engine running Linux containers, Docker Compose CLI supporting `docker compose`, `curl` in the host shell, ability to pull `python:3.13-alpine`, and host loopback port `18091` free. The lab launches **one dedicated Python container** requiring no Dockerfile, build, secrets, or daemon config edits. First verify no important project shares the name `de011-live-restore-lab`.

### 12.1. Create an Isolated Learning Directory

```bash
# Bash/POSIX shell on a test machine:
mkdir -p de011-live-restore-lab
cd de011-live-restore-lab

docker context show
docker compose version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a --filter 'label=com.docker.compose.project=de011-live-restore-lab'
```

If `docker info` reports `false`, **you can still complete Labs 1 and 2** covering observation and process verification. Only the optional daemon-interruption Lab 3 requires live restore actually enabled. Do not edit `daemon.json` just to study the mechanics.

### 12.2. Complete `compose.yaml`

```yaml
name: de011-live-restore-lab

services:
  web:
    image: python:3.13-alpine
    command:
      - python
      - -u
      - -c
      - |
        import json
        import os
        import time
        import uuid
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        INSTANCE_ID = uuid.uuid4().hex
        STARTED_AT = time.time()
        REQUEST_COUNT = 0

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                global REQUEST_COUNT
                if self.path not in ("/identity", "/healthz"):
                    self.send_error(404)
                    return
                REQUEST_COUNT += 1
                if self.path == "/healthz":
                    body = json.dumps({"status": "ok"}).encode("utf-8")
                else:
                    body = json.dumps({
                        "instance_id": INSTANCE_ID,
                        "started_at": STARTED_AT,
                        "pid": os.getpid(),
                        "uptime_seconds": round(time.time() - STARTED_AT, 2),
                        "request_count": REQUEST_COUNT,
                    }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                # Avoid stdout spam while testing live restore.
                pass

        print("started instance_id=" + INSTANCE_ID, flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

    ports:
      - "127.0.0.1:18091:8080"

    # Intentionally disable auto-restart if app dies, to separate
    # live restore from restart policy in this experiment.
    restart: "no"

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "2"
```

**Why this configuration?**

- `python:3.13-alpine` uses Python stdlib with no extra packages needed.
- `ThreadingHTTPServer` handles concurrent requests; the counter is an experimental signal, not production-synchronized telemetry.
- `instance_id` lives in **process RAM**, not written to a volume.
- `restart: "no"` eliminates automatic restart-policy interference in interpreting results.
- Host port binds to `127.0.0.1` so the lab is not exposed network-wide.
- Healthcheck uses `python` already inside the image; **no `curl` install needed**.
- `log_message` suppresses per-request logs to avoid filling the FIFO during testing.
- Log rotation limits disk usage, yet **does not cure the FIFO buffer during daemon downtime**.

**This is a teaching config, not a production service:** no TLS/auth, unpinned image digest, `/identity` exposes minor metadata, single Python process without a DB backend, and incomplete graceful shutdown/metrics. Publish only on the test host's loopback.

## 13. Lab 1 — Establish Baseline Before Any Daemon Downtime

### Step 1. Inspect the Compose Model

```bash
docker compose config -q
docker compose config --services
docker compose config
```

Expect one service `web` and host port `127.0.0.1:18091:8080`. `config` only parses/merges/interpolates YAML; **no containers are created yet**.

### Step 2. Start the Application

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 15 web
```

Expect the server to print `started instance_id=...`. Once healthy, query:

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/healthz
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

**Illustrative** sample (values vary per run):

```json
{
  "instance_id": "4f9085a1cd8c4b31ad97106ac88313dd",
  "started_at": 1796000000.0,
  "pid": 1,
  "uptime_seconds": 23.8,
  "request_count": 5
}
```

`instance_id` and `started_at` stay constant across requests while the process has not restarted; `uptime_seconds` and `request_count` climb.

### Step 3. Record Baseline from Docker Engine

```bash
LAB_ID="$(docker compose ps -q web)"
printf 'Container ID: %s\n' "$LAB_ID"

docker inspect --format \
  'container_id={{.Id}} pid={{.State.Pid}} started_at={{.State.StartedAt}} restarts={{.RestartCount}} running={{.State.Running}}' \
  "$LAB_ID"

docker inspect --format \
  'restart_policy={{.HostConfig.RestartPolicy.Name}} log_driver={{.HostConfig.LogConfig.Type}}' \
  "$LAB_ID"
```

`.State.Pid` is the PID in the **Linux host namespace** (when reportable by the daemon); `pid` in the Python JSON is the PID inside the **container PID namespace**, usually 1. The two numbers **do not have to match**. Save output to your notes; no need to create extra workspace files.

### Step 4. Probe Outside the Docker API

```bash
# Probe uses HTTP only; never calls docker inspect/exec/logs.
for n in 1 2 3 4 5; do
  printf 'probe=%s ' "$n"
  curl -fsS --max-time 2 http://127.0.0.1:18091/identity
  printf '\n'
  sleep 1
done
```

This measures **HTTP serving availability**. When the daemon drops, this probe still runs from the **host shell outside Docker**, though it still relies on the network/port path. To monitor from another machine, design proper ingress/routing with firewalls/auth; the lab's loopback port is inaccessible remotely.

### Step 5. Pause to Interpret Evidence

Answer:

1. Does `instance_id` change across GET requests?
2. Does `LAB_ID` identify one specific container?
3. Is `restart_policy` equal to `no`?
4. If `docker ps` fails during an outage, what question can HTTP probes answer, and what question **cannot** they answer?

## 14. Lab 2 — Comparing an Intentional Container Restart

This lab **never touches the daemon**, so it runs safely in standard test environments. Its goal is recognizing what a **real process restart** looks like so you do not confuse it with live restore later.

### Step 1. Save Current Marker

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
docker compose ps -q web
```

Record `instance_id`, `started_at`, and container ID.

### Step 2. Restart Only the Lab Service

```bash
# Affects only the lab project's web container:
docker compose restart web

# Wait for server readiness then re-query. Early polls may fail:
docker compose ps
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 3 http://127.0.0.1:18091/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

Expected:

- `instance_id` **changes** because the Python process restarted.
- `started_at` changes and `uptime_seconds` resets near zero.
- Container ID **stays the same** when restarting the same container.
- `docker inspect .State.StartedAt` reflects the new start time; compare against baseline.

This is a **container restart**, not a `dockerd` restart. **Live restore is not meant to preserve PIDs when an operator intentionally restarts a service.**

### Step 3. Why Not Use `up -d --force-recreate` Instead?

That command **recreates the container** and replaces the container ID, adding another variable. The lab aims to show a new app instance inside the same container object on `restart`, so we use `docker compose restart web`.

### Step 4. Set the New Baseline

After Lab 2, treat the newly read marker as your **new baseline**. If proceeding to the optional daemon downtime lab, record this marker **after** all container restarts finish rather than comparing against pre-Lab-2 values.

## 15. Lab 3 — Controlled `dockerd` Interruption on a Private VM (Optional)

This is a **potentially outage-causing sysadmin lab**, completely optional. It tests one specific scenario: Docker daemon has live restore enabled, Linux host/kernel/runtime remain alive, the lab Python container runs, an admin restarts `dockerd`, and we collect evidence on **whether the container process restarted**, whether the API recovered, and whether HTTP dropped.

### 15.1. Mandatory Conditions

Proceed only if **all** of the following hold:

- You **own and administer** a dedicated Linux VM/host Docker Engine for experimentation, holding nobody else's workloads or important data.
- Out-of-band console/SSH exists to recover if the Docker daemon fails to start, and you know how to restore config files/versions.
- Required state is backed up; if any other critical container runs there, **do not run this test**.
- `docker info --format '{{.LiveRestoreEnabled}}'` returns `true` **before** testing—never rely solely on reading `daemon.json`.
- No major upgrades, and no changes to Docker daemon network/storage options in the same test.
- `systemctl cat docker` was reviewed by the admin to understand impacts on `containerd`/runtime, cgroups/sockets; never assume all Linux distros behave identically.
- Lab container `de011-live-restore-lab` is running with `restart: "no"`, its HTTP endpoint responds, and the marker is recorded.
- Two independent terminals/observers are ready: one running external HTTP probes outside Docker CLI, one for the admin daemon command.

**Never test using `kill -9 dockerd`, `pkill dockerd`, stopping `containerd`, resetting Docker Desktop, or rebooting the host.** Those widen the failure scope and risk losing manageability/recovery. An admin-executed service restart still carries risk, yet keeps scope and observability clear.

### 15.2. Terminal A — Start External HTTP Probe

From the **lab VM's Linux host shell** (not `docker exec`) while the Docker daemon is still running:

```bash
# Print initial marker first:
curl -fsS --max-time 3 http://127.0.0.1:18091/identity

# Run a bounded polling loop. Never call Docker API inside this loop.
for n in $(seq 1 60); do
  printf '%s probe=%s ' "$(date -Is)" "$n"
  if curl -fsS --max-time 2 \
       http://127.0.0.1:18091/identity; then
    printf '\n'
  else
    printf 'HTTP_PROBE_FAILED\n'
  fi
  sleep 1
done
```

**Why HTTP only?** While the daemon is down, `docker inspect`/`docker exec`/`docker logs` fail, leaving API-based monitoring blind to whether the app still serves. Host HTTP still traverses Docker port forwarding; if HTTP fails, that confirms **lost availability on the measured path**, not necessarily that the process died.

To probe from **another monitoring machine**, configure explicit ingress/routes and access controls. The lab's `127.0.0.1` loopback port cannot be reached from outside the VM.

### 15.3. Terminal B — Capture Baseline and Restart Daemon

**Authorized admin on the private lab VM only**, before restarting:

```bash
docker context show
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps --filter 'label=com.docker.compose.project=de011-live-restore-lab'

LAB_ID="$(docker compose ps -q web)"
docker inspect --format \
  'pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  "$LAB_ID"

# Read service manager/impact details before authorizing:
systemctl cat docker
```

Once Terminal A is running and no other workloads are affected, the admin executes:

```bash
# DISRUPTIVE DOCKER DAEMON OPERATION:
# RUN ONLY on an approved private lab VM/host with console recovery.
sudo systemctl restart docker
```

**Warning:** depending on the service unit/distribution, restarting can also affect `containerd`/runtime, the Docker socket, networking, or cgroups, so outcomes may differ from illustrations. If the service manager is configured to kill container cgroups or the VM restarts, live restore **cannot guarantee** preserving processes.

Never put a restart command into an automated script targeting a Docker context: `systemctl` always acts on **the host where the command runs**, never a remote Docker context selected by the CLI. Never run `sudo systemctl` expecting `docker context show` to redirect it.

### 15.4. During Daemon Interruption

While the Docker API socket is unresponsive:

```text
docker ps          -> may error "Cannot connect to Docker daemon"
docker inspect     -> cannot verify PID via API
docker compose ps  -> cannot read fresh state
curl /identity     -> may keep returning the same instance_id,
                      or fail if networking/port forwarding drops
```

Never hammer `docker compose up -d` while the API is broken to "save the service": once the daemon returns, create/recreate commands can wipe process-continuity evidence or mutate workloads unnecessarily.

### 15.5. After Restart: Verify Management Reattachment to the Old Container

Proceed only once the Docker API responds again:

```bash
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker compose ps -a
docker ps --filter 'label=com.docker.compose.project=de011-live-restore-lab'

LAB_ID_AFTER="$(docker compose ps -q web)"
docker inspect --format \
  'id={{.Id}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  "$LAB_ID_AFTER"

curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

Compare against the baseline **from right before this daemon restart**:

| Evidence | If process survived | If app/container restarted |
| --- | --- | --- |
| Application `instance_id` | **Unchanged** | Usually changes |
| Application `started_at` | **Unchanged** | Changes |
| Process uptime | Keeps increasing | Resets |
| Container ID | Usually unchanged on reattach | May stay on restart; changes on recreate |
| Container `State.StartedAt` | Unchanged if old process kept | May change |
| `RestartCount` | Unchanged (no app restart) | May increment per runtime/policy; **not the sole metric** |
| HTTP probes during daemon downtime | May succeed or fail | Likely fails during restart |

**Accurate conclusions require combining all evidence**, not merely seeing `docker ps` report `Up` afterward. For instance, same container ID with a new `instance_id` means the Python process restarted; HTTP failing for a few seconds while `instance_id` stayed unchanged proves **process continuity**, not absolute availability.

### 15.6. Result Interpretation Table

| API post-test | HTTP during outage | Marker post-test | Interpretation |
| --- | --- | --- | --- |
| Recovered | Continuous success | Unchanged | Process and observed HTTP path survived the measured window |
| Recovered | Errors/timeouts | Unchanged | Process survived, yet **network/forwarding/service availability dropped** |
| Recovered | Errors | Changed | App restarted; inspect units/runtime/logs—do not claim live restore preserved the process |
| Recovered | Unmeasured | Unchanged | Evidence of process continuity, **availability unmeasured** |
| Did not recover | HTTP still serving | No post-test API data | Process may live yet **daemon failed to regain management**; follow runbook |
| Did not recover | HTTP fails | No data | Unknown if container lives; never infer from Docker CLI alone |

### 15.7. When the Daemon Fails to Start or Reconnect

**Do not start killing containers or deleting state files.** Admins should:

1. Inspect Docker/`containerd` and service manager logs (e.g., `journalctl -u docker -b --no-pager` when authorized).
2. Check config conflicts, version incompatibilities, bridge/storage driver options, disk, and runtime backend.
3. Check whether container processes still live via authorized host-level observation/independent probes.
4. Never start a second daemon against the same `data-root`.
5. Roll back binaries/configs under controlled maintenance; if reconnection fails, plan a **safe manual container stop** accounting for process/data integrity per Docker Docs/runbook.
6. Ensure backups, traffic draining, data consistency, and failover environments are ready.

**Never recommend a universal `kill -9` or wiping `/var/lib/docker` for all outages**: that destroys data/state and makes recovery harder.

### 15.8. Clean Up Lab Once Daemon Stabilizes

```bash
# Run ONLY after confirming the right context and lab project:
docker compose ps -a
docker compose down
```

`down` stops and removes the lab project's container/network; live restore does not block intentional teardown commands. Never run `docker system prune` or `docker rm -f` on a shared daemon to "erase traces" of an experiment.

## 16. Lab 4 — Inspecting Configuration Without Interrupting the Daemon

Without a private VM or permission to restart the daemon, you can still practice **checking live restore configuration** via read-only commands:

```bash
docker context show
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker version
docker info --format 'driver={{.Driver}} server={{.ServerVersion}}'
```

On a Linux host where you can read configs:

```bash
# Read-only; do not edit files:
sudo cat /etc/docker/daemon.json
systemctl cat docker
```

**Never dump raw `daemon.json` into public logs/tickets** if it contains registry URLs, proxies, paths, or internal details. Goals:

- Compare `"live-restore": true` in the file (desired config) against `.LiveRestoreEnabled` from the daemon (active state).
- Check whether `--live-restore` is passed via flags or conflicts with options.
- Confirm the context targets the right daemon before concluding.
- If the Docker daemon itself is down, **never use `docker info` to conclude whether the flag is on or off**; it cannot read runtime state.

### 16.1. Practice Predicting Outcomes

Suppose `daemon.json` contains `"live-restore": true`, yet `docker info` returns `false`. Check these possibilities:

1. File was edited without reloading/restarting the daemon via a supported method.
2. CLI targets a **different daemon** than the file you read.
3. Reload failed due to invalid JSON or an option conflict.
4. Rootless/Docker Desktop config lives at a **different path/settings UI**.

**Never run a restart** until the root cause is identified with proper authorization and maintenance window.

## 17. Runbook When `dockerd` Stops Responding Unplanned

Real incidents rarely begin as prepared maintenance. When the Docker API errors out, **triage first** instead of reflexively running restarts:

```mermaid
flowchart TD
    OBS["Docker CLI/API timeout or connection refused"]
    OBS --> TARGET{"Right context/endpoint?"}
    TARGET -->|No| FIX["Select right context/credentials/route"]
    TARGET -->|Yes| HOST{"Host and daemon service intact?"}
    HOST -->|Host down| HREC["Host recovery / HA failover<br/>live restore never survives reboot"]
    HOST -->|Daemon down| APP{"Independent app endpoint still serving?"}
    APP -->|Yes| HOLD["Avoid killing live workloads<br/>gather evidence, prep daemon recovery"]
    APP -->|No| DIST["Separate dead process<br/>from networking/log blocking"]
    HOLD --> REC["Recover daemon per runbook"]
    DIST --> REC
    REC --> REATTACH{"Daemon reattaches management?"}
    REATTACH -->|Yes| CHECK["Verify instance/PID/HTTP/logs/data"]
    REATTACH -->|No| ESC["Escalate admin, rollback<br/>manual stop only if truly needed"]
```

### 17.1. Phase A — Confirm Where the Fault Lives

Not every `Cannot connect to the Docker daemon` error means `dockerd` crashed:

| Symptom | Possible cause | Verification direction |
| --- | --- | --- |
| Client CLI cannot reach remote daemon | Network, VPN, TLS cert, SSH context, wrong endpoint | Check network/identity and `docker context inspect` on client |
| Host alive yet `systemctl status docker` failed | Daemon process/config error | Journal, flags/`daemon.json`, disk, OOM |
| `docker ps` fails for one user yet works for admin | Unix socket permissions/authorization | Socket permissions, group/rootless user service |
| `docker ps` works yet `docker exec` fails | Per-container/runtime issue, not daemon down | Inspect container state, runtime logs |
| `curl` fails yet `docker ps` looks normal | App/network/port/health problem | App logs, inspect ports/networks, dependencies |
| Host reboot / VM lost | Whole host failure domain | Infrastructure, console, load balancer, and backups |
| Daemon up yet running containers missing | Different context/`data-root` or reattach failure | Daemon endpoint, state, version, host processes |

**Never "fix permissions" with `chmod 666 /var/run/docker.sock` or expose an unprotected TCP API.** The Docker socket is a high-privilege boundary; permission errors are never a reason to drop authentication/authorization.

### 17.2. Phase B — Collect Non-Destructive Evidence

From the client:

```bash
docker context show
docker context inspect "$(docker context show)"
docker version
```

From the target Linux host, **when authorized**:

```bash
systemctl status docker --no-pager
systemctl status containerd --no-pager
journalctl -u docker -b --no-pager -n 100
```

**Do not treat these commands as mandatory on rootless daemons or Docker Desktop.** Rootless uses user services and separate log paths; Desktop uses a VM/backend; remote hosts may lack systemd. Logs may contain hostnames, image paths, networks, and app-logged tokens—handle them as internal data.

Simultaneously run **application probes** outside Docker:

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/healthz
```

That URL applies only to the **lab project** on a loopback-published host; real systems use monitoring-owned endpoints. A failed probe does not prove the container PID died.

### 17.3. Phase C — Prioritize Preserving Serving Workloads

If the daemon is down while apps still serve traffic, the emergency response is not "shut everything down for a clean slate." Instead:

1. Keep traffic at safe levels if the fault is contained.
2. Avoid mutating daemon network/storage configs.
3. Never issue `docker compose down`/`rm -f` once the daemon returns without verifying container identities first.
4. Monitor HTTP latency/errors, log rates, storage usage, and disk I/O for signs of FIFO backpressure or host stress.
5. Prepare to recover the daemon at its current version and config; record timestamps, artifact/image digests, and container IDs.
6. Have a **traffic drain/failover** plan ready if an incompatible daemon change forces container restarts.

In a **security incident** (suspected daemon/host compromise), coordinate with incident response rather than keeping workloads alive at all costs: running processes may no longer be trustworthy. Live restore never makes a compromised container safe.

### 17.4. Phase D — Recover and Verify Reattachment

Once an administrator restores the daemon:

```bash
docker version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a
docker events --since 10m
```

`docker events --since` returns events recorded/known by the daemon; it **does not guarantee a complete history across the daemon outage**. If the daemon missed events while down, never use `docker events` as proof "nothing was disrupted."

Verify every critical container: `State.StartedAt`, PID, restart count, labels, mounts, published ports, and health. Cross-check **external app instance markers** and traffic monitoring against the outage timeline.

### 17.5. Phase E — If Containers Are "Orphaned" from the Daemon

Docker Docs warn that after incompatible upgrades or daemon option changes, the daemon may **fail to reconnect or manage running containers**. This is a tricky state: workloads may keep serving requests while the CLI cannot control their lifecycles.

Appropriate response:

- **Stop making random host/runtime changes** and identify the living backend processes/container shims.
- Collect daemon/`containerd`/runtime logs, version compatibility, and network/storage options.
- Consider daemon rollback **if vendor-supported with a tested runbook**; avoid reckless downgrades that alter metadata.
- Plan replacing service instances: drain traffic and perform graceful shutdown via approved app/host mechanisms.
- If a **manual stop** is unavoidable, admins must verify exact process trees, cgroups, state, and data consistency. Never rely on a generic `pkill`/`kill -9` across all hosts.
- Verify data restore readiness and post-incident automation/scheduling.

**Never try reattaching old containers to a completely different Docker daemon by copying/deleting `/var/lib/docker`.** Runtime state, mounts, and networking cannot simply be hot-copied as plain config files.

## 18. Maintenance Plan for Daemon Patch Upgrades

Live restore is most useful when applying **compatible patch releases** of Docker Engine without restarting standalone containers. Still, choose your strategy per service requirements.

### 18.1. Recommended Maintenance Stages

| Stage | Tasks | Abort condition |
| --- | --- | --- |
| Preparation | Confirm host/context/Engine version, standalone vs. Swarm, state backups | Scope unknown |
| Compatibility | Check release notes; patch-only supported upgrade; no bridge/storage driver changes | Version/config change out of scope |
| Observability | Enable external probes, metrics, log rates, process markers | No continuity evidence |
| Verification | Confirm `LiveRestoreEnabled=true` and matching systemd/runner behavior | Flag false or unit incompatible with plan |
| Execution | Admin upgrades per distro/vendor runbook | Daemon/runtime/backend errors exceed tolerance |
| Reconnection | Docker API returns; enumerate/inspect existing containers | Reattach fails or metadata inconsistent |
| Evaluation | HTTP/SLO, PID/instance continuity, mounts, logs, dependencies | Data or application health broken |
| Completion | Archive events, audit trail, post-maintenance notes | Services unverified |

### 18.2. Look Beyond Process Uptime

A daemon upgrade might leave the Python process running yet still cause:

- Dropped network requests from port forwarding or host firewall resets.
- Gaps/blind spots in Docker-API-driven monitoring.
- Log buffering/backpressure if daemon downtime lasts too long.
- External database/queue timeouts.
- Blocked config/deploy updates until the daemon recovers.

Thus maintenance quality metrics should track **daemon API outage duration**, **request error rate/latency**, **app process restarts**, **storage consistency**, and **time to regain management**—not merely "is the container still Up?"

### 18.3. Risk of Bundling Multiple Changes Together

Never bundle into one "convenient Docker upgrade":

```text
Docker daemon patch upgrade
+ change bridge CIDR
+ change storage driver/data-root
+ change container runtime
+ change host firewall/proxy
+ delete or migrate volumes
```

Every variable threatens the daemon's ability to **reconnect to existing containers**. For major/architectural changes, schedule maintenance **with intentional stops/recreates/rollbacks**, or perform rolling migrations to another node instead of hoping live restore bridges everything.

## 19. Differences Between `reload`, `restart`, `stop`, and Host Reboot

| Action | Example | Daemon process stopped? | Can container process stay continuous? |
| --- | --- | --- | --- |
| Reload supported config | `sudo systemctl reload docker` | Usually no | Yes, because daemon is not restarted |
| Restart Docker daemon service | `sudo systemctl restart docker` | **Yes** | Possible if live restore and runtime/service manager fit |
| Stop Docker daemon service | `sudo systemctl stop docker` | **Yes** | Possible if live restore and runtime/service manager fit |
| Restart container | `docker restart CONTAINER` | No | **No**, process is restarted |
| Compose restart service | `docker compose restart web` | No | **No**, service process is restarted |
| Compose down | `docker compose down` | No | **No**, container is stopped/removed |
| Host reboot | `sudo reboot` | Yes, whole OS/kernel restarts | **No**, PIDs do not survive reboot |
| Docker Desktop VM restart | Via Docker Desktop backend | Linux VM/kernel may restart | Not guaranteed |

**Do not run daemon/host commands from this table casually.** They affect all other containers on the host. Live restore never blocks **explicit container stop/remove commands**.

### 19.1. Do Not Confuse Docker Daemon Restart with Restart Policy

With `--restart unless-stopped`, Docker restarts a container after it **has exited** and the daemon regains control. That is a **fresh start**. Live restore has a different goal: **keeping the old process alive** across daemon downtime. To tell them apart, compare instance markers, `StartedAt`, PIDs, and runtime events.

### 19.2. Do Not Treat the systemd Service Manager as Trivial

Distros or custom units may terminate auxiliary processes/cgroups on service restart. In rootless Docker, user service and session lifecycles differ from rootful system services; in Docker Desktop, UI actions may reboot the backend VM. Always read **unit dependencies/stop semantics** and test in a matching environment. **Never promise "enabling `live-restore` guarantees `systemctl restart docker` has zero downtime."**

## 20. Security During Docker Daemon Interruptions

Live restore reduces process downtime, yet **provides no automatic security control/recovery when the Engine API is unavailable**:

- **You cannot quickly `docker stop` or `docker update`** a container via a dead daemon; incident response needs out-of-band controls.
- Recovering the Docker API socket **does not mean arbitrary callers should have access**. Never open plaintext TCP 2375 or `chmod 666 docker.sock` for "fast troubleshooting."
- If an app is compromised during daemon downtime, Docker API visibility is cut off; rely on independent host/network/security telemetry.
- Image/daemon patch maintenance should still track image digests, CVEs, workload credentials, and post-upgrade verification.
- Secrets mounted in a container stay accessible to running processes while the daemon is down; live restore **does not revoke secrets** just because the API is offline.
- A malicious running container can keep executing if kept alive; never choose live restore over host isolation and security policies.
- External monitoring/alerting and failover runbooks must **never depend solely on the Docker socket**.

### Incident Response Rule

If compromise of the Docker daemon or host is suspected, prioritize **containment and preserving forensic evidence** alongside admins/security teams. Never try "keeping uptime" by leaving untrusted containers alive on a compromised host.

## 21. Common Live Restore Troubleshooting Table

| Symptom | Potential cause | Evidence and remediation direction |
| --- | --- | --- |
| `docker info` shows `Live Restore Enabled: false` | Flag disabled or querying wrong daemon | Context, right `daemon.json`, reload outcome |
| `"live-restore": true` in file yet daemon reports `false` | Not reloaded, flag/file conflict, wrong config path | Reload logs, unit flags, daemon identity |
| `docker info` errors after restarting daemon | Daemon failed to boot, invalid JSON, socket/context/permissions | `systemctl status`, journal, `dockerd --validate` with admin rights |
| `docker ps` errors yet HTTP still returns data | Daemon/API down, container/network alive | External probes, host processes; do not restart app blindly |
| HTTP times out while daemon is down | Port forwarding/network/iptables/proxy issue or app blocked | Independent probe, host network state, post-recovery logs |
| HTTP recovers yet marker changed | App/container restarted during outage | Compare `StartedAt`, `RestartCount`, service manager logs |
| Intermittent HTTP failures yet marker unchanged | Process alive, service availability disrupted | Network recovery, latency, app retry policies |
| Container has PID yet freezes on log writes | FIFO pipe full, no reader draining | Log rate and blocked writes, daemon recovery; logging design |
| Low logs yet app still hangs | App lock/I/O/network dependency or other bug | Thread/process state, downstream health, filesystem |
| Daemon returns yet cannot manage old container | Incompatible upgrade, bridge/storage driver change, runtime mismatch | Compatibility, journal/runtime, rollback |
| Container removed despite live restore enabled | Explicit stop/down/rm command or service manager killed workload | Audit actions, unit semantics, lifecycle events |
| Docker Desktop restart loses PIDs | Linux backend VM restarted | Desktop backend state; not a daemon-only outage |
| Windows containers not preserved | Windows containers do not support live restore | Check OS/container type; use other maintenance/failover plans |
| Swarm tasks ignore live restore | Swarm has its own lifecycle | Manager quorum, services/tasks |
| `restart: always` did not restart app while daemon down | Restart policy requires daemon management | Wait for daemon recovery; check policy/process exit |
| Unhealthy container does not auto-restart | Healthcheck is not an automatic restart trigger | App/orchestrator watchdog, proper health semantics |
| `docker events` missed events during outage | Daemon cannot record events while down | External monitoring/logs; never treat absence as proof |
| App stays alive yet database unavailable | Dependency network/storage broke | DB/queue monitoring, retries/backoff, recovery |
| After reboot container ID remains yet PID changed | Host kernel/processes restarted | Not live-restore process continuity |
| Different rootless context shows empty container list | Connected to different daemon/`data-root` | `docker context inspect`, rootless socket, right host |
| `reload` reports unsupported by unit | Distro/systemd config differs | Follow host runbook; do not restart blindly |
| CI fails sending Docker commands during daemon downtime | Build/push/CLI require Engine API | Bounded retries/queues, HA builders |
| Container logs consume heavy disk | Unsuitable log retention/rotation | Log rotation, disk monitoring, policy-compliant cleanup |
| No PID marker captured before maintenance | Missing baseline | Use available app telemetry/`StartedAt`/events; note uncertainty |

### 21.1. Non-Destructive Diagnostic Sequence

Never mutate three layers at once. A low-risk order:

1. **Confirm the real Docker context/host**, not terminal names.
2. **Check daemon API status** and Linux service/`containerd` status if permitted.
3. **Probe the app endpoint externally** and record timelines/timeouts.
4. **Confirm live restore config** from daemon info (if API is up) and config file/unit (if authorized).
5. **Inspect networking/logging/storage** per symptoms without touching firewalls/drivers yet.
6. **Recover the daemon** via approved runbooks; never launch a second daemon.
7. **Verify reattachment** via container metadata, process markers, and business metrics.
8. **Decide whether container restart/failover is needed** if app/process is unhealthy; back up data first.

## 22. Real-World Scenarios: Operational Decisions

### Scenario A — Patching Daemon on a Single-Instance API Host

A single API instance runs on Linux Docker Engine without a load balancer. The team wants to apply a Docker Engine patch release expecting zero dropped requests.

**Assessment:** enabling live restore helps keep the process alive, yet **cannot guarantee zero failed requests**. Test on an equivalent host, measure the network path and FIFO logs, keep daemon settings compatible, and schedule a maintenance window. If zero dropped requests is a hard requirement, a single host is one failure domain—drain traffic onto another host's replica instead of relying on one flag.

### Scenario B — Daemon Crashes While Container Serves Normally

Docker API monitoring turns red, yet `/healthz` returns 200 and the instance marker stays unchanged.

**Assessment:** the app likely stayed alive via live restore or runtime/process persistence under specific conditions. You cannot declare "everything is fine": there is no Docker API to scale/stop/update, the log FIFO may be filling, and deployment automation will fail. Capture evidence and restore the daemon promptly under control.

### Scenario C — Log-Heavy Service Hangs After Daemon Downtime

A service emits hundreds of KiB/sec of logs; the daemon goes down long enough that HTTP responses hang despite the container PID remaining alive.

**Assessment:** FIFO logging buffer backpressure is a plausible hypothesis alongside thread locks or dependency failures. Perform authorized host/runtime checks and **restore the daemon/log reader**. Long-term: cut synchronous logging, test bounded outages, consider non-blocking log paths (accepting log-drop tradeoffs if appropriate), and monitor log throughput.

### Scenario D — Changing Bridge CIDR During a Daemon Patch

A team switches from an old Docker bridge subnet to a new CIDR while patching the daemon. Afterward, the daemon fails to reconnect to containers even though app processes remain alive.

**Assessment:** Docker Docs warn that changing bridge IP addresses/graph drivers breaks live restore compatibility. Execute a rollback or controlled stop/recreate plan for the network; never promise reconnection via a flag once fundamental environment settings changed. Next time, separate patch maintenance from network migrations.

### Scenario E — Laptop Running Docker Desktop for Windows

A developer enables `live-restore` for Linux containers, clicks Restart Docker Desktop, and sees containers restart.

**Assessment:** Linux containers on Desktop for Windows can support live restore **across Linux daemon interruptions**, yet restarting Docker Desktop reboots the entire Linux VM/backend. Do not treat this outcome as proving or disproving daemon-only live restore; distinguish outage types, backend events, and Desktop versions.

### Scenario F — Host Reboot, `restart: unless-stopped` Brings Service Back

After a host reboot, the container has a new process and returns HTTP 200. An operator reports "live restore succeeded."

**Assessment:** inaccurate. The host reboot stopped all Linux processes; the restart policy **started the container fresh after the daemon booted**, rather than **preserving the running process**. Data durability/recovery depends on volumes, backups, databases, and startup checks.

### Scenario G — Swarm Service Continues While Managers Lose Quorum

A Swarm cluster loses quorum, yet running tasks on workers do not immediately stop.

**Assessment:** this is Swarm control-plane behavior in a specific state; never describe it as live restore protecting Swarm services. Restore quorum, check tasks/overlay networking, review cluster HA, and follow Swarm runbooks.

## 23. Pre/Post Checklist for Enabling and Using Live Restore

### 23.1. Before Changing Daemon Config

- [ ] Confirmed which Docker Engine/host/context will be modified.
- [ ] Classified Linux containers, Windows containers, Docker Desktop VMs, and Swarm services.
- [ ] Secured authorization, maintenance window, owner, backups, and console recovery.
- [ ] Checked current `docker info --format '{{.LiveRestoreEnabled}}'`.
- [ ] Verified active config file, rootful/rootless/Desktop mode, and startup flags.
- [ ] Preserved existing `daemon.json` keys without overwriting unrelated settings.
- [ ] Validated JSON syntax and checked for option conflicts.
- [ ] Determined whether `live-restore` can be applied via `reload` instead of daemon `restart`.
- [ ] Confirmed network bridge, storage driver, and runtime settings remain unchanged.
- [ ] Verified independent monitoring for Docker API, app endpoints, and logs.

### 23.2. Before Testing Daemon Downtime or Upgrading

- [ ] **Only on an authorized private VM/host** for experiments; never on production or shared hosts.
- [ ] Docker daemon genuinely reports `LiveRestoreEnabled=true`.
- [ ] Listed running standalone containers and data owners.
- [ ] Recorded app markers/`StartedAt`/container IDs/restart counts as baseline.
- [ ] Inspected systemd unit dependencies to see if runtime/cgroups will be stopped.
- [ ] Performing compatible patch release upgrade without simultaneous network/storage edits.
- [ ] Independent HTTP/gRPC probes running without touching the Docker API.
- [ ] App log rates and FIFO risks evaluated; external telemetry active.
- [ ] Backups, data-consistency checks, and manual stop/failover runbooks ready if reattach fails.
- [ ] Rollback plan, alerts, and designated observer in place.

### 23.3. After the Daemon Returns

- [ ] `docker version`/`info` reach the right daemon and confirm live restore setting.
- [ ] Existing containers listed and manageable; `docker inspect` succeeds.
- [ ] Process markers/uptime/`StartedAt`/PID/`RestartCount` compared to baseline.
- [ ] HTTP request failures, latency, and connection recovery measured.
- [ ] Healthchecks, networking/port mappings, DNS, and downstream dependencies verified.
- [ ] Named/bind volumes and database consistency checked.
- [ ] Log gaps, backpressure, and disk usage reviewed.
- [ ] Docker API monitoring, events, and CI/build/deploy automation recovered.
- [ ] Zero unmanaged orphan containers or state mismatches remain.
- [ ] Maintenance log documents outcomes, incidents/rollbacks, and action items.

## 24. Self-Check Questions and Exercises

**Q1.** What is Docker live restore, and what events does it protect against?

**Q2.** Why does stopping `dockerd` not automatically kill container PID 1 on Linux?

**Q3.** Does live restore keep `docker ps`/`docker exec` working while the Docker daemon is down?

**Q4.** Distinguish live restore from the `unless-stopped` restart policy.

**Q5.** Can live restore keep container PIDs alive across a host reboot?

**Q6.** A container has a `healthcheck` and reported `healthy` before an outage. Can you assume it stays healthy during daemon downtime?

**Q7.** Give two examples where the app process stays alive yet HTTP clients cannot reach it.

**Q8.** Does Docker live restore support Windows containers? What about Linux containers on Docker Desktop for Windows?

**Q9.** Which JSON configuration enables live restore for Docker Engine, and where does the file typically sit on rootful Linux?

**Q10.** When toggling `live-restore` on Linux systemd, why is `reload` usually preferred over `restart`?

**Q11.** Which `docker info` field shows whether live restore is enabled? Why must you also check context?

**Q12.** Does `restart: always` in Compose automatically turn on daemon `live-restore`?

**Q13.** Per Docker Docs, why should you not trust live restore across major or multi-version upgrades?

**Q14.** Name two daemon-level changes that can prevent Docker from reconnecting to running containers.

**Q15.** Roughly how large is the default FIFO log buffer in live restore docs? What happens when it fills?

**Q16.** How does live restore's FIFO log buffer differ from `logging.options.max-buffer-size` in non-blocking mode?

**Q17.** Should you raise host-wide `pipe-max-size` to fix all log-blocking errors without testing?

**Q18.** Why does an existing container PID not guarantee the service meets its SLO?

**Q19.** When the daemon is down, pick an HTTP check method that does not depend on the Docker API.

**Q20.** Why is an application `instance_id`/start time needed to prove process continuity?

**Q21.** After `docker compose restart web`, which markers usually change? Does the daemon need to restart?

**Q22.** Does live restore prevent `docker compose down` from removing containers?

**Q23.** Does live restore apply to Swarm services? If a Swarm manager loses quorum, what governs behavior?

**Q24.** When the Docker daemon returns yet fails to recognize/manage old containers, what is the priority step?

**Q25.** Why is post-outage `docker events` insufficient to prove zero disruption occurred?

**Q26.** Can live restore replace database backups and multi-host HA?

**Q27.** Why never run `sudo systemctl restart docker` relying solely on `docker context show` when managing a remote Docker Engine?

**Q28.** If `docker info` shows `LiveRestoreEnabled=true` yet HTTP still fails during an outage, does that prove live restore was misconfigured?

**Q29.** Why does live restore not help you contain a compromised app while the Docker API is unresponsive?

**Q30.** Design a plan proving live restore succeeded on **process continuity** while still quantifying **service downtime**.

### Suggested Answers

1. A daemon option keeping running standalone containers alive during brief `dockerd` unavailability, avoiding process restarts across compatible daemon downtime.
2. Containers have their own Linux/runtime processes; if host/kernel/shims remain and the service manager does not kill them, they can keep running.
3. No. Docker CLI/Compose require the daemon API to manage containers.
4. Live restore tries to **preserve existing processes** across daemon downtime; restart policies **start a fresh process/container after exit** once the Engine enforces policies.
5. No. Host reboots stop the kernel and all processes; coming back up creates a fresh process, potentially via restart policy.
6. No. Docker health status is a snapshot; during downtime you need external probes.
7. Port forwarding/NAT interrupted; FIFO log blocking app threads; or broken database/network dependencies.
8. Unsupported for Windows containers; Docker Docs note it can work for Linux containers on Desktop for Windows, though VM restarts are a different case.
9. `{"live-restore": true}`; on rootful Linux usually `/etc/docker/daemon.json`.
10. `live-restore` reloads via `SIGHUP` without stopping the daemon; restarting creates unnecessary interruption.
11. `.LiveRestoreEnabled`; the client may point to a different local/rootless/remote daemon than the file you inspected.
12. No. Restart policy is service/container config; live restore is daemon config.
13. API/runtime/metadata changes can prevent daemon reconnection; Docker supports live restore only across patch upgrades under documented conditions.
14. Changing Docker bridge IP/CIDR and changing the graph/storage driver are two examples.
15. Roughly **64 KiB** default per Docker Docs; a full FIFO blocks stdout/stderr writes, hanging the app at logging calls.
16. The FIFO buffer sits between container stdout/stderr and an interrupted daemon log reader; non-blocking driver buffers sit at the logging driver layer and drop logs when full; never conflate them.
17. No. Admins must evaluate runtime/kernel/buffers, log rates, and memory budgets; raising a kernel limit does not guarantee fixing the root problem.
18. Processes can fail serving requests due to network issues, log backpressure, downstream outages, or app bugs; SLOs measure client outcomes.
19. Use `curl --max-time` from a host/external monitor targeting an authorized app/ingress endpoint.
20. A restarted app can return HTTP 200 with the exact same container name/ID; an in-RAM marker distinguishes old vs. new instances.
21. App `instance_id` and `started_at` change; the daemon **does not need to restart**.
22. No. `down` intentionally requests stopping/removing containers; live restore applies only to daemon unavailability.
23. No. Swarm tasks are governed by Swarm; losing manager quorum affects cluster management per Swarm rules.
24. Preserve evidence, never wipe state or randomly kill processes; check versions/network/storage/daemon logs and follow an admin-approved rollback or safe manual stop runbook.
25. The daemon cannot reliably record all events while down; rely on external monitoring and timelines.
26. No. Data durability/recovery and host HA are distinct requirements needing backups/replication/orchestration.
27. `docker context` switches the CLI's endpoint, **not the host targeted by a local `systemctl` command**; you could accidentally restart the local daemon.
28. No. Live restore does not guarantee uninterrupted networking, logging, or dependencies.
29. Losing the Docker API cuts off `stop`/`inspect`; you need independent host/network security telemetry and out-of-band controls.
30. Measure `instance_id`, `started_at`, container ID/PID/`State.StartedAt` before and after; simultaneously run timestamped external HTTP probes tracking latency/errors outside the daemon, log the timeline, and evaluate both criteria separately.

## 25. Synthesis Exercise: Interpreting a Daemon Outage Timeline

Suppose a test VM reports:

```text
10:20:00  docker info: live_restore=true
10:20:00  /identity: instance_id=ab12, uptime=361s, HTTP=200
10:20:01  systemctl restart docker (admin, lab VM)
10:20:02  docker ps: Cannot connect to Docker daemon
10:20:02  /identity: instance_id=ab12, HTTP=200
10:20:03  /identity: request timeout
10:20:04  /identity: request timeout
10:20:05  /identity: instance_id=ab12, HTTP=200
10:20:06  docker info: live_restore=true
10:20:06  docker inspect: same container ID, same StartedAt
10:20:08  /identity: instance_id=ab12, uptime=369s, HTTP=200
```

### Task A — Which Conclusions Are Supported?

There is strong evidence the **Python process was preserved** because `instance_id` and start time stayed identical and uptime kept climbing across the daemon restart. However, the HTTP path recorded **two measured timeouts**, so claiming "total zero-downtime" is **not supported**. The API was down at `10:20:02` and recovered by `10:20:06`.

### Task B — Why Can You Not Deduce the Cause of the Timeouts from This Timeline Alone?

Timeouts could stem from Docker port forwarding, networking, app scheduling, log backpressure, or an overly tight probe timeout. You need host/network/HTTP server logs, process telemetry, and service manager details; never assert the FIFO filled without log throughput/blocked-write evidence.

### Task C — What If the Marker Changed to `cd34` After Restart?

That proves the **application process restarted**; inspect unit/runtime/host events and container `StartedAt`. Getting HTTP 200 after a reboot/restart never proves live restore preserved the process. If the daemon still manages the container, compare `RestartCount`, though never rely on one metric alone.

### Task D — What If the Daemon Failed to Regain Management While HTTP Still Returned 200?

That is a **management recovery failure** even though the workload still serves. Preserve evidence and safe traffic, avoid spamming `up`/`rm`, and have admins investigate compatibility/bridge/storage/runtime issues and consider planned rollback or instance replacement. **Staying alive** and **remaining manageable** are two independent goals.

## Official References

- [Docker Docs — Live restore](https://docs.docker.com/engine/daemon/live-restore/): definition, enabling config, patch-upgrade limits, networking/storage, 64 KiB FIFO buffer, Windows containers, and Swarm.
- [Docker Docs — Docker daemon overview](https://docs.docker.com/engine/daemon/): `daemon.json`, rootful/rootless/Desktop locations, and option conflicts.
- [Docker Docs — `dockerd` CLI reference](https://docs.docker.com/reference/cli/dockerd/): `--live-restore`, `--validate`, options reloadable via `SIGHUP`, network/storage, and daemon API.
- [Docker Docs — Docker system info](https://docs.docker.com/reference/cli/docker/system/info/): `docker info`, `LiveRestoreEnabled`, and daemon info.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies, differences from live restore, and networking/input limits.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--restart`, `--rm`, and container lifecycle.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): service `restart`, healthchecks, logging, and ports.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): blocking/non-blocking delivery, log buffers, and rotation.
- [Docker Docs — Docker daemon troubleshooting](https://docs.docker.com/engine/daemon/troubleshoot/): daemon connectivity, config/permission issues, and host errors.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): selecting the right local/rootless/remote daemon.
- [Docker Docs — Docker Engine architecture](https://docs.docker.com/engine/docker-overview/): Docker client, daemon, and container/runtime model.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): managing projects via the Engine API.
- [Docker Docs — Swarm administration](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum and cluster task management behavior.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): Docker Engine settings and Desktop backend differences.

**Conclusion:** **Docker live restore reduces disruption caused by Docker daemon unavailability** by keeping standalone container processes running when host/kernel/runtime conditions permit; it **does not keep the Docker API up**, does not restart crashed apps, does not survive host reboots, does not work the same way for Swarm services, and does not guarantee uninterrupted networking/logging/reconnection across all environments. In operations, track **process continuity**, **service availability**, and **management recovery** as three separate measurable goals. Enable `"live-restore": true` on the right daemon, verify `LiveRestoreEnabled`, test daemon outages only on isolated VMs, and maintain external probes and rollbacks. For incompatible upgrades, host failures, or strict HA requirements, rely on maintenance windows, failover, and backups rather than a single flag.
