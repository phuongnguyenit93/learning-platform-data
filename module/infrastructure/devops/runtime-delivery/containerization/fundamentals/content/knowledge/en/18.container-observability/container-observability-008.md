# Reading Health Check Results and Health History

## 1. Objectives and Scope

A container in the `running` state only tells you that its main process is still alive. It does not prove the application has finished initializing, can reach its database, can serve requests, or is processing work. Docker provides **healthcheck** to periodically execute a check inside the container and record the workload's health status.

During an incident, operators must examine both current status and probe history: when did the most recent check run, how long did it take, what exit code did it return, and what output did it produce? An `unhealthy` status is a signal to investigate; it does not explain root cause by itself, nor does it mean the container process has stopped.

This lesson belongs to the **Observing Operational State, Logs, and Traces** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. Health checks provide operational signals indicating whether the application meets its defined check conditions.

After completing this lesson, you will be able to:

- Distinguish a container's `running` state from an application's `healthy` state.
- Read `State.Health.Status`, `FailingStreak`, and `Log` using `docker inspect`.
- Understand health check exit codes and how Docker transitions states.
- Read probe history, start/end timestamps, duration, and output.
- Correlate health status with application logs, restart counts, and Docker events.
- Evaluate `interval`, `timeout`, `retries`, and `start_period`.
- Identify broken, overly expensive, or secret-leaking health checks.
- Distinguish Docker health checks from restart policies and orchestrator readiness/liveness probes.

## 2. What Is a Healthcheck?

### 2.1. Container-Declared Health Probe

A healthcheck is a command Docker periodically runs inside the container environment. The command returns an exit code so Docker can determine whether the check passed or failed.

For example, a web service listening on port 8080 can declare:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD ["curl", "-f", "http://localhost:8080/health"]
~~~

This invokes the `/health` endpoint from inside the container. If the endpoint returns an HTTP success status and `curl` exits with `0`, the check passes.

Health checks should verify conditions meaningful to the application. Checking only whether a process exists or a port is open can miss critical failures—such as an application unable to reach its database or process requests.

### 2.2. Who Executes the Healthcheck?

The Docker Engine instructs the runtime to run the check command inside the container. The command uses the container's filesystem, network namespace, user, and resource limits according to runtime configuration.

Consequently:

- `localhost` in a health check refers to the container's loopback interface, not the host machine.
- Required probe binaries must exist in the image or container environment.
- Health checks are subject to CPU, memory, PID, and other container limits.
- If the image lacks a shell, `CMD-SHELL` syntax will not work.
- A check can fail due to the probe tool itself failing, even while the application continues serving traffic.

For minimal or distroless images, bundle a lightweight probe binary or design a suitable check endpoint. Avoid adding bulky toolchains solely for health checks when a lighter option works.

### 2.3. What Can a Healthcheck Verify?

A check may validate one or more conditions:

| Check Type | Example | Limitation |
|---|---|---|
| Process | Main process still exists | Process may be alive yet deadlocked |
| TCP | Can open a connection to app port | Open port does not prove requests are handled |
| HTTP | Internal endpoint returns success code | Endpoint might skip critical dependencies |
| Dependency | Database or broker responds | Can add load if executed too frequently |
| Business readiness | App loaded config and is ready for work | Must remain fast, stable, and side-effect free |

Select the check based on the operational question to answer. A `/health/live` endpoint may check internal process liveness; a `/health/ready` endpoint may confirm readiness to accept traffic. Docker merely records the exit code of the configured command without understanding the endpoint's business semantics.

## 3. Three Health States

Docker tracks three primary health states:

- **`starting`:** the container is initializing and does not yet have enough results to be marked healthy. Docker continues running scheduled checks.
- **`healthy`:** the most recent check passed. Periodic checks continue running.
- **`unhealthy`:** enough consecutive failures occurred per `retries`. The container may still be `running`.

### 3.1. `starting`

After a container starts, health status is typically `starting` until a check succeeds or counted failures hit the threshold. During `start_period`, failures before the first passing probe do not increment the failure counter toward `unhealthy`. This startup grace period gives the application time to run migrations, load data, or initialize dependencies.

`start_period` defines a startup window where failures receive special handling. If a check passes during `start_period`, Docker considers the container past startup; subsequent failures count toward `FailingStreak` even before `start_period` finishes.

### 3.2. `healthy`

Once a check exits with `0`, the status transitions to `healthy` and the consecutive failure counter resets. Subsequent checks keep running; `healthy` is not permanent.

