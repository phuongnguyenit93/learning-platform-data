# Filtering by Time, Line Count, and Following Logs Continuously

An API running in a container starts returning HTTP 500 at 14:05. Running `docker logs api` alone might dump thousands of lines from when the container started, making it hard to find the relevant section. Running `docker logs -f api` might still flood the screen with the entire history before displaying new logs. Docker provides options to view **the exact time window**, **the exact line count**, and **follow newly generated records**. Combining them narrows down incidents faster and reduces operational noise.

This lesson belongs to the **Inspection and Logs** chapter of the Docker module. It focuses on `docker logs` and its `--since`, `--until`, `--tail`, `--follow`, and `--timestamps` flags, followed by applying them with Docker Compose, understanding log sources, recognizing storage limits, and building a safe diagnostic workflow.

## Learning Objectives

After this lesson, you will be able to:

- Explain where logs read by `docker logs` come from and the relationship between containers, Docker Engine, stdout/stderr, and logging drivers.
- Fetch the last N lines with `--tail`, bound data by time with `--since`/`--until`, and stream new logs with `--follow`.
- Display timestamps with `--timestamps` and distinguish Docker-recorded timestamps from times embedded inside message payloads.
- Create a test container to observe logs in different modes while preserving logs after the process exits.
- Use `docker compose logs` to monitor one or more services and troubleshoot related application issues.
- Diagnose why logs are missing, truncated, or no longer appearing even though the container ran.

## 1. Where Does Docker Get Container Logs?

In a typical configuration, the application writes messages to **standard output (stdout)** or **standard error (stderr)**. Docker Engine captures these streams through the container's logging mechanism and uses a **logging driver** to store or send records to the configured destination.

```mermaid
flowchart LR
    A["Application in container"] --> O["stdout"]
    A --> E["stderr"]
    O --> D["Docker Engine / logging driver"]
    E --> D
    D --> S["Stored or forwarded logs"]
    S --> L["docker logs (if driver supports reading)"]
    S --> M["Centralized observability system (if configured)"]
```

Docker supports multiple logging drivers, such as `local`, `json-file`, and drivers that forward logs to external systems. Whether `docker logs` works depends on the active driver and actual storage/read mechanism. For some remote drivers, Docker can maintain a local read cache if configured; in other setups, `docker logs` does not provide complete logs or cannot read them at all.

**`docker logs` does not automatically read every file inside a container.** If an application only writes to `/var/log/app.log` or a file inside a volume without writing to stdout/stderr, Docker may have no application data to display. This also differs from **Docker daemon** logs on the host, which require the corresponding host administration tools to inspect.

### Distinguishing Log Types

| Information Type | Source | Appropriate Access Method |
| --- | --- | --- |
| In-container application logs | stdout/stderr captured by the logging driver | `docker logs CONTAINER`, if supported by the driver |
| Docker daemon logs | `dockerd` or the host's service manager | E.g., `journalctl -u docker` on Linux hosts using systemd |
| Application logs written to files | Files in the container filesystem or volume | Application tools, mount/volume access, or a dedicated log collector |
| Docker events | Container creation, start, stop, die, restart | `docker events` |
| State, exit code, OOM | Container metadata | `docker inspect` |

Distinguishing the source keeps you from waiting on `docker logs` to show an error that was actually written only to a private file or the daemon log.

## 2. Basic Command and Selecting the Right Container

Primary syntax:

```bash
docker logs [OPTIONS] CONTAINER
```

`CONTAINER` is the name or ID of **a single container**; it is not an image name. For example:

```bash
docker ps
docker ps -a
docker logs api
```

- `docker ps` lists running containers.
- `docker ps -a` includes exited containers, which is useful when an application exits immediately on startup.
- `docker logs api` defaults to outputting currently available logs that the driver allows reading, starting from container creation or the oldest retained history.

Avoid routinely running unbounded `docker logs` on long-lived containers: the output can be huge, hiding critical details and slowing down your terminal.

**Observing logs does not restart the container or modify the application.** However, log output may contain sensitive data; control read permissions and how captured output is shared.

