# Scope of Restart Policies vs. Application Error Handling

## 1. Context and Objectives

In a Docker environment, a service can encounter several kinds of failures: the main process exits unexpectedly, the application keeps running yet returns HTTP 500, a database connection drops, memory exceeds its limit, or an operator stops the container intentionally. Docker does **not handle all of these situations the same way**.

Docker's `--restart` flag and Docker Compose's `restart` field specify what Docker Engine should do **after a container exits** and under certain daemon lifecycle events. They do not fix business-logic errors, automatically recover data, or equate to application health monitoring.

This lesson belongs to the **Runtime Configuration** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. It connects Docker Engine architecture with container management, logging, healthchecks, resource limits, Compose, and stable post-deployment operations.

After this lesson, you will be able to:

- Distinguish `no`, `on-failure`, `always`, and `unless-stopped`; explain the impact of exit codes, manual stops, and Docker daemon restarts.
- Understand the boundary between **container restart**, **healthcheck**, **retry**, **graceful shutdown**, and **orchestration**.
- Configure, observe, and verify restart policies with the Docker CLI and Compose.
- Identify the root cause of restart loops rather than masking underlying defects by raising retry counts.
- Design proper application error handling: timeouts, backoff, idempotency, state management, and alerting.

## 2. Two Mechanisms Solving Two Different Questions

**Restart policies** are enforced by Docker Engine on **the container object**. Docker tracks container lifecycle states and can start the container again when policy criteria are met.

**Application error handling** is implemented by application code, libraries, or an appropriate orchestration layer. It determines what happens when a request fails, a transaction is rejected, a dependency is temporarily unavailable, or the app loses serving capacity while its process stays alive.

```mermaid
flowchart TD
    R["Application running inside container"] --> E{"What happens?"}
    E -->|"Request error while process stays alive"| A["App handles: error response, bounded retry, log, alert"]
    E -->|"Healthcheck fails while process stays alive"| H["Marked unhealthy if healthcheck is configured"]
    E -->|"Main process exits"| X["Container enters exited state"]
    X --> P{"Does restart policy allow?"}
    P -->|"Yes"| S["Docker Engine restarts container"]
    P -->|"No"| T["Container remains stopped"]
    H --> O["Monitoring / orchestrator may take separate action"]
    S --> R
```

For example, an API stays running while every request to `/orders` returns HTTP 500 due to an SQL query error. Docker Engine still sees the main process running; `--restart=always` **does not automatically restart** the container simply because the API returns 500. If a `HEALTHCHECK` is configured and fails, Docker transitions the health status to `unhealthy`, yet standalone Docker Engine **does not automatically restart a container solely for being unhealthy**. Replacing an unhealthy container requires external monitoring, orchestration, or manual intervention.

Conversely, if the main process exits with a non-zero exit code, a policy like `on-failure` can ask Docker to restart the container. Restarting may clear transient errors, but if database configuration is wrong or a password expired, the container simply repeats the failure.

## 3. Four Restart Policies in Docker Engine

Docker containers have `HostConfig.RestartPolicy`. Common policies:

| Value | When container exits on its own | When operator stops manually | After daemon restarts |
| --- | --- | --- | --- |
| `no` | Does not auto-restart | Remains stopped | Does not auto-start due to policy |
| `on-failure[:max-retries]` | Restarts when **main process exits non-zero**, up to optional retry cap | Manual stop does not trigger retry | Not used to auto-start containers just because daemon restarted |
| `always` | Restarts after container exits, even on exit code 0, per Docker monitoring rules | Pauses auto-restart after manual stop | Manually stopped containers may be started when the daemon restarts |
| `unless-stopped` | Same as `always` when container exits on its own | Honors manual stop decision | Manually stopped containers **stay stopped** after daemon restarts |

`no` is the default when no restart policy is configured. `--restart=on-failure:3` means Docker can attempt **up to three restarts** after qualifying failure exits; it does not mean total error handling lasts three seconds or the app can send three requests.

### 3.1 When does Docker consider a container successfully started?

Under Docker Engine's restart policy mechanics, a container must start cleanly and stay monitored (per Docker documentation, running for **at least about 10 seconds**) before the restart policy takes effect. This prevents uncontrolled restart loops for containers that fail immediately on startup.