If a later check fails, Docker increments `FailingStreak`. The container remains `healthy` until consecutive failures reach the configured `retries`.

### 3.3. `unhealthy`

Once consecutive failures reach `retries`, Docker transitions the status to `unhealthy`. This signals that the check command failed repeatedly within the allowed consecutive failure budget.

`unhealthy` does not mean the container stopped. You may observe:

- Container state is `running`.
- Health status is `unhealthy`.
- Main PID still exists.
- The application continues logging or holding connections, yet fails probes.

A subsequent passing probe can transition the status back to `healthy`. Always inspect history to determine whether the problem is ongoing, transient, or already recovered.

### 3.4. State Transition Flow

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Healthy: Probe succeeds
    Starting --> Unhealthy: Failure threshold reached
    Healthy --> Healthy: Probe continues succeeding
    Healthy --> Unhealthy: Consecutive failures reach threshold
    Unhealthy --> Healthy: Probe succeeds again
~~~

Health status reflects probe results. Container lifecycle states such as `created`, `running`, `exited`, or `dead` belong to a separate group of fields in `State`.

## 4. Healthcheck Exit Codes

Docker interprets health check command exit codes as follows:

| Exit Code | Meaning |
|---:|---|
| 0 | Check succeeded |
| 1 | Check failed |
| 2 | Reserved; should not be used |

If the command exceeds `timeout`, Docker treats the check as failed. Commands can also fail because the executable is missing, permissions are denied, hostnames fail to resolve, connections are refused, or the endpoint returns an error.

HTTP check example:

~~~bash
curl -f --max-time 2 http://localhost:8080/health
~~~

`-f` causes `curl` to exit non-zero on HTTP error responses; `--max-time` caps command duration. Configure the probe tool's own timeout to stay below or align with the overall healthcheck timeout.

A probe script should exit `0` when healthy and `1` when unhealthy. Do not return exit code `2` to represent custom states.

## 5. Reading Status with `docker ps`

### 5.1. Quick Status Check

Run:

~~~bash
docker ps
~~~

The `STATUS` column may display strings like:

~~~text
Up 4 minutes (healthy)
Up 2 minutes (health: starting)
Up 8 minutes (unhealthy)
~~~

These indicators quickly surface `unhealthy` or `starting` containers. `docker ps` shows only running containers by default; add `-a` to see stopped containers too:

~~~bash
docker ps -a
~~~

### 5.2. Filtering Containers by Health Status

Filter for `unhealthy` containers:

~~~bash
docker ps --filter health=unhealthy
~~~

Or filter for `healthy` containers:

~~~bash
docker ps --filter health=healthy
~~~

Health filters help assemble target lists for troubleshooting. Containers without a configured health check do not appear in these filters because they have no health status.

### 5.3. Formatting Multiple Fields

~~~bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Image}}"
~~~

This displays names, status, and images. When detailed probe history is needed, `docker ps` is insufficient; use `docker inspect`.

## 6. Reading `State.Health` with `docker inspect`

### 6.1. Viewing Full State

~~~bash
docker inspect api
~~~

In the container JSON, inspect:

- `State.Status`: lifecycle state such as `running` or `exited`.
- `State.Running`: whether the container process is running.
- `State.ExitCode`: exit code of the container process if it terminated.
- `State.Restarting`: whether the container is currently restarting.
- `State.Health`: object holding health status and probe history if configured on the image/container.

`State.Health` differs from `Config.Healthcheck`. `Config.Healthcheck` describes the configured check; `State.Health` records execution results while the container runs.

### 6.2. Reading Only Health Status

~~~bash
docker inspect --format '{{.State.Health.Status}}' api
~~~

Output is typically `starting`, `healthy`, or `unhealthy`. If the container has no health check, `State.Health` may be absent or `null`; never assume a container is healthy just because inspect prints no status.

### 6.3. Reading `FailingStreak`

~~~bash
docker inspect --format '{{.State.Health.FailingStreak}}' api
~~~

`FailingStreak` tracks the current consecutive failure count. A passing probe resets this counter. If a container was `unhealthy` and the most recent probe succeeded, status may have flipped back to `healthy` with `FailingStreak` reset to `0`.

Never look only at `FailingStreak` and ignore history. A value of `0` does not prove there were no prior failures; previous failures may still appear in the recent log entries.

### 6.4. Reading Healthcheck Configuration

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' api
~~~

Configuration fields can include:

- `Test`: probe command or test type.
- `Interval`: time between checks.
- `Timeout`: maximum time allowed for a single check.
- `Retries`: consecutive failures required to become `unhealthy`.
- `StartPeriod`: startup grace period.
- `StartInterval`: check interval during startup if supported by the Engine version.

Durations appear in nanoseconds in inspect JSON. Convert them to readable units when analyzing. Effective configuration may come from the image or runtime overrides passed when creating the container.

## 7. Reading Probe History in `State.Health.Log`

### 7.1. Structure of a Log Entry

Each entry in `State.Health.Log` typically includes:

| Field | Meaning |
|---|---|
| `Start` | Start timestamp of the check |
| `End` | End timestamp of the check |
| `ExitCode` | Exit code returned by the probe command |
| `Output` | stdout/stderr output captured by Docker for the check |

History shows not just the latest result, but several preceding results as well. Docker retains bounded history—usually only a handful of recent entries with capped output size. Do not treat health logs as long-term log storage.

### 7.2. Printing the Full Health Object

~~~bash
docker inspect --format '{{json .State.Health}}' api
~~~

Abbreviated example output:

~~~json
{
  "Status": "unhealthy",
  "FailingStreak": 3,
  "Log": [
    {
      "Start": "2026-12-01T08:10:00Z",
      "End": "2026-12-01T08:10:00Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    },
    {
      "Start": "2026-12-01T08:10:30Z",
      "End": "2026-12-01T08:10:30Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    },
    {
      "Start": "2026-12-01T08:11:00Z",
      "End": "2026-12-01T08:11:00Z",
      "ExitCode": 1,
      "Output": "HTTP probe returned 503"
    }
  ]
}
~~~

This illustrative example shows three consecutive probes returning exit code `1` with output `HTTP probe returned 503`. Timestamps and counts shown do not represent a specific production container.

### 7.3. Formatting History Line by Line

Use a Go template:

~~~bash
docker inspect --format '{{range .State.Health.Log}}{{printf "%s | %s | exit=%d | %s\n" .Start .End .ExitCode .Output}}{{end}}' api
~~~

Sample output format:

~~~text
2026-12-01T08:10:00Z | 2026-12-01T08:10:00Z | exit=1 | HTTP probe returned 503
2026-12-01T08:10:30Z | 2026-12-01T08:10:30Z | exit=1 | HTTP probe returned 503
2026-12-01T08:11:00Z | 2026-12-01T08:11:00Z | exit=1 | HTTP probe returned 503
~~~

If the template produces no output, confirm the container has a health check configured and that `State.Health.Log` contains entries.

### 7.4. Calculating Check Duration

Check duration can be estimated as `End` minus `Start`. If duration approaches `Timeout`, the probe may be stalling on a connection or slow response. If `Start` and `End` are close together with exit code `1`, the check likely failed fast due to connection refused, DNS errors, or failed check logic.

When comparing timestamps, account for time zones and UTC formatting. Do not treat a health check's end time as the exact instant the application first failed; they are distinct timestamps.

### 7.5. Output Is Truncated

Docker caps the output size stored per health check and keeps only a few recent results. Therefore:

- Do not print full configurations or environment variables into probe output.
- Do not assume history holds enough entries to investigate incidents hours or days old.
- Forward long-term metrics and logs to a dedicated observability platform.
- Emit concise output containing error codes and non-sensitive diagnostic info.

## 8. Reading History to Identify Root Causes

### 8.1. Analyzing Exit Codes and Output

Examples:

| Exit Code | Output | Investigation Direction |
|---:|---|---|
| 0 | OK | Probe passed |
| 1 | Connection refused | App not listening yet, restarted, or wrong port |
| 1 | Connection timed out | Network issue, overload, or unresponsive app |
| 1 | HTTP 503 | App refusing service or dependency not ready |
| 1 | Could not resolve host | DNS/service discovery issue or wrong hostname |
| 1 | command not found | Image lacks probe binary |
| 1 | permission denied | User running healthcheck lacks required permissions |
| 1 | context deadline exceeded | Probe or dependency exceeded wait timeout |

Output comes from the probe command itself, not a root-cause diagnosis from Docker. A `Connection refused` message could mean the app hasn't bound the port yet, bound the wrong interface, or just restarted; cross-check logs and process state.

### 8.2. Comparing Chronological Entries

Read entries chronologically to spot patterns:

- Every check fails: persistent outage or misconfigured probe.
- Failures followed by success: slow startup or brief transient disruption.
- Steadily increasing duration: application or dependency becoming overloaded.
- Changing exit codes: multiple issues overlapping within the same window.
- Identical repeated output: persistent misconfiguration or unrecovered dependency.

A single failed probe does not prove the service is broken. Look at `retries`, `FailingStreak`, current state, and recent history.

### 8.3. Correlating with Application Logs

~~~bash
docker logs --since=10m --timestamps api
~~~

Look for application logs between the `Start` and `End` timestamps of failed probes. For instance, if a health check reported `503` at `08:10`, inspect application and dependency logs around that time for migrations, pool exhaustion, timeouts, or restarts.

`docker logs` reads stdout/stderr per the container's logging driver and configuration. If the application logs solely to an internal file or uses a driver without readback support, query the corresponding log system.

### 8.4. Correlating with Restart Count and Process State

~~~bash
docker inspect --format '{{.State.Status}} {{.State.Restarting}} {{.RestartCount}} {{.State.ExitCode}}' api
~~~

If the container remains `running`, `RestartCount` is unchanged, and health status is `unhealthy`, the application process is alive but failing checks. If the container repeatedly exits and restarts, inspect exit codes, restart policy, and startup logs.

## 9. Tracking `health_status` Events via `docker events`

Docker Engine emits events when health status changes. Stream events for a container:

~~~bash
docker events --filter type=container --filter container=api
~~~

Look for events with actions related to `health_status`, such as transitions to `healthy` or `unhealthy`. Events help pinpoint exact transition times without polling `inspect` continuously.

You can bound the query window:

~~~bash
docker events --since=10m --until=1m --filter type=container --filter container=api
~~~

Time syntax follows Docker CLI duration or timestamp formats. If long-term tracking is needed, collect Docker events via an agent or monitoring system; the event stream does not keep unlimited history and events can be missed while no client is listening.

## 10. Configuring Healthchecks in Dockerfiles and Compose

### 10.1. `HEALTHCHECK` in a Dockerfile

Example:

~~~dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=30s \
  --timeout=3s \
  --start-period=15s \
  --retries=3 \
  CMD ["wget", "-q", "--spider", "http://127.0.0.1/"]
~~~

Docker stores this healthcheck configuration in the image config. Containers created from the image inherit it unless overridden at runtime.

You can disable an inherited health check using `HEALTHCHECK NONE` in a Dockerfile. Only disable it if the inherited check is unsuitable and another monitoring mechanism is in place.

### 10.2. `HEALTHCHECK` `CMD` and Shell Form

Exec form:

~~~dockerfile
HEALTHCHECK CMD ["wget", "-q", "--spider", "http://127.0.0.1/"]
~~~

Shell form:

~~~dockerfile
HEALTHCHECK CMD wget -q --spider http://127.0.0.1/ || exit 1
~~~

Exec form invokes the binary directly without needing a shell. Shell form runs inside the image's default shell, which helps when pipelines or shell conditionals are needed, provided a shell exists in the image.

### 10.3. Overriding in Docker Compose

Compose lets you declare health checks per service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

Use `CMD-SHELL` when shell features are required:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://localhost:8080/health || exit 1"]
  interval: 30s
  timeout: 3s
  retries: 3
  start_period: 20s
~~~

`CMD` passes arguments directly. `CMD-SHELL` executes through the container's default shell, typically `/bin/sh` on Linux. Verify that both the shell and probe binary exist in the image.

### 10.4. Timing Parameters

| Parameter | Role | Configuration Question |
|---|---|---|
| `interval` | Time between checks | How quickly must failures be detected? |
| `timeout` | Max time allowed per probe | How long does a healthy probe normally take? |
| `retries` | Consecutive failures before `unhealthy` | How many transient failures should be tolerated? |
| `start_period` | Startup grace period | How long does the app need to become ready initially? |
| `start_interval` | Check interval during startup (where supported) | Should startup readiness be checked more frequently? |

Common Docker defaults are `interval: 30s`, `timeout: 30s`, `retries: 3`, and `start_period: 0s`. Check documentation for your actual Engine/Compose version, especially for `start_interval`, whose support depends on version.

### 10.5. Calculating Total Time Before `unhealthy`

Suppose:

- `interval` is 30 seconds.
- `timeout` is 3 seconds.
- `retries` is 3.
- `start_period` is 20 seconds.

Once past startup, three consecutive failures transition the status to `unhealthy`. Exact transition timing depends on probe scheduling and individual check durations; do not simply sum parameters and treat the result as an exact deadline.

When designing checks, balance fast detection against tolerance for brief transient glitches. Overly short intervals spawn excessive probe processes and add load; overly low retries cause false `unhealthy` flaps during brief latency spikes.

## 11. Healthchecks and `depends_on` in Docker Compose

### 11.1. Waiting for a Healthy Dependency at Startup

Compose can wait until a dependency reaches `healthy` before starting a dependent service:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: use-a-secret-in-real-deployment
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "orders", "-d", "orders"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    image: registry.example.com/team/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

`service_healthy` requires the dependency to pass its health check before Compose starts the dependent service. This solves startup ordering and initial readiness during `docker compose up`.

### 11.2. Not Continuous Inter-Service Supervision

Once `api` is running, if `db` later becomes `unhealthy`, Compose does not re-evaluate `depends_on` to stop or restart `api`. The application must handle connection retries and dependency recovery throughout its lifecycle.

A database health check does not prove all database operations succeed either. `pg_isready` verifies that PostgreSQL accepts connections; it does not verify credentials, schemas, permissions, or application migrations.

### 11.3. Healthchecks Do Not Automatically Restart Containers

Docker marks a container `unhealthy` without automatically restarting it solely because checks failed. Restart policies react to container process exits per configured rules; they are not health-driven restart controllers.

If an application stays `running` while `unhealthy`, investigate and apply an appropriate recovery strategy. Avoid adding unbounded automated restart loops that mask configuration bugs or cause crash loops.

## 12. Distinguishing Healthcheck, Readiness, and Liveness

Orchestration platforms often define separate probe types:

| Concept | Purpose | On Failure |
|---|---|---|
| Docker healthcheck | Records result of a container-level check | Container turns `unhealthy` after enough failures |
| Readiness probe | Determines if a Pod should accept new traffic/work | Pod is typically removed from service endpoints |
| Liveness probe | Determines if a container needs restarting because it is wedged | Kubelet may restart the container after threshold failures |
| Startup probe | Gives slow-starting apps time before other probes run | Kubelet delays readiness/liveness checks per config |

A Docker health check is not automatically equivalent to both readiness and liveness. In Kubernetes, `readinessProbe`, `livenessProbe`, and `startupProbe` carry distinct semantics; avoid pointing all of them to a single endpoint if their conditions differ.

For example, if an application briefly loses database connectivity while its process remains healthy, readiness can return false to stop receiving traffic while liveness remains true to avoid pointless restarts.

## 13. Common Healthcheck Design Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Container `unhealthy` right after startup | `start_period` too short or check unsuitable | Measure actual startup time and adjust `start_period` |
| Probe always fails with `command not found` | Minimal image lacks `curl`/`wget`/shell | Use an available probe binary or minimal tool |
| Container `healthy` even though API fails requests | Probe checks only process or TCP port | Check an endpoint reflecting true readiness |
| False `unhealthy` under heavy load | `timeout` too low or probe competes for resources | Set sensible timeouts and lower probe cost |
| Dependency suffers extra load | Health check runs heavy queries or polls too often | Use lightweight, cached, or dedicated check endpoints |
| Health check leaks secrets | Output or command includes credentials | Never print secrets; use safe outputs and secret mechanisms |
| Container `unhealthy` yet still `running` | Health check only updates status | Read logs, events, and remediate per operational policy |
| Restart count stays 0 while `unhealthy` | Confusing health status with restart policy | Distinguish process exits from probe failures |
| No probe history in `inspect` | Container has no health check or hasn't run one yet | Inspect `Config.Healthcheck` and `State.Health` |
| Probe logs are too vague | Script returns error code without safe context | Emit brief non-sensitive status codes and messages |

## 14. Workflow for Investigating an Unhealthy Container

When a container transitions to `unhealthy`, follow these steps:

1. **Identify the container and lifecycle state.** Run `docker ps -a` to see `running`, `exited`, or `restarting`.
2. **Read health status.** Use `docker inspect` for `State.Health.Status` and `FailingStreak`.
3. **Read probe history.** Inspect `Start`, `End`, `ExitCode`, and `Output` from recent checks.
4. **Read probe configuration.** Check `Config.Healthcheck`, `interval`, `timeout`, `retries`, and `start_period`.
5. **Correlate application logs.** Look for errors in the same time window as failed checks.
6. **Check dependencies.** Verify DNS, network, database, broker, and required services.
7. **Check resources.** Inspect CPU, memory, PIDs, file descriptors, and host condition.
8. **Check Docker events.** Find exact times of `healthy`/`unhealthy`, `die`, or `restart` transitions.
9. **Test the probe command manually inside the container.** Only if the container has resources and the probe command is safe.
10. **Execute recovery.** Fix configuration, restore dependencies, or deploy a fix rather than blindly restarting to clear symptoms.

Combined diagnostic commands:

~~~bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.Health.Status}} {{.State.Health.FailingStreak}}' api
docker inspect --format '{{json .State.Health.Log}}' api
docker inspect --format '{{json .Config.Healthcheck}}' api
docker logs --since=10m --timestamps api
docker stats --no-stream api
docker events --since=10m --filter type=container --filter container=api
~~~

