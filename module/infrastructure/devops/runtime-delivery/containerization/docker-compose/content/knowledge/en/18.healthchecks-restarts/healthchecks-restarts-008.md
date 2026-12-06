# Choosing restart policies by requirement and understanding manual stop behavior

> **Chapter:** Health and Restarts  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. Practicing reproducible dev or integration-test stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A running API unexpectedly hits an error and its main process exits. Docker can restart the container automatically, yet whether it should depends on **the workload type** and **why the process exited**. A background worker that must keep processing jobs benefits from auto-restart; a migration job that already finished cleanly **must not** re-run forever; and a container intentionally stopped by an operator for maintenance must stay stopped.

In Docker Compose, `services.<service>.restart` configures **Docker Engine's** automatic container restart policy. Common values are `"no"`, `on-failure`, `always`, and `unless-stopped`. They react differently to **exit codes**, **manual stops**, **daemon restarts**, and **container removal**. Crucially, a container transitioning to **`unhealthy` does not mean its main process exited**, so standard restart policies **do not auto-restart a container merely because its healthcheck fails**.

This lesson covers the decision matrix, inspecting real state with Compose and Docker CLI, and a reproducible Alpine lab. All examples use dummy data, with no production passwords or resources.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe clearly what `restart: "no"`, `on-failure[:max-retries]`, `always`, and `unless-stopped` mean.
2. Distinguish a main process **exiting 0**, **exiting non-0**, being **manually stopped** via Docker, or the container being **removed/downed**.
3. Explain why `always` and `unless-stopped` behave differently after an operator stops a container and the Docker daemon subsequently restarts.
4. Distinguish **restart policies**, **healthchecks**, **`depends_on`**, **`deploy.restart_policy`**, and **`depends_on.<service>.restart`**.
5. Design suitable policies for APIs, workers, databases, migration jobs, test runners, and batch tasks.
6. Verify active policies with `docker compose ps -a`, `docker inspect`, `docker compose logs`, and `docker compose config`.
7. Handle restart loops safely without abusing restarts to mask application, configuration, secret, or storage bugs.

**Prerequisites:** Docker Engine or Docker Desktop with working Docker Compose V2:

```bash
docker compose version
docker version
```

Examples use Linux `alpine:3.20` containers in a Docker Engine/Compose project. If the image is not cached, the first run may require pulling it from a registry.

## 2. What does a restart policy control?

### 2.1. Docker monitors the container's main process

A container runs a **main process (PID 1 within its PID namespace)**. When the main process terminates, the container enters the `exited` state with an **exit code**. Docker Engine's restart policy then decides whether to start that container again.

```text
Docker Compose creates container
              |
              v
      Main process runs
              |
       +------+------+
       |             |
    Keeps          Exits
   running           |
       |         Exit code
       |          /     \
       |         0      != 0
       |          \     /
       |           v   v
       |    Docker Engine evaluates
       |       restart policy
       |           |
       |      +----+----+
       |      |         |
       |   Restart   Keep in
       |  container  exited state
       |
       +--> Healthcheck may flip healthy/unhealthy
            BUT is not a main-process exit event
```

Docker Engine enforces restart policies on **existing containers**. Compose declares the policy for a service and configures it when creating/updating the container. That does not mean Compose provides a health-watching controller that replaces broken containers like a full orchestrator.

### 2.2. Exit codes alone are not a full root cause

| Signal | What you can conclude | What NOT to over-infer |
|---|---|---|
| `exited (0)` | Main process exited with code 0 | Does not prove the job produced valid results; scripts can swallow errors |
| `exited (1)`, `exited (42)`... | Main process exited non-zero | Does not reveal whether the fault was DB, secrets, or app code; read logs |
| `exited (137)` | Process received SIGKILL in typical Linux contexts | Do not automatically assume OOM; could be `kill -9` or stop timeout |
| `unhealthy` | Configured healthcheck failed | Main process may still be running; restart policies do not trigger by default |
| `restarting` | Docker is executing a restart attempt | Does not mean the app recovered |
| `exited` after `docker compose stop` | Intentional stop occurred | Not treated as a crash needing immediate Engine restart |

Pinpointing root causes requires combining logs, container status, exit codes, and resource/config data. Restart policies react to only one piece of the picture.

## 3. Four restart policies in Compose

