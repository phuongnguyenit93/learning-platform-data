# Stopping New Requests Before Terminating the Process

## 1. The Problem: Container Stops on Command, Yet Requests Still Drop

An HTTP application in Docker Compose is processing orders, writing to a database, or uploading data to object storage. When an operator runs `docker compose stop`, `docker compose down`, or updates the service, the container must stop. If the program exits immediately upon receiving a signal, in-flight requests may:

- get cut off mid-flight, leaving clients with `connection reset` or timeout errors;
- write partial data without committing or confirming results;
- miss flushing logs, closing transactions, or sending client responses;
- keep accepting new requests when insufficient time remains to process them;
- force Docker to send `SIGKILL` upon hitting the stop deadline, losing the chance to clean up.

**Graceful shutdown** is an intentional shutdown sequence designed to mitigate those risks. The most critical part of that sequence is **stopping new work before terminating the process**, while giving in-flight work a bounded window to finish or cancel safely.

This lesson belongs to the **Processes and Graceful Shutdown** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will learn stop signals, readiness state, drain mechanics, coordinating `stop_signal`/`stop_grace_period`, PID 1, `init`, healthchecks, and real-world usage. The example features a multi-service Compose stack, an internal network, a named volume, and a reproducible test workflow; limitations regarding databases, secrets, and gateways are also clarified.

> **Key takeaway:** Docker Compose can send a stop signal to the process, but **Compose does not automatically make an application stop accepting new requests or wait for in-flight work according to business logic**. That part must be handled by the application and, across multiple instances, by external traffic routing.

## 2. Defining "Stop Accepting New Requests" More Precisely

A normal HTTP server can keep accepting new connections or requests while older requests have not yet finished. Safe shutdown separates two categories of work:

| Request Type | Before Drain | Once Drain Starts | Goal |
|---|---|---|---|
| **In-flight** | Accepted by the application and currently running | Allowed to complete within a time limit, or canceled cleanly | Avoid corrupting data and attempt to return a valid response |
| **Newly arriving** | May be accepted | Accept no new work; may return `503 Service Unavailable`, close the listener, or let a gateway route to another instance | Avoid growing the backlog waiting for shutdown |
| **Readiness probe requests** | Returns healthy/ready | Returns **not ready** during drain | Signal readiness-aware components to stop routing traffic |
| **Long-lived connections** | May stay open | Need dedicated close/timeout policies | Prevent graceful shutdown from blocking indefinitely |
| **Background jobs/consumers** | Continue pulling work from queues | Stop claiming new messages; finish or nack/requeue unacked work | Avoid duplicate processing or lost messages |

**Draining** does not necessarily mean "drop TCP immediately." A service may keep its listener open to return HTTP 503 for new requests and allow proxies to observe readiness, or it may stop accepting new connections. Choose the approach compatible with your protocol and infrastructure.

### 2.1. Two Layers of Stopping Intake

There are two complementary but distinct actions:

1. **Gateway/load balancer layer:** remove the instance from the active upstream pool; wait briefly for the new state to propagate and existing connections to settle.
2. **Application layer:** set a `draining` flag, switch `/ready` to 503, reject new work, and keep accepted tasks running until completion or timeout.

If you do only step 2 while the gateway keeps sending requests to the instance, clients will see bursts of HTTP 503s. If you do only step 1 while the application keeps pulling jobs from a queue, new work will still enter right before shutdown.

### 2.2. A Sensible Timeline

```mermaid
sequenceDiagram
    participant O as Operator/Deploy
    participant G as Gateway (if any)
    participant A as API container
    participant R as In-flight request
    O->>A: Pre-drain request
    A->>A: draining=true, readiness=503
    G->>A: Probe /ready (if configured)
    A-->>G: 503 Not Ready
    G->>G: Stop routing new requests to instance
    O->>A: SIGTERM via Docker stop
    A->>A: Stop accepting / reject new work
    R->>A: Complete already-accepted request
    A-->>R: Return response or terminate cleanly
    A->>A: Flush, close pools, release resources
    A-->>O: Process exits
```

The diagram illustrates a **coordinated workflow**. Compose running on a single host **does not include a built-in load balancer and does not automatically wait for gateways to stop routing**. Without a gateway, pre-drain only helps the app refuse new work and finish old requests; **it does not guarantee zero-downtime deployment**.

## 3. What Does Docker Actually Do When Stopping a Container?

### 3.1. Default: Send Stop Signal, Then Wait for a Grace Period

On Linux containers, during a normal Docker stop:

1. Docker sends the configured stop signal to the main process **PID 1**. Unless configured otherwise, this is `SIGTERM`.
2. Docker waits for the process to exit during a **grace period**.
3. If the deadline expires and the container is still running, Docker may force termination with `SIGKILL`.

```mermaid
flowchart TD
    Stop["docker compose stop / down<br/>or recreate operation"]
    Signal["Docker sends stop_signal<br/>default SIGTERM"]
    Handler["App receives signal<br/>sets draining and stops new intake"]
    Inflight{"In-flight finished<br/>before deadline?"}
    Exit["Exit normally<br/>close resources"]
    Kill["Grace period expires<br/>Docker sends SIGKILL"]
    Stop --> Signal --> Handler --> Inflight
    Inflight -->|"Yes"| Exit
    Inflight -->|"Not yet"| Kill
```

