# Signal Propagation, Stop Grace Periods, and Restart Policies in Compose

## 1. Why Is Stopping a Container More Than Simply "Killing a Process"?

In Docker Compose, deploying a new release, stopping a service, tearing down a project, or handling a crashing process all affect the **process lifecycle inside containers**. An API may be serving HTTP traffic, a worker processing a job, or a database flushing buffers. Abruptly terminating a container leaves requests half-finished, forces jobs to re-run, and leaves data needing recovery.

Three configuration groups are frequently confused:

1. **Stop signal:** when stopping a container, which signal does Docker send to the main process? In Compose, set `stop_signal`.
2. **Stop grace period:** after sending the initial signal, how long does Docker wait before forcing termination if the process hasn't exited? In Compose, set `stop_grace_period`.
3. **Restart policy:** after a process/container exits, under what conditions should Docker automatically restart it? In Compose, set `restart`.

They govern three independent decisions. **Increasing `stop_grace_period` does not make a container auto-restart**; **setting `restart: always` does not give an app graceful shutdown**; **changing `stop_signal` does not replace proper signal handling inside the app**.

```mermaid
flowchart TD
    U["Compose stop / down or container termination"] --> S["Docker sends stop signal to PID 1"]
    S --> H{"App handles signal and exits before deadline?"}
    H -->|"Yes"| G["Graceful exit; log, close connections, clean up"]
    H -->|"No"| K["Grace timeout exceeded: force stop (SIGKILL on Linux)"]
    E["Process hits error, exits abnormally"] --> R{"Does restart policy allow restart?"}
    R -->|"Yes"| A["Docker Engine tries restarting per policy"]
    R -->|"No"| X["Container remains in exited state"]
    G -. "Manual stop is handled under distinct policy rules" .-> R
```

This diagram is conceptual: the path of an **intentional stop command** differs from an **unexpected process crash**. When an operator stops a container via Docker/Compose, Docker Engine suppresses immediate policy-driven restarts; stopping a container must never be treated like a crash requiring auto-recovery.

**Lesson objectives:** explain signals and PID 1, YAML formatting for `stop_signal`/`stop_grace_period`/`restart`, verify behavior via Python and Alpine labs, distinguish auto-restart policies from `docker compose restart`, and build a shutdown/recovery runbook aligned with Docker Engine, Dockerfiles, and Compose.

## 2. Linux Signals and Container PID 1

On Linux, processes receive **signals** sent by the kernel or other processes. Key signals in Docker operations:

| Signal | Common Meaning | Operational Note |
|---|---|---|
| `SIGTERM` | Requests orderly process termination | Can register a handler to stop accepting work, flush, and close connections |
| `SIGINT` | Interrupts process; typically tied to Ctrl+C in terminals | Apps may handle differently from `SIGTERM` |
| `SIGQUIT` | Requests quit; some runtimes trigger diagnostic dumps | Semantics depend on the app; never change arbitrarily |
| `SIGHUP` | Traditionally signals terminal hangup or config reload | Not every runtime uses it to reload config |
| `SIGUSR1`/`SIGUSR2` | Application-defined custom signals | Use only when documented by the application |
| `SIGKILL` | Kernel kills immediately; cannot be caught or ignored | Zero chance to run cleanup handlers |

In a typical Linux container, the primary startup process runs as **PID 1 inside the container's PID namespace**. Docker directs stop signals to that main container process (or a configured init/shim).

### 2.1. Why Is PID 1 Special?

Linux PID 1 has special default signal-handling rules compared to ordinary processes, alongside responsibilities for child processes. Some programs running as PID 1 do not respond to `SIGTERM` the way authors assume; others spawn child processes without reaping zombies or forwarding signals downward.

This leads to issues such as:

- `docker compose stop` waiting the entire timeout before force-killing the container.
- Workers keeping jobs/connections open despite receiving a stop request.
- A shell wrapper receiving the signal while its child server never hears it.
- Orphaned child processes or skipped cleanup logic.

**Compose settings cannot fix broken app signal handling.** Ensure the right process receives the signal and implements a proper shutdown handler.

### 2.2. Exec Form vs. Shell Form

In Dockerfiles, exec form makes the main process explicit:

```dockerfile
# Usually preferred for main services:
CMD ["python", "-u", "/app/server.py"]

# Shell form requires knowing who PID 1 is and who receives signals:
# CMD python -u /app/server.py
```

In a shell wrapper, if pre-start setup is needed, use `exec` to replace the shell with the application process:

```sh
#!/bin/sh
set -e
# Perform non-destructive setup here.
exec python -u /app/server.py
```

Without `exec`, the shell remains PID 1 and may fail to forward signals to child processes. For string commands in Compose, exact execution depends on how `command` and `entrypoint` combine; **Compose string `command` does not automatically run inside Dockerfile `SHELL`** as many assume. When a shell is needed, invoke `sh -c` explicitly and control `exec`.

Compose example:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/server.py"]

  prepared_api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - "echo startup; exec python -u /app/server.py"
```

This illustrates command syntax; `server.py` must exist in the image or be mounted at that path to run.

### 2.3. When Do You Need an Init Process?

Compose supports `init: true` to run a tiny init process inside the container where supported by the platform:

```yaml
services:
  worker:
    image: example/worker:1
    init: true
```

Init helps forward signals and reap zombie child processes per implementation. It **does not turn an app lacking graceful shutdown into a graceful app**. The main process still must handle signals, close resources, and stop taking new work.

## 3. `stop_signal`: Choosing the Stop Request Signal

By default, Docker sends `SIGTERM` when stopping Linux containers unless the image or container config specifies another stop signal. A Dockerfile can set `STOPSIGNAL`; Compose provides service-level `stop_signal` to override the stop signal for containers created from that service.

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGTERM
```

