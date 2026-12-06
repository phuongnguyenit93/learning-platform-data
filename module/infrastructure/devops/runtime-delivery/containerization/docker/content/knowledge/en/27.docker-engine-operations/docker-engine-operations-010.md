# Engine Updates and Assessing Impact on Running Containers

A server is running an API, workers, and a database with Docker. The operations team needs to upgrade Docker Engine to receive security patches, yet services must maintain availability and lose no data. An administrator types `sudo systemctl restart docker`, sees the Docker CLI briefly lose connection, and wonders: **Were the processes inside the containers stopped? Did published ports stop serving? Does `restart: always` guarantee zero downtime? With `live-restore` enabled, can every component be upgraded without affecting applications?**

There is no single answer for every "Docker update." **Upgrading only the CLI**, **reloading `dockerd` config**, **restarting the daemon**, **upgrading Docker Engine and `containerd` packages**, **changing storage/network settings**, **updating Docker Desktop**, or **rebooting the kernel/host** are distinct events with different impact scopes. Even if a container keeps the same PID after the daemon returns, that does not prove there were no dropped packets, lost logs, or corrupted data transactions.

This lesson belongs to the **Docker Engine Operations** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Its goal is to establish an evidence-based risk-assessment and upgrade workflow across Docker Engine, containers, images, volumes, networks, BuildKit, Compose, resource limits, and supply-chain security.

After this lesson, learners will be able to:

- Distinguish the lifecycles of **Docker CLI, `dockerd`, `containerd`, container shims, and application processes**.
- Understand the capabilities, prerequisites, and limitations of **live restore** and **restart policies**.
- Inventory workloads, dependencies, data, published ports, versions, and rollback checkpoints before updating.
- Perform a dry-run/canary test in a **dedicated test VM**, without disrupting workloads used by others.
- Verify whether containers kept running or restarted, and validate data, network connectivity, healthchecks, logging, and dependent apps.
- Design planned maintenance for single-host Compose, Swarm, or Docker Desktop/rootless environments **without promising zero downtime without evidence**.

## 1. Which Component Does "Updating Docker" Actually Update?

The word "Docker" can refer to many programs and layers:

| Component | Role | Impact to assess when updating |
| --- | --- | --- |
| Docker CLI (`docker`) | Sends commands to the Docker API | Client/server API compatibility; does not upgrade the daemon |
| Compose CLI plugin | Resolves Compose model and calls Docker API | Differences in parsing/merging/config and deploy behavior |
| Buildx/BuildKit | Builds images, manages cache and build workers | Build cache, Dockerfile frontends, provenance, and secret mounts |
| Docker daemon (`dockerd`) | Manages containers, images, networks, volumes, and API | API outage during daemon reload/restart; container impact depends on config |
| `containerd` | Manages container runtime lifecycle and image tasks | Runtime changes can disrupt workloads; not identical to restarting `dockerd` alone |
| Container shim/runtime | Supports container process lifecycles | Whether processes survive daemon interruptions depends on components/runtime |
| Linux kernel/cgroups/namespaces | Enforces isolation, networking, resource limits | Reboots/kernel/cgroup changes stop all containers |
| Networking stack | Bridges, firewall/NAT, DNS, drivers, CNI/plugins per environment | May drop connectivity or alter reachability policies |
| Storage driver/volume backend | Image layers and attached external data | Driver compatibility, mounting, filesystem, and data durability |
| Docker Desktop | Bundle of app, Linux VM/WSL integration, and Engine | Updates may restart the VM, affecting all Linux containers |
| Application inside image | Business process inside the container | **Does not auto-update** just because Docker Engine was upgraded |

**First rule:** explicitly document which component is changing, before/after versions, which services may restart, and the OS maintenance mechanism. Never use "upgrading Docker doesn't affect containers" as a blanket guarantee.

## 2. Architecture: The Daemon Is Not the Application Process

A simplified model for Linux Engine:

```mermaid
flowchart TD
    CLI["Docker CLI / Compose"] -->|"Docker API"| D["dockerd"]
    D --> C["containerd"]
    C --> SHIM["Container shim / OCI runtime"]
    SHIM --> PROC["Process inside container"]
    PROC --> K["Linux kernel: namespaces, cgroups, networking"]
    D --> IMG["Image/content metadata"]
    D --> NET["Bridge, network/port configuration"]
    D --> VOL["Volume lifecycle"]
```

Actual mechanisms and processes can differ across Engine versions, runtimes, and platforms. This diagram separates the **control plane** from **workload processes**.

- **Control plane:** CLI/daemon creates, stops, inspects, attaches, builds, alters networks, and manages objects.
- **Data plane:** application processes serve HTTP, write data, and send packets using existing kernel resources.
- **Persistent state:** database records, volumes, or external storage with their own lifecycles and recovery mechanisms.

A daemon temporarily failing API requests **does not automatically mean** the app process was killed. Conversely, the app staying alive **does not prove** management, logging, `attach`, or networking continue working unchanged.

### Why Can You Not Rely Only on `docker ps`?

While `dockerd` is unavailable:

```bash
docker ps
```

will fail because the Docker CLI cannot reach the daemon, even if container processes are still running. Use signals **outside the Docker API** such as HTTP probes, external monitoring, host process inspection, or app telemetry to distinguish:

```text
Docker API unavailable
          ≠
Application unavailable
```

Still, both **can occur simultaneously** if a daemon restart stops the containers.

## 3. Event Matrix and Expected Impact

| Event | Docker API | Running containers | What to verify |
| --- | --- | --- | --- |
| Replacing only the Docker CLI binary | Daemon can stay running | Usually no direct lifecycle change | API compatibility, plugin versions |
| `dockerd` reloads a supported config | Brief management interruption possible | Usually no intentional container stop | Whether field reloaded, logs, and network |
| Restart `dockerd` without live restore | Unavailable during restart | **May be stopped and restarted** per daemon/restart policy | PID, `StartedAt`, `RestartCount`, HTTP downtime |
| Restart `dockerd` with compatible live restore | API temporarily unavailable | **May keep running** as processes | End-to-end traffic, logs, daemon reconnect |
| Upgrade `dockerd` package | May restart service | Depends on live restore and package scripts | Runtime dependencies, daemon config |
| Upgrade `containerd`/shim/runtime | Can disrupt multiple layers | **Not zero-downtime by default** | Version compatibility, task/shim behavior |
| Change network/bridge/storage config | May require restart | Live restore may fail to restore management cleanly | Port maps, overlay, networks, volumes |
| Host or VM reboot | Unavailable | **Container processes are stopped** | Post-boot restart, data integrity, readiness |
| Docker Desktop upgrade | VM/Engine may restart | Risk of stopping containers | Desktop release notes, VM lifecycle |
| `docker compose up -d` after update | API works once daemon is up | May create/recreate if model differs | Image/config diff and service availability |

This table indicates **tendencies and risks**; it never replaces compatibility docs for your exact version, OS, runtime, and patches.

## 4. Why Distinguish `reload` from `restart`?

On Linux with systemd, these commands have distinct purposes:

```bash
sudo systemctl reload docker
```

```bash
sudo systemctl restart docker
```

```bash
sudo systemctl daemon-reload
```

- `reload docker` asks the service to reload **settings supporting dynamic reload**, usually via a signal declared in the systemd service. Not all Docker settings may be changed while running.
- `restart docker` stops and starts the daemon service per unit/systemd policy; this event requires evaluating container impact.
- `daemon-reload` tells **systemd** to re-read unit files/drop-ins; it is **not** a command to restart or reconfigure `dockerd`.

