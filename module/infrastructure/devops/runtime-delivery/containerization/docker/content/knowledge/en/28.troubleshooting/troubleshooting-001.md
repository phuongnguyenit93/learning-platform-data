# Procedure for Collecting State, Logs, Configuration, and Events Before Fixing

An API container unexpectedly exits with code 137. The on-call operator runs `docker compose restart api` and sees the application working again. However, when the error recurs the next day, no one knows whether the container was previously terminated by the **OOM killer**, received `SIGKILL` directly, had a daemon issue, or ran out of host resources. The old container has already been recreated, the logs rotated, and there is no record from the time of the incident. One "quick fix" destroyed the evidence needed to identify the cause.

In another scenario, the application returns HTTP 503. The team only reads `docker logs` and assumes it is a source code bug, whereas `docker inspect` reveals the container mounted the wrong data path because Compose was run under a different project. Someone else looks at `docker ps`, sees `Up`, and concludes the application is healthy, even though `healthcheck` is `unhealthy` and the gateway has removed the backend from the pool.

Therefore, the first step when troubleshooting Docker is not `restart`, `rebuild`, or `prune`. It is **collecting evidence accurately, at the right time, on the right daemon, and within the right scope**, and only then forming a hypothesis, choosing the smallest fix action, and measuring the result.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of the Docker module. It provides a practical procedure using Docker Engine, Docker CLI, Docker Compose, BuildKit, and OS tools to observe **state, logs, configuration, events, images, networks, volumes, and resources** without inadvertently altering the environment before understanding the problem.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the **incident scope**, impact level, Docker context/daemon, Compose project, service, and container ID before taking action.
2. Collect states (`created/running/exited/restarting`), exit code, `OOMKilled`, health history, timestamps, and restart policy.
3. Choose the right evidence sources: **container stdout/stderr**, **Docker events**, **daemon/containerd journal**, **kernel/host journal**, gateway, and dependency logs.
4. Distinguish the intended Compose configuration from **the actual configuration attached to the container** at creation time; recognize configuration drift.
5. Verify image ID/digest, port publishing, network attachments, mounts, UID/GID, resource limits, and disk usage.
6. Correlate timestamps to form testable hypotheses rather than guessing from a single log line.
7. Decide whether to **preserve state for collection**, **contain the incident**, **rollback**, or **recreate** based on urgency and data safety.
8. Practice with an Alpine container intentionally exiting with code 23 to capture `ps`, `inspect`, `logs`, and `events` **without restarting the Docker daemon** or affecting other projects.
9. Document evidence using a template suitable for handoff, incident review, and recurrence prevention.

## 1. Core Mindset: Current State Is Not Root Cause

A command returning a non-zero exit code is a **symptom**, not a direct pointer to the cause. A container in `running` state reflects **the main process state**, not proof of its ability to handle requests. An `unhealthy` container is a **healthcheck result**, not yet indicating whether the DB, DNS, authentication, code, or resources are the reason.

Do not rush to chain these observations into a definite conclusion:

```text
docker ps       -> api Up
docker logs     -> connection timed out
curl /health    -> HTTP 503
```

We must also ask: timed out to which endpoint? At what timestamp? Was the container recreated between the two checks? Is `/health` checking liveness or readiness? Which network, DNS, secret, volume, and image does the API use? Was there a deployment near the time of failure?

### Standard Investigation Chain

```mermaid
flowchart TD
    A["Detect incident / alert"] --> B["Identify impact, time, host/context/project"]
    B --> C["Preserve data and volatile evidence"]
    C --> D["Collect state + logs + events + config"]
    D --> E["Cross-check image, mounts, network, resources, dependencies"]
    E --> F["Form hypotheses and supporting/contradicting evidence"]
    F --> G{"Safe, verifiable change available?"}
    G -->|"Not yet"| H["Gather more facts or escalate"]
    H --> F
    G -->|"Yes"| I["Apply one controlled change"]
    I --> J["Verify state, behavior, and data"]
    J --> K["Record timeline, root cause, recovery, and prevention"]
```

**Rule:** *observe → correlate → hypothesize → intervene → verify*. Do not invert this into *restart → then look for logs* unless an emergency requires prioritizing damage containment.

## 2. When You Must Act Before Collecting Full Evidence

"Collect before fixing" is the **default**, not a rule that overrides safety. When there is ongoing data loss, credential exposure, active exploitation, or a situation severely impacting people or systems, activate the incident-response plan to perform **containment before or concurrently with collection**.

For example:

- A service is writing corrupt records in bulk: it may be necessary to temporarily **drain traffic or disable write jobs** per runbook.
- A token is exposed in logs: restrict access, revoke the token, and secure the logs before sharing.
- A host is suspected of compromise: follow the security response procedure; do not keep logging in or running arbitrary commands that alter evidence.
- Disk is full and putting the DB at risk of corruption: protect the database and establish a recovery path first; do not blindly run broad `prune` commands.

In every case, record **who decided, when, for what purpose, what action was taken, the impact, and any evidence captured immediately**. Containment actions do not authorize deleting logs or resetting data.

### Three Intervention Levels

| Category | Examples | Risk |
| --- | --- | --- |
| **Read-only preferred** | `docker ps`, `inspect`, `logs`, `events`, `compose config`, host metrics | May expose secrets or add observation load; does not actively modify data |
| **Interactive with potential side effects** | HTTP requests, `docker exec` running commands, one-off `run`, debug endpoints | May write to database, consume queues, increase load |
| **Lifecycle/data changes** | `restart`, `up --force-recreate`, `down`, `rm`, `volume rm`, `prune` | Loss of logs/container layer, disruption, data loss if wrong scope |

Do not assume every `GET` command is harmless: a poorly written endpoint can still cause side effects. Only invoke checks known to be safe/read-only.

## 3. Define Incident Scope Before Collecting Logs

Record **context** instead of just the container name:

| Field | Example data to record | Why it matters |
| --- | --- | --- |
| Incident ID | `INC-2026-...` | Correlates evidence from multiple responders |
| Detection time, timezone | UTC and local time | Aligns multi-host logs and alerts |
| Affected users | API 5xx, slow jobs, stale data | Establishes priority |
| Host/VM/cluster node | Node and fault zone | Distinguishes host-wide vs. container-only |
| Docker context | Context and Engine endpoint | Avoids inspecting the wrong daemon |
| Compose project | Project name and stack files | Prevents mixing staging/production |
| Service/container | `service=api`, **container ID** | Names can be reused after recreate |
| Image artifact | Image ID, tag, registry digest if available | Distinguishes build versions |
| Most recent change time | Deploy, host reboot, secret rotation | Correlation, not automatically causation |
| State scope | Volumes, external DB, queue, secrets | Determines safe remediation |
| Evidence collected | State/logs/events/config | Avoids repeating destructive steps |

If there are multiple replicas, record **all related containers**, not just one failing replica. Comparing a healthy replica with a failing replica often provides much stronger evidence than reading logs from one side alone.

### Mark the Time Window

Example:

```text
T0 = 09:40 UTC: 5xx rate rises
T1 = 09:42 UTC: evidence collection starts
T2 = 09:50 UTC: traffic reduced per approval
T3 = 09:55 UTC: config change applied
T4 = 10:02 UTC: smoke test passes
```

The milestones above are illustrative. During real collection, use timestamps with date, timezone, clock source, and appropriate precision; do not confuse "5 minutes ago" across machines with different system clocks.

## 4. Evidence Sources and What They Prove

