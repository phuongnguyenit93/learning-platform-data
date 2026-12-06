# Configuring `stop_signal` and `stop_grace_period`

When stopping a service with `docker compose stop` or bringing down a stack with `docker compose down`, Docker does not necessarily terminate the application immediately. Normally, Docker sends a **stop request signal** to the container's main process, waits for the process to exit on its own for a period of time, and only then forces termination if it has not exited. Docker Compose lets you customize both parts of this mechanism using **`stop_signal`** and **`stop_grace_period`**.

Proper configuration helps an HTTP server finish in-flight requests, a worker stop accepting new jobs and acknowledge durably saved work, or a database process close resources in the way supported by the application. Misconfiguration can cause forced termination, lost progress, dropped requests, and difficulty distinguishing application bugs from shutdown failures.

This lesson belongs to the **Processes and Graceful Shutdown** chapter in the **DEVOPS_DOCKER_COMPOSE** module. After this lesson, you will know how to choose an application-appropriate stop signal, set a sensible deadline, verify whether signals reach the intended process, distinguish graceful shutdown from `SIGKILL`, and test the behavior using a self-contained lab. These principles apply to multi-container stacks with services, networks, volumes, environment variables, healthchecks, secrets, and dependencies in development or integration testing environments.

## 1. How a Container Stops: Signal First, Wait Second

On Docker Engine running Linux containers, the typical stop flow is:

```text
docker compose stop / down / recreate
                 │
                 ▼
       Determine stop signal
       (usually SIGTERM)
                 │
                 ▼
     Send signal to the main
     process inside container
                 │
           ┌─────┴──────────────┐
           │                    │
     App exits on its     App does not exit
     own within deadline  before grace expires
           │                    │
           ▼                    ▼
    Container stops        Docker sends SIGKILL
       normally            to force termination
```

**Graceful shutdown** is not a feature Docker automatically injects into your application. Docker provides only the signal and the deadline; **the application itself** must catch the signal, stop taking new work, finish or checkpoint in-flight work, close connections, and exit. If an application lacks that behavior, increasing the wait duration does not turn it into a graceful application.

The two parameters answer two different questions:

| Setting | Question Answered | Examples | What It Cannot Do |
| --- | --- | --- | --- |
| `stop_signal` | **Which signal** should Docker send to request the process to stop? | `SIGTERM`, `SIGINT`, `SIGQUIT` | Does not automatically add a signal handler to the program. |
| `stop_grace_period` | **How long at most** should Docker wait before forcing termination? | `12s`, `45s`, `1m30s` | Does not guarantee work finishes within the deadline or data has been committed. |

If the process exits after two seconds, Docker does not wait the full `45s` merely because you set a large grace period. If the process has still not exited after the deadline, Docker performs forced termination; on Linux, `SIGKILL` cannot be caught or ignored in the normal way by applications.

## 2. Declaring Them in Docker Compose

Example service configuration:

```yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
```

In this example, Compose requests `api` to stop using `SIGTERM` and waits up to roughly `45s` to give the process a chance to exit. This is a **syntax example**: `example/api:1.0` is only an illustrative name, not a required registry image.

Several valid duration formats supported by Compose duration syntax:

```yaml
stop_grace_period: 30s
```

```yaml
stop_grace_period: 1m30s
```

Using explicit units prevents reviewers from confusing milliseconds with seconds. The value is configured **per service**, not as a single fixed total wait budget for the entire stack. When multiple services stop together, actual stop time also depends on dependency order, parallel stops, and the timing of related processes.

### Defaults and Precedence

When `stop_signal` is omitted, Docker normally uses `SIGTERM` on Linux unless the image defines a `STOPSIGNAL` instruction in its Dockerfile or the platform dictates otherwise. For example:

```dockerfile
FROM alpine:3.20
STOPSIGNAL SIGQUIT
CMD ["sleep", "3600"]
```

If a service built from this image **omits** `stop_signal`, the image's `STOPSIGNAL` instruction can determine the stop signal. Adding `stop_signal: SIGTERM` in Compose overrides the image's default signal choice for operations managed by Docker/Compose.

If `stop_grace_period` is not set, Compose uses a default wait window, typically **10 seconds**, before forcing termination. Some Docker/Compose commands offer their own per-invocation timeout flag; an explicit timeout passed by the operator can affect that run's wait duration. When investigating, inspect **both the YAML and the exact command executed**, not just one or the other.

