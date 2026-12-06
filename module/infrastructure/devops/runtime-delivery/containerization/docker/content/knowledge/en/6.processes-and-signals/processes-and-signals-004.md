# Graceful Shutdown with SIGTERM and When Docker Escalates to Forced Termination

When a container is serving HTTP requests, processing queue messages, or writing data, stopping the process immediately can lose in-progress work. Docker provides a **graceful shutdown** mechanism: notify the main process that it needs to exit, give the application a window of time to finish essential work, and only then **force termination** if the timeout expires while the container is still running.

In Linux containers, the default graceful stop signal for `docker stop` is usually **SIGTERM**; when the wait period ends, Docker may send **SIGKILL**. Understanding both phases helps you build applications that handle signals properly, avoid stalled rollouts or rollbacks, reduce errors in Docker Compose deployments, and diagnose unexpected container exits. This lesson belongs to Docker's **Processes and Signals** chapter, connecting Dockerfile packaging, container runtime execution, resource limits, networking, volumes, and operations.

After this lesson, you will be able to:

- Distinguish SIGTERM, SIGINT, and SIGKILL, and their effects on the main process (PID 1) inside a container.
- Describe the `docker stop` sequence, how the grace period is determined, and when Docker escalates to forced termination.
- Configure `STOPSIGNAL`, `--stop-signal`, `--stop-timeout`, and `docker stop --time` appropriately for your scenario.
- Write an HTTP service that handles SIGTERM: stops accepting new requests, waits for in-flight requests, and closes resources.
- Use `stop_signal`, `stop_grace_period`, and `init` in Docker Compose.
- Use logs, status, exit codes, and resource metrics to distinguish normal shutdown, forced termination, and OOM.

## 1. Linux Signals and the Container's Main Process

A Linux container typically has a main process referred to as **PID 1 inside the container's PID namespace**. The image's `CMD`/`ENTRYPOINT` instructions (or runtime command overrides) determine which program becomes the main process. Docker ties the container lifecycle to that process: when it exits, the container stops as well.

| Signal | Common meaning | Can a process catch/handle it? | When encountered in Docker? |
| --- | --- | --- | --- |
| **SIGTERM (15)** | Request controlled termination | Yes | Default initial signal sent by `docker stop` on Linux |
| **SIGINT (2)** | Interrupt request, commonly associated with `Ctrl+C` | Yes | Interactive terminal programs or control tools sending signals |
| **SIGKILL (9)** | Forces kernel to terminate the process | **Cannot** be caught, ignored, or delayed | When graceful stop times out, or on forced kill |
| **SIGHUP (1)** | Hangup notification; some apps use it to reload | Yes | Only when sent by app, operator, or tooling; behavior is program-dependent |

Signal numbers in the table are standard Linux values. Docker can be configured to use a stop signal **other than SIGTERM**, so always check image and container configuration when troubleshooting.

**Special behavior of PID 1:** on Linux, PID 1 has different signal-handling rules from ordinary processes; do not assume a default handler will terminate it as expected. An application acting as PID 1 must explicitly handle stop signals, or use a tiny init to forward signals and reap child processes. Docker sends the stop signal to the container's main process; if PID 1 is a shell wrapper that does not forward signals to the application beneath it, the application may never receive SIGTERM.

~~~mermaid
flowchart LR
    A["Docker Engine"] -->|"Stop signal"| B["PID 1 in container"]
    B --> C{"What is PID 1?"}
    C -->|"Application"| D["Application SIGTERM handler"]
    C -->|"Shell / init"| E["Must forward signal"]
    E --> D
    D --> F["Stop accepting new work"]
    F --> G["Finish in-progress work"]
    G --> H["Close resources and exit"]
~~~

## 2. What Happens When You Run `docker stop`?

On Linux, the typical sequence is:

1. An operator runs `docker stop CONTAINER`, or a deployment tool requests stopping the container.
2. Docker Engine sends the configured **stop signal** to the main process. Unless overridden, the default signal is SIGTERM.
3. Docker **waits** for the main process to exit, up to the **grace period**.
4. If the process exits before the deadline, the container transitions to `Exited` without needing SIGKILL.
5. If the deadline expires and the container is still running, Docker forces termination with SIGKILL. Once SIGKILL arrives, the application has no opportunity to run cleanup code.