Example for an application whose docs require `SIGQUIT` for graceful quit:

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGQUIT
```

**Never copy `SIGQUIT` blindly as a universal safe default across languages.** In one runtime `SIGQUIT` triggers clean shutdown; in another it aborts abnormally or dumps core. Rely on application runtime documentation and testing.

### 3.1. Signal Flow

```mermaid
sequenceDiagram
    participant O as Operator / Compose
    participant E as Docker Engine
    participant P as PID 1 in container
    participant W as Child processes / workers
    O->>E: docker compose stop api
    E->>P: stop_signal (typically SIGTERM)
    P->>W: Stop accepting jobs / forward signal if needed
    W-->>P: Complete or checkpoint work
    P->>P: Close pools, flush state, clean up
    P-->>E: Exit
    E-->>O: Stop complete
```

Ideally, PID 1 handles the signal, gives active tasks an appropriate completion window, closes connections, and exits. If it fails to exit before the deadline, Docker falls back to forced termination per runtime mechanics.

### 3.2. Does `docker compose kill` Differ from `stop`?

Yes:

- `docker compose stop` requests a controlled stop and waits up to the timeout.
- `docker compose kill` sends a signal directly to the container, defaulting to `SIGKILL`. You can pick a specific signal via `-s` where supported.

```bash
# Syntax illustration on a lab container you own:
docker compose stop api

# Sends a direct signal, not a graceful stop workflow with a deadline:
# docker compose kill -s SIGUSR1 api
```

Never use `kill` as routine cleanup in production. Sending arbitrary signals can trigger unexpected side effects, and `SIGKILL` skips all cleanup handlers.

## 4. `stop_grace_period`: Giving Apps Time to Finish Work

Compose supports:

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

`stop_grace_period` is the **wait window** between sending the polite stop signal and forcibly terminating the container if the process has not exited. On Linux containers, the typical sequence is:

1. Docker sends the configured stop signal to the main process.
2. Docker waits up to the grace period.
3. If the process exits in time, stopping finishes normally.
4. If the process has not exited, Docker forces termination (typically `SIGKILL`), cutting off ongoing cleanup.

Per the Compose Specification, the default `stop_grace_period` when omitted is typically **10 seconds**. Actual defaults can also vary by platform and CLI/Engine invocation; declare it explicitly for critical workloads.

```mermaid
flowchart LR
    A["T0: send SIGTERM"] --> B["Grace period"]
    B --> C{"Has process exited?"}
    C -->|"Yes"| D["Stopped gracefully"]
    C -->|"No, timeout reached"| E["SIGKILL / force stop"]
```

### 4.1. Duration Formatting

```yaml
services:
  fast:
    image: example/fast:1
    stop_grace_period: 3s
  slow:
    image: example/slow:1
    stop_grace_period: 1m30s
```

Compose accepts standard duration syntax; `3s` and `1m30s` illustrate wait windows. Size it around actual work: request timeouts, job completion times, transaction checkpoints, connection-pool shutdown, and infrastructure deadlines.

**Setting 120 seconds does not guarantee work finishes** if the program ignores signals, hangs on I/O, or lacks draining logic. Conversely, overly long grace periods slow down rollouts and host shutdowns.

### 4.2. Stop Timeouts Across Different Layers

Operations may involve multiple timeouts:

- `stop_grace_period` in Compose service config.
- CLI timeout options on `docker compose stop -t ...` or `docker compose down -t ...` where supported.
- Stop timeouts enforced by Docker Engine, container runtime, or orchestrator.
- Reverse proxy/load balancer deregistration windows, job deadlines, and external leases.

Never assume every layer uses the same timeout. When passing an explicit CLI timeout, verify how your Compose version applies it rather than assuming it adds onto `stop_grace_period`.

### 4.3. Wait Budget vs. Actual Shutdown Handler Duration

If an app needs up to 20 seconds to flush data yet Compose waits only 5 seconds, the handler starts and then gets hit by `SIGKILL` mid-flight. Conversely, an app needing 2 seconds with a 60-second grace period **is not forced to wait all 60 seconds**: once the process exits, `stop` completes early.

Never infer from a fast `docker compose stop` that `stop_grace_period` is broken. Measure real shutdown duration via timestamps in logs and exit status.

## 5. `restart`: When Does the Engine Automatically Restart a Container?

Compose services define `restart` to configure the **Docker container restart policy**:

```yaml
services:
  api:
    image: example/api:1
    restart: unless-stopped
