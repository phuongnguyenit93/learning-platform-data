# Reading Standard Logs with `docker logs`

When a container starts and immediately exits, returns HTTP 500, or stays in the `running` state while the application is unresponsive, **logs** are usually the first source of information to determine what happened. Docker provides the `docker logs` command to read data collected by Docker's logging subsystem from a container's **standard output (stdout)** and **standard error (stderr)**, provided the logging driver and storage configuration support reading this data back.

`docker logs` helps answer questions such as: what messages did the application print, were there errors on startup, when did an error occur, and what new messages are being emitted? However, **logs are only evidence of what the application and runtime actually wrote to the log streams**—they do not by themselves prove that the container is healthy, that all requests succeeded, or that data was persisted durably.

This lesson belongs to the **Inspection and Logs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Mastering how to read logs supports working with Docker Engine, images/containers, Dockerfile/BuildKit, Compose, networking, volumes, resource limits, and security and troubleshooting tasks during deployment and operations.

## 1. Where Does Docker Get Container Logs?

### 1.1. `stdout` and `stderr` Are Two Different Streams

Under the standard Unix/Linux process model:

- **stdin (file descriptor 0)**: standard input of a process.
- **stdout (file descriptor 1)**: standard output, typically used by applications for informational messages and output.
- **stderr (file descriptor 2)**: standard error, typically used for warnings and errors.

Docker starts the container's main process according to `ENTRYPOINT`, `CMD`, and runtime parameters, and connects the container's standard streams to the configured logging mechanism. Child processes that write to inherited or forwarded stdout/stderr streams may also contribute to the logs.

```mermaid
flowchart LR
    A["Application in container<br/>PID 1 and related processes"] -->|stdout / stderr| B["Docker Engine<br/>captures log streams"]
    B --> C["Logging driver"]
    C --> D["Local storage / journal / external system"]
    C --> E["docker logs<br/>when supported by driver"]
    E --> F["Operator / script"]
    D --> G["Storage, rotation,<br/>retention mechanism"]
```

**Distinguishing the log source from the storage destination:**

- The application decides which messages are written and where they are written.
- The Docker runtime captures the standard streams connected to the logging subsystem.
- The **logging driver** determines how messages are processed and stored or forwarded.
- `docker logs` asks the daemon to return messages readable from the current backend and displays them.

If an application only writes to `/var/log/app.log` **inside the container** without forwarding to stdout/stderr, `docker logs` typically **does not read that file**. You need to configure the application appropriately or collect the log file through another intentional mechanism.

### 1.2. "Container Is Running" and "Has Logs" Are Two Separate Questions

A running container may not have emitted any messages yet; a stopped container can still have readable logs if the driver retains the data. Conversely, a process may be active while logs are empty because:

- The application prints nothing to stdout/stderr.
- The application writes to a separate file or another destination.
- Messages are buffered in the runtime or application and have not been flushed.
- The logging driver does not allow `docker logs` to read logs back, or the data has been rotated/deleted.
- The operator is querying the wrong container or the wrong Docker context.

Therefore, `docker ps`, `docker inspect`, `docker logs`, health probes, and metrics provide **different perspectives**.

## 2. Syntax and Key Options

Usage:

```bash
docker logs [OPTIONS] CONTAINER
# Full command form:
docker container logs [OPTIONS] CONTAINER
```

`CONTAINER` is the **container name or ID**, not an image name or a Compose service name. The command normally reads logs for an existing container; certain features depend on the logging driver and Docker Engine/CLI version.

| Option | Meaning | Example |
| --- | --- | --- |
| No options | Read currently available logs provided by the driver | `docker logs api-web` |
| `-f`, `--follow` | Follow new log lines as they are emitted | `docker logs -f api-web` |
| `--tail N` | Fetch the last N lines of stored logs | `docker logs --tail 100 api-web` |
| `-t`, `--timestamps` | Show the timestamp Docker attached to each record | `docker logs -t api-web` |
| `--since` | Fetch only logs after the specified timestamp | `docker logs --since 10m api-web` |
| `--until` | Limit logs up to the specified time | `docker logs --until 2026-11-30T10:00:00Z api-web` |
| `--details` | Show extra metadata if the driver is configured to record it | `docker logs --details api-web` |