~~~mermaid
sequenceDiagram
    participant O as Operator / CI
    participant D as Docker Engine
    participant P as PID 1 in container
    O->>D: docker stop --time 20 my-api
    D->>P: Send SIGTERM (or configured stop signal)
    Note over D,P: Start maximum wait countdown
    P->>P: Stop accepting work, finish requests, close connections
    alt PID 1 exits before deadline
        P-->>D: Process terminates
        D-->>O: Stop completed
    else Still running after 20 seconds
        D->>P: SIGKILL
        Note over P: Cannot catch SIGKILL to clean up
        D-->>O: Container forcibly stopped
    end
~~~

On Docker Engine running Linux, the default wait time is usually **10 seconds**; for Windows containers, defaults and signaling mechanisms differ. This lesson uses Linux containers. The wait period can be changed via stop command options, container creation configuration, or orchestration tools. Always check the actual runtime configuration instead of relying solely on defaults.

| Timing | Situation | Outcome |
| --- | --- | --- |
| Immediately on `stop` | PID 1 receives stop signal | Application should begin its shutdown routine |
| Within grace period | Application finishes all work on time | Normal exit, avoiding SIGKILL |
| Grace period expires | PID 1 is still active | Docker sends SIGKILL to force termination |
| After stopping | Container still exists unless `--rm` was used | Can inspect `docker inspect`, `docker logs`, and exit code |

Do not interpret the grace period as a Docker guarantee that every request will finish. It is merely the **maximum wait duration** before forced termination. Closing connections, refusing new requests, committing transactions, or acknowledging queue messages must be implemented by the application and orchestration layer.

## 3. Configuring the Stop Signal and Timeout

### 3.1. `docker stop --time`

The command:

~~~bash
docker stop --time 20 my-api
~~~

tells Docker to wait up to **20 seconds** after sending the stop signal before escalating to SIGKILL if necessary. The common shorthand is:

~~~bash
docker stop -t 20 my-api
~~~

This value applies to **the current stop operation**, without modifying source code or the image. Larger values can suit services with long requests; values that are too small easily cut off in-flight work. Some CLI versions accept `-1` to wait indefinitely, though infinite waits should be avoided in automated systems because they can hang rollouts indefinitely.

### 3.2. `docker run --stop-timeout`

If you consistently need the same grace period when stopping a container, set it at creation time:

~~~bash
docker run -d \
  --name my-api \
  --stop-timeout 30 \
  my-image:1
~~~

When stopped without specifying another timeout, Docker uses the container's configured timeout. This flag is a **container setting**; it differs from passing `--time` on an individual `docker stop` invocation.

### 3.3. `STOPSIGNAL` and `--stop-signal`

A Dockerfile can record a default stop signal in the **image's metadata**:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

At runtime, this can be overridden with:

~~~bash
docker run -d --name my-api --stop-signal SIGTERM my-image:1
~~~

The example above overrides with the same SIGTERM merely to illustrate syntax; there is no need to redeclare it if the image already sets it properly. Some software has custom signal conventions: change it to SIGQUIT, SIGINT, or another signal only when **that specific application's** documentation requires it. Never arbitrarily replace SIGTERM with SIGKILL, as doing so bypasses graceful cleanup.

**Order of precedence:** Dockerfile `STOPSIGNAL` defines the image default; `--stop-signal` at container creation can override it; `docker stop --time` adjusts the **wait duration** rather than changing the signal.

### 3.4. Graceful Stop vs. Immediate Kill

~~~bash
docker stop my-api
docker kill my-api
docker kill --signal SIGTERM my-api
~~~

These three commands have different meanings:

- `docker stop` sends the stop signal and **waits**, then escalates to forced termination upon timeout.
- `docker kill` without `--signal` sends SIGKILL immediately by default, without waiting for graceful shutdown.
- `docker kill --signal SIGTERM` sends SIGTERM, but **does not** automatically perform the wait-then-SIGKILL sequence of `docker stop`. It is useful when your intent is to deliver a signal and monitor the result through another mechanism.

The commands in the block above illustrate syntax; run them only against test containers you control and choose **one appropriate stop method**, rather than running all three sequentially on an already stopped container.

## 4. PID 1, Shell Form, and Signals Failing to Reach the Application

A common reason Docker must resort to SIGKILL is that **PID 1 does not forward SIGTERM**. This frequently happens when an application is launched via a shell wrapper without using `exec`.

### 4.1. Exec Form Is Preferred for the Main Application

~~~dockerfile
# Exec form: node is the container's main process.
CMD ["node", "server.js"]
~~~

Compared to:

~~~dockerfile
# Shell form: typically runs via /bin/sh -c.
CMD node server.js
~~~