```

Common values:

| `restart` Value | Primary Behavior When Process Exits | When to Use |
|---|---|---|
| `"no"` | Never auto-restart under this policy | One-time tasks, jobs/labs, or platforms managing lifecycle externally |
| `always` | Always auto-restart on exit, including exit code 0 under applicable policy rules | Long-running daemons meant to stay up continuously |
| `on-failure` | Restart when exiting non-zero per policy rules/conditions | Jobs/daemons that should retry after crashes |
| `"on-failure:3"` | Cap non-zero exit restarts at 3 per Docker policy | Prevent infinite crash loops on certain workloads |
| `unless-stopped` | Like `always`, yet respects manual stop across Docker daemon restarts | Background services that shouldn't auto-start after intentional operator stops |

**YAML note:** quote `restart: "no"` in files so YAML parsers never interpret bare `no` as boolean `false`. Quote `"on-failure:3"` explicitly as well.

### 5.1. `always` vs. `unless-stopped` Across Daemon Restarts

Docker applies special rules to containers **manually stopped** with `docker stop` or `docker compose stop`. Once manually stopped, restart policies do not immediately "fight" the stop command. The key distinction:

- `always`: when the Docker daemon restarts, even a manually stopped container can be restarted per policy.
- `unless-stopped`: a manually stopped container normally **stays stopped** even after the daemon restarts.
- `on-failure` does not act like `always` on daemon restart; it depends on non-zero exit status per policy.

Verify these behaviors on your actual Engine version and environment, especially with Desktop VMs, remote daemons, or external orchestrators.

### 5.2. A Manual Stop Is Not a Crash

If you run:

```bash
docker compose stop api
```

the Engine recognizes this as an intentional stop. **Do not expect `restart: always` to spin the container right back up immediately after `stop`.** When ready to run again:

```bash
docker compose start api
```

To apply **Compose configuration changes**, `docker compose up -d` is generally more appropriate than `start`, because `start` only starts already-created containers.

### 5.3. Exit Codes, Restart Policies, and Restart Loops

A process can end in several ways:

| Outcome | Example | Impact on `on-failure` |
|---|---|---|
| Exit 0 | Job completed normally | Does not restart under `on-failure` |
| Exit 1 or 42 | App crashed or hit unhandled error | Can restart per policy |
| Signal exit | Depends on signal, stop mechanism, and app handler | Distinguish manual stop from crash |
| OOM killed | Kernel/runtime terminated process at memory limit | Abnormal exit; inspect OOM and policy |

Never assume from an **exit code** alone that the app caused it. On Linux, exit code **137** commonly corresponds to `SIGKILL` (128 + signal 9), which could come from stop timeout expiry, `docker kill`, OOM, or external action. Use `docker inspect` and logs to distinguish.

Docker Engine also tracks whether a container ran long enough (commonly around a 10-second threshold) before fully resetting restart backoff, avoiding runaway tight crash loops. Our lab deliberately waits ~12 seconds before exiting with an error to demonstrate restarts clearly; actual behavior depends on your Engine/runtime.

### 5.4. Restart Policies Are Not Complete Self-Healing

`restart: always` **does not** guarantee:

- The app can serve requests (readiness) once the process starts.
- Containers restart when healthchecks turn `unhealthy` while PID 1 keeps running.
- Dependencies are ready or database schemas match.
- Containers removed by `docker compose down` get recreated by the Engine.
- Data, jobs, or side effects stay consistent if the process crashes mid-flight.

High reliability demands readiness/health probes, timeouts/retries, idempotency, monitoring, and solid deployment workflows.

## 6. Matrix of Compose Operations and Process Effects

| Operation | Typical Signal / Sequence | Container After Operation | How Does Restart Policy Apply? |
|---|---|---|---|
| `docker compose stop api` | Sends stop signal, waits grace, force-kills if needed | **Stopped**, metadata intact | Manual stop; does not auto-restart immediately |
| `docker compose start api` | Starts existing container | Running if startup succeeds | Policy remains active for future exits |
| `docker compose restart api` | Stops and starts existing container | Running if succeeds | **Manual command**, distinct from Engine auto-restart on crash |
| `docker compose down` | Stops services, removes project containers/networks | Container **gone** | Policy cannot revive deleted containers |
| `docker compose kill api` | Defaults to force kill without stop grace wait | Process terminated | Never use as graceful shutdown |
| `docker compose up -d` | Creates/starts or recreates if config changed | Running under new config | Applies `restart` from new container |
| Process exits with error | Kernel/Engine records abnormal exit | Exited or restarted | `on-failure`/`always`/etc. apply per policy |
| Healthcheck reports unhealthy | Probe fails while process stays alive | Running yet unhealthy | Standalone Docker Engine normally **does not** auto-restart |

### 6.1. `docker compose restart` Does Not Apply Every YAML Change

After editing `restart`, `stop_signal`, `stop_grace_period`, `environment`, or `command` in `compose.yaml`, running `docker compose restart` may **not recreate containers to apply the new configuration**.

A safer workflow is:

```bash
docker compose config
docker compose up -d
docker compose ps -a
```

Compose recreates services whose config or image changed according to state and flags. Verify effective changes with `docker inspect` rather than equating a process restart with rolling out new configuration.

### 6.2. Distinguishing Service `restart` from `depends_on.restart`

Example:

```yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
        restart: true
  db:
    image: example/db:1
```

`depends_on: ... restart: true` is a distinct option governing how Compose handles **dependent services** when a dependency is updated/restarted via supported explicit Compose commands. It **is not equivalent** to service-level `restart: always` and does not automatically cover Engine crash auto-restarts.

`service_healthy` also requires a meaningful healthcheck on the dependency; this snippet illustrates structure, not a runnable stack.

### 6.3. `deploy.restart_policy` Is Not Identical to Service `restart`

The Compose Specification also defines:

```yaml
services:
  api:
    image: example/api:1
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 30s
```

These belong to the **deploy specification** and depend on deployment platform (such as an orchestrator handling tasks). Do not assume `docker compose up` on standalone Engine, Docker Swarm, and another Compose-converting platform enforce identical semantics. If combining service-level `restart` and `deploy.restart_policy`, check real runtime precedence and avoid conflicting policies.

In this lesson's lab, we use **service-level `restart`** on standard Docker Engine to observe restarts on error exits.

## 7. Lab: Comparing Graceful Shutdown, Force Stop, and Auto-Restart

This lab uses the **Python standard library** and **Alpine shell**, needing no database and no outbound network access once images are pulled. We intentionally define three services:

1. **`graceful`:** catches `SIGTERM`, cleans up in 2 seconds; Compose allows 8 seconds.
2. **`slow`:** catches `SIGTERM`, simulates an 8-second cleanup; Compose only allows 3 seconds, forcing termination.
3. **`flaky`:** exits with code 42 on its first run after running long enough; Docker Engine restarts it under `on-failure:3`, and on the second run it exits 0 and stops restarting.

This lab cleanly **separates causes**: the first two services are *intentionally stopped by the operator*; the third *exits on its own with a non-zero code*.

Prerequisites:

- Running Docker Engine and working Docker Compose plugin.
- Linux containers on native Docker Engine or Docker Desktop. POSIX signals like `SIGTERM` here apply to Linux containers; Windows containers have different semantics.
- Permission to pull `python:3.13-alpine` and `alpine:3.20` if not cached.
- Use a **new lab directory**, avoiding existing Compose project/volume names.
- Never run on production Docker hosts: this lab sleeps, forces exits, and triggers kills on the Engine.

### 7.1. Directory Structure

```text
signal-restart-lab/
├── worker.py
└── compose.yaml
```

Multi-line examples below use POSIX shell syntax (Linux/macOS). In PowerShell, adapt syntax or write Docker commands on one line. No step requires deleting broad non-project resources.

### 7.2. Create `worker.py` — Main Process Handling `SIGTERM`

Contents:

```python
import os
import signal
import sys
import time