**Most common commands when investigating an incident:**

```bash
docker logs --tail 100 my-container
docker logs --follow --tail 50 my-container
docker logs --timestamps --since 15m my-container
```

`--tail 100` avoids dumping the entire log history to the terminal. `-f --tail 50` shows recent context just before inspection while continuing to stream new logs. `--since 15m` fetches only recent logs based on how the CLI interprets the relative duration.

To stop **following logs** with `docker logs -f`, press **Ctrl+C** in the terminal. This normally terminates the watching CLI command, **not a `docker stop` operation on the container**.

### 2.1. Filtering by Time

`--since` and `--until` accept timestamps such as RFC3339 or relative durations such as `10m`, depending on Docker CLI/API support. Use timestamps with an explicit timezone to avoid discrepancies between the operator's machine and the host.

```bash
# View messages from the last 10 minutes
docker logs --since 10m --timestamps my-container

# View a specific time window in UTC
docker logs \
  --since "2026-11-30T09:00:00Z" \
  --until "2026-11-30T09:05:00Z" \
  --timestamps \
  my-container
```

Timestamps printed by `--timestamps` are typically formatted in RFC3339Nano as attached by Docker to the record; they **do not necessarily match the exact time the business event occurred inside the application**, especially if the application buffers logs or system clocks are out of sync. If application logs include their own timestamps, understand the source and timezone of each timestamp before comparing them.

### 2.2. `docker logs` Does Not Have Dedicated Content Search

You can filter text using shell tools after bounding the output:

```bash
docker logs --since 10m --tail 500 my-container 2>&1 | grep -i 'error'
```

`2>&1` in a POSIX shell merges the Docker CLI's stderr into stdout so the filter receives messages from both streams. **Drawback:** this can also mix Docker CLI error messages into the output, so automation scripts must check the command exit status when reliability matters. An empty `grep` result also **does not prove the application has no errors**, because messages may use a different format, have been lost due to retention, or not have been written yet.

For larger systems, structured JSON logs and a centralized logging solution that queries fields such as `service`, `request_id`, `severity`, and `trace_id` are generally more effective and accurate than simple string matching.

## 3. Full Lab: Reading `stdout` and `stderr` of a Job

This lab uses the `alpine:3.21` image, a working Docker Engine, and a Bash/Linux/macOS/WSL shell. Lines starting with `#` in examples are comments, not fixed output across every machine. This exercise creates a short-lived container, then reads its logs **before and after it exits**.

### Step 1. Create a Container That Deliberately Emits Logs

```bash
docker run -d --name logs-lab --restart=no alpine:3.21 \
  sh -c '
    n=1
    while [ "$n" -le 8 ]; do
      printf "INFO step=%s request_id=req-42\n" "$n"
      if [ "$n" -eq 4 ]; then
        printf "WARN simulated_error=timeout step=%s\n" "$n" >&2
      fi
      sleep 2
      n=$((n + 1))
    done
    exit 3
  '
```

This command creates a container named `logs-lab`, prints an informational line to **stdout** on each iteration, prints a warning line to **stderr** on the fourth iteration, and then intentionally exits with code `3`. `-d` runs it in the background so the Docker CLI does not wait for the job to finish. If you perform the next steps slowly, the container may already have stopped by the time you read the logs; that does not diminish the lab.

**Why not use `--rm`?** The goal is to read logs and the exit code after the job stops. If the container is automatically removed on exit, the operator may no longer have an object to query.

### Step 2. Read All Currently Available Logs

```bash
docker logs logs-lab
```

You should see lines similar to:

```text
INFO step=1 request_id=req-42
INFO step=2 request_id=req-42
INFO step=3 request_id=req-42
WARN simulated_error=timeout step=4
INFO step=4 request_id=req-42
...
```

The relative display ordering between stdout and stderr **is not strictly guaranteed** across two independent streams, especially when multiple processes write concurrently. If you need to establish business event ordering, record timestamps, request IDs, and correlation metadata directly within the application.

### Step 3. Follow New Logs

```bash
docker logs -f --tail 3 logs-lab
```

The CLI prints the last few existing records and then continues streaming new messages if the container is still emitting logs. If the job has already finished, the command may simply return the retained logs and exit. For a long-running service, `-f` is useful for observing an issue live.

### Step 4. View Timestamps and Filter by Time Window

```bash
docker logs --timestamps --tail 10 logs-lab
docker logs --since 5m --timestamps logs-lab
```

Actual timestamps depend on when you run the lab. If more than five minutes pass before running the second command, `--since 5m` may return no records; this is normal time-filtering behavior, not a logging bug.

### Step 5. Check the Exit Code and Container State

```bash
docker wait logs-lab
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' logs-lab
```

Once the job finishes, `docker wait` prints `3` and `State.ExitCode` also reports `3`. **Logs and exit codes serve two different purposes:** the `WARN` line tells you what was reported, while exit code `3` is the result returned by the main process. In real applications, you cannot infer the exit code solely from `WARN` or `ERROR` log levels.

### Step 6. Clean Up the Lab Environment

```bash
docker rm -f logs-lab
```

After removing the container, `docker logs logs-lab` can normally no longer query that object. Removing the container does not automatically delete data already shipped to an external centralized logging system; retention in that storage backend is managed independently.

## 4. Where Are Logs Stored? The Role of the Logging Driver

`docker logs` does not read from a single fixed, universal log file. The Docker daemon uses a **logging driver** per container; this driver decides where log streams are stored or forwarded.

Common options include:

| Driver / Integration Type | General Behavior | Relationship to `docker logs` |
| --- | --- | --- |
| `json-file` | Writes messages to Docker-managed JSON files | Typically supports reading back via `docker logs` |
| `local` | Stores logs in an internal format with built-in rotation | Supports `docker logs`, suited for bounded local storage |
| `journald` | Sends logs to systemd journal on the Linux host | Readable via `docker logs` when driver/backend supports it |
| `syslog`, `fluentd`, `gelf`, `awslogs`, etc. | Forwards logs to an external system | `docker logs` readability depends on driver, **dual logging cache** configuration, and version; not guaranteed by default |
| `none` | Disables the logging driver for the container | `docker logs` has no stdout/stderr records to read from this driver |

**Note:** For drivers that ship logs externally, Docker may use a local cache mechanism to support `docker logs` in certain configurations. Therefore, the accurate statement is that **log readability depends on the active driver and configuration**, rather than assuming all remote drivers always do or never support `docker logs`.

### 4.1. Identifying the Effective Logging Driver

```bash
# Default logging driver reported by the daemon
docker info --format '{{.LoggingDriver}}'

# Logging driver of a specific container
docker inspect --format '{{.HostConfig.LogConfig.Type}}' logs-lab

# Logging configuration of a specific container
docker inspect --format '{{json .HostConfig.LogConfig}}' logs-lab
```

The daemon default and a specific container's setting **can differ** because the container may have been created with `--log-driver`, Compose options, or before the daemon's default configuration changed. When investigating, prioritize inspecting the specific object.

Some daemons populate the `LogPath` field, especially for local file-based drivers:

```bash
docker inspect --format '{{.LogPath}}' logs-lab
```

`LogPath` may be empty or have backend-specific meaning. **Never directly edit, truncate, or delete files inside Docker's internal storage directory**: modifying files outside Docker can corrupt log management, rotation, or data. Use Docker-supported logging/retention options and an appropriate host administration plan.