## 3. Choosing the Right Signal for Your Application

A signal is a contract between the runtime and the process. Choose only a signal that **the application or image's process manager documents as a safe stop signal**.

| Signal | Common Meaning on Linux | Usage Notes |
| --- | --- | --- |
| `SIGTERM` | Requests process termination; the common default | Suitable for most apps with a graceful shutdown handler. |
| `SIGINT` | Interrupt signal, commonly triggered by pressing Ctrl+C in a terminal | Some apps handle it gracefully; never assume every daemon treats it like `SIGTERM`. |
| `SIGQUIT` | Used by some servers/process managers to stop gracefully or dump state; meaning is app-dependent | Check the specific image's docs; default process disposition can terminate with a core dump. |
| `SIGUSR1` / `SIGUSR2` | Application-defined signals, often for reload, log rotation, or custom actions | Do not pick as a stop signal unless the app explicitly defines it as stop. |
| `SIGKILL` | Forces immediate process termination | **Gives** the app no chance to clean up; unsuitable for graceful shutdown configuration. |

For example, Nginx defines distinct signal conventions for fast shutdown, graceful shutdown, configuration reload, and reopening logs. Python, Node.js, Java, and Go programs have different handlers and cleanup durations. No single `stop_signal`/`stop_grace_period` pair is optimal for every image.

**Rule of thumb:** Prefer `SIGTERM` if the application handles it properly. Switch to `SIGINT`, `SIGQUIT`, or another signal only when image documentation or testing proves it triggers the desired shutdown behavior. Choosing an incompatible signal can cause the container to exit immediately or skip cleanup.

## 4. PID 1 and the Non-Forwarding Shell Problem

On Linux containers, the stop signal is sent to the **main process**. In many cases, that is PID 1 in the container's namespace. How `ENTRYPOINT`/`CMD` are written in the Dockerfile and `command`/`entrypoint` in Compose determines whether signals reach the application directly or get blocked by a wrapper layer.

An error-prone configuration:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["sh", "-c", "python /app/server.py"]
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

In this example, the main process can be `sh`, with Python as a child process. **Never assume a shell forwards `SIGTERM` to its child processes.** When the shell fails to forward signals or properly wait/reap children, the app may never run its shutdown handler, hit the grace period, and be killed.

A typical fix when you need a shell to prepare the environment is using `exec`:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["sh", "-c", "exec python /app/server.py"]
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

`exec` replaces the shell with the Python process, making the application the main process so it receives runtime signals directly. This is only a pattern; `/app/server.py` must exist in the image or be mounted for the container to run.

### Exec Form and the Init Process

For applications that do not require shell expansion, use list form to reduce the chance of an unintended shell wrapper:

```yaml
command: ["python", "-u", "/app/server.py"]
```

If the image itself still declares a shell-script `ENTRYPOINT`, list-form `command` **does not remove** that wrapper layer; inspect the Dockerfile or effective entrypoint config. A wrapper script should end with `exec "$@"` when handing control to the main program.

Compose also supports `init: true` (in supported environments) to insert a small init process that forwards signals and reaps zombie processes:

```yaml
services:
  worker:
    image: example/worker:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
```

With an init process present, **PID 1 can be init**, not the application; init handles forwarding signals according to its implementation. `init: true` cannot fix an application that lacks shutdown handling altogether, nor does it replace setting an appropriate deadline. Check the process tree and logs if signals fail to arrive.

## 5. Lab: Observing Graceful Shutdown and Forced Stop

This lab uses **only a single `compose.yaml` file** and the `python:3.12-alpine` image. No custom Dockerfile, database, host ports, volumes, or secrets are needed. Python runs directly to catch `SIGTERM`/`SIGINT` and simulate six seconds of resource cleanup.

Prepare a dedicated practice directory, open a terminal in it, and create the file:

```yaml
services:
  handler:
    image: python:3.12-alpine
    stop_signal: SIGTERM
    stop_grace_period: 12s
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import sys
        import time

        def shutdown(signum, frame):
            print("SIGNAL=" + signal.Signals(signum).name, flush=True)
            print("DRAIN_START", flush=True)
            time.sleep(6)
            print("DRAIN_DONE", flush=True)
            sys.exit(0)

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)

        print("READY PID=" + str(os.getpid()), flush=True)
        while True:
            time.sleep(1)
```