name = os.environ.get("WORKER_NAME", "worker")
cleanup_seconds = float(os.environ.get("CLEANUP_SECONDS", "2"))
stop_requested = False


def on_sigterm(signum, frame):
    global stop_requested
    stop_requested = True
    print(
        f"[{name}] received SIGTERM; will stop accepting work",
        flush=True,
    )


signal.signal(signal.SIGTERM, on_sigterm)

print(
    f"[{name}] started as PID={os.getpid()}, "
    f"cleanup_seconds={cleanup_seconds}",
    flush=True,
)

while not stop_requested:
    # Simulate idle worker polling for shutdown flag.
    time.sleep(0.2)

print(f"[{name}] cleanup started", flush=True)
time.sleep(cleanup_seconds)
print(f"[{name}] cleanup complete; exiting 0", flush=True)
sys.exit(0)
```

**How it works:** Python runs directly as the container's main process via list-form command, catches `SIGTERM`, and logs. The handler only flips a flag and prints a brief line; the main loop breaks out and performs cleanup. In production, keep handlers minimal and safe; real cleanup needs cancellation-aware I/O and explicit deadlines.

In the lab, `time.sleep(cleanup_seconds)` merely **simulates** slow cleanup without writing files or transactions. When hit by `SIGKILL`, the program **never prints `cleanup complete`** because the kernel terminates the process immediately.

### 7.3. Create `compose.yaml` — Three Services, Three Behaviors

```yaml
name: signal-restart-lab

services:
  graceful:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./worker.py
        target: /app/worker.py
        read_only: true
    environment:
      WORKER_NAME: "graceful"
      CLEANUP_SECONDS: "2"
    stop_signal: SIGTERM
    stop_grace_period: 8s
    restart: "no"

  slow:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./worker.py
        target: /app/worker.py
        read_only: true
    environment:
      WORKER_NAME: "slow"
      CLEANUP_SECONDS: "8"
    stop_signal: SIGTERM
    stop_grace_period: 3s
    restart: "no"

  flaky:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -e /state/failed_once ]; then
          touch /state/failed_once
          echo "flaky first run: will exit 42 after 12s"
          sleep 12
          exit 42
        fi
        echo "flaky restarted: will exit 0 after 12s"
        sleep 12
        exit 0
    volumes:
      - type: volume
        source: retry_state
        target: /state
    restart: "on-failure:3"

volumes:
  retry_state:
```

**Configuration breakdown:**

| Service | Signal | Grace | Restart | Expected Outcome |
|---|---|---|---|---|
| `graceful` | `SIGTERM` | 8 seconds | `no` | Cleans up in 2s, exits 0 on stop |
| `slow` | `SIGTERM` | 3 seconds | `no` | Mid-8s cleanup when grace expires; force-stopped |
| `flaky` | Default per image/Engine | Not the focus here | `on-failure:3` | First run exits 42; auto-restarts; next run exits 0 |

`retry_state` is a **project named volume** retaining the `failed_once` marker across restarts of `flaky`. Without persistent state across restarts, the shell would treat every restart as the first run and loop infinitely. This demo volume is disposable and does **not** represent critical database storage.

In this example, each `flaky` run sleeps 12 seconds before exiting so we avoid Engine differences around short-lived startup crash detection. That is purely for lab clarity, not advice to add `sleep 12` to production apps.

### 7.4. Preflight and Launch

Inside `signal-restart-lab`:

```bash
docker compose version
docker context show
docker compose config
docker compose config --services
docker compose ls
docker volume ls
```

Verify no existing `signal-restart-lab` project belongs to someone else; ensure `worker.py` is a real file, not a directory. If the name collides, change the project name in the file or pass a unique `-p` and adjust volume checks accordingly.

Start:

```bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=40 --timestamps graceful slow flaky
```

Expected behavior once Python processes start:

- `graceful` and `slow` sit in `running`/`Up` waiting for signals.
- `flaky` prints `first run`, waits ~12 seconds, and exits with code 42.
- Docker Engine's restart policy restarts `flaky`; it finds `/state/failed_once`, prints `flaky restarted`, waits ~12 seconds, and exits 0.
- Under `on-failure`, exiting 0 on the second run **triggers no further restarts**.

To watch live progress:

```bash
docker compose logs --follow --timestamps flaky
```

Press Ctrl+C to stop watching once done. **With `up -d`, Ctrl+C on `logs --follow` does not stop the containers.**

Because each run takes ~12 seconds, `docker compose ps -a` early on shows `flaky` still `running`. Check logs and state **after the test cycle finishes** rather than expecting results in the first millisecond.

### 7.5. Test Graceful: Container Exits Before Grace Period

```bash
docker compose stop graceful
docker compose ps -a
docker compose logs --tail=30 --timestamps graceful
```

Expected logs:

```text
[graceful] started as PID=1, cleanup_seconds=2.0
[graceful] received SIGTERM; will stop accepting work
[graceful] cleanup started
[graceful] cleanup complete; exiting 0
```

Stop duration may slightly exceed 2 seconds due to scheduling/CLI overhead; the key point is the process exits **before the 8-second limit**, so Docker never force-kills it.

### 7.6. Test Exceeding Grace: Force Stopped

```bash
docker compose stop slow
docker compose ps -a
docker compose logs --tail=30 --timestamps slow
```

Expected logs may show:

```text
[slow] started as PID=1, cleanup_seconds=8.0
[slow] received SIGTERM; will stop accepting work
[slow] cleanup started
```

Notice **`cleanup complete` is missing** because Compose/Engine waited ~3 seconds before force-stopping. On Linux, exit code 137 suggests `SIGKILL`; inspect container metadata rather than relying on the code alone.

This illustrates **an app failing to finish cleanup within timeout**, not a recommendation to rely on `SIGKILL` for faster shutdowns.

### 7.7. Inspect Process Exits, Stop Config, and Restart Count

Retrieve container IDs (including stopped ones) using `ps -a -q`:

```bash
docker compose ps -a -q graceful
docker compose ps -a -q slow
docker compose ps -a -q flaky

