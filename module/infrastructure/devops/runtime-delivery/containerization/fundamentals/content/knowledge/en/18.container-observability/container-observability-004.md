# Limiting Log Size, Rotating Logs, and Monitoring Log Disk Usage

## Context and Objectives

Logs help operators understand what an application is doing, detect errors, and reconstruct events during an incident. Containers normally write logs to stdout and stderr for collection by the container runtime. The runtime or orchestration platform can save those log lines to files on the node, forward them to journald, or ship them to a centralized logging system.

If logs grow continuously without limits, files can consume the entire host or node filesystem. The consequences extend beyond losing the ability to log: the Docker daemon, kubelet, container runtime, databases, and other workloads may also fail to write essential data. A node can enter disk pressure, Pods can be evicted, or services can go down.

Log management must solve three tasks simultaneously:

- **Size limiting:** defining how much local log data a single file or container is allowed to retain.
- **Rotation:** closing the active file, opening a new one, and keeping a bounded number of files per policy.
- **Capacity monitoring:** measuring log growth rate, free disk space, available inodes, retention window, and any dropped or blocked logs.

Rotation does not replace a centralized logging system. It controls local storage on the node; long-term retention, search, and analysis normally belong to a dedicated log storage system.

This lesson belongs to the **Observing Operational State, Logs, and Traces** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module teaches how containers package and isolate applications using images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, you will be able to:

- Distinguish runtime-managed stdout/stderr logs from application-managed log files.
- Understand logging drivers and where logs are stored on the host.
- Configure `max-size`, `max-file`, and rotation for Docker.
- Declare per-service logging options in Compose.
- Distinguish `json-file`, `local`, `journald`, and remote logging drivers.
- Understand the impact of blocking and non-blocking delivery.
- Read log disk usage, filesystem capacity, and inode counts.
- Understand container log rotation mechanisms in Kubernetes.
- Monitor ephemeral storage and node disk pressure risks.
- Design retention, log centralization, alerting, and workflows for handling unexpected log growth.

## Container Log Lifecycle

### Applications Log to stdout and stderr

The standard container pattern is for an application to write logs to two standard streams:

- stdout for operational information or processing output per application convention.
- stderr for errors, warnings, or diagnostic details.

The container runtime collects these streams and hands them to the logging driver. The driver decides whether logs are stored locally, forwarded to journald, or shipped to an external system.

    Application
       |
       +---- stdout
       |
       +---- stderr
               |
               v
        Container runtime
               |
               v
          Logging driver
          /     |      \
         /      |       \
        v       v        v
     Local    Journald  Remote
     files              collector

Logging to stdout/stderr lets the runtime manage log lifecycle independently of the filesystem inside the container. Operators can inspect logs using runtime tools without logging into the container.

### Log Files Inside the Container Are a Different Case

Some applications write directly to files such as `/var/log/app/application.log`. In that case, logs reside in the writable layer or in a volume/bind mount depending on the path.

Docker logging drivers do not automatically rotate these files. If an application writes its own log files, rotation must be configured inside the application, via `logrotate`, or with an appropriate log file manager. If the files reside on a volume, volume usage can keep growing even when stdout/stderr logs are capped.

Prefer configuring applications to write logs to stdout/stderr when the platform is responsible for log collection. If writing to files is unavoidable, explicitly define:

- The directory and volume holding the logs.
- Size-based or time-based rotation rules.
- File count and retention duration.
- Read/write permissions and the application user.
- How an agent collects rotated files.
- How old files are cleaned up when the container is replaced.

Do not assume Docker or Kubernetes log limits cover arbitrary files created by the application inside the container.

### Why Limit Both File Size and Total Disk Usage?

An individual log file may look modest, yet many containers logging concurrently can still fill a node. For example, 40 containers each retaining 5 files of 20 MiB could require roughly 4,000 MiB before accounting for metadata, open files, other logs, and headroom.