Explanation: `python -u` enables unbuffered output so log milestones appear immediately. `shutdown` does something simple: prints the received signal name, waits `6s`, prints `DRAIN_DONE`, and exits with code `0`. In real applications, those six seconds might be spent finishing requests, committing transactions, or flushing data — **never replace real cleanup with `sleep`**.

### Step 1 — Validate the Effective Model

```bash
docker context show
docker compose version
docker compose -p graceful-stop-lab -f compose.yaml config --quiet
docker compose -p graceful-stop-lab -f compose.yaml config
```

Ensure service `handler` has `stop_signal: SIGTERM` and `stop_grace_period: 12s`. `config --quiet` only validates that Compose can parse the config; it does not prove the Python signal handler works.

### Step 2 — Start the Container

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d
docker compose -p graceful-stop-lab -f compose.yaml ps
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=20 handler
```

Expect a line like `READY PID=1` if Python runs directly as PID 1 under this image and lab config. If the container runtime uses an init/wrapper layer, the PID may differ; what matters is that the right process receives the signal. Do not assume the command name guarantees the PID across all other images.

### Step 3 — Stop with Enough Time and Observe Cleanup

```bash
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml ps -a
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

Logs should contain these milestones in order:

```text
READY PID=1
SIGNAL=SIGTERM
DRAIN_START
DRAIN_DONE
```

Because simulated cleanup takes roughly six seconds and the grace period is twelve seconds, the container has enough time to exit `0`. `stop` **does not remove the container**; you can observe `Exited (0)` via `ps -a`. Stop timing can vary slightly due to machine load and scheduling.

### Step 4 — Use Too Short a Deadline to Observe Forced Stop

After the container has stopped, **edit one line** in `compose.yaml`:

```yaml
stop_grace_period: 2s
```

Keep `stop_signal: SIGTERM` and all Python code unchanged. Recreate the container with the new config and stop it:

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d --force-recreate handler
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml ps -a
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

The signal handler is expected to print `SIGNAL=SIGTERM` and `DRAIN_START` but **not finish in time to print `DRAIN_DONE`**. After the short deadline, Docker may have to send `SIGKILL`. On Linux, containers terminated by `SIGKILL` often show exit code **137** (`128 + 9`); inspect actual state rather than drawing conclusions from the exit code alone.

This test demonstrates that `stop_grace_period` is a **maximum deadline for cleanup**, not a setting that makes the handler run faster.

### Step 5 — Try Changing the Stop Signal Type

Because the lab's Python program registers handlers for both `SIGTERM` and `SIGINT`, you can change it back to:

```yaml
stop_signal: SIGINT
stop_grace_period: 12s
```

Then run:

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d --force-recreate handler
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

Logs from the **latest run** should show `SIGNAL=SIGINT` and `DRAIN_DONE`. This succeeds only because the Python program itself was written to handle `SIGINT`. Do not switch a real service to `SIGINT` without checking that runtime and application's behavior.

### Step 6 — Inspect the Exit Code When Investigating

In Bash/Zsh or WSL, after the container has stopped:

```bash
CID=$(docker compose -p graceful-stop-lab -f compose.yaml ps -a -q handler)
docker inspect "$CID" \
  --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
```

In PowerShell:

```powershell
$cid = docker compose -p graceful-stop-lab -f compose.yaml ps -a -q handler
docker inspect $cid --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
```

`ExitCode=0` is the normal result when the handler completes and exits cleanly. `ExitCode=137` can indicate `SIGKILL`, though other kill causes exist, including out-of-memory kills. The `OOMKilled` field, stop timing, and application logs help distinguish these cases. Never treat exit code alone as proof that `stop_grace_period` was too short.

### Step 7 — Clean Up the Lab

```bash
docker compose -p graceful-stop-lab -f compose.yaml down
```

The lab has no named volumes or persistent data. In real projects, **never add `--volumes` just to test graceful shutdown**: that option can delete managed volumes holding databases and application data.

## 6. How Do `stop`, `restart`, `down`, `up`, and `kill` Differ?