### 4.2. Configuring the Logging Driver at Container Creation

Example creating a container using `json-file` with size and file count limits:

```bash
docker run -d --name log-rotation-demo \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  nginx:stable-alpine
```

In this configuration, `max-size` and `max-file` specify the rotation policy for that driver on the container. `max-file` only performs meaningful rotation when `max-size` is also configured. Actual disk usage also depends on driver implementation, metadata, and filesystem behavior.

Inspect the configuration stored by Docker:

```bash
docker inspect --format '{{json .HostConfig.LogConfig}}' log-rotation-demo
```

After checking:

```bash
docker rm -f log-rotation-demo
```

Rotation prevents logs from growing unbounded inside container storage. However, data **older than the retention policy may no longer be retrievable** via `docker logs`. Forward logs to a centralized system when you need long-term investigation, trend analysis, security auditing, and policy-based retention.

### 4.3. Logging in Compose

A Compose configuration can declare a driver per service:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8089:80"
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Run:

```bash
docker compose up -d
docker compose logs --tail 50 web
docker compose logs -f --tail 50 web
```

`docker compose logs` lets you view logs by **Compose service/project**, which is convenient when a stack has multiple containers or replicas. If you need to investigate one exact container, retrieve its ID with `docker compose ps -q web` and pass that ID to `docker logs`.

Changing `logging:` in YAML **does not automatically update already-created containers** until Compose recreates them or applies the change through a supported mechanism. Verify with `docker inspect --format '{{json .HostConfig.LogConfig}}' CONTAINER` after deployment.

## 5. Reading `stdout`, `stderr`, and Redirecting Logs to Files Properly

### 5.1. Separating the Two Streams in the Terminal

On Linux and in shells supporting POSIX-style redirection, the Docker CLI can route container stdout logs to CLI stdout and container stderr logs to CLI stderr.

```bash
# Save the two streams separately when supported by the driver and CLI
docker logs logs-lab > stdout.log 2> stderr.log

# Merge CLI stdout and stderr into a single file
docker logs logs-lab > combined.log 2>&1
```

**Limitation:** When a container runs with a TTY (`docker run -t`), the terminal can merge the inner process's stdout and stderr, making stream separation via `docker logs` unreliable. If your goal is structured log analysis, the application should explicitly include fields like `severity`, `service`, and `request_id` rather than relying solely on whether a line arrived on stdout or stderr.

Most Linux/WSL shells use the operators above; PowerShell has different redirection rules depending on version, especially when handling native executable output.

### 5.2. Why Don't Logs from `docker exec` Appear?

`docker exec` runs a **secondary process** inside a running container. That process's output is normally returned to the `docker exec` session over a separate attach/exec channel and **is not automatically merged into PID 1's logs**.

Example:

```bash
docker exec web-container sh -c 'echo "check via exec"'
docker logs --tail 10 web-container
```

You will see the printed line in the `docker exec` terminal, but not in `docker logs`. This is expected behavior. If a process is explicitly designed to send output to the container's main stdout/stderr, it may appear in the logs; exact behavior depends on runtime and configuration.

`docker attach` is different: it connects your CLI session to the streams of the container's main process and can interact with stdin, signals, or the TTY. **Do not replace `docker logs -f` with `docker attach` just to view logs** if you do not want to affect an interactive session or accidentally send signals to the application. `docker logs` is generally safer for non-interactive observation.

### 5.3. Application `stdout`/`stderr` vs. Internal Log Files

A server or framework may default to writing a log file:

```text
/var/log/my-app/application.log
```

If Docker only sees that file being updated without new lines on stdout/stderr, `docker logs` does not automatically open and read the file. You can handle this by:

- Configuring the application logger to write to **console/stdout/stderr**.
- If the application only supports files, using an appropriate collection and forwarding mechanism with proper permissions and rotation.
- For applications using logging libraries, configuring a console appender/handler, structured formatting, and an appropriate log level.
- When you must use a volume for log files, clearly defining lifecycle, storage location, backup, and access control; never assume logs are automatically centralized.