## 3. `--tail`: Fetching Only the Most Recent Lines

This is the most useful flag when you want to quickly see what an application is currently experiencing.

```bash
docker logs --tail 20 api
```

This retrieves the **20 most recent readable log lines**, instead of the entire history.

Variants:

```bash
# Use the short option for --tail.
docker logs -n 50 api

# Show only the last 100 lines.
docker logs --tail=100 api

# Read the entire retained history: output can be very large.
docker logs --tail=all api
```

`--tail` limits the **number of log lines**, not time. If an application writes 10,000 lines per minute, the last 100 lines may span only a few seconds. If an application rarely logs, the same 100 lines might span several days.

A multi-line stack trace occupies many lines, so too small a limit can cut off the beginning of the error. When full context is needed, increase `--tail` or use time filters.

### `--tail 0` vs. `--tail 50` When Following

```bash
# Do not print history; only wait for new lines emitted from now on.
docker logs --follow --tail 0 api

# Print the last 50 lines for context, then continue following.
docker logs --follow --tail 50 api
```

When diagnosing a service that just threw an error, the second approach is usually more helpful because you see the lines immediately preceding your connection to the stream. When you only want to watch **new** requests during a test, `--tail 0 --follow` filters out old lines.

## 4. `--since`: Starting from a Point in Time

If you know when an issue started recently, filter logs by time instead of guessing a line count.

```bash
# Lines from the last 15 minutes.
docker logs --since 15m api

# Lines from the last 2 hours.
docker logs --since 2h api
```

Docker accepts relative durations like `10m`, `1h`, `30s`, as well as supported timestamp formats. For relative values, the time window is evaluated when the command runs; running it again 5 minutes later shifts the starting point.

Use absolute timestamps when reproducing the exact same window, especially when multiple people are investigating an incident together:

```bash
docker logs --since "2026-11-30T14:00:00+07:00" api
```

The timestamp above explicitly specifies the `+07:00` timezone. This is illustrative data; replace it with the real incident timestamp. Including an explicit timezone prevents mismatches when laptops, CI runners, and servers run in different timezones.

If a timestamp omits timezone information, the Docker CLI may interpret it in the client machine's local timezone. During collaborative investigations, prefer RFC 3339 format with an offset or UTC `Z`.

### `--until`: Bounding the End Time

`--until` sets the upper bound of the displayed time range. For example, viewing logs from 14:00 to 14:15 Vietnam time:

```bash
docker logs \
  --since "2026-11-30T14:00:00+07:00" \
  --until "2026-11-30T14:15:00+07:00" \
  api
```

This is ideal for investigating an incident that **has already ended** or comparing logs across two deployments. `--until` does not stop the container; it only bounds which records are requested. A start time later than the end time may return empty results.

You can combine `--since` and `--until` to isolate a window. If no logs appear in that range, check whether the container was running at that time, whether records are still retained, and whether the timezone is correct.

## 5. `--timestamps`: Clarifying Each Line's Time

By default, application logs might look like:

```text
INFO request completed
ERROR database timeout
```

Enable timestamps recorded by Docker for each log record:

```bash
docker logs --timestamps --tail 20 api
```

Short option:

```bash
docker logs -t --tail 20 api
```

Output may look like (illustrative):

```text
2026-11-30T07:04:58.123456789Z INFO request completed
2026-11-30T07:05:01.987654321Z ERROR database timeout
```

Docker displays timestamps in RFC 3339 Nano format, usually ending in `Z` for UTC. For instance, `07:05:01Z` corresponds to `14:05:01+07:00`. **The timestamp Docker attaches to a record does not necessarily equal the timestamp the application itself wrote inside the message text.** The application may log late, buffer output, or use a different clock.

| Time Component | Example | Meaning |
| --- | --- | --- |
| Docker timestamp | `2026-11-30T07:05:01Z` | Time Docker recorded for the log record; used by `--since`/`--until` |
| Timestamp inside app message | `2026-11-30 14:04:59 +07:00` | Time reported by the application; may reflect business event time |
| Time operator opened terminal | `2026-11-30 14:06:00 +07:00` | Neither the event time nor when the record was written |

