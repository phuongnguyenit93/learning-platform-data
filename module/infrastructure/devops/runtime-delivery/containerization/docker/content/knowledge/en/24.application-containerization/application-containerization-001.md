# Choosing the Main Process and Separating Services by Operational Lifecycle

## Learning Objectives

After this lesson, you will be able to:

- Select the **main process** that Docker tracks for a container and explain the relationship between `PID 1`, the `running/exited` state, exit codes, and restart mechanisms.
- Properly use `CMD`, `ENTRYPOINT`, and **exec** vs. **shell** forms in a Dockerfile; understand their impact on signal forwarding, command overrides, and process lifecycle.
- Design a **graceful** application shutdown when Docker sends `SIGTERM`, choose an appropriate wait period before `SIGKILL`, and handle in-flight requests or jobs.
- Identify when `--init`/`init: true` is needed to reap zombie processes, and distinguish a minimal init from a supervisor managing multiple services.
- Explain why "**one primary operational responsibility per container**" is more useful than a rigid "one process per container" rule.
- Separate web/API, background workers, schedulers, and migration/bootstrap jobs into **services with distinct lifecycles, scaling profiles, resources, permissions, and restart policies**.
- Use **the same image** for multiple runtime roles via `command` in Docker Compose when appropriate.
- Build and test a self-contained Python/Compose lab comprising a web server, worker, bootstrap job, and optional scheduler; verify signal handling and exit statuses.
- Distinguish healthchecks, startup dependencies, and restart policies from work-processing correctness, data durability, and failure recovery.

## 1. Why Does Choosing the Right Main Process Matter?

A container is not a miniature virtual machine that must run a full init system, SSH daemon, cron daemon, web server, and database in the same space. In a typical Linux Docker container, Docker starts a single main process defined by **`ENTRYPOINT` and/or `CMD`** and observes the lifecycle of that process.

If the main process exits, the container transitions to the **`exited`** state, even if child processes or sockets belonging to the same workload existed earlier. If the main process remains alive while the critical application behind it has died, Docker may still report **`running`**. Both cases show that choosing the wrong main process causes operational signals to misrepresent the service.

~~~mermaid
flowchart TD
    A["Image: ENTRYPOINT/CMD"] --> B["Docker creates container"]
    B --> C["Main process in container"]
    C --> D{"Is main process alive?"}
    D -->|"Yes"| E["Container running"]
    D -->|"No"| F["Container exited + exit code"]
    E --> G["Healthcheck can report healthy/unhealthy"]
    F --> H["Restart policy/controller decides recovery"]
~~~

For example, consider a script that launches a web server in the background and exits immediately:

~~~sh
#!/bin/sh
python /app/server.py &
echo "Started web server"
~~~

The shell script finishes after the `echo` command; the process Docker treats as main can exit, causing the container to stop along with its lifecycle. The `&` operator is not the right way to "daemonize" a containerized workload.

**Rule:** Choose as the main process the process that **represents the work the container must keep performing**. For a web container, that is usually the HTTP server; for a worker, it is the job-consumer loop; for a migration, it is the task that runs to completion and exits with a reliable exit code.

## 2. "One Service per Container" Does Not Mean "Exactly One Process"

Docker Docs recommend separating **areas of concern**: a container should handle one clear operational service or role. This **does not prohibit** the service from spawning multiple helper or child processes.

Reasonable examples:

- Nginx or Apache with **master + worker processes** all serving a single HTTP function.
- Gunicorn running a master and multiple Python workers to serve **the same API**.
- An application spawning a subprocess to handle a local task whose lifecycle depends on the main process.
- A main process launching tightly managed helpers and stopping them along with its own lifecycle.

Examples worth separating:

- Nginx serving HTTP **and** a PostgreSQL database storing persistent data.
- An API **and** a background queue consumer that need independent scaling or rollback.
- A web server **and** a cron daemon that could create duplicate jobs when scaling replicas.
- Schema migration **and** a web server bundled via a shell script for "deployment convenience."

| Split Approach | Reasonable? | Reason |
| --- | --- | --- |
| 1 HTTP server + multiple server worker processes | Usually yes. | Same responsibility and HTTP serving lifecycle. |
| 1 API + small helper managed by the main process | Possibly. | When the helper shares the lifecycle and signals are forwarded properly. |
| 1 API + PostgreSQL | Usually no. | Different persistence, backup, upgrade, and resource needs. |
| 1 API + queue consumer | Usually should split. | Different scaling, retry, failure, and resource priority profiles. |
| 1 application + one-off migration | Should split as a job. | Migration must complete and exit; API must stay long-running. |
| 1 container with multiple services that cannot be split due to legacy constraints | Exception exists. | Requires a supervisor, signal forwarding, child reaping, and clear health policy. |

**The right unit of design is responsibility and lifecycle**, not PID count.

## 3. What Is PID 1 in a Linux Container?

Within its isolated PID namespace, the first process is typically seen as **PID 1**. With an exec-form Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
CMD ["python", "-u", "server.py"]
~~~

Without an init wrapper, Python is typically PID 1 inside the container. Docker Engine sends stop signals to the **main process**, and Docker relies on that process's exit status to determine that the container has terminated.

### Two Important Responsibilities of PID 1

1. **Signal handling:** Linux PID 1 has special rules for signals with default actions. Applications should actively handle `SIGTERM` to shut down cleanly; do not assume every runtime behaves like a regular process.
2. **Reaping child processes:** In certain cases, PID 1 adopts and reaps orphaned child processes. If the parent does not call `wait()` properly, zombie processes can accumulate.

**Note:** When running a container with `--init` or Compose `init: true`, a tiny init can become PID 1 while the application runs as a child process. The goal remains proper lifecycle management; the business binary does not strictly have to hold PID 1 directly.

### PID Namespaces Can Vary by Configuration

The examples in this lesson assume Docker Engine running **Linux containers with the default PID namespace**. If using `--pid=host`, sharing a PID namespace, or running Windows containers, specific conclusions about PID numbers and signal handling must be verified against that runtime.

## 4. Normal Stop Flow: SIGTERM, Grace Period, SIGKILL

When running `docker stop CONTAINER` in standard Linux-container mode:

1. Docker sends the configured stop signal to the main process; the default is typically **`SIGTERM`** unless the image declares another signal.
2. Docker waits for a **grace period** so the application can close listeners, finish or return in-flight work, and release resources.
3. If the main process does not exit within the timeout, Docker can force termination with **`SIGKILL`**.

~~~mermaid
sequenceDiagram
    participant Operator as docker stop
    participant Engine as Docker Engine
    participant Process as Main process
    Operator->>Engine: stop container
    Engine->>Process: SIGTERM or configured stop signal
    Process->>Process: Stop accepting new work; drain
    alt Completes before deadline
      Process-->>Engine: Exit 0 / appropriate exit code
    else Timeout exceeded
      Engine->>Process: SIGKILL
    end
    Engine-->>Operator: Container stopped
~~~

The default timeout can depend on the OS, container runtime, and version. In Linux Docker Engine examples, the wait time is commonly known as **10 seconds**, but **do not hardcode** it as a portable guarantee. Set a duration suitable for your workload.

~~~bash
# Allow up to 20 seconds before forcing termination.
docker stop --time 20 TEN_CONTAINER
~~~

In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_grace_period: 20s
~~~