### 3.1. `restart: "no"` — do not auto-restart

```yaml
services:
  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo finished; exit 0"]
    restart: "no"
```

Docker Engine does not auto-restart the container under this policy, whether the process exits 0 or non-zero. This is also **the default** if no policy is declared.

Use for:

- Migration, data seeding, or bootstrap jobs with clear exit codes.
- Test runners or config validators meant to run once.
- Manual tasks whose failure should alert CI/operators rather than looping indefinitely.

**Quote `"no"`** so older YAML parsers do not treat `no` as a boolean instead of a string.

### 3.2. `restart: on-failure` — only on non-zero exit

```yaml
services:
  batch:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 12; exit 42"]
    restart: on-failure
```

Docker only auto-restarts when the main process terminates with a **non-zero exit code**, subject to Docker Engine rules. If the job exits `0`, the container is not re-run.

You can cap retry attempts:

```yaml
services:
  batch:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 12; exit 42"]
    restart: "on-failure:2"
```

`on-failure:2` permits up to **two automatic restarts** following failed runs, tracked by Docker Engine's restart manager counter and rules. Do not read `2` as "two runs total"; normally there is **the initial run** plus up to two restarts. If the task has side effects (sending emails, charging payments, altering schemas), each retry **re-runs the entire command**.

Choose `on-failure` when retrying transient failures **and the task is idempotent or guarded against duplicate effects**. Never use it as a default for migrations that risk leaving partial writes.

### 3.3. `restart: always` — keep running even on exit 0

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 30; exit 0"]
    restart: always
```

While Docker manages the container and its main process stops, `always` tries to start it again **even if the exit code was 0**. This fits services expected to **run continuously**: an early exit, even with code 0, is operationally abnormal.

However, `always` **does not mean Docker immediately fights manual stop commands**. Docker recognizes intentional stops and pauses the restart policy at that time. On Docker Engine, a manually stopped `always` container can start back up when the **Docker daemon restarts**, or when an operator starts it.

Thus, choose `always` if you want containers to recover after a daemon restart **even if manually stopped beforehand**. That is also a maintenance hazard: a service intentionally stopped can come back up after a host reboot or daemon restart.

### 3.4. `restart: unless-stopped` — like always, while honoring manual stops

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 30; exit 0"]
    restart: unless-stopped
```

For a running container, `unless-stopped` restarts on main process exit just like `always`. The key difference appears once you **intentionally stop** the container:

- Docker does not auto-restart immediately after `docker compose stop worker`.
- After a daemon restart, a container **manually stopped** under `unless-stopped` remains stopped rather than starting back up like `always`.
- An explicit start command from an operator or Compose brings it back up.

For services meant to run continuously while **preserving intentional maintenance stops** across daemon restarts, `unless-stopped` is typically the right choice.

### 3.5. Where does the syntax go?

```yaml
services:
  api:
    image: example/api:release
    restart: unless-stopped

  migration:
    image: example/api:release
    command: ["run-migrations"]
    restart: "no"
```

This is an **illustrative snippet**, not a runnable lab Compose file since `example/...` images are placeholders. `restart` sits **at the same level** as `image`, `command`, `environment`, and `healthcheck` under each service.

Never put `restart` at the root of `compose.yaml` expecting it to apply to all services.

## 4. Policy decision matrix by event

Assuming the container is managed by Docker Engine with the given policy and has not been removed:

| Event | `"no"` | `on-failure` | `always` | `unless-stopped` |
|---|---|---|---|---|
| Main process **exits 0** | No restart | No restart | Auto-restarts | Auto-restarts |
| Main process **exits non-0** | No restart | Auto-restarts (up to limit if set) | Auto-restarts | Auto-restarts |
| Operator runs **`docker compose stop`** | Stays stopped | Stays stopped | Stays stopped at stop time | Stays stopped at stop time |
| Docker daemon restarts after a **manual stop** | Stays stopped | Does not auto-start from daemon start | May auto-start again | **Remains stopped** |
| Docker daemon restarts while service was running | Not guaranteed to auto-start | Not for daemon-restart recovery | Mechanism to auto-start | Mechanism to auto-start |
| Healthcheck reports **unhealthy**, process running | No restart | No restart | **No restart from healthcheck** | **No restart from healthcheck** |
| `docker compose down` removes container | Container removed | Container removed | Container removed | Container removed |