When correlating logs across an API, database, worker, and reverse proxy, ensure clocks are synchronized appropriately, normalize timezones, and use request IDs/trace IDs to link events. **Time-based filtering is a search step; it does not prove causality** between adjacent lines.

## 6. `--follow`: Streaming Logs Continuously

`--follow` or `-f` instructs Docker to continue streaming new logs after printing matching historical lines:

```bash
docker logs --follow api
```

In practice, bound old logs before following:

```bash
docker logs --follow --tail 100 api
```

With timestamps:

```bash
docker logs --follow --tail 100 --timestamps api
```

Press **Ctrl+C** in the terminal running `docker logs -f` to stop **watching logs on the client**. This normally **does not send a stop signal to the container**, unlike interacting directly with a foreground process started by `docker run` in certain modes.

Notes:

- The `--follow` stream emits new records only when the application actually writes to stdout/stderr and the logging driver supports reading/streaming.
- If the application has no new events, the terminal may stay idle while the container remains healthy.
- If the container's main process exits, the follow session usually ends once remaining records are read; check container state and exit code.
- High-frequency logging can scroll output rapidly; use time bounds, filters, or an appropriate observability system.
- `--follow` does not provide durable storage and does not replace monitoring, alerting, or tracing.

### Everyday Command Recipe

```bash
docker logs --follow --since 10m --tail 50 --timestamps api
```

Reading the command in order:

- Interested only in logs generated from roughly **10 minutes ago** onward.
- Cap the initial history displayed to the **last 50 lines** within that scope.
- Display timestamps for each record.
- Continue following new logs after the initial history.

Replace `--tail 50` with `--tail 0` when you only want new events, or omit `--follow` when you want a bounded query that exits cleanly.

## 7. Lab: Generate Logs and Test Each Filter

This lab creates an Alpine container that prints lines periodically. You only need Docker Engine or Docker Desktop capable of pulling `alpine:3.21`. Multi-line commands using `\` are for Bash/WSL; in PowerShell, pass the options on a single line.

### Step 1. Start the Log-Generating Container

```bash
docker run -d --name log-lab alpine:3.21 \
  sh -c 'i=1; while [ "$i" -le 120 ]; do
    echo "INFO sequence=$i";
    if [ $((i % 7)) -eq 0 ]; then
      echo "WARN simulated issue sequence=$i" >&2;
    fi;
    i=$((i + 1));
    sleep 1;
  done'
```

This is a test job running for about two minutes. `INFO` lines go to stdout; every seventh iteration emits a `WARN` line to stderr. Docker records lines via the configured logging driver. **Do not use `--rm`** because we want to inspect logs after the job finishes.

If a container named `log-lab` already exists from a previous attempt, inspect it with `docker ps -a` and remove the old test container after saving any needed data.

### Step 2. Inspect Line Count and Timestamps

```bash
docker logs --tail 5 log-lab
docker logs --tail 5 --timestamps log-lab
```

Observe how the last lines change while the job continues running. INFO and WARN lines may appear interleaved; do not deduce exact processing order between stdout and stderr solely from display order when lines are emitted closely together.

### Step 3. Filter by Relative Time

```bash
docker logs --since 15s --timestamps log-lab
docker logs --since 30s --tail 10 log-lab
```

Compare how many lines appear. Because the job prints roughly once per second plus extra WARN lines, `--since 15s` may return more than 15 lines. This illustrates the difference between **time** bounds and **line-count** bounds.

### Step 4. Follow Continuously

```bash
docker logs --follow --tail 0 --timestamps log-lab
```

Watch new lines arrive and press **Ctrl+C** to exit the log stream. If the job is still running, check:

```bash
docker ps --filter name=log-lab
```

You will see that interrupting the log command did not stop the job.

### Step 5. Inspect After the Job Completes

Wait for the job to finish naturally or use a shorter-lived test container. Once `log-lab` has exited:

```bash
docker ps -a --filter name=log-lab
docker logs --tail 10 log-lab
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}}' log-lab
```

Because the container was created **without `--rm`**, Docker retains its metadata and any logs kept by the logging driver after exit. This is invaluable when investigating a container that crashes right at startup.

Once you finish the experiment and no longer need its data:

```bash
docker rm -f log-lab
```

This cleanup command targets only the fixed test container `log-lab`; never run it on containers holding data you need to preserve.

## 8. Investigating an Incident with a Defined Time Window

Suppose the on-call team receives an alert:

- HTTP 500 errors spiked from **14:05 to 14:12** on 2026-11-30, timezone `+07:00`.
- The application container is named `api`.
- You need to analyze messages before the errors started, during the outage, and after recovery.

A structured investigation flow looks like this.

**Step 1 – Verify the right container and its lifecycle.**

```bash
docker ps -a --filter name=api
docker inspect --format \
  'status={{.State.Status}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' api