**Do not use `docker kill` as the default stop step.** `docker kill` usually sends `SIGKILL` immediately, skipping the drain window unless another signal is specified. Forced termination can sever requests and require application-level recovery for in-flight jobs.

## 5. ENTRYPOINT and CMD: What Determines the Main Process?

Dockerfiles have two related directives:

- **`ENTRYPOINT`:** the relatively fixed main executable the image intends to run.
- **`CMD`:** the default command or **default arguments** appended to `ENTRYPOINT`.

Example of an app image with a CLI:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["web"]
~~~

Default run:

~~~bash
docker run --rm IMAGE
# Runs python -u /app/app.py web
~~~

Overriding arguments:

~~~bash
docker run --rm IMAGE worker
# Runs python -u /app/app.py worker
~~~

If you need to replace the executable itself, `--entrypoint` can override `ENTRYPOINT`:

~~~bash
docker run --rm --entrypoint python IMAGE -V
~~~

### When Only CMD Is Defined

~~~dockerfile
CMD ["python", "-u", "/app/app.py", "web"]
~~~

Here, trailing arguments passed to `docker run IMAGE ...` typically **replace the entire CMD**. In Compose, `command` overrides the image's `CMD`; `entrypoint` overrides `ENTRYPOINT` and can alter how `CMD` is processed.

| Image Configuration | `docker run IMAGE` | `docker run IMAGE worker` |
| --- | --- | --- |
| `ENTRYPOINT ["app"]` + `CMD ["web"]` | `app web` | `app worker` |
| Only `CMD ["app", "web"]` | `app web` | Attempts to run `worker` as the executable if no ENTRYPOINT is set. |

**Therefore:** If you want the same image to run multiple roles via a single word like `web`/`worker`, a fixed exec-form `ENTRYPOINT` can be helpful. If Compose manages the **entire command**, using a default `CMD` and overriding with full argv is also clear.

## 6. Exec Form vs. Shell Form: Direct Impact on Signals

These two Dockerfiles are not equivalent:

~~~dockerfile
# Commonly recommended: exec form.
CMD ["python", "-u", "/app/app.py", "web"]
~~~

~~~dockerfile
# Shell form: Docker typically invokes /bin/sh -c ...
CMD python -u /app/app.py web
~~~

In shell form, the shell can remain the main process and launch Python as a child. Some shells **do not forward SIGTERM** properly to child processes, preventing Python from performing a graceful shutdown.

~~~text
Exec form:
  Docker stop -> python (main process)

Shell form without exec:
  Docker stop -> /bin/sh (main process)
                  └── python (child; may not receive signal)
~~~

To intentionally use environment variables or shell logic, write a wrapper that **ends with `exec`**:

~~~sh
#!/bin/sh
set -eu

# Lightweight configuration step; do not run the server in the background.
echo "Starting role: ${APP_ROLE:-web}"
exec python -u /app/app.py "${APP_ROLE:-web}"
~~~

`exec` replaces the shell with the Python process, allowing signals to reach the main process directly. Do not place logic that needs to run **after** `exec`, because the shell process has been replaced.

**Do not use `exec` blindly** if the wrapper must manage multiple child processes or run cleanup after the main process finishes. In that case, handle signals, child waiting, and exit codes with a properly designed supervisor or wrapper.

## 7. Why Is "Daemonizing" an App in a Container a Common Anti-Pattern?

Many server programs have options to move themselves to the background:

~~~text
nginx can run in daemon mode by default
gunicorn ... --daemon
node server.js &
python app.py &
~~~

If the process tracked by Docker is a launcher that exits immediately after forking, the container can exit. In Docker, prefer **foreground mode**:

~~~dockerfile
FROM nginx:alpine
# The official Nginx image already has an appropriate startup command.
# If building an Nginx image yourself, configure daemon off to run in foreground.
~~~

Illustrative principles:

~~~text
nginx -g "daemon off;"
gunicorn app:app --bind 0.0.0.0:8080
python -u app.py
~~~

Do not copy these commands verbatim if the image does not have the application and dependencies installed. The common principle is that the process representing the service **keeps running in the foreground** so Docker tracks its lifecycle accurately.

### "Keeping a Container Alive" with Sleep Is Poor Design

~~~dockerfile
# Do not use this to keep a dead service in the Up state.
CMD ["sh", "-c", "python /app/server.py & tail -f /dev/null"]
~~~

If Python dies, `tail` keeps running and the container may report `Up` even though the application is gone. A healthcheck can help detect this, but it cannot fix Docker tracking the wrong main process.

## 8. What Does Responsible Signal Handling Look Like?

For an HTTP server, receiving `SIGTERM` may require:

1. Stopping acceptance of new requests.
2. Letting in-flight requests finish within a reasonable deadline.
3. Closing listeners and connection pools, and flushing logs/metrics.
4. Signaling a not-ready state to the router when supported by the architecture.
5. Exiting with an appropriate code after cleanup.

For a queue worker:

1. Stopping fetches of new jobs.
2. Finishing the current job **or** returning the job to the queue according to the protocol.
3. Sending ACK only after the job's side effects have been successfully committed.
4. Ensuring idempotency when a job might be redelivered.
5. Exiting before the deadline or allowing retry mechanisms to recover.

### Graceful Shutdown Is Not Just "Catch SIGTERM and Exit 0"

Faulty example:

~~~python
import signal
import sys

signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
~~~

This snippet makes the process exit immediately on `SIGTERM`, **without waiting for in-flight requests or jobs**. For stateful workloads or data writes, design **real draining and cleanup**, not merely a changed exit code.

### Exit Codes Carry Operational Meaning

| Exit Status | Interpretation |
| --- | --- |
| `0` | Process exited successfully per its contract. Appropriate for completed one-shot jobs. |
| Nonzero | Process reported an error; may trigger restart policies or failure handling. |
| `137` (common) | Process was terminated by `SIGKILL` or another reason yielding 128+9; check OOM/state/logs to confirm. |
| `143` (common) | Process terminated due to `SIGTERM` if unhandled or returning that code; do not automatically assume a business logic error. |

Values **`137`/`143` are not the sole diagnostic source**. Cross-check `State.OOMKilled`, Docker events, deployment history, and application logs.

## 9. STOPSIGNAL and stop_grace_period: Do Not Conflate Them

In a Dockerfile:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

This directive selects **which signal Docker sends on stop** unless overridden at runtime. In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 25s
~~~

These are two independent controls:

- `stop_signal`/`STOPSIGNAL`: **what signal to send**.
- `stop_grace_period`/`docker stop --time`: **how long to wait** before forced termination.

Some legacy applications use special shutdown conventions such as `SIGQUIT`. Change the signal only after reading framework/app documentation; never switch to `SIGKILL` to "stop faster" if data consistency matters.

**Platform differences:** These examples focus on Linux containers. Windows container process shutdown has its own semantics and timeouts; do not carry POSIX signal rules verbatim onto Windows.

## 10. Child Processes, Zombies, and `--init`

Some applications spawn subprocesses, for example:

- A worker invoking `ffmpeg` to encode video.
- An API invoking a PDF generation tool.
- A test runner spawning multiple browser processes.
- A master server spawning worker children.

If the parent does not reap child exit statuses via `wait()`, **zombie processes** can remain. A large number of zombies can exhaust the PID/process table or complicate operations.

Docker provides a minimal init option:

~~~bash
docker run --rm --init IMAGE
~~~

In Compose:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    init: true
~~~