If a container lacks a health check, `State.Health` fields will not exist. Inspect `Config.Healthcheck` and `State` before querying subfields.

## 15. Practice Lab: Reading Health Status and History

This lab uses a web server with a checkable endpoint. Requires Docker Engine and a compatible lab image.

### Step 1: Create a Container with a Healthcheck

~~~bash
docker run -d \
  --name health-lab \
  --health-cmd='wget -q --spider http://127.0.0.1/ || exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  --health-start-period=5s \
  nginx:alpine
~~~

`nginx:alpine` includes `wget` in most Alpine builds; if your image lacks it, substitute an available probe tool.

### Step 2: Check Status

~~~bash
docker ps --filter name=health-lab
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-lab
~~~

Wait a few check intervals. The container starts in `health: starting` and transitions to `healthy` once the web server responds.

### Step 3: Read History

~~~bash
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

Observe timestamps, exit codes, and output for each check. Passing checks return exit code `0`.

### Step 4: Simulate Probe Failures

In a lab environment, use a container pointing at a nonexistent endpoint to observe non-zero exit codes. An existing container's health check cannot simply be mutated by re-running `docker run`; create a second lab container with a failing probe to compare:

~~~bash
docker run -d \
  --name health-lab-fail \
  --health-cmd='wget -q --spider http://127.0.0.1:9999/ || exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  nginx:alpine
