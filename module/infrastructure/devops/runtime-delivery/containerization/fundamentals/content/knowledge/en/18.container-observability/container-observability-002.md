# Collecting stdout or stderr with docker logs

A container typically runs one main process. When that process writes information to standard output (stdout) or standard error (stderr), Docker can capture these lines through a logging driver so operators can view them with `docker logs`. This approach lets applications send logs to standard streams instead of managing log files inside the container's filesystem.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study container lifecycle, runtime, images, and how to observe running applications. This lesson focuses on the path of stdout/stderr, how to use `docker logs`, the role of logging drivers, storage limits, and how to troubleshoot when logs do not appear as expected.

## 1. What Are stdout and stderr?

A process on Unix/Linux typically has three standard file descriptors:

| File Descriptor | Name | Purpose |
|---|---|---|
| 0 | stdin | Input data |
| 1 | stdout | Normal output or informational messages |
| 2 | stderr | Error messages, warnings, and diagnostics |

Applications can write operational logs to stdout and errors to stderr. The Docker Engine captures both streams from the process inside the container and passes the log records to the configured logging driver.

Application example:

~~~python
import sys

print("server started", flush=True)
print("database connection failed", file=sys.stderr, flush=True)
~~~

When running in a container, both lines can be viewed with:

~~~bash
docker logs api
~~~

The `docker logs` command displays the stdout and stderr contents provided by the logging driver. The CLI usually presents them together in the same output in the order received; there is no universal flag to filter exclusively for stdout or exclusively for stderr.

Separating the streams is still useful: logging drivers store stream metadata, and log collection systems can use the `stream` field for classification if the backend preserves that metadata. If you need to distinguish log levels such as INFO, WARN, and ERROR, the application should emit structured logs with an explicit `level` field rather than relying solely on stdout/stderr.

## 2. Log Path in a Container

General model:

~~~mermaid
flowchart LR
    A[Application in container] --> B[stdout / stderr]
    B --> C[Docker Engine]
    C --> D[Logging driver]
    D --> E[Log storage or backend]
    E --> F[docker logs or observability system]
~~~

Steps:

1. The application writes bytes to stdout or stderr.
2. Runtime/container plumbing forwards the process streams to the Docker Engine.
3. The Engine attaches metadata such as timestamp and stream, then sends records to the logging driver.
4. The driver stores logs locally or forwards them to a backend such as journald, syslog, Fluentd, or an external logging service.
5. `docker logs` reads the logs back if the driver and configuration support readback.

Docker does not interpret the content written by the application. If the application emits plain strings without timestamps, levels, or request IDs, operators have less context during investigations.

## 3. Why Containerized Applications Should Log to stdout/stderr

The container model generally treats a container as a unit running a single process or workload with a clear lifecycle. Sending logs to stdout/stderr offers several benefits:

- Logs follow the container lifecycle without depending on managing files in the writable layer.
- Logs can be viewed using the Docker CLI without opening a shell inside the container.
- The logging driver can forward logs to a centralized backend.
- The application does not need to rotate log files itself when the platform handles it.
- New containers can replace old ones while keeping the log collection workflow consistent.
- CI, staging, and production can share the same log collection mechanism.

Applications should log directly to stdout/stderr or configure their logging framework to write to those streams. Avoid writing logs solely to a file inside the container and expecting `docker logs` to read that file automatically.

## 4. Running a Container and Viewing Basic Logs

Create an example container:

~~~bash
docker run -d --name log-demo alpine:3.20 \
  sh -c 'i=0; while [ "$i" -lt 5 ]; do echo "info event=$i"; echo "warning event=$i" >&2; i=$((i+1)); sleep 2; done'
~~~

View logs:

~~~bash
docker logs log-demo
~~~

The container may have already exited once the loop finishes. Docker still allows reading logs from a stopped container as long as the container object and its logs still exist.

Check status:

~~~bash
docker ps -a --filter name=log-demo
~~~

Remove the container after practicing:

~~~bash
docker rm log-demo
~~~

Once the container is removed, `docker logs` can no longer read logs via that container. If long-term storage is needed, logs must be forwarded to a backend with appropriate retention before removing the container.

## 5. Common `docker logs` Options