**`SIGTERM` is not `SIGKILL`**: `SIGTERM` can be handled by the application, whereas `SIGKILL` cannot be caught or delayed by the application. If the `SIGTERM` handler never runs because the signal failed to reach the real program, raising timeouts will not help.

Docker Engine's default wait duration is typically **10 seconds for Linux containers** unless configured otherwise; on other platforms defaults may differ. Do not rely on this default for requests that can take 20–30 seconds.

### 3.2. `stop_signal` and `stop_grace_period` in Compose

```yaml
services:
  api:
    image: your-api-image:approved
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal: SIGTERM` selects the signal Docker sends when requesting the container to stop. If the image Dockerfile specifies a different `STOPSIGNAL`, Compose can override it with the declared value.
- `stop_grace_period: 30s` gives the process time to handle the signal and exit on its own before Docker forces termination.
- This is an **external safety bound**, not an automatic command to stop accepting new requests. The application still must handle `SIGTERM`.

The image in the example is a placeholder; substitute a real image whose application supports proper shutdown.

### 3.3. CLI Operations and Their Differences

| Command | Primary Behavior | Automatically Drains Business Logic? |
|---|---|---|
| `docker compose stop api` | Requests the service container to stop, keeping the container for restart | **No**; only sends signal and waits |
| `docker compose stop -t 30 api` | Stops with a 30-second wait timeout for this operation | No; the app must drain itself |
| `docker compose restart api` | Stops then starts the existing container | Does not coordinate gateways; does not apply new Compose YAML changes |
| `docker compose down` | Stops then removes project-managed containers/networks | Does not guarantee request completion; named volumes are usually kept |
| `docker compose up -d` with new config/image | May stop/recreate the container | Requires app shutdown support; can disrupt traffic |
| `docker compose kill api` | Sends `SIGKILL` by default to force termination | **No**; usually bypasses graceful cleanup |
| `docker compose kill -s SIGUSR1 api` | Sends the chosen signal instead of `SIGKILL` | Works for pre-drain only if **the app registers a `SIGUSR1` handler** |

Do not run `docker compose kill` without `-s` to test graceful shutdown; it sends `SIGKILL` by default. For PostgreSQL, Redis, or APIs with critical data, forced killing can trigger crash recovery or risk transaction corruption depending on the system.

**`docker compose stop -t`** is a per-command timeout flag; **`stop_grace_period`** is the service setting stored when the container is created. When investigating, verify both rather than guessing a limit from undocumented commands.

### 3.4. Do Not Confuse `stop_grace_period` with Healthchecks

- `healthcheck` evaluates whether the app passes probes.
- `stop_grace_period` sets how long Docker waits for the container to stop.
- `restart: unless-stopped` governs restarting the container when the process exits per policy.
- `depends_on: condition: service_healthy` is primarily **startup coordination**, not a shutdown drain mechanism.

Flipping from `healthy` to `unhealthy` **does not cause Docker Engine to automatically stop or restart the container**. Nor does an `unhealthy` healthcheck **automatically stop a proxy from routing traffic** unless the proxy is explicitly configured to use that readiness state.

## 4. Application Layer: Safe Shutdown Sequence

A practical sequence:

1. **Set the draining flag** as soon as a stop request (or pre-drain signal) arrives. The operation should be idempotent if triggered multiple times.
2. **Report not ready**: `/ready` returns 503. If an ingress/load balancer exists, wait for it to stop routing before closing the listener; this helps only when the gateway actually checks readiness.
3. **Block new requests/jobs**: reject new requests with 503 or stop accepting connections, stop polling queues, and stop schedulers from picking up new tasks.
4. **Wait for in-flight work** to finish within an **internal budget smaller than the grace period**; track active tasks.
5. **Close resources in order**: flush logs/buffers, commit or roll back transactions, close connection pools, release locks/leases, and record progress.
6. **Exit the process** before Docker's deadline expires; on timeout, the app needs a safe cancellation policy instead of waiting forever.
7. **Verify the outcome** via logs, exit code, pending requests, and durable data.

### 4.1. A Race Condition You Must Avoid

Suppose thread A checks `draining == false` and is about to start a request right as thread B receives `SIGTERM` and sets `draining = true`. If checking the flag and incrementing the in-flight counter are not properly synchronized, a new request can be accepted **after the cutoff** without being counted among the requests to wait for.

In multithreaded apps, use an **atomic check-and-register**: check draining and register the active task under the same synchronization lock. In async event-loop servers, the equivalent is coordinating request registration with listener closure deliberately.

This race cannot be fixed merely by adding `sleep 5` to an entrypoint.

### 4.2. What Counts as a Completed In-Flight Request?

Depending on business semantics, completion may mean:

- the HTTP response was sent successfully or the client received a final status;
- the transaction was explicitly committed or rolled back;
- the queue message was processed and acked after side effects succeeded;
- the file was written to target storage with checksum or metadata verified;
- the operation has idempotency/retry support if the client misses the confirmation after the server commits.

**Graceful shutdown cannot guarantee "exactly once" merely by waiting longer.** For instance, if the server commits to the database and the connection drops before sending the response, a client retry can duplicate work unless the API supports idempotency keys.

### 4.3. Long-Lived Connection Protocols Need Explicit Rules

HTTP keep-alive, WebSockets, server-sent events, gRPC streaming, long polling, and queue consumers can hold connections or jobs open for a long time. The server should enforce bounds:

- accept no new streams once draining;
- signal connection closure at the protocol level when supported;
- apply deadlines to existing streams;
- avoid waiting forever for an uncooperative client to disconnect;
- support safe resumption/reconnection to a new instance.

A `stop_grace_period: 30s` will not finish a multi-hour stream. Protocols and applications must be designed to hand off sessions or resume work.

## 5. Readiness, Healthchecks, and Load Balancers: Keep Them Distinct

### 5.1. Readiness Means "Stop Sending New Work," Not "Process Is Dead"

Suppose an application exposes two endpoints:

```text
GET /live  -> 200 while the process and event loop are functioning
GET /ready -> 200 when accepting work; 503 when draining
```

After receiving pre-drain:

- `/live` may keep returning 200 because the process is still alive and finishing older requests.
- `/ready` should return 503 to indicate the instance **should receive no further new work**.
- **New** business requests should be rejected or routed by the gateway to another instance.
- **Already-accepted** business requests continue to completion if within the deadline.

Reporting 503 on readiness **does not replace** the application rejecting new work itself. A gateway may observe slowly, be misconfigured, or bypass the check; the app itself needs an intake gate during drain.

### 5.2. Compose Healthcheck Is Not a Load Balancer

```yaml
services:
  api:
    image: your-api-image:approved
    healthcheck:
      test: ["CMD", "/app/healthcheck", "--ready"]
      interval: 3s
      timeout: 2s
      retries: 2
```

A healthcheck monitors application health and can assist `depends_on` at startup. However, Docker Compose **does not automatically remove a container from external proxies** merely because its health transitions to unhealthy. If a front door publishes a port straight to a single container, clients may hit 503 or connection refused during shutdown.

With multiple instances behind a gateway, configure the gateway to track readiness or proper service discovery, and provide a **propagation delay** before sending the stop signal.

### 5.3. Do Not Rely on Fixed Healthcheck Timings

Suppose a healthcheck runs every 5 seconds, the gateway polls every 10 seconds, and connections stay pooled. If the app flips `/ready` to 503 and stops immediately, the gateway may not have observed the new status yet.

Design the **pre-drain delay** around:

- probe interval and unhealthy threshold;
- gateway upstream list update delay;
- proxy connection-draining timeout;
- maximum duration of in-flight requests.

These are **properties of your deployment infrastructure**, with no universal number of seconds valid for every stack. This lab uses a pre-drain signal to make 503 observable before stop, without claiming zero-downtime.

## 6. Does the Signal Reach the Application? PID 1, `exec`, and `init`

### 6.1. Exec Form Helps the Process Receive `SIGTERM`

In Compose, to run a Python app directly:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    stop_signal: SIGTERM
```

Explicit list form needs no shell to parse the command. Without `init: true` or an intermediate entrypoint, Python can be the container's PID 1 and receive the stop signal directly. The application must **register its own signal handler** to react properly.

### 6.2. The Trap of a Shell Wrapper Without `exec`

An entrypoint script like:

```sh
#!/bin/sh
python /app/server.py
```

can leave `/bin/sh` as PID 1 and Python as a child process. Docker sends `SIGTERM` to PID 1, yet the shell does not necessarily forward that signal properly to its child. As a result, Python misses the drain signal, Docker hits its timeout, and forces termination.

In a simple wrapper, use:

```sh
#!/bin/sh
exec python -u /app/server.py
```

`exec` **replaces** the shell process with Python so stop signals reach the application directly. If you must run additional child processes or background jobs, you need an explicit strategy for signal management/forwarding and child reaping; `exec` alone does not solve multi-process trees.

### 6.3. `init: true` Helps, But Does Not Write Shutdown Logic for You

```yaml
services:
  api:
    image: your-api-image:approved
    init: true
```

`init: true` tells Docker to run a tiny init process as PID 1 responsible for **forwarding signals** and **reaping zombie processes**. This helps for apps that spawn child processes. However:

- Init does not flip `/ready` to 503.
- Init does not track which requests are in flight.
- If a shell wrapper fails to forward signals to its child, adding init may not replace fixing the wrapper with `exec`.
- The application still needs its own handlers and internal deadline.

### 6.4. `stop_signal` vs. Test Signals

Some programs use `SIGINT` or `SIGQUIT` for graceful shutdown instead of `SIGTERM`. A Dockerfile may declare `STOPSIGNAL`; Compose allows `stop_signal` when you know which signal the app expects.

In this lab, we use:

- `SIGUSR1` **only to initiate pre-drain**, because the Python program explicitly registers a handler for it.
- `SIGTERM` as the **official stop signal** from Docker/Compose.
- `SIGKILL` as Docker's final step if the process fails to exit in time.

On Linux, `SIGUSR1` is **not** a universal "drain" signal for arbitrary applications. Sending it to a process without a registered handler can terminate the process; **use it only with the lab program**.

## 7. Practice Lab: Rejecting New Requests While Finishing In-Flight Requests

The lab uses only the **Python standard library**, so no extra packages or custom Dockerfile builds are needed. There are two services:

- `api`: multithreaded HTTP server on **container port 8000**, published to `127.0.0.1:18080` on the Docker host. The app has a `draining` flag, `/ready` endpoint, an 8-second `/work` endpoint, and a named volume storing a completion marker.
- `client`: a Python container on the Compose network to send internal HTTP requests to `api:8000`. It publishes no ports and acts solely as an observation tool.

**Observation goals:** requests started **before** pre-drain complete; requests started **after** pre-drain receive 503; when `docker compose stop` sends `SIGTERM`, the server waits for the in-flight request before exiting cleanly. The lab uses Linux containers because Python handles `SIGUSR1` and `SIGTERM` under POSIX semantics.

### 7.1. Directory Structure

In a dedicated practice directory, create:

```text
graceful-drain-lab/
├── compose.yaml
└── app/
    └── server.py
