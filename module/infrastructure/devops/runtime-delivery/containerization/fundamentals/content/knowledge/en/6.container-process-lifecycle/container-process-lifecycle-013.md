# Running Containers and Managing the Process Lifecycle

## Restart Policies and Conditions Where Containers Do Not Automatically Restart

A restart policy configures the Docker daemon to automatically restart a container when its main process exits under selected conditions. This helps services recover from certain process failures or daemon restarts. However, a restart policy reacts only to the daemon-managed container lifecycle; it does not fix application bugs, guarantee service readiness, or resolve every situation preventing a container from starting.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package applications via images and layers, how runtimes spawn processes in isolated environments using namespaces and cgroups, and practice running images while managing resources, networking, storage, security, and deployment lifecycles. Understanding restart policies helps in designing resilient services, distinguishing process exits from health check failures or infrastructure startup errors, and avoiding restart loops that obscure incident root causes.

### 1. Where Do Restart Policies Operate in the Container Lifecycle?

The Docker daemon monitors a container's main process. When the main process exits, the daemon records its exit code and evaluates the configured restart policy. If policy conditions are met, the daemon starts the container again; otherwise, the container remains stopped.

```mermaid
flowchart TD
    A[Container created with restart policy] --> B[Daemon starts main process]
    B --> C{Main process still running?}
    C -->|Yes| D[Container running]
    D --> C
    C -->|No| E[Daemon records exit code and state]
    E --> F{Does policy allow restart?}
    F -->|Yes| G[Wait backoff then retry startup]
    G --> B
    F -->|No| H[Container exited]
```

Restart policies do not spawn a supervisor process inside the container. The Docker daemon manages restarts externally. The main process must still run in the foreground, handle signals, and return meaningful exit codes. If an application hits a logic bug while staying alive, the daemon cannot tell from process state alone that the service stopped serving traffic.

### 2. Docker's Four Restart Policies

Docker Engine provides four common options:

| Policy | Restart Condition | Behavior to Remember |
|---|---|---|
| `no` | Does not automatically restart | Default if no policy is configured |
| `on-failure` | Main process exits with non-zero exit code | Max attempts can be capped with `:max-retries`; does not auto-restart solely because the daemon restarted |
| `always` | Container exits for any reason | Automatically restarts; if manually stopped, restarts are deferred until the daemon restarts or the container is manually started |
| `unless-stopped` | Container exits for any reason, unless manually stopped and that stopped state persists | Similar to `always`, except manually stopped containers remain stopped across daemon restarts |

Policies can be declared when creating a container:

```bash
# Default: do not auto-restart
docker run -d --name api-default my-company/api:1.0

# Restart when process exits with non-zero code
docker run -d --name api-retry \
  --restart on-failure:5 \
  my-company/api:1.0

# Always restart when container exits
docker run -d --name api-always \
  --restart always \
  my-company/api:1.0

# Keep stopped state if operator explicitly stopped the container
docker run -d --name api-managed \
  --restart unless-stopped \
  my-company/api:1.0
```

`on-failure:5` lets Docker attempt up to five restarts under that policy after the process exits with a non-zero code. This cap is not a lifetime run limit across the container's entire existence; once the application runs stably past Docker's threshold, the restart tracking cycle resets.

### 3. Exit Code Governs `on-failure`

`on-failure` restarts only when the main process exits with a non-zero exit code. If a command finishes cleanly with `0`, the container stops and this policy does not restart it.

Example of a one-shot container task:

```bash
# Exits cleanly with exit code 0
docker run --name report-once \
  --restart on-failure:3 \
  alpine:3.20 sh -c 'echo report generated; exit 0'

# Container stays in exited state after command completes
docker ps -a --filter name=report-once
```

A batch job completing successfully should exit and preserve its output for external systems to read. Setting `always` on a batch task would cause even a successful run to re-execute continuously, creating an unwanted loop.

Conversely, if the application returns an error code:

```bash
docker run --name report-retry \
  --restart on-failure:3 \
  alpine:3.20 sh -c 'echo failed >&2; exit 2'
```

Docker attempts restarts per policy. Once the retry limit is reached, the container stops auto-restarting and requires an operator or orchestrator to investigate the cause.

Common exit codes:

| Exit Code | Common Interpretation | How to Verify |
|---|---|---|
| `0` | Process terminated successfully | Check whether the workload is meant to be a one-off task |
| `1` or other non-zero | Application reported an error per its convention | Read logs and application documentation |
| `137` | Commonly corresponds to `SIGKILL` (128 + 9) | Check `.State.OOMKilled`, `oom` events, kernel logs, and manual kills |
| `143` | Commonly corresponds to `SIGTERM` (128 + 15) | Check who sent the signal and how the app terminated |

An exit code alone does not pinpoint root cause. For example, `137` can result from an OOM kill, an operator issuing `SIGKILL`, or another component terminating the process. Combine state, logs, and events before drawing conclusions.

### 4. Successful Startup Threshold and Backoff

Docker activates restart policy tracking only after a container starts successfully and runs for at least roughly 10 seconds. This threshold avoids treating an incomplete startup as a stable workload entering normal restart cycles.

When a container repeatedly exits, Docker applies increasing wait delays between attempts (exponential backoff). The delay starts short, grows after each failed restart up to a maximum cap, and resets once the container runs stably long enough. This reduces pressure during crash loops and keeps the daemon from thrashing restarts.

This creates several operational consequences:

- A container exiting very quickly on its very first run may not enter the restart cycle as expected if it did not cross the successful-startup threshold.
- During repeated restarts, intervals between attempts grow; inspecting `docker ps` at a single instant may miss state transitions.
- A sufficiently long healthy run resets the backoff counter; subsequent failures begin a fresh retry cycle.
- Backoff does not replace `on-failure`'s retry cap; the two mechanisms address different aspects.

### 5. When Does a Container Not Restart Automatically?

There are several scenarios where a container does not restart even when operators expect self-recovery.

#### 5.1. Policy Disallows Restart for That Exit Code

With `no`, Docker never auto-restarts when the main process exits. With `on-failure`, exit code `0` counts as a successful completion, so the container does not restart. If a workload must run repeatedly even after succeeding, use an appropriate execution model such as a continuous service or a batch job scheduler.

#### 5.2. Container Was Manually Stopped

When an operator runs `docker stop`, Docker stops the container as requested. The restart policy is suppressed for that container until the daemon restarts or the container is started manually. This is intentional so the daemon does not immediately relaunch a container an operator explicitly stopped.

`always` and `unless-stopped` diverge upon daemon restart:

- With `always`, a manually stopped container can be started again when the Docker daemon restarts.
- With `unless-stopped`, Docker preserves the manual stop state across daemon restarts.

Example:

```bash
# Stop container per operational request
docker stop api-managed

# Inspect state
docker ps -a --filter name=api-managed

# Manually start to resume policy enforcement
docker start api-managed
```

`docker kill` differs from `docker stop`: it sends a signal directly to the process. If the process terminates, the restart policy evaluates the exit code and state per policy; do not assume all manual termination methods behave identically.

#### 5.3. `on-failure` Does Not Restart Simply Because the Daemon Restarted

`on-failure` focuses on the main process exiting with a non-zero exit code. It does not mean the container automatically restarts every time the Docker daemon or host reboots. If the requirement is for the container to start alongside the daemon, evaluate `always` or `unless-stopped` against your operational policy.

#### 5.4. Process Still Running While Application Stopped Working Properly

Restart policies watch for main process termination. If a server deadlocks, stops handling requests, or loses database connectivity while keeping PID 1 alive, the container stays `running`; Docker does not restart it merely because the app stopped serving business requests.

This scenario requires health checks, readiness/liveness probes, or orchestration-layer monitoring. Docker Engine records health status, yet an `unhealthy` result does not trigger standalone Docker restart policies automatically.

#### 5.5. Failure Occurred Before the Main Process Started

A restart policy cannot fix every container creation or startup error. Failures such as unpullable images, invalid mount configurations, missing networks, runtime namespace errors, an inactive daemon, or security policy denials prevent the main process from ever launching. Without a running process to monitor, a restart policy cannot substitute for fixing configuration or restoring infrastructure.

Inspect Docker CLI errors, `.State.Error`, daemon logs, and runtime events. If the error stems from a bad image/tag or missing secret/volume, fix deployment inputs before retrying.