A tiny init (typically `docker-init`/Tini depending on Docker Engine) runs as PID 1 to forward signals and reap child processes. It **does not**:

- Replace code needed for safe job handling.
- Turn three independent services into an easily scalable deployment model.
- Automatically restart dead child processes if the application lacks a supervisor.
- Add healthchecks or guarantee readiness.

**Note:** `init: true` does not mean every app must enable it. Choose it when the workload needs subprocess reaping or PID 1 behavior is proven to cause issues; verify actual Engine/Compose support.

## 11. When Is a Supervisor or Multi-Process Wrapper Needed?

Occasionally a legacy product requires two binaries to live in one container with tight internal coupling. If they cannot be separated immediately, you can use:

- **A wrapper script** responsible for spawning, forwarding signals, waiting/reaping, and propagating exit codes.
- **A process supervisor** designed for managing children, restarts, and per-process logs.
- **A tiny init** combined with a supervisor or wrapper when appropriate.

### Illustrative Wrapper Example (Not a Production Supervisor)

~~~sh
#!/bin/sh
set -u

./metrics-helper &
helper_pid=$!

./main-server &
server_pid=$!

stop_all() {
    kill -TERM "$server_pid" "$helper_pid" 2>/dev/null || true
}

trap 'stop_all' TERM INT

wait "$server_pid"
server_status=$?

stop_all
wait "$helper_pid" 2>/dev/null || true
exit "$server_status"
~~~

This is only a **sketch** for a two-process problem. In production you must also consider:

- If the helper dies early, does this script detect it and surface an appropriate status?
- When `wait` is interrupted by a signal, does it return the expected status?
- Are there unreaped children/grandchildren requiring process-group signaling?
- If the main server exits on its own while the helper is still processing, is there enough grace time to stop cleanly?
- Can a proper supervisor match the startup and failure contracts of both processes?

If two processes need **different scaling, restarts, credentials, or deployment cadences**, splitting containers is usually better than building a complex supervisor inside one image.

## 12. Use Lifecycle to Define Service Boundaries

Before designing a Dockerfile or Compose file, map out a role table:

| Role | Normal State | Scaling Pattern | On Stop | Key Distinctions |
| --- | --- | --- | --- | --- |
| **Web/API** | Long-running, listening for HTTP/gRPC. | Multiple replicas by traffic. | Drain requests/connections. | Ports, readiness, ingress/TLS. |
| **Queue worker** | Long-running, pulling jobs. | By backlog/throughput. | Stop pulling; finish or requeue. | Idempotency, retry, visibility timeout. |
| **Scheduler** | Long-running, enqueuing scheduled jobs. | Usually needs leader election or single-scheduler design. | Stop emitting new jobs. | Avoid duplicate schedules. |
| **Migration** | Runs to completion and exits. | Usually one coordinated/locked job. | Do not interrupt transactions arbitrarily. | Schema locks, backup, rollback. |
| **Seed/bootstrap** | Runs once with deterministic result. | Do not scale arbitrarily. | Exit code must be reliable. | Idempotent on rerun. |
| **Database** | Long-running, manages state. | Via dedicated replication/clustering. | Engine-specific flush/checkpoint. | Volumes, backup, upgrade, credentials. |
| **Metrics/log agent** | Long-running, observes workloads. | Per host/pod/app per architecture. | Flush logs/metrics. | Permissions, sensitive data, isolation level. |

**Ask four questions before merging two roles:**

1. Do they share the same **start–run–stop** pattern and retry policy?
2. Do they need to **scale** independently?
3. Do they require different **permissions, networks, data, or resources**?
4. When one role fails, should the other be forced to die or restart with it?

If most answers are "different," separating services/containers usually reduces coupling.

## 13. Why Should Web and Worker Usually Be Two Services?

Suppose an API handles lightweight HTTP requests while a worker encodes videos or sends emails.

If run together:

- Increasing web replicas inadvertently increases workers even when the queue does not need extra capacity.
- Scaling workers for backlog creates unnecessary HTTP listeners, memory footprint, and attack surface.
- High-CPU worker tasks can increase API latency.
- A worker crash can take down the web process or vice versa.
- Restarting or deploying a new web version can cut off in-flight jobs.

If separated:

~~~mermaid
flowchart LR
    CL["HTTP clients"] --> WEB["web service<br/>replicas by RPS"]
    WEB --> Q["Queue / broker"]
    Q --> WORK["worker service<br/>replicas by backlog"]
    SCHED["scheduler<br/>leader/lock"] --> Q
    MIG["migration job<br/>exit 0"] --> DB["Database + volume"]
    WEB --> DB
    WORK --> DB
~~~

Web and worker can share the same source code and built image while using different **commands**, configs, resources, and policies. **Separating runtime roles does not require creating a separate repository or image for every role.**

## 14. Using the Same Image with Different Commands per Role

Suppose an application exposes a single CLI:

~~~text
python -u app.py web
python -u app.py worker
python -u app.py scheduler
python -u app.py migrate
~~~

The Dockerfile uses:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "-u", "/app/app.py", "web"]
~~~

Compose can override the command:

~~~yaml
services:
  web:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "web"]

  worker:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "worker"]

  scheduler:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "scheduler"]
~~~

This is an **architectural pattern**; `example/app:1.0` is not a buildable image from this snippet without preparing actual source code. The complete lab in a later section uses a buildable image.

### Why Is This Approach Useful?

- **One artifact** is built, tested, scanned, and digest-pinned once.
- Multiple roles run with consistent dependency versions.
- Permissions, environment, resource constraints, and restart policies can be separated at **service runtime**.
- Rolling back a release can reference the same image digest; which role needs rollback can be decided independently during deployment.

Not every role must share an image: if a worker requires huge CUDA/FFmpeg libraries while the API only needs a slim runtime, splitting images or using different multi-stage targets can be better for attack surface and size.

## 15. COMMAND/ENTRYPOINT in Compose and CLI

When selecting roles via Compose:

| Item | Meaning | Notes |
| --- | --- | --- |
| `command: ["python", "-u", "app.py", "worker"]` | Overrides the image's default `CMD`. | Provide full argv if the image has no `ENTRYPOINT`. |
| `entrypoint: [...]` | Overrides the image's `ENTRYPOINT`. | Can change how `CMD` is interpreted; review carefully. |
| `init: true` | Requests a minimal init when supported by Engine. | Main application may no longer be PID 1. |
| `stop_signal: SIGTERM` | Chooses the stop signal. | Must match what the process/framework handles. |
| `stop_grace_period: 30s` | Graceful shutdown wait duration. | Must fit work deadlines. |
| `restart: on-failure` | Runtime restarts on nonzero exit per policy. | Not an automatic business-level retry mechanism. |
| `healthcheck` | Probe-based health signal. | Does not make Docker Engine restart unhealthy containers by default. |

One anti-pattern is overriding `entrypoint` just to run a shell script and forgetting `exec`. Inspect both with:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' IMAGE:TAG
docker container inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' TEN_CONTAINER
~~~

These two commands compare the image defaults with the final command applied to the container.

## 16. Restart Policy Must Match Long-Running vs. One-Shot Nature

Common modes:

| Policy | General Meaning | Suitable For |
| --- | --- | --- |
| `no` (Docker default when unset) | Do not auto-restart after the process exits. | Labs, one-shot jobs whose exit status must be observed. |
| `on-failure` | Restart on nonzero exit, optionally bounded by max retries. | Certain workers/servers needing process-level crash recovery. |
| `always` | Runtime attempts to keep the container running per policy. | Long-running services with controlled stop/recovery. |
| `unless-stopped` | Similar to `always`, but respects manual stop state per runtime semantics. | Long-running services managed by the Engine. |