Therefore, an experiment that intentionally runs `exit 1` immediately may **not exhibit** the expected retry count. Never use an instantly exiting shell command to conclude the policy is broken. In the lab section, we keep the process alive for over 10 seconds before exiting so behavior is observable.

Docker also backs off between restart attempts to avoid spinning too fast. Even with backoff, a persistent configuration bug can trigger repeated failure cycles, generating continuous logs, CPU/I/O load, or alerts.

### 3.2 Distinguishing `always` from `unless-stopped`

Suppose a service container runs with `always` and an operator executes `docker stop` for maintenance. Docker does not immediately restart the container just because `always` is set, yet once the daemon restarts, the container may start again automatically. With `unless-stopped`, manual stop intent persists across daemon restarts.

Accordingly, if a service should stay up normally yet respect deliberate maintenance stops across Engine restarts, `unless-stopped` is usually a better choice than `always`.

**Note:** Restart policies do not replace daemon service management. When the daemon itself is down, ensuring the daemon starts with the OS belongs to host/service configuration; Docker Desktop and other platforms have their own settings. A container policy cannot start a stopped Docker Engine.

### 3.3 When is `on-failure` appropriate?

`on-failure` inspects **the main process exit code**. It fits workloads where exiting cleanly (`0`) represents normal completion, while failing (`non-zero`) merits bounded retries—such as short-lived tasks designed for safe repeated execution.

However, retrying an entire job means **re-running the whole task**. If the job already sent emails, wrote records, or charged payments before crashing, re-running can duplicate side effects. Use idempotency, transactions, or checkpoints rather than relying solely on `on-failure`.

For a continuously running web service, `always` or `unless-stopped` may fit better depending on operational intent. Avoid forcing the same policy on every container when they include services, batch jobs, and one-off tasks.

## 4. What Docker Can and Cannot Resolve Automatically

| Situation | Process/container state | Does restart policy handle it? | Additional actions needed |
| --- | --- | --- | --- |
| App process crashes and exits code 1 | Container exits non-zero | `on-failure`, `always`, or `unless-stopped` can restart if criteria are met | Inspect stack trace and crash cause; fix code/config bug |
| Process finishes normally with code 0 | Container exits cleanly | `always` and `unless-stopped` can restart; `on-failure` does not | Verify whether this is a long-running daemon or completed job |
| API returns HTTP 500 while process stays alive | Container remains `running` | No, not for HTTP 500 alone | Logging, tracing, request error handling, timeouts, bounded retries |
| Healthcheck fails repeatedly | Container `running` but `unhealthy` | No, standalone Docker Engine does not restart solely for `unhealthy` | Alerting, orchestration, or fixing application cause |
| Database temporarily drops connection | Container may stay `running` or exit depending on app code | Can restart only if the process exits matching policy | Reconnect with backoff, pool management, timeouts, readiness state |
| Container exceeds memory limit and hits OOM kill | Process may be killed, container exits | May restart depending on exit code and policy | Adjust memory/heap, fix memory leaks, inspect `OOMKilled` |
| User runs `docker stop` | Intentional container stop | Manual stop respected per policy rules | Clarify operational intent and `always` vs. `unless-stopped` |
| Data lost because stored in writable layer and container deleted | Data is gone | No | Design volumes, databases, backups/restores |
| Application hangs; PID 1 has not exited | Container remains `running` | No | Healthcheck, watchdog, or orchestration, and fix deadlock/hang |
| Daemon is not running on host | No Docker Engine managing containers | Restart policy cannot start the daemon | Host/Engine service management and monitoring |

**Key takeaway:** Restart policies watch **container lifecycle**, not business correctness or HTTP response quality. Docker has no idea whether a transfer request committed before the process was killed.

## 5. Exit Codes, Status, and Stop Signals

### 5.1 What do exit codes tell us?

A typical container ties its execution state to its **main process**. When the main process exits, the container exits and Docker records the exit code.

- `0` conventionally denotes clean completion in Unix.
- Non-zero codes indicate an error or abnormal exit. Docker cannot tell whether it is a transient glitch or a permanent misconfiguration.
- `137` typically corresponds to `SIGKILL` (128 + 9), which can occur on OOM kills or forced stops. **Never deduce that every exit code 137 is OOM.**
- `143` typically corresponds to `SIGTERM` (128 + 15) if the application/runtime reports it by convention; likewise, not sole proof of cause.