Per-container limits prevent a single workload from exhausting the disk. Monitoring overall filesystem capacity detects when combined log output from many workloads exceeds node capacity.

Monitor both bytes and inodes. Millions of tiny files can exhaust inodes even when plenty of byte capacity remains free.

## Logging Drivers in Docker

### Checking the Active Driver

Docker uses a logging driver to manage stdout/stderr logs. Check the daemon's default driver:

    docker info --format '{{.LoggingDriver}}'

Inspect the log configuration of a specific container:

    docker inspect --format \
      'driver={{.HostConfig.LogConfig.Type}} options={{json .HostConfig.LogConfig.Config}}' \
      CONTAINER

View the local log file path if provided by the driver:

    docker inspect --format '{{.LogPath}}' CONTAINER

Not every logging driver stores logs in ordinary files. For remote logging drivers, `LogPath` may be empty or may not represent the final storage location.

Daemon configuration shows only the default or current daemon setting. Existing containers may retain their own driver and options from creation time. When investigating, inspect the specific container instead of looking only at the daemon default.

### `json-file` Driver

`json-file` is a common driver in Docker Engine. It stores each log record as JSON inside a file on the host. Without rotation configured, the file can keep growing and consume disk space.

Rotation can be configured at the daemon level in `daemon.json`:

    {
      "log-driver": "json-file",
      "log-opts": {
        "max-size": "10m",
        "max-file": "5",
        "compress": "true"
      }
    }

Meaning:

- `max-size`: target maximum size of a single file before rotation.
- `max-file`: number of log files retained, including the active file as managed by the driver.
- `compress`: enables compression of rotated files if supported by the driver version.

Values under `log-opts` in `daemon.json` must be strings. Consult documentation for your exact Docker Engine version because supported options and behaviors can vary.

Per-container limits can also be set directly at creation time:

    docker run -d \
      --name api \
      --log-driver=json-file \
      --log-opt max-size=10m \
      --log-opt max-file=5 \
      my-api:1.0

When a file reaches the `max-size` threshold, the driver rotates according to policy and retains the limited file count. Actual total size is only an estimate due to metadata, open file handles, rotation timing, and compression overhead.

### `local` Driver

Docker's `local` logging driver is designed to store logs locally with built-in rotation and compression to reduce the risk of logs exhausting disk space. It is generally well suited for single-node environments where direct reading of raw JSON log files is unnecessary.

Example configuration:

    docker run -d \
      --name api \
      --log-driver=local \
      --log-opt max-size=20m \
      --log-opt max-file=5 \
      my-api:1.0

The `local` driver has its own defaults for size, file count, and compression; defaults may depend on Engine version. When specific retention is required, declare options explicitly and verify the applied configuration.

An advantage of the `local` driver is that rotation is enabled by design and its storage format is optimized for Docker. A trade-off is that internal files should not be read or edited directly by external tools. Use `docker logs` to read logs when supported by the driver and configuration.

### `journald` and Remote Logging

When using the `journald` driver, logs are sent to the systemd journal. Disk usage and retention are governed by journald configuration—such as total size caps, journal file sizes, and retention windows. The `max-size`/`max-file` options of `json-file` do not apply to `journald`.

With remote drivers such as `fluentd`, `syslog`, `gelf`, or observability platform drivers, data is shipped to an external destination. You must manage:

- Container/daemon-side buffer size.
- Collector reachability and availability.
- Retention at the receiving log system.
- Transport encryption and authentication.
- Behavior when the collector is slow or disconnected.
- Retry, drop, and backpressure policies.

Local rotation cannot replace retention at a remote backend. Conversely, remote retention does not guarantee node disk usage stays flat if the driver holds local buffers or the application writes its own files.

## Configuring Rotation at the Docker Daemon Level

### Setting Defaults for New Containers

Example `daemon.json`:

    {
      "log-driver": "local",
      "log-opts": {
        "max-size": "20m",
        "max-file": "5",
        "compress": "true"
      }
    }