| Command | Primary Behavior | Relation to `stop_signal` / `stop_grace_period` |
| --- | --- | --- |
| `docker compose stop api` | Requests the service container to stop while keeping the container | Typically sends the signal and waits before forcing termination. |
| `docker compose restart api` | Stops then starts the **existing** container | The stop phase still requires graceful handling; **does not reload** YAML, env, or mount changes. |
| `docker compose down` | Stops and removes project-managed containers/networks | Containers are stopped before removal; consider wait durations and data lifecycle. |
| `docker compose up -d --force-recreate api` | Replaces the existing container with a new one | Stopping the old container may still need shutdown time; the new container uses the new effective config. |
| `docker compose kill api` | Sends a kill-style signal to the container; default is usually `SIGKILL` | **Not** a graceful stop workflow with a wait window like `stop`. |
| `docker compose start api` | Starts an already-created, stopped container | Does not alter `stop_signal` or environment saved in the container. |

The Compose CLI can accept `-t`/`--timeout` on `stop` or `down` to set a wait duration **for that command invocation**. For example:

```bash
docker compose -p graceful-stop-lab -f compose.yaml stop --timeout 20 handler
```

This passes a time limit directly on the CLI. When automation passes a timeout differing from `stop_grace_period` in YAML, do not assume the effective duration equals the YAML value. Check your Compose version and command help in the real environment, especially on CI runners.

**Do not test `kill` on services holding real data just to measure stop time.** For databases/workers lacking backups or checkpointing, forced termination can lose progress or require longer recovery on the next startup.

### Stopping Multiple Services with Dependencies

If `api` depends on `db` and `worker` also uses `db`, bringing down the project causes Compose to follow dependency teardown order: services using the database are stopped before the database. That assists graceful shutdown, but **does not guarantee** requests always drain, queues are acked, or every transaction completes. Applications still need their own shutdown sequences and reconnect logic on startup.

For fine-grained control of production stop ordering, identify which services must keep dependencies alive until flushing completes. Review each `stop_grace_period` across the API, worker, and database, and verify via logs rather than reading YAML order alone.

## 7. Choosing a Deadline Based on Work to Complete

No single value fits every application. `stop_grace_period` should reflect **a reasonable duration for required cleanup** plus a safety buffer, while remaining bounded by deployment and incident-response time budgets.

| Service Type | Work Often Needed on Stop | What to Factor Into the Deadline |
| --- | --- | --- |
| HTTP API | Stop taking new requests, finish in-flight requests, close keep-alives | Actual request timeout, longest request time, proxy policy. |
| Job worker | Stop pulling new jobs, finish/rollback current job, ack/nack after commit | Legitimate job length, checkpoint/requeue support, queue timeout. |
| Database | Flush buffers, finish transactions, close connections per engine | DB shutdown docs, data volume, recovery requirements. |
| Message broker | Stop consumers/producers, flush data, maintain consistency | Broker durability mechanisms and protocol. |
| Reverse proxy | Stop accepting new requests, wait for upstream in-flight requests | Graceful signal supported by proxy, keep-alive, client/upstream timeouts. |
| One-off job | Complete or save a checkpoint before stopping | Idempotency and resumable checkpoint if unfinished. |

For instance, if a worker sometimes processes jobs for 40 seconds yet waits only 10 seconds, jobs can be cut off mid-flight. You have two options: raise the grace period if operations allow, or design checkpointing/requeueing so every shutdown does not have to wait out the full job. **Increasing the grace period does not guarantee exactly-once processing**; you must design acks, transactions, retries, and idempotency properly.

### Proxy and Backend Deadlines Must Be Compatible

Suppose the proxy stops routing new requests immediately and the API gets 45 seconds, yet another component such as the queue or DB stops right before the API finishes flushing. The API can still fail. In a multi-service stack:

1. Identify who **generates new requests/jobs** and who **processes/writes data**.
2. Design how to stop accepting new work before shutting down.
3. Keep critical dependencies running long enough to complete in-flight work.
4. Verify routes, networks, databases, volumes, secrets, and application behavior during shutdown.

Compose does not automatically run a production "whole-stack drain" protocol or deregister backends from load balancers. Healthchecks and `depends_on` do not solve this problem by themselves.

## 8. Data Lifecycle and Common Misconceptions

### Graceful Shutdown Does Not Replace Durability

A process can print `DRAIN_DONE` while data is still uncommitted to durable storage if it only buffered writes in memory. Conversely, a database with transaction logs and solid recovery can recover from an unexpected crash, though recovery duration and impact on active work still need management. `stop_grace_period` only gives **an opportunity** to finish application-supported behavior.

If a service writes important data to the container's writable layer, recreate/down can lose that data. Use appropriate named volumes or bind mounts, take backups, and test restores. Those concerns are **distinct** from PID 1 receiving `SIGTERM`.