Never put secrets into logs while testing configurations—such as printing all environment variables, tokens, passwords, cookies, or personal request data.

## 6. Real-World Incident Investigation: Combining `logs`, `inspect`, and `events`

`docker logs` reflects what was written; `docker inspect` shows configuration and state; `docker events` reveals lifecycle changes such as start, die, and restart.

An investigation workflow for a container named `api-web`:

```bash
# Confirm the right Docker Engine
docker context show

# Does the container exist, and what is its status?
docker ps -a --filter "name=api-web"

# Grab the latest 100 lines before reading full history
docker logs --tail 100 --timestamps api-web

# If the container is running, follow live output
docker logs -f --tail 30 api-web

# Read key state and resource error fields
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} RestartCount={{.RestartCount}}' \
  api-web

# Check the container's logging driver
docker inspect --format '{{json .HostConfig.LogConfig}}' api-web
```

To find related events (for example, within an investigation time window), you can run:

```bash
docker events --since 10m --filter container=api-web
```

On a daemon running many workloads, filtering events by the **exact container ID** reduces confusion when the same container name is reused across deployments. Some Docker versions store only a limited event history; `docker events --since` is not a durable audit system for full history.

### 6.1. Diagnostic Scenario: Application Restarting Continuously

Suppose `docker ps -a` shows the container repeatedly entering `Restarting`, while `docker logs --tail 100` contains:

```text
ERROR cannot connect to database host=db port=5432
```

This is **evidence that the application reported a DB connection error**—it is not enough by itself to conclude that Docker networking is broken. Check in order:

1. **Container and context**: is this the exact `api-web` from the stack/host under investigation?
2. **Logs and timing**: does the message appear on every startup or only once from an earlier run? Use `--timestamps` and `--since`.
3. **State/exit**: did the container crash, get OOM-killed, or stop intentionally? Check `.State` and `.RestartCount`.
4. **Runtime configuration**: are the DB host/port configured properly in the runtime config and network? Avoid printing secrets from `.Config.Env` into public logs.
5. **Actual connectivity**: verify service DNS name, network, whether the DB is listening, credentials, readiness, and firewall policies.
6. **Verification**: test again after remediation and monitor logs and readiness/health rather than merely checking that the container is `running`.

In Docker Compose, `docker compose logs --tail 100 api` reads logs for the `api` service; combining it with `docker compose ps`, `docker compose config`, and network checks answers the remaining questions.

### 6.2. Logs Across Multiple Restarts of a Container

For the **same container** with a restart policy, logs can accumulate messages across multiple runs, within retention and driver limits. Therefore, seeing an `ERROR` does not automatically mean it occurred during the **current startup**. Check timestamps, `.State.StartedAt`, restart count, and—if available—a startup marker in the application logs.

When Compose recreates a container, it gets a **new ID**; log history from the deleted container may no longer be retrievable via `docker logs`. This is why production systems typically need centralized log collection independent of container lifecycle.

## 7. Tuning Log Levels, Formats, and Observability

Operational log messages should carry enough context to correlate across requests and components. Example JSON Lines format (one record per line):

```json
{"ts":"2026-11-30T09:15:02Z","level":"ERROR","service":"checkout","request_id":"req-42","event":"payment_timeout","duration_ms":1500}
```

These fields are only examples; real applications need consistent naming, timezone, and timestamp precision. Avoid logging sensitive data, full payloads, or PII unnecessarily.

| Component | Benefit |
| --- | --- |
| `ts` with timezone | Correlate events across hosts/services |
| `level` | Distinguish debug, info, warn, error; aid filtering |
| `service`, `version`, `instance` | Identify component and release |
| `request_id`, `trace_id` | Link logs of a single request across services |
| `event` or `error_code` | Search root causes by stable values instead of prose |
| `duration_ms`, `retry_count` | Understand latency and retry behavior |