```

Do not place lab files inside the lesson content directory; create them in a separate workspace when practicing.

### 7.2. File `app/server.py`

The code below is a **demo server**, not a production HTTP server. It intentionally uses HTTP/1.0 so keep-alive connections do not keep worker threads waiting unnecessarily.

```python
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

draining = threading.Event()
counter_lock = threading.RLock()
active_requests = 0

class DemoHandler(BaseHTTPRequestHandler):
    # Close connection after each response; the lab does not handle keep-alive/WebSockets.
    protocol_version = "HTTP/1.0"

    def reply(self, status: int, message: str):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global active_requests

        # Readiness is not counted as a business request.
        if self.path == "/ready":
            if draining.is_set():
                self.reply(503, "draining\n")
            else:
                self.reply(200, "ready\n")
            return

        # Synchronized check-and-register so no new work enters once draining.
        with counter_lock:
            reject = draining.is_set()
            if not reject:
                active_requests += 1

        if reject:
            self.reply(503, "not accepting new requests\n")
            return

        try:
            if self.path == "/work":
                print("[WORK] started", flush=True)
                time.sleep(8)

                # Marker lives in the named volume, not the writable layer.
                Path("/data/last_completed.txt").write_text(
                    "work-finished\n", encoding="utf-8"
                )
                print("[WORK] finished", flush=True)
                self.reply(200, "work completed\n")
            elif self.path == "/":
                self.reply(200, "hello\n")
            else:
                self.reply(404, "not found\n")
        finally:
            with counter_lock:
                active_requests -= 1

    def log_message(self, fmt, *args):
        print("[HTTP] " + (fmt % args), flush=True)


class GracefulHTTPServer(ThreadingHTTPServer):
    # ThreadingHTTPServer may use daemon threads by default.
    # Choose non-daemon so server_close waits for active handlers.
    daemon_threads = False
    block_on_close = True


server = GracefulHTTPServer(("0.0.0.0", 8000), DemoHandler)


def begin_drain(signum, frame):
    # Synchronize state transition boundary with request registration.
    with counter_lock:
        draining.set()
    print("[SIGNAL] pre-drain activated", flush=True)


def stop_server(signum, frame):
    with counter_lock:
        draining.set()
    print("[SIGNAL] SIGTERM: stop accepting, wait in-flight", flush=True)

    # shutdown() must be called from a different thread than serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGUSR1, begin_drain)
signal.signal(signal.SIGTERM, stop_server)

print("[START] accepting HTTP :8000", flush=True)
server.serve_forever(poll_interval=0.1)

# server_close waits for non-daemon request threads, including active /work.
server.server_close()

with counter_lock:
    remaining = active_requests
print(f"[EXIT] remaining active requests: {remaining}", flush=True)
```

**Reading the lab code closely:**

1. `/ready` returns 200 when accepting work, 503 after pre-drain/`SIGTERM`.
2. New business requests check the drain flag. The application admits no more work into processing once the state flips.
3. `active_requests` tracks running business requests; the same lock protects request registration and setting the draining state.
4. `/work` sleeps 8 seconds, writes the `work-finished` marker to the **named volume**, and returns HTTP 200.
5. `SIGUSR1` only switches to draining **without stopping the listener**; clients can observe 503.
6. `SIGTERM` switches to draining and invokes `server.shutdown()` from another thread, ending the accept loop.
7. `server.daemon_threads = False` with `server_close()` waits for running handlers instead of exiting immediately. This is a demo choice to prove draining, not a substitute for production app timeouts.
8. `protocol_version = "HTTP/1.0"` prevents unbounded HTTP/1.1 keep-alive connections. Real servers need appropriate timeout/connection-close policies.
9. If requests exceed `stop_grace_period`, Docker can still force termination. Therefore **waiting on threads indefinitely in the demo is not production-ready**; you need internal deadlines and safe task cancellation.

**Note on races:** the demo uses the same `counter_lock` for **check-and-register** and **switching to draining**. A request acquiring the lock before the flag is set counts as in-flight; a request acquiring it afterward is rejected. This does not mean every TCP connection has been drained from a gateway or that a request arriving right at `SIGUSR1` is rejected: outcome depends on the exact synchronization boundary. Production also coordinates listeners, connection draining, gateways, and background workers outside HTTP handlers.

### 7.3. File `compose.yaml`

```yaml
name: graceful-drain-lab

services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
      - work_data:/data
    ports:
      - "127.0.0.1:18080:8000"
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=1).close()"
      interval: 2s
      timeout: 2s
      retries: 2
      start_period: 5s

  client:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy

volumes:
  work_data: {}