Inspect state:

```bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' <container>
```

Replace `<container>` with an actual container name or ID; do not copy angle brackets literally into the terminal. If `OOMKilled=true`, correlate with memory limits, application logs, host monitoring, and incident timestamps. Do not assume raising restart counts fixes a memory leak.

### 5.2 Docker stop and graceful shutdown

On normal stop, Docker sends the default stop signal (typically `SIGTERM`) to the main process and waits for a grace period; if the container has not exited, Docker may send `SIGKILL`. The signal can be influenced by `STOPSIGNAL` in the image or runtime configuration. Applications should actively handle closing connections, draining/stopping new incoming requests, finishing or cleanly cancelling in-flight tasks, and then exiting.

```bash
docker stop --time 20 my-service
```

This requests Docker to allow up to 20 seconds before forcing termination if needed. This is a **manual stop**, not a crash simulation for testing `on-failure`.

Prefer **exec form** for `ENTRYPOINT`/`CMD` in Dockerfiles when appropriate so the main process receives signals directly. If using a shell wrapper, ensure `exec` or proper signal forwarding; otherwise the application process may miss `SIGTERM` and get killed on timeout.

### 5.3 PID 1 and child workers

If the main process (container PID 1) stays alive even after child workers die, the container can remain `running`. Docker restart policies do not monitor individual internal workers. The application must manage worker lifecycles, detect unserviceable states, and either restart workers, mark itself unready, or exit cleanly.

Avoid layering extra process managers just to mask crashes when the application can manage its own lifecycle cleanly or run under an appropriate orchestrator.

## 6. Healthcheck Is Not a Restart Policy

Dockerfile and Compose configurations can define a **healthcheck** to test whether the application responds to health criteria:

```yaml
services:
  web:
    image: nginx:alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://127.0.0.1/ > /dev/null || exit 1"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
```

Here, `healthcheck` runs inside the container, probing a local HTTP endpoint. It marks the container `starting`, `healthy`, or `unhealthy`. However:

- `restart: unless-stopped` responds to container lifecycle and manual-stop/daemon-restart rules, **not automatically to the `unhealthy` label**.
- Healthchecks are trustworthy only when the probe reflects operational requirements. An endpoint returning 200 despite a broken database creates false healthy status.
- Healthchecks do not provide high availability on their own. You need monitoring, alerting, or an orchestrator/replacement mechanism to recover unhealthy workloads per policy.
- `depends_on` with `service_healthy` in Compose controls initial service startup order where supported; it does not mean Compose automatically guarantees ongoing recovery whenever a dependency turns unhealthy later.

For orchestrators such as Kubernetes or Docker Swarm, review **the orchestrator's own policies**; restarts, probes, and workload replacement semantics differ from standalone Docker Engine. Never assume Compose `restart` maps identically to all Swarm `deploy.restart_policy` fields.

## 7. Configuring Restart Policies via Docker CLI and Compose

### 7.1 At container creation

```bash
docker run -d --name rp-web-007 --restart unless-stopped nginx:alpine
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-web-007
```

Inspect output normally shows `Name` as `unless-stopped` and `MaximumRetryCount` as 0. The example container publishes no ports, keeping Nginx unexposed on the host; the test Engine needs access to pull `nginx:alpine`.

### 7.2 Updating policy on an existing container

```bash
docker update --restart on-failure:3 rp-web-007
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-web-007
```

`docker update --restart` updates the existing container's restart policy. This command **does not** alter error handling inside Nginx, edit the Dockerfile, or turn HTTP errors into non-zero exit codes. It also does not update `compose.yaml` if Compose manages the container; subsequent Compose deployments may revert it to the source definition.

Remove the lab container when no longer needed:

```bash
docker rm -f rp-web-007
```

Use only on a test Engine after verifying no real container shares the name.

### 7.3 Usage in Compose

```yaml
services:
  api:
    image: nginx:alpine
    restart: unless-stopped
    stop_grace_period: 20s
```

`restart: unless-stopped` belongs to Compose **service/container** settings. `stop_grace_period` grants controlled shutdown time when Compose stops the container. If you edit the policy in the file, reapply via Compose lifecycle commands so live containers pick up the new configuration.

