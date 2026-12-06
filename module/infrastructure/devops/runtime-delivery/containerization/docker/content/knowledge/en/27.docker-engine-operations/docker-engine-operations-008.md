# Log Rotation and Preventing Container-Driven Disk Exhaustion

## Learning Objectives

After this lesson, you will be able to:

- Explain the flow **stdout/stderr → Docker logging driver → log destination/storage** and distinguish it from application logs written directly to the filesystem.
- Explain why default `json-file` can fill the Docker host disk, and how `local` or `json-file` with `max-size`/`max-file` caps locally retained log data.
- Choose an appropriate logging driver among `json-file`, `local`, `journald`, and centralized log services based on operational, retention, cost, integration, and compatibility needs.
- Configure **daemon defaults**, **per-container**, and **per-Compose-service** logging; understand that default changes apply only to newly created containers.
- Use `docker info`, `docker inspect`, `docker logs`, `docker system df`, `docker ps --size`, and filesystem/monitoring telemetry to locate disk consumers.
- Distinguish **size/file-count** rotation from **time-based** retention, **non-blocking buffer** limits, and remote log backend retention.
- Practice generating a **bounded** amount of logs, observing both `json-file` and `local` drivers, verifying older log eviction after rotation, and cleaning up only lab containers.
- Follow a safe runbook when disk is nearly full, avoiding direct deletion of open Docker log files or broad `prune` commands that could destroy retained data.
- Design storage budgets, alerts, access policies, and log retention for production environments.

## 1. Scenario: Services Are Running Yet the Docker Host Runs Out of Space

Suppose a service continuously writes access logs, debug traces, or stack traces to stdout at high speed. On rootful Docker Engine on Linux, the daemon can write those lines into files inside Docker's data area.

If the driver is **`json-file` without configured rotation**, file size can grow without any default size limit. The system may suffer:

- Image pulls/builds failing with `no space left on device`.
- Inability to create containers, network metadata, or temporary files.
- Logging driver failing to write new logs; the app may block on stdout/stderr if using blocking delivery.
- Co-located services on the host failing because they share the filesystem/partition.
- Operators losing full log visibility right when an incident strikes.

### A Quick Estimate

If a container emits **10 MiB of logs per minute**, over 24 hours it produces roughly **14,400 MiB (14.06 GiB)** before accounting for metadata, compression, or overhead. Across multiple replicas, the total rises even faster.

However, distinguish **log generation rate** from **logs retained on local disk**. Log rotation caps retained bytes; it does not stop the application from printing logs. Incidents will recur if the log source or other storage areas are not managed.

**Central questions:** Where do log records live, how long are they kept, who rotates them, and how do we verify this in practice?

## 2. Path Model of a Log Line

~~~mermaid
flowchart TD
    APP["Application<br/>stdout / stderr"] --> PIPE["Docker/container runtime<br/>log stream"]
    PIPE --> DRIVER{"Logging driver"}
    DRIVER --> JSON["json-file<br/>JSON files on Docker host"]
    DRIVER --> LOCAL["local<br/>optimized internal format + rotation"]
    DRIVER --> JOURNAL["journald/syslog<br/>host logging service"]
    DRIVER --> REMOTE["fluentd / gelf / cloud...<br/>remote log backend"]
    JSON --> CLI["docker logs<br/>if driver allows reading"]
    LOCAL --> CLI
    JOURNAL --> CLI
    REMOTE -.-> CACHE["Dual logging cache<br/>if needed and enabled"]
    CACHE --> CLI
~~~

Docker Engine manages **logging drivers** at the container level. When an app writes a line to stdout/stderr, the driver receives it; how it is stored, rotated, queried, and handles failures depends on the specific driver and configuration.

**Not every container uses `json-file`:** the daemon has a default driver, yet individual containers or Compose services can override it. Nor do all drivers keep logs under `/var/lib/docker/containers`.

A completely separate path:

~~~text
Application -> /var/log/app/app.log
                        |
                        +-- container writable layer
                        +-- volume / bind mount if configured
~~~

If an app **writes only to internal files**, the Docker logging driver **does not capture that file automatically**. When troubleshooting, trace the exact log path before tuning the driver.

## 3. "Docker Disk Full" Can Stem from Multiple Data Types

| Data type | Examples | Management mechanism |
| --- | --- | --- |
| **Container stdout/stderr logs** | `json-file`, `local`, dual logging cache | Log driver rotation, cache options, collectors |
| **Application file logs** | `/var/log/app/error.log` in writable layer/volume | Application, logrotate/sidecar, or file-management workflow |
| **Container writable layer** | Caches, temporary downloads, core dumps, report files | Write design, cleanup, container lifecycle |
| **Named/anonymous volumes** | Database files, uploads, persistent log folders | Backups, retention, app housekeeping, volume lifecycle |
| **Image layers** | Base images and release versions | Image inventory/retention; remove verified unused artifacts |
| **Build cache** | BuildKit cache, build layers, cache mounts | Cache quotas, builder GC, CI housekeeping |
| **Daemon/system logs** | `dockerd` logs, host journal | journald/syslog/OS policies, not directly controlled by container log opts |
| **Overlay/writable filesystems outside Docker** | Data, temp backups, host application logs | OS disk tools and storage management |

**One `docker system df` command is not the whole capacity map:** it covers images, containers, local volumes, and build cache per Engine accounting, yet **does not replace measuring log files, host filesystems, and bind mounts**.

## 4. Docker Should Receive Logs via stdout and stderr

Standard containerization recommendations:

- **stdout:** application events, access logs, structured operational telemetry.
- **stderr:** errors or warnings per application convention; do not assume all frameworks map severities identically.
- Each line includes timestamp, severity, and service/request/trace identifiers where appropriate.
- Never use the container writable layer as a long-term log store by default.

~~~python
import json
import sys
import time

print(json.dumps({
    "ts_unix": int(time.time()),
    "level": "INFO",
    "service": "api",
    "event": "started"
}), flush=True)

print("Database connection failed", file=sys.stderr, flush=True)
~~~

These two streams let Docker Engine and log collectors ingest logs without hunting for arbitrary files inside images. Still, **stdout/stderr do not provide retention by themselves**. Capping logs on the Docker host still requires configuring the driver or log backend.

### Avoid Unnecessary Logging

Never log full request/response payloads, access tokens, cookies, passwords, secrets, personal data, or `Authorization` headers. Add rate limiting/sampling in the app for high-frequency debug logs and fix crash loops generating endless stack traces.

## 5. Key Logging Drivers

| Driver | Log destination | Stored locally? | How disk growth is handled |
| --- | --- | --- | --- |
| `json-file` | Docker-managed JSON files | Yes | Requires `max-size` + `max-file` to rotate |
| `local` | Docker's optimized internal file format | Yes | Default rotation + compression; custom quotas supported |
| `journald` | Host systemd journal | Usually on host per journal settings | Managed via `journald.conf`/`journalctl` policies and journal quotas |
| `syslog` | Host/remote syslog per configuration | Depends on syslog destination | Managed at the syslog collector/host |
| `fluentd`/`gelf` | Remote collector | May keep dual logging cache | Manage collector, network outages, and cache |
| `awslogs`/`gcplogs`/`splunk` | External logging service per driver | May cache depending on driver/Engine | Retention/quotas/costs on destination service |
| `none` | Discards logs via Docker driver | Nothing readable via `docker logs` | Avoids log storage yet loses default visibility |

Exact availability depends on Docker Engine version, OS, plugins, and backends. Never assume every driver shares `max-size`, `max-file`, or `docker logs` support.

### Choosing by Requirement

- **Standalone hosts / small app stacks:** consider `local` with suitable quotas; Docker Docs recommend `local` for many non-Kubernetes setups due to built-in default rotation.
- **Tooling requiring Docker JSON files:** use `json-file` with explicit limits configured.
- **Systems standardized on journald:** integrate with journald and set journal disk quotas.
- **Production needing long retention and multi-host search:** centralized log backend with access control, retention, and outage handling.
- **Kubernetes:** verify container runtime/log collector requirements and `json-file` compatibility; never arbitrarily swap drivers on cluster nodes.

## 6. `json-file`: Why Does the Default Risk Filling the Disk?

Docker Engine uses `json-file` as its default logging driver for backward compatibility and broad integration support.

A log line may be stored like:

~~~json
{
  "log": "GET /health 200\n",
  "stream": "stdout",
  "time": "2026-11-30T08:00:00.000000000Z"
}
~~~

