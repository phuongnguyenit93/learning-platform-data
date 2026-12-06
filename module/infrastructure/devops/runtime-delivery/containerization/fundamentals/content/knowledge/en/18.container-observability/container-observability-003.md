# Logging Drivers and Driver-Specific Log Retrieval Limits

Within the **Observing Operational State, Logs, and Traces** chapter, this lesson explains how Docker forwards a container's stdout and stderr output to a logging driver, how to choose where logs are stored or shipped, and why the ability to read logs back through Docker depends on the active driver. Operators must understand the difference between logs retained locally, logs sent to a centralized system, and logs that are not stored at all—so they can design retrieval, retention, rotation, and troubleshooting workflows accordingly.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Logging drivers are part of runtime delivery: they determine where container logs go, which tools can query them, how long they are kept, and what happens when a log backend is slow or unreachable.

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the flow of stdout/stderr from a container process to a logging driver.
- Distinguish the daemon's default logging driver from per-container driver configurations.
- Compare `json-file`, `local`, `journald`, and common remote logging drivers.
- Identify which drivers support reading logs via `docker logs`.
- Explain dual logging cache and the limitations of local caching.
- Configure drivers and log options using the Docker CLI, daemon configuration, and Compose.
- Design rotation, retention, and delivery modes suited to the workload.
- Distinguish blocking mode from non-blocking mode and the trade-offs when buffers fill.
- Query logs using Docker, the system journal, or centralized logging systems.
- Diagnose cases where a container runs normally yet `docker logs` returns no data.
- Prevent secret exposure through log options, labels, environment variables, or log messages.

## 1. The Log Flow of a Container

A Docker logging driver receives what the container's main process writes to stdout and stderr. The runtime forwards this data to the configured driver, which then stores it locally or ships it to another backend.

~~~mermaid
flowchart LR
    A["Application in container"] --> B["stdout / stderr"]
    B --> C["Container runtime / Docker Engine"]
    C --> D["Logging driver"]
    D --> E["Local storage"]
    D --> F["Host journal"]
    D --> G["Remote log backend"]
    E --> H["docker logs if driver supports readback"]
    F --> I["journalctl / system tools"]
    G --> J["UI / API / centralized query"]
~~~

Docker does not automatically collect arbitrary log files written by an application to the filesystem. If an application writes to `/var/log/app/app.log`, those contents do not automatically show up in `docker logs` simply because the file is inside the container. To collect them, the application can log to stdout/stderr, or a dedicated agent/sidecar can read the file and forward it.

The log pipeline can be constrained at multiple points:

- The application does not write output to stdout/stderr.
- The driver does not store logs or does not support readback via the Docker API.
- The remote backend is unavailable or rejects incoming records.
- A full buffer causes logs to be blocked or dropped depending on delivery mode.
- Rotation or retention has already removed older log segments.
- Access permissions or backend filters prevent operators from seeing records.
- The container has been deleted and local logs no longer exist.

Therefore, before troubleshooting with `docker logs`, identify which driver the container uses and where its logs are stored.

## 2. What Is a Logging Driver?

A logging driver is the Docker Engine component used to route container logs to a storage location or collection system. Drivers are configured at two levels:

1. **Daemon level:** sets the default driver for new containers managed by the daemon.
2. **Container level:** specifies a dedicated driver when creating a container; this overrides the daemon default.

Check the default driver reported by the daemon:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

This command shows the default logging driver of the daemon currently connected to the CLI. It does not guarantee every existing container uses that driver, because a container may have been created with an explicit override.

Check the driver of a specific container:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
~~~

View all stored log options:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

This configuration belongs to the created container. Changing the daemon default does not automatically switch the driver of running containers.

## 3. Common Logging Drivers

Docker supports multiple drivers. Exact driver names and capabilities depend on Engine version, platform, and installed plugins.