With shell form, the shell may become PID 1 while the application runs as a child process. If the shell does not forward signals, Node.js may never receive SIGTERM. Some shells or cases optimize by replacing the process, but you should not rely on that behavior to guarantee graceful shutdown.

If you need an entrypoint script to prepare configuration before running the application, end it with `exec`:

~~~sh
#!/bin/sh
set -eu

# Brief, necessary initialization steps.
exec node /app/server.js
~~~

`exec` replaces the shell process with the application, keeping the application as the main process so it receives signals directly. If you must run multiple child processes, the entrypoint author must also handle signal forwarding and zombie reaping; you can use `docker run --init` or Compose `init: true` where appropriate.

### 4.2. Why Is `--init` Useful?

~~~bash
docker run -d --init --name my-api my-image:1
~~~

The `--init` option places a tiny init process at PID 1 to forward signals to the application and reap terminated child processes. It resolves certain process-management issues, yet **does not replace the application's own graceful shutdown handler**. If the application receives SIGTERM and still refuses to exit, init cannot finish transactions or requests on the application's behalf.

Moreover, a container running a single straightforward main application generally does not need a complex process manager; the best approach is for the main program to implement clean signal handling.

## 5. Hands-On Lab: Node.js HTTP Server Graceful Exit

We will build a small application with a slow request to demonstrate how SIGTERM instructs it to stop accepting new connections and **wait for in-flight requests to finish**. The example requires no external libraries and works for testing Docker Engine/Compose on Linux, Windows via Docker Desktop, or macOS.

Directory structure:

~~~text
signal-demo/
├── Dockerfile
└── server.js
~~~

`server.js`:

~~~javascript
const http = require('node:http');

let draining = false;

const server = http.createServer((req, res) => {
  if (req.url === '/readyz') {
    res.writeHead(draining ? 503 : 200, { 'content-type': 'text/plain' });
    res.end(draining ? 'draining\n' : 'ready\n');
    return;
  }

  if (req.url === '/slow') {
    console.log('Started /slow request');
    setTimeout(() => {
      res.writeHead(200, { 'content-type': 'text/plain' });
      res.end('slow request completed\n');
      console.log('Finished /slow request');
    }, 6000);
    return;
  }

  res.writeHead(200, { 'content-type': 'text/plain' });
  res.end('hello\n');
});

server.listen(3000, '0.0.0.0', () => {
  console.log('HTTP server is listening on :3000');
});