### Do Not Guess Which Flags Are Reloadable

For example, changing logging defaults, registry settings, bridge addresses, storage drivers, or daemon flags can have version-specific application rules. Some values cannot safely change via `HUP` while containers run.

Proper workflow:

1. Read documentation and release notes for your **exact Engine version**.
2. Check startup flags and `/etc/docker/daemon.json` for conflicts.
3. Validate JSON/config if your `dockerd` supports it.
4. Reload only attributes confirmed by documentation.
5. Verify the configuration **actually took effect** via the Docker API and daemon logs.
6. If a restart is required, plan it as a change carrying downtime risk.

**Never run `restart docker` on a production host just to check whether an option took effect.**

## 5. What Is Live Restore?

Docker Engine on supported platforms offers the daemon option:

```json
{
  "live-restore": true
}
```

Meaning: when the **Docker daemon temporarily stops or becomes unavailable**, Docker can allow running **standalone containers** to continue executing without being stopped by normal daemon shutdown behavior.

```mermaid
sequenceDiagram
    participant Client as Client / Monitoring
    participant API as dockerd
    participant Shim as containerd / shim
    participant App as Application process
    Client->>API: Docker API request
    API->>Shim: Container lifecycle request
    Note over API: Daemon stops/temporarily unavailable
    Client--xAPI: API temporarily unreachable
    Note over Shim,App: With compatible live restore, process may keep running
    Client->>App: Direct HTTP to published endpoint
    App-->>Client: HTTP response if networking stays intact
    Note over API: Daemon restarts and reconnects when supported
    Client->>API: docker ps / inspect
```

**Live restore is not high availability:** it only mitigates part of the risk during daemon unavailability. It never replaces load balancers, replicas, host failover, backups, or rolling upgrade strategies.

### Core Limitations

- Does not protect workloads across **host/VM reboots, kernel panics, or power loss**.
- Not guaranteed across **upgrades to `containerd`/shim/runtime**, major config changes, or skipping multiple Engine versions.
- Does not guarantee the daemon can reconnect to every container if incompatible daemon options change.
- Does not preserve CLI/Compose operations while the daemon API is unresponsive.
- Does not guarantee continuous logging/attach; log pipelines can block if associated buffers fill.
- Does not upgrade running images or applications.
- Not an availability mechanism for **Swarm services**; service orchestration follows different rules.
- Does not create replicas when a host overloads or an app process crashes.

**Accurate statement:** enabling live restore can reduce disruption for standalone containers when **only the daemon changes and compatibility conditions hold**, yet it must be verified with real traffic in a matching environment.

## 6. How to Check Whether Live Restore Is Enabled

**Read-only** status commands:

```bash
docker version
docker info
```

On Docker CLI supporting `info` Go templates:

```bash
docker info --format '{{.LiveRestoreEnabled}}'
```

Expect `true` or `false` from the connected Engine. If the field is missing or differs by version, run plain `docker info` and read the corresponding line instead of guessing.

### Check the Right Docker Context

```bash
docker context show
docker context ls
```

`docker info` describes the **currently selected daemon**; it is not necessarily the daemon on the laptop running the terminal. Especially with remote SSH/TCP contexts or Docker Desktop, confirm **the exact host scheduled for maintenance**.

### Configuration Differs from Effective State

A `/etc/docker/daemon.json` containing:

```json
{
  "live-restore": true
}
```

is not sufficient proof the daemon is using that setting. Possible reasons:

- The daemon has not reloaded or restarted yet.
- The daemon launched with a different `--config-file`.
- Conflicting flags or unsupported options exist.
- You are querying a different Engine in **another Docker context**.
- The Engine is not running in the Linux standalone mode assumed by this lab.

Always verify via `docker info` on the real daemon.

## 7. Enabling Live Restore: Understanding Daemon Configuration Changes

On a Linux Docker Engine using standard daemon configuration, the key:

```json
{
  "live-restore": true
}
```

usually lives in `/etc/docker/daemon.json`. **Never overwrite the entire existing file** with just this JSON block, or you risk wiping registry mirrors, socket settings, logging policies, rootless/`data-root` configs, or active network/security settings.

Multi-field example:

```json
{
  "live-restore": true,
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

This is an **illustrative structure only**. Never copy it to production without checking logging driver policies. Update only approved fields and keep everything else intact.

### Validate Against Your Version

On `dockerd` binaries supporting it:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Validation checks the config without starting a second daemon, though exact validation coverage depends on version. It also does not replace checking for **conflicts with systemd unit flags** or real runtime compatibility.

If your Engine allows reloading this option, follow an approved daemon reload workflow on a test host; **always re-run `docker info`** to confirm. For non-reloadable changes, schedule a maintenance window to restart.

### Where Not to Apply This Template Verbatim

- Docker Desktop: updates/restarts Engine via app/VM; do not assume `systemctl` on macOS/Windows hosts.
- Rootless Docker: config may sit in the user's home directory, with a user-level systemd service.
- Swarm services: use orchestration workflows rather than relying on live restore for rollouts.
- Managed/container platforms: Engine config may be provider-managed; never edit manually.

## 8. Live Restore Is Not a Restart Policy

A container may be launched with:

```bash
docker run -d \
  --restart unless-stopped \
  --name example-worker \
  alpine:3.21 \
  sleep 3600