| Source | Command/tool | What it answers | Limitations |
| --- | --- | --- | --- |
| **CLI/context** | `docker context show`, `docker version` | Which daemon is being controlled? Can CLI reach the API? | A failed client command does not prove containers have stopped |
| **Container list** | `docker ps -a`, `docker compose ps --all` | Which containers exist/existed and their current status? | Does not explain why a container died |
| **Container inspect** | `docker inspect` with field format | Exit code, OOM, health, image ID, mounts, network, ports | May contain secrets; state reflects snapshot time |
| **App logs** | `docker logs`, `docker compose logs` | Stdout/stderr of the running/ran process | May miss errors occurring **before process start** |
| **Engine events** | `docker events` | Timeline of create/start/die/health/oom... | Limited history, not a long-term audit log |
| **Daemon logs** | `journalctl -u docker.service` | Errors in dockerd, API, storage/network/runtime | Depends on systemd/log backend and the right host |
| **Containerd logs** | `journalctl -u containerd.service` | Task/shim/runtime errors | Not every environment has this unit |
| **Kernel logs** | `journalctl -k`, OS logging | OOM, filesystem, network driver, cgroup, LSM | Requires host privileges, may rotate |
| **Compose resolved model** | `docker compose config` | Configuration CLI **reads today** | Not a guaranteed snapshot of a previously created container |
| **Image metadata** | `docker image inspect` | Image ID, OS, platform, repo digests | Does not replace code review/SBOM verification |
| **Network/volume** | `docker network inspect`, `volume inspect` | Runtime attachments, storage references | Does not prove network reachability/data integrity |
| **Host utilization** | `df`, `journalctl --disk-usage`, `docker stats` | Are resources under pressure? | Snapshot does not reflect full history |
| **External systems** | Load balancer, DNS, DB, queue, APM | Client and dependency connectivity | May be in a different failure domain |

**Do not use one source to blindly negate another.** Empty `docker logs` can happen because the app never started, a different logging driver is used, or logs were rotated; it does not prove "no error occurred."

**Shell note:** Multi-line command blocks use `\` line continuation for Bash/Linux/macOS/WSL. On Windows PowerShell, run each command on one line or use PowerShell's line continuation character; do not copy `\` literally as PowerShell syntax. Commands like `journalctl` and `df` only execute on the appropriate Linux host with those tools, not directly on Docker Desktop on Windows.

## 5. First Step: Identify Docker Context and Observation Permissions

Once granted permission to run Docker CLI:

```bash
docker context show
docker context ls
docker version
docker compose version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} driver={{.Driver}}'
```

Read carefully:

- `docker context show`: the context selected by the current command/environment.
- `docker version`: distinguishes `Client` and `Server`.
- `docker info`: information about the **connected daemon endpoint**, not all attributes of your laptop.
- `docker compose version`: version of the Compose plugin running.

### When `docker version` Has No Server Section

You may encounter:

```text
Cannot connect to the Docker daemon ...
```

In that case `docker ps`/`inspect`/`events` will also be inaccessible. Pivot to the **host service/journal** or diagnostics for Desktop/remote daemon. Do not conclude that containers have vanished without evidence from the host/backend.

### Watch Where Commands Execute

- Linux local Engine: CLI and daemon are usually on the same host, though not guaranteed.
- Docker Desktop: Engine may run inside a Linux backend/VM.
- Remote context: `docker` controls a daemon on another host.
- Rootless: the user's socket and service may differ from a rootful Engine.
- CI: Docker CLI may talk to a dedicated daemon/sidecar.

**Important:** `journalctl`, `df`, and `uname -r` on the CLI machine **do not automatically describe a remote daemon host**. Collect them through administrative channels on the correct host or a centralized observability system.

## 6. Second Step: Scope the Right Compose Project and Services

With Docker Compose:

```bash
docker compose ls
docker compose config --services
docker compose ps --all
docker compose ps -q api
```

Understand the two types of operations:

- `docker compose config --services` reads the **Compose model** resolved from files, flags, and shell/`.env`, without necessarily querying existing containers.
- `docker compose ps --all` shows **containers belonging to the selected project**, according to the current Docker daemon.
- `docker compose ls` helps distinguish projects managed by Compose on the daemon.

If you are in a different directory, use a different `-f` file, or a different `COMPOSE_PROJECT_NAME`/`-p`, the output may not belong to the failing stack.

### When Multiple Replicas Exist

```bash
docker compose ps --all api
docker compose ps -q api
```

`docker compose ps -q api` can return **multiple IDs**. Do not grab only the first container and treat it as the entire failure. Record the set of IDs and read the state of each container; compare `running/healthy` vs. `exited/unhealthy` across replicas.

### Cross-Check Compose-Assigned Labels

A Compose-managed container typically has labels such as:

```text
com.docker.compose.project
com.docker.compose.service
com.docker.compose.container-number
```

You can inspect them selectively:

```bash
docker inspect CONTAINER_ID \
  --format 'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}'
```

This helps identify which project/service a container came from, even if its display name has been changed. Labels do not prove the container is running the current version of the configuration; compare metadata next.

## 7. Third Step: Capture State and Container ID Before Recreating

Global command:

```bash
docker ps -a --no-trunc
```

With a narrower scope:

```bash
docker ps -a --filter 'name=example-api'
docker compose ps --all
```

By default `docker ps` only lists running containers, whereas `docker ps -a` includes stopped/exited containers. That is why an empty `docker ps` does **not** prove a container was never created.

### Container State Is More Than Just the Word "Up"

| State/symptom | Practical meaning | What to check next |
| --- | --- | --- |
| `created` | Container object created, process not started | Entrypoint, mount, runtime create error |
| `running` / `Up` | Main process still running | Healthcheck and business endpoints |
| `exited` | Main process terminated | Exit code, `FinishedAt`, stdout/stderr |
| `restarting` | Restart policy and process looping on startup | Exit cause, crash loop, dependencies |
| `paused` | Process suspended | Who paused it and why? |
| `dead` | Docker recorded a cleanup error / object cannot be removed normally | Daemon/runtime/host diagnostics |
| `unhealthy` | Healthcheck failed per policy | Health history, readiness vs. liveness |
| `OOMKilled=true` | Engine recorded container was OOM killed | Memory cgroup, host pressure, kernel/metrics |

**Do not treat `ExitCode=137` as absolute proof of OOM.** Code 137 is commonly associated with SIGKILL (`128 + 9`), which can have multiple causes. Check `OOMKilled`, daemon/kernel logs, and events before deciding.

## 8. `docker inspect`: Extract Only Needed Fields, Avoid Exposing Full Config

`docker inspect` returns detailed JSON for Docker objects. During incident response, extract **specific fields** because full `docker inspect CONTAINER` output can contain environment variables, command arguments, volume paths, and sensitive information.

### State and Exit Reason

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format 'error={{.State.Error}} created={{.Created}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'

docker inspect CONTAINER_ID \
  --format 'image_id={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
```

Use `StartedAt` and `FinishedAt` to align with logs, deployments, and host events. If the container is continuously restarting, state can change between two `inspect` calls; snapshots must carry the collection timestamp.

### Healthcheck May Not Exist

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}{{else}}no-healthcheck{{end}}'
```

If `Health` has data:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no-healthcheck{{end}}'
```

Healthcheck history is **bounded** and may contain sensitive output if the healthcheck script prints credentials or request details. Do not treat it as a long-term log store.

### Runtime Settings Applied at Creation

```bash
docker inspect CONTAINER_ID \
  --format 'readonly_rootfs={{.HostConfig.ReadonlyRootfs}} network_mode={{.HostConfig.NetworkMode}}'

docker inspect CONTAINER_ID \
  --format 'memory_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
```

`Memory=0` usually indicates no limit set on that specific field, not that the host has infinite RAM or lacks cgroup/parent limits. Cross-check Compose config, Engine mode, and actual quotas.

## 9. Fourth Step: Application Logs — Use Time Windows and Limit Scope

For a single container:

```bash
docker logs --timestamps --tail 150 CONTAINER_ID
docker logs --timestamps --since '30m' CONTAINER_ID
```

With Compose:

```bash
docker compose logs --timestamps --tail 150 api
docker compose logs --since 30m api
```

`--tail` and `--since` help reduce the volume of output to read. When an incident is ongoing, `-f`/`--follow` can stream new logs, but only use it when needed and know how to stop with Ctrl+C:

```bash
docker logs -f --since '5m' CONTAINER_ID
```

### Avoid Log Flooding

Do not immediately run:

```text
docker logs CONTAINER_ID
docker compose logs
```

on a large project when retention is unknown: the output can be massive, contain secrets/PII, consume I/O, and flood your terminal or incident chat. Extract an appropriate time window and record the flags and timezone used.

### What Logs Do and Do Not Tell You

- `docker logs` primarily returns the container's stdout/stderr via a compatible logging driver.
- Errors occurring **before the application starts** may not appear here.
- Applications writing directly to files inside a volume may not appear in stdout/stderr.
- Rotation, logging drivers, or collectors can make history read through `docker logs` incomplete.
- Absence of logs at failure time does **not** prove no error occurred.

If `docker logs` is empty, inspect `.HostConfig.LogConfig` and the logging backend, daemon/runtime events, and verify whether the application actually writes to stdout/stderr.

## 10. Fifth Step: Docker Daemon, containerd, and Kernel Journals on the Right Host

When the Engine is unreachable or the runtime fails to create containers, prioritize **host-side** logs rather than just container logs.

On Linux Docker Engine using systemd:

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 100 --no-pager
sudo journalctl -k -b -n 100 --no-pager
```

Expand by time range:

```bash
sudo journalctl -u docker.service \
  --since '30 minutes ago' --no-pager -o short-iso

sudo journalctl -k \
  --since '30 minutes ago' --no-pager -o short-iso
```

Meaning:

- `docker.service`: daemon initialization, API, network, storage, plugins, and errors.
- `containerd.service`: task/shim/container-runtime lifecycle if the package uses this service.
- `-k`: kernel, filesystem I/O, memory killer, network driver, and security module messages.
- `-b`: current boot. If an earlier boot is needed and the journal still retains it, `-b -1` can be used.
- `--since`/`--until`: capture the exact incident window.

### Do Not Apply `journalctl` to the Wrong Platform

| Platform | Typical suitable source |
| --- | --- |
| Linux rootful/systemd | `sudo journalctl -u docker.service` and `containerd.service` |
| Linux rootless/systemd user | `journalctl --user -u docker.service` of the daemon-owning user |
| Docker Desktop | Desktop diagnostics/log bundles, backend/VM logs per version docs |
| Linux without systemd | Syslog/process manager logs or distro log files |
| Remote Docker context | Journal/log backend on the **remote daemon host**, not the CLI host |
| Windows containers/Windows service | Windows Event Log and appropriate service manager |

Do not start an extra `dockerd -D` instance on a host that already has a daemon just to see errors; it can contend for sockets/storage/network or jeopardize workloads.

## 11. Sixth Step: Docker Events Help Reconstruct the Lifecycle Timeline

`docker events` records Engine event types such as `create`, `start`, `die`, `destroy`, `oom`, `health_status`, `network connect`, or image/volume operations depending on version.

To watch **from the current time onward** in a terminal:

```bash
docker events --filter 'container=CONTAINER_ID'
```

To query a relative window in the past while the daemon still retains data:

```bash
docker events --since '15m' --until '1s' \
  --filter 'container=CONTAINER_ID'
```

A command with `--until` is a bounded query; `1s` is interpreted relatively depending on how the CLI version handles it and may exclude very recent events. If exact boundaries are needed, use timestamps with a supported timezone. `docker events` returns a stream and may **not contain all older events**, as the Engine is not an infinite archive/audit log.

### Events to Look For

| Event | Investigation question |
| --- | --- |
| `create` | When was the container object created? |
| `start` | When was the main process started? |
| `die` | When did the container process exit, and with what exit code? |
| `restart` | Was there a lifecycle restart by policy or operator? |
| `oom` | Did Docker Engine record an OOM event? |
| `health_status: unhealthy` | When did the probe change state? |
| `destroy` | When was the container removed? Was the writable layer/log backend lost? |
| `network connect/disconnect` | Was the network endpoint attached/detached around the incident? |

Not every failure emits a dedicated event; and Engine events **do not prove** whether customer requests succeeded or failed. Gateway/APM/DB logs are also required.

## 12. Seventh Step: Synchronize Timestamps Before Concluding Causality

An event sequence might look like this:

```text
09:10:00Z  deploy pipeline: docker compose up -d api
09:10:02Z  Docker events: old api die
09:10:03Z  Docker events: new api create/start
09:10:04Z  Container logs: HTTP server listening
09:10:05Z  Health: starting
09:10:07Z  Gateway: 503 / upstream connection refused
09:10:13Z  Health: healthy
09:10:14Z  Gateway: 200
```

A plausible hypothesis is **the gateway routed traffic before readiness**, but you still need to check whether the gateway uses health-aware routing, whether clients retry, and when the container actually received requests.

### Timestamp Traps

- `docker logs --timestamps` uses timestamps with its own precision/timezone; the journal may display local time.
- The CI runner, daemon host, load balancer, and database may have unsynchronized clocks.
- A container's `Created` differs from `StartedAt`, which differs from when the app is ready.
- API logs may be buffered or async, causing the **log write time** to differ from the actual event time.
- A deployment in the same minute as an error is **correlation**, not necessarily cause.

Normalize all timestamps to UTC or state offsets explicitly, check NTP/clock skew, and correlate request IDs/trace IDs where available.

## 13. Eighth Step: Read the Compose Model, but Do Not Equate It with the Running Container

Compose configuration can change between when a container was created and when an incident occurs.

```bash
docker compose config --services
docker compose config --quiet
docker compose config
```

`config` resolves variables, merges files, and outputs the **current** Compose model. This is evidence of **current deployment intent**, not a guaranteed snapshot of a container running since three days ago.

### Sources of Configuration Drift

- Working directory/`COMPOSE_FILE` and the `-f` file list.
- `-p`/`COMPOSE_PROJECT_NAME` or top-level `name`.
- Shell variables, `.env`, `--env-file`, and interpolation precedence.
- Override files for prod/staging environments.
- An image tag may have been updated in the registry while the container was not recreated.
- `docker compose restart` only restarts the old container; it **does not apply** new environment/mounts/images when config has changed.
- A container started with `docker run`/`compose run` is not necessarily the service container managed by `up`.

### Do Not Expose Secrets While Reading Config

`docker compose config` and `docker compose config --environment` **can print interpolated environment variables/values**, including secrets if your setup passes them that way. In incident tickets:

1. Capture the model in a restricted-access location.
2. Redact sensitive values while preserving **key names and source references** where possible.
3. Use `config --services`/`--quiet` for initial checks that do not require the full config.
4. Never post raw output into public issues, open chats, or exposed CI logs.

In systems using secrets, even paths/names can be sensitive; evaluate according to policy.

## 14. Ninth Step: Compare Actual Container Configuration Against the Compose Model

Selectively compare runtime fields:

```bash
docker inspect CONTAINER_ID \
  --format 'name={{.Name}} image={{.Image}} command={{json .Config.Cmd}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}}'
```

**Do not print `.Config.Env`** into unprotected tickets/logs: it may contain DB passwords, API tokens, or secrets mistakenly passed via environment variables.

### Group-by-Group Comparison

| Field | Expected model | Runtime to inspect |
| --- | --- | --- |
| Image | `image: repo/app@sha256:...` | Which image ID is container `.Image`? |
| Entrypoint/command | Dockerfile + Compose `entrypoint/command` | `.Config.Entrypoint`/`.Config.Cmd` |
| Environment | `environment`/`env_file`/image ENV | Were keys passed? Do not expose secret values |
| Ports | `ports` and host binding | `.NetworkSettings.Ports`/`docker port` |
| Mounts | `volumes`/`tmpfs`, read-only | `.Mounts`, `ReadonlyRootfs` |
| Resource limits | `mem_limit`/CPUs/pids per config | `.HostConfig.Memory`, CPU/Pids cgroup settings |
| Healthcheck | Dockerfile/Compose `healthcheck` | `.Config.Healthcheck` and `.State.Health` |
| Restart policy | `restart:` or runtime setting | `.HostConfig.RestartPolicy` |
| Network | Compose networks/aliases | `.NetworkSettings.Networks` and actual connectivity |

If the model is right but runtime is wrong, the service may not have been recreated; **do not keep editing the Compose file repeatedly** without checking container ID/creation time. If runtime matches the model yet the app still fails, pivot to dependencies, data, DNS, and application logic.

## 15. Tenth Step: Verify Image ID, Registry Digest, and Build Metadata

A tag is a mutable reference; a container binds to an **image ID** when created. A tag in the registry can change, but running containers do not automatically switch to the new artifact.

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} digests={{json .RepoDigests}}'

docker inspect CONTAINER_ID \
  --format 'image_id={{.Image}} created={{.Created}}'
```