**Matrix caveats:**

1. Rows on daemon restarts describe standard Docker Engine restart-policy behavior. Actual behavior also depends on the service/daemon, whether the container ever started cleanly, platform specifics, and system faults.
2. Restart policies only take effect **after Docker observes the container running successfully**. Docker docs cite **roughly 10 seconds** of uptime before a container is considered started cleanly. Never design around instant restart loops for processes failing config in the first microsecond.
3. Docker applies **increasing backoff delays** between restart attempts. Never assume restarts happen instantaneously or at a fixed interval.
4. `on-failure` is **not** a mechanism to boot containers automatically after a Docker daemon restart.
5. `docker compose up -d` is an **explicit operator command** that starts/creates services. It brings stopped services back up regardless of policy. Never confuse this operator action with automatic Engine restarts.

## 5. Manual stop is an operational signal, not a crash

### 5.1. How does `docker compose stop` work?

```bash
docker compose stop api
docker compose ps -a
```

For an existing `api` Compose service, `stop` tells Docker to stop the container **without removing it**. Docker sends a stop signal (typically SIGTERM on Linux, customizable per image/service) and waits a grace period before forcing termination if needed.

When an operator stops intentionally, the restart policy is **suppressed at that moment**. Otherwise `always` would immediately fight maintenance and cause a "stop then restart" loop, which Docker avoids by design.

Command comparison:

| Command | Primary effect |
|---|---|
| `docker compose stop SERVICE` | Stops the **existing container** without removing it |
| `docker compose start SERVICE` | Starts a stopped container without recreating from new config |
| `docker compose restart SERVICE` | Stops and restarts the service container on command; **does not apply new YAML/env** |
| `docker compose up -d SERVICE` | Brings service to running state; creates/recreates if config or image changed |
| `docker compose down` | Stops and **removes project containers/networks**; restart policies no longer have containers to act on |
| `docker compose pause` | Suspends processes inside the container; not a process exit event |
| `docker compose kill` | Sends a signal directly; does not replace normal graceful shutdown |

Note: the exit code resulting from a stop/kill can be non-zero in some contexts. Yet a **manual stop** is not treated as an app crash merely because its exit code is non-zero; the restart manager tracks intentional stops.

### 5.2. Practical difference between always and unless-stopped during maintenance

Suppose you pause a worker for database maintenance:

```bash
docker compose stop worker
```

- With `restart: always`: `worker` **does not come back immediately** after stopping. However, if the Docker daemon restarts later, the container can **start back up**, contrary to the original stop intent.
- With `restart: unless-stopped`: `worker` stays manually stopped **even across daemon restarts**.
- With `restart: on-failure`: a daemon restart is not a job failure needing retry; do not use this policy aiming to auto-recover services after reboot.

If maintenance strictly requires the worker to stay stopped until an explicit decision is made, use `unless-stopped` or an explicit deploy/feature-flag control rather than relying solely on having run `stop` once with `always`.

### 5.3. `down` differs from stop: no container remains to restart

```bash
docker compose down
```

`down` deletes Compose project containers. Afterward, the Docker daemon cannot apply restart policies to **containers that no longer exist**. You must recreate/start services via `docker compose up` or your deployment workflow.

By default `down` keeps named volumes, though it discards anything written inside a container's **writable layer**. **Never** add `-v` to `down` on stacks with PostgreSQL or important data unless you intentionally want to wipe volumes.

## 6. Healthchecks are not restart triggers

### 6.1. Two different status axes

A container has at least two distinct signals:

- **Process/container state:** `created`, `running`, `restarting`, `exited`, and related states.
- **Health status** (if `healthcheck` is configured): `starting`, `healthy`, `unhealthy`.

A container can be **`running` + `unhealthy`** at the same time. `restart: always` or `unless-stopped` does not kill/restart a container simply for being `unhealthy`.

```yaml
services:
  probe:
    image: alpine:3.20
    command: ["sleep", "3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 2
```

Here `sleep` keeps running while the healthcheck always exits 1. The container is marked `unhealthy` after enough attempts per healthcheck rules, **and does not auto-restart for that reason**. That differs from a `sleep` process exiting 1.

### 6.2. Why shouldn't every healthcheck failure force a restart?