```

Meaning:

- Service `api` runs Python directly without wrapping in `sh -c`.
- Named volume `work_data` preserves the completion marker across stops/recreates of `api`.
- Port `18080` is the **host port**; `client` on the same network connects to `api:8000`.
- `stop_grace_period: 20s` exceeds the 8-second demo request and leaves room for shutdown steps. **Does not guarantee** exiting on time if the host is overloaded or the app hangs.
- `restart: "no"` prevents auto-restarts from obscuring stopped state during the lab.
- `/ready` serves as the healthcheck; during pre-drain, health can turn unhealthy after a few probes, yet **Docker does not stop a container solely for being unhealthy**.
- `depends_on.condition: service_healthy` only makes `client` wait on **initial startup**, not automatically stop `client` if `api` becomes unhealthy.
- No database or secrets are declared because the lab focuses on request draining; their impact is analyzed in the real-world section.

### 7.4. Preflight and Startup

From inside `graceful-drain-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 api
```

Once `/ready` succeeds, `api` is reported healthy and `client` starts. If `api` starts unhealthy, inspect `app/server.py`, mount path, port, Python exceptions, and `docker inspect .State.Health` before proceeding.

From a machine with a local Docker Engine, verify:

```bash
curl http://127.0.0.1:18080/ready
```

Expected:

```text
ready
```

With a remote Engine, `127.0.0.1` in the port mapping refers to the **Docker Engine host**, not your laptop's loopback. Prefer `docker compose exec client ...` commands to test inside the lab's Docker network.

### 7.5. Send a Slow Request (Terminal A)

Open **Terminal A** in the lab directory and run:

```bash
docker compose exec client python -c "import time,urllib.request; t=time.monotonic(); print(urllib.request.urlopen('http://api:8000/work',timeout=15).read().decode().strip()); print('elapsed_seconds',round(time.monotonic()-t,1))"
```

The command waits ~8 seconds while the server processes `/work`. Expected output **after the request finishes**:

```text
work completed
elapsed_seconds 8.0
```

The seconds shown are illustrative; actual elapsed time can vary with overhead and scheduling. **Do not trigger pre-drain before Terminal A starts its request**, or the request will receive 503 instead of becoming in-flight.

### 7.6. Pre-Drain via `SIGUSR1` (Terminal B)

While Terminal A is waiting and `api` logs show `[WORK] started`, open **Terminal B** in the same directory:

```bash
docker compose logs --tail=15 api
docker compose kill -s SIGUSR1 api
```

In this lab, `SIGUSR1` is handled by the app to **enter draining while keeping the process running**. Sending `SIGUSR1` to another app that has not registered a handler can terminate it; never use this on real services unless you know the signal is supported.

Check a new readiness request from `client`:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/ready'); r=c.getresponse(); print('ready_http_status',r.status); r.read(); c.close()"
```

Expected:

```text
ready_http_status 503
```

Check a **new** business request:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/work'); r=c.getresponse(); print('new_work_http_status',r.status); r.read(); c.close()"
```

Expected:

```text
new_work_http_status 503
```

**Why not use `urllib.request.urlopen` in this step?** On a 503 response, `urllib.request` raises `HTTPError`; using `http.client` reads status 503 cleanly without treating it as a tool failure.

### 7.7. Stop the API with `SIGTERM`, Wait for In-Flight, Then Exit

In Terminal B, while Terminal A is **still processing** if timed in time:

```bash
docker compose stop -t 20 api
```

`-t 20` is the stop command's timeout limit for Docker to wait; Compose sends the configured stop signal `SIGTERM`. The program:

1. Sets/keeps `draining=true`.
2. Stops accepting new connections once `server.shutdown()` ends the accept loop.
3. Waits for the still-in-flight `/work` handler.
4. Writes the marker and sends the response if the client is still connected.
5. Prints `[EXIT] remaining active requests: 0` and exits cleanly.

If Terminal A's request finished before you ran `stop`, you can still observe the signal/exit sequence, though it **no longer proves `stop` waited on an active request**. Re-run a fresh cycle, or increase `time.sleep` **only in the lab** while raising `stop_grace_period` to match.

Check:

```bash
docker compose ps -a
docker compose logs --tail=60 api
```

Expected logs contain these markers:

```text
[WORK] started
[SIGNAL] pre-drain activated
[WORK] finished
[SIGNAL] SIGTERM: stop accepting, wait in-flight
[EXIT] remaining active requests: 0
```

**The order of `[WORK] finished` and `[SIGNAL] SIGTERM` may swap** depending on when you run `stop`. What must be demonstrated is that a request accepted before draining **is not forcibly terminated** when sufficient time exists and the app handles it properly.

### 7.8. Inspect Data After Stop

Named volume `work_data` holds the marker. Read it with a one-off container sharing the `api` service's volume without publishing host ports:

```bash
docker compose run --rm --no-deps api python -c "from pathlib import Path; print(Path('/data/last_completed.txt').read_text().strip())"
```

Expected:

```text
work-finished
```

This creates a **one-off** container from the service to read data; it does not start the long-running API again. If the marker is missing, check request logs, mount permissions, and stop timing to verify whether the request actually finished.

To start the API again with the draining flag reset in a fresh process:

```bash
docker compose up -d api
docker compose ps
```

Check again from `client`:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/ready'); r=c.getresponse(); print(r.status); r.read(); c.close()"
```

Expected output: `200`. You may need to wait for the API to start and pass its healthcheck before probing.