```bash
docker compose config
docker compose up -d
docker compose ps
```

Run these three commands in the directory containing the illustrative Compose file; `docker compose config` validates the interpolated model. `docker compose up -d` can create/modify objects when applying configuration, so run only in test projects. `docker compose restart` alone merely restarts containers and **does not apply all service configuration edits** in the Compose file; recreate containers when applying new settings.

### 7.4 Policy selection guide

| Workload | Common considerations | Additional conditions |
| --- | --- | --- |
| Long-running HTTP service on a single Engine | `unless-stopped` or `always` per operational intent | Healthchecks, logs, monitoring, graceful shutdown |
| Continuous queue worker | `unless-stopped` or `always` | Message acks/idempotency, per-message retries, dead-letter queue |
| Short batch job safe to retry | `on-failure:N` or scheduler/orchestrator retries | Bounded retries, checkpoints, no duplicate side effects |
| One-off task completing cleanly | `no` | Record output/exit code; re-run via schedule or pipeline |
| Job involving non-idempotent transactions | Avoid blind auto-restart | Design transactions, deduplication, and recovery procedures |

## 8. Practice: Observing Restarts on Non-Zero Exit

**Goal:** create a short-lived container intentionally exiting with code 7, observe Docker retrying under `on-failure:2`, and distinguish that behavior from application-level retries.

**Prerequisites:** test Engine, ability to pull `alpine:3.21`, permission to create/remove containers. The experiment keeps each run alive over 10 seconds so the restart policy can engage monitoring.

### Step 1 — Verify target Engine

```bash
docker context show
docker version
```

Confirm the test Engine before creating containers. The CLI might connect to a remote daemon, so never assume objects are created locally on your laptop.

### Step 2 — Create a controlled failing container

```bash
docker run -d --name rp-fail-007 --restart on-failure:2 alpine:3.21 sh -c 'echo "started"; sleep 12; exit 7'
```

This launches a background container that prints `started`, runs for ~12 seconds, and exits `7`. Once the policy engages, Docker can attempt up to **two restarts** after failed exits—typically one initial run plus up to two retries. Depending on when you inspect, the container may appear running, restarting, or exited.

### Step 3 — Inspect after runs complete

```bash
docker ps -a --filter name=rp-fail-007
docker inspect --format '{{json .HostConfig.RestartPolicy}}' rp-fail-007
docker inspect --format 'RestartCount={{.RestartCount}} Status={{.State.Status}} ExitCode={{.State.ExitCode}}' rp-fail-007
docker logs rp-fail-007
```

Explanation:

- `RestartPolicy` verifies the configured policy is indeed `on-failure` with the expected retry limit.
- `RestartCount` tracks how many times Docker has restarted the container.
- `State.Status` and `ExitCode` reflect state at the time of inspection; inspecting before runs finish yields intermediate states.
- `started` can appear multiple times in logs because the app starts **from scratch** each time. Docker does not fix exit code 7 or alter the shell command.

Do not poll in a tight loop; inspect after runs complete.

### Step 4 — Clean up

```bash
docker rm -f rp-fail-007
```

This deletes the test container even if still running or restarting. Never run `docker system prune` just to clean up one specific container.

### Step 5 — Predict comparison cases

- Replacing `exit 7` with `exit 0`: `on-failure` **does not** retry because exit 0 indicates success.
- An HTTP app inside the container returning 500 without exiting: `on-failure` **does not** retry.
- Using `restart: always` on a job exiting code 0: the container can re-run repeatedly once Docker applies the policy, making it unsuitable for most one-shot tasks.
- Exiting within a few milliseconds: you can hit Docker's minimum healthy runtime threshold; do not draw wrong conclusions from that experiment.

## 9. Error Handling at the Application Layer

### 9.1 Retry at the operation level

When an application calls a database, HTTP API, or message broker, a transient fault often warrants **retrying that specific request** rather than restarting the whole process. Retries typically require:

1. **Error classification:** retry only transient errors such as timeouts or explicit overload signals; never infinitely retry authentication errors or invalid input.
2. **Deadlines/timeouts:** bound total request duration; otherwise requests hang indefinitely.
3. **Backoff and jitter:** increase delay between attempts and add randomness to prevent synchronized retry storms across instances.
4. **Retry caps and budgets:** prevent amplifying load against an already degraded dependency.
5. **Idempotency:** prevent duplicate side effects when an operation actually succeeded but the response was lost.
6. **Observability:** emit structured logs, error/retry metrics, and traces; alert if error rates or latencies cross thresholds.

Illustrative pseudocode:

```text
deadline = now() + 3 seconds

for attempt in 1..3:
    try:
        return call_dependency(timeout = remaining(deadline))
    catch error:
        if not transient(error) or attempt == 3 or expired(deadline):
            raise error
        sleep(exponential_backoff_with_jitter(attempt, within_deadline))

raise last_error
```

This is a concept, not production-ready code. Real implementations must handle exact timeouts, cancellation, idempotency, and target API semantics. If every request retries multiple times while containers are also restarting constantly, the system can overload even further.

### 9.2 Circuit breakers, health, and readiness

A **circuit breaker** temporarily halts sending requests to a failing dependency, with controlled recovery probing. **Health/readiness** signals current serving capability so monitoring or orchestration can route traffic appropriately. They serve distinct roles and are not replaced by restart policies.

An application may choose to stay running while a dependency briefly fails and return appropriate error codes, or exit deliberately when it cannot operate safely. That decision depends on business semantics, state impact, and orchestration model—never assume every connection error should kill PID 1.

### 9.3 Handling data across restarts

Restarting a container **never recovers** in-flight requests or data held solely in RAM. With message queues, workers must acknowledge messages only after completing business processing and handle redelivered messages safely. For database writes, use transactions, idempotency keys, or outbox/inbox patterns as appropriate.

Data that must survive container recreation belongs in volumes, databases, or suitable storage services. Volumes still need backups and restore drills; restart policies do not replace data protection.

### 9.4 Graceful shutdown supports safe deployments

Upon receiving `SIGTERM`, an application should mark itself unready, stop accepting new requests, finish or cleanly abort in-flight work within the deadline, close connection pools, and release resources. Set Compose's `stop_grace_period` or stop timeouts to fit workload characteristics.

If an application catches the signal without exiting, Docker may force-kill it. If it exits non-zero on recoverable business errors, restart policies can obscure the root cause by restarting the whole service; design exit behavior intentionally.

## 10. Troubleshooting Frequent Restart Loops

A container flipping between `restarting` and `running` does not prove the restart policy is broken; it may be reacting accurately to a failing app. Inspect systematically:

```bash
docker ps -a
docker inspect --format '{{json .HostConfig.RestartPolicy}}' my-service
docker inspect --format 'RestartCount={{.RestartCount}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' my-service
docker logs --tail 100 my-service
docker stats --no-stream my-service
```

Explanation:

- **`docker ps -a`:** view container state even when stopped.
- **RestartPolicy:** verify the configured policy matches expectations.
- **RestartCount:** inspect how many restarts occurred; correlate with incident timelines.
- **OOMKilled and ExitCode:** look for resource kills, distinguishing possible OOM from other `SIGKILL` causes.
- **`docker logs`:** inspect errors before PID 1 exited; logs may go elsewhere depending on the logging driver.
- **`docker stats`:** provides current resource snapshots; does not replace historical metrics after an incident passes.

| Symptom | Possibilities to check | Fix at the right layer |
| --- | --- | --- |
| Container repeatedly exits 1 due to missing config variable | Wrong ENV/secret or startup flags | Fix container creation config, redeploy; restart policy cannot supply missing variables |
| Exit code 137 with `OOMKilled=true` | Exceeded memory limit or memory issue | Review heap, memory limits, memory leaks, real workload load |
| Container `unhealthy` yet `running` | Healthcheck failed or app unready | Inspect health logs, dependencies, alerting; use orchestrator if auto-replacement is needed |
| HTTP 500 spikes while restart count = 0 | Request errors do not terminate PID 1 | Tracing, logs, bounded retries, SQL/API error handling |
| Job finishes code 0 then runs again | `always`/`unless-stopped` used on a one-shot job | Change policy or use a suitable scheduler/job runner |
| Container stays down after `docker stop` | Manual stop honored, especially `unless-stopped` | Verify operational intent and policy; use `docker start` if intended |
| Brief DB outage causes mass instance restarts | App exits instead of reconnecting | Add backoff, reconnect, and readiness; bound retry attempts |
| Restart loses session state or in-flight tasks | State lived only in RAM or writable layer | External session store, queues, DB, volumes, and recovery design |
| `docker restart` still uses old `ENV` | Container was not recreated | Recreate container with new runtime configuration; update Compose source |
| App unreachable despite running process | Routing, port mapping, DNS, or wrong bind interface | Inspect Docker networks, ports, and app bind address |