A probe can fail because:

- A database or external network briefly dropped connectivity.
- System load pushed response latency past `timeout`.
- The healthcheck command has a wrong path or the image lacks `curl`/`wget`.
- File permissions or probe configuration are broken.

Restarting right away can worsen the incident: severing in-flight requests, piling load onto struggling dependencies, or re-running unsafe jobs. Healthchecks should measure true **target readiness/liveness**, and self-healing should follow a clear contract. External orchestrators may enforce different rules; **local Compose does not create such a controller automatically**.

### 6.3. `depends_on.condition: service_healthy` vs. restart

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
```

This makes Compose wait for `db` to be healthy **before starting `api`** in the dependency flow. It **does not** tell Docker Engine to restart `db` if healthchecks fail later, nor does it **guarantee** `api` restarts when `db` recovers.

Apps still must handle runtime disconnects: bounded retries, timeouts, reconnects, circuit breakers, and monitoring healthchecks.

## 7. Distinguishing `restart` where it appears in different places

### 7.1. `services.<name>.restart`: container restart policy

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
```

This lesson's core topic: how Docker Engine restarts a container when its process stops.

### 7.2. `depends_on.<dependency>.restart`: behavior when Compose updates a dependency

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

`depends_on.db.restart: true` is different: Compose can restart the **dependent** `api` service following certain **explicit Compose update/restart actions on `db`**. It does not mean "every time `db` restarts from a crash, Compose definitely restarts `api`."

### 7.3. `deploy.restart_policy`: a different deployment context

Compose Deploy Specification uses a block such as:

```yaml
services:
  api:
    image: example/api:demo
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
```

This belongs to the **deployment model**, which can be applied differently across runtimes and orchestration tools. Do not treat `deploy.restart_policy` as a drop-in equivalent to `restart: "on-failure:3"` across all local Docker Compose/Swarm/other runtimes. Pick the right field for your target runtime and verify actual behavior.

### 7.4. `docker compose restart`: an operator command, not a policy

```bash
docker compose restart api
```

This command is invoked by an operator **at that moment**. It does not govern future exits with 0/1, nor does it apply modified `environment`/`env_file` or Compose configuration. When changing policies or environment variables, use `docker compose up -d` so Compose reconciles config and recreates containers when needed, rather than assuming `restart` reloaded the new YAML.

## 8. Matrix for choosing restart policies by workload

| Service type | Starting suggestion | Why | Additional requirements |
|---|---|---|---|
| Continuously running HTTP API | `unless-stopped` or `always` | Must keep serving after unexpected process exit | Readiness, graceful shutdown, DB retries, monitoring |
| Continuous queue worker | `unless-stopped` | Background service that should honor maintenance stops | Idempotent jobs/proper acks, deduplication, backpressure |
| Database in dev/test Compose | `unless-stopped` (where appropriate) | Helpful if process stops unexpectedly | **Named volume**, healthcheck, backups; do not confuse restart with data recovery |
| One-shot migration/bootstrap | **`"no"`** | Success must leave exit 0; failures need inspection | `service_completed_successfully` for dependents, migration versioning/locks |
| Safely retryable batch job | `"on-failure:3"` or designed orchestration retries | Caps attempts on process errors | Idempotency, timeouts, alerting, stop conditions |
| One-off integration test runner | **`"no"`** | Must preserve exit code so CI detects pass/fail | CI checks exit code/artifacts, cleanup |
| Manual export/backup job | **`"no"`** unless retry is designed | Avoid re-running heavy-impact jobs automatically | Consistency checks, locking, scheduling, retention |
| Long-lived sidecar | `unless-stopped` depending on owner lifecycle | Supports a continuously running app | Owner dependency, matching network/volumes, coordinated restarts |
| Host monitoring agent | `always` when needing recovery after daemon restart even if stopped | Per specific operational need | Understand the risk of auto-starting after manual stop |

**No single policy is "best" for every service.** The core question is: "If the process terminates, is re-running the command safe and desired?" A 24/7 server differs fundamentally from a finite initialization job.

### 8.1. Stack example mixing multiple policies

```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    volumes:
      - db_data:/var/lib/postgresql/data
    # Needs init env vars, secrets, and a dedicated healthcheck.

  init:
    image: example/app:demo
    command: ["run-migrations"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/app:demo
    restart: unless-stopped
    depends_on:
      init:
        condition: service_completed_successfully

volumes:
  db_data: {}
```

