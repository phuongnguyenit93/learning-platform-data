# Restart Policies: no, on-failure, always, and unless-stopped

## 1. Why Do Containers Need Restart Policies?

In Docker, a container can stop because its main process exits, the application crashes, it runs out of memory, an operator stops it manually, or the Docker daemon restarts. If a human had to run `docker start` every time a process exited, a web service or queue worker could suffer unnecessary downtime. A **restart policy** configures Docker Engine to decide *whether to automatically restart a container* under specific conditions.

In the **Runtime Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, restart policies connect directly to Docker Engine architecture and container lifecycle. When packaging applications with Dockerfile/BuildKit, deploying with Compose, setting resource limits, or troubleshooting operations, you need to understand both daemon-driven restarts and scenarios where the application still needs its own recovery logic.

This lesson focuses on **the four Docker Engine policies for standalone containers**:

- `no`: do not automatically restart.
- `on-failure`: automatically restart when the process exits with a non-zero exit code; retry count can be capped.
- `always`: attempt to keep the container running whenever it stops, including across daemon restarts per Docker rules.
- `unless-stopped`: similar to `always`, except it respects intentional manual stops across daemon restarts.

> **Terminology note:** `docker restart container-name` is an **imperative command invoked by an operator** to stop and then start a container again. It differs from `--restart=...`, which is an **automatic policy** stored in the container configuration.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish the four policies when a process exits cleanly, fails, or is manually stopped.
2. Choose an appropriate policy for long-running services, batch jobs, test containers, and maintenance scenarios.
3. Configure policies at `docker run`/`docker create`, modify them with `docker update`, and declare them in Docker Compose.
4. Inspect status, restart counts, exit codes, logs, and detect crash-looping containers.
5. Understand the boundaries of restart policies regarding `unhealthy` apps, data durability, resources, and host failures.

## 2. Where Does Restart Policy Fit in the Container Lifecycle?

Docker Engine receives container creation/startup requests from the Docker CLI or SDKs over the Docker API. **A restart policy belongs to container configuration managed by the daemon**, not a loop inside an application's shell script.

While a container is running, its main process (PID 1 in a Linux container) can terminate. The daemon inspects the exit result and saved policy to determine whether to schedule a restart or leave the container `exited`.

```mermaid
flowchart TD
  A["Container started and monitored by Docker"] --> B{"Main process exited?"}
  B -->|No| C["Container stays running"]
  B -->|Yes| D["Docker checks exit code, stop reason, and restart policy"]
  D -->|No restart needed| E["Container in exited state"]
  D -->|Restart required| F["Docker attempts restart"]
  F --> G{"Started successfully?"}
  G -->|Yes| A
  G -->|No or retry limit reached| H["Check status, events, and logs"]
```

To avoid misunderstanding the mechanism, keep three conditions in mind:

- **The container must have started and been successfully monitored by the daemon.** Docker Engine documentation notes roughly **10 seconds of successful runtime** before a restart policy fully takes effect. Consequently, a container failing immediately at startup may not retry exactly as imagined; verify behavior on your actual Engine version.
- **Manual stops behave differently from process self-exits.** `docker stop` is an explicit operator signal. Docker avoids immediately restarting the container just because `always` is set; that policy has separate rules when the daemon restarts.
- **Restarting runs *that exact container* again.** It does not rebuild the Dockerfile, pull a new image, change ports/mounts/env created earlier, or migrate the service to another host.

A container can remain `running` while the application inside is no longer serving properly. Restart policies watch process exit, **not replacing healthchecks, readiness probes, or application monitoring**.

## 3. Comparing the Four Policies

### 3.1. Quick decision table

| Policy | When PID 1 exits `0` | When PID 1 exits non-`0` | When daemon restarts | Typical use case |
| --- | --- | --- | --- | --- |
| `no` | Does not auto-restart | Does not auto-restart | Does not auto-start due to policy | One-off jobs, labs, or maintenance requiring manual control |
| `on-failure` | Does not auto-restart | Retries up to optional retry limit | Does not use `always`-style daemon-restart recovery | Batch jobs safe to retry on failure |
| `always` | Yes, when monitoring criteria met | Yes, when monitoring criteria met | Starts container per policy, even if previously stopped manually with `docker stop` | Services that must stay running |
| `unless-stopped` | Yes, when monitoring criteria met | Yes, when monitoring criteria met | Starts containers meant to be running; manually stopped containers stay stopped | Long-running services respecting maintenance stops |