#### 5.6. Retry Limit Reached

With `on-failure:max-retries`, once the capped number of restarts is exhausted, Docker stops retrying automatically. The container stays stopped and requires inspecting logs, exit codes, dependencies, and config. Raising retry limits without addressing root cause prolongs incidents and hides persistent errors.

### 6. Restart Policies and Health Checks Are Not the Same

Health checks run a test command to evaluate application health. Restart policies react to main process termination. The two mechanisms answer different questions:

| Scenario | Container State | Health Status | Does Docker Restart Policy Auto-Restart? |
|---|---|---|---|
| App running and health check passes | `running` | `healthy` | No restart needed |
| App running yet health check fails | `running` | `unhealthy` | No, not solely due to health check failure |
| Main process exits `0`, policy `on-failure` | `exited` | May stop updating | No |
| Main process exits non-zero, policy `on-failure` | `restarting`, then possibly `running` or `exited` | Depends on new run | Yes, if retries remain and policy conditions hold |
| Main process exits, policy `always` | `restarting`, then possibly `running` | Depends on new run | Yes, unless manual stop suppression applies |

Health check example:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1
```

If the probe fails three times, Docker marks the container `unhealthy`; the main process can still remain running. In standalone Docker, an external system must watch health status to decide whether to restart, roll back, shift traffic, or alert. Orchestrators like Kubernetes provide their own probes and controllers; do not conflate them with Docker restart policies.

### 7. Configuring or Updating a Restart Policy

At container creation:

```bash
docker run -d \
  --name inventory-api \
  --restart unless-stopped \
  my-company/inventory-api:3.1
```

On an existing container, update the policy with `docker update`:

```bash
# Switch to restart on failure, max 4 attempts
docker update --restart=on-failure:4 inventory-api

# Switch to always
docker update --restart=always inventory-api

# Disable automatic restarts
docker update --restart=no inventory-api
```

Inspect the policy:

```bash
docker inspect \
  --format '{{json .HostConfig.RestartPolicy}}' \
  inventory-api
```

Output normally includes the policy name and maximum retry count. Updating the policy does not modify the container's command, environment variables, volumes, networks, or image. To change application configuration, update deployment settings and recreate the container via your release process.

In Docker Compose, declare the `restart` attribute on a service:

```yaml
services:
  inventory-api:
    image: my-company/inventory-api:3.1
    restart: unless-stopped
```

Compose's `restart` setting maps to the container restart policy. In Swarm mode, `deploy.restart_policy` is an orchestrator service-level setting with service semantics; distinguish it from standalone container `restart` settings.

### 8. Monitoring Restart Counts and Finding Root Causes

Useful `docker inspect` fields:

- `.State.Status`: current state such as `running`, `restarting`, or `exited`.
- `.State.ExitCode`: exit code of the latest process termination.
- `.State.OOMKilled`: whether the engine recorded an OOM kill.
- `.State.Error`: error details associated with container state if any.
- `.RestartCount`: number of times the container has been restarted per the engine.
- `.HostConfig.RestartPolicy`: configured policy and retry cap.

Examples:

```bash
# View status, exit code, OOM flag, error, and restarts
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} restarts={{.RestartCount}}' \
  inventory-api

# View current policy
docker inspect --format '{{json .HostConfig.RestartPolicy}}' inventory-api

# View recent logs
docker logs --since 10m --timestamps inventory-api