# POSIX shell syntax; in PowerShell capture the ID first and inspect individually.
docker inspect "$(docker compose ps -a -q graceful)" \
  --format 'Exit={{.State.ExitCode}} Signal={{.Config.StopSignal}} Timeout={{.HostConfig.StopTimeout}}'

docker inspect "$(docker compose ps -a -q slow)" \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

docker inspect "$(docker compose ps -a -q flaky)" \
  --format 'Exit={{.State.ExitCode}} Restarts={{.RestartCount}} Policy={{.HostConfig.RestartPolicy.Name}} MaxRetries={{.HostConfig.RestartPolicy.MaximumRetryCount}}'
```

In this lab:

- `graceful` is expected to show `Exit=0` and stop signal `SIGTERM`.
- `slow` can show `Exit=137` from being force-stopped after grace; `OOMKilled=false` since no memory issue occurred.
- `flaky` is expected to show `Restarts` incremented at least once under `on-failure:3`, ending at `Exit=0`.

Exact attributes vary across Docker API/Engine versions—notably `StopTimeout` may print seconds or null/0 when using defaults. Cross-reference `docker compose config`, logs, and actual state instead of trusting one isolated field.

### 7.8. Cleaning Up the Lab Without Skewing Future Runs

When finished:

```bash
docker compose ps -a
docker compose down
docker volume ls
```

`docker compose down` removes containers and project network, yet **preserves named volume `retry_state`**. Consequently, running `up` again later finds `failed_once` still there, so `flaky` will not reproduce its first-run failure.

To wipe **only this lab's data** to rerun from scratch, remove the volume deliberately after confirming the project belongs solely to you:

```bash
# WARNING: removes project named volumes.
# Run only on this lab project when discarding retry_state is intentional:
# docker compose down --volumes
```

Note: if you already ran `down` earlier, Compose-tracked container references are gone, so `down --volumes` afterward may not remove an orphaned leftover volume. Always inspect:

```bash
docker volume ls
docker volume inspect signal-restart-lab_retry_state

# ONLY if you created this lab volume and no longer need its data:
# docker volume rm signal-restart-lab_retry_state
```

**Never run `prune`**, never delete volumes outside the lesson, and never treat missing data on a differently named volume as an error needing manual deletion.

## 8. Optional Practice: Updating Timeout and Applying Properly

Suppose we want `slow` to finish its 8-second cleanup. Change one line in the lab file:

```yaml
services:
  slow:
    stop_grace_period: 12s
```

This is a **partial edit**, not a standalone runnable Compose file. Keep the remaining service fields intact.

Then:

```bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose stop slow
docker compose logs --tail=30 --timestamps slow
```

Once the container is **recreated with the new configuration**, `slow` can print `cleanup complete` before the 12-second timeout and exit 0.

If you merely run `docker compose restart slow` after editing YAML, the container keeps using the old stop configuration. **Verify whether the container was recreated and check the live config in `docker inspect`.**

Increasing the timeout is justified when legitimate cleanup takes longer. If a worker hangs forever due to a bug, merely raising the grace period stalls deployments longer. Add application-level deadlines, logging, and safe task handling.

## 9. Graceful Shutdown in HTTP Services and Background Workers

The Python test above used `sleep` to simulate cleanup time. In real systems, graceful shutdown must match the **workload type** and recovery semantics.

### 9.1. HTTP APIs and Web Servers

A typical sequence:

1. Catch `SIGTERM` and mark the instance as **shutting down**.
2. Flip readiness to false or notify the router to stop sending **new requests**.
3. Stop accepting new connections/requests after an appropriate drain delay.
4. Let in-flight requests finish within a bounded deadline; safely cancel/roll back those exceeding it.
5. Flush required buffers, close connection pools, emit final metrics/logs, and exit.

```mermaid
sequenceDiagram
    participant D as Docker Engine
    participant A as HTTP application
    participant R as Reverse proxy / traffic controller
    participant Q as In-flight requests
    D->>A: SIGTERM
    A->>A: Mark not ready
    A->>R: Readiness changes / deregistration (if supported)
    R->>R: Stop sending new requests
    A->>Q: Allow completion until deadline
    Q-->>A: Completed or safely cancelled
    A->>A: Flush and close resources
    A-->>D: Exit 0 within grace period
```

**Limitation:** Docker Compose does not provide automatic traffic draining for reverse proxies/load balancers. An HTTP server can handle signals properly yet still receive requests during healthcheck sync delays or over keep-alive connections. In production, coordinate traffic handoff, connection draining, and shutdown deadlines across both proxy and application.

Never assume `stop_grace_period: 30s` makes the reverse proxy stop sending new traffic at second 0. Grace period is purely a process-exit deadline, not an HTTP connection-routing protocol.

### 9.2. Queue Consumers and Job Workers

A worker normally needs to:

- Stop pulling **new jobs** upon signal.
- Finish or checkpoint the active job if time allows.
- **Acknowledge** messages only after work completes per queue contract.
- On deadline expiry, abort or return the job to the queue via supported mechanisms.
- Make tasks **idempotent** to prevent side effects on redelivery.

Suppose a worker needs 40 seconds per job while `stop_grace_period` is 10 seconds: without checkpoints or clean queue redelivery, work is lost or duplicated.

Conversely, a 40-minute batch job shouldn't blindly get a 40-minute grace period. Break work into checkpointed steps, use queue leases/ACKs, guard transactions, and bound shutdown duration.

### 9.3. Databases

Databases require vendor-supported shutdown sequences: stop accepting new writes, flush WAL/logs, and guarantee transaction consistency. Never assume `SIGQUIT` or `SIGTERM` is "universally safest" across all database engines.

In Docker Compose:

- Use official images/configs with vendor-supported stop signals.
- Never alter `STOPSIGNAL`/`stop_signal` without knowing the database runtime.
- Size `stop_grace_period` around tested shutdown times, accounting for I/O load and checkpoints.
- Store data on proper volumes/storage with tested backups and restores.
- Distinguish **graceful shutdown** from **crash recovery after `SIGKILL`/host crash**; crash safety belongs to the database design.

## 10. Choosing Restart Policies by Service Role and Failure Mode

### 10.1. Continuously Running Web/API

A long-lived API might use:

```yaml
services:
  api:
    image: example/api:1
    restart: unless-stopped
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