This table describes typical behavior for **standalone containers** when the Docker daemon operates normally. Lifecycle timing, runtime errors, `on-failure` retry limits, manual stops, and Engine startup behavior can influence actual outcomes.

### 3.2. `no` — do not automatically restart

`no` is the default policy if `--restart` is omitted. After the main process exits, the container stays `exited` (unless auto-removal applies); operators can inspect logs and exit codes and restart manually.

```bash
docker run -d \
  --name restart-no-demo \
  --restart=no \
  nginx:alpine

docker inspect --format \
  '{{.HostConfig.RestartPolicy.Name}}' \
  restart-no-demo
```

The expected policy output is `no`. If stopped manually:

```bash
docker stop restart-no-demo
docker ps -a --filter name=restart-no-demo
docker start restart-no-demo
```

`docker start` is a manual operation, so it still works when the policy is `no`. Policy `no` simply tells Docker **not to trigger restarts automatically** under this policy.

**Use when:** learning container lifecycle, running one-off commands, maintenance tasks, or cases where an external scheduler decides subsequent runs. Do not use by default for services requiring automatic process recovery unless an alternative mechanism exists.

### 3.3. `on-failure` — retry when the process reports an error

`on-failure` instructs Docker to attempt a restart if **the main process finishes with a non-zero exit code**. If the process exits with code 0, Docker treats it as a clean completion and does not restart under this policy.

Syntax:

```bash
docker run --restart=on-failure IMAGE
docker run --restart=on-failure:3 IMAGE
```

In `on-failure:3`, `3` is the **maximum number of restarts** Docker is permitted to attempt under the policy, in addition to the initial run. Do not confuse this with three runs total. Limiting retries avoids infinite loops on persistently failing jobs; however, it is not a sophisticated business-level retry framework classifying error types.

**Use when:** processing tasks that can fail transiently, data imports, or jobs safe to re-run that are designed to be *idempotent* (re-running does not cause duplicate unwanted side effects). Do not rely on this policy to fix permanently invalid input or unmonitored application bugs.

Key note: Docker `on-failure` **is not** a mechanism to restart containers automatically after a daemon restart. If the requirement is "the service must come back after a host/daemon reboot", evaluate `always` or `unless-stopped`.

### 3.4. `always` — always attempt to restart

`always` suits long-running service containers where Docker should try restarting whenever the process exits, regardless of whether the exit code is 0 or non-zero. When the daemon restarts, this policy also lets Docker start the container per policy rules.

```bash
docker run -d \
  --name restart-always-demo \
  --restart=always \
  nginx:alpine
```

If you run `docker stop restart-always-demo`, the container **does not immediately start back up** while the current daemon remains running: Docker recognizes the manual stop. However, if the daemon restarts later, `always` can start the container again even though you stopped it manually beforehand. Pay close attention to this during maintenance windows.

**Use when:** a service must return after a Docker daemon restart and your organization does not require preserving manual stop state across daemon restarts. Pair it with crash-loop monitoring, resource limits, and application error handling.

### 3.5. `unless-stopped` — always running, unless intentionally stopped

`unless-stopped` behaves like `always` when a running container's process exits. The crucial difference is that **if you stopped the container manually, Docker respects that decision even after the daemon restarts**.

```bash
docker run -d \
  --name restart-unless-demo \
  --restart=unless-stopped \
  nginx:alpine
```

For example, stop `restart-unless-demo` for maintenance:

```bash
docker stop restart-unless-demo
docker ps -a --filter name=restart-unless-demo
```

If the Docker daemon restarts during maintenance, the manually stopped container remains stopped instead of starting up solely due to this policy. To bring the service back, run `docker start restart-unless-demo` or deploy through your tooling.

**Use when:** long-running services such as APIs, workers, or databases must recover from process crashes while honoring operator stops across Docker daemon restarts.

After testing these three policy examples, remove the demo containers if you created them. This applies strictly to the lab containers named here:

```bash
docker stop restart-no-demo restart-always-demo restart-unless-demo
docker rm restart-no-demo restart-always-demo restart-unless-demo
```