| Driver | Log Destination | Typical Retrieval Capability |
|---|---|---|
| `json-file` | JSON files managed by Docker on the host | Supports `docker logs` |
| `local` | Docker-managed optimized local storage format | Supports `docker logs` |
| `journald` | Systemd journal on Linux | Supports reading via Docker and querying with `journalctl` |
| `syslog` | Syslog daemon or syslog endpoint | Usually requires dual logging cache or querying the syslog backend |
| `fluentd` | Fluentd collector | Usually requires dual logging cache or querying the Fluentd backend |
| `gelf` | Graylog Extended Log Format endpoint | Query at the GELF receiver; `docker logs` depends on cache |
| `awslogs` | Amazon CloudWatch Logs | Query via CloudWatch; `docker logs` depends on cache |
| `splunk` | Splunk HTTP Event Collector | Query via Splunk; `docker logs` depends on cache |
| `gcplogs` | Google Cloud Logging | Query via Cloud Logging; `docker logs` depends on cache |
| `none` | No logs saved by a Docker logging driver | No logs available to read via Docker |

Additional remote drivers may exist in specific Docker Engine editions. Check documentation for your running Engine version and daemon configuration.

### Choosing a Driver Based on Where Logs Are Queried

- If `docker logs` must work directly, choose a driver that supports readback such as `json-file`, `local`, or `journald`.
- If your organization already has a centralized logging system, a remote driver can ship logs straight to the backend.
- If using a remote driver while still needing `docker logs` for host-level troubleshooting, check dual logging cache support.
- If container logs are unnecessary and another verified collection method is in place, `none` may be considered; understand that Docker will provide no container logs through this driver.

Do not select a driver based solely on its name or destination. Evaluate retention, searchability, authentication, encryption, throughput limits, and backend operational procedures.

## 4. `json-file`: Local JSON Logs

`json-file` is a widely used driver and often the default on Docker Engine unless the daemon is configured otherwise. Each record is stored in JSON format, typically including the log content, stream, and timestamp.

Advantages:

- Integrates directly with `docker logs`.
- Easy to use in development environments and single-host setups.
- Requires no external log collector to get started.
- Supports rotation by size and file count.

Limitations:

- Logs live on the host running the Docker daemon.
- Provides no centralized multi-host search out of the box.
- Without rotation configured, files can grow without bound.
- Internal files are managed by Docker; do not edit them directly.
- Deleting a container can erase local logs associated with that container.

Reading logs:

~~~bash
docker logs api
docker logs --tail 200 api
docker logs --since 15m api
docker logs --timestamps api
docker logs --follow api
~~~

Common options:

- `--tail`: limits output to the last N lines.
- `--since`: fetches logs after a timestamp or relative interval.
- `--until`: limits logs up to a timestamp.
- `--timestamps`: displays timestamps.
- `--follow` or `-f`: streams new logs as they arrive.
- `--details`: displays additional metadata if provided by the driver and configuration.

### Configuring Rotation for `json-file`

Do not allow log files to grow unbounded on production hosts. Example daemon configuration:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5",
    "compress": "true"
  }
}
~~~

Values inside `log-opts` in the daemon configuration must be written as strings. `max-size` limits the size of each log file before rotation; `max-file` limits the number of retained files; `compress` enables compression of rotated files if supported by the driver/version.

After updating daemon configuration, restart the Docker daemon so the new defaults take effect for containers created afterward. Existing containers do not automatically adopt the new settings; recreate them to apply the updated driver or options.

## 5. `local`: Optimized Local Storage Driver

`local` stores logs locally in a Docker-optimized format with rotation and compression designed to prevent unchecked disk growth. It is often a good choice when keeping logs on the host while continuing to use `docker logs`.

Example creating a container:

~~~bash
docker run -d \
  --name api-local \
  --log-driver local \
  nginx:alpine
~~~

Reading logs:

~~~bash
docker logs --tail 100 api-local
~~~

You can configure size limits with supported log options, for example:

~~~bash
docker run -d \
  --name api-local \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  nginx:alpine
~~~