With Docker Compose:

```bash
docker compose images
docker compose ps --all
```

### Cautions When Reasoning About Images

- `docker pull` may download a new image but **does not update running containers**.
- `docker compose restart` does not apply a new Dockerfile/image/environment.
- `docker compose up` can recreate when the model/image differs per Compose mechanics; verify container ID/image ID afterward.
- `RepoDigests` may be empty for locally built images not pushed/pulled by a digest-bearing reference.
- Image ID and registry manifest digest are **two different identifier types**; verify the released artifact and specific platform.
- A new image paired with an old data volume or different schema can still cause business errors.

If there is a supply-chain alert, collect SBOM/provenance/signature data via the approved pipeline; never use a `latest` tag as proof of safety.

## 16. Eleventh Step: Verify Mounts, Storage Paths, and Write Permissions

When an app reports `Permission denied`, `Read-only file system`, or "data loss," you must know **where** the app is actually writing.

```bash
docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format 'readonly_root={{.HostConfig.ReadonlyRootfs}}'

docker volume ls
docker volume inspect VOLUME_NAME
```

Only inspect volumes confirmed to belong to the relevant project. Output may contain source paths/backend metadata; do not broadcast all host data.

### Distinguish the Storage Locations

| Write location | Indicator | Consequence on recreate |
| --- | --- | --- |
| Container writable layer | Path is not under a dedicated mount | Can be lost when the container is removed/recreated |
| Named volume | `.Mounts.Type=volume` | Usually persists across container recreate if the same volume is reused |
| Bind mount | `.Mounts.Type=bind` | Data resides on the daemon host; host permissions/scope matter |
| Tmpfs | `.Mounts.Type=tmpfs` | Data is not persistent after container stop/removal |
| External DB/object storage | Separately configured endpoint | Data lifecycle is independent of container; observe the backend |

### Common Traps

- `/data` inside a container does not prove `/data` is mounted; check `.Mounts.Destination`.
- A volume with the same name referenced on **two Docker daemons** is not automatically the same data.
- Docker Desktop/remote contexts may have backing paths different from the CLI machine.
- `USER` in a Dockerfile does not automatically grant write access to a bind mount or named volume.
- `read_only: true` on the root filesystem does not automatically make mounted volumes read-only.
- `docker compose down -v` and `docker volume rm` carry **data loss** risk; do not run them for debugging without backups/confirmation.

### Observe Permissions Safely

If the container is running and you are authorized, you can check:

```bash
docker exec CONTAINER_ID id
docker exec CONTAINER_ID ls -ldn /data
```

This **executes a process inside the container**, so it is not purely read-only at runtime; only run it when permitted, when the image has `id`/`ls`, and without escalating user/privileges. For an exited container, `docker exec` cannot run; do not spin up a one-off container mounted to a production volume just to check permissions without evaluating the risk.

## 17. Twelfth Step: Network, DNS, and Port Publishing Are Three Separate Questions

A `running` container that clients cannot reach does not automatically mean the daemon or application crashed.

```bash
docker inspect CONTAINER_ID \
  --format 'networks={{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker port CONTAINER_ID
docker network ls
```

Identify the relevant network before running `docker network inspect NETWORK_NAME`. Do not dump full network topology into public issues.

### Ask in Connection Order

1. **Is the application listening inside the container?** Which port, and on `127.0.0.1` or `0.0.0.0`?
2. **Which network is the container attached to?** Is it the right user-defined network / Compose project?
3. **Does the service name resolve on that network?** If not, this may be a DNS/alias/network scope issue.
4. **Is the port published to the host?** `expose` only declares ports for container-to-container use; it does not publish them.
5. **Which host interface is bound?** `127.0.0.1:18080:8080` differs from `0.0.0.0:18080:8080` in reachability and risk.
6. **Is there an external firewall/proxy/load balancer/TLS?** A container working internally does not prove external users can reach it.

### Network Diagnostic Matrix

| Symptom | Evidence to cross-check |
| --- | --- |
| `curl localhost` works inside container, host client fails | App listen address, `docker port`, firewall, daemon host |
| Host can curl published port, Internet client cannot | Host bound to `127.0.0.1`, firewall/security groups, ingress |
| Container A cannot reach `http://db:5432` | Shared network, Compose service DNS, DB readiness, auth |
| Two containers with same name on two hosts cannot find each other | Bridge networks are per-daemon; no cross-host cluster discovery |
| Port publish fails as already in use | Host listener and port mapping; do not fix by restarting the whole Engine |
| Docker Desktop behaves differently from Linux host | Backend/VM port forwarding, Desktop context, and firewall |
| TLS handshake fails while TCP connects | CA, certificate expiry, SNI, clock skew, server config |

An active network test such as `curl`, `ping`, `nslookup`, or `docker exec` may be appropriate, but stay within authorized scope and understand side effects. Never install packages into a production container just to debug; that mutates the writable layer and can obscure evidence.

## 18. Thirteenth Step: CPU, RAM, I/O, Disk, and Inodes

Containers killed by resource exhaustion may leave traces in Docker state, the kernel, and metrics rather than an app stack trace.

An initial collection set:

```bash
docker stats --no-stream
docker system df -v

# On the actual Linux daemon host, not a remote CLI laptop:
df -h
df -i
```

Supplement with host/system metrics from your infrastructure if available, such as load, memory pressure, filesystem I/O latency, network drops, and cgroup events.

### Easily Misinterpreted Signals

- `docker stats --no-stream` is a **point-in-time snapshot**, not peak usage before the container died.
- Docker stats does not automatically surface all kernel/host memory pressure, and cache accounting varies by platform.
- `docker system df -v` does not account for all bytes in bind mounts, external storage, or systemd journal.
- `docker ps --size` reports writable layer usage as Docker accounts it, not named volumes.
- `df -h` may show free space while `df -i` is out of inodes, causing file creation to fail with `No space left on device`.
- `ExitCode=137` alone is insufficient to conclude OOM. You need `OOMKilled`, kernel logs, and monitoring.
- `Out of memory` in an app can stem from runtime heap limits, memory cgroup, host pressure, or a leak; raising memory once does not explain the root cause.

### Basic Correlation for OOM

```bash
docker inspect CONTAINER_ID \
  --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory_limit={{.HostConfig.Memory}}'

# Only on a systemd daemon host:
sudo journalctl -k -b --since '30 minutes ago' --no-pager
```

If kernel logs are unavailable or unreadable, check historical metrics in monitoring. **Never run an OOM stress test on a customer-serving host just to test a hypothesis.**

## 19. When Build or Pull Fails: Choose Evidence Outside Runtime Errors

A `docker build` or `docker pull` failure does not necessarily create an application container, so `docker logs api` may be irrelevant.

### Collect by Failure Type