This is an **architectural illustration**, not runnable as-is because `example/app:demo` and DB settings are incomplete. Key idea: finite init jobs must not loop forever; the API needs recovery; the DB needs persistent storage and dedicated readiness.

## 9. Lab: observing exit codes, manual stops, and unhealthy states

This lab runs **using only Alpine**, requiring no PostgreSQL, secrets, volumes, or network calls. Commands are chosen to highlight policy differences without risking real application data.

### 9.1. Project structure

Create a `compose-restart-policy-lab` directory and `compose.yaml` inside it:

```text
compose-restart-policy-lab/
  compose.yaml
```

### 9.2. Complete `compose.yaml`

```yaml
name: compose-restart-policy-lab

services:
  no_restart:
    image: alpine:3.20
    command: ["sh", "-c", "echo NO_RESTART_RUN; sleep 12; exit 42"]
    restart: "no"

  limited_retry:
    image: alpine:3.20
    command: ["sh", "-c", "echo LIMITED_RETRY_RUN; sleep 12; exit 42"]
    restart: "on-failure:2"

  success:
    image: alpine:3.20
    command: ["sh", "-c", "echo SUCCESS_RUN; sleep 12; exit 0"]
    restart: on-failure

  always_loop:
    image: alpine:3.20
    command: ["sh", "-c", "echo ALWAYS_RUN; sleep 12; exit 0"]
    restart: always

  unless_loop:
    image: alpine:3.20
    command: ["sh", "-c", "echo UNLESS_RUN; sleep 12; exit 0"]
    restart: unless-stopped

  unhealthy_probe:
    image: alpine:3.20
    command: ["sleep", "3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 2
      start_period: 0s
```

**Why `sleep 12`?** Docker enforces rules requiring a container to run successfully briefly before restart policies apply. Running long enough avoids skewing the test with processes dying near-instantly. **This is not a recommendation to put 12-second sleeps in production apps.**

**Expectations per service:**

| Service | Process exit | Policy | What to observe |
|---|---|---|---|
| `no_restart` | `42` | `"no"` | Runs once then `exited (42)` |
| `limited_retry` | `42` | `"on-failure:2"` | Restarts up to cap then stops |
| `success` | `0` | `on-failure` | Exits cleanly, **does not** restart |
| `always_loop` | `0` every 12s | `always` | Keeps restarting even on exit 0 |
| `unless_loop` | `0` every 12s | `unless-stopped` | Keeps restarting even on exit 0 until manually stopped |
| `unhealthy_probe` | `sleep` stays running | `unless-stopped` | Healthcheck turns `unhealthy` yet **does not** auto-restart |

**Lab guardrails:** `always_loop` and `unless_loop` loop continuously until you explicitly stop/down them. Run only in an isolated project and **clean up immediately after observing**; never leave loops running on shared hosts.

### 9.3. Validate model and start

In the lab directory:

```bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps -a
```

`config --quiet` catches YAML/syntax issues; `config` shows the normalized policies. Once started, processes run long enough for Docker to observe restart policies.

Run again:

```bash
docker compose ps -a
docker compose logs --no-color --tail=50
```

Do not expect fixed instant states: results depend on **when** you run the commands. `limited_retry` may be mid-retry; `always_loop` may be `running` or `restarting`; `unhealthy_probe` starts as `starting` before turning `unhealthy`.

### 9.4. Observing limited retries and exit codes

```bash
docker compose ps -a no_restart limited_retry success
docker compose logs --no-color limited_retry
```

Once `limited_retry` finishes its runs, automatic restarts are capped per `on-failure:2`. Logs show multiple `LIMITED_RETRY_RUN` lines (one per command execution).

To inspect actual Engine data, grab the container ID:

```bash
docker compose ps -a -q limited_retry
```

Replace `CONTAINER_ID` with the ID printed:

```bash
docker inspect --format 'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Expect `policy=on-failure`, `max=2`, `restarts` incrementing per auto-restart, and the final container state once attempts exhaust. **Counts depend on observation timing**, so inspect logs and timestamps too.

### 9.5. Proving exit 0 vs. restart policies

```bash
docker compose logs --no-color success always_loop unless_loop
docker compose ps -a success always_loop unless_loop
```

Here:

- `success` prints `SUCCESS_RUN` once and stops with code 0 because `on-failure` does not restart clean exits.
- `always_loop` and `unless_loop` print `ALWAYS_RUN` or `UNLESS_RUN` **multiple times** despite exiting 0, because both policies target continuous services.

If you check too early, you will only see one line; check again at later intervals rather than assuming the policy failed.

### 9.6. Manually stopping two auto-restarting services

```bash
docker compose stop always_loop unless_loop
docker compose ps -a always_loop unless_loop
```

Both are expected to **stay stopped** after the manual stop, rather than booting right back up. This proves `always` **does not fight a manual stop command** when issued.

**Do not restart the Docker daemon on a shared host just for this lab.** The deeper difference—`always` potentially starting back up after a daemon restart while `unless-stopped` preserves the manual stop—must be tested only in an isolated test environment if needed.

You can deliberately start both again:

```bash
docker compose start always_loop unless_loop
docker compose ps -a always_loop unless_loop
```

They resume looping per policy. Stop them again before concluding:

```bash
docker compose stop always_loop unless_loop
```

### 9.7. Proving unhealthy does not auto-restart a container

```bash
docker compose ps -a unhealthy_probe
docker compose logs --no-color unhealthy_probe
docker compose ps -a -q unhealthy_probe
```

Get the container ID and inspect health status specifically:

```bash
docker inspect --format 'state={{.State.Status}} health={{.State.Health.Status}} restarts={{.RestartCount}}' CONTAINER_ID
```

Only substitute the `unhealthy_probe` ID, because containers without healthchecks lack `.State.Health` in this format.

After enough healthcheck attempts, expect: `state=running`, `health=unhealthy`, `restarts=0`. The container keeps running `sleep 3600`; the Engine **does not** restart it for the healthcheck's `exit 1`.

If it still shows `health=starting`, not enough failures have occurred yet. If `sleep` exited after a very long session, status will differ; restart the isolated lab if needed.

### 9.8. Clean up the environment

```bash
docker compose down
```

After `down`, project containers are removed, so restart policies have nothing left to act on. The lab uses no data volumes; the Alpine image remains cached. Do not run `docker system prune` on a shared daemon merely to clean up this lab.

## 10. Analyzing real-world operational scenarios

### 10.1. Worker crashes mid-queue processing

If a worker uses `restart: unless-stopped`, the container restarts when the main process exits. Yet that **does not** prove the in-flight job ran exactly once. If the worker wrote to the DB and crashed before acking the message, the message can be redelivered.

The system also needs:

- Idempotency keys or transaction boundaries.
- Proper ack/retry and dead-letter queues.
- Queue-level delivery/execution caps.
- Shutdown handlers to stop accepting new jobs and finish/roll back in-flight work.

A restart policy only brings the process back; **business consistency is the application layer's responsibility**.

### 10.2. API cannot reach database after daemon startup

`restart: always` brings the API process back if it exits. However, if the API stays alive while repeatedly failing DB connections, Docker sees the container `running` and does not restart just because healthchecks turn `unhealthy`.

You should configure:

- A database healthcheck that meaningfully reflects readiness.
- `depends_on: condition: service_healthy` to help initial startup order.
- Timeouts/retries/backoff in the API's connection pool to survive later disconnects.
- Monitoring/alerting for prolonged `unhealthy` periods.

Never treat `depends_on` or restart policies as automatic guarantees that connections always succeed.

### 10.3. Migration job exits 0 yet restarts endlessly

If you put `restart: always` on a finite migration job, once the migration succeeds and exits 0, Docker tries to run it again. That can repeat migrations, insert duplicate records, or cause lock contention.

The standard solution is `restart: "no"` with `depends_on.init.condition: service_completed_successfully` to hold the app until the job **completes cleanly**. For retryable batch tasks, use `on-failure:n` only if re-running is safe.

### 10.4. Service stopped for maintenance starts back up after reboot

If a service uses `always`, `docker compose stop` only keeps it stopped for the moment; a daemon restart can bring it back up. When the requirement is "stay stopped until explicitly started," `unless-stopped` is safer.

During production maintenance, still rely on runbooks and status announcements rather than a Docker Engine policy alone. For instance, an automated deployment pipeline or an operator running `docker compose up -d` can explicitly start services again.

### 10.5. Container keeps getting OOM-killed

A container killed by the kernel OOM killer exits non-zero and gets restarted. Yet restarting never fixes insufficient RAM or memory leaks, and can create a restart storm:

- Check `OOMKilled` in container metadata and daemon memory pressure.
- Review memory limits, heap sizing, batch sizes, caching, and host resources.
- Do not raise memory limits blindly forever; code or workload adjustments may be needed.
- Alert on rapidly rising restart counts instead of treating `running` containers as healthy.

Example inspect on an actual container:

```bash
docker inspect --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} restarts={{.RestartCount}}' CONTAINER_ID
```

Do not conclude OOM solely from exit code 137; check `OOMKilled` and kernel/daemon logs to confirm.

## 11. Troubleshooting restart loops and ineffective policies

### 11.1. Inspection workflow

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --no-color --tail=100
```