The `local` driver is designed to store logs efficiently on the host, but logs remain local data. It does not ship logs to a centralized system and does not replace organizational backup or retention policies.

Do not directly access or modify internal files inside Docker's directories to look up logs. Use `docker logs` and supported APIs to avoid depending on internal storage layouts.

## 6. `journald`: Storing in the systemd Journal

The `journald` driver sends container logs to the systemd journal on a Linux host. This is useful when servers already use journald to aggregate system logs.

Create a container:

~~~bash
docker run -d \
  --name api-journal \
  --log-driver journald \
  nginx:alpine
~~~

Read via Docker:

~~~bash
docker logs api-journal
~~~

Query the journal on the host:

~~~bash
journalctl CONTAINER_NAME=api-journal
~~~

You can use the full container ID for more precise filtering:

~~~bash
journalctl CONTAINER_ID_FULL=<full-container-id>
~~~

Specific journal fields depend on the driver and version. Inspect all fields on a record using:

~~~bash
journalctl -o verbose CONTAINER_NAME=api-journal
~~~

Advantages:

- Logs are managed alongside the host's journal.
- Supports filtering by field, time range, unit, or container metadata.
- Uses existing systemd operational tooling.
- Can be combined with journald forwarding.

Limitations:

- Depends on Linux and the systemd journal.
- Retention depends on journald configuration, disk capacity, and host policy.
- Users need appropriate permissions to read the journal.
- Once a container is deleted, querying relies on records remaining in the journal and identifying fields.
- Do not assume every container environment runs systemd.

Reading logs with `journalctl` queries the journal backend rather than accessing private Docker log files.

## 7. Remote Logging Drivers: Shipping Logs Off the Host

Remote drivers ship logs to an external service or collector. Examples include syslog, Fluentd, GELF, AWS CloudWatch Logs, Splunk, and Google Cloud Logging.

~~~text
Container stdout/stderr
        |
        v
Docker logging driver
        |
        +---- network / socket ----> Log collector
                                     |
                                     +--> storage
                                     +--> index/search
                                     +--> alerts/dashboards
                                     +--> retention policy
~~~

Benefits:

- Logs can be centralized across multiple hosts.
- Querying and correlating events across multiple services is easier.
- The backend can provide retention, alerting, dashboards, and organizational access control.
- Logs can still be retained after a container is deleted if successfully delivered and stored by the backend.

Risks and limitations:

- The driver depends on connectivity to the collector or target service.
- Authentication, certificates, tokens, and IAM permissions must be configured properly.
- The backend may reject, throttle, or drop connections.
- Delivery mode determines whether the application blocks or drops logs when the driver falls behind.
- `docker logs` cannot necessarily read logs already shipped to the backend.
- Retention and search capabilities are governed by the backend, not Docker.

### Fluentd Example

~~~bash
docker run -d \
  --name api-fluentd \
  --log-driver fluentd \
  --log-opt fluentd-address=tcp://127.0.0.1:24224 \
  --log-opt tag=container.api \
  nginx:alpine
~~~

This example assumes the Fluentd collector is reachable at the configured address. If the collector runs in another container or host, use an address reachable from the appropriate network namespace and daemon context. Do not assume `127.0.0.1` refers to the same host across every Docker context.

### Syslog Example

~~~bash
docker run -d \
  --name api-syslog \
  --log-driver syslog \
  --log-opt syslog-address=tcp://logs.example.net:514 \
  --log-opt tag=api \
  nginx:alpine
~~~

The address, transport, TLS, and format must match the syslog receiver. Do not put credentials into tags or metadata.

### AWS CloudWatch Logs Example

~~~bash
docker run -d \
  --name api-cloudwatch \
  --log-driver awslogs \
  --log-opt awslogs-region=ap-southeast-1 \
  --log-opt awslogs-group=/containers/api \
  --log-opt awslogs-stream=api-instance-01 \
  nginx:alpine
~~~