This is purely illustrative; the image must exist and implement a shutdown handler. `unless-stopped` fits services meant to restart after unexpected exits while **respecting manual stops** across daemon restarts.

If a bad config makes the API crash continuously, this policy causes a restart loop. Inspect logs, exit codes, and backoff, and fix root cause rather than hoping restarts heal bad config.

### 10.2. Batch Jobs Exiting Cleanly After Completion

A job that finishes and exits 0 should not be restarted endlessly by `always` if intended to run once:

```yaml
services:
  nightly-export:
    image: example/exporter:1
    restart: "no"
```

Or use `on-failure` if the app and idempotency support retrying errors. Note that container restarts **do not replace a scheduler**, will not run "once a day," and do not prevent duplicate side effects.

### 10.3. Workers Recovering from Transient Failures

```yaml
services:
  worker:
    image: example/worker:1
    restart: "on-failure:3"
    stop_grace_period: 1m
```

This caps retry attempts. For services expected to stay up for months, a low cap leaves the worker `exited` after a short burst of errors. Clarify **who is responsible for detecting and restarting** afterward: Docker Engine, an orchestrator, or monitoring with a runbook.

### 10.4. Quick Selection Table

| Workload | Starting Policy to Consider | What Matters More Than `restart` |
|---|---|---|
| Always-on Web API | `unless-stopped` or `always` per ops policy | Graceful drain, readiness, retries, auth, SLOs |
| Long-lived worker | `unless-stopped`/`on-failure` per failure/recovery model | Idempotency, ack/checkpointing, queue leases |
| One-shot job | `"no"` or bounded `on-failure` | External scheduler, exit codes, duplicate prevention |
| Stateful database | Per image/database vendor and infra guidance | Crash recovery, backups, volumes, failover |
| CI test container | Usually `"no"` | Tests must propagate exit codes and fail pipelines cleanly |
| Orchestrator-managed task | Use orchestrator's policy | Avoid mixing conflicting restart layers |

A good choice reflects **service purpose**. There is no single best `restart` value for all services.

## 11. Observing Signals, Exit Codes, and Restart Counts

### 11.1. Validate Configuration Before Running

```bash
docker context show
docker compose config
docker compose ps -a
```

`docker compose config` prints the resolved Compose config after interpolation and merging, without guaranteeing running containers were **recreated to match the new config**. Inspect containers next.

### 11.2. Check Docker Engine Metadata

```bash
# In the lab, pick an existing project container.
docker compose ps -a -q graceful

# POSIX shell:
docker inspect "$(docker compose ps -a -q graceful)" \
  --format 'Restart={{.HostConfig.RestartPolicy.Name}} StopSignal={{.Config.StopSignal}} StopTimeout={{.HostConfig.StopTimeout}}'

docker inspect "$(docker compose ps -a -q flaky)" \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'
```

If `ps -a -q` returns empty, either the container does not exist or you are in the wrong project/context; **never pass an empty ID to `inspect` and conclude the config vanished**. After `docker compose down`, containers are removed and can no longer be inspected.

### 11.3. Inspect Logs with Timestamps

```bash
docker compose logs --timestamps --tail=80
docker compose logs --timestamps --tail=80 graceful
docker compose logs --timestamps --tail=80 slow
docker compose logs --timestamps --tail=80 flaky
```

When a service hits `SIGKILL`, buffered unflushed logs may be lost. Do not assume missing `cleanup started` lines mean the app never received `SIGTERM`. Combine timestamps, signal handler logs, Docker state, and external observability.

### 11.4. Why Doesn't Exit 137 Alone Prove OOM?

On Linux, `SIGKILL` normally yields exit code 137. Possible causes include:

- Force stop after exceeding `stop_grace_period`.
- Operator running `docker kill` / `docker compose kill` with `SIGKILL`.
- Kernel/cgroup killing the process due to **out-of-memory**.
- External platform termination.

Inspect:

```bash
docker inspect "$(docker compose ps -a -q slow)" \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}'
```

Combine with host/container memory metrics and event logs when suspecting OOM. `OOMKilled=false` does not absolutely rule out every host-wide memory issue, yet is a key indicator separating shutdown timeouts from memory limits.

### 11.5. Distinguishing `docker compose wait` from `up --wait`

Similar names, different goals:

- `docker compose wait` waits for target containers/services to **stop**, useful for finite tasks.
- `docker compose up --wait` (on supporting versions) waits for services to reach **running/healthy** state per Compose semantics.

Neither replaces `stop_grace_period` or guarantees shutdown handlers succeeded. Notably, **`docker compose wait` is not a general tool for waiting until dependencies are ready** before starting apps.

## 12. Limitations on Docker Desktop or Remote Engines

### 12.1. Docker Desktop with Linux Containers

Containers still use Linux signals and cgroups inside Docker Desktop's managed Linux environment. However:

- Host macOS/Windows signal semantics differ from Linux processes.
- Abruptly quitting Docker Desktop or the VM may cut off container graceful shutdowns.
- VM CPU/RAM/I/O limits can make cleanup slower than on native Linux servers.
- Stop/down commands are sent by Docker CLI to the Linux Engine, not directly to macOS/Windows host processes.