**One-shot jobs** such as migrations must finish with `exit 0` on success. Never attach `restart: always` to a migration: Docker could keep rerunning the job after completion, risking unintended data changes.

**Workers** may need restarts after a process crash, but container restarts **do not guarantee jobs are not processed twice**. Queue delivery, ACK, and idempotency must be handled by the application and broker.

**HTTP servers** should have startup health/readiness, resource limits, and a stop grace period; do not rely solely on `restart: always` to mask crash-loops caused by misconfiguration.

## 17. Healthcheck and Process State Are Two Orthogonal Axes

Docker can report:

~~~text
Up 2 minutes (healthy)
Up 2 minutes (unhealthy)
Exited (1)
~~~

A running container can be `unhealthy` if its probe fails. Conversely, a container without a `HEALTHCHECK` can be `Up` while the API fails to serve valid requests.

**Important:** Standalone Docker Engine does not restart a container by default solely because it is `unhealthy`; an external orchestrator or controller may enforce its own policy.

When choosing a healthcheck:

- **Web:** probe a lightweight, non-mutating endpoint; optionally factor in readiness of essential dependencies.
- **Worker:** check a heartbeat, event loop, or real progress signal—do not treat "queue currently empty" as an error.
- **Scheduler:** check the service loop and leadership/operating status per design.
- **Migration/one-shot job:** rely on **exit codes** rather than forcing a job to stay healthy long-term.

A local web healthcheck does not prove public TLS/ingress works, and a worker heartbeat does not prove every job committed properly.

## 18. One-Time Tasks: Migration and Bootstrap Differ from Servers

A migration looks like:

~~~text
start -> connect database -> acquire lock -> apply schema -> exit 0
                                               \-> exit != 0 on error
~~~

Avoid combining them:

~~~sh
#!/bin/sh
python manage.py migrate
python manage.py runserver 0.0.0.0:8080
~~~

if the system runs multiple web replicas: every replica may attempt migration on startup, causing lock contention, races, overly broad DB privileges, and complicated rollbacks.

A suitable Compose pattern:

~~~yaml
services:
  migrate:
    image: example/app:1.0
    command: ["python", "manage.py", "migrate"]
    restart: "no"

  web:
    image: example/app:1.0
    command: ["gunicorn", "app.wsgi:application", "--bind", "0.0.0.0:8080"]
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

The snippet above is a **lifecycle pattern**, not a complete production stack: database, credentials, backups, and a real image must still be declared. `service_completed_successfully` in supported Compose versions waits for the job to exit 0 **during startup orchestration**; it does not make migrations safe if concurrent pipelines deploy simultaneously or if the job is not idempotent.

**Recommendation:** Run schema jobs once as part of the **deployment workflow**, with least-privilege DB permissions, controlled locking, and backup/rollback plans. Never place migrations inside a Docker `HEALTHCHECK` or request handler.

## 19. How Does a Scheduler Differ from a Queue Worker?

A **scheduler** creates work on a schedule; a **worker** pulls work and executes it.

If you start a scheduler inside web startup:

~~~text
web replica 1 -> 08:00 create report
web replica 2 -> 08:00 create report a second time
web replica 3 -> 08:00 create report a third time
~~~

When scaling web to three replicas, the same schedule can emit three jobs. Docker does not automatically guarantee "run only 1 cron."

### Safer Ways to Organize Scheduling

- Run the scheduler as a **separate service** with one replica in simple environments, while understanding that scaling or overlapping restarts can still duplicate jobs.
- Use leader election, distributed locks, or a **scheduler with reliable coordination** when HA is required.
- Add an idempotency key to scheduled jobs to deduplicate retries or failover runs.
- Consider an external scheduler outside Compose (CI job, orchestrator CronJob, managed scheduler) when fixed schedules and dedicated monitoring are needed.

**A single replica does not guarantee exactly-once execution.** Restarts, network partitions, or manual runs can still trigger duplicate executions; idempotency must be designed at the business level.

## 20. Permissions, Networking, Data, and Resources Also Define Boundaries

| Criterion | Web | Worker | Scheduler | Migration |
| --- | --- | --- | --- | --- |
| Inbound network | Has HTTP port/ingress. | Usually not published. | Usually not published. | No publishing needed. |
| Outbound network | DB/cache/API. | Queue/DB/object storage. | Queue/DB per schedule. | Database schema. |
| Credentials | Least-privilege business permissions. | Appropriate job/queue permissions. | Enqueue/job permissions. | Separately granted DDL permissions. |
| Persistent data | Volumes/DB/object store per design. | Do not store jobs only in writable layer. | Schedules/locks in an appropriate store. | Schema/DDL with backup/rollback. |
| Resource limits | CPU/RAM by RPS/latency. | By batch/CPU/IO. | Light, with scheduled bursts. | By transaction/schema size. |
| Restart | Long-running recovery. | Long-running + job recovery. | Leader/idempotency. | Do not restart endlessly. |

**Do not mount `docker.sock` into web/worker by default** so they can spawn containers; access to the Docker daemon can be equivalent to high privileges on the host. Do not run every role as root or share a single DB admin credential merely because they share an image.

Logs should go to stdout/stderr for Docker collection; data that must survive container recreation belongs in persistent storage, not the container's temporary filesystem. Different roles can have distinct **networks, volumes, and secrets** even when sharing an image.

## 21. Self-Contained Lab: Goals and Structure

This lab uses the **Python standard library** and Docker Compose to simulate four roles:

- **`web`:** a long-running HTTP server with a `/health` endpoint and `SIGTERM` handling for clean shutdown.
- **`worker`:** a background process emitting periodic heartbeats and stopping new work on signal.
- **`bootstrap`:** a one-shot job simulating app preparation, finishing and exiting with `0`.
- **`scheduler`:** an optional role enabled only via a Compose profile to demonstrate why schedules should not scale with web.

**One image, multiple commands**, yet **each service has its own lifecycle**. The lab uses no real database, queue, or secrets; output is console logs only.

**Prerequisites:** Local/lab Docker Engine running Linux containers; Docker Compose plugin supporting `depends_on.condition: service_completed_successfully` and `init: true`; ability to pull `python:3.12-alpine`; host port **18091/tcp** available. Do not run commands against a remote production context.

~~~text
lifecycle001-lab/
├── Dockerfile
├── compose.yaml
├── app.py
├── health.py
└── .dockerignore
~~~

These files are **inputs created by the learner inside the lab directory**; no extra files are created in the module workspace while authoring this lesson.

## 22. File `app.py`: Roles with Distinct Lifecycles

~~~python
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


stopping = threading.Event()


def on_stop(signum, _frame):
    print(f"signal={signum} pid={os.getpid()} draining", flush=True)
    stopping.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        body = b"web-ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if self.path == "/health":
            return
        super().log_message(fmt, *args)


def web():
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.timeout = 0.5
    server.daemon_threads = True
    print(f"web-ready pid={os.getpid()} ppid={os.getppid()}", flush=True)
    try:
        while not stopping.is_set():
            server.handle_request()
    finally:
        server.server_close()
        print("web-stopped", flush=True)