This example illustrates basic parameters; the environment must configure appropriate credentials/IAM roles, permissions to create log groups if enabled, and region settings. Query logs in CloudWatch Logs. Never embed access keys in Dockerfiles, command lines, or log options.

### Splunk Example

~~~bash
docker run -d \
  --name api-splunk \
  --log-driver splunk \
  --log-opt splunk-url=https://splunk.example.net:8088 \
  --log-opt splunk-token=<hec-token> \
  nginx:alpine
~~~

The token in this example is a placeholder. In real operations, secrets must be supplied via an appropriate secret-protection mechanism. Never commit tokens to Compose files or shared scripts. Verify TLS, token permissions, and allowed indexes/sources.

## 8. Why `docker logs` May Fail to Read Logs

`docker logs` requires the Docker Engine to read logs via the logging driver or a local cache. Some drivers support log readback; other remote drivers only ship data to a backend and do not provide direct readback through the Docker API.

Example scenarios:

- Container uses `json-file`: `docker logs` reads local logs.
- Container uses `local`: `docker logs` reads local logs.
- Container uses `journald`: readable via Docker and directly queryable via `journalctl`.
- Container uses a remote driver: `docker logs` availability depends on driver readback support or dual logging cache.
- Container uses `none`: no logs are available via the Docker logging driver.

When running:

~~~bash
docker logs api
~~~

If you see an error stating the driver does not support reading or no logs are returned, that does not necessarily mean the application is not logging. The logs may reside in the remote backend.

Inspect the driver first:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api
~~~

Then query the corresponding backend or check the dual logging cache if enabled in the environment.

### `docker compose logs` Has the Same Limitation

`docker compose logs` relies on the container log reading capability provided by the Docker Engine. It does not magically turn a remote driver without readback support into a readable driver.

~~~bash
docker compose logs api
docker compose logs --tail 200 --follow api
~~~

If the driver does not expose logs through the Docker API and no cache is present, query the external logging system. Using Compose does not alter driver limitations.

### `docker service logs`

In Docker Swarm, `docker service logs` also depends on driver log-reading support and logging configuration. When tasks use a remote driver, check the log backend or cache instead of assuming the CLI can query every driver.

## 9. Dual Logging Cache

Dual logging cache is a mechanism where Docker maintains a local cache of logs so Docker commands can read logs back even when the primary driver ships logs to a backend that does not support readback.

~~~mermaid
flowchart TD
    A["stdout / stderr"] --> B["Docker logging pipeline"]
    B --> C["Remote logging driver"]
    C --> D["Remote backend"]
    B --> E["Local dual logging cache"]
    E --> F["docker logs"]
~~~

The cache facilitates local retrieval near the host, but it does not replace the primary backend. Understand its limits:

- The cache has finite size and evicts older logs.
- Cached logs do not necessarily retain the entire history stored in the backend.
- The cache can be lost when the container or local data is deleted.
- The cache does not guarantee the remote backend successfully received every record.
- Enabling, disabling, and configuring the cache depend on the Docker Engine version and driver.

If the remote backend is the system of record, query the backend for complete history per the retention policy. `docker logs` should only be treated as a convenient window into the cached portion still held by the Engine.

Some drivers and versions support cache-related log options such as:

- `cache-disabled`
- `cache-max-size`
- `cache-max-file`
- `cache-compress`

Option names and defaults must be verified against documentation for your running Engine version. Do not copy assumed values from one host to another environment without checking.

## 10. Delivery Mode: Blocking and Non-Blocking

The logging pipeline must handle cases where an application writes logs faster than the driver or backend can accept them.

### Blocking Mode

Blocking is the common default mode. When the driver cannot accept data, write operations from the container process can block until the pipeline resumes accepting data.

Advantages:

- Reduces the risk of losing logs due to buffer overflow on normal write paths.
- Backpressure propagates back to the logging process.

Limitations:

- If the backend slows down or loses connectivity, the application can stall while writing to stdout/stderr.
- High log volume can degrade application latency or throughput.
- An outage in the logging system can impact the workload itself.

### Non-Blocking Mode

Non-blocking mode uses an in-memory buffer between the application and the logging driver. When the buffer fills, new logs can be dropped to avoid blocking the application.

Example:

~~~bash
docker run -d \
  --name api-nonblocking \
  --log-driver json-file \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  nginx:alpine
~~~

Advantages:

- Reduces the likelihood of the application stalling due to a slow logging backend.
- Can suit latency-sensitive services that can tolerate partial log loss.

Limitations:

- When the buffer fills, some logs may be dropped.
- Dropped logs can leave missing evidence during incident investigations.
- An in-memory buffer is not a durable queue.

Choose the mode based on application goals. For audit events or compliance-sensitive logs, design an appropriately guaranteed delivery and storage path; non-blocking mode may not satisfy requirements without additional safeguards.

## 11. Configuring the Logging Driver at the Daemon Level

The Docker daemon can set a default logging driver in its daemon configuration, commonly `/etc/docker/daemon.json` on standard Linux Engine installations. The path may vary depending on installation method and platform.

Example:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "20m",
    "max-file": "5"
  }
}
~~~

Operational steps:

1. Identify the correct daemon and its configuration file.
2. Validate JSON syntax and existing keys.
3. Update `log-driver` and `log-opts`.
4. Validate the configuration before restarting if the environment provides a check tool.
5. Restart the daemon following host procedures.
6. Create a new test container.
7. Verify the driver with `docker inspect` and retrieval with `docker logs`.
8. Plan controlled recreation of workloads that need the new configuration.

Daemon configuration only sets the default for new containers that do not specify an override. Existing containers keep the logging configuration recorded at creation time. Do not modify a production daemon without evaluating restart impact and service recovery procedures.

## 12. Configuring Per-Container via the Docker CLI

Select a driver when creating a container:

~~~bash
docker run -d \
  --name api-json \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:alpine
~~~

Inspect the configuration:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api-json
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api-json
~~~

The driver and log options are bound to the container at creation time. Docker does not provide a simple live update operation to swap the logging driver of a running container. Typically, you must recreate the container with the new configuration.

For stateful containers or containers with volumes, ensure mounts and data are preserved during recreation. Never delete volumes just to change a logging driver.

## 13. Declaring Logging in Docker Compose

Compose supports the `logging` section at the service level:

~~~yaml
services:
  api:
    image: nginx:alpine
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Remote driver example:

~~~yaml
services:
  api:
    image: nginx:alpine
    logging:
      driver: fluentd
      options:
        fluentd-address: "tcp://logs.example.net:24224"
        tag: "container.api"
~~~

Values under `options` should be written as strings. Do not store tokens or passwords directly in committed Compose files. Use secret mechanisms and proper runtime configuration if the driver requires credentials.

Validate the merged Compose configuration:

~~~bash
docker compose config
~~~

Recreate the service to apply changes:

~~~bash
docker compose up -d --force-recreate api
~~~

Verify:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' "$(docker compose ps -q api)"
docker compose logs --tail 100 api
~~~

If the service uses a remote driver without readback support, `docker compose logs` still may not return complete logs. Query the backend or dual logging cache depending on configuration.

## 14. Rotation and Retention Are Not the Same

Rotation limits the volume of logs stored in a specific local location, typically by splitting files by size and count. Retention is the policy governing how long logs are kept based on time or business requirements in the storage system.

Example `json-file` configuration:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "4"
  }
}
~~~

This configuration limits file count per driver options, but it is not a day-based retention policy. If log volume fluctuates with traffic, actual retention duration will vary.

With a remote backend, retention is configured at the receiving system. The Docker driver may keep shipping logs continuously, yet the backend may still:

- Expire logs according to retention.
- Enforce ingest size or rate limits.
- Apply sampling or filtering.
- Reject logs due to quotas or permissions.
- Store logs in a different index/stream than the one operators are querying.