After modifying the daemon configuration, follow the apply procedure appropriate for your operating system and Docker environment. Restarting the daemon can affect running workloads; schedule the change and verify impact before applying it on production hosts.

Default logging driver settings apply only to containers created after the change takes effect. Existing containers do not automatically switch drivers or log options. To apply changes to existing containers, recreate them with the new configuration.

### Verifying After Changing Daemon Config

Check the default:

    docker info --format '{{.LoggingDriver}}'

Create a test container and inspect it:

    docker inspect --format \
      '{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}' \
      api

If a container still uses the old driver, it was likely created before the daemon config change or Compose/service settings overrode it at the container level.

### Notes on the Configuration File

The path to `daemon.json` depends on the platform and how Docker is installed. On Linux it is typically `/etc/docker/daemon.json`; Docker Desktop manages configuration through its UI or separate config files. Do not copy Linux paths blindly to Windows or Docker Desktop without checking the environment.

If `daemon.json` contains invalid JSON or unsupported logging options, the daemon may fail to restart properly. Validate syntax and version documentation before applying.

## Configuring Rotation Per Container and in Compose

### Docker Compose

You can declare the logging driver and options per service:

    services:
      api:
        image: my-api:1.0
        logging:
          driver: "json-file"
          options:
            max-size: "10m"
            max-file: "5"
            compress: "true"

      worker:
        image: my-worker:1.0
        logging:
          driver: "local"
          options:
            max-size: "20m"
            max-file: "3"

Option values are written as strings. Per-service settings let high-volume workloads enforce tighter limits while other services use drivers suited to their needs.

If `logging` is omitted for a service, Compose uses the daemon default. Inspect the final merged configuration and actual containers to confirm.

### Checking Compose Configuration

Inspect the resolved configuration:

    docker compose config

After creating containers, inspect the logging config:

    docker compose ps -q api

Capture the container ID and run:

    docker inspect --format \
      '{{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}' \
      CONTAINER_ID

`docker compose config` confirms the YAML parsed and merged cleanly, whereas `docker inspect` confirms the actual logging configuration the container was created with.

### Updating Configuration for a Running Service

Editing logging options in a Compose file does not automatically change the logging config of existing containers. Recreate the service/container to apply:

    docker compose up -d --force-recreate api

This replaces the service's container according to the updated definition. Before running it, verify volumes, dependencies, downtime impact, and rollback readiness. Old logs may still remain on the host depending on driver and container lifecycle; do not assume recreating immediately deletes all prior log files.

## Blocking and Non-Blocking Logging

### Blocking Mode

In blocking mode, a process writing to stdout/stderr can be stalled when the logging driver or destination cannot process records fast enough. This creates backpressure: the application slows down because log writes must wait.

Blocking helps prevent log loss in certain scenarios, but if a collector hangs or the network slows down, application latency or throughput can suffer.

### Non-Blocking Mode

Docker supports non-blocking delivery using an in-memory buffer:

    docker run -d \
      --name api \
      --log-opt mode=non-blocking \
      --log-opt max-buffer-size=4m \
      my-api:1.0

When the driver or destination cannot keep up, the application continues writing into the buffer. When the buffer fills, new logs can be dropped instead of blocking the process.

This is a trade-off:

| Mode | Advantage | Risk |
|---|---|---|
| Blocking | Reduces risk of log loss from buffer overflow | Can slow down the application when the logging backend is slow |
| Non-blocking | Reduces impact of logging backend slowness on the application | Can drop logs when the buffer fills |

No single choice fits every workload. For audit logs or strict retention requirements, design an appropriate delivery path and buffer, and monitor dropped logs. For latency-sensitive applications, non-blocking may fit if dropped logs are acceptable and measurable.

The non-blocking buffer lives in memory, not durable storage. It does not replace rotation or remote retention.

## Estimating Log Volume

### Calculating Volume by Write Rate

A basic estimate:

    Log volume = average write rate x retention duration