```

`--restart unless-stopped` is a **policy to restart the container under conditions enforced by Docker**, not a mechanism to keep processes running uninterrupted while the daemon stops.

| Question | Live restore | Restart policy |
| --- | --- | --- |
| Purpose | Keep running container processes alive across some daemon outages | Restart containers when exit conditions apply |
| Keeps same process/PID? | Possible in supported cases | **No**, if the process stopped and must start fresh |
| Can downtime occur? | **Yes**; networking/logging/host are not guaranteed | **Yes**, due to stop and startup phases |
| Effect across host reboot? | Does not preserve processes across reboot | Can start containers again after boot per policy |
| Effect when app crashes? | Does not fix or restart crashed apps | Can restart depending on policy |
| Guarantees readiness? | No | No |
| Guarantees database integrity? | No | No |

### Common Policies

```text
no
on-failure[:max-retries]
always
unless-stopped
```

- `no`: no automatic restarts via restart policy.
- `on-failure`: typically restarts on non-zero exit under applicable rules; not a post-reboot auto-start policy for everything.
- `always`: typically restarts per daemon policy, though manual stops follow specific rules until the daemon restarts or the container is manually started.
- `unless-stopped`: similar restart behavior for normal workloads, while honoring prior explicit stops per Docker semantics.

**Details depend on version/runtime and stop scenario.** Do not switch every production container to `always` out of upgrade anxiety; define explicit desired behavior for host reboots, app crashes, manual stops, and maintenance.

## 9. A Running Container Does Not Mean a Healthy Workload

After an Engine upgrade, a container may report:

```text
State.Status = running
State.Running = true
```

yet the real application still fails because:

- TCP listeners lost routes/firewalls or backend DNS failed.
- The database is unavailable or schemas mismatch.
- Application threads blocked on logging output/buffers.
- Changed resource limits altered memory/CPU pressure.
- Network plugins or volume drivers lost connections.
- Healthcheck commands are failing.
- TLS/certificates/mTLS depend on host clock, trust store, or network changes.
- Connections to registries/message brokers slowed down or hit altered firewall rules.
- Container PID 1 still exists yet deadlocked.

### Four Evidence Layers to Monitor

| Layer | Example measurements |
| --- | --- |
| Host/daemon | `systemctl status docker`, daemon journal, Docker API response |
| Container lifecycle | Container ID, `.State.Pid`, `.State.StartedAt`, `.RestartCount` |
| Data plane | External HTTP/TCP health probes, request success/error rates, latency |
| Data/dependencies | Database transactions, volume integrity, queue lag, upstream/downstream health |

**Never declare "zero downtime" from a single post-maintenance `docker ps` snapshot.** If your SLO requires uninterrupted service, run continuous probes and define clear error/latency thresholds.

## 10. Factors That Make Live Restore Insufficient

Three groups deserve special attention.

### 10.1. Major Daemon Configuration Changes

Changing storage drivers or bridge addresses, for instance, can prevent the new daemon from managing old state as expected. Docker has reconnect limits when core daemon options change. Treat network/`data-root`/storage maintenance as a **planned migration**, not a simple daemon reload.

### 10.2. Runtime Dependency Changes

Linux Docker Engine packages often depend on `containerd.io`, `runc`, and shim processes. A package upgrade can restart associated services or alter runtime state. **Do not assume `live-restore` guarantees protection if package scripts upgrade `containerd`/shims simultaneously.**

### 10.3. Logging While the Daemon Is Unavailable

With some logging/attach setups, stdout/stderr flows through pipelines managed by the Docker daemon. If the daemon stays down too long, buffers can fill and processes writing logs can **block** or experience indirect degradation.

For log-heavy apps, test sufficiently long daemon outage windows and measure app behavior rather than running a single HTTP check right after restart.

### 10.4. Swarm or Orchestrators

Swarm service tasks follow reconciliation/scheduling rules; standalone live restore never replaces node draining, replica placement, rescheduling, and service health orchestration.

**Rule:** the more layers upgraded together, the less reliable the assumption that "all containers will stay untouched."

## 11. Classifying Risk by Workload

Before maintenance, build an inventory:

| Workload | Disruption tolerance | Data state | Strategy |
| --- | --- | --- | --- |
| Stateless HTTP API, multiple replicas across hosts | Can tolerate losing one node if capacity suffices | External DB/cache | Rolling host maintenance, LB health checks |
| Stateless API with single container on one host | High risk of downtime | External DB | Maintenance window or add standby |
| Queue worker | Retryable if idempotent | Queue/external state | Drain jobs, handle ack/visibility timeouts |
| Single-node database using local volume | **High risk** | Persistent volume/WAL | Consistent backups/restore tests, downtime/HA plan |
| Local cache | Can tolerate loss depending on policy | Cache data | Evaluate warmup and failover |
| Single reverse proxy | Single point of failure | Configs/certs | Redundant ingress or outage window |
| Observability/log collector container | Telemetry loss blinds monitoring | Buffers/remote store | Out-of-band monitoring, retention |
| Host-hosted registry/private builder | Can block deploys/builds | Images/cache | Maintenance schedule, artifact backups |

For each service, ask: **Is there a standby replica on another host? Has failover been tested? What data must stay consistent? Do healthchecks reflect real readiness?**

With only one host and one container, **never promise zero downtime based on live restore alone**. It reduces risk, yet lacks an independent fault domain.

## 12. Inventorying Versions, Contexts, and Plugins Before Upgrading

Common read-only commands:

```bash
docker context show
docker version
docker info
docker compose version
docker buildx version
```

Record:

- Client version and Server/Engine version.
- Client/server API versions and compatibility levels.
- Docker context/host/socket.
- Compose plugin and Buildx plugin versions.
- Docker root dir/`data-root`, storage driver, cgroup driver/version.
- Default logging driver.
- Active network drivers and volume plugins.
- Rootless mode or Docker Desktop/VM mode.
- Whether live restore is currently enabled.
- Container runtime details in Engine info.

### Why Does API Compatibility Matter?

CLI/Compose are **clients** talking to the daemon via API. Upgrading only the CLI ahead of the daemon—or running an old CI client against a new server—can cause commands to:

- Be rejected for unsupported API versions.
- Lack newer flags/features.
- Interpret Compose config/build options differently.
- Break automation even while containers keep running.

**You do not always have to upgrade every client simultaneously, yet you must check release compatibility matrices and run smoke tests on real workflows** like `compose config`, `ps`, `pull`, `build`, `inspect`, and deployment scripts.

## 13. Inventorying Containers and Actual Runtime Config

Never look solely at service names in a Compose file. Actual deployed state can drift over time.

**Read-only** commands:

```bash
docker ps --no-trunc
docker ps -a
docker stats --no-stream
docker system df
docker network ls
docker volume ls
```

Inspect a specific container:

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}} imageID={{.Image}}' \
  CONTAINER_NAME
```

And:

```bash
docker inspect --format \
  'restartPolicy={{json .HostConfig.RestartPolicy}} mounts={{json .Mounts}} ports={{json .NetworkSettings.Ports}}' \
  CONTAINER_NAME
```

`CONTAINER_NAME` is a placeholder. **`docker inspect` can expose sensitive data**, especially environment variables, mounts, and labels. Never dump raw output into public issues or CI logs.

### Signs of Drift

- Image tag changed while the running container still uses an old image ID.
- Actual published ports no longer match Compose files.
- Container bind-mounts a host path that was moved.
- Restart policy was changed manually outside deployment files.
- Volume name differs because the Compose project name changed.
- Legacy network plugins or firewall rules modified outside Docker.
- Container already had elevated exit/restart counts prior to maintenance.

**Capturing a baseline before changes** distinguishes pre-existing issues from upgrade-induced regressions.

## 14. Storage and Data: Backups Are Not Image Copies

Docker spans multiple data layers:

```text
Image layers         → artifacts pullable/rebuildable by digest
Container writable   → temporary data tied to one container
Named volumes        → data with lifecycle independent of containers
Bind mounts          → data residing on the Docker host
External storage     → databases/object/NFS/CSI/external volume drivers
Daemon data-root     → Engine metadata, image/container state, volume backend
```

Plan separately for each type.

### Before Upgrading

1. Identify databases, uploads, queues, state, and where real data lives.
2. Take **application-consistent backups**: DB dumps/snapshots coordinated with WAL/quiescing where needed.
3. Verify **restore** capability in an isolated environment—not just file existence.
4. Record volume IDs/names, mount targets, encryption/ACLs, and shared storage settings.
5. Store deployment configs, Dockerfiles/image digests, and daemon/service options through controlled channels.
6. Verify storage driver, filesystem, and `data-root` compatibility across Engine/kernel updates.
7. Prepare a rollback plan in case package downgrades are unsupported due to metadata/runtime changes.

**Never back up volumes with a raw `cp -a /var/lib/docker` while the Engine is actively writing.** Raw `data-root` copies can be inconsistent and are unsafe as database backups. Never edit internal metadata under `/var/lib/docker` manually to "fix" an upgrade.

### Accidental Data Deletion Is a Maintenance Hazard

Avoid commands like:

```bash
docker system prune --all --volumes
docker compose down -v
docker volume prune
```

inside an Engine update procedure unless part of a **separately approved** cleanup change. They are not required upgrade steps and can wipe data or rollback artifacts.

