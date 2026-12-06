# Logging Drivers, Storage Locations, and Log Rotation Policies

When an application running in Docker fails, the first command is usually `docker logs`. Yet **where logs are actually stored, for how long, in what format, and when they are deleted** depends on the **logging driver** used by Docker Engine. Without a storage policy, a chatty application can fill the host's disk; conversely, overly aggressive rotation deletes evidence needed to investigate incidents.

This lesson belongs to the **Inspection and Logs** chapter of the Docker module on application deployment and operations. Its goal is to explain the path of logs from a container process to Docker Engine, distinguish local storage from remote forwarding, configure bounded rotation and retention, verify behavior via CLI/Compose, and choose an approach suited to operations, performance, supply-chain security, and incident response.

## 1. From Application to Logging Driver: The Core Model

In the common model, an application process writes messages to two standard streams:

- **stdout (standard output):** typically carries operational info, events, or output.
- **stderr (standard error):** typically carries warnings or errors. Assigning levels such as `INFO`, `WARN`, and `ERROR` is up to the application; Docker does not automatically infer log severity solely from the stream.

Docker Engine/the container runtime captures these streams and uses a **logging driver** to process them. The driver either writes to local storage or forwards records to another destination, depending on configuration.

~~~mermaid
flowchart LR
    A["Application in container"] -->|"stdout / stderr"| R["Docker Engine / logging pipeline"]
    R --> D{"Logging driver"}
    D -->|"json-file"| J["JSON log files<br/>on Engine host"]
    D -->|"local"| L["Local storage<br/>optimized format, with rotation"]
    D -->|"journald"| JR["systemd journal<br/>on Linux host"]
    D -->|"syslog / fluentd / gelf / cloud"| REM["Log collector<br/>or remote service"]
    J --> Q["docker logs (when driver supports)"]
    L --> Q
    JR --> Q
    REM -.->|"Depends on read support / local cache"| Q
~~~

This diagram illustrates the **logical processing path**. Implementation details can vary across Docker Engine on Linux, Docker Desktop running inside a VM, logging driver plugins, and centralized observability services.

**Key point:** `docker logs` is an interface for reading container logs from Docker's logging subsystem; it is **not** proof that the entire log history always resides in a human-readable local text file.

### 1.1. Application Logs vs. Docker Engine Logs

Three log categories are frequently confused:

| Category | Example | Where to View? |
|---|---|---|
| **Application/container logs** | HTTP requests, tracebacks, Redis connection errors from the process inside the container | `docker logs`, `docker compose logs`, or the corresponding log collector |
| **Docker Engine/daemon logs** | Docker daemon startup, driver/runtime errors, Engine administrative events | Docker service logs on Linux, Docker Desktop diagnostics, or the host's logging mechanism |
| **Image build logs** | `RUN` output, compiler errors, BuildKit output while building an image | `docker build`, `docker buildx build`, or CI pipeline output; **not part of running container logs by default** |

For example, `docker build --progress=plain .` reveals build step output clearly, but it does not replace `docker logs` once the image is deployed.

### 1.2. Docker Does Not Automatically Read Every Log File Inside a Container

If an application writes only to `/var/log/app.log` or `/app/logs/error.log` inside the container filesystem, `docker logs` **may be empty**. Why? By default, the logging pipeline captures **stdout/stderr of the container process**, rather than scanning arbitrary file paths.

The preferred deployment practice is configuring the application to log to stdout/stderr. Some prebuilt images redirect log files via symlinks to `/dev/stdout` and `/dev/stderr`, though you should never assume every image does this.

When an application must write to files, a separate strategy is required: a log-reading agent/sidecar, a bind mount or volume with proper permissions, and log shipping plus rotation where the file is created. **Docker logging driver rotation does not rotate `/var/log/app.log` files written directly by the application.**

## 2. What Does a Logging Driver Determine?

A logging driver is the mechanism Docker uses to process each container's records. A configuration typically determines:

1. **Destination:** Docker-managed local storage, Linux journal, syslog server, Fluentd, cloud services, etc.
2. **Format and metadata:** how message content, timestamps, stdout/stderr, labels, or container info are stored.
3. **Readability:** whether `docker logs` can retrieve logs from the driver or a cache.
4. **Size limits and lifecycle:** whether the driver supports `max-size`, `max-file`, compression, retention, or delegates retention to the destination system.
5. **Behavior when the destination is slow or unreachable:** whether buffering is used, and whether the application can experience backpressure or log drops.

