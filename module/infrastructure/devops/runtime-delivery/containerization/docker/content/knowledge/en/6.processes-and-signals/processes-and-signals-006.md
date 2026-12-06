# Stop Timeouts and Work to Complete Before Exiting

When stopping or replacing a Docker container, the system must give the application a chance to **finish in-progress work, persist critical data, and release resources**. Docker supports controlled termination (*graceful shutdown*): send a stop signal to the main process, wait for a bounded period, and force termination only if the container has still not exited.

This lesson belongs to the **Processes and Signals** chapter of the Docker module. Understanding the stop mechanism helps deploy and update applications with Docker Engine and Docker Compose, protect data on volumes, handle queued jobs, limit service disruption, and troubleshoot operational errors.

> **Scope:** Hands-on examples target **Linux containers** on Docker Engine or Docker Desktop. Windows containers have different signal handling and default timeout values. Use only test containers; never stop user-facing services for exercises.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **controlled** shutdown from forced termination, explaining the roles of `SIGTERM` and `SIGKILL`.
2. Identify the effects of `docker stop`, `--stop-timeout`, `--stop-signal`, `STOPSIGNAL`, and their two corresponding Compose settings.
3. Understand why **PID 1**, `ENTRYPOINT` form, and signal forwarding determine shutdown capability.
4. Design a shutdown checklist for web servers, workers, or data-writing tasks within a **finite time budget**.
5. Inspect container status, exit codes, and logs to distinguish an application exiting voluntarily from a container killed due to timeout expiration.

## 2. What Happens When Calling docker stop?

Under normal circumstances, Docker does not immediately destroy a running container. The `docker stop` command triggers an ordered shutdown sequence:

```mermaid
sequenceDiagram
    participant O as Operator / Compose
    participant E as Docker Engine
    participant P as Container PID 1
    O->>E: docker stop CONTAINER
    E->>P: Send configured stop signal
    Note over E,P: Default on Linux is SIGTERM
    alt Process exits before deadline
        P->>P: Drain, finish work, clean up
        P-->>E: Exit (exit code)
        E-->>O: Stop command completes
    else Timeout expires
        E->>P: Force stop with SIGKILL
        Note over P: No further cleanup handlers run
        E-->>O: Container stopped
    end
```