### 7.9. Comparing Forced Stop Behavior (Description Only)

The command:

```bash
docker compose kill api
```

sends `SIGKILL` by default. It **does not** let Python run its graceful handler, wait to flush, or write pending markers. **You do not need to run this in the lab** to understand the difference, and never run it against databases or workloads holding real data.

If an active request is forcibly terminated, the client can receive an error while the marker in the volume goes unwritten. Restarting the container after `SIGKILL` does not automatically finish the interrupted request. That is why retries/idempotency and durable job state are needed.

### 7.10. Clean Up the Lab Without Deleting Data by Mistake

```bash
docker compose down
```

`down` removes the project's containers and networks, while **preserving named volume** `work_data`. Only when you intentionally want to discard all lab markers should you consider:

```bash
docker compose down -v
```

`down -v` can remove named volumes. Never run it to "fix" timeouts, failed requests, or shutdown handlers in stacks holding real databases or volumes.

## 8. Setting a Shutdown Time Budget

A safe strategy needs both an **external deadline** and an **internal deadline**, rather than raising `stop_grace_period` indefinitely.

Suppose a service has:

- expected pre-drain propagation: 3 seconds;
- normal maximum in-flight request: 10 seconds;
- maximum flush/cleanup: 3 seconds;
- margin for scheduler/network variance: a few seconds.

You can structure a separate pre-drain phase before `docker compose stop`, then set `stop_grace_period` large enough for **post-SIGTERM drain + cleanup + buffer**. If the app began draining before `stop`, some requests may already finish before the grace period starts. These numbers are **illustrative**, not a formula for every API.

### 8.1. Distinguishing the Three "Clocks"

| Clock | When It Starts | Managed By | Effect |
|---|---|---|---|
| **Pre-drain delay** | When gateway/app is told to stop accepting new requests | Deploy tooling + gateway/app | Lets routing update and clients stop sending |
| **Application drain deadline** | When the app begins waiting for in-flight work | Application | Decides when to stop waiting, cancel work, or save state |
| **Docker stop grace** | When Docker sends the stop signal | Docker Engine/Compose | After expiry, `SIGKILL` may be sent |

If the application drain deadline is longer than stop grace, Docker may send `SIGKILL` before app cleanup finishes. If the app drain deadline is too short, legitimate requests get aborted prematurely. Size them using real latency data, message/stream lengths, and flush costs.

### 8.2. Metrics Worth Collecting

- `in_flight_requests` / active messages being processed.
- `draining` flag / timestamp when readiness flipped false.
- `new_requests_rejected` during the drain phase.
- Duration from `SIGTERM` receipt to process exit.
- Counts of completed, canceled, or handed-off requests/transactions.
- Count of Docker stops requiring `SIGKILL` (where observable via logs/exit codes).
- Client connection errors during deploy/stop.
- Time until the new instance passes readiness.

Never log request bodies, tokens, or passwords to "prove" draining. Correlation IDs, states, and counters are far safer signals.

## 9. Applying This to an API + PostgreSQL + Redis Stack

Graceful shutdown usually occurs inside a multi-service architecture. Suppose:

```text
Client → Gateway → API → PostgreSQL
                     ↘ Redis / Queue
```

A reasonable API shutdown sequence:

1. Gateway stops routing new requests to the draining API instance.
2. API sets `draining` and reports `/ready` not ready.
3. API stops pulling new messages from queues/consumers; holds claimed messages until completion or safe return.
4. API waits for in-flight requests, finishes database transactions, flushes required data, and acks messages **after** side effects succeed.
5. API closes PostgreSQL/Redis connection pools; do not shut down the DB before the API finishes active work using it.
6. API exits, and only then does deployment tooling proceed with dependent services as planned.
7. When deploying a new version, the new instance reaches readiness before receiving traffic.

### 9.1. Compose Orders Dependency Shutdown, Not Business Logic

Compose can use `depends_on` and dependency stop ordering to avoid stopping dependencies prematurely in standard scenarios; however, this **does not guarantee active transactions finished**, nor does it quiesce a queue consumer.

For databases, coordinate the order so apps close connections/commit before the DB stops. `depends_on: condition: service_healthy` serves mainly for **startup readiness**, not keeping the DB healthy through the very last request.

### 9.2. Secrets and Persistent Data During Shutdown

When the server receives `SIGTERM`:

- Do not log secret values while debugging.
- Do not delete mounted secret files before credentialed operations finish.
- Close connections using tokens/passwords per application policy.
- For data on named volumes, write/flush via application APIs and filesystem calls; named volumes **preserve data across recreates** but do not guarantee every transaction committed properly.
- If rotating credentials during a deploy, coordinate server-side rotation and client cutover; graceful shutdown does not resolve credential conflicts on its own.

**Never use `docker compose down -v` to force a DB to "reinitialize" after a failed shutdown.** That command can delete real data volumes.

### 9.3. Background Job/Queue Consumers Must Stop Claiming First

For a message-processing worker:

```text
Running:  poll → claim → work → commit/ack
Draining: stop poll → finish/rollback current work → ack/nack → close
Stopped:  no active message
```

If stopped right after claiming but before acking, the queue can redeliver the message to another worker. This is standard **at-least-once** behavior. Design idempotent handlers and matching transaction/outbox patterns; never promise zero duplicates solely because the container caught `SIGTERM`.