For example, a service writing an average of 2 MiB per minute and keeping local logs for 6 hours:

    2 MiB/min x 60 min/hour x 6 hours = 720 MiB

With 20 similar replicas:

    720 MiB x 20 = 14,400 MiB

This estimate excludes compression, metadata, open files, and other log types. For capacity planning, use peak rates or high percentiles rather than relying solely on averages.

### Estimating by Rotation Policy

If a container uses a `max-size` of 10 MiB and `max-file` of 5, the target local log footprint can be estimated at around 50 MiB for that container, before accounting for overhead and driver differences.

With 100 containers sharing that configuration:

    100 x 10 MiB x 5 = 5,000 MiB

Per-container rotation does not impose a hard host-wide quota. If the number of containers doubles, the estimated maximum total log volume scales proportionally.

### Accounting for Headroom

A capacity plan should reserve disk space for:

- Current log files and files undergoing rotation.
- Logs from stopped containers not yet pruned.
- Daemon, kubelet, and runtime logs.
- Writable layers, images, and volumes.
- Logging agent buffers or spools.
- Temporary files created during compression or shipping.
- Sudden growth spikes when an application enters an error loop.

Do not allocate the entire filesystem as the log budget. Maintain headroom so the operating system and runtime can function normally.

## Monitoring Log Disk Usage on a Docker Host

### Finding the Log Path

For drivers that store files locally, obtain the path via inspect:

    docker inspect --format '{{.LogPath}}' CONTAINER

On Linux, check file size with:

    sudo du -h /path/to/container-log

The actual path depends on the Docker root directory, storage driver, rootless mode, and logging driver. Do not assume every host stores logs in the same directory.

### Checking Filesystems and Inodes

Use:

    df -h
    df -i

`df -h` shows remaining byte capacity. `df -i` shows remaining inodes. If inodes are exhausted, the host cannot create new files even if free bytes remain.

Check Docker data directories at a high level:

    docker system df
    docker system df -v

These commands summarize disk usage for images, containers, volumes, and build cache. They do not replace measuring individual container log files or remote backend storage usage.

### Inspecting a Specific Container

    docker inspect --format \
      'name={{.Name}} driver={{.HostConfig.LogConfig.Type}} log={{.LogPath}}' \
      CONTAINER

Then measure the log file if the driver provides a `LogPath`. Repeat for high-volume containers to identify workloads consuming abnormal disk space.

You can inspect recent logs without printing the entire file:

    docker logs --tail 200 --timestamps CONTAINER

To stream live:

    docker logs --follow --tail 100 CONTAINER

Do not use `docker logs` as a substitute for measuring disk size. An application can generate large log volume rapidly even when you only inspect recent lines.

### Do Not Modify Docker-Managed Log Files Directly

Do not use `truncate`, `rm`, or text editors to modify log files managed by a Docker logging driver while the container is running. Modifying files underneath the runtime can corrupt file descriptors, rotation state, or driver metadata.

To control disk usage, configure driver options, recreate containers when needed, or use supported logging driver management tools. If disk space is already exhausted, execute controlled recovery procedures per runtime documentation and ensure any required logs are backed up before cleanup.

## Monitoring Logs in Kubernetes

### Container Logs and Kubelet Rotation

In Kubernetes, the container runtime writes logs in CRI format on the node. Kubelet manages container log rotation according to node configuration.

Common kubelet settings:

- `containerLogMaxSize`: maximum size of a log file before rotation.
- `containerLogMaxFiles`: number of log files retained.
- `containerLogMonitorInterval`: interval at which kubelet checks logs for rotation.

Defaults are often documented in Kubernetes as around 10 MiB per file and 5 files, though you must verify against your Kubernetes version, kubelet config, and distribution. These parameters are configured at the node/kubelet level, not as arbitrary fields in a Pod spec.

Kubelet rotation governs container logs managed by the runtime. Log files created by the application itself in volumes or writable layers require separate policies.

### Viewing Logs with `kubectl`

View container logs:

    kubectl logs POD_NAME -c CONTAINER_NAME