```

If the container was only created after 14:12, it cannot contain logs from an older container at 14:05. During rollouts, multiple containers may represent the same service over time; locate the right container/run or use centralized logging.

**Step 2 – Inspect a window slightly wider than the alert.**

```bash
docker logs \
  --since "2026-11-30T14:00:00+07:00" \
  --until "2026-11-30T14:15:00+07:00" \
  --timestamps api
```

A wider window reveals events right before and after the failure period. If output is too large, narrow it down with `--tail` or switch to a centralized log search system to examine full history.

**Step 3 – Narrow down and follow if the error is still recurring.**

```bash
docker logs \
  --since "2026-11-30T14:04:00+07:00" \
  --until "2026-11-30T14:08:00+07:00" \
  --tail 200 --timestamps api

docker logs --follow --tail 30 --timestamps api
```

Use **closed-window queries** to analyze historical evidence, and **follow mode** when observing new requests while reproducing the fault.

**Step 4 – Cross-check additional signals.** Inspect exit codes, OOM status, health checks, resources, configuration changes, databases, or networking. Logs may show that the app timed out, but they do not by themselves prove whether the timeout came from DNS, a proxy, or resource exhaustion. Use messages, timestamps, and correlation IDs to guide the next check.

> **Note on timestamps:** Timestamps shown by `--timestamps` are recorded by Docker for the log record, whereas alerts may rely on timestamps emitted by the application or monitoring system. Clock skew, buffering, and timezones can cause these sources to differ by several seconds or more.

## 9. Following Logs with Docker Compose

When using Docker Compose, operators usually want to view logs for a **service** in the project rather than memorizing container names.

Example `compose.yaml`:

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do echo 'worker heartbeat'; sleep 5; done"]
```

After starting with `docker compose up -d` in the directory containing the Compose file:

```bash
# View the last 30 lines of one service.
docker compose logs --tail 30 api

# Follow worker with timestamps.
docker compose logs --follow --tail 20 --timestamps worker

# View logs across services for the past 10 minutes.
docker compose logs --since 10m --tail 100 --timestamps

# Follow only new logs from two services.
docker compose logs --follow --tail 0 api worker
```

Docker Compose normally adds a **service/container name prefix** before each log line to identify the source when multiple containers exist. When a service is scaled to multiple replicas, logs from different containers interleave; timestamps and prefixes tell you which replica emitted which line. You can use Compose options such as `--no-log-prefix` if you intentionally want to strip prefixes, though doing so removes source attribution in combined output.

If a service container is replaced or removed during deployment, `docker compose logs` is not an infinite retrieval tool for every historical instance. For systems needing log history across rollouts, use centralized log aggregation enriched with service, environment, image version, and container ID metadata.

Clean up the Compose lab when the services are no longer needed:

```bash
docker compose down
```

Run this only in the test project directory; it stops and removes containers and networks managed by Compose for that project.

## 10. Why Are Logs Missing, Lost, or Not Updating?

Precise filters cannot help if logs were never captured or have already been deleted. When `docker logs` returns empty, inspect layer by layer.