| Option | Function |
|---|---|
| `-f`, `--follow` | Continue streaming new logs |
| `--tail N` | Show only the last N lines |
| `--since` | Fetch logs from a specific timestamp or relative duration |
| `--until` | Limit logs up to a specific timestamp |
| `-t`, `--timestamps` | Add timestamps provided by Docker |
| `--details` | Display extra metadata if provided by the logging driver |

View the last 100 lines:

~~~bash
docker logs --tail 100 api
~~~

Follow new logs:

~~~bash
docker logs --follow api
~~~

Follow logs while preloading only the last 50 lines:

~~~bash
docker logs --follow --tail 50 api
~~~

View logs from the last 15 minutes with timestamps:

~~~bash
docker logs --since 15m --timestamps api
~~~

Restrict to a specific time window:

~~~bash
docker logs \
  --since "2026-12-01T08:00:00" \
  --until "2026-12-01T08:30:00" \
  --timestamps api
~~~

`--since` and `--until` accept relative durations or Docker-supported timestamp formats such as RFC3339. When correlating logs across multiple hosts, pay attention to time zones and clock synchronization.

## 6. Viewing Logs by Container, Service, and Project

`docker logs` accepts a container name or container ID:

~~~bash
docker logs payments-api-1
~~~

With Docker Compose, you can view logs by service:

~~~bash
docker compose logs api
docker compose logs --follow --tail 100 api
~~~

If a service has multiple replicas, `docker compose logs api` may interleave logs from all containers belonging to that service. When you need to isolate a single replica, list the containers:

~~~bash
docker compose ps api
~~~

Then run `docker logs` against the specific container ID or name. This is useful when only one replica is failing or a single instance is restarting repeatedly.

In Swarm or Kubernetes environments, log retrieval depends on the runtime, node, and orchestrator. Do not assume Compose or Docker CLI commands on one host automatically query logs across every node in a cluster.

## 7. Timestamps and Metadata

Add timestamps:

~~~bash
docker logs --timestamps api
~~~

Timestamps provided by Docker show when the log line was received at the container logging layer. The application may also emit its own timestamp inside the log payload. The two timestamps can differ due to buffering, time zones, clock skew, or asynchronous processing.

If the logging driver is configured to attach metadata such as labels or environment attributes, `--details` can display that metadata:

~~~bash
docker logs --details api
~~~

Enable only truly necessary metadata. Do not place secrets, tokens, or sensitive data into labels or environment variables merely for convenient log filtering.

## 8. Distinguishing stdout/stderr When Viewing Logs

Docker identifies the source stream of each record. However, `docker logs` typically prints both streams to the same terminal and lacks a universal CLI option to fetch only stdout or only stderr.

When clearer categorization is needed:

- Write structured JSON logs with `level`, `message`, `timestamp`, `service`, and `request_id` fields.
- Preserve stream metadata if supported by the logging driver and backend.
- Use a log collector capable of separating stdout and stderr.
- Avoid enabling a TTY if you need to keep stream metadata separate.

When running a container with a TTY—for example, `docker run -t` or Compose `tty: true`—stdout and stderr can be merged into a single terminal stream. As a result, stream boundaries may no longer be preserved for classification the way they are without a TTY.

In normal server environments, do not enable `-t` or `tty: true` just for log formatting. Only allocate a TTY for workloads that genuinely require an interactive terminal.

## 9. What If the Application Writes Logs to a File?

Suppose an application writes logs to:

~~~text
/var/log/app/application.log
~~~

The following command will not automatically read that file:

~~~bash
docker logs api
~~~

`docker logs` pulls from the stdout/stderr streams collected by the logging driver; it does not scan the container filesystem for `.log` files.

Options for handling this:

1. Configure the application to log to stdout/stderr.
2. Use an agent or collector to read the log file and ship it to a backend.
3. Use an appropriate helper process to forward the log file to stdout/stderr if the architecture requires it.

Do not run `tail -f` as the main process merely to keep a container alive if the actual application has exited. If forwarding a file is unavoidable, properly handle log rotation, file renames, permissions, and shutdown signals.

Example shell entrypoint forwarding application output:

~~~sh
#!/bin/sh
set -eu
exec /app/server
~~~

`exec` replaces the shell with the application process, making it PID 1 in the container and connecting stdout/stderr directly to the runtime. If output is redirected to a file—such as `/app/server > /var/log/app.log 2>&1`—logs will not appear in `docker logs` unless another component forwards them.