### Restart Policies Are Not Grace Periods

Example:

```yaml
services:
  worker:
    image: example/worker:1.0
    restart: unless-stopped
    stop_signal: SIGTERM
    stop_grace_period: 1m
```

`restart: unless-stopped` defines Docker Engine's policy for restarting a container when conditions match; `stop_signal`/`stop_grace_period` define **how the container is asked to stop**. They do not replace each other. An OOM-killed process, crash, or external kill may never receive the normal grace period of `compose stop`.

### Healthchecks Do Not Put a Container Into a "Draining" State

In Compose, healthchecks indicate healthy/unhealthy status; they do not emit stop signals, drain traffic at a reverse proxy, or ensure queue jobs finish. If your application needs a `draining` state, design readiness/ingress handling and shutdown logic explicitly, and test on the stack's real network.

## 9. Troubleshooting When Containers Fail to Shut Down Safely

| Symptom | Common Cause | How to Check or Fix |
| --- | --- | --- |
| `stop` waits out the full timeout then container is killed | App ignores stop signal, shell wrapper blocks signal, or cleanup exceeds deadline | Inspect `command`/`entrypoint`, PID 1, signal handlers, logs, and increase grace based on evidence. |
| Set `stop_signal: SIGINT` but app exits immediately | App does not catch `SIGINT` or treats it as an unhandled interrupt | Check app docs, test `SIGTERM`, and verify actual handler. |
| Changed `stop_grace_period` and ran `restart`, behavior unchanged | Old container was not recreated from new YAML, or CLI passed a different timeout | `docker compose config`, use `up -d --force-recreate` after a safe stop. |
| Logs show `SIGNAL=SIGTERM` but no `DRAIN_DONE` | Handler did not finish before timeout, got killed, or crashed mid-cleanup | Compare log timestamps, grace period, exit code, and `OOMKilled`. |
| Exit code `137` | Likely received `SIGKILL` from timeout or OOM kill | Check `docker inspect .State.OOMKilled`, logs, and host events; do not guess cause from exit code alone. |
| Used `sh -c "app"`, app misses signal | Shell PID 1 does not forward signal | Use exec form/`exec app` or an appropriate init; inspect process tree. |
| Worker loses jobs mid-flight | Acked before commit, shutdown lacks checkpoints, or job too long | Fix ack/commit order, retry/idempotency, and timeouts. |
| Docker Compose `down` causes API DB errors before flush completes | Declared dependency order does not match shutdown needs or app fails to drain | Review DAG, per-service timeouts, and connection-closing logic. |
| `SIGTERM` handler works locally but CI force-stops | Runner/job timeout shorter than grace period or CI command calls `kill` | Compare runner timeouts, exact commands, and job cancellation mechanism. |
| Normal stop yet file data disappears | Data lived in container writable layer or was not flushed to durable storage | Use volumes, transactions/flushes, and proper backup/restore. |
| Container takes long to stop even when idle | Handler waits on a lock, network call, or unbounded timeout | Put timeouts on cleanup; log each shutdown step; prevent deadlocks. |
| Zombie processes remain when spawning children | PID 1/entrypoint does not reap child processes | Consider `init: true` and fix child-process management. |

### Ordered Inspection Workflow

1. **Confirm the target service and Docker context**: `docker context show`, `docker compose ps -a`, project name, and active `-f` files.
2. **Inspect effective config**: `docker compose config`; verify `stop_signal` and `stop_grace_period`, and check for `stop --timeout` overrides.
3. **Inspect the main process**: Dockerfile `ENTRYPOINT`/`CMD`, Compose `command`/`entrypoint`, `init`; determine whether a shell forwards signals.
4. **Read lifecycle logs**: signal receipt, drain start, drain completion, exit code, OOM events.
5. **Measure cleanup time**: base on actual p95/p99 job/request latency or hard deadlines, not guesswork.
6. **Check dependencies and storage**: does the app need DB/queue alive to finish? Does it persist safely to volumes/transactions?
7. **Test in a staging/test environment**: perform controlled stop and recreate, verify zero lost requests/jobs and recoverability; never run `kill` tests on production data.

## 10. Multi-Service CI Application Template

A realistic stack can separate deadlines by role:

```yaml
services:
  proxy:
    image: example/proxy:1.0
    stop_signal: SIGQUIT
    stop_grace_period: 20s
    depends_on:
      - api

  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
    depends_on:
      - db

  worker:
    image: example/worker:1.0
    stop_signal: SIGTERM
    stop_grace_period: 1m30s
    depends_on:
      - db

  db:
    image: example/db:1.0
    stop_grace_period: 1m
```