Align responsibilities clearly: Docker manages log shipping and local caching per the driver; the backend manages indexing, retention, and centralized querying.

## 15. Metadata, Labels, and Environment Variables in Logs

Some logging drivers allow attaching container labels or environment variables to log metadata. Example:

~~~bash
docker run -d \
  --name api \
  --log-driver json-file \
  --log-opt labels=service,environment \
  --log-opt env=REGION \
  --label service=orders \
  --label environment=production \
  -e REGION=ap-southeast-1 \
  nginx:alpine
~~~

Metadata helps filter logs by service, environment, or region. However, never put secrets into labels or environment variables selected for log attachment.

Control the following:

- Attach only non-sensitive labels.
- Never place passwords, tokens, private keys, or personal data in metadata.
- Use an explicit allowlist instead of collecting the entire environment.
- Define who is authorized to query and export logs.
- Avoid letting metadata cause excessive cardinality in the logging system.

Logs are often shared more broadly than raw application data; treat log metadata as information accessible to multiple operations teams.

## 16. `docker logs` Reads stdout/stderr Only, Not Arbitrary Log Files

If an application writes logs to an internal file, Docker logging drivers do not automatically watch that file. There are several ways to handle this:

### Have the Application Log to stdout/stderr

This is usually the simplest option in containers. Applications can use a console appender or configure their logging framework to write to standard output/error.

### Use an Agent or Sidecar

An agent can read log files mounted via a volume and ship them to a backend. You must manage checkpoints, rotation, file permissions, duplicates, and backpressure. Do not grant an agent access to the entire host filesystem when only one directory is needed.

### Use a Process Supervisor

If a container runs multiple processes, a supervisor can manage stdout/stderr for each process. However, ensure signal handling and exit statuses are still propagated properly.

Do not simply symlink a log file to `/dev/stdout` or `/dev/stderr` without verifying the application, file permissions, and rotation behavior. Some loggers open files in ways that retain the old file descriptor after rotation.

## 17. Container Logs Differ from Docker Daemon Logs

Two distinct log layers are frequently confused:

- **Container application logs:** content written by the application to stdout/stderr and handled by the logging driver.
- **Docker daemon logs:** operational logs of `dockerd`, such as image pull errors, networking, volumes, runtime, or daemon issues.

`docker logs <container>` queries container logs, not `dockerd` logs.

On Linux systems using systemd, daemon logs can typically be viewed with:

~~~bash
journalctl -u docker.service
~~~

On other platforms, daemon log locations and tools differ. Docker Desktop has separate logging mechanisms for its desktop/VM components. When a container fails to start or a logging driver cannot connect, inspect both daemon logs and backend logs.

## 18. Retrieval Limits by Driver

| Driver | Primary Query Tool | Key Limitations |
|---|---|---|
| `json-file` | `docker logs` | Only logs still in files within retention/rotation |
| `local` | `docker logs` | Local logs only; rotation caps history |
| `journald` | `docker logs`, `journalctl` | Depends on journal retention and read permissions |
| `syslog` | Syslog query tool | `docker logs` depends on dual logging cache |
| `fluentd` | Fluentd backend/query UI | Requires collector receiving/storing logs; `docker logs` depends on cache |
| `gelf` | Graylog or GELF receiver | Query at backend; depends on network/receiver |
| `awslogs` | CloudWatch Logs | IAM, region, group/stream, and retention |
| `splunk` | Splunk search | HEC token, index, ingestion, and retention |
| `gcplogs` | Google Cloud Logging | IAM, project/resource, and retention |
| `none` | None | No logs retained via Docker logging driver |

Actual retrieval capability also depends on Engine version, dual logging cache, backend health, user permissions, and retention configuration. When writing runbooks, specify the exact query commands corresponding to the active driver rather than vaguely writing "check `docker logs`".

## 19. Diagnostic Workflow When Logs Are Missing