## 15. Image Pinning and Rollback Readiness

Upgrading Docker Engine **does not automatically upgrade application images**. Even if `latest` moves in a registry, running containers continue using the artifact they were created from.

For example:

```bash
docker inspect --format '{{.Image}}' CONTAINER_NAME
```

returns the actual image ID attached to the container. On new deployments, avoid mutable tags by pinning approved digests:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<VERIFIED_DIGEST>
```

`<VERIFIED_DIGEST>` is a placeholder only; never copy verbatim to run.

### Two Distinct Types of Rollback

- **Application rollback:** redeploy the last known good image digest/Compose model and restore data if schema migrations require it.
- **Docker Engine rollback:** revert to the prior daemon/runtime/package version, subject to state, driver, and package-script compatibility.

Engine rollback **is not always as simple as reinstalling the old package**. If metadata/storage formats changed, downgrades may be unsupported or worsen failures. Read release notes, test in a VM, and keep host restore/migration options ready.

## 16. Networking and Firewalls After an Upgrade

Docker Engine manages bridge interfaces, network namespaces, published ports, firewall/NAT chains, and container DNS. An Engine or host firewall update can disrupt reachability even when the application PID never changes.

### Scenarios to Verify

| Scenario | Possible symptom |
| --- | --- |
| Bridge interface or subnet changed | Container-to-container or outbound routing breaks |
| Firewall backend/iptables/nftables policy changed | Host published ports become unreachable from clients |
| Host IP forwarding/firewall altered | Containers fail reaching Internet or NAT breaks |
| Network plugin/overlay error | Service discovery or cross-host traffic drops |
| DNS configuration altered | Containers fail resolving hostnames |
| IPv4/IPv6 behavior altered | Clients on one IP family cannot connect |
| Proxy/reverse proxy not ready | HTTP 502/503 despite main container running |
| Host reboot clears ephemeral port/network state | Connections must be re-established |

### Test Along Every Traffic Path

```text
Client → host published port → container process
Container A → Docker network DNS → Container B
Container → gateway/NAT → external service
External dependency → return path
```

Test **both inbound and outbound** in the target environment, not just `curl localhost` on one container. Behind load balancers, probe from **outside the host** to catch firewall/routing issues.

## 17. Logging and Observability When `dockerd` Drops Connection

Logging driver choices and app output volume shape risk during daemon outages.

### Why Does Log Throughput Matter?

When `dockerd` temporarily stops reading logs and buffers are bounded, an app writing continuously to stdout/stderr can hit backpressure. It may:

- Block on log write calls.
- Spike request latency.
- Trigger timeouts and upstream errors.
- Lose logs during the investigative window.
- Appear "still running" while failing SLOs.

Exact behavior depends on logging driver, daemon/container runtime, delivery mode, and version. Never assume one fixed buffer number fits all Engines.

### Evidence to Capture

- External request latency and error rates before–during–after daemon restart.
- Timestamps when Docker API dropped and recovered.
- Application logs/metrics from non-Docker-API pipelines if available.
- Docker daemon and containerd journals.
- `RestartCount`/`StartedAt` and health histories.
- Log volume/retention and disk pressure.

**Never let both observability and the app depend solely on the daemon being upgraded.** Critical workloads need out-of-band external monitoring.

## 18. Cgroups, Resource Limits, and Container Runtime

A new Docker Engine or kernel version can alter how resource limits are observed or enforced if the host changes cgroup modes or runtimes.

Parameters to verify:

```text
Memory limits
CPU quotas / cpuset
PIDs limit
OOM-kill behavior
Cgroup driver/version
Ulimits
Seccomp/AppArmor/SELinux
User namespaces / rootless
```

In Docker CLI:

```bash
docker info
docker stats --no-stream
```

Inspect one container:

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanoCpus={{.HostConfig.NanoCpus}} pidsLimit={{.HostConfig.PidsLimit}}' \
  CONTAINER_NAME
```

**Presence in a manifest does not guarantee identical enforcement on every kernel/platform.** Beyond `inspect`, measure actual resource usage and OOM events; if package upgrades involve a host reboot/kernel update, testing new cgroups is vital.

### Never Fix Resource/Runtime Errors by Disabling Protections

If after an upgrade a service fails to start due to seccomp, capabilities, or cgroup permissions, never add `--privileged` or disable LSMs across workloads. Diagnose the exact API/kernel/runtime change and apply narrow, approved policy updates.

## 19. Docker Compose: What Happens During an Engine Upgrade?

Compose is a CLI plugin calling the Docker API. Restarting the daemon does not mean Compose ran `up`, `down`, or recreated the project. Still, accompanying changes can cause the next Compose command to create/recreate containers.

### Distinguish Commands

| Command | Meaning | Risk |
| --- | --- | --- |
| `docker compose config` | Parses and prints resolved model | Can expose interpolated values |
| `docker compose ps` | Lists project containers | Fails while daemon is unavailable |
| `docker compose restart` | Restarts existing service containers | Causes downtime; does not apply all new configs |
| `docker compose up -d` | Reconciles service state/model | May create/recreate if config/image differs |
| `docker compose up -d --build` | Builds then brings up | May alter images and recreate outside upgrade scope |
| `docker compose down` | Stops/removes project containers/networks per semantics | Causes downtime; not an Engine update step |
| `docker compose down -v` | Also cleans volumes per command scope | **Data-loss risk** |

### Rules During Engine Maintenance

- **Never** run `docker compose down` just to upgrade the Docker daemon.
- After maintenance, use `ps`, `inspect`, healthchecks/logs, and probes to confirm state before running `up`.
- If Compose files, image digests, or `.env` changed since the last deploy, `up -d` may **recreate** a service; never treat it as a read-only check.
- For stateful workloads, assess app migrations, volumes, stop grace periods, and backups before reconciling.
- `healthcheck` does not automatically replace an unhealthy container with a fresh instance after an Engine upgrade.

### Multi-File Compose Setups

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  ps
```

Use the **exact file set, project name, and profiles** of the active deployment. If deployment used `COMPOSE_FILE`, `-p`, or `--project-directory`, running commands from another folder can make containers appear "missing."

## 20. Swarm and Multi-Host: Drain Workloads Properly

In a Swarm cluster, a host undergoing upgrade may run **Swarm service tasks** and **standalone containers** together. For Swarm services, a standard strategy is draining the node from a manager:

```bash
docker node update --availability drain NODE_NAME
```

This belongs to **managed Swarm operations** and reschedules service tasks onto eligible nodes. **Never run it without checking placement constraints, capacity, and storage**, or you risk disruptions or leaving services with no valid nodes.

### Key Facts to Understand

- **Drain moves Swarm tasks only**; it does not migrate containers managed by `docker run` or standalone Docker Compose.
- A service using a local named volume or bind mount on the old node may **not carry its data** automatically to the new node.
- Service replicas need spare capacity and readiness before draining a node.
- Manager quorum/availability must be preserved when updating manager nodes.
- Post-maintenance, confirm tasks are running and services converged.
- Live restore must never substitute for Swarm upgrade orchestration.

Conceptual cycle:

```mermaid
flowchart TD
    B["Baseline health, quorum, data backups"] --> C["Drain 1 node (if Swarm)"]
    C --> R{"Replicas healthy on other nodes?"}
    R -->|No| STOP["Halt rollout, restore capacity"]
    R -->|Yes| U["Upgrade target node per runbook"]
    U --> T["Verify Engine + service tasks"]
    T --> A["Return node to active per workflow"]
    A --> N{"More nodes to upgrade?"}
    N -->|Yes| C
    N -->|No| DONE["Finish, archive evidence"]