This is an **illustrative representation** of one record, not a file-creation script. In real `json-file` logs, each line is normally one JSON object.

### Two Rotation Options

~~~bash
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 echo hello
~~~

| Option | Meaning | Documented default |
| --- | --- | --- |
| `max-size` | Maximum size of a single log file before rotation | `-1` (unlimited) |
| `max-file` | Maximum number of log files kept; oldest dropped when exceeded | `1`; effective only when `max-size` is set |
| `compress` | Compress rotated log files when supported | `false` for `json-file` |

**Easy-to-miss detail:** Setting `max-file=3` **without `max-size`** does not enable rotation. `max-file` takes effect only when `max-size` is positive and active.

### Do Not Treat Quotas as Rigid Byte Guarantees

If you set `max-size=10m` and `max-file=3`, treat it as a budget of roughly **30 MiB of log data per container** plus metadata, overhead, rotation transitions, and other storage consumers. Never treat that multiplication as a guarantee that filesystem usage stays strictly below 30 MiB to the last byte.

Source: [Docker Docs — JSON-file logging driver](https://docs.docker.com/engine/logging/drivers/json-file/).

## 7. `local`: Driver with Default Rotation and Compression

The `local` driver writes logs in Docker's custom format designed to lower overhead and support built-in rotation:

~~~bash
docker run --rm \
  --log-driver=local \
  alpine:3.21 echo hello
~~~

Defaults described by Docker Docs:

| Option | Default value | Meaning |
| --- | --- | --- |
| `max-size` | `20m` | Size threshold before rotating |
| `max-file` | `5` | Retain up to five log files |
| `compress` | `true` | Compress rotated files |

With these defaults, Docker Docs describe an approximate budget of **100 MB of uncompressed log data per container**, not a byte-exact guarantee.

For shorter retention:

~~~bash
docker run --rm \
  --log-driver=local \
  --log-opt max-size=5m \
  --log-opt max-file=4 \
  alpine:3.21 echo hello
~~~

**Do not open `local` files with a JSON reader:** this format is not `json-file`. Use `docker logs` or supported APIs. The Docker daemon manages these files; manual manipulation can break reading/rotation.

Source: [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/).

## 8. `local` vs. `json-file`: Operational Comparison

| Criterion | `json-file` | `local` |
| --- | --- | --- |
| Format | JSON text per record | Docker-optimized binary/custom format |
| Typical Engine default | Usually the default driver | Must be selected or set as daemon default |
| Default rotation | **No** when `max-size=-1` | **Yes**, `20m` and `5` |
| Compresses rotated files | Optional `compress`, default false | Optional `compress`, default true |
| `docker logs` | Readable | Readable |
| External tools reading driver files | Should not edit/read directly for management | Not JSON; never modify manually |
| When to use | Tooling compatibility, Kubernetes integration, or existing policy | Safe default rotation and lower overhead on standard Engines |

Do not switch drivers merely because `local` "sounds better everywhere." An older collector parsing `json-file` directly (though not ideal long-term) may fail to parse `local`. Migration plans must verify how your infrastructure ingests logs.

## 9. Daemon Defaults: `daemon.json`

If **authorized to administer Docker Engine** with an approved change plan, you can set the default logging driver:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "4",
    "compress": "true"
  }
}
~~~

Or if keeping `json-file`:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
~~~

**Important syntax:** In `daemon.json`, `log-opts` values must be **JSON strings**, including numbers like `"3"` and booleans like `"true"`. Never write:

~~~json
{
  "log-opts": {
    "max-file": 3,
    "compress": true
  }
}
~~~

This last snippet is a **type anti-example** for `log-opts`, not a valid daemon configuration to deploy.

### Do Not Overwrite the Entire System `daemon.json`

A live daemon may already have `hosts`, `data-root`, registry mirrors, insecure registries (if controlled), runtimes, cgroups, and other settings. **Merge only the approved `log-driver`/`log-opts` fields into the existing configuration**, validate, and review—never paste a minimal JSON over the whole file and wipe operational settings.

## 10. Where Does `daemon.json` Live and How Does It Take Effect?

| Environment | Common config location/method |
| --- | --- |
| Rootful Linux Docker Engine | `/etc/docker/daemon.json` |
| Rootless Linux Docker Engine | `~/.config/docker/daemon.json`, or `$XDG_CONFIG_HOME/docker/daemon.json` |
| Docker Engine on Windows | `C:\ProgramData\docker\config\daemon.json` for matching setups |
| Docker Desktop | Docker Desktop → **Settings → Docker Engine**, per UI/version |
| Remote Docker context | Configured on the **remote daemon**, not the laptop running Docker CLI |

The daemon may use `--config-file` or other flags rather than the default path. Setting the same option in both startup flags and the config file can cause conflicts, preventing the daemon from starting.

### Production Change Workflow

1. Confirm the exact Docker context, host/VM, daemon, and restart policy.
2. Take a **config backup** via an authorized administration workflow.
3. Review JSON syntax, file permissions, and startup flag conflicts.
4. **Schedule a maintenance window:** restarting the daemon can disrupt containers/clients depending on `live-restore`/restart policies.
5. Deploy and restart Docker via the managed service manager or Docker Desktop.
6. Verify `docker info` and a **newly created** container.
7. Schedule **recreating existing containers** to adopt the new defaults; do not treat a daemon restart alone as sufficient.

**Never edit `daemon.json` or run `systemctl restart docker` in production as a lab step.** The main lab in this lesson uses only per-container overrides without altering global daemon settings.