If any example was not run, commands for nonexistent containers will report not found; clean up only containers you created. Do not run wildcard bulk removal commands on hosts serving other workloads.

## 4. Detailed Comparison of Manual Stop vs. Daemon Restart

Given a container that has run successfully, distinguish three events:

1. **Process exits on its own**: application exits normally, crashes, or terminates due to runtime conditions; Docker applies policy based on exit code and state.
2. **Operator runs `docker stop`**: intentional stop; Docker does not immediately reverse the stop command.
3. **Docker daemon restarts after manual stop**: the difference between `always` and `unless-stopped` becomes clear.

| Scenario | `no` | `on-failure` | `always` | `unless-stopped` |
| --- | --- | --- | --- | --- |
| App exits code 0 while running | Stays stopped | Stays stopped | Attempts restart | Attempts restart |
| App exits code 1 while running | Stays stopped | Retries up to limit | Attempts restart | Attempts restart |
| User runs `docker stop` | Stopped | Stopped | Stopped, does not restart immediately | Stopped, does not restart immediately |
| Daemon restarts later after manual stop | Stays stopped | Does not auto-start under this policy | May be restarted by Docker | Stays stopped |
| User runs `docker start` after stop | Starts as requested | Starts as requested | Starts as requested | Starts as requested |

> **Common misconception:** `unless-stopped` does not mean "any `exited` container will never restart again." It distinguishes between a container **explicitly stopped by an operator** and one the daemon needs to recover per policy. Inspect actual stop reasons and daemon restarts to explain observed state.

### 4.1. Restart policies do not start the Docker daemon itself

When the operating system reboots, something must **start the Docker daemon** before the daemon can recover containers according to their policies.

On a Linux host using systemd, whether the daemon starts on boot depends on `docker.service` enablement and system configuration. On Docker Desktop, whether the Desktop app/VM starts at login or reboot depends on Desktop settings and device policies.

Thus, never assume "setting `--restart=always` guarantees the container runs after reboot" if the daemon fails to start, images/storage are unreachable, or host resources are exhausted.

### 4.2. Stopping due to resource exhaustion

A container can be killed by OOM (out-of-memory). When the process dies with a non-zero exit code, the matching policy can trigger a restart. However, **restarting does not increase RAM/CPU**; the container can hit OOM repeatedly.

Inspect:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME

docker stats --no-stream CONTAINER_NAME
```

Replace `CONTAINER_NAME` with the actual name or ID. `OOMKilled=true` is a strong signal, yet combine it with daemon logs and host resource data; do not deduce every exit code `137` is definitely OOM.

## 5. Configuring Policy at Container Creation

You can pass `--restart` with `docker run` or `docker create`. The policy is saved in container configuration and applied by the daemon once the container has started.

### 5.1. With `docker run`

Example running Nginx with `unless-stopped`, publishing the port only on loopback for local lab testing:

```bash
docker run -d \
  --name policy-web \
  --restart=unless-stopped \
  --memory=256m \
  --cpus=1 \
  -p 127.0.0.1:8086:80 \
  nginx:alpine

docker ps --filter name=policy-web
curl -I http://127.0.0.1:8086/
```

Command parts:

- `-d`: daemon runs container in detached mode.
- `--name policy-web`: assigns an easy-to-find name.
- `--restart=unless-stopped`: saves auto-restart policy.
- `--memory=256m` and `--cpus=1`: experimental resource limits; if too tight for the workload, failures can occur.
- `-p 127.0.0.1:8086:80`: publishes web port via host loopback.

The restart policy does not affect port listening, registry connectivity, or Nginx readiness. Check those requirements separately.

### 5.2. With `docker create` followed by `docker start`

```bash
docker create \
  --name policy-created \
  --restart=on-failure:2 \
  alpine:3.21 \
  sh -c 'echo "start job"; sleep 12; exit 1'

docker inspect --format \
  'status={{.State.Status}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-created

docker start policy-created
```

When freshly created, the container is in `created` state. After `docker start`, the process runs; the script sleeps roughly 12 seconds and exits with code 1 so you can observe `on-failure` in the lab. This command fails **intentionally** to demonstrate max retries under `on-failure:2`. Never use this script as a real service.

Inspect afterward:

```bash
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  policy-created