`docker logs` displays records collected by Docker; it does not automatically add all these fields. To obtain consistent structured data, define them in the application logger or collection pipeline.

### 7.1. Choosing an Appropriate Log Level

In development, `DEBUG` provides detail but can generate large volumes of data. In production, use the minimum level sufficient for diagnosis, and temporarily raise log verbosity for targeted areas under a controlled process. Changes made via environment variables or Compose configuration usually require restarting or recreating the container unless the application supports live config reload.

An `ERROR` in logs is only a severity label emitted by the application; the container may continue running. Conversely, a non-zero exit code from the main process does not always come with an `ERROR` log line. Operational monitoring therefore requires **combining logs, metrics, traces, healthchecks, exit codes, and alerts**.

### 7.2. Retention and Storage Costs

If an application prints high log volumes and the daemon uses a local driver without proper rotation, disk usage can grow enough to impact the host. Conversely, overly short retention can lose evidence before an investigation begins.

Operational design must balance:

- **Volume**: at what rate are logs emitted, and what level is needed under peak production load?
- **Retention period**: how long must data be kept for incident response, auditing, or support?
- **Access control**: who is allowed to view logs, especially fields that might contain tokens or personal data?
- **Queryability**: do you need to search across multiple hosts, services, or deleted container instances?
- **Reliability**: if the log backend fails or disconnects, does the application continue running or experience backpressure depending on driver/mode?
- **Cost**: I/O load, storage capacity, and network/external log ingestion cost.

`docker logs --tail` only **reduces what is displayed/read for a single query**; it **does not configure Docker's stored log size limit**. To cap storage usage, configure an appropriate logging driver, rotation, and retention policy.

## 8. Common Misconceptions

| Claim or Symptom | Accurate Understanding | What to Check |
| --- | --- | --- |
| "`docker ps` shows the container, so there must be logs." | A running container does not guarantee the app wrote to stdout/stderr | App logger, process state, and driver |
| "No `ERROR` lines means no errors." | The app may not log, may buffer logs, lose logs, or report failure only via exit code/metrics | `inspect .State`, health, metrics, test request |
| "`docker logs` automatically reads every file in `/var/log`." | It reads streams captured by Docker's logging system | Check stdout/stderr and file logger config |
| "`docker logs -f` keeps the container running." | `-f` only follows logs; it does not start or restart a container | `docker ps -a`, state, and restart policy |
| "`--tail 100` means Docker only stores 100 lines." | It only limits how many lines are returned for that query | Logging driver and rotation config |
| "I ran `docker exec echo`, so that line must be in logs." | Exec output usually goes through a separate exec session | Distinguish exec streams from PID 1 stdout/stderr |
| "With a remote log driver, `docker logs` definitely cannot work." | Depends on the driver and dual logging cache | `HostConfig.LogConfig`, driver and daemon capabilities |
| "`docker logs` displays all streams in exact chronological order." | `stdout`/`stderr` streams can have ordering differences, especially under concurrency | Application timestamps and request/trace IDs |
| "`docker logs` on a new container includes the old container's logs." | History is tied to the instance/driver; deleted containers may lose local logs | Container ID, centralized log store |
| "`docker logs -f` verifies the service is ready." | Watching logs is not a health or readiness test | HTTP probe, healthcheck, metrics |
| "Dockerfile `EXPOSE` determines whether logs can be read." | Port mapping and logging are independent mechanisms | Logging driver, stdout/stderr, right container |
| "A log line proves a transaction committed." | Logging can occur before/after the operation, even if the transaction rolls back | Actual data, events/traces, app logic |

### 8.1. Checklist When `docker logs` Returns Empty

```bash
# 1. Correct Docker daemon?
docker context show

# 2. Does the container exist, and is it running/exited?
docker ps -a

# 3. Container's logging driver and policy?
docker inspect --format '{{json .HostConfig.LogConfig}}' my-container

# 4. Check a sample without overly strict filters
docker logs --tail 50 my-container

# 5. If the app runs continuously, watch incoming lines
docker logs -f --tail 0 my-container
```