```

With single-host Docker Compose, there is no automatic mechanism to drain workloads to another machine just because `compose.yaml` defines multiple services.

## 21. Docker Desktop and Rootless Engine: Never Apply Linux systemd Runbooks Blindly

### Docker Desktop

On macOS/Windows, Docker Desktop runs Linux containers inside a VM/WSL-like environment. Updating Docker Desktop can replace both the Engine and the Linux VM. **Standalone container live restore is not guaranteed to survive a VM restart.**

When testing Desktop updates:

- Read release notes and backup policies for the target Docker Desktop version.
- Verify images/volumes inside the Linux VM and take appropriate backups.
- Ensure no critical unbacked container exists only on a laptop.
- Expect VM/container restarts during maintenance.
- Re-check file sharing, host ports, DNS, proxies, and volume permissions post-update.
- Never run `sudo systemctl restart docker` on a macOS host thinking it updates the Desktop Engine.

### Rootless Docker

Rootless Engines run via user-specific services/contexts, such as a systemd user service on some Linux distros:

```bash
systemctl --user status docker
```

Daemon config may live under the user's home directory instead of `/etc/docker/daemon.json`, and sockets/contexts differ from rootful Engine. **Never run `sudo systemctl restart docker` by habit** when the real workload runs in a rootless daemon.

Especially when changing user namespace/cgroup modes, verify UID mapping, bind mount permissions, ports, and startup after login/reboot.

## 22. Designing Maintenance Windows Around Fault Tolerance

A practical decision table:

| Condition | Strategy to consider |
| --- | --- |
| Updating only CLI plugin, daemon unchanged | Controlled client swap; test API/Compose commands |
| Patching `dockerd`, standalone Linux, compatible live restore | Canary test same version; measure downtime and logs |
| Updating `containerd`/runtime as well | Maintenance with redundancy or expect restarts per test results |
| Host reboot / kernel patch | Drain/failover or maintenance window; startup/restore checks |
| Single-host production | Declare risk/downtime budget, backups, rollback plan |
| Distributed stateless replicas across hosts | Rolling updates node by node after readiness |
| Single-instance local DB | Consistent backup, recovery test, and data-service plan |
| Multi-node Swarm | Drain one node at a time, verify capacity/quorum, task health |
| Docker Desktop developer workstation | Save data and accept VM restart |
| Rootless Engine | User-service-specific runbook; UID/cgroup/network tests |

### SLO Parameters to Define

- **RTO:** maximum acceptable time to restore service.
- **RPO:** maximum acceptable data loss upon recovery.
- **Maintenance budget:** acceptable error rate/latency during maintenance.
- **Canary stop conditions:** signals forcing an immediate rollout halt.
- **Rollback checkpoint:** known-good state and artifacts for recovery.

Never claim "the upgrade will take exactly 30 seconds" without measuring on the actual workload/host. Package download times, restarts, filesystem recovery, and database readiness vary widely.

## 23. Pre-Maintenance Technical and Coordination Checklist

| Area | What to verify |
| --- | --- |
| Scope | Which host/context/node, before/after Engine versions, package list |
| Version | Release notes, API compatibility, deprecations, plugin/runtime matrix |
| Workloads | `docker ps -a`, Compose projects, Swarm tasks, one-off jobs |
| Availability | Replicas, LB, readiness, failover, capacity |
| Storage | Named volumes, bind mounts, backups, restore tests |
| Networking | Bridges, host port mappings, firewall rules, DNS, overlay plugins |
| Security | Daemon TLS/socket auth, seccomp/LSM, capabilities, rootless settings |
| Logging | Driver, retention, external monitoring, expected outage gaps |
| Resources | Disk space, image/cache storage, cgroups, memory/PID limits |
| Live restore | Enabled **and** tested on matching compatible version/scenario? |
| Restart policy | Not confusing post-outage restarts with continuous processes |
| Change approval | Owner, maintenance window, rollback authority |
| Recovery | Package/runtime rollback plan, host restore, immutable images |
| Validation | External probes, transaction tests, container PID/`StartedAt`, data checks |
| Incident | Contact channels, on-call owner, stop criteria, and escalations |

When critical data lacks a verified restore test, an urgent security patch may still proceed per organizational risk policy, yet **never pretend an untested backup is sufficient**.

## 24. Canary Scenario in a VM: Observing Containers During a Daemon Restart

**This entire lab is exclusively for a dedicated test Linux VM/host under your full control running nobody else's workloads.** Never run it on production, shared CI runners, or a Docker Desktop VM lacking recovery.

We will use:

- An Nginx container serving HTTP on the host loopback.
- An Alpine worker writing heartbeats into a named volume.
- Two checks: container state and external HTTP responses.
- One **planned** `dockerd` restart, only if the VM operator verified live restore and recovery.

### Why Test Inside a Dedicated VM?

Commands acting on the daemon service affect **every container on the same Docker Engine**. Dedicated lab containers **are not isolated from the daemon** if the VM is shared with other workloads.

### Prerequisites

1. Linux VM with Docker Engine; Compose is not required for this lab.
2. Admin access to the VM, snapshot/recovery mechanism, and backup console/SSH.
3. Docker context points to the **test VM**.
4. Zero production workloads on that Docker Engine.
5. Port `18110` is free; names `engine-update-web`, `engine-update-worker`, and volume `engine-update-lab-state` do not exist.
6. Ability to pull `nginx:alpine` and `alpine:3.21`; zero real credentials.
7. Clear awareness that **restarting the daemon can disrupt containers**, even with live restore enabled, if runtime/package/config conditions are not met.

**Note:** Do not run real package upgrades in the lab if you only want to test daemon restart impact. Restarting the daemon is a **component simulation**; it does not cover `containerd`, kernel, or Docker Desktop upgrades.

## 25. Lab Step 1: Create HTTP Container and Volume-Writing Worker

### 25.1. Confirm Docker Context/Engine

```bash
docker context show
docker version
docker info --format '{{.LiveRestoreEnabled}}'
```

If unsure whether this is an isolated VM, **stop the lab here**. Never test daemon restarts on a machine running anyone else's workloads.

### 25.2. Create Named Volume

```bash
docker volume create engine-update-lab-state
```

This volume observes data persistence; it **holds no real data**.

### 25.3. Run Nginx HTTP

```bash
docker run -d \
  --name engine-update-web \
  --restart unless-stopped \
  -p 127.0.0.1:18110:80 \
  nginx:alpine
```

The port binds only to the **Docker host VM's loopback** as supported. Never expose it on a public host interface for testing.

### 25.4. Run Heartbeat Worker

```bash
docker run -d \
  --name engine-update-worker \
  --restart unless-stopped \
  --mount type=volume,src=engine-update-lab-state,dst=/data \
  alpine:3.21 \
  sh -c 'while :; do date -u +%Y-%m-%dT%H:%M:%SZ >> /data/heartbeat.log; sleep 2; done'