docker logs --timestamps policy-created
docker ps -a --filter name=policy-created
```

Observed restart counts and states depend on when you check and whether the Engine has begun monitoring/applying the policy. To end practice before the job completes all runs:

```bash
docker stop policy-created
docker rm policy-created
```

### 5.3. Incompatible configurations

Docker normally disallows combining `--restart` with `--rm`: `--rm` requests automatic removal on exit, whereas a restart policy wants to retain the container to start it again.

**Invalid** example:

```bash
# Illustrates conflicting flags; DO NOT run as a practice step:
docker run --rm --restart=always alpine:3.21 echo hello
```

For one-shot jobs that should clean up afterward, use `--rm` and omit restart policies. For services that must restart, use `--restart=...` and let Docker keep the container object. If a job requires business-level or distributed retry logic, implement that in a job scheduler or the application rather than combining conflicting flags.

## 6. Changing the Restart Policy of an Existing Container

You do not need to delete and recreate a container merely to change its restart policy. Docker provides `docker update` to modify this setting on an existing container.

For example, while `policy-web` exists:

```bash
docker update --restart=always policy-web

docker inspect --format \
  'name={{.Name}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=unless-stopped policy-web
```

To disable automatic restarts:

```bash
docker update --restart=no policy-web
```

Notes:

- `docker update` changes **the restart policy configuration**, not a command forcing the application to start immediately.
- If a container is stopped and you want it running, run `docker start` after investigating why it stopped.
- If the container is managed by **Docker Compose**, editing it directly with `docker update` introduces drift between live state and `compose.yaml`. Update the Compose source file and deploy through Compose for lasting changes.
- If a policy is adjusted during an emergency, record the operational change so it is not unexpectedly overwritten on the next rollout.

### 6.1. Commands to inspect configuration and state

```bash
# Read raw policy configuration as JSON.
docker inspect --format '{{json .HostConfig.RestartPolicy}}' policy-web

# Show policy, max retry, restart count, and status.
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} retries={{.HostConfig.RestartPolicy.MaximumRetryCount}} restartCount={{.RestartCount}} state={{.State.Status}}' \
  policy-web

# View recent logs and follow new entries.
docker logs --tail 50 policy-web
docker logs --follow --tail 20 policy-web
```

`MaximumRetryCount` applies directly to `on-failure:N`. For other policies, do not interpret this value as a guarantee on how many times Docker will restart the container.

## 7. Declaring Restart Policies in Docker Compose

When an application spans multiple services, instead of passing `--restart` repeatedly on the CLI, declare policies in `compose.yaml` so team members and pipelines share one definition.

Example for a web service and a test job:

```yaml
services:
  web:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "127.0.0.1:8086:80"

  one_off:
    image: alpine:3.21
    command: ["sh", "-c", "echo done"]
    restart: "no"
```

Observations:

- `web` serves long-term, so it uses `unless-stopped`.
- `one_off` exits normally, so it uses `restart: "no"` to avoid repeatedly rerunning a completed job.
- **Always quote `"no"`** in YAML to prevent older YAML 1.1 parsers from interpreting `no` as boolean `false`. Quoting expresses a string unambiguously.
- Compose's `restart` applies to **containers created and managed by Compose** in standard Docker Engine deployments.

From the directory containing `compose.yaml`, validate and launch:

```bash
docker compose config
docker compose up -d
docker compose ps
```

If you change `restart: unless-stopped` to `restart: always`, running `docker compose restart` alone **is not enough** to apply the new configuration: it merely restarts existing containers rather than reconciling changed Compose configuration. Run `docker compose up -d` so Compose compares configuration and recreates containers as needed; to force recreation in a lab, use:

```bash
docker compose up -d --force-recreate
```

That command can cause brief disruption and affect availability. In production, use deployment workflows managing downtime, healthchecks, and data. Afterward, verify the policy on the live container:

```bash
docker compose ps

# With Compose v2 and a single-container service:
docker inspect --format '{{json .HostConfig.RestartPolicy}}' \
  "$(docker compose ps -q web)"