# Stream container events
docker events --filter container=inventory-api
```

If a container restarts continuously, check:

1. Whether the effective command and `ENTRYPOINT`/`CMD` are valid.
2. Whether the app lacks environment variables, config files, secrets, or filesystem permissions.
3. Whether dependencies such as databases, DNS, or external APIs are reachable.
4. Whether exit codes and logs indicate app bugs, config errors, or delivered signals.
5. Whether `.State.OOMKilled`, memory limits, and cgroup metrics indicate memory exhaustion.
6. Whether the restart policy fits the workload and whether retry caps were hit.

An application can restart cleanly at the process level yet crash immediately afterward. Track run lifetime per attempt, health status, and restart count rather than merely checking status at a single instant.

### 9. Choosing Policies by Workload Type

| Workload Type | Typical Appropriate Choice | Rationale and Notes |
|---|---|---|
| Continuous API or worker | `unless-stopped` or `always` | Recovers from process crashes; choose based on whether manual stop should persist across daemon restarts |
| One-off batch task | `no` or `on-failure` | Preserves successful exit; retry on error only if re-execution is safe |
| Migration/schema update | Usually `no`, orchestrated by pipeline | Avoids unexpected repeated migrations; requires idempotency and strict ordering |
| Temporary debug utility | `no` | Does not resurrect after an operator ends the task |
| Service requiring operator review after failure | Capped `on-failure` or `no` | Prevents endless restart loops on bad config or data requiring intervention |
| Container managed by an external controller | Follow orchestrator model | Controller manages desired state, health, and rollouts at workload level |

No single policy fits every container. Evaluate whether the workload can safely re-run. For example, a job performing partial writes needs idempotency, checkpoints, or transactions before enabling automatic retries. If each execution creates irreversible side effects, restarts can worsen an incident.

### 10. Example: Distinguishing Process Failures from Health Check Failures

Consider two scenarios for an API:

**Scenario A — process exits with an error:** the server detects invalid config and exits with code `2`. With `on-failure:5`, Docker retries within the cap. If config remains unchanged, the server exits repeatedly until retries exhaust. The proper fix is reading logs, fixing the config or secret, and redeploying.

**Scenario B — process keeps running yet stops serving requests:** the server deadlocks and health checks fail repeatedly. The container retains PID 1 and `running` state; Docker marks health `unhealthy` yet does not auto-restart based on health check alone. Monitoring or an orchestrator must detect this and decide an action—improving health probes, fixing the app bug, or using an appropriate controller.

Both scenarios render the service unavailable, yet only Scenario A triggers a restart policy's exit condition. That is why process state, exit code, and health status must all be observed together.

### 11. Common Misconceptions

| Misconception | Reality |
|---|---|
| `always` means a container never stops | Operators can still stop it; the policy has specific rules for manual stops |
| `unless-stopped` is completely identical to `always` | A key difference appears when the daemon restarts after a manual container stop |
| `on-failure` restarts every time a container exits | Restarts only when the main process exits non-zero and retry limits remain |
| An `unhealthy` health check triggers Docker restart policies | Standalone Docker does not auto-restart merely because health status is unhealthy |
| Restart policies fix image or mount errors | Creation/startup errors before process launch require fixing configuration or infrastructure |
| Exit code `137` always means OOM | Can result from `SIGKILL` for several reasons; check `.State.OOMKilled` and logs |
| Continuous restarts always help services recover | If config or dependency issues remain unfixed, restarts create crash loops and extra load |
| Restart policies replace orchestration | Policies only manage single-container lifecycles; desired state, rollouts, placement, and health remediation span a wider scope |

### 12. Safe Design and Operational Workflow

1. **Identify workload type:** continuous service, batch job, migration, or ephemeral task.
2. **Choose policy by exit semantics:** decide when `0` versus non-zero exit codes warrant re-runs.
3. **Evaluate re-run safety:** ensure operations are idempotent or backed by transactions/checkpoints if retries can repeat side effects.
4. **Design shutdown:** handle `SIGTERM`, set an adequate stop timeout, and avoid PID 1 exiting before resource cleanup.
5. **Decouple health from process state:** use health checks and monitoring when processes stay alive while failing to serve.
6. **Cap retries:** set sensible limits on `on-failure`; never let persistent errors spin in silent infinite loops.
7. **Observe and alert:** track `RestartCount`, exit codes, `OOMKilled`, logs, events, and per-run uptime.
8. **Test stop scenarios:** test `0` exits, non-zero exits, `docker stop`, daemon restarts, and failing health checks in staging.
9. **Prepare intervention:** document when to halt restarts, fix config, roll back images, or require operator confirmation.

Restart policies form one layer of a container recovery strategy. They enable the daemon to relaunch processes under defined conditions, yet operate strictly within the lifecycle and exit-status bounds tracked by Docker. By distinguishing `no`, `on-failure`, `always`, and `unless-stopped`, understanding manual stop and daemon restart behavior, and combining process state with health monitoring, teams can pick the right policy per service without masking root faults or triggering unintended restart loops.