```

The worker appends a timestamp roughly every two seconds to the volume. It needs no network or public port to write data, though it receives default networking unless restricted; this lab holds no sensitive data.

For tighter network isolation, pass `--network none` **at creation time** for file-only workers. Do not add flags after creation assuming existing config changes.

### 25.5. Verify Immediately After Creation

```bash
docker ps --filter name=engine-update-
curl --fail --show-error http://127.0.0.1:18110/
docker exec engine-update-worker tail -n 5 /data/heartbeat.log
```

Expected:

- Nginx returns default HTML.
- Worker writes timestamps to `/data/heartbeat.log`.
- Both containers are running.

If the host lacks `curl`, use an equivalent HTTP client on the **VM**; do not install or alter system packages on a real host just for a lab.

## 26. Lab Step 2: Record Baseline Before Restarting

Inspect container IDs and process state:

```bash
docker inspect --format \
  'name={{.Name}} id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-web
```

```bash
docker inspect --format \
  'name={{.Name}} id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-worker
```

Save these parameters in a **safe note with no secrets**. On your dedicated VM, keep the note outside the Docker daemon so you can compare while the API is down.

### Probe HTTP Directly While the Daemon May Be Absent

In a terminal **on the VM**, start a probe loop:

```bash
while :; do
  date -u +%H:%M:%S
  curl --max-time 2 --silent --output /dev/null \
    --write-out 'HTTP %{http_code}\n' \
    http://127.0.0.1:18110/ || echo 'HTTP probe failed'
  sleep 1
done
```

This loop does not depend on the Docker API; it calls the host published port directly. Stop with `Ctrl+C` when done.

**Measurement definition:** if a request fails or latency spikes beyond threshold, disruption was observed from the probe location. A 1-second probe loop **cannot rule out sub-second outages** occurring between polls.

### Check Heartbeat

Before restarting, check the tail of the log:

```bash
docker exec engine-update-worker tail -n 10 /data/heartbeat.log
```

While the daemon is unresponsive, `docker exec` will fail; **do not treat `docker exec` failing as proof the worker stopped writing**. Inspect the volume once the daemon returns and compare timestamp gaps.

## 27. Lab Step 3: Assess Before Restarting the Daemon

Do not enable `live-restore` by overwriting daemon config carelessly. If the VM's:

```bash
docker info --format '{{.LiveRestoreEnabled}}'
```

returns `true`, you can run the **simulated daemon restart** per lab rules. If it returns `false`, restarting will likely stop containers and must be treated as a **downtime test**; do not proceed without VM recovery/approval.

### Check the VM's systemd Services

```bash
systemctl status docker
systemctl status containerd
```

If the host does not use systemd, **do not** run the `systemctl` commands below. If `containerd` is a separate service, **do not restart it at the same time** in this lab; keep the variable isolated to `dockerd`.

### Daemon Restart Command — Only on an Authorized Lab VM

```bash
sudo systemctl restart docker
```

**Warning:** This affects the **entire Docker Engine on the VM**, not just the two lab containers. If you have not confirmed an isolated VM, admin access, and recovery plan, **do not run it**. It can interrupt the Docker API and stop/restart containers depending on config/runtime.

If `systemctl restart` fails or the daemon does not recover, use the **VM console and service journal** to recover per runbook; never blindly repeat restarts.

### The Most Important Evidence Is in the Probe Terminal

Watch the HTTP status sequence in the `curl` terminal:

- If HTTP succeeds continuously across the daemon restart, that **supports** the hypothesis that the data plane stayed up at that probe point/interval.
- If errors or timeouts appear, record an outage—even with `live-restore=true`.
- If the daemon returns yet HTTP keeps failing, inspect port mappings, networking, and processes.
- Never intentionally hold the daemon down for long just to "raise difficulty" without monitoring buffer/log pressure and having recovery ready.

## 28. Lab Step 4: Compare Container State After the Daemon Returns

Once the Docker API reconnects:

```bash
docker version
docker ps -a --filter name=engine-update-
```

Re-read identity/lifecycle:

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-web
```

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-worker
```

Compare against baseline:

| Field | Interpretation |
| --- | --- |
| Container ID | If unchanged, still the same container object |
| `.State.Pid` | If changed, the host process was likely recreated |
| `.State.StartedAt` | If changed, the container experienced a new start event |
| `.RestartCount` | If incremented, a restart was recorded per Engine semantics |
| `.State.Status` | `running`/`exited`, though insufficient alone to prove readiness |
| HTTP probe history | Impact on one endpoint at the observed probe interval |
| Worker heartbeat gap | Impact on file-writing process during daemon outage |

**Never treat an unchanged PID alone as infallible proof:** the kernel can reuse PIDs under certain conditions. Combine container ID, `StartedAt`, `RestartCount`, timestamps, and HTTP probes for stronger evidence.

### Check Volume Data After the Test

```bash
docker exec engine-update-worker tail -n 15 /data/heartbeat.log
```

If the worker stopped/restarted, timestamps may show a gap. If it survived the daemon outage, timestamps generally continue uninterrupted; still check for clock drift/time sync or blocked loops.

**Lab limitation:** HTTP success and heartbeats do not prove database transaction durability, storage failover behavior, or `containerd` package upgrade resilience. Those require separate tests.

## 29. Lab Step 5: Clean Up Only Lab-Created Resources

Stop and remove only the two verified lab containers:

```bash
docker stop engine-update-web engine-update-worker
docker rm engine-update-web engine-update-worker
```

Only once certain the volume is the **disposable lab volume with no needed data**, remove it:

```bash
docker volume rm engine-update-lab-state
```

If the volume is still attached to another container, Docker reports it in use; **do not force-delete or prune the whole host**.

Do not clean base images or `data-root` out of habit. You do not need to revert `live-restore` after the lab if it was already part of the VM's baseline; daemon config must match the VM owner's policy.

## 30. Upgrading Engine in Linux Production: Safe Runbook Framework

This is a **process framework**, not copy-paste commands for an unknown production environment. Package managers and unit names differ across Debian, Ubuntu, RHEL, rootless setups, and other distributions.

### Phase A — Pre-Change Preparation

1. Select the **exact target version**; read release notes and security fixes.
2. Check packaging and version compatibility across `docker-ce`, CLI, `containerd.io`, Buildx, Compose plugin, runtime, and kernel.
3. Capture config snapshots/baselines (via secure channels), containers, networks, volumes, and daemon info.
4. Take consistent backups of critical data and test restoring.
5. Rehearse the exact upgrade path on an **equivalent VM/canary node**.
6. Prepare the maintenance window, on-call owner, approvals, and rollback decision points.
7. For distributed workloads, drain/shift traffic via orchestrator/load balancer before touching the node.
8. Verify disk space, package repositories, signature trust, DNS, and registry reachability.

### Phase B — Apply Engine Update Within Approved Scope

On Debian/Ubuntu using APT, **read-only commands** reveal package versions:

```bash
apt-cache policy docker-ce docker-ce-cli containerd.io
```

```bash
dpkg-query -W docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Actual upgrade commands depend on **available version strings**, package pinning, repositories, and OS unit scripts. Because installing packages can stop/restart the daemon/runtime, execute via your organization's runbook instead of running an uncontrolled `apt upgrade`.

**Do not** assume live restore will keep everything alive simply because the package manager says it is upgrading `docker-ce`: `containerd`/kernel updates or daemon flag changes can alter behavior.

### Phase C — Post-Update Verification

On Linux hosts using systemd:

```bash
systemctl status docker
systemctl status containerd
```

```bash
docker version
docker info
```

Check workloads too:

```bash
docker ps -a
docker network ls
docker volume ls
```