~~~mermaid
flowchart TD
    A["No logs visible"] --> B["Does app write to stdout/stderr?"]
    B -->|No| C["Check app logger / log files"]
    B -->|Yes| D["Identify container logging driver"]
    D --> E{"Does driver support readback?"}
    E -->|Yes| F["Check docker logs and retention"]
    E -->|No| G["Check dual logging cache"]
    G --> H["Query remote backend"]
    F --> I["Check rotation, permissions, and time window"]
    H --> J["Check network, auth, quota, collector"]
    C --> K["Switch to stdout/stderr or agent"]
    I --> L["Cross-check daemon/backend logs"]
    J --> L
    K --> L
~~~

Investigation sequence:

1. Confirm the exact container and active Docker context.
2. Check whether the application writes logs to stdout/stderr.
3. Inspect the logging driver and log options with `docker inspect`.
4. Run `docker logs --tail 50` against the container.
5. If the driver does not support readback, query the remote backend.
6. Check the dual logging cache if configured.
7. Verify time ranges, filters, streams, indexes, groups, and retention.
8. Inspect the collector, network, DNS, TLS, tokens, and IAM permissions.
9. Check daemon logs for driver or connection errors.
10. Determine whether logs were dropped due to non-blocking buffers or quotas.

### Common Symptoms and Causes

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `docker logs` reports driver does not support reading | Remote driver lacks readback and no suitable cache exists | Query backend; check dual logging |
| `docker logs` is empty | App not writing stdout/stderr, wrong filter, or logs rotated | Check app logging, `inspect`, and backend |
| Only very recent logs appear | Rotation or cache history limits | Check `max-size`/`max-file` and backend retention |
| Logs arrive late at backend | Collector/network/backend overloaded | Check queues, latency, retries, and quotas |
| Application stalls when logging | Blocking mode and driver cannot keep up | Check backend health and delivery mode |
| Missing individual lines | Non-blocking buffer full or backend drops | Check buffers, metrics, and collector |
| Cannot read journal | Missing permissions or journal retention purged records | Check groups/policies and journal configuration |
| New container uses different driver than old one | Old container retained creation-time config | Inspect each container and recreate cleanly |

## 20. Protecting Data and Availability of the Logging Pipeline

Logs can contain sensitive data such as tokens, emails, queries, request bodies, session identifiers, or personal information. Choosing a good driver does not replace careful log content design and access controls.

Principles:

- Never write passwords, tokens, private keys, or credentials into logs.
- Mask or redact personal and payment data according to policy.
- Enforce TLS and authentication when shipping logs over a network.
- Grant backend permissions based on role and need-to-know.
- Limit retention according to purpose and compliance rules.
- Audit queries and exports of sensitive logs.
- Monitor ingestion errors, drops, retries, and quotas.
- Design fallback behavior when a collector loses connectivity.
- Use rotation to keep logs from filling host disks.
- Do not grant unnecessary users direct access to Docker's internal log directories.

The logging pipeline is also an operational dependency. If a logging driver blocks the application, a backend outage can degrade the service. If non-blocking mode drops logs, incidents become harder to investigate. Test behavior when the collector stops, the network slows down, quotas fill up, and disks approach capacity.

## 21. Driver Selection Examples for Three Environments

### Single Developer Workstation

A `local` or `json-file` setup with rotation lets developers inspect logs quickly with `docker logs`. Logs do not need long-term centralization, but size limits are still needed to conserve disk space.

~~~bash
docker run -d \
  --name dev-api \
  --log-driver local \
  nginx:alpine
~~~

### Linux Host Using systemd

If the organization manages host logs through journald, the `journald` driver routes container logs into the same query system:

~~~bash
docker run -d \
  --name system-api \
  --log-driver journald \
  nginx:alpine
~~~

Runbooks should specify the fields used to filter containers and who has permission to read the journal.

### Multi-Host Production

A remote driver or centralized agent/collector can ship logs to a platform offering indexing, alerts, and retention. Verify delivery mode, dual logging cache, authentication, network policies, quotas, and how to query logs once a Docker host no longer exists.