This is a **design template, not a ready-to-run config**: `example/*` images are placeholders and `SIGQUIT` works only if that specific proxy supports graceful stop via `SIGQUIT`. In real projects, healthchecks, environment variables, secrets, volumes, networks, and timeouts across the reverse proxy, queue, and database must be configured properly. Avoid setting a large `stop_grace_period` without checking overall deploy deadlines and orchestrator wait limits.

A CI shutdown test can:

1. Stand up the test stack from the same Compose files and controlled image tags.
2. Start a slow request or measurable simulated job.
3. Trigger a stop using the same method production uses.
4. Inspect `SIGNAL_RECEIVED`, `DRAIN_START`, `DRAIN_DONE` logs, and exit code.
5. Verify database/queue state after restarting, not only that the container exited.
6. Bound timeouts on the job runner, test, and cleanup to avoid hanging forever; preserve needed logs without leaking secrets.

In Docker Compose, changes to `environment`, mounts, or `stop_signal`/`stop_grace_period` in YAML must be applied to a new container via `up` when the service is recreated. **`docker compose restart` only restarts the existing container** and does not apply updated configs. To test new settings, verify the model with `config` and recreate the container deliberately.

## 11. Checklist and Self-Check Questions

- [ ] Distinguish `stop_signal` (the signal) from `stop_grace_period` (wait duration before forced termination).
- [ ] Understand normal stop sends a signal to the main process and may end with `SIGKILL` if the deadline expires.
- [ ] Know common defaults are `SIGTERM` and roughly 10 seconds when not configured otherwise.
- [ ] Check Dockerfile `STOPSIGNAL` and override with service-level `stop_signal` when appropriate.
- [ ] Understand PID 1's role, shell wrapper risks, and when `exec`/`init: true` help.
- [ ] Choose signals per application; do not assume `SIGQUIT`/`SIGINT` is graceful for every image.
- [ ] Know duration syntax like `12s`, `45s`, or `1m30s` and check CLI/CI timeouts.
- [ ] Distinguish `stop`, `restart`, `down`, `up --force-recreate`, and `kill`.
- [ ] Verify signals, drain milestones, exit codes, and OOM causes in a lab.
- [ ] Do not treat grace periods as a guarantee of saved data; applications still need flushes, transactions, checkpoints, and volumes/backups.
- [ ] Design stop deadlines for proxy/API/worker/database by workload without deleting volumes during shutdown tests.

**Question 1:** A service sets `stop_signal: SIGTERM` and `stop_grace_period: 30s`, but its handler finishes in 3 seconds. Must `docker compose stop` wait the full 30 seconds? **No.** The wait time is an upper limit; once the main process exits, the container can stop earlier.

**Question 2:** Why can `command: ["sh","-c","python /app/server.py"]` break graceful shutdown? **Because the shell may become the main process and fail to forward the stop signal to Python.** Use `exec python ...` or an appropriate entrypoint and verify PID/process tree.

**Question 3:** An app needs six seconds for cleanup, yet `stop_grace_period: 2s`. What can happen? **Docker may forcibly kill it with `SIGKILL` before cleanup finishes.** Increase the deadline with evidence or design faster checkpointing/completion.

**Question 4:** If you change `stop_signal` in `compose.yaml` and run `docker compose restart`, is the container guaranteed to use the new signal? **No.** Restart does not update the old container's configuration; recreate the container from the effective model.

**Question 5:** Does container exit code `137` prove with certainty that the grace period was too short? **No.** On Linux it is typically a sign of `SIGKILL`, so you must inspect `OOMKilled` and logs to determine the actual cause.

**Question 6:** Once named volumes are configured, can you skip graceful shutdown for databases and workers? **No.** Volumes preserve storage across container lifecycles, but do not automatically commit transactions, ack queues at the right moment, or exit processes safely.

**Conclusion:** `stop_signal` controls how Docker **asks** an application to stop, while `stop_grace_period` controls **how much time** the application gets before forced termination. Both settings work only when the signal reaches the right process and the application implements real cleanup. Verify stop/recreate behavior with logs and exit codes, size timeouts to active workloads, and protect data with separate durability and backup mechanisms to operate multi-container Docker Compose stacks safely.