Never treat a passing laptop lab as proof production meets deadlines; test on the real deployment platform.

### 12.2. Remote Docker Context

If `docker compose stop api` runs from your laptop while Docker context points to server B, the signal is sent by Docker Engine on **server B** to server B's container. Do not run `ps` on your laptop and wonder why the container process isn't visible.

```bash
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}}'
```

Before any stop or volume cleanup, confirm both **project name** and **Docker context**. Identical Compose files on two Engines govern two completely independent container sets.

### 12.3. Windows Containers and Orchestrators

The `SIGTERM`/`SIGKILL` examples here target Linux containers. Windows containers and cluster orchestrators use distinct signaling, termination grace, healthchecks, and restart policies. Never transplant Linux signal settings verbatim to Windows, Swarm, or Kubernetes expecting identical behavior.

## 13. Common Mistakes When Stopping or Auto-Restarting

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| `compose stop` waits full grace then force-kills | PID 1 misses signal, handler hangs, or cleanup too slow | Inspect command/entrypoint, logs, stop timeout; test carefully |
| App uses shell wrapper and stops ungracefully | Shell fails to forward signal to child | Use exec form or `exec` in wrapper; consider `init: true` |
| `stop_signal` set yet cleanup never runs | App ignores signal or wrong signal semantics | Check runtime docs, PID 1, and signal handler |
| `stop_grace_period: 60s` yet stops quickly | Process exited cleanly well before 60s | Expected behavior; timeout is an upper bound |
| Shutdown cut off mid-cleanup | Cleanup exceeded grace or hung on I/O | Measure drain time, raise deadline reasonably, add checkpoints |
| Exit 137 assumed to be OOM | Actually `stop` timeout hitting `SIGKILL` | Check `OOMKilled`, logs, and stop duration |
| `restart: always` yet container stays down after `compose stop` | Docker records manual stop | Run `docker compose start` to resume |
| `restart: unless-stopped` stays off after daemon restart | Container was manually stopped earlier | Expected `unless-stopped` semantics |
| `on-failure` didn't restart after exit 0 | Exit 0 means clean completion | Pick policy matching workload goal |
| Container crash-loops despite `restart: always` | Restarts cannot fix bad config/credentials/dependencies | Inspect logs, restart count, and root cause |
| Healthcheck turns `unhealthy` yet no restart happens | Standalone Docker Engine doesn't restart purely on `unhealthy` | Add alerting / health-aware orchestration |
| After `compose down`, restart policy doesn't revive container | Container was **removed** | Run `compose up` or use an orchestrator |
| Edited `stop_grace_period`, `compose restart` kept old timeout | Container wasn't recreated from new Compose config | Run `docker compose up -d`, inspect container |
| `depends_on.restart: true` didn't restart app on DB crash | Applies only to supported explicit Compose operations | Use app retries and own restart policy |
| Worker duplicates jobs after crash/restart | Job lacked ACK or idempotency | Implement ACKs, dedupe, and checkpoints |
| Long grace yet API keeps taking requests during stop | Missing readiness/draining or proxy didn't deregister | Implement pre-drain/readiness and test from client path |
| Shutdown slows down under host CPU pressure | CPU quota/throttling or host contention | Measure CPU/memory/IO alongside shutdown latency |
| `docker compose ps -q` empty for exited container | Default `ps` may exclude exited containers | Pass `docker compose ps -a -q` |
| Some `inspect` fields differ from docs | Different Docker API/Engine/OS version | Check `docker compose config`, status, logs, and supported fields |
| Process hangs after `SIGTERM` due to child processes | Missing signal forwarding/waiting | PID 1 forwarding, `init`, child cancellation |

### 13.1. Shutdown Timeout Investigation Flow

```mermaid
flowchart TD
    A["Compose stop slow / exit 137"] --> B{"Container exists to inspect?"}
    B -->|"No"| C["Check logs/project/context; reproduce in lab"]
    B -->|"Yes"| D{"OOMKilled true?"}
    D -->|"Yes"| E["Investigate memory limits and kernel OOM"]
    D -->|"No"| F{"Did stop signal reach right PID 1?"}
    F -->|"No"| G["Fix entrypoint/shell wrapper/init"]
    F -->|"Yes"| H{"Did cleanup finish before grace?"}
    H -->|"Yes"| I["Check exit/status and other kill sources"]
    H -->|"No"| J["Measure duration, bound draining, add checkpoints/timeout"]
```

Not every exit 137 stems from too short a `stop_grace_period`. Logs, PID 1, OOM flags, and stop duration must be analyzed **together**.

## 14. Runbook for Stopping and Redeploying a Compose Service

| Phase | Action | Evidence to Collect |
|---|---|---|
| **Preflight** | Confirm right Engine, project, service, and state | `docker context show`, `docker compose config`, `ps -a` |
| **Impact review** | Identify active requests/jobs/transactions and dependencies | SLOs, queue backlog, active connections |
| **Policy check** | Review `restart`, `stop_signal`, `stop_grace_period` | Compose config + `docker inspect` |
| **Shift traffic** | Stop/drain new requests, flip readiness if needed | Probe and proxy metrics |
| **Stop** | `docker compose stop SERVICE` or controlled rollout | Signal and cleanup logs |
| **Verify** | Inspect exit code, OOM, timeouts, partial jobs/transactions | `ps -a`, `inspect`, logs, metrics |
| **Apply new config** | `docker compose up -d` if image/config changed | New container config, startup/health |
| **Post-check** | Smoke test, latency, queues, data, alerts | Request and business outcomes |
| **Rollback** | Restore compatible image/config, handle partial state | Rollback runbook and protected data |

### 14.1. Why `restart` Is Not How You Deploy a New Version

`docker compose restart SERVICE` stops and starts the existing container, rather than swapping images/builds or coordinating migrations. When the Compose file changes image, environment, mounts, or stop policies, reapply configuration intentionally—usually via `docker compose up -d`. Never assume zero downtime solely because the command exited 0.