Plus **external probes** from monitoring/LBs/clients, data transaction tests, healthchecks, traffic metrics, and log collection.

### Phase D — Return to Normal Operations

- Confirm service capacity and replica counts.
- Re-enable LB traffic or return Swarm nodes to active **only after** all checks pass.
- Monitor through an observation window suited to workload and SLO.
- Record versions, hosts, artifact digests, downtime/error evidence, and anomalies.
- Retain backup/rollback resources until the change meets completion criteria.

**Never mark maintenance "successful" solely because `systemctl status docker` shows `active (running)`.** Both application-level and data-level validation are mandatory.

## 31. Node-by-Node Upgrade Sequence When High Availability Is Required

For application instances genuinely distributed across multiple hosts, structure the rollout:

```mermaid
flowchart TD
    PLAN["Check SLO, replicas, backups, and rollback readiness"] --> CANARY["Upgrade canary node"]
    CANARY --> VERIFY{"API, traffic, storage, logs OK?"}
    VERIFY -->|No| HALT["Halt rollout, diagnose/rollback"]
    VERIFY -->|Yes| DRAIN["Drain / shift traffic off next node"]
    DRAIN --> UPDATE["Upgrade Engine + runtime on node"]
    UPDATE --> POST["Verify node + workloads"]
    POST --> READY{"Ready for traffic?"}
    READY -->|No| HALT
    READY -->|Yes| NEXT{"More nodes?"}
    NEXT -->|Yes| DRAIN
    NEXT -->|No| DONE["Close change and archive evidence"]
```

Key precautions:

- Never upgrade **all nodes simultaneously** if SLOs require preserving capacity.
- Never drain a Swarm manager if it breaks quorum.
- Never reschedule a database with a local volume onto another host assuming data moves automatically.
- For queues/jobs, manage in-flight work, acks, retries, and idempotency.
- For ingress, plan connection draining and TLS session/retry behavior.
- For rollback, downgrading a node may be incompatible if state/schemas changed; test beforehand.
- After each node, verify monitoring, network reachability, and storage before moving to the next.

If you lack independent fault domains, apply this diagram only where real infrastructure supports it; never use it to claim HA on a single host.

## 32. When the Daemon Fails to Come Up After Upgrade: Evidence-First Recovery

Symptom:

```text
Cannot connect to the Docker daemon
```

does not pinpoint one root cause. It may stem from:

- `dockerd` is not running.
- Docker context/`DOCKER_HOST` points to the wrong daemon.
- Unix socket/TCP endpoint missing or lacking permissions.
- `daemon.json` invalid JSON or deprecated/unsupported option.
- Duplicate/conflicting declarations between config file and startup flags.
- Storage driver/metadata unreadable or host disk full.
- `containerd` or runtime dependencies unavailable.
- Firewall/TLS cert/network path to remote Engine broken.
- Bad systemd unit/drop-in.
- Kernel/cgroups/LSM incompatibility.
- Docker Desktop VM not started or broken.

### Permitted Read-Only Commands on Linux systemd

```bash
systemctl status docker --no-pager
systemctl status containerd --no-pager
```

```bash
journalctl -u docker.service --no-pager -n 100
journalctl -u containerd.service --no-pager -n 100
```

```bash
docker context show
docker version
```

If the daemon is down, `docker info` also fails; **do not treat that as proof containers stopped** in a live-restore setup. In production, verify via monitoring and host process states outside Docker.

### Recovery Precautions

- Preserve logs, configs, and data for analysis.
- Check for JSON/flag conflicts before retrying restarts.
- Never alter `data-root`, storage drivers, or delete Docker metadata before identifying the root cause.
- Never run `docker system prune` trying to "clear space so the daemon starts."
- If package downgrade is unsupported, use your prepared host restore/migration plan.
- If volumes/databases show errors, prioritize consistency/backups before restarting writers.

## 33. Post-Upgrade Symptoms and Investigation Directions

| Symptom | Possible cause | Verification |
| --- | --- | --- |
| Docker CLI cannot connect | Daemon down, socket/context/TLS error | `docker context show`, systemd status/journal |
| `docker ps` fails yet HTTP still responds | Daemon down, app kept running via live restore | External probes, host process metrics |
| `docker ps` shows running yet HTTP 503 | App/dependency/network error | Request logs, LB status, container health |
| Container `PID`/`StartedAt` changed | Container restarted | Compare baseline, inspect, event timeline |
| `RestartCount` incremented | Engine recorded restart event | Inspect and read logs for process exit cause |
| Containers did not auto-start after reboot | Wrong policy/boot order/dependencies | `RestartPolicy`, systemd ordering, app logs |
| Live restore enabled yet app stops responding | Network/log buffer/runtime change | Continuous probes, log throughput, kernel stats |
| New daemon fails to reconnect container | Incompatible config/version/runtime transition | Daemon logs, live restore limits, rollback |
| Published ports missing | Firewall/bridge/NAT/network plugin differences | External HTTP, host network inspection |
| Container DNS fails | Resolver/network state altered | Test DNS resolution from service, network config |
| Wrong or empty volume mounted | Wrong project/volume name/driver | `docker inspect .Mounts`, volume inventory |
| App gets `Permission denied` post-update | UID mapping, rootless/SELinux/ACL changed | `id`, owner/mode, mount flags, audit logs |
| OOM kills appear | Cgroup/kernel/runtime semantics, memory pressure | `docker stats`, OOM metrics, cgroups |
| Logs stop/lag | Log driver/buffer/collector disconnected | Journal, collector monitoring, app logs |
| Compose reports incompatible API | Client/Compose older or newer than Engine | `docker version`, plugin version |
| `docker compose up -d` recreates unexpectedly | Image/config model drift | `docker compose config`, inspect image ID |
| Container restarts yet DB recovery takes long | WAL recovery, locks, or storage consistency | DB-native health/transaction checks |
| Remote clients fail even though `curl localhost` works | Host firewall/LB/routing/TLS | Probe from outside host, ingress metrics |
| BuildKit jobs fail post-upgrade | Builder/runtime/frontend/cache compatibility | Buildx version, builder status, build logs |
| Disk usage jumps sharply | Cache/image migration or log growth | `docker system df`, disk metrics |
| Rootless containers missing from view | Docker context switched rootful/rootless | Context/socket/user service |

### Root-Cause Sequence

1. **Confirm the right host and context**; record incident start time.
2. **Read daemon/runtime status** from systemd/journal or platform tools.
3. **Compare baseline and container state** once API responds: image ID, PID, `StartedAt`.
4. **Cross-check data-plane checks:** HTTP, TCP, queue lag, DB transactions.
5. **Separate storage/network/resource/logging errors** by specific symptoms.
6. **Inspect the actual change set:** package versions, daemon config, kernel/iptables/LSM updates.
7. **Apply minimal, reversible fixes** without randomly mutating multiple subsystems at once.
8. **Re-run tests and gather evidence** before resuming canary/rollout.

## 34. What Never to Do Just to "Upgrade Faster"