## 10. What Is a Logging Driver?

A logging driver determines how Docker handles container logs. A driver can store logs locally or ship them to another system.

Common drivers:

| Driver | Characteristics |
|---|---|
| `json-file` | Stores logs locally as JSON; common default on Docker Engine unless changed |
| `local` | Stores logs locally in a Docker-optimized format with default rotation to limit disk usage |
| `journald` | Sends logs to the systemd journal |
| `syslog` | Sends logs to a syslog daemon or server |
| `fluentd` | Forwards logs to Fluentd |
| `gelf` | Sends logs in GELF format to a supported receiver |
| `awslogs` | Sends logs to Amazon CloudWatch Logs |
| `splunk` | Sends logs to the Splunk HTTP Event Collector |
| `none` | Does not store logs via a Docker logging driver |

Available drivers and features depend on the Docker Engine version and platform. Drivers are configured at the daemon level or overridden per container.

## 11. Checking the Active Logging Driver

Check the Docker daemon's default driver:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

Check the driver for a specific container:

~~~bash
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
~~~

View both the driver and options:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' api
~~~

A container may use a different driver than the daemon default if `--log-driver` or Compose `logging:` was specified at creation time. Changing the daemon default does not automatically change the logging driver of existing containers.

## 12. Configuring `json-file` and Limiting Size

The `json-file` driver stores log records locally in JSON format. Without rotation configured, logs can grow indefinitely over time and fill the disk.

Example of creating a container with log file limits:

~~~bash
docker run -d --name api \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  example/api:1.0
~~~

In this example:

- `max-size=10m`: limits the size of each log file according to the driver option.
- `max-file=3`: retains at most three files via rotation.

`log-opt` values are typically passed as strings. Exact rotation and compression behavior depends on the driver and Engine version; check the corresponding Docker documentation.

You can set daemon defaults in `/etc/docker/daemon.json` on Linux Engine:

~~~json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
~~~

After modifying daemon configuration, apply it according to your host management workflow. New default logging settings apply only to containers created after the configuration takes effect; existing containers must be recreated to use the new driver or options.

Do not edit JSON log files directly inside Docker's internal directory while the daemon manages them. Use the Docker CLI and driver configuration to manage logs.

## 13. The `local` Driver and Rotation

The `local` driver is designed to store logs locally with high efficiency and rotates by default. You can configure the size and file count:

~~~bash
docker run -d --name api \
  --log-driver local \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  example/api:1.0
~~~

The `local` driver is generally a solid choice when local logs are needed and you want built-in rotation without configuring many options. Still, set retention appropriate to host disk capacity and investigation needs.

Do not treat local logs as long-term storage. When a container is deleted, associated local logs may be removed with the container's resources. For audit or long-term retention requirements, ship logs to a centralized backend.

## 14. Journald and Remote Logging Drivers

If using journald:

~~~bash
docker run -d --name api \
  --log-driver journald \
  example/api:1.0
~~~

Logs can be queried with systemd tools, for example:

~~~bash
sudo journalctl CONTAINER_NAME=api
~~~

Journal field names depend on the driver version and configuration; you may need to filter by container ID or actual metadata. Verify using `journalctl` on the host instead of assuming all labels are identical.

With remote drivers such as Fluentd, Syslog, or CloudWatch, Docker ships logs to the target backend. Verify:

- Whether the backend is available when the container starts.
- Network connectivity, TLS, authentication, and log-sending permissions.
- Buffering and retry behavior when the backend is interrupted.
- Retention policies, indexes, partitions, and storage costs.
- Container/service metadata attached to records.

Some remote logging drivers can use a dual logging cache to keep a local copy for `docker logs`. If the cache is disabled, the driver does not support readback, or the cache has expired, `docker logs` may not return the expected logs. In that case, querying the logging backend is the primary source.

## 15. Blocking and Non-blocking Delivery

When a logging driver ships logs to a remote backend, the application may produce logs faster than the backend can receive them. Blocking mode can stall the application when the logging pipeline backs up.

Docker supports non-blocking mode with a bounded buffer:

~~~bash
docker run -d --name api \
  --log-driver fluentd \
  --log-opt mode=non-blocking \
  --log-opt max-buffer-size=4m \
  example/api:1.0