Avoid hastily running `docker rm -f`, `docker system prune`, or deleting volumes to "stop a restart loop." Those commands can destroy data and forensic evidence. In multi-service systems, correlate error timestamps, image/config changes, and dependency health.

## 11. Aligning Policy Selection with Operational Design

### 11.1 Selection checklist

1. **Is the workload a long-running service or a finite job?** If it is a job exiting `0` upon completion, do not let it restart endlessly.
2. **Which failures should terminate the whole process?** Only errors where continuing is unsafe; ordinary request errors normally belong inside application logic.
3. **Is re-running safe?** Check idempotency, checkpoints, transactions, and side effects.
4. **Must manual stops survive daemon restarts?** Remember `always` vs. `unless-stopped`.
5. **Are health/readiness checks, monitoring, and resource limits configured?** A restart policy is one recovery layer, not a complete self-healing system.
6. **Who owns orchestration?** Standalone Docker Engine, Compose, Swarm, and other platforms have distinct lifecycles and recovery semantics; avoid conflicting control layers.

### 11.2 Practical deployment scenario

Suppose an ordering API runs from a Dockerfile-built image distributed via a registry; Compose runs the API alongside a database with a data volume and dedicated network. Three distinct failures occur:

- **API panics and PID 1 exits:** a restart policy can bring the container back, yet you must inspect stack traces and root cause; recurring restarts indicate an active incident.
- **Database stalls for a few seconds:** the API can retry with deadline/backoff and return transient errors; restarting the entire API on every timeout rarely helps.
- **API remains alive yet readiness fails persistently:** healthchecks surface the issue; standalone Docker Engine will not heal it solely from `unhealthy`. You need alerting workflows or an orchestrator.

Likewise, if the API hits OOM from a memory leak, tuning `--restart` never cures the leak. Profile memory, fix the code, and set sensible resource limits. If the API processes payments, build idempotency before allowing automated restarts.

## 12. Self-Check Questions

1. **A container returns HTTP 500 while PID 1 stays running. Does `restart: always` restart it?** No. Docker Engine restart policies do not inspect per-request HTTP status codes.
2. **A container is marked `unhealthy`. Does standalone Docker Engine restart it because of that label?** No. Healthchecks and restart policies serve separate roles.
3. **Which policy retries only when the process exits non-zero?** `on-failure`, optionally bounded with `:N`.
4. **What is the key difference between `always` and `unless-stopped` after a manual stop followed by a daemon restart?** `always` may restart the container; `unless-stopped` preserves the manual stop state.
5. **Why is `on-failure:3` unsuitable for retrying an HTTP request?** It restarts the whole container after the process fails and exits, rather than performing controlled per-request retries.
6. **Does exit code 137 guarantee an OOM kill?** No. Inspect `State.OOMKilled` and corroborating evidence because `SIGKILL` has multiple causes.
7. **Does `docker restart` pick up updated `-e`/`environment` values?** No. You must recreate the container to apply modified runtime settings.
8. **Why can a job exiting code 0 repeat under `always`?** Because `always` triggers regardless of exit code, restarting even after clean completion.
9. **What should an application do when losing connectivity to a dependency briefly?** Classify errors, apply timeouts/deadlines, use bounded retries with backoff/jitter, update readiness, emit telemetry, and guard side effects.
10. **Do restart policies guarantee in-flight orders are never lost?** No. Transactions, idempotency, queues, and durable storage are required.

**Key takeaway:** Docker restart policies govern **whether an exited container should be started again**. They do not guarantee **a running process is healthy**, fix **application bugs**, or restore **lost state**. Reliable systems pair an appropriate restart policy with in-app error handling, observability, healthchecks, graceful shutdown, data protection, and suitable orchestration.