Follow logs:

    kubectl logs -f POD_NAME -c CONTAINER_NAME

Limit to recent lines:

    kubectl logs --tail=200 POD_NAME -c CONTAINER_NAME

View logs from the previous instance before a container restart:

    kubectl logs --previous POD_NAME -c CONTAINER_NAME

`--previous` accesses logs of the prior container instance if the runtime still retains them. It is not an interface for browsing all historical rotated files on the node.

For long-term storage and search, use a node-level logging agent or cluster-supported logging backend. Agents typically read CRI log files on the node and ship them to a centralized system.

### Monitoring Ephemeral Storage

A Pod's local ephemeral storage usage can include its writable layer, container logs, and `emptyDir` volumes. If a container logs excessively, the Pod may exceed its `ephemeral-storage` limit or contribute to node disk exhaustion.

Requests and limits can be declared:

    resources:
      requests:
        ephemeral-storage: "1Gi"
      limits:
        ephemeral-storage: "2Gi"

Requests help the scheduler account for ephemeral storage resources. Limits establish a usage threshold monitored by kubelet as supported by the node/runtime. When exceeding limits or encountering node `DiskPressure`, kubelet can evict Pods according to policy.

Inspect with:

    kubectl describe pod POD_NAME
    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

Watch for node condition `DiskPressure`, eviction events, Pod termination reasons, and ephemeral storage metrics. Do not conclude a Pod was evicted solely due to large logs without cross-checking events and node state.

## Centralized Log Collection and Retention

### Local Rotation vs. Centralized Retention

Local rotation prevents nodes from running out of disk. A centralized logging system provides search, access control, long-term retention, and cross-node analysis.

A typical pipeline:

    Container stdout/stderr
             |
             v
       Runtime log files
             |
             v
       Node log agent
             |
             v
       Collector / queue
             |
             v
       Central log storage
             |
             v
       Search, alert, retention

The agent must read logs before local files are rotated away or deleted. If the agent lags behind log generation, older logs may be lost or agent buffers/spools may grow. Monitor agent health, queue depth, retries, and dropped records.

### Choosing Retention Based on Need

Retention should be based on:

- Operational needs and incident investigation windows.
- Audit or organizational compliance requirements.
- Storage and query costs.
- Data sensitivity.
- Service criticality.
- Recovery and log export capabilities.

Do not retain logs indefinitely. Logs can contain personal data, tokens, or internal details; longer retention increases the scope of data that must be protected.

### Protecting Logs

Ensure the following controls:

- Do not log passwords, access tokens, private keys, or unnecessary sensitive data.
- Mask or redact identifying information before shipping.
- Encrypt transport to collectors and storage repositories.
- Enforce role-based read access by service, environment, and role.
- Audit access and exports of sensitive logs.
- Restrict access permissions to log filesystems on nodes.
- Purge logs according to retention and data governance policies.

Logs are valuable operational data, but they can also become a vector for secret leakage.

## Alerting on Disk Usage and Log Growth Rate

### Metrics to Monitor

A log/storage dashboard should track:

| Metric | Meaning |
|---|---|
| Log bytes per container | Log storage consumed per container |
| Log write rate | Rate of log generation over time |
| Host filesystem free bytes | Remaining free space on the node |
| Filesystem free inodes | Remaining available inodes |
| Rotation count | Number of rotations within a time window |
| Oldest retained log age | Age of the oldest log still retained |
| Dropped log records | Records dropped when buffers or backends fall behind |
| Logging queue depth | Backlog level in the agent/collector |
| Ephemeral storage usage | Ephemeral storage consumed by Pods/containers |
| DiskPressure / eviction events | Signals that a node is approaching or experiencing disk exhaustion |

Measure at the container, node, and backend levels. Each individual container may remain within its limit while hundreds of containers combined still fill the node.

### Setting Alert Thresholds

Configure alerts based on free space percentage and growth rate:

- Early warning when filesystem usage crosses a defined threshold.
- Urgent alert when free space drops below operational headroom.
- Alert when log rate spikes several times above baseline.
- Alert when rotation occurs continuously or effective retention becomes abnormally short.
- Alert when agent queues grow or dropped logs exceed zero.
- Alert when free inodes drop rapidly.

Do not alert only after the disk is already full. Operators need enough lead time to identify the offending workload and remediate before the runtime can no longer write data.

### Analyzing Abnormal Log Growth

Sudden spikes in log rate can stem from:

- Repeated errors inside a retry loop.
- Continuous health check failures.
- Debug logging left enabled in production.
- Clients sending failing requests at high frequency.
- A disconnected dependency causing continuous stack traces.
- Logging overly large payloads.
- Multiple replicas emitting the same recurring event simultaneously.

Fix the root cause by reducing redundant logging, fixing retry/backoff behavior, adjusting log levels, sampling, or capping payload sizes. Simply increasing rotation capacity may delay the outage without addressing the underlying trigger.

## Procedure for Handling High Log Disk Usage

### Step 1: Identify Which Filesystem Is Filling Up

    df -h
    df -i

Identify whether the full mount point holds Docker data, kubelet data, journald, application volumes, or the root filesystem.

### Step 2: Identify the Log Source

For Docker:

    docker ps -a
    docker inspect --format \
      '{{.Name}} {{.HostConfig.LogConfig.Type}} {{.LogPath}}' \
      CONTAINER

For Kubernetes, inspect node conditions, Pod events, and ephemeral storage metrics. Use the logging agent or approved node-level tooling to identify which CRI log file is growing.

### Step 3: Compare the Log Rate

Measure file size at two timestamps separated by a known interval. Approximate growth rate:

    log rate = (size_after - size_before) / elapsed_time

Compare against the service's baseline. An abnormally fast-growing file usually points to an application in an error loop or logging oversized payloads.

### Step 4: Verify Rotation Policy

Confirm the container's driver and options. Check `max-size`, `max-file`, the `local` driver, or corresponding journald/remote backend settings.

If the container was created before daemon config changed, verify its container-level config; it may still be using stale options.

### Step 5: Reduce Log Generation Rate

If logs are growing rapidly:

- Lower the log level to an appropriate setting.
- Fix the bug triggering retries or repeated exceptions.
- Disable temporary debug logging once sufficient evidence is gathered.
- Truncate payloads and strip sensitive data.
- Apply sampling for high-frequency events if policy permits.

Do not disable logging entirely if operational or audit evidence is still required.

### Step 6: Reclaim Space Safely

Prefer official driver rotation policies and management tools. If old data must be cleared, verify retention, backups, and file scope before removing anything. Do not edit active Docker-managed files directly.

In Kubernetes, follow node/kubelet and logging agent policies. If a node is already under `DiskPressure`, reduce pressure-inducing workloads, expand storage, or execute approved operational remediation.

### Step 7: Verify After Remediation

Re-check:

- Filesystem free bytes and inodes.
- Whether log rate has returned to baseline.
- Whether rotation creates new files and maintains the expected file count.
- Agent queues and dropped records.
- Whether any Pods or containers restarted or were evicted.
- Whether the backend is receiving complete logs.

Document the root cause and update capacity or alert policies to prevent recurrence.

## Practice Lab: Limiting and Monitoring Docker Logs

The goal is to run a test container that generates logs, configure rotation, inspect the log files, and verify limits are enforced.

### Step 1: Run a Log-Generating Container

    docker run -d \
      --name log-lab \
      alpine:3.20 \
      sh -c 'i=0; while true; do echo "log event $i"; i=$((i+1)); sleep 0.05; done'

The container emits logs steadily to stdout. This is a lab workload only and is not meant to model exact production log rates.

### Step 2: Observe Logs

    docker logs --tail 20 log-lab
    docker inspect --format '{{.HostConfig.LogConfig.Type}} {{.LogPath}}' log-lab