Do not rely on local caches as long-term storage. The backend must have retention and backups aligned with operational requirements.

## 22. Checklist Before Selecting a Logging Driver

- [ ] Verify whether the application logs to stdout/stderr or to files.
- [ ] Confirm the daemon's default logging driver.
- [ ] Check the actual driver configured on each container.
- [ ] Choose log storage based on query needs and retention policies.
- [ ] Verify whether the driver supports `docker logs` or requires dual logging cache.
- [ ] Document alternative query tools for remote drivers.
- [ ] Configure rotation for local logs.
- [ ] Define retention in the remote backend.
- [ ] Choose blocking or non-blocking according to latency and log-completeness requirements.
- [ ] Test behavior when the collector, network, or backend fails.
- [ ] Protect credentials, TLS, and backend access permissions.
- [ ] Never attach secrets to labels or environment metadata.
- [ ] Check whether new settings require container recreation or a daemon restart.
- [ ] Monitor ingest errors, dropped logs, buffers, and disk usage.
- [ ] Separate container log runbooks from daemon log runbooks.
- [ ] Test log retrieval after a container is recreated or deleted.

## Common Misconceptions

### `docker logs` can always read every logging driver

Not every driver supports readback via the Docker API. Remote drivers may require dual logging cache; otherwise, query the backend directly.

### `docker compose logs` can bypass driver limitations

Compose invokes the log-reading capability provided by the Docker Engine. It cannot create readback support for a driver that lacks it.

### Changing the default `log-driver` updates all existing containers

Existing containers retain their original logging configuration. New daemon defaults apply only to containers created afterward; older containers usually must be recreated to switch.

### Docker automatically collects all log files inside a container

Docker logging drivers receive stdout/stderr. Log files inside the filesystem require the application to log to console or an agent configured to collect them.

### Remote logging means logs are durably stored

The driver may transmit logs, yet the backend can still reject, drop, throttle, or expire them per retention rules. Monitor ingestion and verify records in the backend.

### Non-blocking mode never loses logs

When the buffer fills, non-blocking mode can drop new logs to avoid stalling the application. Weigh audit requirements and tolerance for data loss.

### Blocking mode is always safer

Blocking reduces buffer-overflow drops, but can slow down the application if the driver or backend falls behind. Trade-offs must be tested.

### Rotation and retention are the same thing

Rotation manages local files; retention is typically a policy in the storage system. The two mechanisms have distinct scopes and purposes.

### Local logs can be read directly from Docker's internal files

Internal files are managed by Docker. Use `docker logs` or supported backend tools, and never edit internal storage files directly.

### `dockerd` logs are inside `docker logs`

`docker logs` reads container logs. Daemon logs must be queried via the system journal or platform logging mechanisms.

## Self-Check

1. Where does a logging driver receive data from inside a container?
2. Why do logs written to a file inside a container not automatically appear in `docker logs`?
3. How does the daemon's default logging driver differ from a container-specific driver?
4. How do `json-file` and `local` differ in storage format and rotation?
5. Where does `journald` store logs, and which tool can query them?
6. Why can a remote logging driver prevent `docker logs` from reading logs?
7. What does dual logging cache help with, and what can it not replace?
8. How do blocking and non-blocking modes behave differently when the backend is slow?
9. Why is configuring rotation necessary for local logs?
10. How are Docker Compose logging options declared?
11. When changing `log-driver` on the daemon, do existing containers switch automatically?
12. How do you investigate a case where the application writes logs yet `docker logs` is empty?
13. Which types of data must be protected in log metadata and log messages?
14. Choose a logging driver for a development host, a Linux host using journald, and a multi-host production cluster; describe how logs are queried in each case.

By understanding logging drivers, readback support, caching, delivery modes, and retention, learners can select the right log path, know exactly where to query, and catch observability gaps early across the container lifecycle.