~~~

In non-blocking mode, the application is less likely to be blocked by log delivery, but when the buffer fills up, new logs may be dropped. This is a trade-off between application availability and log completeness.

Choose the mode based on requirements:

- Blocking fits when preventing log loss from buffer overflow is prioritized and some application slowdown from a slow backend is acceptable.
- Non-blocking fits when keeping the application responsive during temporary backend congestion is prioritized, while accepting the risk of dropped logs if the buffer fills.

Do not configure non-blocking and assume logs are always preserved. Monitor backend health, buffer/drop metrics if exposed by the driver, and alert when the logging pipeline is disrupted.

## 16. Configuring Logging in Docker Compose

Compose declares the driver and options per service:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "5"
~~~

Option values are typically declared as strings. Inspect the configuration after variable interpolation:

~~~bash
docker compose config
~~~

Apply a new logging configuration by recreating the service container:

~~~bash
docker compose up -d --force-recreate api
~~~

Simply restarting an existing container does not necessarily change the logging driver or options attached at creation time. Verify afterward:

~~~bash
docker compose ps
docker inspect --format '{{json .HostConfig.LogConfig}}' "$(docker compose ps -q api)"
~~~

If a service has multiple replicas, verify each container instance after rollout.

## 17. Structured Logging and Correlation IDs

Free-form plain-text logs are easy to read during simple debugging, but hard to query across many services. Structured logging records each event as JSON with consistent fields.

Example:

~~~json
{
  "timestamp": "2026-12-01T08:15:30.123Z",
  "level": "ERROR",
  "service": "payments-api",
  "request_id": "req-7f31",
  "message": "database connection failed",
  "error_code": "DB_CONNECT_TIMEOUT"
}
~~~

The application writes this JSON to stdout. The logging driver collects the record; a centralized log system can parse the JSON to filter by service, level, request ID, or error code.

Useful fields:

- `timestamp`: when the application generated the event.
- `level`: DEBUG, INFO, WARN, ERROR, or equivalent.
- `service`: component name.
- `environment`: dev, staging, production.
- `request_id` or `trace_id`: correlates logs across multiple services.
- `message`: concise description.
- `error_code`: stable error code for classification.

Do not log passwords, access tokens, private keys, session cookies, or unnecessary personal data. When investigating a request, use a correlation ID rather than dumping sensitive payloads into logs.

## 18. Multiline Logs and Stack Traces

Stack traces often span multiple lines. Depending on the driver and collector, each newline may be recorded as a separate log entry. This can split stack traces during searching or display.

To keep events intact:

- Use structured logging with the stack trace inside a single JSON field with escaped newlines.
- Use the collector's multiline parser if supported by the backend.
- Attach a request ID or event ID to reassemble related lines.
- Do not rely on consecutive terminal display lines to assume records belong to one event.

If the application emits one JSON event per line (JSON Lines), collectors usually parse it more reliably than multiline pretty-printed JSON.

## 19. Log Security and Privacy

Logs contain operational information but can inadvertently carry sensitive data:

- Authorization headers, API keys, or tokens.
- Passwords inside connection strings.
- Email addresses, phone numbers, or customer data.
- SQL queries containing input parameters.
- Internal paths and infrastructure metadata.

Apply these principles:

1. Redact secrets before writing logs.
2. Log only data needed for operations and investigation.
3. Restrict log read permissions on hosts and backends.
4. Encrypt transport to remote logging systems.
5. Set retention according to legal and operational requirements.
6. Audit access and changes to logging configurations.
7. Do not place secrets into labels or environment metadata just for search convenience.

Logs are data that can be modified, lost, or truncated by retention policies. If you need a tamper-evident audit trail, use a dedicated audit system with appropriate access controls, integrity protections, and retention.