## 10. Design Mistakes and How to Tell Them Apart

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `docker compose stop` returns almost instantly and active requests drop | App lacks `SIGTERM` handler or does not wait for in-flight work | Add handler, drain logic, and bounded wait |
| Raised `stop_grace_period` yet still see no shutdown logs | `SIGTERM` never reached app; shell PID 1 failed to forward | Inspect `command`/`entrypoint`, use `exec`, `init` where appropriate |
| New clients keep entering while app is stopping | Draining flag missing; gateway has not drained backend | Implement readiness + intake gate; configure real upstream draining |
| `/ready` returns 503 yet clients keep sending requests | Gateway ignores readiness or updates slowly | Design pre-drain propagation, verify LB health discovery |
| Clients see 503 during pre-drain | App rejects new requests as designed, but no backup upstream exists | Add redundant instances/gateway if continuity is needed; client retries |
| Slow requests cut off at almost exactly 10 seconds | Docker default grace expired | Configure `stop_grace_period` and internal drain budget |
| Requests never finish; stop waits until `SIGKILL` | Long-poll/stream/lock or hung handler | Enforce stream deadlines, cancellation, and safe rollback |
| Container `unhealthy` yet still running | Healthcheck does not trigger restart by default | Check `docker inspect .State.Health`; do not confuse with `SIGTERM` |
| `restart: always` restarts container after exit | Process exited and Engine restarted per policy | Separate restart policy from readiness/draining |
| Running `docker compose kill api` drops requests | Default `SIGKILL` skips cleanup | Use normal `stop` and proper handlers |
| DB errors after API restarts during deploy | DB closed too early or uncommitted/unflushed writes | Order shutdown and transactions, check logs |
| Worker duplicates message on version rollout | Claimed message remained unacked and was redelivered | Idempotency, ack after commit, checkpoints, and retries |
| HTTP healthcheck stays ready while draining | Readiness endpoint ignores drain flag or container has stale code | Fix app/healthcheck and recreate container from updated config |
| Laptop cannot reach port 18080 on a remote Engine | `127.0.0.1` belongs to the remote Docker Engine host | Check Docker context; use proper network/tunnel |