Common drivers:

| Driver | Primary Destination / Storage | Rotation / Retention | Practical Notes |
|---|---|---|---|
| `json-file` | Per-container JSON files on the **Docker Engine host** | Configured via `max-size`, `max-file`; default has no size limit so logs can grow unchecked | Widely compatible and often the default Docker Engine driver |
| `local` | Docker-managed local log storage in an optimized format | Built-in rotation and compression by default; customizable limits | Good fit for bounded local logs readable with `docker logs` |
| `journald` | systemd journal on a Linux host supporting journald | Follows the host's journald policy | Fits Linux infrastructure already operated with journald |
| `syslog` | Syslog daemon/collector, local host or remote | Depends on receiver; does not use `json-file` `max-size`/`max-file` | Integrates with existing syslog/SIEM infrastructure |
| `fluentd` | Fluentd collector | Managed by downstream collector/storage | Ships logs to a structured processing pipeline |
| `gelf` | GELF endpoint, often connected to a log aggregator | Managed by receiving backend | Used when observability architecture standardizes on GELF |
| Cloud drivers, e.g., `awslogs` | Corresponding cloud logging service | Managed by service config and destination retention | Convenient in cloud ecosystems; requires proper credentials and config |
| `none` | No logs stored via Docker logging driver | No container logs available through driver | Choose only when another logging mechanism exists and losing `docker logs` is acceptable |

Driver availability and features can depend on Docker version, host OS, and installed plugins. Do not select a driver by name alone; verify **destination storage, queryability, access control, rotation mechanism, and cost**.

### 2.1. How Do `json-file` and `local` Differ?

**`json-file`** writes JSON records, typically including log content, stream, and timestamp. It is broadly compatible with legacy tooling, but leaving log files **unbounded** can fill disks over time. If used, configure explicit rotation where appropriate.

**`local`** stores logs in a Docker-managed binary/internal format optimized for storage; it has **default rotation** and supports compression. Do not open `local` data files expecting plain-text JSON lines. Use `docker logs` to read them.

Comparison in a typical operational environment:

| Criterion | `json-file` | `local` |
|---|---|---|
| Best suited when | Compatibility with JSON log readers or existing integrations is required | You want local logging with built-in rotation and minimal file handling |
| Works with `docker logs`? | Yes | Yes |
| Default rotation | No size limit unless configured | Default rotation and compression enabled |
| Storage format | JSON on the Docker Engine host filesystem | Docker-managed local log format |
| Main options | `max-size`, `max-file`; optional flags like `compress` | `max-size`, `max-file`, `compress` |
| Operational risk | Disk growth if policy is omitted | Still requires sizing total disk across many containers |

**Do not treat `json-file` and `local` as business-level log management tools.** Both handle storage and retrieval at the Docker layer, whereas record structure, log levels, request IDs, and sensitive-data scrubbing must be designed in the application.

## 3. Where Logs Live: Linux Hosts, Docker Desktop, and Remote Systems

### 3.1. On Docker Engine Running Directly on Linux

With `json-file`, Docker typically manages log files inside the daemon's data directory, for example along a path such as:

~~~text
/var/lib/docker/containers/<container-id>/<container-id>-json.log
~~~

**This path is illustrative, not a stable interface contract.** The actual path can vary due to rootless Docker, `data-root`, snapshotters, Engine versions, or security settings. Some configurations store data via different mechanisms.

You can check the log path Docker reports for a container:

~~~bash
docker inspect --format '{{.LogPath}}' my-container
~~~

`LogPath` may be empty or not directly readable from your current terminal when using a driver other than `json-file`, when Docker runs inside a VM, or when storage layouts differ. To read logs, **prefer `docker logs` or the configured log receiver**.

Never manually edit, delete, truncate, or rotate log files inside a running Docker daemon's internal storage. Docker tracks these files and offsets; external interference can corrupt data or cause errors. Configure rotation through the logging driver and use proper operational procedures.

### 3.2. On Windows/macOS with Docker Desktop

Linux containers run inside a Docker Engine managed by Docker Desktop (WSL 2 or a VM depending on OS/backend). Consequently:

- **Local logs live inside the Engine/VM's Linux storage**, not necessarily in an application folder visible in Windows Explorer or macOS Finder.
- `docker inspect ... .LogPath` may output a path **inside the VM** that the host OS cannot open directly.
- Storage limits on the VM or Docker Desktop can cause logging to fill up the virtual disk even when other host drives have free space.
- For long-term retention or multi-host aggregation, ship logs to a centralized platform per organizational policy.

Do not reach into Docker Desktop/WSL internal directories to "clean up logs." Resetting Docker Desktop data can wipe all images, containers, and volumes—far beyond removing logs.

### 3.3. When Using `journald` or Remote Logging

With `journald`, data resides in the **systemd journal** of the Linux host running Docker Engine. You can use `journalctl` on that Linux host if authorized and supported, whereas Docker Desktop or non-systemd hosts do not expose the same access path as a standard Linux server.

With `syslog`/`fluentd`/`gelf`/cloud drivers, logs are sent to an external collector or backend. There, **retention duration, transport security, searchability, and deletion policies** belong to the destination system. Never assume that configuring a remote driver guarantees logs arrive safely; verify connectivity, write permissions, buffering, error messages, and behavior when the destination is unavailable.

## 4. Log Rotation and Retention Are Related, Not Identical

**Rotation**: when the current log file or chunk reaches a threshold, the system switches to a new log chunk and retains, deletes, or compresses older chunks per policy.

**Retention**: defines how long or how much log data is kept to support investigations, auditing, security, and cost control. Size-based rotation **does not equal** "keep 30 days": a high-volume app can overwrite logs within hours, while a quiet app might retain logs much longer.

Example configuration:

~~~text
max-size = 10m
max-file = 3
~~~

If the driver supports these options, each container keeps up to roughly **3 log files/chunks**, each capped at the configured threshold (excluding overhead/metadata and implementation variances). Total size stays near **30 MiB per container**, though this is **not a hard global disk quota** for the entire Docker host.

With 100 containers sharing this policy, estimated log footprint can reach approximately:

~~~text
100 containers × 3 files × 10 MiB ≈ 3,000 MiB ≈ 2.93 GiB
~~~

Beyond logs, disk space is also needed for images, writable layers, volumes, build cache, Docker metadata, and the OS. Compression reduces actual usage, but disk budgets should not rely on optimistic compression assumptions.

### 4.1. Common Rotation Parameters

| Parameter | Purpose | Example |
|---|---|---|
| `max-size` | Size threshold for a log file before rotating | `10m`, `20m` |
| `max-file` | Number of log files/chunks retained by supporting drivers | `3`, `5` |
| `compress` | Whether rotated log files are compressed, if supported | `true`, `false` |
| External policy | Retention days, data classes, query permissions, cold storage | 7/30/90 days per organizational compliance |

With `json-file`, `max-size` must be set to cap disk usage; `max-file` only becomes useful when rotation is enabled. Values under `log-opts` in the daemon JSON must be **strings**, even when they look like numbers or booleans.

Note: `docker logs --since 24h` **filters currently stored data**; it does not force Docker to retain 24 hours of logs. If logs were already rotated/deleted or the container was removed, `--since` cannot reconstruct lost history.

### 4.2. Sizing Limits Based on Log Rate

When designing retention, measure real log volume:

1. Estimate records per second under normal and peak load.
2. Estimate average serialized record size.
3. Calculate daily data volume and multiply by the number of replicas/containers.
4. Choose a local cap for **short-term diagnostics** and a centralized system for **long-term querying/retention**, if needed.
5. Set up disk space alerts and verify actual retention time via a log-generation test.

Illustrative example: a container producing 5 records/second at an average of 400 bytes each generates roughly 2,000 bytes/second, or nearly 173 MB/day uncompressed. With a local cap around 30 MiB, local retention may be far shorter than one day. Calculations are for budgeting only; **actual sizes must be measured**.

## 5. Three Configuration Scopes: Daemon Default, Container, Docker Compose

### 5.1. Default Configuration for New Containers on Docker Engine

On a self-managed Linux Docker Engine, daemon configuration can live in `/etc/docker/daemon.json`. This is a **syntax reference JSON**, not a requirement to modify your current machine during this lab:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5",
    "compress": "true"
  }
}
~~~