```

The last command uses **Bash/POSIX shell** command substitution. In PowerShell, quoting and command-output passing differ; capture the ID with `docker compose ps -q web` and pass it to `docker inspect` accordingly.

To tear down the Compose lab:

```bash
docker compose down
```

`docker compose down` stops and removes Compose-created containers and networks by default. **Do not add `--volumes`/`-v`** if volumes contain data you need to keep. In multi-service applications, a good restart policy never replaces startup ordering, connection retries, or dependency readiness checks.

### 7.1. Compose and Swarm do not use the same policy semantics everywhere

Compose's `restart:` field sets the container restart policy for regular Compose workflows. When deploying services on **Docker Swarm**, the platform uses task/service management with `deploy.restart_policy` carrying different semantics. Never assume Docker Engine `on-failure:3` and Swarm service retry behavior are identical.

This lesson only requires mastering the four **container/Engine-level** restart policies and the corresponding `restart` field in Compose.

## 8. Choosing the Right Policy

No single setting suits every workload. Before configuring, ask four questions:

1. Is the container a **continuously running service** or a **job that exits when finished**?
2. Does exit code `0` mean **successful completion requiring exit** or **unexpected shutdown**?
3. After an operator stops the container for maintenance, should it stay stopped if the daemon restarts?
4. If the application fails repeatedly, are monitoring, retry bounds, and alerts in place?

| Workload type | Common choice | Reasoning and accompanying conditions |
| --- | --- | --- |
| Labs, temporary command-testing containers | `no` | Easy to inspect logs/exit codes; full control over each run |
| One-off data import job | `no` or `on-failure:N` | Retry only if re-execution is safe and bounded |
| API/web server on a single Docker host | `unless-stopped` | Recovers from process crashes while honoring manual stops across daemon restarts |
| Continuous queue worker | `unless-stopped` or `always` | Worker must run continuously; message handling must be safe across restarts |
| Service that must return after daemon restart even if manually stopped | `always` | Suitable only if the team deliberately selects this rule and understands maintenance implications |
| Single-host database | `unless-stopped`, with volumes/backups | Restart recovers only the process; does not replace durability, recovery testing, or monitoring |
| Task triggered by external scheduler | `no` on job container | Scheduler manages schedule, retries, and idempotency |
| System needing automatic failover to another host on host failure | Requires orchestrator/HA | Docker restart policies only manage containers on the current Engine/host |

**Example 1: Long-running Java API.** If the JVM crashes with an error code, `unless-stopped` lets Docker try starting the process again. But if the JVM repeatedly fails due to bad config or unreachable database, you need logs/metrics/alerts and a root-cause fix; the policy only repeats the failure.

**Example 2: Bulk email job.** If it sends 60% of emails, crashes, and restarts, it may resend duplicate emails unless idempotency keys/checkpoints exist. Using `on-failure:3` makes sense only if the workflow tolerates re-runs.

**Example 3: Stopping a database for disk checks.** With `always`, the database can start back up if the daemon restarts. To keep the database down during maintenance, `unless-stopped` captures that intent more cleanly.

## 9. Observing and Troubleshooting Restarts

Setting a policy is configuration; operations requires checking whether **the container is genuinely stable**. A service restarting hundreds of times may briefly show `Up` without serving traffic.

### 9.1. Essential commands

```bash
# List both running and stopped containers.
docker ps -a

# Policy, restart count, state, exit code, and OOM.
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME

# View timestamped logs.
docker logs --timestamps --tail 100 CONTAINER_NAME

# Stream real-time container events.
docker events --filter container=CONTAINER_NAME