| Failure | Key evidence |
| --- | --- |
| `no matching manifest for linux/...` | Actual platform, architecture, image manifest/index, tag |
| `pull access denied` / `unauthorized` | Registry hostname, permissions, token scope, repository/path; do not log tokens |
| `x509: certificate signed by unknown authority` | CA trust on the right **daemon/builder**, proxy, registry TLS chain |
| DNS timeout pulling image | Daemon network/proxy/DNS, registry reachability |
| Dockerfile `COPY failed` | Build context, `.dockerignore`, path, target stage, case sensitivity |
| Build cache produces unexpected result | Dockerfile layer order, cache keys, BuildKit mounts, lockfiles |
| `no space left on device` during build | Host disk/inodes, BuildKit cache, image store, other volumes |
| `permission denied` during build | BuildKit builder mode, mount permissions, UID/GID, secret mount |

### Commands to Identify the Build Environment

```bash
docker buildx version
docker buildx ls
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}}'
```

A Buildx builder can have its **own environment and lifecycle** separate from the default daemon, especially with the `docker-container` driver or a remote builder. Record the selected builder and target platform before editing the Dockerfile.

Do not reflexively run `docker builder prune --all`: wiping shared cache wastes resources, impacts other jobs, and may not fix the root cause.

## 20. Preserve Volatile Evidence: Snapshot Before Restart, Recreate, or Down

Lifecycle commands can destroy or invalidate investigative data:

| Action | What evidence can be lost or altered? |
| --- | --- |
| `docker restart` | Process memory, pre-restart process state, extra logs altering timeline |
| `docker compose up -d` when config/image changed | Recreates container, changing ID, writable layer, and old health history |
| `docker compose down` | Removes service containers and project networks; loses ability to inspect old container |
| `docker rm` | Removes container object and writable layer; logs may no longer be retrievable via Docker |
| `docker compose down -v` | May delete project named/anonymous volumes; **data loss** |
| `docker system prune` | Removes various resources Engine marks unused; can destroy evidence |
| `docker exec apt upgrade` | Modifies writable layer, making image/runtime diverge from original artifact |
| Editing `.env`/`compose.yaml` then `config` | Loses original file state before the change if unversioned/unbacked up |
| Host reboot | Loses transient state and potentially volatile journal |
| Changing logging driver | Log retrieval and retention may change for recreated containers |

**Preserving evidence does not mean copying the entire Docker data root.** Capturing the relevant container IDs, state, events, logs, mount metadata, image references, and system data into a protected location is the lower-risk approach.

### When You Must Change Something Urgently

Before executing a runbook change, try to capture at minimum:

```bash
docker context show
docker version
docker compose ps --all
docker compose logs --timestamps --tail 200 api

# Substitute the specific container ID:
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} state={{json .State}} image={{.Image}} mounts={{json .Mounts}}'
```

The `State` line may contain sensitive health output; protect/redact when saving evidence. If a command fails because the daemon lost connectivity, record that exact error and pivot to host logs.

## 21. Quick Collection Workflow in the First 10–15 Minutes

This is a pragmatic sequence for a **Compose service whose project/service is known**. Pick commands matching the platform and permissions; do not blindly run the entire set in every incident if it adds unnecessary load or touches data.

**Phase 0 — Safety and scope.** Record incident ID, time, impact, service owner, and recent deploys/host changes. If there is ongoing data or security risk, execute containment per approved runbook.

**Phase 1 — Context and API.**

```bash
docker context show
docker version
docker compose version
docker compose ls
```

**Phase 2 — Project and containers.**

```bash
docker compose config --services
docker compose ps --all
docker compose ps -q api
```

**Phase 3 — State and health.**

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}no-healthcheck{{end}}'
```

**Phase 4 — Logs and events in the incident window.**

```bash
docker compose logs --timestamps --since 30m --tail 200 api
docker events --since 30m --until 1s \
  --filter 'container=CONTAINER_ID'
```

**Phase 5 — Config/runtime and resources.**

```bash
docker compose config --quiet
docker inspect CONTAINER_ID \
  --format 'image={{.Image}} ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}'

docker stats --no-stream
docker system df -v
```

**Phase 6 — Host/kernel/external systems if relevant.**

```bash
# Only on a Linux daemon host managed by systemd:
sudo journalctl -u docker.service -b --since '30 minutes ago' --no-pager
sudo journalctl -k -b --since '30 minutes ago' --no-pager
df -h
df -i
```

Finally, **correlate the timeline** with CI/deploy events, gateway/access logs, and database/queue telemetry, writing down two or three clear hypotheses along with verification checks to distinguish them.

If the cause is not yet confirmed, **do not write "root cause = unknown Docker bug."** Mark it as undetermined and specify exactly which data is still missing.

## 22. Decision Tree: Choosing the First Observation Layer by Symptom

```mermaid
flowchart TD
    A["Docker service has an incident"] --> B{"Does Docker API work via the right context?"}
    B -->|"No"| C["Client endpoint / auth / socket"]
    C --> D["Host daemon logs / Desktop diagnostics"]
    B -->|"Yes"| E{"Does the container exist?"}
    E -->|"No"| F["Compose project, -p/-f, image, container creation errors"]
    E -->|"Yes"| G{"Is container running?"}
    G -->|"No"| H["Inspect state / exit / OOM / logs / events"]
    G -->|"Yes"| I{"Healthy and internal endpoint working?"}
    I -->|"No"| J["Health history / dependency / app logs / resource"]
    I -->|"Yes"| K["Host port / DNS / ingress / TLS / client route"]
    F --> L["Cross-check config and image"]
    H --> L
    J --> L
    K --> L
    D --> M["Timeline + hypotheses"]
    L --> M
    M --> N["One controlled change + verification"]
```

The key takeaway is that **each branch has a different primary evidence source**. Not every `HTTP 503` starts with `docker logs`; not every `Cannot connect` starts with `systemctl restart docker`.

## 23. Lab: Intentionally Create a Failing Container to Collect Evidence

This lab uses an Alpine image that simply runs a shell, prints two lines, and exits with **exit code 23**. This is a simulated failure **determined by the command itself**, not a failure of Docker Engine, CPU, memory, or network.

You will distinguish:

- Container **`Exited (23)`**.
- Output `stdout/stderr`.
- `State.ExitCode=23` and `OOMKilled=false`.
- `create/start/die` events while the daemon still retains history.
- Keeping the container for inspection by **not passing `--rm` immediately**.

### Requirements and Safety

- Docker Engine or Docker Desktop running Linux containers, with Docker CLI permissions.
- Ability to pull `alpine:3.23` if not already present; pulling is performed by the daemon and may require network access.
- Only use the container name `evidence-lab-exit23` **if this name is not already used by other work**.
- Do not publish ports, mount host paths/volumes, or grant `--privileged` or the Docker socket.
- Do not run on a production daemon/host if policy prohibits demo containers.

**Do not delete an existing container with the same name.** If `evidence-lab-exit23` already exists, pick another name and substitute it consistently across all lab commands; never run `docker rm -f` to claim the name.

### 23.1. Preflight: Check Scope

```bash
docker context show
docker version
docker ps -a --filter 'name=^/evidence-lab-exit23$'
```

If output already lists a container, stop using this name for the lab and pick a new one.

### 23.2. Create a Demo Container and Make It Exit 23

```bash
docker run -d \
  --name evidence-lab-exit23 \
  --label training.scope=troubleshooting-001 \
  --network none \
  --read-only \
  alpine:3.23 \
  sh -c 'echo "APP_STDOUT: boot"; echo "APP_STDERR: synthetic failure" >&2; exit 23'
```

`docker run -d` returns the container ID once created/started. The `sh` process exits very quickly; the container object remains because `--rm` was not used.

`--network none` applies only to the demo container; pulling the image if needed still uses the **daemon's** network. `--read-only` fits because the script writes no files.

### 23.3. Read State and Exit Code

```bash
docker ps -a --filter 'name=^/evidence-lab-exit23$'

docker inspect evidence-lab-exit23 \
  --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect evidence-lab-exit23 \
  --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}} error={{.State.Error}}'