If there is still nothing, check where the application actually writes logs and inspect its configuration. For production containers, avoid casually running `docker exec` to alter config or write files without a plan; prioritize non-mutating observation first.

### 8.2. When `docker logs` Returns an Error Instead of Logs

Errors such as `No such container`, unreachable daemon, permission denied on the Docker socket, or a logging driver that does not support reading logs are **fundamentally different issues**.

- If **container not found**, verify ID/name, Docker context, and whether the container was removed by `--rm` or a deployment.
- If **Docker Engine is unreachable**, check `docker version`, `docker context ls`, socket/SSH/TLS, and permissions. Do not solve it by opening Docker socket permissions broadly.
- If **the logging driver does not allow reading**, check `HostConfig.LogConfig` and the driver documentation; query the corresponding log backend if authorized.
- If **old data is gone**, check rotation/retention and centralized storage.
- If **there are too many logs**, start with `--tail` or `--since`, then use a centralized tool or structured format to query.

Do not treat a zero exit status from `docker logs` as proof that the application has no errors. It primarily indicates that the log-read request succeeded within the daemon/driver's capabilities.

## 9. Self-Check Exercises

1. **The app writes `/var/log/app.log` but `docker logs` is empty. Why?** Docker does not automatically read arbitrary files inside the container; you must write/forward to stdout/stderr or use a file collection pipeline.
2. **You want to view the last 50 lines and continue following new logs. Which command?** `docker logs --follow --tail 50 CONTAINER_NAME`.
3. **Why might `docker logs --since 10m` be empty even though the container produced many logs yesterday?** The filter only requests logs from the recent window, aside from any rotation/retention effects.
4. **Can `docker logs` still read logs after a container is `exited`?** Yes, if the container still exists and the logging driver retains readable data.
5. **Does deleting a container and creating a new one with the same name preserve old logs in Docker?** Not by default; the new instance has a new ID and old logs may no longer be accessible via the Docker CLI.
6. **A container has `State.ExitCode=137`. Is that enough to conclude OOM from logs?** No; you need `.State.OOMKilled`, events, metrics, and stop history.
7. **Does lowering `--tail` from 1000 to 100 reduce log storage on the host?** No; it only reduces the number of lines returned for that query.
8. **Why might logs not preserve exact ordering between stdout and stderr messages?** They are separate streams that can be collected and displayed asynchronously; use timestamps and correlation IDs to investigate.
9. **Does using a remote driver guarantee `docker logs` will always work?** No. It depends on the driver, version, and dual logging cache or read support.
10. **Why shouldn't you print all environment variables for debugging?** It can expose passwords, tokens, and sensitive information in logs accessible to many people.

## References

- [Docker Docs – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): syntax and options for following, timestamps, time ranges, and line counts.
- [Docker Docs – Configure logging drivers](https://docs.docker.com/engine/logging/configure/): choosing drivers, default configurations, and related options.
- [Docker Docs – Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): local log storage, rotation, and retrieval.
- [Docker Docs – JSON File logging driver](https://docs.docker.com/engine/logging/drivers/json-file/): log record format and size-limit configuration.
- [Docker Docs – Use docker logs to read container logs](https://docs.docker.com/engine/logging/): container log concepts, stdout/stderr, and logging drivers.
- [Docker Docs – docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/): reading logs by Compose service.

**Mental model:** Application **writes stdout/stderr** → Docker **captures streams** → **logging driver** stores or forwards → `docker logs` **reads data the backend allows retrieving**. When investigating, start with `--tail`, `--since`, `--timestamps`, and `-f`, then cross-check `docker inspect`, `docker events`, healthchecks, and metrics. Good logs require context, retention policies, and sensitive-data controls; seeing—or not seeing—a log line never replaces checking the actual state of the application.