This flow describes a standard Linux container stop. Docker sends the **configured stop signal to the main process (PID 1 in the container's PID namespace)**. If the main process remains alive after the wait period, Docker forcibly terminates the processes belonging to the container. The exact steps Docker performs with cgroups, shims, and the kernel are implementation details; applications should rely only on the contract of **signals**, **deadlines**, and **process exit**.

| Term | Practical meaning |
| --- | --- |
| **Stop signal** | Signal notifying the application to begin terminating; default is usually `SIGTERM` for Linux containers |
| **Grace period / stop timeout** | Window Docker waits after sending the stop signal before forcing termination |
| `SIGTERM` | Linux signal an application can catch and handle for controlled exit |
| `SIGKILL` | Signal forcing process termination; application **cannot catch, ignore, or delay** it to run cleanup |
| **Exit code** | Termination value of the main process; useful for root-cause analysis, but must be read alongside logs and context |

On Linux, `docker stop`'s default wait time is usually **10 seconds** unless overridden; Docker documents a **30-second** default for Windows containers. Once the timeout expires, the application has no more time to flush in-memory data, close transactions, or acknowledge queue messages.

### 2.1. Do Not Confuse Similar-Looking Commands

| Command | Action | Has graceful wait window? |
| --- | --- | --- |
| `docker stop CONTAINER` | Requests container stop according to stop signal and stop timeout | **Yes** |
| `docker restart CONTAINER` | Stops and then restarts the same container | **Yes**, during the stop step |
| `docker kill CONTAINER` | Sends `SIGKILL` to the container by default | **No** `docker stop` wait phase |
| `docker kill --signal=SIGTERM CONTAINER` | Sends a single `SIGTERM` signal | **Only sends the signal**; does not implement `docker stop`'s deadline/kill sequence |
| `docker rm -f CONTAINER` | Force-stops if running and deletes the container | Avoid when controlled shutdown is required |
| `docker pause CONTAINER` | Freezes process execution | **Not a stop** and does not terminate processes |

An application that exits too slowly can still be killed even when an operator uses the right command like `docker stop`: the stop signal only opens a **window** for cleanup, not a guarantee that cleanup will finish.

## 3. Setting Stop Time Limits

### 3.1. Setting a Timeout for a Single Stop

```bash
docker stop --timeout 30 my-container
```

This command tells Docker to wait up to roughly **30 seconds** for the process to exit after the stop signal. The current flags are `--timeout` or `-t`; the older `--time` flag was deprecated starting in Docker 28.0, though retained for backward compatibility with older scripts. Common shorthand:

```bash
docker stop -t 30 my-container
```

`-t 30` **does not force the application to wait a full 30 seconds**. If the application finishes after 2 seconds, the container can stop after about 2 seconds. The timeout is a **maximum upper bound on graceful processing time**, not a fixed sleep delay.

On Linux, `docker stop -t -1` waits indefinitely. This is appropriate only when an operator intentionally supervises it with independent monitoring; in production, a stuck process can hang stops or deployments indefinitely. `-t 0` creates a near-zero wait window, easily causing forced termination.

### 3.2. Setting Stop Timeout at Container Creation

Docker CLI supports setting a container-specific default wait timeout:

```bash
docker run -d --name report-worker --stop-timeout 30 \
  busybox:1.36 sh -c 'while :; do sleep 60; done'
```

When stopped without specifying another duration, Docker can use `--stop-timeout 30`. Running `docker stop -t 5 report-worker` sets a **limit for that specific stop call**, different from the creation-time setting.

Inspect the stored settings:

```bash
docker inspect --format '{{.HostConfig.StopTimeout}}' report-worker
docker inspect --format '{{.Config.StopSignal}}' report-worker
```

Some fields may print `<nil>` or empty values when defaults are in use, depending on version and configuration. Configuring a long timeout **helps nothing** if the application ignores stop signals or lacks cleanup logic.

The `report-worker` test example only illustrates the timeout flag. If you created it, clean it up with:

```bash
docker stop -t 30 report-worker
docker rm report-worker
```

### 3.3. Configuring the Stop Signal

Linux containers typically default to `SIGTERM`, though some applications use custom signal conventions. Docker lets you declare this in a Dockerfile:

```dockerfile
FROM alpine:3.21
STOPSIGNAL SIGTERM
CMD ["sh", "-c", "exec sleep 3600"]
```

Or override at container creation time:

```bash
docker run --stop-signal SIGINT --stop-timeout 20 IMAGE
```

In that case Docker sends `SIGINT` instead of `SIGTERM`. **Change the stop signal only when the application is explicitly designed to handle that signal.** `STOPSIGNAL` is image metadata, whereas `--stop-signal` is a runtime container option.

One technical note: `SIGTERM` or `SIGINT` can be ignored by PID 1 depending on process behavior; `SIGKILL` has no handler. The Dockerfile example uses `exec sleep` merely to show direct signal delivery to the process; `sleep` has no application cleanup logic.

### 3.4. Configuring with Docker Compose

In `compose.yaml`, set these per service:

```yaml
services:
  api:
    image: example/api:1.0.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
    ports:
      - "8080:8080"
```

This is an **illustrative snippet**: replace `example/api:1.0.0` with a real application image. `stop_signal` specifies the stop signal, and `stop_grace_period` sets the wait window before forced termination. Compose defaults to roughly **10 seconds** when `stop_grace_period` is omitted, per Compose rules.

`docker compose stop`, `docker compose down`, and container replacement during `docker compose up` can trigger service shutdown; check the configuration and timeout options of the Compose commands you run. For example, `docker compose stop -t 30` requests a timeout **for that stop action**.

To avoid dropped requests, increasing `stop_grace_period` alone **is not enough**: the application must stop accepting new requests, service discovery / load balancers must stop routing traffic to the exiting instance, and enough other instances must remain to serve users.

## 4. Why Do PID 1 and ENTRYPOINT Determine Signal Delivery?

Docker primarily notifies the container's **main process** (PID 1 in the PID namespace) to stop. If PID 1 does not forward the signal to the application process, controlled shutdown can fail even when the application code has a valid handler.

### 4.1. Dockerfile Shell Form and Exec Form

**Shell form**:

```dockerfile
CMD python app.py
```

In a Linux container, shell form normally runs via `/bin/sh -c`. The shell may become PID 1 with Python as a child. If the shell does not forward signals as expected, Python never receives SIGTERM directly and Docker sends SIGKILL when the timeout expires.

**Exec form**:

```dockerfile
CMD ["python", "-u", "app.py"]
```

This JSON array is executed directly by Docker; without another wrapper, Python becomes PID 1 and can receive stop signals. Use exec form for `ENTRYPOINT` as well:

```dockerfile
ENTRYPOINT ["python", "-u", "app.py"]
```

If an `entrypoint.sh` script is needed to prepare the environment, end the script with:

```sh
#!/bin/sh
set -eu
# Prepare configuration, check startup preconditions...
exec "$@"
```

`exec "$@"` **replaces the shell** with the application process, allowing signals to be delivered straight to the application. If the script must also perform its own cleanup, explicitly design handlers, signal forwarding, and waiting on child processes; a script that merely runs `python app.py` without `exec` easily leaves signals trapped at the wrong process.

### 4.2. PID 1 Has Special Behavior

On Linux, PID 1 in a PID namespace has special signal-handling rules: certain signals whose default action is termination may be ignored if no handler is installed. Therefore, **never assume** an application without a registered handler will exit normally on SIGTERM when running as PID 1.

When an application spawns multiple child processes, PID 1 must also manage and reap terminated children to avoid zombies. Docker offers `--init` to insert a tiny init process as PID 1, aiding signal forwarding and child reaping:

```bash
docker run --init IMAGE
```

`--init` helps multi-process applications, yet **does not replace the application's shutdown handler**: if the application needs to finish transactions or checkpoints, it still must do so itself upon receiving the signal.

## 5. What Should an Application Do Before Exiting?

Upon receiving a stop signal, the application should **transition from accepting new work to finishing existing work**, with clear deadlines for every operation.

```mermaid
flowchart TD
    A["Receive stop signal"] --> B["Mark shutting down"]
    B --> C["Stop accepting new requests/jobs"]
    C --> D["Allow in-flight requests/jobs to finish"]
    D --> E["Commit/rollback, checkpoint, ack in order"]
    E --> F["Flush critical data, close connections and resources"]
    F --> G["Process exits, returns exit code"]
    D --> H{"Approaching deadline?"}
    H -->|Yes| I["Cancel work safely, save state for retry"]
    I --> E
    H -->|No| D
```

| Workload type | Appropriate shutdown action | If skipped |
| --- | --- | --- |
| HTTP/API server | Stop accepting new connections; allow active requests to finish within limits; close listener | Requests cut mid-flight, clients see timeouts or 5xx errors |
| Queue worker | Stop pulling new jobs; finish current job or return it to a retryable state | Jobs lost, processed twice, or queue stalls |
| Database transactions | Commit succeeded transactions or roll back incomplete ones; close connection pool | Lingering locks, partial writes, application-level data inconsistency |
| File/volume writes | Flush buffers, perform atomic writes, and sync to disk when high durability is required | Corrupted files, buffered data lost |
| External connections | Cancel/close streams, sockets, sessions, and releasable leases | External resources remain held or time out slowly |
| Logs, tracing, metrics | Flush critical telemetry export queues within limits | Trailing events lost, harder to debug bad deployments |
| Distributed locks / leader | Hand over leadership or release leases per protocol | Split-brain ownership, synchronization errors |

**Data principle:** If an application processes queue messages, acknowledge completion (**ack**) **only after** business side effects are durably persisted. If a job is still unfinished when the deadline arrives, let the message be redelivered or requeued depending on queue semantics. Design handlers to be **idempotent** (safe to repeat) and use deduplication keys to prevent duplicate business effects.

**Resource-cleanup principle:** Closing the container, unmounting volumes, and tearing down the network namespace are the Engine/kernel's responsibilities. Applications should focus on closing files, sockets, and transactions **managed by the application itself**, rather than trying to unmount Docker mounts inside a handler.

### 5.1. Setting Clear Time Budgets

Suppose your organization allows **30 seconds** to stop a container. Do not let each cleanup step wait up to 30 seconds; the sum of all steps would exceed the timeout. An example allocation:

| Phase | Sample budget |
| --- | ---: |
| Stop accepting new work and report shutting down | 2 seconds |
| Allow active requests/jobs to finish | 18 seconds |
| Rollback/checkpoint, flush, close connections | 6 seconds |
| Buffer for runtime and I/O jitter | 4 seconds |
| **Total** | **30 seconds** |

This is only a **sample breakdown**, not a universal standard. Measure real processing times, tail latency, dependency timeouts, and operational constraints to pick `stop_grace_period`. If tasks can run for hours, you cannot solve shutdown simply by raising the Docker stop timeout: you need checkpoints, resumption, and job handoff across container replacements.

In code, record an **overall deadline** when receiving the stop signal, then pass remaining time budgets to each dependency's timeout. Having the application time out a few seconds before Docker's limit ensures time to flush logs and return a clean exit code.

## 6. Hands-On Observation of Graceful Shutdown

The examples below can run in a **Bash** terminal on Linux/macOS or inside a Linux shell. They use BusyBox and only write logs, touching no real data.

### 6.1. Case Where Cleanup Finishes Before the Deadline

Start a shell as PID 1, register a SIGTERM handler, and simulate 3 seconds of cleanup:

```bash
docker run -d --name graceful-demo --stop-timeout 8 \
  busybox:1.36 sh -c 'trap "echo SIGTERM_received; sleep 3; echo cleanup_completed; exit 0" TERM; while :; do sleep 1 & wait $!; done'
```

`sleep 1 & wait $!` makes the shell wait on a background sleep; when SIGTERM arrives, `wait` can be interrupted so the shell runs its trap. This loop is purely for demonstration; production applications must use the shutdown mechanisms of their language/framework.

Check status before stopping:

```bash
docker ps --filter name=graceful-demo
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}} timeout={{.HostConfig.StopTimeout}}' graceful-demo
```

Stop and inspect results:

```bash
docker stop -t 8 graceful-demo
docker logs graceful-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' graceful-demo
docker rm graceful-demo
```

When working normally, logs should show:

```text
SIGTERM_received
cleanup_completed
```

And the final state is `exited` with `exit=0`. Key takeaway: Docker **does not** wait the full 8 seconds; the process finishes cleanup and exits voluntarily after about 3 seconds.

### 6.2. Case Where Cleanup Exceeds the Timeout

Try a deliberately slow-cleanup variant, again on a test container:

```bash
docker run -d --name timeout-demo --stop-timeout 2 \
  busybox:1.36 sh -c 'trap "echo begin_cleanup; sleep 6; echo cleanup_completed; exit 0" TERM; while :; do sleep 1 & wait $!; done'
docker stop -t 2 timeout-demo
docker logs timeout-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' timeout-demo
docker rm timeout-demo
```

Typically you will see `begin_cleanup` without `cleanup_completed`, because 2 seconds elapsed and Docker forcibly stopped the container. Exit code is usually `137` (matching a SIGKILL termination), yet **never deduce out-of-memory solely from code 137**. Inspect `.State.OOMKilled`, Engine logs, and other events to distinguish timeout, OOM, or manual kill.

**Note when running yourself:** Timing and outputs can vary slightly depending on scheduler, Docker version, and BusyBox shell. Never treat timing measured on a simulated container as a production application's shutdown SLO.

### 6.3. Observing Stop Events

In another terminal, **before** calling `docker stop`, run:

```bash
docker events --filter type=container --filter container=graceful-demo
```

When the stop command runs, Docker emits container lifecycle events. You can combine `docker inspect` (status, exit code) and `docker logs` (app logs) to reconstruct the sequence. Press `Ctrl+C` to stop watching events. If you already removed the test container from Section 6.1, recreate it before practicing with events.

## 7. Application-Level SIGTERM Handling Pattern

This simple Python example demonstrates receiving SIGTERM, **stopping creation of new work**, finishing a short task, and cleaning up resources. It runs on Python 3 inside a Linux container. Place the contents in `app.py` in your exercise directory:

```python
import signal
import time

stopping = False


def request_shutdown(signum, frame):
    global stopping
    stopping = True
    print(f"received signal {signum}", flush=True)


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("worker started", flush=True)

try:
    while not stopping:
        # Simulate processing a small, bounded unit of work.
        time.sleep(0.2)

    print("stop accepting new jobs", flush=True)
    # In a real system: wait for current job, commit/rollback, flush,
    # close connections; each step should have its own deadline.
    time.sleep(1)
    print("cleanup completed", flush=True)
finally:
    print("worker exited", flush=True)
```

With a Dockerfile in the same directory:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py .
CMD ["python", "-u", "app.py"]
```

Running in a **learning environment**:

```bash
docker build -t graceful-python-demo:local .
docker run -d --name graceful-python --stop-timeout 10 graceful-python-demo:local
docker stop graceful-python
docker logs graceful-python
docker inspect --format 'exit={{.State.ExitCode}}' graceful-python
docker rm graceful-python
```

For a simple demo loop, the handler just flips the `stopping` flag and returns; the main loop runs cleanup. This avoids performing complex I/O inside a signal handler. In real web frameworks, message consumers, or process managers, use the framework's **official shutdown API** to close listeners, wait on requests, or drain worker pools.

**Common pitfall:** A handler that only calls `print("Stopping")` without signaling the main loop to exit, closing listeners, or stopping background work leaves the process running until SIGKILL hits on timeout.

## 8. Connection to Multi-Instance Deployments and Durable Storage

During a service update via Compose or an orchestrator, stopping a process does not mean the system has already stopped routing traffic to it:

1. **Stop taking new work:** mark the instance as shutting down; remove it from request/job distribution via load balancer, service discovery, or queue mechanisms.
2. **Drain existing work:** wait for in-flight requests or already-dequeued jobs within a bounded total timeout.
3. **Persist enough state for retries:** long-running work needs checkpoints, idempotency keys, and redelivery mechanisms; avoid acknowledging early before commit.
4. **Exit and replace:** the application exits, Docker reports status; the new instance is verified through appropriate health/readiness checks.

A Docker healthcheck reporting `healthy` only reflects the configured probe; it does not automatically remove a container from a load balancer during shutdown. Standalone Docker Engine also does not guarantee zero-downtime rolling updates merely via `--stop-timeout`. Minimizing disruption requires designing traffic shifting, replica counts, and update strategies.

When an application uses **named volumes** or **bind mounts**, data on storage can survive container deletion. However, that does not replace committing transactions, flushing buffers, or performing atomic file writes. A container killed mid-write can still leave incomplete files on persistent storage.

For applications running long jobs, durable storage and queues should support **at-least-once delivery** or suitable recovery rules. Upon restart, the application must know which jobs remain unconfirmed, which operations can be safely retried, and how to prevent duplicate business effects.

## 9. Diagnosing Containers That Fail to Stop Cleanly

| Symptom | Possible causes | Verification and resolution |
| --- | --- | --- |
| `docker stop` waits for full timeout before stopping | PID 1 ignores signals; cleanup takes too long; stuck process/lock | Check `docker logs`, `docker inspect`, entrypoint, and cleanup duration; add handler/deadlines |
| App never logs `SIGTERM received` | Shell wrapper swallowed signal; handler unregistered; signal went to a different PID 1 | Check `ENTRYPOINT`/`CMD`, `docker top`; use exec form, `exec "$@"`, or an appropriate init |
| Cleanup start logged, but completion missing | Cleanup exceeded timeout or deadlocked | Measure drain/commit/flush phases, set dependency timeouts, raise stop timeout reasonably |
| `exit=137` observed | Could be SIGKILL after timeout, OOM, or manual kill | Check `.State.OOMKilled`, Docker events, logs, and command history |
| `running` container still receives requests when stopping | No drain/readiness withdrawal mechanism | Add shutdown state, stop accepting new jobs, and coordinate with load balancer |
| Worker reprocesses job after restart | Job was unacked or lacked checkpointing | Design idempotency, persist results before ack, prepare retries |
| Corrupted file after stopping | Non-atomic writes, unflushed buffers, storage lacks durability | Write temp file then atomic rename where suitable; flush/fsync as required |
| Long `stop_grace_period` configured yet stops quickly | Application exited voluntarily before deadline | Normal: timeout is a **maximum limit**, not a mandatory delay |
| `docker rm -f` lost cleanup logs | Container was force-stopped and immediately deleted | Use bounded `stop` workflow and collect logs before removal when debugging |

A concise investigation workflow for an **existing** container:

```bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' CONTAINER
docker inspect --format 'signal={{.Config.StopSignal}} timeout={{.HostConfig.StopTimeout}}' CONTAINER
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
docker logs --tail 100 CONTAINER
```

You can add `docker top CONTAINER` while it is still running to inspect the main process and child processes. When analyzing incidents, observe **before and during shutdown**, because once processes are killed much runtime state is lost.

## 10. Self-Check Questions and Exercises

1. Why does `docker stop -t 30` not force a container to take exactly 30 seconds to stop? When does Docker send SIGKILL?
2. What are the practical differences among `docker stop`, `docker kill`, and `docker kill --signal SIGTERM`?
3. Why might an image using shell form `CMD python app.py` fail to forward SIGTERM to the application even when Python registered a signal handler?
4. For a queue worker, why must data be committed before acknowledging the message? What happens if the deadline arrives while a job is still unfinished?
5. Propose a 30-second shutdown budget for an API server covering stop accepting connections, request draining, closing the database pool, and flushing telemetry.
6. When seeing `exit=137`, why can you not immediately conclude OOM? What additional evidence is required?
7. In Compose, distinguish `stop_signal` and `stop_grace_period`. If an application ignores signals, does increasing the wait period fix the root cause?
8. When should you add checkpointing for long jobs instead of increasing the Docker stop timeout to minutes or hours?

**Hands-on exercise:** Run both `graceful-demo` and `timeout-demo` from Section 6 in order, recording `docker logs` and `.State.ExitCode` after stopping. Explain why the first finishes cleanup while the second may be killed before printing its final line. Then change `--stop-timeout 2` to `--stop-timeout 8` in the second example and predict the difference **before running it**.

## References

- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): default signal, timeout, `--time`/`-t`, and forced stop on expiration.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--stop-signal`, `--stop-timeout`, and `--init`.
- [Dockerfile reference — STOPSIGNAL, ENTRYPOINT, CMD](https://docs.docker.com/reference/dockerfile/): image stop signal, exec form, and shell form.
- [Docker Compose — Container specification / stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/#stop_grace_period): time allowed for a service to finish shutdown.
- [Docker Compose — Container specification / stop_signal](https://docs.docker.com/reference/compose-file/container-spec/#stop_signal): signal Compose sends when stopping a container.
- [Docker CLI — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): difference between sending a signal and stopping with a timeout.
- [Docker Docs — Multi-process containers](https://docs.docker.com/engine/containers/multi-service_container/): signal forwarding, init processes, and handling child processes.