# Check current resource usage of a running container.
docker stats --no-stream CONTAINER_NAME
```

Replace `CONTAINER_NAME` with a container name or ID. `docker events` streams continuously; interrupt the terminal once you have observed enough. In multi-container setups, ship logs and events centrally instead of relying on inspecting individual hosts directly.

Key `docker inspect` fields:

| Field | Meaning |
| --- | --- |
| `.HostConfig.RestartPolicy.Name` | `no`, `on-failure`, `always`, or `unless-stopped` |
| `.HostConfig.RestartPolicy.MaximumRetryCount` | Retry cap if configured with `on-failure:N` |
| `.RestartCount` | Number of restarts recorded by the daemon for the container |
| `.State.Status` | `created`, `running`, `restarting`, `exited`, etc. |
| `.State.ExitCode` | Main process exit code from the relevant run |
| `.State.OOMKilled` | Indicator that the container stopped due to OOM kill as recorded by the Engine |
| `.State.Error` | Error message associated with container state when present |

**Note:** an increasing `RestartCount` does not prove the application is healthy. Some tools show "Up" right after a restart while the service still needs time to initialize.

### 9.2. Symptom and analysis table

| Symptom | Cause to check | First action |
| --- | --- | --- |
| Container stops and does not restart | `no` policy, exit code `0` with `on-failure`, retries exhausted, manual stop | `docker inspect` restart policy, state, exit code |
| Container stuck continuously `restarting` | App crash, misconfiguration, missing library, permission issue, OOM | `docker logs`, `docker inspect`, resources |
| Manually stopped container restarts after daemon restart | Policy is `always` | Check policy; consider `unless-stopped` for maintenance |
| `unless-stopped` container stays down after daemon restart | Previously manually stopped via `docker stop` or failed to start | Check operation history, daemon logs; start manually after verifying |
| `on-failure` did not retry as expected | Exited code `0`, retry cap hit, failed before monitoring window | Read `ExitCode`, `RestartCount`, uptime, and logs |
| Container running yet HTTP/DB failing | App not ready or `unhealthy` | Check healthcheck, endpoints, logs, and dependencies |
| Repeated crashes under 128 MiB RAM cap | OOM or app needs more RAM | Check `OOMKilled`, `docker stats`, RAM limits, and host |
| Service does not come up after reboot | Daemon/Desktop not running, disk/network unready, or wrong policy | Inspect Docker daemon status and host logs |

### 9.3. Restart policies do not act on `unhealthy`

Docker supports declaring a **healthcheck** to detect when a process is alive yet unresponsive. However, transitioning to `unhealthy` **does not make Docker Engine automatically restart the container just because `--restart=always` is set**.

Example container with an HTTP healthcheck:

```bash
docker run -d \
  --name health-web-demo \
  --restart=unless-stopped \
  --health-cmd='wget -q -O /dev/null http://127.0.0.1/ || exit 1' \
  --health-interval=10s \
  --health-retries=3 \
  nginx:alpine

docker inspect --format '{{json .State.Health}}' health-web-demo
```

Here the healthcheck runs **inside the container** and requires `wget` to exist in that specific image. If the image lacks that tool or exposes a different HTTP endpoint, the healthcheck may fail even while the main process runs fine. Verify image contents and test commands.

When a healthcheck fails, the `unhealthy` state enables monitoring/orchestration systems to act; standalone Docker Engine restart policies alone are **insufficient** to self-heal unhealthy apps. When unhealthy workloads must be replaced automatically, use an orchestrator or monitoring tooling with controlled recovery actions.

Lab cleanup:

```bash
docker stop health-web-demo
docker rm health-web-demo
```

## 10. Boundaries of Docker Restart Policies

Restart policies are useful yet have clear boundaries.

### 10.1. Cannot fix application errors

If the JVM reports missing environment variables, cannot find config, fails database connections, or lacks file permissions, restarting the container simply repeats the failure. Fix the Dockerfile, runtime configuration, image, network, volume, or underlying resource.

### 10.2. Do not replace application-level backoff/retry

Applications should implement appropriate retries for transient network I/O, client/queue exponential backoff, and idempotency for operations with side effects. Docker delays between container restarts, yet cannot distinguish "HTTP 503", "DB not ready", or "bad payload" if those conditions do not terminate PID 1 with corresponding exit codes.

### 10.3. Do not provide host/cluster-level high availability

If the entire host loses power, disk fails, daemon stops, or node disconnects, a restart policy cannot move the container to another host. Multi-host availability requires a scheduler/orchestrator, deployment strategy, shared/replicated storage/network, health/readiness probes, and monitoring.

### 10.4. Do not replace backups and data recovery

A container using a volume may restart with old data; restarting does not verify data consistency or recoverability. For databases, establish volume/backup procedures, migration checks, recovery drills, and access controls before relying on auto-restart.

### 10.5. Do not replace Dockerfile/BuildKit or image updates

Restarting a container never rebuilds the image, patches vulnerable dependencies, or pulls a newly pushed image under the same tag. Updating software requires build/scan/push pipelines and a workflow to **replace containers** with vetted images; restart policies only manage **existing container instances**.

## 11. Controlled End-to-End Practice

Perform the exercises below only in a lab environment. Before running, verify the Docker CLI points to the intended host:

```bash
docker version
docker context ls
```

### Lab A — Read policy and observe manual stop

Create a web container:

```bash
docker run -d \
  --name policy-web \
  --restart=unless-stopped \
  -p 127.0.0.1:8086:80 \
  nginx:alpine