```

Expected substance of output:

```text
status=exited exit=23 oom=false
```

`State.Error` may be empty: Docker created/started the container successfully; **the shell itself intentionally exited 23**. This proves a non-zero exit code alone is not enough to blame the daemon.

### 23.4. Read Logs with Timestamps

```bash
docker logs --timestamps --tail 20 evidence-lab-exit23
```

You should see these two lines (leading timestamps will differ):

```text
... APP_STDOUT: boot
... APP_STDERR: synthetic failure
```

These are **application/process** logs, not daemon logs. If your logging driver/daemon does not support `docker logs` under current config, use the configured logging backend and note that limitation.

### 23.5. Read Docker Events Around the Run

```bash
docker events --since 15m --until 1s \
  --filter 'container=evidence-lab-exit23'
```

You may see `create`, `start`, and `die`, though completeness is **not guaranteed** if there were many events, the daemon restarted, the time window is off, or the Engine did not retain that history. If events are missing, do not re-run the demo or rename immediately just to get "clean" logs; note the missing source and likely reason.

Compare `StartedAt/FinishedAt` against log timestamps and events. No files need editing and no daemon actions are needed.

### 23.6. Lab Evidence Table

| Evidence | Expected | Interpretation |
| --- | --- | --- |
| `docker ps -a` | `Exited (23)` | Main process has terminated |
| `inspect .State.Status` | `exited` | Container is currently not running |
| `inspect .State.ExitCode` | `23` | Exit code returned by the shell command |
| `inspect .State.OOMKilled` | `false` | No Engine signal recording an OOM kill for this simulated failure |
| `docker logs` | Two stdout/stderr lines | Process executed and printed the error itself |
| `docker events` | Likely create/start/die | Engine timeline if events are still retained |
| `docker journal` | Not guaranteed to have a dedicated line | Daemon does not necessarily log a normal process exit as an error |

**Takeaway conclusion:** "Exit code 23 was determined by the simulated command; there is no OOM evidence in the lab" is a well-founded statement. "Docker Engine crashed" would be a wrong conclusion drawn solely from seeing a container `Exited`.

## 24. Lab: Keep the Container to Investigate Before Cleaning Up

This models an important discipline: **read evidence first, delete the right object afterward**.

### 24.1. Verify the Identifying Label

```bash
docker inspect evidence-lab-exit23 \
  --format '{{index .Config.Labels "training.scope"}}'
```

Expected:

```text
troubleshooting-001
```

If the label does not match, **do not perform cleanup** because you may be looking at someone else's container.

### 24.2. Confirm No Persistent Data

```bash
docker inspect evidence-lab-exit23 \
  --format 'mounts={{json .Mounts}} network_mode={{.HostConfig.NetworkMode}}'
```

This lab defines no bind mounts or named volumes; `.Mounts` is normally an empty array.

### 24.3. Remove Only the Exited Container

```bash
docker rm evidence-lab-exit23
```

`-f` is not needed since the container has already exited. Do not remove the Alpine image, as other labs/projects may share it. Do not run `docker system prune` or `docker volume prune`.

**After `docker rm`, you can no longer inspect the old container.** That is precisely why evidence must be collected before cleanup.

### 24.4. Advanced Exercise: Compare Events with Other Sources

If you have permission to read the journal on a Linux daemon host:

```bash
sudo journalctl -u docker.service -b --since '15 minutes ago' --no-pager
```

You **should not expect** to see `APP_STDERR` or exit code 23 in the daemon journal. They belong to the process/container logs and Engine event stream per the logging model. When comparing cross-host, record which **daemon** and timezone the journal belongs to.

## 25. Real-World Case A: API Continuously Restarting After Deploy

**Symptom:** `docker compose ps --all` shows API continuously `Restarting`, gateway 502/503 spikes.

**Collect before fixing:**

```bash
docker compose ps --all
docker compose logs --timestamps --tail 200 api
docker compose ps -q api
```

Get the actual ID, then run:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'

docker inspect CONTAINER_ID \
  --format 'image={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
```

Align timestamps with the release pipeline, **secret-redacted** resolved Compose config, healthcheck, and dependency logs.

### Testable Hypotheses

1. Entrypoint fails immediately on boot → app logs/exit code, image command.
2. Missing required variable → check config source/runtime env **without printing secret values**.
3. DB not ready → DB/gateway logs, `depends_on` does not replace runtime retries.
4. OOM → `OOMKilled`, cgroup/host metrics, kernel journal.
5. Wrong image architecture → image metadata, `exec format error`.
6. Volume permissions → UID/GID, mounts, runtime failure message.

**Avoid premature fixes:** `restart` may simply make the failure repeat faster; `up --force-recreate` may discard the old layer. Collect state and find the cause before deploying the appropriate change.

## 26. Real-World Case B: Healthy Container, Yet External HTTP Fails

**Symptom:** `docker ps` reports `Up`, `healthcheck` reports healthy, but external clients get `Connection refused` or `502`.

Steps:

1. Record the failing endpoint/host/port from the client.
2. Check `docker inspect ... .NetworkSettings.Ports` and `docker port`.
3. Verify the app is listening on the right port and interface inside the container; the healthcheck might only call internal `127.0.0.1`.
4. Check Compose `ports`, `networks`, and host binding `127.0.0.1` vs. `0.0.0.0`.
5. Inspect gateway/load balancer, TLS certificate, DNS, and host firewall.
6. Correlate request IDs and timestamps across client, gateway, and app.

### Premature Conclusions to Avoid

- "The container is healthy, so Docker networking must be fine" → **insufficient**.
- "The Docker port is published, so the Internet can definitely reach it" → **false** if bound to loopback or blocked by firewall/ingress.
- "Adding `--network host` or `--privileged` will fix it" → **unfounded** and increases security risk.

Active connectivity checks on production systems must follow policy and avoid write endpoints.

## 27. Real-World Case C: Data "Lost" After Recreate

**Symptom:** API still runs, but database/tables or upload directories appear empty after `docker compose up -d`.

**Stop all delete/reset actions immediately** and collect:

```bash
docker context show
docker compose config --services
docker compose ps --all
docker volume ls

docker inspect CONTAINER_ID \
  --format 'project={{index .Config.Labels "com.docker.compose.project"}} mounts={{json .Mounts}}'
```

Cross-check:

- Same daemon/context or a different machine?
- Did the Compose project name change before vs. after?
- Does the default named volume have a different project prefix?
- Is `external: true` or `name:` causing a shared volume reference?
- Did the app's `DATA_DIR` change after deploy?
- Did a migration/bootstrap reset data?
- Was the data previously stored in the **container writable layer**?
- Did someone run `down -v`/`volume rm` or a backup/restore?

**Do not conclude "Docker deleted the volume"** just because the app returns empty data. The old volume may still exist while the container attached a different one. For recovery, preserve state/storage metadata and follow the runbook; do not attach the volume to a one-off job with write access before understanding the consequences.

## 28. Real-World Case D: Daemon Down or Docker API Disconnected

**Symptom:** All `docker ps` and `compose ps` commands report inability to reach the Engine.

Check context first, since the fault may be the wrong endpoint, socket, or TLS:

```bash
docker context show
docker version
```

For a Linux daemon host managed by systemd:

```bash
systemctl status docker.service --no-pager -l
systemctl status docker.socket --no-pager -l
sudo journalctl -u docker.service -b -n 200 --no-pager
sudo journalctl -u containerd.service -b -n 100 --no-pager
```

Investigation directions:

- Invalid JSON in `daemon.json` or conflicting flags/`-H` in the systemd unit.
- Wrong Docker socket path/permissions or socket activation issue.
- `containerd`/runtime failure.
- Disk/inodes full, read-only filesystem, or unmounted backing filesystem.
- Network/iptables/bridge errors after a host update.
- Docker Desktop backend/WSL VM not running.
- User's rootless service down or context pointing to the wrong socket.
- Remote SSH/TLS, certificate, or firewall connectivity loss.

**Do not run `systemctl restart docker` reflexively before knowing the root error.** Restarting can affect every container on the host. Any service change requires authorization, a maintenance decision, backup/recovery, and verification.