Meaning: set the default driver to `local` and apply log limits to containers **created after the daemon loads the configuration**. On Docker Desktop, Engine settings are typically managed via **Settings > Docker Engine** rather than editing files inside the VM/WSL. When editing daemon configuration, validate the JSON, reload procedure, and potential Engine disruption per your environment guidelines.

**Changing the daemon default does not change the logging driver of existing containers.** Stopping and restarting an old container does not switch it to the new driver either. You must **recreate the container** to pick up the new logging configuration, e.g., via `docker compose up` after changing service configuration or a planned container replacement workflow.

Verify the Engine's actual default driver:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

Do not guess the default driver simply because `docker logs` works; both `json-file` and `local` work with that command.

### 5.2. Per-Container Configuration at Creation Time

You can override the driver and limits per container:

~~~bash
docker run -d \
  --name log-demo \
  --log-driver local \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:alpine
~~~

The example above uses Linux/macOS/WSL line continuation. In PowerShell, enter it on **one line**:

~~~powershell
docker run -d --name log-demo --log-driver local --log-opt max-size=10m --log-opt max-file=3 nginx:alpine
~~~

Inspect the configuration attached to the container:

~~~bash
docker inspect log-demo --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 20 log-demo
~~~

The `LogConfig` output will show `Type` as `local` and `Config` containing the passed options. Field names/types appear in JSON; do not confuse this with `docker info`, because `docker info` only shows the **daemon's default driver**, not container-level overrides.

Clean up the lab container:

~~~bash
docker rm -f log-demo
~~~

Remember that `--log-driver`/`--log-opt` are applied **at container creation time**. Do not expect `docker restart log-demo` to change `max-file` on that container.

### 5.3. Configuration in Docker Compose