Grab the container ID via `docker compose ps -a -q SERVICE`, then inspect:

```bash
docker inspect --format 'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' CONTAINER_ID
```

When checking service commands and environment variables, **never print full `docker inspect` or `docker compose config --environment` in public channels**: environment/config can contain secrets. Extract only needed status fields or redact sensitive values per policy.

### 11.2. Common failure table

| Symptom | Possible cause | Check/fix |
|---|---|---|
| Container exits 0 and stays stopped | `restart: "no"` or `on-failure` | Check workload type; use `always`/`unless-stopped` if continuous |
| Container exits 1 without retrying | Policy `"no"`, hit `on-failure:n` cap, or never ran long enough for Engine tracking | Check effective policy, RestartCount, uptime, and logs |
| Keeps restarting despite exiting 0 | `always`/`unless-stopped` applied to finite command | Switch to `"no"`; ensure job exits properly |
| `docker compose stop` does not immediately auto-start | Expected manual-stop behavior | Use `start`/`up` when intentionally resuming |
| Stopped service starts after daemon reboot | `always` re-applies policy on daemon start | Review maintenance needs; consider `unless-stopped` |
| `unless-stopped` stays down after reboot | Container was manually stopped beforehand | Start explicitly once maintenance completes |
| Container `running (unhealthy)` without restarting | Healthcheck failure is not a process exit | Fix probe/app or add proper monitoring/recovery |
| Edited `restart` in YAML yet Engine keeps old policy | Container was not updated/recreated | Run `docker compose up -d` then inspect again |
| `docker compose restart` misses new env vars | `restart` does not recreate container from updated model | Apply config with `up -d` and verify after updating |
| `on-failure` does not recover after daemon restart | Policy does not apply to daemon restarts | Use `always`/`unless-stopped` if daemon-lifecycle recovery is desired |
| Healthcheck `unhealthy` after start | Wrong probe binary/URL or unready dependency | Check healthcheck command, timeout, startup time, backend |
| Restart count climbs yet system stays broken | Restarts mask root cause | Inspect logs, memory, filesystem, network, secrets, DB, alerts |
| After `docker compose down`, container stays gone | Container was deleted | Run `docker compose up` to recreate on deployment decision |
| Graceless shutdown loses jobs | Short grace period or app ignores SIGTERM | Handle shutdown signals, tune `stop_grace_period`, ensure idempotency |

### 11.3. Why not fix every fault with restarts?

An app failing from a wrong DB password can restart hundreds of times without ever succeeding. A database failing from a full volume behaves the same way. Unlike recovering from a rare transient crash, a **restart loop** can:

- Erase initial failure visibility as logs rotate.
- Spike CPU/I/O, flood DB connections, and overload dependencies.
- Repeat side effects in non-idempotent jobs.
- Mask downtime by briefly flashing `running` for a few seconds at a time.

Alert on **unusual RestartCount growth**, unhealthy duration, error rates, and latency; pair alerts with runbooks that address root causes rather than blindly restarting once more.

## 12. Graceful shutdown and dependency ordering

### 12.1. Clean stops reduce restart risk

When Compose requests a stop, Docker sends a stop signal and waits a grace window before forcing termination. On Linux, applications should:

1. Trap the proper stop signal (typically SIGTERM).
2. Stop accepting new requests/jobs.
3. Finish or requeue in-flight work, close connections, and flush data.
4. Exit cleanly within the allowed window.