## 29. Protecting Sensitive Data in the Evidence Bundle

State/logs/config are investigative assets, yet they may contain credentials, PII, internal IPs, registry names, filesystem paths, or production details.

### Fields That Must Not Be Pasted Raw into Public Tickets

- Full `docker inspect` JSON: especially `.Config.Env`, command arguments, and mount paths.
- `docker compose config`: resolved env, secret sources/references.
- App logs: Authorization headers, cookies, emails, tokens, payloads, or stack traces with connection strings.
- Daemon logs: registry endpoints, network topology, certificate paths, and metadata.
- `docker info`/`docker context inspect`: host configuration and remote endpoints.
- `docker exec env`, `printenv`: runtime environment may contain secrets.

### Safe Evidence Handling Workflow

1. Collect the **minimum necessary**, targeting exact IDs and time ranges.
2. Record collection time and collector identity.
3. Store evidence in a repository with ACLs, retention, encryption, and auditing.
4. Redact when quoting; retain originals under controlled access if incident policy requires it.
5. Do not alter/delete originals before checking forensics/legal hold requirements.
6. Before using external tools/cloud scanners, check data-transfer policy.
7. If a token was exposed in logs, execute rotation/revocation per security response.
8. Avoid putting production data into training examples, screenshots, or unapproved chats.

### Secret-Free Incident Report Template

```text
INCIDENT ID:
UTC START / DETECTED / COLLECTED:
SERVICE / PROJECT:
DAEMON HOST / CONTEXT:
CUSTOMER IMPACT:
CONTAINER IDS (affected / healthy peers):
IMAGE IDS / RELEASE DIGEST:
STATE / EXIT CODE / OOM / HEALTH:
LOG WINDOW:
EVENT WINDOW:
COMPOSE FILES / ENV SOURCE (redacted):
NETWORK / PORT / MOUNT SUMMARY:
HOST RESOURCE / KERNEL EVIDENCE:
CHANGES BEFORE INCIDENT:
HYPOTHESES WITH SUPPORTING / CONTRADICTING EVIDENCE:
NEXT SAFE EXPERIMENT OR CHANGE:
OWNER / APPROVER / ROLLBACK:
VERIFICATION / FOLLOW-UP:
```

Explicitly record data that **could not be collected** and why, e.g., "daemon inaccessible" or "previous boot journal unavailable." That is valuable information and should never be replaced with guesses.

## 30. A Good Hypothesis Must Have a Discriminating Check

After gathering evidence, avoid vague conclusions like "Docker broke."

| Hypothesis | Supporting evidence | Contradicting evidence | Low-risk verification step |
| --- | --- | --- | --- |
| API hit OOM | `OOMKilled=true`, kernel/cgroup memory pressure | Different exit, normal resources, no OOM evidence | Check memory limit and metrics at failure time |
| App listening on wrong interface | Local health OK, host port unreachable | Internal listener right and host mapping OK | Inspect container config and listener if authorized |
| Database not ready | App log timeouts, bad DB health at same time | DB healthy and different request path | Compare gateway/app/DB timelines |
| Config drift after deploy | New Compose model differs from runtime inspect | Container was recreated with current config | Compare container ID/Created against deploy |
| Wrong image | Image ID differs from release manifest | Image ID/digest match | Verify artifact by platform and provenance |
| Wrong volume/permissions | Different mount source/destination or UID/GID mismatch | Mount right and permissions valid | Inspect mounts, check host/storage metadata |
| Docker daemon dead | `docker version` server missing; journal fatal error | Wrong context, remote network error, daemon active | Verify right daemon host + service journal |
| Host disk full | `df -h`/`df -i` exhausted, daemon errors | Filesystem has quota, error on another path | Verify backing filesystem and path |
| Healthcheck hitting wrong endpoint | Container unhealthy yet business endpoints work | Probe reflects actual request failures | Check `.State.Health.Log` and readiness contract |

**A stronger hypothesis predicts an observation that differs from competing hypotheses.** For example, "OOM vs. admin SIGKILL" cannot be distinguished by exit 137 alone; you need OOM flags/kernel logs and operation/audit timelines.

## 31. Choose the Smallest Fix and Verify After Changing

Once you have a sufficiently supported cause/hypothesis, select the narrowest action:

- Compose config error → fix the exact variable/field, validate `docker compose config`, and deploy `up` if recreation is needed.
- Buggy image → rollback/pin a verified image digest rather than only `restart`ing the old container.
- DB not ready → fix readiness, retries/timeouts, and dependency policy instead of looping restarts indefinitely.
- Volume permission → fix UID/GID/ACL/mount on the exact path rather than `chmod 777` or running everything as root.
- Host disk pressure → manage retention, locate the actual data consumer, and back up before risky cleanup.
- Broken Docker daemon config → validate and apply fix in a maintenance window; never delete the Docker data root.
- Gateway route error → fix routing/health-aware pool instead of bypassing network security.

### Before/After Evidence Must Compare the Same Criteria

```text
BEFORE
- error rate: ...
- affected container ID/state: ...
- image ID/digest: ...
- last failing request / timestamp: ...
- volume mount/network/health: ...

CHANGE
- approved action:
- owner/time:
- rollback trigger:

AFTER
- new container ID/state if recreated: ...
- image ID/digest/config match: ...
- readiness + business smoke tests: ...
- latency/error rate + user impact: ...
- data consistency + logs/events over observation window: ...
```

Seeing `docker compose up -d` succeed without testing user-facing behavior is not enough to declare recovery. Observe over a time window suited to the incident type.

### Root Cause and Systemic Lessons

Once the service stabilizes, summarize:

1. **Trigger:** the specific change or event.
2. **Mechanism:** how the failure occurred, backed by evidence.
3. **Why not detected earlier:** what healthcheck, test, alert, capacity check, or guardrail was missing?
4. **Recovery:** which action worked, and at what disruption cost?
5. **Preventive actions:** tests/regression checks, policy, observability, runbooks.
6. **Uncertainty:** what remains undetermined or what data was lost?
7. **Owner/deadline:** who owns seeing follow-up items to completion?

## 32. Common Diagnostic Pitfalls

| Claim/behavior | Why it is wrong or incomplete |
| --- | --- |
| "`docker ps` shows `Up`, so the app is healthy." | Only shows main process running; check health/readiness |
| "Exit 137 definitely means OOM." | SIGKILL has several sources; check OOM flag and kernel/metrics |
| "Empty `docker logs` means no incident happened." | App may not have started, or driver/retention differs |
| "`docker compose config` reflects the currently running container." | Current model may have changed after container creation |
| "`docker pull` updated the running container." | Container keeps its image ID until recreated |
| "`docker compose restart` applies new environment variables." | Restart keeps the configuration from container creation |
| "Same-named volumes on two hosts share data." | Local volumes are per-daemon/backend, not auto-synced |
| "If the client fails, the Docker daemon must be dead." | Context/socket/TLS/remote network can also fail |
| "`journalctl` on my laptop reads logs from the remote Docker host." | Journal reads the host where the command executes |
| "A screenshot of `docker ps` is enough for RCA." | Lacks timeline, config, logs, state, and resource evidence |
| "`docker events` is an infinite audit trail." | Event stream and history are bounded |
| "Restart first and collect logs later works just as well." | Can lose state, logs, writable layer, or timeline |
| "`down -v` is a safe way to clean up errors." | Can delete data volumes |
| "`docker system prune -a` affects no one else." | Can remove rollback artifacts or other projects' resources |
| "Sharing full `docker inspect` publicly is always safe." | Can expose environment variables, mounts, and metadata |
| "No healthcheck shown means healthcheck passed." | One may simply not be configured |
| "`--network host`/`--privileged` fixes every connectivity/permission error." | Expands privileges and rarely solves the root cause |
| "OOM always means add more RAM." | Must check memory leaks, concurrency, quotas, and memory pressure |
| "One HTTP 200 proves the outage is over." | Requires SLO/time-window and business data verification |
| "Once fixed, there is no need to save evidence." | Without RCA/regression guardrails, incidents easily recur |