function shutdown(signalName) {
  if (draining) return; // Do not run close sequence multiple times.
  draining = true;
  console.log('Received ' + signalName + '; stop accepting new requests');

  // Node.js stops accepting new connections and waits for active requests.
  server.close((error) => {
    if (error) {
      console.error('Error while closing HTTP server:', error);
      process.exitCode = 1;
      return;
    }
    console.log('HTTP server closed cleanly');
    process.exitCode = 0;
  });
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

In this example, `/readyz` returns HTTP 200 while ready; the `draining` flag switches to `true` when shutdown begins. `server.close` stops accepting **new connections** and waits for active requests to finish before allowing the program to exit. If an application uses databases, message brokers, files, or auxiliary processes, it must stop taking new work and close those resources in the proper order. This example simulates only a minimal HTTP server.

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app
COPY server.js .
ENV NODE_ENV=production
USER node
EXPOSE 3000
STOPSIGNAL SIGTERM

CMD ["node", "server.js"]
~~~

The official Node image provides the `node` account; `USER node` runs the application as non-root. `server.js` is copied into the app directory and only needs read permissions. If you switch base images or require write access, verify the corresponding user, directories, and permissions.

Build the image:

~~~bash
docker build -t signal-demo:1 .
~~~

BuildKit processes the Dockerfile and creates the image; no container is running yet. Next, create a container with a 20-second stop timeout. In the command blocks below, trailing `\` denotes line continuation in Bash/zsh/WSL; in PowerShell, combine lines into **a single command** or use PowerShell's line continuation syntax:

~~~bash
docker run -d \
  --name signal-demo \
  --stop-timeout 20 \
  -p 127.0.0.1:8085:3000 \
  signal-demo:1
docker ps --filter name=signal-demo
docker logs --tail 20 signal-demo
~~~

In a browser on the host, open `http://127.0.0.1:8085/readyz` to check status. If using curl in a terminal:

~~~bash
curl http://127.0.0.1:8085/readyz
~~~

In **Windows PowerShell 5.1**, `curl` may be an alias for `Invoke-WebRequest`; if you need real curl syntax, use `curl.exe`. Host and container ports are independent: this example maps host port `8085` to container port `3000` while restricting access to loopback.

### 5.1. Observe a Successful Graceful Stop

From the host terminal:

~~~bash
docker stop signal-demo
docker logs signal-demo
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' signal-demo
docker rm signal-demo
~~~

With no active slow requests, the handler receives SIGTERM and closes the HTTP server quickly. Logs should include lines similar to `Received SIGTERM` and `HTTP server closed cleanly`. Status will be `exited`; this example sets exit code `0` upon normal completion. Always check the actual exit code rather than guessing solely from `docker stop` succeeding.

### 5.2. Observe SIGKILL When the Timeout Expires

Repeat with a different container name and a grace period shorter than the `/slow` request:

~~~bash
docker run -d \
  --name signal-force \
  --stop-timeout 2 \
  -p 127.0.0.1:8085:3000 \
  signal-demo:1
~~~

Open **Terminal A** and trigger a request lasting about six seconds:

~~~bash
curl -N http://127.0.0.1:8085/slow
~~~

As soon as `Started /slow request` appears in `docker logs`, from **Terminal B** (before the request finishes), run:

~~~bash
docker stop --time 2 signal-force
docker logs signal-force
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' signal-force
docker rm signal-force
~~~

If the request is still being processed when SIGTERM arrives, `server.close` must wait for it. After roughly two seconds, Docker sends SIGKILL because the process has not exited; the request may be cut off and logs usually **will not contain** `HTTP server closed cleanly`. On Linux, exit code **137** is commonly associated with SIGKILL (128 + 9), but code 137 **does not by itself prove** the cause was a Docker timeout: an OOM kill or another kill operation can produce the same result. Check `OOMKilled` and related logs.

This experiment is timing-sensitive: if the request finished before you ran `stop`, the stop may succeed cleanly. Repeat on a test container if needed; never use a two-second grace period for production workloads just to reproduce errors. Use `curl.exe -N` in PowerShell if needed.

### 5.3. Gracefully Stopping a Slow Request with Enough Timeout

If you start a `/slow` request and then run `docker stop --time 15` while the request is still running, the process can wait for the request to finish and exit cleanly before the 15-second mark. This demonstrates that choosing a grace period must consider **actual in-flight processing time**, not just application startup time.

Beyond Docker's deadline, the application itself should enforce internal timeouts on requests, database connections, background jobs, and shutdown. Without timeouts, a hung request can keep the process open until SIGKILL strikes.

## 6. Designing Graceful Shutdown for Real Applications

Upon receiving SIGTERM, a service usually needs to do more than call `process.exit(0)`:

1. **Enter draining state:** stop advertising readiness for new requests or jobs. In systems with a load balancer or orchestrator, account for readiness propagation and traffic rerouting time.
2. **Stop accepting new work:** close HTTP listeners, stop polling queues, stop pulling new jobs from schedulers; avoid creating new requests/jobs after shutdown begins.
3. **Complete or hand off in-flight work:** wait for requests that can finish, commit necessary transactions, acknowledge messages **after** successful processing; for very long tasks, rely on retry/idempotency mechanisms.
4. **Close resources:** flush essential data, flush logs/metrics if time permits, close database, queue, and socket connections, and clean up child processes.
5. **Exit with an appropriate code:** normal completion can return 0; internal shutdown errors should be logged and return a suitable failure exit code.

~~~mermaid
flowchart TD
    A["Receive SIGTERM"] --> B["Set draining state"]
    B --> C["Stop accepting new requests/jobs"]
    C --> D{"In-flight work remaining?"}
    D -->|Yes| E["Wait with timeout, finish/hand off"]
    E --> D
    D -->|No| F["Close DB, queue, sockets"]
    F --> G["Process exits cleanly"]
    E -.->|"Docker grace period expires"| H["SIGKILL: forcibly terminated"]
~~~

### 6.1. Budgeting Shutdown Time

Suppose a service has a **30-second** shutdown budget; here is a hypothetical breakdown:

| Stage | Max allocation | Notes |
| --- | ---: | --- |
| Flip readiness, stop taking new work | 3 seconds | Depends on traffic distribution system |
| Finish/hand off in-flight requests and jobs | 20 seconds | Bounded by SLAs and retry design |
| Close connections, flush logs/metrics | 4 seconds | Do not wait indefinitely on external services |
| Safety buffer | 3 seconds | Avoid being killed right at the deadline |
| **Total** | **30 seconds** | Must match or stay below effective grace period |

These numbers merely illustrate the design methodology. If a task can take several minutes, raising the grace period to several minutes is rarely a good choice: consider checkpoints, idempotent processing, requeuing unprocessed messages, splitting jobs into smaller units, and recovery mechanisms when a process is interrupted.

### 6.2. Cleanup Before SIGKILL Is Never Guaranteed

SIGKILL does not execute handlers, `finally` blocks, or application cleanup logic. Power loss, kernel OOM kills, host reboots, or crashes can also prevent graceful shutdown from running. Therefore:

- Data transactions must be atomic or recoverable.
- Jobs need durable state and safe re-execution.
- Message queues need proper ack/retry strategies; never acknowledge completion before work is truly finished.
- Files and volumes need data synchronization and backups; `docker stop` is not a substitute for backups.

The goal of graceful shutdown is to **reduce the probability of lost work and service disruption**, not to guarantee every termination is completely risk-free.

## 7. Docker Compose: Configuring Signals and Stop Timeouts

Compose expresses most runtime configuration in a YAML file. Example `compose.yaml` for the image built earlier:

~~~yaml
services:
  api:
    image: signal-demo:1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    ports:
      - "127.0.0.1:8085:3000"
~~~

Run:

~~~bash
docker compose up -d
docker compose ps
docker compose stop
docker compose logs --tail 50 api
docker compose down
~~~

In this configuration:

- `stop_signal: SIGTERM` instructs Compose to send SIGTERM when stopping the service. If omitted, Docker generally uses the image's signal or platform default.
- `stop_grace_period: 20s` grants a maximum wait time before forced termination; this value can be overridden by certain CLI flags and orchestration systems.
- `init: true` runs a tiny init to forward signals and reap child processes; the application must still know how to shut down gracefully.
- `ports` only handles networking, and does not govern signals or grace periods.

`docker compose stop` stops containers while preserving them, allowing you to inspect them with `docker compose ps -a` or start them again with `docker compose start`. `docker compose down` stops and removes containers/networks created by the project; when investigating exit codes, gather `docker inspect` data or logs **before** removal.

If you want to adjust the timeout for a single stop invocation, Compose provides `--timeout` (or `-t`) on `docker compose stop`. Standardize settings via `stop_grace_period` so developer machines, CI, and deployment environments share consistent expectations.

**Compose is not a multi-node orchestrator.** In environments with Kubernetes, Swarm, or other deployment platforms, traffic draining, signaling, and termination grace periods have their own controls. Always check the platform's end-to-end deadline, because a long timeout in an image or Compose file cannot override a deadline enforced by the orchestration platform.

## 8. Common Pitfalls and Misconceptions

### 8.1. `docker stop` Is Not `docker pause`

`docker pause` suspends processes in a container using the cgroup freezer mechanism without sending a graceful shutdown signal. A container can be resumed with `docker unpause`; the application has no opportunity to run graceful shutdown logic merely from being paused. `docker stop` asks processes to terminate, so the lifecycle is completely different.

### 8.2. `docker restart` Also Needs Shutdown Time

A restart consists of a stop phase followed by starting the container again. If the application fails to handle SIGTERM properly, a restart can hang until the timeout expires and then force-kill before starting again. During upgrades or rollbacks, this affects service downtime.

### 8.3. `Ctrl+C`, `docker attach`, and `docker logs -f`

- In an interactive/attached session, `Ctrl+C` may send SIGINT to the program, depending on TTY settings and how Docker CLI forwards signals.
- When tailing logs with `docker logs -f`, `Ctrl+C` normally stops only the log-following client; the container keeps running.
- Running `docker stop` from another terminal issues an explicit stop request via Docker Engine, independent of any attached session.

Merely seeing a terminal close is not enough to conclude the application finished shutting down. Check container state and logs.

### 8.4. Restart Policies Do Not Fix Graceful Shutdown

`--restart unless-stopped` or Compose restart settings automatically restart a container according to policy when conditions match. They **do not** make a SIGTERM handler work better, complete transactions for the application, or guarantee clean exit before timeout. Design both proper signal handling and restart policies.

## 9. Diagnosing Forcibly Terminated Containers

| Symptom | Causes to check | Action |
| --- | --- | --- |
| Stop takes the exact timeout, then container disappears from `docker ps` | PID 1 may not exit after stop signal; container became `Exited` | Check `docker ps -a`, handlers, entrypoint, shell form, and child processes |
| Logs lack `Received SIGTERM` | Signal did not reach app, handler wasn't registered, or process died earlier | Inspect `CMD`/`ENTRYPOINT`, `STOPSIGNAL`, runtime config, and logs |
| Has `Received SIGTERM` but lacks `closed cleanly` | In-flight work or connections did not finish | Identify slow requests, queue consumers, DBs, internal timeouts; adjust budget reasonably |
| Exit code is `137` | Commonly due to SIGKILL, from either timeout or OOM | Check `OOMKilled`, metrics, host logs, and stop activity |
| Exit code is `143` | Commonly due to exiting from SIGTERM per 128 + 15 convention | Inspect handler and logs; exit code depends on how runtime exits |
| `docker stop` succeeds, but app exit code is non-zero | Docker stopped the container, yet process may have exited with an error | Use `docker inspect` to view `ExitCode` and logs |
| Container restarts continuously despite handling SIGTERM | Crash, config error, or restart policy | Check actual exit code, logs, and restart policy |
| Works locally, but gets SIGKILL in production | Deployment environment has a different grace period or heavier live traffic | Compare timeouts across Engine/Compose/orchestrator, request durations, and healthchecks |
| Data lost after stop | Unsafe writes, stored in container writable layer, or missing flush | Inspect transactions, durable storage, volumes, and backup/restore |

Diagnostic commands:

~~~bash
docker ps -a
docker logs --timestamps --tail 100 signal-demo
docker inspect --format '{{.State.Status}}' signal-demo
docker inspect --format '{{.State.ExitCode}}' signal-demo
docker inspect --format '{{.State.OOMKilled}}' signal-demo
docker image inspect --format '{{.Config.StopSignal}}' signal-demo:1
docker stats
~~~

Commands referencing `signal-demo` only work if that container or image **still exists**. Containers run with `--rm` are deleted immediately on exit; with Compose, `down` may delete containers needed for investigation. During labs, keep containers until you finish reading `inspect` and logs, then run `rm`.

If Docker Engine and the orchestrator provide event logs, correlate the SIGTERM timestamp, readiness withdrawal time, active request count, container exit timestamp, and memory metrics. Avoid assuming every exit code 137 is caused by the grace period; OOM can arise from memory limits, RAM consumption, or other faults.

## 10. Exercises and Completion Criteria

### Lab A: Observing the Stop Signal and Timeout

1. Create `server.js` and `Dockerfile` as in Section 5, and build `signal-demo:1`.
2. Run container `signal-demo` with `--stop-timeout 20`, then check `/readyz`.
3. Run `docker stop`, inspect logs and exit code. Explain why the process exited before the deadline without needing SIGKILL.
4. Change the Dockerfile to **shell form** on a test branch only, observe PID 1 and SIGTERM behavior, then revert to exec form.

### Lab B: Creating a Timeout Expiration Scenario

1. Run `signal-force` with `--stop-timeout 2`.
2. Start `/slow` in one terminal, and run `docker stop --time 2` from another terminal while the request is in flight.
3. Read logs, exit code, and `OOMKilled`; distinguish a timeout-triggered SIGKILL from an OOM kill.
4. Re-run with a grace period longer than the request duration, and compare request completion behavior.

### Lab C: Stopping with Compose

1. Create `compose.yaml` with `stop_signal: SIGTERM` and `stop_grace_period: 20s`.
2. Run `docker compose up -d`, then `docker compose stop`. Inspect service logs.
3. Adjust the hypothetical application budget: if a request takes 25 seconds, list what must change across HTTP timeouts, grace period, load balancer, and retry design.
4. Explain the role of `init: true` and why it does not replace SIGTERM handling inside the application.

**Completion criteria:** You can describe the sequence `stop signal → grace period → SIGKILL`, understand PID 1 and shell form, configure timeouts via CLI or Compose, test both a clean shutdown and a forced shutdown, and use logs, exit codes, and `OOMKilled` to analyze root causes. These skills help operate Docker safely during stops, restarts, image updates, and service deployments.

### References

- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Dockerfile reference: STOPSIGNAL, CMD, and ENTRYPOINT](https://docs.docker.com/reference/dockerfile/)
- [Docker Compose file: stop_signal and stop_grace_period](https://docs.docker.com/reference/compose-file/services/)
- [Docker: Multi-service containers and init process](https://docs.docker.com/engine/containers/multi-service_container/)
- [Node.js HTTP server.close](https://nodejs.org/api/http.html#serverclosecallback)