## 20. Troubleshooting When `docker logs` Shows Nothing

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No output | Application is not writing to stdout/stderr | Check the logger and process command |
| Logs are in a file | Application redirects output or uses a file appender | Check logging config and mounts |
| Only partial logs appear | `--tail`, time filter, or rotation | Remove filters; check driver and retention |
| Logs stop mid-stream | Container stopped, app stopped logging, or backend stalled | Check `docker inspect`, events, and backend |
| Remote driver active but `docker logs` is empty | No dual logging cache or cache expired | Query the logging backend |
| Output does not separate stdout/stderr | TTY merged streams or CLI displays both together | Check TTY setting and backend metadata |
| Logs dropped under high load | Non-blocking buffer full or collector dropped records | Check buffer/drop metrics and backend |
| Host disk full | Missing rotation or unsuitable retention | Check log driver, disk usage, and rotation policy |
| Stack traces split across records | Each newline recorded separately | Use JSON Lines or a multiline parser |
| No logs remain after removing container | Local logs deleted with container | Use a remote backend with independent retention |

Diagnostic commands:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' api
docker inspect --format '{{json .HostConfig.LogConfig}}' api
docker logs --tail 200 --timestamps api
docker events --since 10m --filter container=api
docker info --format '{{.LoggingDriver}}'
~~~

Once a container has been deleted, the Docker CLI cannot retrieve local logs via the old container ID. Check the centralized log backend or previously exported archives.

## 21. Practice: Collecting stdout and stderr

Run a container generating both streams:

~~~bash
docker run -d --name stream-lab alpine:3.20 \
  sh -c 'while true; do echo "INFO heartbeat"; echo "ERROR simulated failure" >&2; sleep 5; done'
~~~

View logs:

~~~bash
docker logs --tail 10 --timestamps stream-lab
~~~

Follow continuously:

~~~bash
docker logs -f stream-lab
~~~

Restrict by time window:

~~~bash
docker logs --since 2m --until 30s stream-lab
~~~

Inspect the logging driver:

~~~bash
docker inspect --format '{{json .HostConfig.LogConfig}}' stream-lab
~~~

Try running with a TTY to observe the difference in how the two streams are handled:

~~~bash
docker run --rm -t alpine:3.20 sh -c 'echo stdout-message; echo stderr-message >&2'
~~~

Compare this with running without `-t`. Exact display results depend on the terminal and runtime; the goal is to recognize that a TTY can merge streams, so avoid using it when separate stdout/stderr metadata must be preserved.

Clean up the container:

~~~bash
docker rm -f stream-lab
~~~

## 22. Logging Operations Checklist

- [ ] Application writes operational logs to stdout/stderr.
- [ ] Logs are not redirected exclusively to files inside the writable layer.
- [ ] Daemon default logging driver and per-container drivers are identified.
- [ ] Rotation and retention are configured to prevent filling disks.
- [ ] Remote backend connectivity, TLS, authentication, and retries are verified.
- [ ] Blocking/non-blocking mode is chosen based on evaluated trade-offs.
- [ ] Timestamps, service names, and correlation IDs are included.
- [ ] stdout/stderr remain separate if stream analysis is needed; avoid unnecessary TTYs.
- [ ] Secrets and personal data are redacted before logging.
- [ ] Logs are verified after container recreation and logging config updates.
- [ ] Long-term logs are stored in a backend independent of container lifecycle.
- [ ] Disk usage, drops, delivery failures, and retention are monitored.

## 23. Key Takeaways

- stdout is file descriptor 1; stderr is file descriptor 2.
- Docker captures both streams from container processes and forwards them to the logging driver.
- `docker logs` displays container logs; Compose can view logs by service/project.
- `--follow`, `--tail`, `--since`, `--until`, and `--timestamps` help filter and monitor logs.
- `docker logs` does not automatically read log files inside the container filesystem.
- A TTY can merge stdout/stderr; do not enable a TTY unless an interactive terminal is needed.
- The logging driver determines whether logs are stored locally or shipped to a backend.
- `json-file` needs proper rotation; the `local` driver rotates by default; remote drivers require checking cache and readback support.
- Non-blocking mode reduces the risk of the application stalling due to the backend, but can drop logs when the buffer is full.
- Structured logging, request IDs, and trace IDs enable querying logs across multiple services.
- Never log secrets or sensitive data; logs require appropriate retention and access controls.
- Link logs to image/container identity and a centralized backend if investigation is needed after container removal.

Collecting stdout and stderr is the foundation of container observability. When applications emit logs to standard streams and the logging driver is configured with appropriate rotation and backends, operators can investigate incidents without relying on ephemeral container filesystems while preserving needed logs across deployment lifecycles.