## 33. Self-Check Questions and Exercises

**Exercise 1 – Scope.** You get an alert that the API on server B is failing, but Docker CLI on laptop A is using a different context. What are the first three checks to run? Why can `journalctl` on A be misleading?

**Exercise 2 – Exit 137.** A container shows `Exited (137)`. List the evidence you must collect before writing "OOM" into the incident ticket.

**Exercise 3 – State vs. health.** A container shows `Up 20 minutes` but has health status `unhealthy`. Which command shows healthcheck history? Why is `Up` insufficient?

**Exercise 4 – No logs.** `docker logs` prints nothing, yet `docker run` failed with `OCI runtime create failed`. Which evidence sources should you check?

**Exercise 5 – Time.** CI records a release at 10:00 UTC, the host journal prints 17:00 local time, and app logs print `Z`. What steps prevent wrong ordering conclusions?

**Exercise 6 – Config.** `docker compose config` shows `APP_MODE=prod`, while the running container still sees `dev`. Why might this happen? Why is `restart` insufficient?

**Exercise 7 – Multi-file Compose.** One operator runs `-f compose.yaml -f compose.prod.yaml`, while another runs without the override. What must be recorded in the evidence?

**Exercise 8 – Image.** The registry has a new `app:release` tag, yet the container still runs the old image ID. Which commands confirm this, and why does `docker pull` not swap the container's image?

**Exercise 9 – Data.** After `up --force-recreate`, the app sees an empty upload directory. What evidence do you need before concluding the volume was lost?

**Exercise 10 – Host port.** Inside the container, the app reaches `http://127.0.0.1:8080`, while a host client calling `http://127.0.0.1:18080` fails. Outline the investigation path.

**Exercise 11 – Disk.** `docker system df -v` is small, yet `df -h` reports the filesystem is full. List data sources outside Docker's accounting.

**Exercise 12 – Security.** An engineer plans to paste full `docker inspect` output into a public issue. What are the risks, and how should evidence be recorded safely?

**Exercise 13 – Events.** Why shouldn't `docker events --since 24h` be treated as a complete audit trail? What is needed for long-term investigation?

**Exercise 14 – Lab.** The demo container returned exit code 23, `OOMKilled=false`, and logs containing `synthetic failure`. What is the strongest supported conclusion?

**Exercise 15 – Emergency.** A service is continuously writing bad data, and the on-call has not finished gathering logs. Can containment happen first? What should be done to preserve information?

**Exercise 16 – Docker Desktop.** There is no `docker.service` on a Windows laptop, and Docker CLI reports `Cannot connect`. Why is `sudo systemctl restart docker` not the answer?

**Exercise 17 – Before/after evidence.** After fixing port mapping, the container is healthy yet external users still fail. Propose three verification checks across different layers.

**Exercise 18 – Root cause.** A log records `database connection timed out` right after deploy. Name at least three competing hypotheses and how to distinguish each without deleting data.

### Guided Answers

1. Check `docker context show`, `docker version`, and the endpoint/Compose project. `journalctl` on A reads A's journal rather than fetching logs from Docker host B.
2. `State.ExitCode`, `OOMKilled`, `State.Error`/timestamps, kernel OOM journal, cgroup/memory monitoring, Docker events, and operation history.
3. `docker inspect CONTAINER --format '{{json .State.Health}}'` when a healthcheck exists; `running` only says the process is alive, not that it is ready.
4. CLI/API error, `State.Error` if the container object exists, daemon/containerd journal, and host/kernel logs; if the app never started, stdout/stderr may be absent.
5. Convert to UTC/timezones, verify clock sync/NTP, timestamp sources, buffering, and correlation/request IDs.
6. The container may have been created from an older model; `restart` does not recreate its environment. Compare container `Created`/image/config and apply `up` when changing the model per plan.
7. Working directory, `-f` list/order, `--env-file`, project name, CLI version, redacted resolved model, and container creation time.
8. `docker inspect CONTAINER --format '{{.Image}}'` and `docker image inspect` against the release reference. Pull only updates the image store; the service needs recreate/rollout.
9. Docker context, project, volume name/source/destination, `.Mounts`, app data path, previous release, and any `down -v`/migration actions.
10. App listening address/port, `docker port`, inspect published ports, host bind, Docker Desktop/remote context, firewall/ingress.
11. Host journal, bind mounts, OS files, external storage, logs on another backend, inode usage, and caches not fully captured in Docker stats.
12. Environment variables, command arguments, secret paths, and IP/topology may leak. Extract required fields, redact, and store originals in an ACL-protected location.
13. Event history is bounded, and daemon restarts/retention can drop events; use a long-term audit/observability collector with timestamps and access controls.
14. The shell command in the lab started and exited 23 on its own; there is no evidence Docker recorded an OOM kill in that run. Not enough to conclude anything about other workloads.
15. Yes, if protecting data/safety takes priority; record the decision, time/action/owner, collect minimal feasible evidence, and follow the incident-response runbook.
16. Docker Desktop manages its own backend/VM; use Desktop diagnostics, Docker context, Engine state, and platform logs in the right place rather than Linux systemd commands on the wrong host.
17. Internal container/app listener, host port mapping + local host request, gateway/client external route + TLS/firewall, and request tracing.
18. DB not ready, wrong DNS/network/secret/TLS, exhausted connection pool, or overloaded DB. Compare DB health, protected API runtime config, network metrics, and gateway/DB timelines.

## References

- [Docker CLI – docker ps](https://docs.docker.com/reference/cli/docker/container/ls/): list and filter containers by state.
- [Docker CLI – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): runtime metadata, health, mounts, networks, and Go templates.
- [Docker CLI – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): timestamps, tail, and follow.
- [Docker CLI – docker system events](https://docs.docker.com/reference/cli/docker/system/events/): Engine events and filters.
- [Docker CLI – docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/): service/container status per project.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): model after merge/interpolation.
- [Docker CLI – docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/): logs of services in a project.
- [Docker Docs – Docker daemon logs](https://docs.docker.com/engine/daemon/logs/): daemon logs on Linux, Docker Desktop, and other platforms.
- [Docker Docs – Logging drivers](https://docs.docker.com/engine/logging/configure/): storing and retrieving container stdout/stderr.
- [Docker Docs – Docker context](https://docs.docker.com/engine/manage-resources/contexts/): identifying Docker CLI endpoints.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): data locations and lifecycles.
- [Docker Docs – Networking](https://docs.docker.com/engine/network/): networks, DNS, and container connectivity.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory/CPU limits and OOM behavior.
- [Docker Docs – HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): healthcheck state and history.
- [systemd – journalctl manual](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): filtering logs by unit, boot, time, and priority.

## Conclusion

**Reliable Docker diagnostics begin by preserving state, logs, configuration, and events before intervening.** Identify the right daemon/context/Compose project, record container IDs with timestamps, check `State`/exit/OOM/health, read logs within the incident window, and correlate events with daemon/kernel journals. Next, compare the **current Compose model** against the **created container runtime**, image ID/digest, mounts, network/ports, and host resources.

Never let a single measurement drive a definite conclusion: `Up` does not equal ready, exit 137 does not automatically mean OOM, `docker logs` does not represent daemon logs, Compose config does not necessarily match the running container, and pulling an image does not update old containers. Evidence must be aligned on a timeline, attributed to its source, and sanitized to avoid leaking secrets.

Only after forming a testable hypothesis should you apply the smallest change with an owner, backup/rollback, and impact assessment. Afterward, re-measure **the same before/after criteria**, verify both user-facing endpoints and business data, and document the root cause, remaining uncertainties, and preventive measures. Doing so resolves Docker incidents faster without sacrificing data integrity or destroying clues needed for the next investigation.