Sources: [Docker Docs — Daemon configuration overview](https://docs.docker.com/engine/daemon/), [Configure logging drivers](https://docs.docker.com/engine/logging/configure/).

## 11. Per-Container Log Configuration via `docker run`

To test a policy without altering the daemon:

~~~bash
docker run --rm \
  --log-driver=json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  alpine:3.21 echo hello-json

docker run --rm \
  --log-driver=local \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  alpine:3.21 echo hello-local
~~~

**Note:** `--rm` containers are removed immediately upon exit, leaving nothing behind to inspect `HostConfig.LogConfig`. In the main lab, we will use `--name` **without immediate `--rm`** to inspect metadata before cleaning up.

### Configuration Can Vary Per Container

- Container A uses `json-file` with `max-size` 5m.
- Container B uses `local` with `max-size` 20m.
- Container C uses a remote driver with bounded local cache.

Never assume a container uses the daemon default without inspecting that container. In Compose, service-level `logging` overrides the daemon default.

## 12. Configuration in Docker Compose

In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: example/worker:1.0
    logging:
      driver: "json-file"
      options:
        max-size: "5m"
        max-file: "5"
~~~

This is a **service configuration pattern**, not an immediately runnable lab because the example images do not exist. Compose `logging.driver` and `logging.options` configure the log driver when Docker Engine creates the containers.

### Why Define Logging Directly in the Compose File?

- The policy **can be reviewed alongside source code** and deployed consistently.
- A noisy worker can have different retention than the API.
- It does not depend silently on daemon defaults unless intentionally inherited.
- During incidents, expected configuration can be checked in Git and compared against runtime.

**Type note:** Write `max-file: "3"` as a quoted string rather than a bare number, and `max-size: "10m"`, for consistent handling across Compose and the daemon.

### Caution: Difference Between `config` and Runtime

~~~bash
docker compose config
docker compose ps -a
~~~

`docker compose config` only proves the YAML parsed/merged cleanly. It **does not guarantee the daemon supports the driver, containers were created with those settings, or remote backends enforce retention**.

Source: [Docker Docs — Compose container spec: logging](https://docs.docker.com/reference/compose-file/container-spec/#logging).

## 13. Default Changes Apply Only to Newly Created Containers

This is a **mandatory operational rule**:

~~~text
T0: Create container A with unrotated json-file
T1: Change daemon default to local, restart daemon
T2: Container A still retains the LogConfig from creation
T3: Create new container B -> inherits the new daemon default
T4: Recreate A with new config -> A now receives the new LogConfig
~~~

Docker Docs state clearly that default log driver/options **do not apply retroactively** to existing containers. Even after `docker start` on container A or a daemon restart, container A does not switch drivers on its own.

**In Compose:** After updating `logging` on a service, run `docker compose up -d` per your rollout procedure so Compose recreates the container when needed, then inspect the **new container ID**. When forcing recreation intentionally in a lab, you can use:

~~~bash
docker compose up -d --force-recreate
~~~

**Never run `--force-recreate` recklessly in production:** recreation disrupts service, wipes ephemeral state, and requires a drain/rollback plan. Named volumes persist separately, yet the container writable layer is replaced.

**`docker update` is not a general way to change the log driver/rotation of an existing container.** Changing logging policy requires recreating the container with the desired configuration.

## 14. Checking Daemon Defaults vs. Actual Per-Container Settings

### Check Active Docker Engine

~~~bash
docker context show
docker info --format 'Engine={{.Name}} LoggingDriver={{.LoggingDriver}}'
docker version
~~~

`docker info` reports the **current daemon's** default driver; it does not prove every container uses that driver.

### Inspect an Existing Container

~~~bash
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  CONTAINER_NAME
~~~

Example output:

~~~text
Driver=json-file Options={"max-file":"3","max-size":"10m"}
~~~

Replace `CONTAINER_NAME` with a **real container name/ID** you own; option keys may appear in another order. If `Driver=local` shows no `max-size` in options, the driver still enforces its **own built-in defaults** per Docker docs—do not conclude `local` is unlimited.

### Check Log File Path

~~~bash
docker inspect --format 'LogPath={{.LogPath}}' CONTAINER_NAME
~~~

`LogPath` returns a path for file-based drivers, or may be empty/different depending on driver/backend. **Do not try to open or delete that file**; the Docker daemon must manage it. On Docker Desktop, the path belongs inside the Linux VM rather than directly on macOS/Windows.

## 15. Reading Logs via Docker CLI with Control

~~~bash
# Read only the latest 20 lines.
docker logs --tail 20 CONTAINER_NAME

# Read from the past 10 minutes with timestamps.
docker logs --since 10m --timestamps --tail 100 CONTAINER_NAME

# Follow new logs; exit with Ctrl+C.
docker logs --follow --tail 20 CONTAINER_NAME
~~~

**Never run unbounded `docker logs CONTAINER_NAME` on a container with massive accumulated logs**, especially during an incident. It can stream huge volumes across the API/terminal. Always use `--tail`, `--since`, `--until`, and `--timestamps` during investigation.

`docker logs` reads `json-file`, `local`, and `journald` in supported setups; remote drivers may require **dual logging cache**. With `none` or unsupported drivers/caches, output may be empty or error out. Never conclude the app "produced no logs" solely because a command failed.

### `docker logs` Is Not a Long-Term Audit System

Rotation discards old logs per configuration. When forensic retention, compliance, or centralized search is required, use an appropriate log collection/storage system; `docker logs` cannot retrieve records already rotated out of the local store.

## 16. Rotation Is a Size Cap, Not Time-Based Retention

With `max-size=5m` and `max-file=3`:

~~~text
logs emitted
    |
    v
active.log reaches threshold -> rotated.1
    |
    v
active.log reaches threshold again -> rotated.2
    |
    v
continues -> oldest file discarded when file count exceeds limit
~~~

This is a **conceptual diagram**, not Docker's exact internal filenames. Never reference `rotated.1` to access files directly on disk.

### Frequently Overlooked Cases

A **high-volume** container: a 15 MiB budget may hold only a few minutes of logs.

A **low-volume** container: 15 MiB may retain weeks of logs, depending on lifecycle.

Hence `max-size`/`max-file` primarily enforce a **disk budget**, not a "keep exactly 7 days" guarantee. If strict day/month retention and searchability are required, use a log backend with time-based retention and verify delivery.

Compressing rotated logs lowers average disk footprint at the cost of CPU/disk overhead, and still does not retain logs forever.

## 17. Remote Logging: Relieving Host Pressure While Adding Dependencies

A driver forwarding logs to a collector can provide:

- Multi-container/multi-host log search.
- Retention by days, size, or storage tier.
- Access control, querying, alerting, and dashboards.
- Audit and incident-response support.

Yet you must handle:

- Collector unavailability or network partitions.
- Authentication/certificates and credential rotation.
- Backpressure, retries, and buffering plans.
- **Host-side** cache usage, if enabled.
- Retention/cost/exfiltration risks at the destination.
- Completeness during collector outages or dropped records.

### Illustrative Service Example

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: fluentd
      options:
        fluentd-address: "tcp://127.0.0.1:24224"
        tag: "api.demo"
~~~

This is a **driver illustration**; do not run on a host without a `fluentd` collector. `127.0.0.1` in log-driver config is normally resolved by the Docker daemon on the **daemon host**, not inside the app container's loopback. Exact connection, buffering, and availability behavior depend on the remote driver and Engine version.

**Do not switch to a remote log driver expecting local disk usage to stay zero:** Docker may keep a cache for `docker logs`, and collectors/host journals also consume managed space.

## 18. Dual Logging Cache When Using Remote Drivers

Docker Engine provides **dual logging**: when a driver does not support reading logs directly via `docker logs`, the Engine can maintain a local cache using the `local` format so `docker logs` still works.

Per Docker Docs, this cache is usually enabled by default when needed, with defaults:

| Cache option | Default | Meaning |
| --- | --- | --- |
| `cache-disabled` | `false` | Enables local cache when applicable |
| `cache-max-size` | `20m` | Size before rotation |
| `cache-max-file` | `5` | Number of cache files retained |
| `cache-compress` | `true` | Compress rotated cache files |

Illustrative configuration when running an actual **remote driver/collector**:

~~~text
--log-opt cache-max-size=5m
--log-opt cache-max-file=2
--log-opt cache-compress=true
~~~

**Do not attach cache options to `json-file`/`local` assuming they create a second dual cache.** Dual logging applies when a driver lacks native read support, rather than replacing native reads on `json-file`/`local`/`journald`.

### Critical Caveat

Docker Docs note that the dual logging cache may fail to record copies if the **remote logging write fails**; the cache is not a guaranteed at-least-once queue. Ring-buffer/local-write mechanics have limits and can lose logs under certain conditions.

To **guarantee log delivery**, evaluate the centralized logging system's delivery semantics, retries/acks, disk buffering, and outage policies—never infer durability merely from dual logging cache existing.

Source: [Docker Docs — Use docker logs with remote logging drivers](https://docs.docker.com/engine/logging/dual-logging/).

## 19. `journald`: Quotas Are Managed at the Journal Layer

On a Linux host using systemd:

~~~bash
# Read-only check of total journal disk usage.
journalctl --disk-usage
~~~

Containers using the `journald` driver send logs to the host journal, which enforces its own size/retention rules. Relevant settings typically include `SystemMaxUse`, `SystemKeepFree`, `RuntimeMaxUse`, and retention periods per systemd/journald configuration.

**Understand the context:**

- `journald` is not present on every host/environment.
- Journals can be persistent or volatile; observed disk usage differs.
- Non-Docker services also write to the same journal.
- Docker's `json-file` `max-size`/`max-file` **are not** `journald` retention settings.

**Never run `journalctl --vacuum-*` on a production host as a casual lab cleanup.** Vacuuming journals can destroy forensic evidence for other host services; follow admin runbooks and policies.

## 20. Blocking vs. Non-Blocking: Tradeoff Between Throughput and Log Loss

Docker Engine supports two delivery modes from container stdout/stderr to the logging driver:

- **Blocking (default):** log lines are delivered synchronously; a slow driver can exert backpressure, blocking the application when writing to stdout/stderr.
- **Non-blocking:** uses a bounded intermediate buffer; if the buffer fills, **new logs can be dropped** rather than blocking the application.

~~~bash
docker run --rm \
  --log-driver=local \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  alpine:3.21 echo hello
~~~

`max-buffer-size` defaults to `1m` in non-blocking mode per Docker Docs. This buffer is **intermediate RAM**, not the driver's disk retention quota and not a replacement for `max-size`/`max-file`.

| Question | Blocking | Non-blocking |
| --- | --- | --- |
| Slow driver? | App may block on log writes | App is largely shielded from log backpressure |
| Buffer full? | No non-blocking intermediate buffer | New log records may be dropped |
| Best suited for? | Prioritizing complete logs with controlled throughput/driver | Prioritizing non-blocking app execution when some log loss is acceptable |
| Guarantees every log? | Does not guarantee the whole downstream pipeline | **No**: explicit risk of dropping logs |

**Do not rely solely on non-blocking mode for mandatory audit logs.** If log loss violates compliance or investigations, use transactional audit/event stores, durable queues, monitored backpressure, and acknowledged delivery.

Source: [Docker Docs — Configure logging drivers: delivery mode](https://docs.docker.com/engine/logging/configure/#configure-the-delivery-mode-of-log-messages-from-container-to-log-driver).

## 21. Application-Written File Logs: Docker Rotation May Have No Control

An application may write directly to:

~~~text
/app/logs/service.log
/var/log/myapp/audit.log
/data/access-2026-11-30.log
~~~

If those files live inside the container writable layer or a named volume, tuning `max-size`/`max-file` on the Docker stdout driver **will not rotate them**.

### Valid Patterns

1. Configure apps to write to stdout/stderr and let the Docker logging driver manage them; clean for ephemeral containers.
2. If the app must write files, use **application-level rotation** or a managed logging collector/sidecar capping file size and retention.
3. Use volumes/bind mounts when logs must survive recreation, with clear owners, backups, and cleanup.
4. For unlosable audit records, write to a durable audit sink rather than container log files alone.

**Not recommended:**

~~~dockerfile
CMD ["sh", "-c", "myapp > /var/log/app.log 2>&1"]
~~~

Depending on the image, this redirects all stdout/stderr into a file inside the writable layer; `docker logs` sees nothing while the file grows unchecked. Never use this pattern without an explicit file rotation and retention strategy.

## 22. Avoid Rotating Docker Log Files Manually at the Filesystem Level

For `json-file`, Docker Docs warn that driver log files must be managed solely by the **Docker daemon**; external tools touching them can cause errors.

Risky actions:

~~~text
# DO NOT RUN as a standard runbook:
rm -f /var/lib/docker/containers/*/*-json.log
truncate -s 0 /var/lib/docker/containers/CONTAINER_ID/*-json.log
logrotate -f /var/lib/docker/containers/*/*-json.log
~~~

Why?

- The daemon may hold open file descriptors and write offsets.
- Deleting an open file may not free disk space immediately and can desynchronize logging.
- Docker Desktop, rootless mode, and custom `data-root` setups do not place files at the example path.
- External rotation can race with Docker's own rotation mechanism.
- Direct deletion destroys evidence and violates retention/audit policies.

**Sustainable approach:** configure logging driver rotation and recreate containers per plan; during an urgent disk incident, identify the consumer and act via an approved runbook while preserving evidence before destructive steps.

## 23. Log Data Security and Cost Controls

A log pipeline must enforce:

- **Data minimization:** never print secrets, auth headers, passwords, full user payloads, or unnecessary sensitive data.
- **Structured logs:** timestamps, levels, event keys, correlation/trace IDs; avoid ambiguous free-text dumps.
- **Access control:** log viewers often see business data; never expose dashboards or mounted log directories publicly.
- **Encryption and transport security:** use TLS/authentication with remote collectors.
- **Retention and deletion policy:** aligned with legal/contractual/forensic requirements; never retain indefinitely by accident.
- **Cost controls:** bytes/sec budgets, replication, index/search retention, and alert thresholds.

If an app logs 1 KB per request at 10,000 requests/sec, log throughput easily dwarfs lab calculations. Relieving disk pressure requires controlling **volume/repetition at the source** and record size—not just raising quotas.

**Never pass secrets via `--log-opt env=...` or container labels** into log metadata; many log drivers embed specified env/label values into every log record.

## 24. Calculate a Disk Budget Before Setting Quotas

For file-based logging drivers using size rotation, a baseline estimate is:

\[
B_{\text{logs}} \approx N_{\text{containers}}\times \text{max-size}\times \text{max-file}
\]

Where:

- `N_containers`: peak number of **concurrently existing containers**, including replicas, jobs, and old containers awaiting cleanup.
- `max-size`: rotation threshold per log file.
- `max-file`: maximum files retained per container by the driver.

### Planning Example

You expect up to **40 containers**, each configured with `max-size=10m` and `max-file=3`:

~~~text
40 containers x 10 MiB/file x 3 files
    = 1,200 MiB (~1.17 GiB) log budget
~~~

This is an **estimate of retained log data**, excluding:

- Filesystem metadata, transient rotation/recompression spikes, and driver overhead.
- Docker daemon logs, application file logs, volumes, images, writable layers.
- BuildKit cache, image pulls, temporary files, host journal.
- Dual logging caches and separate log collectors if used.
- Extra containers spun up during rollouts and orphaned stopped containers.

**Never allocate 100% of disk to the log budget.** Leave headroom for apps, builds/deploys, incident headroom, and traffic spikes.

### Small Planning Table

| Workload | Peak containers | Rotation/local budget | Priority |
| --- | ---: | --- | --- |
| Web/API | 12 | 10m × 3 files | Keep recent debug context; long-term in collector |
| Background workers | 20 | 5m × 3 files | Reduce per-job spam, keep correlation IDs |
| Batch jobs | 8 | 2m × 2 files | Track job status in orchestrator |
| Audit events | By throughput | Bounded local copy **never the sole source** | Ensure durable, auditable persistence |

Values are **sizing examples**, not universal SLAs. Adjust by log bytes/sec, mean time to detect, and investigation needs.

## 25. Distinguish Log Generation Rate from Retained Time Window

If an app writes 1 MiB/sec and you allocate 30 MiB locally:

~~~text
Approximate retention = 30 MiB / 1 MiB/s = 30 seconds
~~~

Meanwhile, an app writing 1 MiB/hour retains roughly 30 hours under the same quota. Raising `max-file` hoping to "keep 7 days" fails whenever log rate spikes during an incident.

### Set Targets Along Two Axes

| Goal | Appropriate mechanism |
| --- | --- |
| Prevent local log files from growing unbounded | `local` or `json-file` rotation |
| Keep investigative logs on host within a disk budget | Size × file count, verified against headroom |
| Retain logs 30/90 days for querying | Durable backend with time-based retention |
| Protect app when logger slows down | Consider non-blocking **accepting log loss**, or a backend with explicit backpressure contracts |
| Reduce total emitted logs | Cut debug noise, sample, use structured logs, fix tight error loops |

**Seeing `docker logs --tail 50` work today does not guarantee you can investigate last week's outage.** Test retrieval across your target retention window.

## 26. Capacity Diagnostics: Read-Only Commands to Run First

### 26.1. Docker Context and Engine

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Driver={{.LoggingDriver}} DockerRootDir={{.DockerRootDir}}'
docker version
~~~

`DockerRootDir` identifies the Docker `data-root`. On Docker Desktop, that root normally resides inside the Linux VM rather than directly on the laptop's host filesystem.

### 26.2. Docker Resources

~~~bash
docker system df
docker system df -v
docker ps -a --size
~~~

These reveal image caches, writable layers, volumes, and build cache within tool scope. **Never assume a container with a small `SIZE` has a small Docker log file**, because `docker ps --size` measures the writable layer rather than total log driver files and mounts.

### 26.3. Specific Container

~~~bash
docker inspect \
  --format 'Name={{.Name}} LogDriver={{.HostConfig.LogConfig.Type}} LogOptions={{json .HostConfig.LogConfig.Config}}' \
  CONTAINER_NAME

docker inspect \
  --format 'LogPath={{.LogPath}}' \
  CONTAINER_NAME

docker logs --since 5m --tail 30 --timestamps CONTAINER_NAME
~~~

### 26.4. Host Filesystem

On the **Linux daemon host** when you have read permissions:

~~~bash
df -h
df -i
~~~

`df -h` shows block usage; `df -i` distinguishes inode exhaustion from byte exhaustion. If `no space left on device` occurs while bytes remain, the filesystem may be out of inodes or hitting quotas.

**Never rely solely on `du -sh /var/lib/docker`:** the path may differ, the containerd image store or volumes use other layouts, the host may have bind mounts, and Docker Desktop uses a VM disk. If running `du` on `data-root`, account for scan I/O, permissions, and avoiding interference with live data.

## 27. Tracking Log Growth Over Time

A single `docker inspect` shows driver/options, **not log rate**. To catch rapid growth:

1. Record timestamps and log bytes ingested by the backend/collector per container/service.
2. Track host filesystem free disk/inodes on the Docker host.
3. Track log drop events/metrics when using non-blocking mode or remote collectors.
4. Monitor rotation counts, CPU/disk overhead, and post-deploy log spikes.
5. Correlate log volume with app errors, restart counts, 5xx rates, queue retries, and traffic.

### Useful Metrics

| Metric | Meaning | Notable signal |
| --- | --- | --- |
| Disk free bytes/percent | Host filesystem headroom | Free space dropping quickly near operational threshold |
| Free inodes | Capacity to create new files | 0 inodes despite free disk blocks |
| Log bytes/sec by service | Log emission rate | Surge after an error or deploy |
| Logging errors/dropped records | Risk of lost events | Remote outage or buffer overflow |
| Container restart count | Crash loops can spam repeated logs | Rising alongside log volume |
| Build cache/image disk usage | Avoid mistaking cache for logs | Sharp rise in CI builds |
| Volume filesystem usage | Heavy data in named volumes | DB/uploads filling volume partition |

No single Docker CLI command provides all these metrics for every driver. Combine host telemetry, collectors, and inventories per environment.

## 28. Runbook When the Filesystem Is Nearly Full

**Priority:** Preserve critical services and data; avoid destroying investigative evidence.

~~~mermaid
flowchart TD
    A["Low free disk alert"] --> B["Confirm right host/partition/context"]
    B --> C{"Primary consumer?"}
    C -->|"Docker stdout logs"| D["Inspect driver, opts, rate, owner"]
    C -->|"App files / volumes"| E["Check app retention, backups, ownership"]
    C -->|"Images / build cache"| F["Inventory unused artifacts, review cleanup"]
    C -->|"Host journal / other"| G["Matching OS/runbook"]
    D --> H["Reduce log rate / stop source per SLO"]
    H --> I["Plan recreate with rotation/collector"]
    E --> J["Clean per data owner"]
    F --> K["Selective prune once approved"]
    G --> L["OS admin triage"]
    I --> M["Verify free disk, logs, app health"]
    J --> M
    K --> M
    L --> M
~~~

### Logical Sequence

1. Confirm `docker context show`, host, mount, and which filesystem is actually full.
2. Collect free disk/inodes, Engine info, container list, and incident start time.
3. Classify the source: stdout logs, app file logs, named volumes, images/cache, host journal.
4. Identify workload/owner; cut log rate at the source (disable debug, fix retry loops) when approved.
5. For emergency space relief, pick **controlled cleanup on low-risk data**, never blind `system prune`.
6. Enforce rotation/quotas for **new containers** and plan recreating existing containers.
7. Re-verify `df`, log delivery, container health, and queryability.
8. Conduct a postmortem and tune alert thresholds to prevent recurrence.

### Why Not "Delete All Logs and Call It Done"?

That destroys incident evidence, fails to fix the log rate, risks open file-descriptor issues, and disrupts loggers. If production hits 100% full, authorized operators must choose filesystem/daemon/runtime actions **within a safe runbook**.

## 29. Cleaning Build Cache and Images Differs from Log Rotation

Docker provides read-only commands:

~~~bash
# Read-only space breakdown by resource group.
docker system df -v

# Read-only cache usage for the selected builder if supported.
docker buildx du
~~~

Cleanup commands that **can delete resources**:

~~~text
docker image prune
docker builder prune
docker buildx prune
docker container prune
docker volume prune
docker system prune
docker system prune --volumes
~~~

These commands **are not stdout log rotation solutions**. They target different scopes: unused images, build cache, stopped containers, unused volumes, etc.

### Prune Risks

- Stopped containers may hold temporary diagnostic data or release context.
- Build cache speeds CI; deleting it slows builds and spikes bandwidth.
- Volumes may hold critical data even with zero attached containers.
- Unattached images may be rollback artifacts.
- Pruning a remote Docker Engine can impact other projects.

**Do not run any `prune` commands in this lab.** When production cleanup is unavoidable, require inventories, owner approval, backups/retention, and verified filters/scopes.

Source: [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/).

## 30. Docker Desktop, Rootless, and Remote Daemon Cases

| Environment | Key point when logs fill the disk |
| --- | --- |
| Native Linux Docker Engine | `data-root` may be `/var/lib/docker` or customized; other filesystems may hold volumes/bind mounts |
| Docker Desktop macOS/Windows | Linux VM/disk image stores Engine data; host disk and VM disk behave differently |
| Rootless Docker | `data-root` and daemon config live in user space; do not assume rootful paths |
| Remote context | `docker logs`, `docker info`, and `docker system df` query the **remote Engine** |
| Windows containers | Log drivers/filesystems/paths and driver support differ from Linux |
| Rootful systemd host | `dockerd` logs and `journald` use separate storage governed by OS policy |

### Asking the Right Question

**Wrong:** "My laptop has 100 GB free, why does Docker report disk full?"

**Right:** "Which host/VM is the Docker daemon controlling, which partition is full, and how much do logs/images/volumes/build cache consume inside that storage area?"

Never resize the Docker Desktop disk image or move `data-root` in production during an incident without backups and compatible migration docs.

## 31. Safe Lab: Conditions, Scale, and Limits

The following lab creates **two one-shot containers**, each printing 5,000 log lines under 1 KiB per line; **emitted** log volume is only a few MiB per container and is rotated by the driver at 1 MiB × 3 files.

The goal is **observation**, not filling the disk.

### Prerequisites

- Local/lab Docker Engine in **Linux container mode**, not production.
- Permission to pull `python:3.12-alpine` (or image already cached).
- At least a few hundred MiB free disk for image pull, metadata, and log rotation.
- Docker Engine supporting `json-file` and `local` drivers/options per documentation.
- Names `log008-json` and `log008-local` do not belong to other containers.
- Not pointing to a remote context or host serving sensitive workloads.

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} LoggingDriver={{.LoggingDriver}}'
docker ps -a --filter name=log008-
docker image ls python
~~~

If the lab names already exist, **do not delete them immediately**; verify ownership or rename the container prefix across all commands.

### Why Avoid Stress Loops or Fork Bombs?

Each container prints a **fixed 5,000 lines** and exits. No `while True`, no touching host files, no `docker.sock` mount, no fake sensitive logs, and no named volumes. That is enough to exceed the `1m` rotation threshold within clear bounds.

## 32. Lab A — `json-file` with Bounded Rotation

In Bash/Zsh:

~~~bash
docker run -d --name log008-json \
  --log-driver=json-file \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  python:3.12-alpine \
  python -u -c 'import sys; sys.stdout.writelines(f"lab=json seq={i:05d} " + "J"*900 + "\n" for i in range(5000))'
~~~

In Windows PowerShell, keep the Docker command on **one line**, preserving the Python snippet inside single quotes:

~~~powershell
docker run -d --name log008-json --log-driver=json-file --log-opt max-size=1m --log-opt max-file=3 python:3.12-alpine python -u -c 'import sys; sys.stdout.writelines(f"lab=json seq={i:05d} " + "J"*900 + "\n" for i in range(5000))'
~~~

Note: PowerShell quote-passing to external executables can differ from Bash depending on shell version. If Python raises `SyntaxError`, fix quoting in your lab shell rather than altering Docker policy or adding `--privileged`.

### Step 1 — Wait for the One-Shot Process to Finish

~~~bash
docker wait log008-json
docker ps -a --filter name=log008-json
~~~

`docker wait` returns the process exit status. With valid demo code, expect `0`. `Exited (0)` is the **expected outcome of a one-shot container**, not an error.

### Step 2 — Inspect Actual Logging Configuration

~~~bash
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  log008-json
~~~

Expected output:

~~~text
Driver=json-file Options={"max-file":"3","max-size":"1m"}
~~~

Key order may differ. If the runtime rejects options, do not treat `docker run` as PASS.

### Step 3 — Read the Latest Few Lines

~~~bash
docker logs --tail 5 --timestamps log008-json
~~~

Each record contains `lab=json seq=...` plus `J` padding. **Do not run `docker logs` without `--tail`**: lines are long and the lab intentionally prints thousands of lines.

### Step 4 — Read Log Path Without Editing the File

~~~bash
docker inspect --format 'LogPath={{.LogPath}}' log008-json
~~~

On standard rootful Linux this may point into the daemon-managed area. **Never run `rm`, `truncate`, or edit log files under `data-root`.** Docker manages the container's rotation.

## 33. Lab B — `local` Driver with Equivalent Quotas

In Bash/Zsh:

~~~bash
docker run -d --name log008-local \
  --log-driver=local \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  python:3.12-alpine \
  python -u -c 'import sys; sys.stdout.writelines(f"lab=local seq={i:05d} " + "L"*900 + "\n" for i in range(5000))'
~~~

Single-line PowerShell:

~~~powershell
docker run -d --name log008-local --log-driver=local --log-opt max-size=1m --log-opt max-file=3 python:3.12-alpine python -u -c 'import sys; sys.stdout.writelines(f"lab=local seq={i:05d} " + "L"*900 + "\n" for i in range(5000))'
~~~

Then:

~~~bash
docker wait log008-local
docker inspect \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' \
  log008-local
docker logs --tail 5 --timestamps log008-local
~~~

**Expected observation:** `Driver=local`, options `1m`/`3`, and `docker logs` still reads retained lines.

**Do not try reading the `local` driver path with `cat`/`jq`.** Its format is not JSON lines, and the Docker daemon owns it.

### Why Did the Container Exit 0 Even Though Logs Exceeded the Quota?

Driver rotation **discards older history** rather than blocking the app from printing new logs. Thus the app completes all 5,000 `writelines` while storage retains only the most recent portion.

## 34. Lab C — Comparing Retention and Observing Rotated-Out Logs

### Comparative Check

~~~bash
docker logs --tail 3 log008-json
docker logs --tail 3 log008-local
~~~

You can read the final lines. Look closer:

- The earliest entry `seq=00000` **may no longer exist** after emitting over 4 MiB of logs under a smaller retention cap.
- Between `json-file` and `local`, file formats and compression differ, so **the exact number of retained lines need not match**.
- Long records, metadata, and rotation boundaries affect thresholds.
- `docker logs --tail 3` verifies log readability, **not exact byte counts on the filesystem**.

### Learner Self-Recorded Results Table

| Metric | `log008-json` | `log008-local` |
| --- | --- | --- |
| Actual driver | Per `inspect` | Per `inspect` |
| `max-size` | Per `inspect` | Per `inspect` |
| `max-file` | Per `inspect` | Per `inspect` |
| `docker wait` exit code | Per runtime | Per runtime |
| `docker logs --tail 3` works? | Yes/no + error | Yes/no + error |
| Oldest visible log (if checked) | Bounded inspection | Bounded inspection |
| Takeaway | Quota/format/behavior | Quota/format/behavior |

Exact retained line counts are omitted intentionally: they depend on implementation, timestamps/record sizes, compression, and Docker version.

### Avoid Creating Extra Data with Uncontrolled Re-Runs

Re-running `docker run --name ...` with an existing name fails with a conflict. **Do not delete containers just to re-run** unless they are lab containers you created. Use a new name or clean up intentionally.

## 35. Lab D — Compose Managing Per-Service Rotation

Create a **dedicated** lab directory you own:

~~~text
log008-compose-lab/
└── compose.yaml
~~~

Contents of `compose.yaml`:

~~~yaml
name: log008demo

services:
  producer:
    image: python:3.12-alpine
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import sys
        for i in range(5000):
            print(f"lab=compose seq={i:05d} " + "C" * 900)
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "3"
~~~

**Design choices:**

- One-shot `producer` exits on completion without auto-restarting.
- Emitted logs stay within a few MiB due to fixed iteration count.
- `local` retains logs by driver quota, not time.
- Zero ports, volumes, host mounts, secrets, or external dependencies.
- Options are **strings** to avoid type mismatches.

### Validate and Run

~~~bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail 5 producer
~~~

Right after start, the container may still be running. Wait for the one-shot to finish by checking `docker compose ps -a` instead of running an infinite loop. Retrieve the container ID, including exited containers:

~~~bash
docker compose ps -a -q producer
~~~

In Bash:

~~~bash
cid=$(docker compose ps -a -q producer)
docker inspect --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' "$cid"
~~~

In PowerShell:

~~~powershell
$cid = docker compose ps -a -q producer
docker inspect --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}' $cid
~~~

Expected: driver `local` with `max-size=1m` and `max-file=3` on the actual container. Even if `docker compose config` passes, `up` can still fail if the Engine rejects the driver/options—always check runtime errors.

## 36. Lab E — Demonstrating Config Changes and Recreation

Inside the **Compose lab directory**, update the `logging` block:

~~~yaml
# Logging snippet to update in compose.yaml, NOT the entire file.
logging:
  driver: json-file
  options:
    max-size: "1m"
    max-file: "2"
~~~

**Important:** Keep the exact indentation of `logging` under `services.producer`. This is a snippet only.

### Step 1 — Inspect the Updated Model

~~~bash
docker compose config
~~~

### Step 2 — Inspect the Old Container Before Recreating

~~~bash
docker compose ps -a -q producer
~~~

Record the ID and inspect `HostConfig.LogConfig`. Before recreation, the container still holds the old `local` config even though Compose YAML changed.

### Step 3 — Intentionally Recreate in the Lab

~~~bash
docker compose up -d --force-recreate
docker compose ps -a
docker compose logs --tail 5 producer
~~~

Get the new ID and inspect:

~~~bash
docker compose ps -a -q producer
~~~

Expect the new container to show `json-file` with `1m`/`2` quotas. **No daemon default edit was needed** in the lab to prove log configuration is locked in when a container is created.

**Do not extrapolate blindly:** recreating production containers can drop requests, kill running jobs, or lose writable-layer data. The lab `producer` is stateless; production requires a rollout plan.

## 37. Lab F — Distinguishing Internal File Logs from stdout

Run a one-shot container with no host mounts:

~~~bash
docker run --rm alpine:3.21 sh -c \
  'echo "file-only" > /tmp/file.log; echo "stdout-visible"; wc -c /tmp/file.log'
~~~

`docker logs` on such a container **sees only output sent to stdout/stderr**, such as `stdout-visible` and the `wc -c` output. The `file-only` line written to `/tmp/file.log` does not appear in the Docker logging driver.

To inspect logs after exit, omit `--rm`, pass a lab name, and remove that container afterward:

~~~bash
docker run --name log008-file alpine:3.21 sh -c \
  'echo "file-only" > /tmp/file.log; echo "stdout-visible"; wc -c /tmp/file.log'

docker logs --tail 5 log008-file
docker rm log008-file
~~~

Never test on a container holding production data; this example only writes a temporary file inside a lab container's writable layer.

## 38. Lab G — Cleaning Up Only Lab-Created Resources

**Clean up only after confirming these containers/projects belong to this lab.** Check:

~~~bash
docker ps -a --filter name=log008-
docker ps -a --filter label=com.docker.compose.project=log008demo
~~~

Once `log008-json` and `log008-local` are confirmed as the two containers you created, remove them:

~~~bash
docker rm log008-json log008-local
~~~

Since both containers already exited, `docker rm` suffices; if still running, **do not pass `-f` casually**—wait for the one-shot process to finish and verify.

Inside `log008-compose-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

If you created `log008-file` earlier, you removed it in Section 37. Double-check for any remaining lab containers:

~~~bash
docker ps -a --filter name=log008-
docker ps -a --filter label=com.docker.compose.project=log008demo
~~~

### What NOT to Delete Automatically

- Images `python:3.12-alpine` and `alpine:3.21`, which other projects may share.
- Named volumes/data belonging to other projects.
- Docker daemon config or log files belonging to non-lab containers.
- Other users' build cache.

**Never run `docker system prune -a --volumes` during the lab.** Removing only the lab containers lets the daemon manage and delete log data tied to those **removed containers** cleanly, without touching files inside `data-root`.

## 39. Case Study: Access Logs Fill Host After a Retry Storm

An API runs under Docker Compose. When an upstream slows down, clients retry aggressively and the API prints a long line per request. The host runs 30 replicas with the default unrotated `json-file` driver.

### Symptoms

~~~text
03:00  API error rate spikes
03:05  Log volume surges
03:30  Free disk drops fast
04:00  New image pull fails: no space left on device
04:05  Several containers fail creating temp files
~~~

### Common Mistakes

- Expanding the disk without curbing retry storms or log spam.
- Editing `daemon.json`, restarting the daemon, and assuming old containers now have quotas.
- Running `rm -f` directly on daemon-managed `*-json.log` files.
- Running `docker system prune -a --volumes` without inventorying DB/rollback artifacts.
- Enabling `mode=non-blocking` without monitoring log-loss risk.

### Controlled Response

1. Confirm the exact host/partition and separate stdout logs from writable layers/volumes.
2. Identify containers with spiking log rates, error/restart statuses, and upstream incident timing.
3. Reduce duplicate debug logs and cap client retries/backoff where permitted.
4. Apply `local` or rotated `json-file` policy **for newly created containers**.
5. Recreate services per rollout plan; verify `HostConfig.LogConfig` on new containers.
6. Alert on disk headroom and log bytes/sec; ship important logs to a retention-backed backend.
7. Post-incident capacity check: calculate `N × quota` and emission rates rather than just enlarging the disk.

**Success criteria:** the host no longer suffers unbounded driver log growth, the app meets SLOs, the retry storm is mitigated, and investigative logs are retained per policy.

## 40. Case Study: Remote Log Collector Goes Down

A team switches from `json-file` to a remote logging driver to save local disk. Later, the collector loses connectivity.

Depending on driver/mode/runtime:

- The app may **block writing to stdout/stderr** if the driver cannot keep up.
- With `mode=non-blocking`, the app keeps running yet **new logs are dropped** once the buffer fills.
- Docker's dual logging cache **does not guarantee logs survive** when remote writes fail.
- The collector may face a backlog/cost spike or drop records upon recovery.

### Two Different Definitions of "Success"

| What to measure | Desired outcome |
| --- | --- |
| Application availability | Requests/jobs do not stall beyond acceptable limits |
| Logging completeness | Audit/debug events are delivered and verified per committed guarantees |

If you pick non-blocking mode to protect API latency, explicitly accept the **log-loss** tradeoff. For transactions with mandatory audit trails, use durable event/audit stores rather than relying solely on a best-effort log driver.

### What to Check During the Incident

1. Error logs from Docker daemon/driver and the collector.
2. Network/TLS/auth/quotas at the remote destination.
3. Sent/received/dropped record counts if metrics exist.
4. Whether `docker logs` readback comes only from cache and holds only recent lines.
5. Whether backpressure correlates with application latency spikes.
6. Whether retry/buffer/backfill policies truly meet data requirements.

Never disable authentication or ship unencrypted logs over the Internet to "quickly restore" a collector.

## 41. Case Study: App Log Files Grow Despite Docker Log Driver Rotation

An image runs:

~~~text
app -> stdout: a few startup lines
app -> /data/app.log: thousands of lines per minute
~~~

The container uses `local` with `max-size=10m`, `max-file=3`. `docker logs` stays tiny, yet the `/data` volume keeps swelling.

### Why?

The Docker logging driver receives only stdout/stderr **routed by the container runtime**. `/data/app.log` lives inside the volume; Docker's `max-size` never rotates that file.

### Resolution

- Where suitable, configure the app to log to stdout/stderr and let Docker/collectors manage it.
- If the app must write files, enforce rotation/retention at the **right owner**: app, agent, or volume manager with a clear retention policy.
- If a log shipper tails the file, handle file rotation, inode handles, checkpoints, and post-rotation reads properly.
- Measure usage on the actual volume/partition; never rely solely on `docker system df` or `docker logs`.
- Protect audit logs; avoid deleting files without backups or authorization.

**Lesson:** A valid `local` config cannot fix every container disk issue; distinguish **container stream logs** from **application data**.

## 42. Case Study: Daemon Default Changed Yet Old Containers Keep Failing

Before an incident:

~~~text
web-1: LogConfig json-file, no max-size
web-2: LogConfig json-file, no max-size
~~~

The ops team updates the daemon default to `local` and restarts the daemon. `docker info` shows `LoggingDriver=local`, yet `web-1` and `web-2` still use `json-file`.

### Root Cause

**Logging configuration is fixed at container creation time.** The new default applies only to newly created (or recreated) containers.

### Resolution

1. Capture a baseline of `docker inspect .HostConfig.LogConfig` across containers.
2. Check whether Compose/CI sets a `logging.driver` overriding the daemon default.
3. Plan controlled service recreation: readiness, draining, persistent state, restart/rollback.
4. Post-rollout, verify the new container IDs and `LogConfig`.
5. Monitor disk growth and actual log retrieval; never trust `docker info` alone.

**Never use `docker restart web-1` or restart the daemon instead of recreating.** That stops and restarts the **exact same container** with its original `LogConfig`.

## 43. Workflow for Changing Logging Policy in Production

Changing logging policy impacts **observability data**, **application speed**, **collector pipelines**, and **recoverability**. Review it like a deployment change:

| Phase | Actions | Evidence |
| --- | --- | --- |
| **Discovery** | List current drivers/options per container; identify top talkers | `docker inspect`, log rates, free disk |
| **Design** | Choose local quotas, remote retention, blocking/non-blocking, backups/audit | Capacity math, policy review |
| **Compatibility** | Verify collectors, Kubernetes/Compose integration, Docker Engine version | Lab runbook/test results |
| **Preflight** | Check host `data-root`, free disk/inodes, sensitive logs, rollback | Change approval/backups |
| **Deployment** | Update daemon default or Compose service logging; plan recreation | Versioned config, new container IDs |
| **Verification** | Inspect `LogConfig`, read logs via driver/collector, check app health | Evidence by digest/release |
| **Monitoring** | Alert on disk, log drops, collector lag, service errors | Dashboards and log retention reports |
| **Follow-up** | Confirm old containers migrated; prevent config drift | Post-rollout state inventory |

### Why Stage the Rollout?

A host with hundreds of containers cannot recreate everything uncontrollably at once. Roll out by service or host group, monitor log loss, disk pressure, and availability, then expand. For stateful workloads, safeguard volume/writable-layer data and take backups before destructive recreation.

### Compatibility Warning

Some monitoring agents expect `json-file` or a specific log path. Switching to `local` can break collectors reading raw old files directly. The durable path is integrating via Docker-supported APIs/drivers or a tested logging pipeline, never parsing Docker's internal log files manually.

## 44. Troubleshooting Table

| Symptom | Hypothesis to check | Action/evidence |
| --- | --- | --- |
| Docker host reports `no space left on device` | Block space or inodes exhausted | `df -h`, `df -i`, right daemon/`data-root` |
| `docker system df` is low yet disk stays full | Logs, host journal, bind mounts, other filesystems undercounted | Measure right filesystem, driver path, host monitoring |
| `json-file` container grows logs endlessly | Missing `max-size`; unlimited default | Inspect `HostConfig.LogConfig`, recreate with rotation |
| `max-file=3` set yet logs keep growing | No positive `max-size`, so rotation never triggers | Verify both options |
| `daemon.json` changed yet old containers do not rotate | Default config does not apply retroactively | Inspect ID/`LogConfig`; plan recreation |
| `docker info` shows `local` yet container uses `json-file` | Per-container/Compose override or pre-existing container | Inspect container, Compose config |
| `docker logs` dumps huge output | Prints all retained logs by default | Use `--tail`, `--since`, `--until` |
| `docker logs` empty with `none` | Driver discards logs | Choose another driver at container creation; old logs unrecoverable |
| `docker logs` errors with remote driver | Driver lacks read support or dual cache disabled | Read collector, inspect cache settings |
| Dual logging cache empty during remote outage | Cache does not guarantee writes when remote write fails | Check daemon/driver errors and delivery policy |
| `mode=non-blocking` drops lines | Buffer filled, logs dropped | Measure drops/throughput, scale capacity or change semantics |
| `mode=blocking` slows down app | Driver/network/log backend creates backpressure | Check latency, driver errors, collector; adjust design safely |
| App logs sit in `/data/app.log` | Not flowing through stdout/stderr | Inspect app config, volume/file rotation |
| `local` logs are not JSON | Driver uses custom format | Use `docker logs`; never parse files directly |
| Logs stay large after lowering `max-size` in Compose | Container not recreated or wrong override | `docker compose config`, IDs, inspect new `LogConfig` |
| `journald` consumes heavy disk | Journal retention misconfigured | `journalctl --disk-usage`, OS policy |
| Disk already full during rotation | Zero headroom left, overhead and write errors | Incident runbook/controlled cleanup, expand storage with approval |
| Deleted Docker log file yet free disk did not rise | File still held open by daemon; inode/storage semantics | Stop deleting; OS admin handles per runbook |
| Image build fails with `no space left on device` | Build cache/images/logs/volumes share filesystem | `docker system df -v` and host disk metrics |
| Log files contain secrets | App logs sensitive payloads/env/labels | Incident response, token rotation, redaction, and access review |
| Cleanup deleted database volume | Uncontrolled `prune`/`down -v` | Halt cleanup, restore from backups; avoid broad prunes |
| Linux Docker host has space yet Desktop reports full | VM disk image/quota differs from host free space | Docker Desktop backend/disk settings; never delete VM file manually |
| Container suddenly logs MB/sec | Crash loop/retry storm/raised verbosity | App errors, restart counts, traffic, rate control |

### Short Decision Workflow

1. Confirm the **exact filesystem, daemon, container, and owner**.
2. Separate logs from application files and images/cache/volumes.
3. Inspect `LogConfig`, driver defaults, and container recreation history.
4. Assess log retention needs, acceptable loss, and collector retention.
5. Cut log rate at the source, apply quotas/retention in the right place, coordinate changes.
6. Verify via runtime inspect, log readback, and post-rollout disk metrics.

## 45. Self-Check Questions

**Q1.** Why can default `json-file` fill up the host disk?

*Hint:* `max-size` defaults to unlimited; no rotation occurs unless configured.

**Q2.** Does setting `max-file=3` without `max-size` cap `json-file` log size?

*Hint:* No; `max-file` takes effect only when a positive `max-size` is set.

**Q3.** Does the `local` driver rotate by default?

*Hint:* Yes; Docker Docs describe `20m` × `5` with compression on rotated files.

**Q4.** Can `docker logs` read the `local` driver?

*Hint:* Yes on supported Engines; no need to read internal files directly.

**Q5.** Does changing `log-driver` in `daemon.json` and restarting the daemon change existing containers' drivers?

*Hint:* No. Existing containers must be recreated to adopt the new configuration.

**Q6.** What JSON type must `max-file` values use in `daemon.json`?

*Hint:* String, such as `"3"`.

**Q7.** Why should `docker system df` never be the sole evidence for log issues?

*Hint:* It does not fully reflect all stdout driver logs, bind mounts, host journals, and OS filesystems.

**Q8.** An app writes only to `/data/error.log`; will Docker driver `max-size` rotate that file?

*Hint:* No. Application file logs have their own lifecycle and owner.

**Q9.** Should you run `rm -f` directly on daemon-managed `*-json.log` files?

*Hint:* No. Risks logger errors, evidence loss, and open file descriptor issues.

**Q10.** Do `max-size=10m` and `max-file=3` guarantee logs are kept for 7 days?

*Hint:* No. Size/file-count rotation caps space; time retention depends on log emission rate.

**Q11.** When using a remote driver, why does `docker logs` sometimes still work?

*Hint:* Docker can use dual logging local cache if the driver does not support direct reads.

**Q12.** Does dual logging cache guarantee zero log loss if the collector fails?

*Hint:* No. Account for remote write failures and buffer limits.

**Q13.** What does `mode=non-blocking` solve and what does it trade off?

*Hint:* Prevents app blocking caused by slow loggers, at the cost of dropping logs when the buffer fills.

**Q14.** Do `docker info .LoggingDriver` and `docker inspect .HostConfig.LogConfig.Type` mean the same thing?

*Hint:* No. One is the daemon default; the other is a specific container's configuration.

**Q15.** When running Docker Desktop on macOS, do Docker log files sit directly in macOS `/var/lib/docker`?

*Hint:* No. The Linux container runtime resides inside Desktop's VM/backend.

**Q16.** `df -h` shows free blocks yet the daemon reports out of space. What should you check?

*Hint:* Inodes (`df -i`), quotas, other partitions/`data-root`, and runtime storage limits.

**Q17.** The lab produces 5,000 log records yet only part of them can be read back. Is that necessarily an app bug?

*Hint:* No. Rotation intentionally drops older logs once local retention limits are reached.

**Q18.** Why never run `docker system prune --volumes` reflexively on a disk alert?

*Hint:* It can wipe unrelated data/rollback artifacts without fixing the underlying log rate.

## 46. Safe Logging Deployment and Operations Checklist

- [ ] Confirm Docker context/daemon, Engine version, and `DockerRootDir`.
- [ ] Know whether the app writes to stdout/stderr or internal files/volumes/bind mounts.
- [ ] Verify every container's logging driver and options via `docker inspect`.
- [ ] If using `json-file`, set a positive `max-size` and appropriate `max-file`.
- [ ] If using `local`, understand default rotation/compression and set workload-appropriate quotas.
- [ ] Never run unlimited default `json-file` on log-heavy hosts without a capacity plan.
- [ ] Ensure all `log-opts` in `daemon.json` are JSON strings.
- [ ] Set Compose `logging.driver`/`options` explicitly when overriding daemon defaults.
- [ ] Remember daemon default changes apply only to newly created containers.
- [ ] Maintain safe recreation/rollout procedures and verify new IDs/`LogConfig`.
- [ ] Never manually modify Docker daemon-managed log files.
- [ ] Never run unbounded `docker logs` on containers with massive logs.
- [ ] Measure and cap app log rates; never log secrets/tokens/sensitive payloads.
- [ ] Enforce structured logs, timestamps, severities, and correlation IDs.
- [ ] Budget `N containers × max-size × max-file`, plus headroom and other storage.
- [ ] Monitor free disk/inodes, log bytes/sec, dropped logs, collector errors, and restart loops.
- [ ] Enforce time-based log retention in supporting backends rather than assuming rotation equals days.
- [ ] Secure remote loggers with TLS/auth, retry/outage policies, and bounded local cache.
- [ ] Choose blocking vs. non-blocking based on latency vs. log-loss tolerance.
- [ ] For mandatory audit events, provide durable storage/ack semantics beyond best-effort stdout.
- [ ] Maintain separate owner/cleanup policies for build cache, images, volumes, and app file logs.
- [ ] Never run `prune`/`down -v`/`system prune --volumes` without inventory, backups, and approval.
- [ ] Evaluate Docker Desktop/rootless/remote/Windows backends for filesystem and tool compatibility.
- [ ] Test rotation in local/staging with bounded log volumes before rollout.
- [ ] Verify log retrieval from `docker logs`/collectors after changing drivers.
- [ ] Alert on low free disk early, well before hitting 100% or inode exhaustion.
- [ ] Maintain an incident runbook that preserves evidence and isolates the true disk consumer.
- [ ] Post-incident, document root cause, policy updates, and recurrence verification.

## 47. Summary

**Log rotation is an essential operational control for Docker Engine.** When containers write heavily to stdout/stderr, default `json-file` without size limits creates a serious disk-exhaustion risk. Two common remedies are configuring `json-file` with `max-size`/`max-file` or switching to `local`, which enables rotation and compression by default.

However, picking a driver is only part of the job: **always confirm the right Docker daemon, actual containers, log emission rates, storage backends, and retention requirements**. Changing defaults in `daemon.json` applies only to newly created containers. In Compose, `logging` belongs on each service and changes roll out through controlled container recreation.

**Never equate** Docker stdout logs with volume log files, images/build cache, or the host journal. When a disk alert fires, pinpoint the source using `docker info`, `docker inspect`, `docker system df`, `df`, and telemetry, then act on the right layer. Never delete open Docker log files directly or prune volumes recklessly.

A workflow worth remembering: **observe log sources → set retention/quotas → roll out to new containers → inspect `LogConfig` → test log retrieval → measure disk headroom → monitor log loss and incident signals**. For production requiring long-term retention or audit guarantees, add a durable centralized log backend with access control, queryability, retention policies, and log-loss risk assessment.

## Official References

- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): default drivers, `daemon.json`, container overrides, and blocking/non-blocking modes.
- [Docker Docs — JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): `max-size`, `max-file`, `compress`, and warnings against external file edits.
- [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): default `20m`/`5` rotation and compression.
- [Docker Docs — Use docker logs with remote logging drivers](https://docs.docker.com/engine/logging/dual-logging/): dual logging cache, quotas, `cache-disabled`, and remote-failure limitations.
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/): stdout/stderr and differences when apps write files.
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): `--tail`, `--since`, `--follow`, `--timestamps`.
- [Docker Docs — Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): `daemon.json` locations, rootless/Windows, and flag conflicts.
- [Docker Docs — Compose container specification: logging](https://docs.docker.com/reference/compose-file/container-spec/#logging): `logging.driver` and `logging.options`.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `HostConfig.LogConfig`, `LogPath`, and container metadata.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): analyzing image, container, volume, and build cache space.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): cleanup scopes and data-loss risks.
- [Docker Docs — Linux post-installation logging configuration](https://docs.docker.com/engine/install/linux-postinstall/): options to reduce disk exhaustion from logs.
- [Docker Docs — Docker Desktop Engine settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): configuring Engine in Docker Desktop.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon paths, data, and limits of rootless Engine.
- [systemd documentation — journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html): `SystemMaxUse`, `RuntimeMaxUse`, and journal storage policies.