You can declare:

```yaml
services:
  worker:
    image: example/worker:demo
    restart: unless-stopped
    stop_grace_period: 30s
```

This is an illustrative config requiring an app/image that actually handles signals. `stop_grace_period` does not magically make a signal-ignoring process safe; once time expires, the Engine forces termination.

### 12.2. Dependencies do not guarantee cascading restarts

If `api` depends on `db`:

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
```

`db` restarting under its own policy **does not automatically** re-trigger `depends_on` and the dependency graph as during initial Compose startup. The API must tolerate the DB dropping and returning on its own.

### 12.3. Restarts and volumes

Restarting the same container keeps its writable layer and named volumes; `recreate`/`down` have different lifecycles. If an API saves uploaded files inside its writable layer, restarts can trick you into thinking data is durable, only for recreate to wipe those files. Databases must mount data at the proper path and have consistent backups; restart policies **never replace** persistence or disaster recovery.

## 13. Checklist for choosing restart policies

- [ ] I identified whether the service is **long-running** or a **finite job**.
- [ ] I know whether exit code 0 and non-zero exits should re-run the command.
- [ ] I chose `"no"` for init/migration/test runners when final exit status must be preserved.
- [ ] I only use `on-failure:n` when tasks are safe to retry and attempts are bounded.
- [ ] I consider `always` when containers should auto-start after daemon restarts **even after manual stops**.
- [ ] I consider `unless-stopped` when manual stops must be respected **across daemon restarts**.
- [ ] I distinguish `docker compose stop`, `restart`, `up`, `down`, and daemon restarts.
- [ ] I know `unhealthy` **does not** automatically trigger Docker Engine's `restart`.
- [ ] I do not confuse `services.<name>.restart` with `depends_on.<dependency>.restart` or `deploy.restart_policy`.
- [ ] Healthchecks genuinely measure target readiness/liveness with suitable timeouts.
- [ ] Apps implement timeouts, bounded reconnects/retries, and graceful shutdown.
- [ ] Workers/jobs handle idempotency or duplicate-processing protection on process restarts.
- [ ] I check Compose/Engine versions and effective policies after applying configs.
- [ ] I monitor restart counts, exit codes, OOMs, logs, and health status.
- [ ] I never use restart loops to hide config, secret, network, or data faults.
- [ ] I know restart policies do not replace backups, volumes, HA, or multi-host orchestrators.

**Self-check questions**

1. Why does `restart: on-failure` not re-run a job ending with `exit 0`, while `restart: always` can?
2. What does `on-failure:2` mean for automatic restarts when the process exits non-zero?
3. When an operator runs `docker compose stop` on an `always` service, why doesn't Docker immediately turn it back on?
4. If the Docker daemon restarts after a service was manually stopped, how do `always` and `unless-stopped` differ?
5. Why isn't a `running` yet `unhealthy` container necessarily restarted by the Engine?
6. Which part of startup does `depends_on.condition: service_healthy` address, and what does it not guarantee afterward?
7. Why isn't `docker compose restart` reliable for applying updated `environment` or `restart` policies from YAML?
8. Why shouldn't `restart: always` be used on a migration expected to run once?
9. When seeing exit code `137`, what else must you inspect before blaming OOM?
10. What does `docker compose down` do to containers, and why do restart policies stop bringing them back afterward?
11. Why is `on-failure` unsuitable for auto-starting a service after a Docker daemon reboot?
12. If a worker crashes mid-message, does a restart policy guarantee the message won't be processed twice?

## Official references

- [Compose file reference — services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Engine — Start containers automatically: restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Compose file reference — services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Compose file reference — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Compose Deploy Specification — restart_policy](https://docs.docker.com/reference/compose-file/deploy/#restart_policy)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Key takeaway:** **`restart` primarily reacts to process/container lifecycles, not to `unhealthy` status.** `"no"` preserves job outcomes; `on-failure` retries on non-zero exits; `always` keeps continuous services alive yet may resume after daemon restarts even after manual stops; `unless-stopped` preserves intentional stops across daemon restarts. Pick policies to match workload semantics, verify via live Docker status, and pair them with healthchecks, graceful shutdown, idempotency, and error observability rather than relying on containers coming back up blindly.