| Symptom | Hypothesis to Check | Reasonable Verification Step |
| --- | --- | --- |
| `docker logs` empty while container is `running` | App writes to a private file, no events yet, or output is buffered | Check app log config, stdout/stderr, try triggering a valid event |
| `--since 5m` empty while `--tail 50` has data | No logs in the last 5 minutes or host clock skew | Check `--timestamps`, app state, and system clock |
| `--tail 10` returns only a few lines | Driver only has a few lines, container is newly created, or logs rotated | Check start time and retention policy |
| `docker logs -f` prints no new lines | App is idle, hung, stopped, or driver cannot stream | `docker ps -a`, `docker inspect`, app behavior |
| Logs exist only from the current startup | Previous container was deleted/replaced | Look up old container ID or centralized logging store |
| Startup error logs appeared then vanished | Container ran with `--rm` and was removed | Re-run test environment without `--rm` to keep metadata |
| `docker logs` reports driver does not support reading | Destination driver and local read config do not support it | Inspect container driver and destination log collector |
| Log timestamps look wrong | Different message timezone, record timestamp, or clock skew | `--timestamps`, normalize UTC/offset, compare systems |

### Checking the Active Logging Driver

```bash
docker info --format '{{.LoggingDriver}}'
docker inspect --format '{{.HostConfig.LogConfig.Type}}' api
docker inspect --format '{{json .HostConfig.LogConfig.Config}}' api
```

- `docker info` shows the **daemon's default logging driver**.
- `docker inspect` shows the **actual driver and options for a specific container**.
- An existing container may not use the current default if the daemon configuration was changed later.

Do not assume that because `docker logs` works on your laptop, it provides full history on a server with a different logging driver or policy.

## 11. Log Rotation and Storage Limits

Logs can grow continuously. Without proper retention, logs consume disk space and threaten host stability. Conversely, rotation drops older records, so `--since` cannot recover data that has already been deleted.

With the `json-file` logging driver, you can cap log storage for a **new container** using options:

```bash
docker run -d --name rotated-log \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  alpine:3.21 sh -c 'while true; do echo "heartbeat"; sleep 5; done'
```

This illustrates a log retention policy; inspect and clean up afterward:

```bash
docker inspect --format '{{json .HostConfig.LogConfig}}' rotated-log
docker rm -f rotated-log
```

`max-size` sets the size limit per log file, while `max-file` specifies how many files `json-file` keeps in rotation. Exact options and meanings vary by logging driver. Setting `max-file` must be paired with an effective `max-size` for rotation to work as intended.

On Linux Docker Engine, default logging driver settings are typically placed in `/etc/docker/daemon.json`. Example using the `local` driver for built-in managed rotation:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Values inside `log-opts` in `daemon.json` must be represented as **strings**. Updating daemon configuration and restarting the daemon on a live host must be planned carefully; new defaults normally apply to **newly created containers** and do not retroactively change existing containers' drivers.

**Do not directly delete or edit Docker's internal log files** under the daemon data directory to free disk space. Use rotation/retention settings and proper administrative tools. A production environment requiring long history for auditing, incident investigation, or security analysis generally needs to ship logs to a centralized system with explicit access controls and retention periods.

## 12. Combining Logs with Other Diagnostic Signals

Logs tell you what messages the application wrote. To understand **actual state**, combine them with Docker Engine observations:

```bash
# Has the process stopped or is it still running?
docker ps -a --filter name=api

# Latest start and exit code.
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' api

# Current resource usage.
docker stats --no-stream api

# Watch future Docker events for this container.
docker events --filter container=api
```

If a container exits with code `137`, logs may cut off abruptly; check OOM status and termination signals rather than concluding based solely on the number 137. If the container remains `running` while logs stop, the application may be idle, hung, no longer logging, or hitting a logging-path issue. The fact that `docker logs -f` emits no new lines **does not by itself prove** the service is dead.

During investigation, keep these questions separate:

- **What happened?** Application logs and Docker events.
- **When?** Timestamps, timezone, container creation/stop times.
- **Which instance?** Container ID, Compose service, replica, image digest.
- **What was the impact?** Request errors, health status, CPU/RAM, queue backlog.
- **Why?** Combine error messages, state, dependencies, and infrastructure evidence; avoid guessing from a single log line.

## 13. Safe Operational Practices When Watching Logs

Logs aid troubleshooting, but they can also expose passwords, tokens, API keys, personal data, or request contents. A sound practice should:

1. **Never log secrets** from the application; apply masking/redaction where appropriate.
2. **Inspect only authorized containers and environments**, since Docker daemon access typically carries broad privileges.
3. **Bound time ranges and line counts** when sharing diagnostic output instead of dumping unrelated history.
4. **Preserve timestamps, container IDs, and context** when quoting logs so recipients can verify them.
5. **Protect stored data and retention policies**, especially when centralizing logs across services and environments.
6. **Never treat stdout/stderr as permanent storage**: rotation settings, container deletion, or logging driver changes affect history.

For high-throughput applications, standardize structured logs (such as one JSON object per line) with `INFO`/`WARN`/`ERROR` levels, request or trace IDs, and service names. This enables attribute-based queries in centralized logging tools while keeping `docker logs` handy for quick single-container checks.

## 14. Self-Check Questions and Exercises

**Exercise A – Time vs. Line Count.** A container writes 600 lines per minute. If you run `docker logs --tail 100`, roughly how many minutes of history do you expect to see? Why is `--since 10m` more appropriate if you need the exact past 10 minutes?

**Exercise B – Following a New Request.** You only want to see logs generated after you send a test request, with no old history. Write a command starting with `docker logs --follow` that hides historical logs. Afterward, how do you exit the stream without stopping the container?

**Exercise C – Timezone-Aware Timestamps.** An alert occurred between 16:20 and 16:35 Vietnam time. Write a `docker logs` command that retrieves only that window with timestamps enabled, using the actual incident date.

**Exercise D – Exited Container.** `docker ps` no longer lists `api`, but `docker ps -a` shows `api Exited (1)`. Which commands let you read the last lines and check the exit code? When does `docker logs` lose access to the history?

**Exercise E – Empty Logs.** An application writes all messages to `/var/log/app.log` inside the container and nothing to stdout/stderr. Why might `docker logs api` be empty? What are two fixes at the application or log-collection level?

### Guided Answers

- **A:** About 10 seconds at a steady 600 lines/minute; `--tail` selects line count while `--since` selects time.
- **B:** `docker logs --follow --tail 0 api`; press Ctrl+C to exit the log stream.
- **C:** `docker logs --since "YYYY-MM-DDT16:20:00+07:00" --until "YYYY-MM-DDT16:35:00+07:00" --timestamps api`, substituting the real date.
- **D:** `docker logs --tail 100 --timestamps api` and `docker inspect --format '{{.State.ExitCode}}' api`; history can be lost if the container is deleted or no longer retained by the driver/retention policy.
- **E:** `docker logs` only reads data captured via the logging driver; configure the application to write to stdout/stderr or use a log collector targeting that file/volume to ship logs centrally.

## Key Takeaways

- **`--tail N`** bounds historical line count; **`--since`/`--until`** bound the time window; **`--timestamps`** clarifies each record's timestamp; **`--follow`** streams new logs continuously.
- **`docker logs --follow --tail 50 --since 10m --timestamps CONTAINER`** is a practical recipe for monitoring an existing container without dumping logs from the very beginning.
- Stopped containers still have readable logs if they still exist and the driver retains data; deleted containers or rotated-out logs cannot be recovered via `docker logs`.
- Logs are only one source of evidence. Combine them with `docker inspect`, `docker events`, health status, metrics, and dependency logs for accurate diagnosis.

When you know how to choose the right line count, time range, and follow mode, you can use Docker Engine and Compose to observe applications quickly, in context, and with minimal overload. For long-term environments, pair these habits with log standardization, storage limits, data security, and centralized logging when required.