### 10.1. Non-Destructive Investigation Commands

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 api
```

To check the stop signal/timeout of the **current container**:

```bash
docker inspect <container-id> --format '{{json .Config.StopSignal}}'
docker inspect <container-id> --format '{{json .HostConfig.StopTimeout}}'
```

`<container-id>` is a placeholder; substitute the real ID from `docker compose ps -q api`. Metadata reflects part of container creation config; **it does not prove the app has a handler or waits on requests**.

Inspect PID 1 and the process tree when the image provides suitable tools:

```bash
docker compose exec api ps -o pid,ppid,args
```

`ps` is missing on some minimal images; if absent, check the Dockerfile and approved Engine inspection tools. Do not manually install packages into production containers just to debug and forget to record or revert the change.

### 10.2. Verify Shutdown Beyond Exit Code

Exit code 0 is a useful signal, but proving proper drain requires checking:

- No **new** requests were accepted after the drain gate took effect.
- **In-flight** requests completed or canceled per documented policy.
- Enough margin remained before `SIGKILL`.
- Data/transactions remained consistent and clients received valid responses or retry paths.
- The gateway drained the old instance and routed normally to the new instance.
- No leaked connections, locks, file descriptors, or unacked messages remained.

## 11. Limitations You Should Not Overpromise

### 11.1. One Compose Container Does Not Equal Zero-Downtime Deployment

If only **a single API instance** publishes `127.0.0.1:18080`, once it stops there is no backend left on that port. Even if old requests finish cleanly, new requests will hit 503 or connection refused. **Graceful shutdown protects accepted work; it does not automatically guarantee continuous availability.**

For low-disruption deployments, you need multiple orchestrated instances, a gateway actively tracking readiness, proper routing policies, connection draining, and a controlled cutover. Compose excels at running multi-container stacks, yet it is not a full zero-downtime orchestrator.

### 11.2. Handlers Cannot Rescue Transactions After `SIGKILL`

Once Docker sends `SIGKILL`, application cleanup code stops executing. What protects data is durability design: database WAL/transactions, write-ahead logs, idempotency keys, retries/replays, and checkpoints. A named volume alone does not ensure business logic completed or clients got responses.

### 11.3. Test in the Target Environment

POSIX signals and `SIGUSR1` in this lab rely on Linux containers. Behavior on Windows containers or specialized runtimes can differ. With Docker Desktop or remote hosts, host ports, networking, and filesystems differ from native Linux. Never copy a lab script straight to production without evaluating concurrency, timeouts, and security.

## 12. Checklist Before Deploying or Stopping a Service

1. **Where do new requests arrive?** HTTP listener, gateway, queue consumer, or scheduler?
2. **Is there a pre-drain mechanism?** Internal flag, readiness 503, upstream removal, and propagation wait.
3. **Does the app gate new work itself?** Do not rely solely on the load balancer.
4. **Does it count and wait on in-flight work?** With bounded timeouts/cancellation/rollback and race protection.
5. **Do signals reach the right process?** Exec form, PID 1, `init`, and signal handler.
6. **Is `stop_signal` right?** Default `SIGTERM` or a specific signal supported by the app.
7. **Is `stop_grace_period` sufficient?** Sized to real latency, cleanup, and safety buffer.
8. **Are there long-lived connections/streams?** Enforce deadlines, close notices, and valid retries.
9. **Do healthchecks/readiness reflect drain?** Avoid reporting healthy after stopping intake.
10. **Are data, secrets, and queues closed safely?** Flush, commit/rollback, ack/nack, checkpoint.
11. **Did you test slow requests concurrently with stop?** Inspect logs, responses, durable data, and exit code.
12. **Is a new instance ready to serve traffic?** Single-instance Compose does not eliminate downtime.
13. **Are destructive commands avoided?** Avoid `down -v` or `kill` unless truly necessary.

## 13. Self-Check Exercises

### Question 1 — Why Block New Requests First?

An API has one 8-second request in flight. When `SIGTERM` arrives, the server keeps accepting a new request every second and waits for "all requests to finish." What happens?

**Answer:** The in-flight count may never reach 0 before the deadline because new requests keep arriving. You must **stop intake** first, then wait for already-accepted work to finish.

### Question 2 — Does Readiness 503 Make Compose Stop Routing?

The API flips `/ready` to 503. Does Compose automatically remove the service from an external proxy or close the host port?

**Answer:** Not automatically. Compose healthchecks only report status; a real gateway/service discovery must consume readiness, or the app itself must reject requests / close its listener.

### Question 3 — Why Is `stop_grace_period` Insufficient?

Compose sets `stop_grace_period: 45s`, but the app is a child of a shell PID 1 that does not forward `SIGTERM`. Does waiting 45 seconds guarantee requests finish?

**Answer:** No. The app may never receive the signal and never start draining. Fix `entrypoint`/`command` with `exec` or proper signal forwarding, then verify the handler.

### Question 4 — How Does `SIGTERM` Differ from `SIGKILL`?

Compare `docker compose stop api` with `docker compose kill api`.

**Answer:** `stop` sends the stop signal (default `SIGTERM`) and waits before forcing termination; `kill` sends `SIGKILL` immediately by default, giving cleanup handlers no chance to run.

### Question 5 — Should In-Flight Requests Be Allowed to Finish?

The app marked `draining` and returns 503 on `/ready`. A `/work` request accepted before drain still has 6 seconds left. Should it be canceled immediately just because readiness is 503?

**Answer:** Not necessarily. A core goal of draining is **letting in-flight work complete** within the deadline. If it exceeds the deadline, cancel/roll back safely per policy.

### Question 6 — Healthchecks and Restart Policies

A container turns `unhealthy` while PID 1 keeps running. Does `restart: unless-stopped` restart it automatically solely for being unhealthy?

**Answer:** No in standard Docker Engine/Compose. Restart policies govern container exits and certain Engine events; healthchecks only update health status.

### Question 7 — How Do Gateways Help?

When replacing one API instance behind a load balancer in a multi-instance setup, why pre-drain before `SIGTERM`?

**Answer:** To give the gateway time to stop routing new requests to the stopping instance. If `SIGTERM` hits immediately, the gateway may still route traffic to a stopping backend, causing connection refused/503s. The app still needs its own intake gate as a final safeguard.

### Question 8 — Database Commit Followed by Client Timeout

A request commits to the DB successfully, yet Docker sends `SIGKILL` before the HTTP response finishes sending. The client retries and creates a duplicate order. Did graceful shutdown alone prevent duplicates?

**Answer:** No. You need **idempotency keys**, transactions/outbox, or deduplication; merely raising the grace period does not create an exactly-once guarantee.

### Question 9 — Named Volume Persists Yet Request Is Lost?

The lab writes `/data/last_completed.txt` to a named volume. If the container receives `SIGKILL` before writing the marker, will `down` followed by `up` create the marker?

**Answer:** No. Named volumes keep **only what was actually written**, and do not automatically complete interrupted requests. Business-level retries or recovery are required.

### Question 10 — Should You Raise `stop_grace_period` Indefinitely?

A WebSocket session can last 2 hours. Is setting `stop_grace_period: 2h` the best way to shut down cleanly?

**Answer:** Usually not a good choice. Instead design session close notices, reconnect/resume, deadlines, and state checkpoints; multi-hour waits hinder deployments and do not solve crash recovery.

---

## References

- [Docker Docs — Compose container specification: stop_signal, stop_grace_period, and init](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — docker compose stop and the --timeout option](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose kill](https://docs.docker.com/reference/cli/docker/compose/kill/)
- [Docker Docs — Docker container stop, SIGTERM, and SIGKILL](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Docs — Compose healthcheck and depends_on](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Dockerfile STOPSIGNAL and exec/shell form](https://docs.docker.com/reference/dockerfile/)
- [Python Docs — socketserver: shutdown, daemon_threads, block_on_close](https://docs.python.org/3/library/socketserver.html)
- [Python Docs — signal handlers](https://docs.python.org/3/library/signal.html)

**Takeaway:** Proper graceful shutdown starts with **entering draining, reporting not-ready, and rejecting new requests**, and only then **waiting for in-flight work, flushing/committing/rolling back, and exiting within `stop_grace_period`**. Docker Compose sends the stop signal, but does not write application logic, orchestrate load balancers, or guarantee zero-downtime. When deploying, verify signals reach PID 1, test slow requests concurrently with `docker compose stop`, protect named volumes, and add timeouts/idempotency to minimize data loss when clean stops fail.