def worker():
    print(f"worker-ready pid={os.getpid()} ppid={os.getppid()}", flush=True)
    while not stopping.is_set():
        print("worker-idle-heartbeat", flush=True)
        stopping.wait(3)
    print("worker-stopped-gracefully", flush=True)


def scheduler():
    print(f"scheduler-start pid={os.getpid()}", flush=True)
    while not stopping.wait(7):
        print("scheduler-tick-demo-only", flush=True)
    print("scheduler-stopped", flush=True)


def bootstrap():
    print(f"bootstrap-start pid={os.getpid()}", flush=True)
    time.sleep(2)
    print("bootstrap-completed-successfully", flush=True)
    # No server loop; finishing is a healthy completion state.


role = sys.argv[1] if len(sys.argv) > 1 else "web"
if role == "web":
    web()
elif role == "worker":
    worker()
elif role == "scheduler":
    scheduler()
elif role == "bootstrap":
    bootstrap()
else:
    print(f"unknown role: {role}", file=sys.stderr)
    sys.exit(2)
~~~

### Reading the Script Behavior

1. `web` runs the HTTP server in the foreground; instead of calling `serve_forever()` paired with `shutdown()` directly inside the signal handler (which can deadlock), the lab uses `handle_request()` with a 0.5-second timeout so the loop periodically checks the stop flag.
2. `worker` uses `Event.wait(3)` instead of a plain `time.sleep(3)`, allowing it to exit promptly when `SIGTERM` arrives.
3. `scheduler` only prints simulated ticks and **does not enqueue real jobs**; do not treat this as an HA or exactly-once design.
4. `bootstrap` completes and returns exit code 0; Compose can use that result to gate long-running roles.
5. All four roles share one file/executable, yet their **lifecycles differ**.

**Lab code limitation:** `server.daemon_threads=True` keeps the demo shutdown clean, but it does not prove every long request drains completely. Production HTTP frameworks require **deadline-bound graceful shutdown/draining**, waiting for in-flight requests and handling started tasks safely.

## 23. File `health.py`: Lightweight Healthcheck for Web

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


try:
    with urlopen("http://127.0.0.1:8080/health", timeout=1.0) as resp:
        ok = resp.status == 200 and resp.read(16) == b"web-ok\n"
except (URLError, TimeoutError, OSError):
    ok = False

sys.exit(0 if ok else 1)
~~~

The probe only calls the **web listener inside the same container** and returns an exit code without creating data or calling dependencies. This is a simple local HTTP/liveness check and **does not prove** that all business APIs are ready or that the published host port is reachable externally.

For `worker` and `bootstrap`, do not reuse an HTTP healthcheck suited only for web. Workers need a progress/heartbeat signal with appropriate freshness; one-shot jobs use exit statuses.

## 24. Dockerfile: One Image with a Clear Default Command

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py health.py ./
USER 10001:10001

EXPOSE 8080/tcp
STOPSIGNAL SIGTERM

CMD ["python", "-u", "app.py", "web"]
~~~