Note the logging driver and log file path if provided by the driver.

### Step 3: Recreate the Container with Explicit Rotation

Stop and remove the lab container:

    docker rm -f log-lab

Recreate with `json-file` rotation:

    docker run -d \
      --name log-lab \
      --log-driver=json-file \
      --log-opt max-size=1m \
      --log-opt max-file=3 \
      alpine:3.20 \
      sh -c 'i=0; while true; do echo "log event $i"; i=$((i+1)); sleep 0.01; done'

### Step 4: Monitor File Sizes and Counts

Retrieve the log path:

    docker inspect --format '{{.LogPath}}' log-lab

On a Linux host, use `du` and `ls` to observe the active file and rotated files. Do not open or modify internal log files with tools that might alter their content.

### Step 5: Verify Logs Remain Readable

    docker logs --tail 50 log-lab

Confirm the driver still serves logs through the Docker CLI. With other drivers, log readability via `docker logs` depends on the driver and dual logging cache configuration.

### Step 6: Stop the Lab and Clean Up

    docker rm -f log-lab

After removing the container, local logs may be cleaned up according to container lifecycle and driver behavior. Do not extrapolate exact production retention from this lab; verify against your running configuration and runtime version.

### Step 7: Try a Compose Configuration

Create `compose.yaml`:

    services:
      log-lab:
        image: alpine:3.20
        command: sh -c 'i=0; while true; do echo "compose log $i"; i=$((i+1)); sleep 0.05; done'
        logging:
          driver: "json-file"
          options:
            max-size: "1m"
            max-file: "3"

Run:

    docker compose up -d
    docker compose ps
    docker compose logs --tail 20 log-lab

Verify the effective logging configuration with `docker inspect` on the Compose-created container. When finished:

    docker compose down

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Docker automatically caps all logs | Drivers and options govern rotation; `json-file` can grow unbounded if unconfigured |
| `max-size` caps total host logs | It is a per-file/per-container limit; host total still depends on container count and workloads |
| `max-file` works independently of `max-size` | With `json-file`, `max-file` requires `max-size` to establish a rotation threshold |
| Editing `daemon.json` updates existing containers' drivers | Existing containers normally retain creation-time config; recreate to apply |
| Docker rotation manages `/var/log` files inside apps | Files written directly by the application need separate rotation |
| `local`, `json-file`, and `journald` share identical options | Each driver has its own options and retention mechanisms |
| Non-blocking never loses logs | A full buffer can cause new logs to be dropped |
| `docker logs` is a long-term archive | It is a runtime log-reading interface; long-term retention requires a separate backend |
| `kubectl logs --previous` views all rotated files | It views logs of the prior container instance if retained by the runtime |
| Local rotation replaces a logging agent | Rotation only bounds local storage; agents/backends provide centralization and retention |
| Free bytes mean files can definitely be created | Inodes can be exhausted before byte capacity runs out |
| Increasing `max-file` always fixes disk-full log issues | You must account for log rate, total containers, and filesystem capacity |

## Key Takeaways

Applications should log to stdout/stderr for runtime collection. Docker logging drivers control how logs are stored or shipped. For `json-file`, configure `max-size` and `max-file`; the `local` driver has its own built-in rotation; `journald` and remote drivers require managing retention in their respective systems. Changing daemon defaults does not automatically update existing containers, so inspect and recreate them when applying new options.

Rotation bounds local logs per container rather than setting a host-wide quota. Monitor filesystem capacity, inodes, log rate, rotation frequency, queues, and dropped records. In Kubernetes, kubelet rotates CRI container logs according to node settings; container logs also count toward ephemeral storage and can trigger `DiskPressure` or Pod eviction.

Centralized logs require separate retention, access controls, and data protection. When usage grows abnormally, locate the offending container or file, inspect driver/options, fix the root cause of excessive logging, reclaim space safely, and verify rotation and collectors afterward. Never edit runtime-managed log files directly, and do not treat rotation as a substitute for centralized observability.