| Mistake | Consequence | Alternative |
| --- | --- | --- |
| `systemctl restart docker` on uninventoried host | Can kill numerous containers | Inventory, backups, window, canary |
| Assuming `--restart always` means zero downtime | Processes still stop and restart | HA/replicas + readiness + probing |
| Trusting `live-restore` for every update | Host reboots/`containerd`/config changes still carry risk | Test the exact upgrade path |
| `docker compose down -v` before updating | Deletes data volumes | Skip `down`/volume cleanup unless needed |
| `docker system prune -a` to free upgrade space | May delete rollback artifacts | Capacity planning + separately approved cleanup |
| Editing `/var/lib/docker` directly | Corrupts metadata/layer stores | Official backup/restore workflows |
| Upgrading Docker Desktop like a standard Linux daemon | Unexpected VM restarts | Desktop-specific maintenance |
| Ignoring API client/Compose versions | CI/deploy tooling fails | Version matrix + smoke tests |
| Checking only `docker ps` | Misses traffic, DB, and log errors | External metrics and data checks |
| Moving containers to another host without volumes | Data loss or service crash | Storage migration/HA plan |
| Rolling back packages immediately on error | State incompatibility can worsen issues | Follow tested rollback plan |
| Disabling seccomp/SELinux to fix errors | Expands attack surface | Investigate exact LSM/capability/rule |
| Forgetting builder caches/registries | New builds fail despite healthy runtime | Buildx/BuildKit validation |
| Skipping pre-update version/digest records | Hard to compare or roll back | Baselines + artifact tracking |
| Upgrading daemon and app in the same change | Hard to isolate root cause | Separate changes when feasible |

## 35. Checklist Before, During, and After Engine Maintenance

| Timing | Condition / evidence |
| --- | --- |
| Before | Right Docker context/host/node approved |
| Before | Target Engine/runtime versions chosen; release notes read |
| Before | List of CLI, Compose, Buildx, kernel, and plugin versions recorded |
| Before | Containers/IDs, mounts, networks, restart policies inventoried |
| Before | Image digests, Compose configs, and daemon options saved |
| Before | Consistent backups and restore tests verified for critical state |
| Before | SLO/RTO/RPO and maintenance window agreed |
| Before | Live restore/HA strategy **tested**, not guessed |
| Before | Monitoring operates independently of the Docker daemon being updated |
| Before | Rollback authority and canary abort triggers established |
| During | Avoid modifying multiple unrelated layers outside change scope |
| During | Monitor HTTP latency/errors, DB/queue health |
| During | Never run destructive cleanups to "fix" downtime |
| During | Store logs/incident timestamps in restricted-access storage |
| During | In clusters: one node at a time, preserving capacity/quorum |
| After | Docker API and daemon/runtime services operational |
| After | Container IDs/`PID`/`StartedAt`/`RestartCount` reconciled |
| After | Published ports, DNS, outbound networking, and firewalls verified |
| After | Volumes/mounts and business data intact |
| After | Healthchecks and **external synthetic transactions** pass |
| After | Resource limits/metrics, OOMs, logging/collectors healthy |
| After | Compose config/API/Buildx tests show no regression |
| After | Patch levels/digests/versions documented |
| After | Full observation window completed before closing change |
| After | Runbook updated with lessons learned and actual metrics |

**Completion criteria:** update matches target version/policy, Engine manages workloads again, apps and data perform properly under expected load/traffic, downtime/error budgets remain within limits, and recovery records are archived.

## 36. Self-Check Questions

1. Why is "upgrading Docker" not a single uniform operation?
2. How do the roles of Docker CLI, `dockerd`, `containerd`, shims, and the kernel differ?
3. If `docker ps` fails, can you conclude container processes stopped?
4. How does `systemctl daemon-reload` differ from `systemctl reload docker` and `systemctl restart docker`?
5. Is every daemon configuration option dynamically reloadable?
6. What is the goal of live restore when `dockerd` becomes unavailable?
7. Why is live restore not a high-availability mechanism?
8. Does live restore preserve processes across a host reboot or VM restart?
9. Why does upgrading `containerd` alongside `dockerd` require dedicated testing?
10. What can happen if a new daemon fails to reconnect to running containers?
11. Why can a continuously logging app degrade during a daemon outage even if its PID stays unchanged?
12. How does `--restart unless-stopped` differ from `live-restore` in lifecycle behavior?
13. Does `restart: always` mean zero downtime? Why or why not?
14. If a container restarted, how do `.State.StartedAt` and `.RestartCount` aid investigation?
15. Do identical pre/post Container ID and PID prove zero failed requests?
16. In the lab, why run HTTP probes directly against the host port instead of calling only the Docker API?
17. Why is a heartbeat inside a named volume helpful when measuring daemon outages?
18. Why must you never restart the daemon as a lab on a shared multi-user Docker host?
19. Why does upgrading Docker Engine not automatically update application images?
20. When the `latest` tag changes, do running containers automatically switch images?
21. Why record image IDs/digests before a change?
22. Which data types require backups beyond Docker images?
23. Why is raw copying `/var/lib/docker` while the host runs not a consistent database backup?
24. Why is rolling back Docker Engine more complex than rolling back an application image?
25. Which network changes can make a running container unreachable to clients?
26. Why is testing HTTP on host `localhost` insufficient to prove LB/external traffic works?
27. How do `docker compose config`, `ps`, `up`, `restart`, and `down` differ?
28. Why can running `docker compose up -d --build` right after an Engine upgrade muddy root-cause isolation?
29. Why does draining a Swarm node not move standalone Compose containers?
30. If a Swarm service uses a local volume, why might rescheduling leave data behind on the old node?
31. Why must quorum be preserved when updating Swarm managers?
32. Why can a Docker Desktop upgrade cause downtime even with live restore enabled?
33. How does Rootless Docker alter systemd/config file runbooks?
34. How should API compatibility between CLI/Compose and the daemon be verified?
35. Why can cgroup/kernel updates trigger container OOMs post-update?
36. If `docker info` shows live restore `true`, what extra evidence is needed before claiming no downtime?
37. Post-upgrade, why check logging/metrics outside the main app?
38. Which criteria should halt a rolling upgrade after the canary node?
39. When the daemon fails to start, why is `docker system prune` not a reasonable fix?
40. Why avoid switching storage drivers or `data-root` without a migration plan?
41. What evidence distinguishes a container restart from a temporary daemon API outage?
42. How should a single-host HTTP API plan downtime/HA differently from multi-host replicas?
43. In queue workloads, how must in-flight jobs and idempotency be addressed before maintenance?
44. Why is a passing healthcheck insufficient proof of consistent database transactions?
45. When a package manager upgrades both Docker Engine and `containerd`, which scripts/services must you check?
46. Why is `live-restore` present in daemon config not enough to prove it is active?
47. Why must Docker image scanning and runtime hardening continue after Engine patches?
48. When restoring a host from a snapshot, how do RPO/RTO and post-snapshot writes factor in?
49. Why does a successful upgrade on a developer laptop not prove production cluster compatibility?
50. When closing a change, what must be archived so future Engine updates can verify against it?

**Remember:** **Docker Engine updates must be assessed layer by layer**: CLI, `dockerd`, `containerd`/shim, kernel, networking, storage, and deployment tooling. **Live restore can keep standalone containers running across certain daemon outages**, yet does not survive reboots, runtime changes, or incompatible configs; **restart policies restart stopped containers rather than preserving uninterrupted process execution**. Before upgrading, capture **version baselines, container state, image digests, mounts, backups, and SLOs**, rehearse on an **isolated VM/canary**, and monitor **external traffic**. Post-upgrade, verify **Docker API + container lifecycle + networking + data + logs + application transactions**. Never run `down -v`, `prune`, storage driver switches, or blind package downgrades to mask failures; maintain an **evidence-based runbook with tested recovery plans**.