### 14.2. Bound Shutdown Time Inside and Outside the App

An app can budget its own internal deadlines:

```text
Traffic drain budget:       2–5 seconds (example, per proxy)
In-flight job budget:      20 seconds (example, per workload)
Resource cleanup budget:    5 seconds
Total stop grace:          larger than required sum where appropriate
```

These numbers are conceptual examples, not universal recommendations. Measure real durations and add reasonable overhead. **If outer infrastructure enforces a shorter deadline than Compose**, your app will still be killed before your declared Compose grace period finishes.

## 15. Design Checklist for Safe Service Shutdown and Restart

1. Check entrypoint/command: which process receives signals, and is it the proper PID 1?
2. Use exec form or a wrapper ending in `exec` where appropriate.
3. With multiple child processes, handle signal forwarding and reaping; consider `init: true` per platform.
4. Define explicit `SIGTERM` behavior rather than relying solely on language defaults.
5. Change `stop_signal` only with documentation and tests confirming the new signal's semantics.
6. Size `stop_grace_period` based on request/job/transaction completion times and infrastructure limits.
7. Bound cleanup logic itself with deadlines so it never hangs forever on I/O.
8. Stop taking new work and handle readiness/draining before exiting if routed behind a proxy.
9. For background jobs, ensure ACKs/checkpoints and idempotency if force-killed.
10. For databases, follow vendor signal/shutdown contracts and backup/restore workflows.
11. Pick `restart: "no"`, `always`, `on-failure`, or `unless-stopped` to match service lifecycle.
12. Never set `always` on one-time jobs unless infinite re-runs are wanted.
13. Understand manual stop vs. crash; test daemon restarts when policy demands it.
14. Never assume `unhealthy` automatically triggers Docker restarts.
15. Inspect `deploy.restart_policy` and `depends_on.restart` separately from service `restart`.
16. Use `docker compose config` and `inspect` to verify stop/restart policy updates actually applied.
17. Monitor exit codes, restart counts, OOM flags, and timestamped shutdown logs.
18. Test both clean shutdowns and timeout/`SIGKILL` scenarios in a dedicated environment.
19. Never treat `docker compose kill`/`down -v`/`prune` as default production cleanup.
20. Document verification, rollback, and partial-job recovery steps before rollout.

## 16. Self-Check Questions

1. How do `stop_signal`, `stop_grace_period`, and `restart` differ in responsibility?
2. In a Linux container, which process normally receives stop signals from Docker?
3. Why can `sh -c 'python server.py'` prevent signals from reaching Python as expected?
4. What does `exec python server.py` in a shell wrapper solve?
5. Does `init: true` make an app automatically know how to flush transactions before exiting?
6. Before setting `stop_signal: SIGQUIT`, why must you verify the application's contract?
7. What steps does Docker take after sending the stop signal if the process fails to exit within the grace period?
8. If cleanup takes 2 seconds while grace is 30 seconds, must Docker wait the full 30 seconds?
9. How do `restart: "no"`, `always`, `unless-stopped`, and `on-failure` differ?
10. Why doesn't `restart: always` restart a container immediately after `docker compose stop`?
11. What is the key difference between `always` and `unless-stopped` when the daemon restarts?
12. Why doesn't `on-failure` restart after a job exits 0?
13. Does `restart: "on-failure:3"` fix permanent bad-credential errors?
14. Why doesn't standalone Docker Engine auto-restart purely because healthcheck turns `unhealthy`?
15. Once `docker compose down` deletes a container, does the restart policy recreate it?
16. Why isn't `docker compose restart` guaranteed to apply new configuration?
17. Is `depends_on.restart: true` synonymous with `restart: always`?
18. For a worker processing messages, what prevents duplicate processing after a force stop?
19. Why isn't exit code 137 enough to conclude OOM?
20. In the lab, why does `graceful` usually exit 0 while `slow` can exit 137?
21. Why did `flaky` need a volume preserving first-run state when demonstrating restarts?
22. Why is `docker compose ps -a -q` helpful when a container has exited?
23. How do `docker compose wait` and `docker compose up --wait` differ in goal?
24. How do Docker Desktop Linux containers differ from Windows containers when applying Linux signals?
25. If an API stops accepting connections yet a proxy keeps sending new requests, will raising `stop_grace_period` solve the root problem?

### Reference Key

- **Questions 1–5:** Signals target PID 1; apps need proper handlers and main processes. Exec form avoids wrapper shells; `init` assists forwarding/reaping without doing business cleanup.
- **Questions 6–8:** Signal choice must follow app contract; exceeding grace triggers force kill. Early exit finishes without waiting out the full timeout.
- **Questions 9–13:** Restart policy governs reactions to exits and daemon lifecycle; manual stops are handled separately. `on-failure` checks non-zero exits and cannot heal broken configs.
- **Questions 14–17:** Healthchecks do not trigger restarts in standard Docker Engine; `down` deletes containers. Compose restart, dependency restart, and service restart policy are distinct mechanisms.
- **Questions 18–22:** Jobs need checkpoints/idempotency; 137 covers multiple `SIGKILL` sources. The lab contrasts grace limits and cross-restart volume state; `ps -a` includes exited containers.
- **Questions 23–25:** `compose wait` waits for containers to stop; `up --wait` checks running/healthy state. Linux signals do not apply verbatim to Windows containers; proxy-level readiness/draining remains necessary.

**Conclusion:** Operating Docker Compose safely requires separating **the stop request signal**, **the time budget for graceful exit**, and **the restart policy after exit**. `stop_signal` delivers the request to the main process, `stop_grace_period` bounds cleanup duration, and `restart` governs when Docker Engine tries recovering exited processes. Only by pairing them with signal-aware entrypoints, graceful draining, idempotency, health/readiness probes, log inspection, and deployment runbooks can teams stop and restart Compose services while minimizing disruption and data loss.