File `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

Key observations:

- `CMD` uses exec form so Docker tracks the Python process directly when no init is enabled.
- `USER` is non-root; port 8080 does not require privileged port binding rights.
- `EXPOSE` is metadata and does not publish the port automatically.
- `STOPSIGNAL` specifies `SIGTERM` for the Linux demo; when the image runs with an init wrapper, init forwards the signal per its mechanism.
- The image contains only the files needed for the roles; **no cron daemon, supervisor, or extra toolchain is installed**.

## 25. File `compose.yaml`: One Image, Four Services

~~~yaml
name: lifecycle001demo

services:
  bootstrap:
    build: .
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "bootstrap"]
    restart: "no"

  web:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "web"]
    ports:
      - "127.0.0.1:18091:8080"
    healthcheck:
      test: ["CMD", "python", "/app/health.py"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    stop_signal: SIGTERM
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully

  worker:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "worker"]
    init: true
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully

  scheduler:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "scheduler"]
    profiles: ["scheduler"]
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully
~~~

### Why Does This Design Match the Goals?

| Service | Managed Main Process | Lifecycle and Exit | Notes |
| --- | --- | --- | --- |
| `bootstrap` | Python running `app.py bootstrap`. | Sleeps two seconds, logs completion, exits 0. | No healthcheck and no restart. |
| `web` | Python web (PID 1 without init). | Long-running, waits for `SIGTERM` to stop. | Publishes local port, has healthcheck. |
| `worker` | Tiny init PID 1, Python worker as child. | Long-running, stop signal forwarded to drain. | No published port, no HTTP healthcheck. |
| `scheduler` | Python scheduler when profile is enabled. | Long-running, demo ticks only. | Disabled by default; avoids scaling with web. |

`depends_on.service_completed_successfully` coordinates **startup** so the bootstrap job finishes before web/worker; it does not guarantee dependencies stay healthy afterward.

**No single default restart policy fits all:** The lab uses `restart: "no"` to observe stops and exits clearly and avoid workloads reviving when the daemon restarts. Production must select policies per role, SLO, and orchestrator.

## 26. Lab Step 1 — Preflight Before Creating Resources

Inside the `lifecycle001-lab` directory you created:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose version
docker ps -a --filter label=com.docker.compose.project=lifecycle001demo
docker image ls lifecycle001-lab
~~~

**Safety conditions:**

- Use only a local/lab daemon where you are permitted to create/stop containers.
- If project name `lifecycle001demo` is already used by someone else, change `name:` and use the new name consistently across all commands.
- Host port **18091 TCP** must be free; if occupied, change the host port in `ports`.
- If the context points to remote production, do not run the lab before switching to a safe Engine.

Line continuations with `\` in the following snippets are for Bash/Zsh; on Windows PowerShell, write each Docker command on a single line.

## 27. Lab Step 2 — Build the Image and Verify Configuration

~~~bash
docker compose config
docker compose build
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  lifecycle001-lab:1.0
~~~

With an image built from the Dockerfile above, `Entrypoint` is typically `null` and `Cmd` is:

~~~json
["python","-u","app.py","web"]
~~~

**Key insight:** An image can be built with a default `CMD` for `web`, yet when Compose creates `worker`, the service's `command` **overrides `CMD`**. There is no need to rebuild the image for each role.

`docker compose config` validates and normalizes the configuration; it does not prove that the processes run properly, the Dockerfile builds, or stop signals are handled safely.

## 28. Lab Step 3 — Run and Distinguish Completed Jobs from Long-Running Services

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --timestamps --tail=40 bootstrap web worker
~~~

Expected results:

- `bootstrap` in state `Exited (0)`—**this is a healthy outcome** for a one-shot job.
- `web` in state `Up`; once the healthcheck succeeds it should transition to `healthy`.
- `worker` remains `Up` and logs `worker-idle-heartbeat` every few seconds.
- `scheduler` **does not run** because its profile is not enabled.

Logs may contain:

~~~text
bootstrap-start pid=1
bootstrap-completed-successfully
web-ready pid=1 ppid=0
worker-ready pid=... ppid=...
worker-idle-heartbeat
~~~

**PID/PPID values here are illustrative**, depending on init, namespaces, and runtime; do not expect exact numeric matches.

If `docker compose up` errors on a dependency/job and services do not start, inspect the `bootstrap` exit code and logs first. `service_completed_successfully` is not the same as `service_healthy`, and you should not use a healthcheck to "keep a job alive."

## 29. Lab Step 4 — Verify the Live Web Service and Process PIDs

On Linux/macOS hosts:

~~~bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/health
~~~

On Windows PowerShell:

~~~powershell
curl.exe -i http://127.0.0.1:18091/
~~~

Expected response:

~~~text
HTTP/1.0 200 OK
web-ok
~~~

HTTP status line details can vary slightly with Python/runtime, while the `web-ok` body and HTTP success status are what matter.

### Inspecting the Main Process

~~~bash
docker compose ps -q web
docker compose ps -q worker
docker compose exec web cat /proc/1/comm
docker compose exec worker cat /proc/1/comm
~~~

Interpretation:

- `web` has no `init: true`, so PID 1 is typically the Python web process.
- `worker` has `init: true`, so PID 1 can be tiny init; the Python worker has a different PID.

Cross-check with Docker inspect:

~~~bash
docker compose ps -q worker
docker container inspect --format '{{json .HostConfig.Init}}' CONTAINER_ID
docker top CONTAINER_ID
~~~

Replace `CONTAINER_ID` with the worker ID from `docker compose ps -q worker` rather than using the literal placeholder. `docker top` lists processes observed by the daemon without requiring `ps` inside the image.

**Do not conclude "the app is wrong" simply because the worker is not PID 1.** The init wrapper is intentionally configured to forward signals and reap children; measure **actual stop behavior**.

## 30. Lab Step 5 — Stop Both Services and Observe Graceful Shutdown

~~~bash
docker compose stop --timeout 12 web worker
docker compose ps -a
docker compose logs --timestamps --tail=50 web worker
~~~

Logs should show lines similar to:

~~~text
signal=15 pid=... draining
web-stopped
worker-stopped-gracefully
~~~

Signal 15 on Linux is `SIGTERM`. For the worker with tiny init, the signal is forwarded to the child process per runtime behavior. Because the lab has no real job running, it can finish quickly within the grace period.

### Checking Exit Status

~~~bash
docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  CONTAINER_ID
~~~

Docker Compose/daemon can keep containers in the `exited` state for inspection after stopping. The exit code can be 0 if the process handles `SIGTERM` and exits cleanly per its code; observe the **actual result** rather than assuming every framework exits 0.

**Important:** This lab demonstrates signal handling, not draining long-running requests or jobs. Production needs measurements of worst-case processing duration, load balancer/orchestrator timeouts, and job ACK behavior.

## 31. Lab Step 6 — Enable Scheduler Only When Needed, Never Scale with Web

The demo scheduler lives behind a profile:

~~~bash
docker compose --profile scheduler config --services
docker compose --profile scheduler up -d scheduler
docker compose --profile scheduler logs --tail=20 scheduler
~~~

After a few intervals, logs should show:

~~~text
scheduler-start pid=1
scheduler-tick-demo-only
~~~

**Do not run `docker compose up --scale scheduler=3` to "increase throughput" for a real scheduler** without leader election, locking, and idempotency. Multiple instances can emit duplicate jobs for the same schedule.

Why enable the scheduler selectively?

- Sometimes schedules are managed by an external platform (CronJob/managed scheduler).
- CI environments may only need the API/worker without hourly job emission.
- An HTTP-serving tier can scale while the scheduler follows separate leader rules.

## 32. Lab Step 7 — Run a One-Shot Job Without Creating a Long-Running Service

You can run the `bootstrap` role as a **one-off container** using the same image version:

~~~bash
docker compose run --rm --no-deps \
  bootstrap python -u app.py bootstrap
~~~

Expected output:

~~~text
bootstrap-start pid=1
bootstrap-completed-successfully
~~~

`docker compose run` creates a temporary container for the task without turning `web` or `worker` into one-shot jobs. `--no-deps` fits here because the demo bootstrap has no dependencies.

### Why Rerunning Real Migrations Is Not as Simple as This Lab

The lab bootstrap only logs and sleeps for two seconds. Production migrations modify schema or data; rerunning them requires:

- Schema/version locks and idempotency.
- A backup/rollback strategy.
- Coordination so multiple migrations do not contend.
- Separately granted DDL DB permissions.
- Exit codes and logs sufficient for CI to determine success or failure.

Do not casually rerun `docker compose run migrate` repeatedly on production just to test lifecycle behavior.

## 33. Lab Step 8 — Clean Up Only This Project

Before deleting, verify:

~~~bash
docker compose --profile scheduler ps -a
docker ps -a --filter label=com.docker.compose.project=lifecycle001demo
~~~

Once confirmed the project is yours:

~~~bash
docker compose --profile scheduler down
~~~

This stops and removes the project's containers and networks per configuration, **without automatically deleting named volumes** unless `-v` is passed. This lab uses no data volumes.

Do not run `docker system prune -a --volumes` or `docker rm -f` on unverified IDs. Image `lifecycle001-lab:1.0` can be kept for re-runs; if you truly want to remove it, check first that no other container uses it, then remove that specific tag.

## 34. Scale the Right Roles and Avoid Host Port Conflicts

Compose can run multiple service replicas on a local Docker Engine within certain limits:

~~~bash
# Example only for an idempotent demo worker with no real jobs.
docker compose up -d --scale worker=3
docker compose ps -a
~~~

Running three workers starts three independent consumer loops. **This makes sense for a real queue worker only when the broker/queue supports concurrent processing and the application is idempotent.**

By contrast, the lab `web` service defines:

~~~yaml
ports:
  - "127.0.0.1:18091:8080"
~~~

Scaling `web=3` on the same host with **the same fixed host port** will conflict: three containers cannot independently bind the exact same host IP/port/protocol. For multi-replica web services, use a reverse proxy/load balancer, dynamic host ports, or an orchestrator/backend with appropriate service discovery and ingress.

After testing worker scaling, scale back to one:

~~~bash
docker compose up -d --scale worker=1
~~~

**Do not set a fixed `container_name`** if you plan to scale a service with Compose: a unique container name prevents scaling.

## 35. Failure Model: What Happens When One Role Fails?

| Incident | If Bundled in One Container | If Separated by Service |
| --- | --- | --- |
| Worker crashes while web is healthy | Supervisor must detect and decide whether the whole container fails. | Worker can restart independently while web keeps serving requests. |
| Web needs a new version rollout | Can interrupt co-located workers or jobs. | Roll out web independently of workers per plan. |
| Migration fails | Shell script might ignore exit code and start web anyway. | Job fails explicitly; rollout gated on exit 0 when properly orchestrated. |
| Scheduler emits duplicate jobs | Hard to scale web without multiplying the scheduler. | Separate scheduler leadership/lock/rules. |
| Worker needs double CPU | Must raise limits for the entire combined container. | Apply limits and scale worker independently. |
| Auxiliary process dies while PID 1 lives | Container can falsely report `Up`. | Main role death exits its container; per-role healthchecks. |

Separating containers improves **lifecycle and responsibility isolation**, though it **does not provide HA by itself**. A single database instance remains a single point of failure; non-idempotent workers can still duplicate jobs; a single-replica scheduler still has downtime.

## 36. Case Study: API and Consumer in One Container Causing Job Loss

A system uses this startup script:

~~~sh
#!/bin/sh
python api.py &
python consumer.py &
wait
~~~

During an API rolling restart, the container is stopped, interrupting a long job inside the consumer at the same time. The broker redelivers the job, but without idempotency, emails or payments are sent twice.

**Analysis:**

1. Web and consumer have **different restart reasons**, yet share one lifecycle.
2. The wrapper does not clarify whether the container should live or die if one child crashes.
3. `wait` does not guarantee proper consumer ACK or cleanup.
4. Container restart policies cannot replace job delivery semantics.

**Redesign:**

- Share the image, but split `web` and `worker` in Compose.
- Web uses HTTP readiness and draining.
- Worker handles `SIGTERM`: stops polling, commits the job, or requeues it.
- Broker enforces visibility timeout/ACK rules, and jobs carry idempotency keys.
- Set stop grace based on real job duration and plan for jobs exceeding the deadline.

**Proof of success:** Restarting web does not force the worker to stop; scaling workers does not open extra HTTP listeners; job retries do not produce duplicate side effects.

## 37. Case Study: Cron Embedded in Web Creating Three Identical Reports

A backend calls `cron.start()` in web startup code. As traffic grows, Compose scales web to three containers.

At 08:00:

~~~text
web-1 -> enqueue monthly-report
web-2 -> enqueue monthly-report
web-3 -> enqueue monthly-report
~~~

**This cannot be fixed with a healthcheck** because all three web replicas are healthy and executing their code as written. The problem is **scheduler ownership scope**.

**Solution:**

- Move the scheduler into a dedicated service or job.
- Design time-based leader election/locks and job keys when HA is needed.
- On the queue, add a unique/idempotency key such as `report:YYYY-MM`.
- Measure schedules fired vs. jobs executed; detect duplicates via metrics.

Do not use random `sleep`/delays to stagger replicas as a "deduplication" mechanism.

## 38. Case Study: Shell Wrapper Swallowing SIGTERM

A Dockerfile contains:

~~~dockerfile
CMD node server.js
~~~

When stopped via `docker stop`, Node.js does not receive `SIGTERM` reliably because the shell can act as the main process. After the grace period, Docker forcefully kills the container, cutting off active requests.

**Improvement:**

~~~dockerfile
CMD ["node", "server.js"]
~~~

If a wrapper is required:

~~~sh
#!/bin/sh
set -eu
exec node /app/server.js
~~~

The Node application also needs a `SIGTERM` listener and logic to close the HTTP server and connection pools properly. **Exec form improves signal delivery, but it does not write graceful shutdown logic for you.**

Verify with `docker top`, stop logs, exit status, and an actual slow request—do not just inspect the Dockerfile.

## 39. Case Study: Migration in Startup of Every Web Replica

An organization configures:

~~~text
entrypoint.sh:
  run database migrations
  start web server
~~~

When deployment scales to 6 web replicas, all 6 can attempt migration simultaneously. Some hit locks or contention, some containers restart, and startup time becomes unpredictable.

**Required changes:**

- Move migration into a separate pipeline job.
- Choose locking and schema version tracking to prevent concurrent execution.
- Wait for exit 0 before proceeding to web rollout with proper orchestration.
- Separate migration DB credentials from ordinary web credentials.
- Plan rollback/forward-compatible schemas when multiple versions coexist.

`service_completed_successfully` can coordinate startup within Compose, but it **does not prevent** races between two pipelines or two Compose projects; the migration tool still needs database/deployment concurrency controls.

## 40. Troubleshooting by Symptom

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| Container `Exited (0)` right after start; web not running | Script launches server with `&` and exits, or uses daemon mode. | Check `Config.Cmd/Entrypoint`, logs; run foreground/`exec`. |
| Container `Up` but API process is dead | PID 1 is `tail` or a supervisor not monitoring properly. | `docker top`, healthcheck, redesign main process. |
| `docker stop` waits the full grace period then gets killed | Shell does not forward `SIGTERM` or app ignores the signal. | Use exec form/`exec`, signal handler, inspect stop logs. |
| Exit 137 | Possible `SIGKILL` or OOM. | `docker inspect .State.OOMKilled`, events, memory, logs. |
| Exit 143 | Possible termination via `SIGTERM`. | Verify stop action/signal and application logs. |
| Many zombie processes | Parent does not `wait()` on children; inadequate PID 1 reaping. | Inspect process tree, fix child handling, consider `--init`. |
| Worker does not stop cleanly | Poll loop/blocking I/O has no timeout or ignores `SIGTERM`. | Add deadline, stop flag, ACK/requeue, and enough grace time. |
| Migration reruns on every web start | Migration placed in web entrypoint. | Split into one-shot job and enforce idempotency. |
| Scheduler emits duplicate jobs when scaling web | Scheduler embedded in each web replica. | Separate scheduler, add leader election/lock and idempotency. |
| Web and worker share image but launch wrong role | Wrong Compose `command` override or conflicting `ENTRYPOINT`. | Inspect image/container `CMD`/`ENTRYPOINT`, run role CLI directly. |
| Web healthcheck applied to worker stays unhealthy | Worker has no HTTP listener. | Probe per role; do not copy inappropriate healthchecks. |
| Compose startup blocked by bootstrap | Job exited nonzero or dependency incomplete. | `docker compose logs bootstrap`, `ps -a`, exit code. |
| `restart: always` makes migration rerun repeatedly | Restart policy contradicts one-shot job nature. | Use `restart: "no"`, manage retries deliberately during deploy. |
| Worker duplicates processing after crash | At-least-once queue without proper ACK/idempotency. | Use transactions/idempotency keys and retry-safe handlers. |
| Scaling web fails port bind | Multiple replicas attempt to bind the same fixed host port. | Use reverse proxy/ingress or dynamic host ports. |
| Worker accumulates unreaped child processes | Parent fails to manage children. | Reaping, init/supervisor, inspect process tree. |
| No logs visible | App writes to an internal file or buffers stdout. | Log to stdout/stderr, enable unbuffered mode, check log driver. |
| Container healthy but users cannot connect | Local healthcheck does not verify host publish or ingress. | Test from the actual client path, DNS/TLS/ports/network. |
| Changed `stop_grace_period` still shows old value | Container was not recreated. | `docker compose config`, `up -d`, inspect the new container. |
| Broad DDL role privilege affects web | Shared credentials solely because image is shared. | Provision per-service secrets and identities. |

### Ordered Debugging Procedure

1. Run `docker context show` to avoid acting on the wrong daemon.
2. Run `docker compose ps -a`: which services are running/exited, and with what exit codes?
3. Check `docker compose logs SERVICE`: did the program actually start the right role?
4. Inspect `Config.Entrypoint`/`Config.Cmd` and `docker top`: what is the main process?
5. Verify `SIGTERM`, stop grace, init/supervisor, and shutdown behavior.
6. Check health/status **per role**; do not apply HTTP healthchecks to jobs/schedulers.
7. Check restart policies, `depends_on` conditions, resource limits, and independent operational axes.
8. After fixing, recreate the affected service and re-verify with real requests or jobs.

## 41. Anti-Patterns to Avoid

- **Using `tail -f /dev/null` to mask a dead main process.**
- **Bundling API, database, and worker into one container** just because they use the same language.
- **Running migrations inside `HEALTHCHECK`** or on every web replica startup.
- **Letting cron/scheduler run on every web replica** when a schedule should emit only one job.
- **Setting `restart: always` on tasks that finish and exit 0** without considering repeated side effects.
- **Treating `--init` as a full process supervisor/auto-restarter for all child processes.**
- **Enabling `--privileged` or mounting `docker.sock` to rescue failing processes** instead of fixing lifecycle design.
- **Scaling a role bound to a fixed host port** without load balancing.
- **Storing persistent data in the container writable layer** and expecting it to survive recreation.
- **Equating `running`/`healthy` with end-to-end dependency and business correctness.**

### When Should You Avoid Over-Splitting?

Splitting processes into separate services adds networking, deployment, versioning, and observability overhead. An HTTP server's master/worker model or tightly coupled lifecycle helper can remain in one container if:

1. They share the **same responsibility and release cycle**.
2. The main process manages children and signals cleanly.
3. They do not need independent scaling, permissions, or resources.
4. When a child fails, the failure/restart behavior is clear and tested.

The goal is **simple, predictable operational boundaries**, not maximizing container count.

## 42. Self-Check Exercises

**Q1.** Can a Docker container run more than one process?

*Hint:* Yes. A service like Nginx or Gunicorn can have a master and workers. The principle is one primary operational responsibility.

**Q2.** What happens if a script runs `python server.py &` and then exits?

*Hint:* The main process can exit, causing the container to become `exited`; do not daemonize the main service in Docker.

**Q3.** Why does exec-form `CMD` generally deliver `SIGTERM` better than shell-form?

*Hint:* It avoids an intermediate `/bin/sh -c` layer that may not forward signals to children.

**Q4.** Does `--init`/`init: true` automatically restart a crashed worker?

*Hint:* No. Tiny init mainly forwards signals and reaps children; restarting belongs to a policy/controller or dedicated supervisor.

**Q5.** If PID 1 runs `tail -f /dev/null` while the web process has died, what might `docker ps` report?

*Hint:* The container stays `Up`, giving a false signal about application health.

**Q6.** What distinguishes a successful web server from a successful migration job?

*Hint:* Web servers must run long-term; migrations must **exit with 0** upon completion.

**Q7.** In Compose, which condition makes `web` start only after `migrate` exits 0?

*Hint:* `service_completed_successfully`, where supported by Compose.

**Q8.** Should you set `restart: always` on a one-shot migration job?

*Hint:* Usually no; it can re-execute unwanted side effects.

**Q9.** Why should web and worker use two separate services even when sharing an image?

*Hint:* Lifecycles, scaling, restarts, resources, permissions, and failure domains differ.

**Q10.** If web scales to three replicas and each embeds a scheduler, what is the risk?

*Hint:* Duplicate scheduled jobs; separate the scheduler and add locking/idempotency.

**Q11.** A worker receives `SIGTERM` mid-job. Is exiting 0 immediately safe?

*Hint:* No. It must finish, roll back, or requeue and ACK at the right moment; jobs should be retry-safe.

**Q12.** Do `docker stop --time 20` and `stop_signal: SIGTERM` control the same thing?

*Hint:* No. One sets the wait duration, the other sets the signal type.

**Q13.** A worker uses `init: true` and is not PID 1. Is that an error?

*Hint:* No. Init is deliberately placed as PID 1, with the worker managed as its child.

**Q14.** Does a `healthy` container status prove host networking and ingress work?

*Hint:* No. A local healthcheck does not replace end-to-end monitoring.

**Q15.** Why can't scaling `web` to three replicas with fixed host port `18091:8080` work straightforwardly?

*Hint:* Replicas contend for the same host IP/port/protocol; proper ingress or dynamic port mapping is needed.

**Q16.** Does every auxiliary component need its own container?

*Hint:* No. If it shares responsibility and lifecycle and is well-managed by the main process, multi-process in one container can be sound.

## 43. Application Containerization Checklist

- [ ] Clearly defined the **primary role** of each container and its normal exit state.
- [ ] The main process is the real workload, not a placeholder shell, `tail`, or early-exiting launcher.
- [ ] `CMD`/`ENTRYPOINT` uses exec form or a wrapper with proper `exec`/signal forwarding.
- [ ] The main service is not backgrounded while letting a launcher exit.
- [ ] The application handles `SIGTERM`, and stop grace is grounded in request/job deadlines.
- [ ] When spawning child processes, the parent reaps properly; minimal init is considered when needed.
- [ ] Understood that `--init` is not a full supervisor or auto-restarter for every child.
- [ ] Web, worker, scheduler, and migration are separated when lifecycles, scaling, or permissions differ.
- [ ] One-shot jobs report **exit 0 / nonzero** reliably and do not restart endlessly.
- [ ] Schedulers prevent duplicates across HA, scaling, and restarts.
- [ ] Workers implement retry, backoff, ACK, and idempotency to survive crashes and redelivery.
- [ ] Each role has tailored CPU, RAM, secrets, network, storage, and healthcheck without excessive privileges.
- [ ] Data needing persistence across recreations uses appropriate volumes, databases, or object storage.
- [ ] Logs stream to stdout/stderr rather than hiding auxiliary failures behind a placeholder process.
- [ ] Understood the differences among `running`, `healthy`, `ready`, and business success.
- [ ] Tested `docker stop`, crashes, startup races, container recreation, and independent role rollouts.
- [ ] When scaling web, host ports, service discovery, and ingress support multiple replicas.
- [ ] Images and commands are verified via `inspect`, process trees, and runtime log tests.
- [ ] Docker context is verified before any create, stop, or remove commands.
- [ ] Avoided `--privileged`, `docker.sock`, or admin secrets to work around lifecycle issues.

## 44. Summary

**Containerizing an application is not just "putting code into a Dockerfile"—it is designing an observable, controllable operational lifecycle.** Docker tracks the main process defined by `ENTRYPOINT`/`CMD`, uses its exit status to judge container termination, and sends stop signals to that main process when stopping.

Choosing the right foreground process, using exec form or a signal-forwarding wrapper, handling `SIGTERM`/graceful shutdown, and reaping child processes make containers predictable. **A container may run multiple processes**, yet each container should have a single **primary operational responsibility**.

Web/API, worker, scheduler, and migration workloads typically require **different scaling, permissions, resources, restart policies, and stop semantics**. They can share one image and codebase while being modeled as distinct services or jobs when their lifecycles differ. Docker Compose helps configure these roles, while data correctness, ACK/idempotency, HA, and resilience to dependency outages must still be engineered at the application and infrastructure layers.

A reliable workflow to remember: **define role → choose main process → design startup/stop/exit → separate independent lifecycles → assign matching policies → test signals/crashes/recreates → verify from real clients and jobs**. This forms the foundation for running Docker Engine, BuildKit, and Compose safely, clearly, and at scale.

## Official References

- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): areas of concern, one service per container, wrappers, and `--init`.
- [Docker Docs — Dockerfile ENTRYPOINT and CMD](https://docs.docker.com/reference/dockerfile/): exec/shell forms, signal handling, CMD/ENTRYPOINT overrides, `STOPSIGNAL`.
- [Docker Docs — JSONArgsRecommended build check](https://docs.docker.com/reference/build-checks/json-args-recommended/): why exec form reduces signal forwarding issues.
- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals, grace periods, and forced termination.
- [Docker Docs — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): sending `SIGKILL` or custom signals.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies and container lifecycle semantics.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `command`, `entrypoint`, `init`, `restart`, `stop_grace_period`, `profiles`.
- [Docker Docs — Control startup order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.service_completed_successfully` and `service_healthy`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS/networking and host port scope.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): exit codes, state, and process configuration.
- [Docker Docs — docker container top](https://docs.docker.com/reference/cli/docker/container/top/): viewing running processes inside a container.
- [Docker Docs — Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): enabling optional services via profiles.