A multi-service project can set logging per service. Example `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do echo worker-alive; sleep 30; done"]
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "2"
~~~

Both services have different log profiles: web may log many requests, while worker may emit periodic status messages. In production, measure actual load before choosing limits; the values above are for practice only.

From the directory containing `compose.yaml`:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail 20 web
docker compose logs --tail 20 worker
~~~

`docker compose config --quiet` validates syntax before creating resources. `docker compose logs` shows service logs if the active driver/cache supports reading. To inspect a specific container's logging driver:

~~~bash
docker compose ps -q web
~~~

Take the returned container ID and run:

~~~bash
docker inspect <container-id> --format '{{json .HostConfig.LogConfig}}'
~~~

Replace `<container-id>` with the real ID. To inspect the `worker` service, repeat using `docker compose ps -q worker`.

After editing `logging` in Compose, run `docker compose up -d` so Compose reconciles the configuration and **recreates containers when needed**; `docker compose restart` only restarts existing containers and does not apply logging driver changes set at creation time.

Clean up only the lab project's resources:

~~~bash
docker compose down
~~~

By default, `down` preserves named volumes if any exist. Avoid adding `--volumes` unless you have confirmed no data needs to be kept.

## 6. Lab A — Reading Logs and Verifying the Driver via CLI

Objective: verify an application writing to stdout/stderr, follow logs, query by time, and cross-check the configured driver. This example uses `alpine:3.21` and requires only a running Linux Docker Engine.

**In a Bash/WSL/macOS shell**, run a container emitting 20 records:

~~~bash
docker run -d --name log-stream-lab \
  --log-driver local \
  --log-opt max-size=1m \
  --log-opt max-file=3 \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 20 ]; do echo "INFO tick=$i"; echo "WARN tick=$i" >&2; i=$((i+1)); sleep 1; done'
~~~

Here:

- `echo "INFO..."` writes to stdout.
- `echo "WARN..." >&2` writes to stderr.
- The `local` driver captures both streams; the app does not need to create `/var/log/...` files.
- After roughly 20 iterations, the main process exits and the container becomes `Exited`; logs remain readable as long as the container is not deleted.

Observe in the terminal:

~~~bash
docker ps -a --filter name=log-stream-lab
docker logs --tail 10 log-stream-lab
docker logs --timestamps --since 1m log-stream-lab
docker inspect log-stream-lab --format '{{json .HostConfig.LogConfig}}'
~~~

If the process has not finished all 20 iterations when you check, partial output will show only lines emitted so far. You can stream live logs:

~~~bash
docker logs --follow --timestamps log-stream-lab
~~~

`--follow` streams records until the process/stream ends; you can stop watching with Ctrl+C without sending a stop request to the application process inside the container.

Common query patterns:

| Command | Interpretation |
|---|---|
| `docker logs --tail 100 my-container` | Fetch up to the last 100 retained lines |
| `docker logs --since 10m my-container` | Fetch logs timestamped within the last 10 minutes, if retained |
| `docker logs --timestamps my-container` | Display the timestamp Docker stored for each record |
| `docker logs --follow my-container` | Stream new logs until stopped |
| `docker logs --since 2026-01-01T00:00:00Z my-container` | Filter starting from a specific ISO 8601 timestamp |
| `docker compose logs -f --tail 100 web` | Follow logs for the `web` service in a Compose project |

Docker attaches its timestamp when collecting the log; timestamps written by the application **inside the message body** are application data. These two timestamps can differ due to queues, buffering, latency, and clock synchronization; distinguish them during investigations.

Clean up the container:

~~~bash
docker rm -f log-stream-lab
~~~

After `docker rm`, reading logs via `docker logs` for **that removed container ID** is also lost. If auditing or long-term investigation is required, ship/collect logs before deleting containers or let a centralized system retain them.

## 7. Lab B — Demonstrating How Log Rotation Limits Readable History

Objective: generate many messages quickly using `json-file` with small limits, then observe that **older logs disappear** even though the application previously wrote them.

From a Bash/WSL/macOS shell:

~~~bash
docker run -d --name log-rotation-lab \
  --log-driver json-file \
  --log-opt max-size=10k \
  --log-opt max-file=2 \
  alpine:3.21 \
  sh -c 'i=0; while [ "$i" -lt 4000 ]; do echo "event-$i message-12345678901234567890"; i=$((i+1)); done; sleep 120'
~~~

This sample writes 4,000 short lines and then sleeps so you can inspect its state. This is a small volume for a lab, yet enough to exceed `10k` × `2` in most Docker setups, as each JSON record also carries overhead such as timestamp and stream metadata.

Check configuration, trailing logs, and number of lines **still readable**:

~~~bash
docker inspect log-rotation-lab --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 10 log-rotation-lab
docker logs log-rotation-lab | wc -l
~~~

`wc` is a Linux utility; in PowerShell, count lines using a suitable PowerShell command. This sample writes only to stdout, so the returned line count reflects the portions retained by the driver.

Once writing finishes, the total line count read back will typically be **less than 4,000** because old logs were rotated and deleted under the cap. `event-0` may be gone while `event-3999` remains. Exact counts depend on sampling time and logging driver internals; verify `docker logs --tail 10` before concluding whether the container finished emitting events.

Clean up only this lab container:

~~~bash
docker rm -f log-rotation-lab
~~~

**Takeaway from the experiment:** rotation protects disk space by **discarding older log history** once limits are exceeded. When events must be kept longer, raise limits based on log rate, cut unnecessary log noise, or forward logs to a centralized system with adequate retention.

## 8. Remote Drivers, `blocking`, and `non-blocking` Modes

In multi-host environments, keeping logs locally on each Docker host makes troubleshooting harder when containers are replaced or a host fails. Remote drivers or log collectors aggregate logs in one place with search, alerting, and explicit retention.

However, shipping logs over the network raises an operational question: **what happens when the log destination is slow or unreachable?**

Docker provides delivery modes (supported depending on driver/environment):

- **`blocking`:** the logging write path can exert backpressure if the logging driver processes slowly. This can slow down the application when output is heavy or the destination stalls.
- **`non-blocking`:** Docker uses an intermediate ring buffer to reduce the risk of stalling the application when the driver is slow. If the buffer fills up, **records may be dropped**, so this should not be treated as guaranteed delivery.

Example options at container creation when supported by the driver:

~~~bash
docker run -d --name log-buffer-lab \
  --log-driver local \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  nginx:alpine
~~~

This illustrates delivery mode and buffer sizing; **a `4m` buffer is not the total disk storage limit**. Disk limits are governed separately by `local` rotation options. Too small a buffer can drop records during traffic bursts, while a large buffer consumes more memory.

After observing:

~~~bash
docker rm -f log-buffer-lab
~~~

### 8.1. Why Does `docker logs` Sometimes Still Work with Remote Drivers?

Docker offers a **dual logging / local cache** mechanism for certain remote drivers: besides forwarding logs to the primary destination, Docker can retain a local cache to serve `docker logs` when the driver lacks a direct read path. Availability and cache limits depend on configuration and driver support.

Never assume that:

- `docker logs` works ⇒ the remote system definitely received every log.
- `docker logs` does not work ⇒ the application emitted no logs.
- Remote collector retains 90 days ⇒ the Docker host also retains 90 days.
- Buffer/cache exists ⇒ logs can never be lost during network outages.

**Verify each hop**: app emits log → Docker driver processes → collector receives → storage/index persists → operator query succeeds. If logs serve as critical audit evidence, also monitor latency, drop rates, permissions, and destination retention.

### 8.2. Practical Selection Scenarios

| Context | Typical Suitable Approach | What to Verify |
|---|---|---|
| Single-developer machine, few containers | `local` with rotation limits | `docker logs` works for debugging; disk does not grow unbounded |
| Legacy project with existing Docker JSON log parsers | `json-file` with `max-size` and `max-file` | Parsers remain compatible; never edit Docker files directly |
| Linux host already using host-level centralized journal | `journald` | Journal retention, log read permissions, container attribution |
| Multiple Docker hosts needing search by request ID | Remote driver/collector or log-shipping agent | Networking, TLS, auth, container labels, outage buffering |
| System requiring long-term forensic investigation | Centralized storage with dedicated retention and access control | Durable store, deletion policy, retrieval, and backups |
| High-log-volume workload under heavy load | Cut noisy logs, classify log levels, cap and benchmark throughput | CPU, disk, backpressure, dropped logs, and cost |

Choosing between a Docker driver shipping directly over the network and a **local agent reading logs and forwarding them** is an architectural decision. Evaluate both for availability, application backpressure, security, and recovery after disconnects.

## 9. Log Security and Quality

Logs are valuable when they carry enough context to reproduce an issue, but they can also leak sensitive data. When designing log formats:

1. **Never log secrets:** do not print passwords, access tokens, API keys, auth cookies, private keys, full Authorization headers, or payloads containing sensitive data.
2. **Include selective technical context:** UTC timestamps, log level, service, image/build version, request/correlation ID, error code, and fields needed for root-cause analysis.
3. **Mitigate log injection:** user-supplied strings may include newlines or control characters; use structured logging, escape/normalize inputs, and bound record sizes.
4. **Restrict access:** anyone authorized to read centralized logs or Docker Engine can see operational details and any sensitive data accidentally logged. Enforce least privilege and audit queries.
5. **Protect transport:** when shipping logs over a network, consider TLS, collector authentication, network segmentation, and certificate verification as supported by the driver/infrastructure.
6. **Set justified retention:** retention duration, encryption at rest, deletion, legal/compliance requirements, and investigation needs must be addressed at the actual storage layer.

Logging drivers do not by themselves guarantee **tamper-evident integrity** or immutable storage. If logs serve as audit evidence, use a receiving system with access controls, activity auditing, retention, and appropriate immutability/WORM protections.

Log limits reduce the risk of filling disks, but they do not replace CPU/RAM limits, container resource policies, SBOM checks, image updates, and securing the Docker daemon. Log observability is one part of secure operations, not a standalone security layer.

## 10. Troubleshooting Common Log Reading and Storage Issues

| Symptom | Possibilities to Check | How to Diagnose |
|---|---|---|
| `docker logs` empty while app works | App writes to a private file; writes nothing to stdout/stderr; driver is `none` or unreadable | Check app config, `docker inspect ... LogConfig`, log source |
| `docker logs` reports driver does not support reading | Remote/plugin driver has no read path, cache disabled, or incompatible | Check `docker inspect`, query destination log store, verify dual logging |
| Insufficient log history | Rotation purged older files; container was recreated; cache is bounded | Check `max-size`/`max-file`, `docker logs --timestamps`, centralized store |
| Docker host disk fills rapidly | `json-file` lacks rotation; app spams logs; internal container files grow | `docker info`, `docker inspect`, measure host/VM disk; check file-based app logs too |
| Edited `daemon.json` but old containers keep old driver | Logging config is bound at container creation time | Compare `docker info` with `docker inspect <container>`; schedule recreate |
| Edited `logging` in Compose with no effect | Only ran `docker compose restart` | Run `docker compose config`, `docker compose up -d`, inspect new container |
| Logs missing after `docker rm` or recreate | Local log lifecycle is tied to the old container | Query centralized store if configured; ship logs before removal |
| App slows down when collector is overloaded | Logging in `blocking` mode or backend/driver bottleneck | Monitor write rate, buffer/driver errors, network, and latency; evaluate `non-blocking` drop risks |
| App runs fast but some records vanish | `non-blocking` buffer overflowed, collector dropped records, short rotation | Check event counts, dropped log counters, collector queues, and storage policy |
| `docker system df` looks small yet disk is full | Log/metadata/VM/host usage not fully reflected in that summary | Check filesystem usage, Docker data directory, and non-Docker apps |
| App timestamps and Docker timestamps disagree | Buffering, host clock skew, wrong timezone, write time vs. capture time | Compare UTC, NTP/clock sync, app vs. Docker timestamps, pipeline latency |

### 10.1. Ordered Diagnostic Workflow

When someone reports "missing logs":

~~~bash
docker ps -a
docker info --format '{{.LoggingDriver}}'
docker inspect <container> --format '{{json .HostConfig.LogConfig}}'
docker logs --timestamps --tail 100 <container>
~~~

Replace `<container>` with the real ID/name. Then ask:

1. Does the container still exist, and are you talking to the right Docker Engine?
2. Is the application actually writing to stdout/stderr?
3. Which driver does the container use, and what rotation and caching are configured?
4. When were the records emitted, and could size/retention policies have removed them?
5. If using a remote backend, did the collector receive/index them, and do you have query permissions?

When collecting incident evidence, record the **container ID, deployed image ID/digest, service, timestamps, driver, and retained log window**. Never open or delete log files under Docker's `data-root` as a quick fix; doing so can destroy evidence needed for investigation.

## 11. Capstone Exercise and Evaluation Criteria

**Scenario:** a multi-service Compose application emits heavy logs; after one week, the Docker host disk is nearly full. An engineer proposes deleting containers to clear logs, while the ops team still needs to investigate errors from 30 days ago. Design a solution that keeps **local logs bounded**, **preserves 30-day searchable history**, and **does not disrupt persisted application data**.

Evidence to produce:

| Step | Evidence | Expected Explanation |
|---|---|---|
| 1 | `docker info --format '{{.LoggingDriver}}'` | Is this the Engine default driver or the driver enforced on every container? |
| 2 | `docker inspect ... LogConfig` for two containers | How can two containers use different drivers and limits? |
| 3 | stdout/stderr lab and `docker logs --timestamps` | Where does Docker pull logs from, and why might private app log files be ignored? |
| 4 | `json-file` lab with `max-size=10k`, `max-file=2` | Why did older records disappear even though the app wrote them earlier? |
| 5 | Write `compose.yaml` with `logging.driver: local` | Why must containers be recreated for logging config changes to take effect? |
| 6 | Estimate log volume for 50 replicas at expected rate | How do rotation thresholds bound local disk without guaranteeing 30 days of retention? |
| 7 | Propose collector, retention, RBAC, TLS, and alerting | How do you verify logs are delivered and queryable in long-term storage? |
| 8 | Describe safe log cleanup | Why avoid directly deleting files in Docker `data-root` or running `down --volumes` just to clear logs? |

Self-assessment questions:

- **Why doesn't `docker logs` show `/var/log/app.log`?** Because Docker typically captures stdout/stderr rather than reading arbitrary files created by the application.
- **Does `max-size=10m`, `max-file=3` guarantee three days of logs?** No; the policy is size-based, so retention duration depends on log emission rate.
- **Why does editing `daemon.json` and restarting an old container fail to apply the new driver?** Logging config is bound at container creation time; the container must be recreated.
- **Why still monitor disk and buffers when using a remote driver?** Local caches, queues, collector state, or other file-based application logs may exist; measure in practice.
- **When is `local` a sensible choice?** When you want to read container logs via Docker with local rotation/compression and do not need the host to retain full long-term history.
- **What should you do if 30 days of retention are required for investigations?** Design a centralized logging system with time-based retention, sufficient capacity, and access control, and verify the end-to-end ingest/store/query pipeline instead of simply raising `max-file`.

Understanding logging drivers means understanding **who receives logs, where they are stored, how long they survive, and what happens under overload**. Checking these four factors for each container lets you operate Docker predictably, prevent disk exhaustion, investigate incidents with solid evidence, and establish sound logging policies for systems built with Dockerfile, BuildKit, and Compose.