docker inspect --format '{{json .HostConfig.RestartPolicy}}' policy-web
docker stop policy-web
docker ps -a --filter name=policy-web
```

Explain: why does `docker stop` not trigger an immediate restart even with `unless-stopped`? If the operator decides to start it again:

```bash
docker start policy-web
docker ps --filter name=policy-web
```

If you ran Section 5 and `policy-web` still exists, **do not recreate it with the same name**; reuse the existing container or clean it up before starting Lab A.

### Lab B — Update policy without changing container ID

Using the existing `policy-web` container:

```bash
docker inspect --format \
  'id={{.Id}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=always policy-web

docker inspect --format \
  'id={{.Id}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=unless-stopped policy-web
```

Compare container IDs before and after `docker update`, and explain why the policy updates without recreating the image, port bindings, or volumes.

### Lab C — Test bounded retries

Create a job exiting with code 1; wait for it to run and retry under `on-failure:2` in the lab environment:

```bash
docker create \
  --name policy-job \
  --restart=on-failure:2 \
  alpine:3.21 \
  sh -c 'echo "run job"; sleep 12; exit 1'

docker start policy-job

docker inspect --format \
  'state={{.State.Status}} restarts={{.RestartCount}} exit={{.State.ExitCode}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
  policy-job

docker logs --timestamps policy-job
```

Observe across runs over real time rather than drawing conclusions from an instant check. Explain why a job exiting with code 0 will not restart under `on-failure`. If the lab container is still running, stop it before removing:

```bash
docker stop policy-job
docker rm policy-job
```

Clean up the lab web container:

```bash
docker stop policy-web
docker rm policy-web
```

### Lab D — Evaluate a Compose configuration

Consider the following configuration:

```yaml
services:
  api:
    image: example/my-api:1.0
    restart: unless-stopped

  migrate:
    image: example/my-api:1.0
    command: ["java", "-jar", "migrate.jar"]
    restart: "no"
```

This is an illustrative model only; `example/my-api:1.0` is a fictional image name not guaranteed to exist in any registry. Explain:

1. Why is `unless-stopped` suitable for the long-running API?
2. If the `migrate` job succeeds and exits with code 0, which policy prevents it from re-running continuously?
3. If the job fails transiently, why not simply switch it to `always`?
4. What happens if an operator manually stops the API and then the daemon restarts?

## 12. Self-Check Questions

1. Distinguish `docker restart CONTAINER_NAME` from `docker update --restart=always CONTAINER_NAME`.
2. With `on-failure:3`, how does the max retry count differ from the initial run?
3. Does `on-failure` restart when the application exits with code 0? Why?
4. If a container using `always` is stopped with `docker stop`, does it start immediately within the same daemon session? What must you watch out for if the daemon restarts afterward?
5. How does `unless-stopped` differ from `always` during planned maintenance?
6. Why does a container showing `Up` not guarantee the service is healthy or ready?
7. Why cannot `--restart=always` replace multi-host orchestration?
8. For a Java worker that might reprocess the same message after a crash, why must restart policies be paired with idempotency?
9. When a container shows a high `RestartCount` and `OOMKilled=true`, which investigation step takes priority?
10. Why does pulling a newer `latest` image tag not update an existing container via restart alone?
11. In Compose, why might editing `restart:` and running only `docker compose restart` fail to apply the new configuration?
12. When would you choose `no` instead of `unless-stopped`?

**Key takeaway:** `no` leaves restart decisions to humans or external systems; `on-failure` retries when the process exits non-zero; `always` keeps the container running even across daemon restarts; `unless-stopped` adds respect for manual stops across daemon restarts. Configuring policies must go hand in hand with tracking logs, exit codes, healthchecks, resources, data protection, and safe deployment workflows.