~~~

After enough failed checks, inspect status and history:

~~~bash
docker inspect --format '{{.State.Health.Status}} {{.State.Health.FailingStreak}}' health-lab-fail
docker inspect --format '{{json .State.Health.Log}}' health-lab-fail
~~~

Expected result is `unhealthy`, with probe entries showing non-zero exit codes. Exact transition timing depends on check scheduling.

### Step 5: Clean Up

~~~bash
docker rm -f health-lab health-lab-fail
~~~

Confirm both lab containers are removed. Never run this cleanup command against production application containers.

## 16. Healthcheck Operations Checklist

Before enabling health checks on a workload, verify:

- Probe checks a condition meaningful to the application.
- `running` and `healthy` are clearly distinguished.
- Probe command exists in the image and runs with appropriate permissions.
- `CMD` or `CMD-SHELL` matches shell availability.
- `interval`, `timeout`, `retries`, and `start_period` fit real startup times and load.
- Probe is lightweight, bounded by timeout, and side-effect free.
- Output never contains passwords, tokens, cookies, or sensitive data.
- Team knows how to read `State.Health.Status`, `FailingStreak`, and `Log`.
- Team recognizes Docker's bounded probe history and uses long-term metrics/logs.
- Health check signals are correlated with app logs, Docker events, and restart counts.
- No false assumption that `unhealthy` automatically restarts containers.
- `depends_on: service_healthy` is used only for startup ordering.
- Probe has been tested across success, failure, timeout, and recovery scenarios.
- In Kubernetes, readiness, liveness, and startup probes are designed for their respective roles.

## 17. Conclusion

A healthcheck is a periodic check Docker executes inside a container to record `starting`, `healthy`, or `unhealthy` status. `docker ps` provides a quick overview; `docker inspect` exposes `State.Health.Status`, `FailingStreak`, and `Log` history with start/end times, exit codes, and output.

When investigating, inspect probe history alongside `Config.Healthcheck`, application logs, Docker events, restart counts, and resource usage. Exit code `0` means success and `1` means failure; timeouts also count as failures. Because Docker's health history is limited, forward key logs and metrics to long-term observability systems.

Health checks report only the outcome of the configured test. Becoming `unhealthy` does not stop or restart a container automatically; restart policies govern process exits independently. Combining lightweight, purpose-built probes with sensible intervals, safe output, and systematic troubleshooting enables operators to detect and understand container issues early.
