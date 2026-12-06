# Understanding the Role of PID 1 and How Processes Receive Signals in a Container

In the **Processes and Graceful Shutdown** chapter of the **DEVOPS_DOCKER_COMPOSE** module, you need to know not only how `docker compose up -d` brings multiple services to a running state, but also **what happens to an application when a container is stopped, restarted, or recreated**. If a process does not receive or handle stop signals properly, APIs can cut off requests mid-flight, workers can abandon tasks, buffers may go unflushed, and updates can stall until Docker is forced to terminate the container.

At the core of this issue is **PID 1 in the container**: the process assigned ID 1 inside the container's PID namespace, which receives stop signals from Docker and also carries special responsibility for managing child processes if it acts as init. This lesson focuses on how signals reach PID 1, the difference between **exec form and a shell wrapper**, and how to design **graceful shutdown** using `stop_signal`, `stop_grace_period`, and, when needed, `init: true` in Compose.

After this lesson, you will be able to:

- Explain **what PID 1 is** inside a container and why its signal-handling behavior differs from a regular process.
- Distinguish `SIGTERM` (an opportunity to clean up) from `SIGKILL` (forced termination, cannot be caught).
- Use `exec` so the application process receives signals directly, avoiding shell wrappers that drop signals.
- Understand the role of a **tiny init** when declaring `init: true` and the **zombie process** problem.
- Practice stopping a Node.js HTTP server while it is handling a request and observe the drain time.
- Choose an appropriate stop timeout, diagnose logs/exit codes, and protect volumes, secrets, and dependent services in a stack.

## 1. What Is PID 1 in a Container?

Linux assigns a **PID** (Process ID) to every process. A container using a PID namespace typically has one process visible as **PID 1 inside that namespace**. This is usually the main process started by Docker from the image/Compose; with `init: true`, a tiny init can hold PID 1 while the application runs under another PID.

Here are two examples:

```mermaid
flowchart LR
    subgraph A["Container A: running the application directly"]
        APP["PID 1: node server.js"]
        CHILD["Other PID: child process if any"]
        APP --> CHILD
    end
    subgraph B["Container B: init: true"]
        INIT["PID 1: tiny init"]
        APP2["PID 2 or another PID: application"]
        CHILD2["Child process"]
        INIT --> APP2
        APP2 --> CHILD2
    end
    D["Docker stop"] -->|"Signal to PID 1"| APP
    D -->|"Signal to PID 1"| INIT
    INIT -->|"Forward signal"| APP2
```

**The PID inside a container is not necessarily equal to the PID seen on the Docker host.** The same process can have different PIDs when viewed from different namespaces. Therefore, running `docker compose top SERVICE` to view processes from the host will not necessarily display `1`; you need to inspect `ps` or `/proc/1` **inside the container** when determining PID 1 of the namespace.

### Why Is PID 1 Special?

In Linux, PID 1 is the init process of a PID namespace and has several special semantics:

1. **Receives lifecycle control signals from Docker.** Under normal shutdown, Docker sends the configured stop signal to the container's main process/PID 1, rather than directly sending it to every child process.
2. **Default signal rules differ.** On Linux, a process in the init position may not be terminated by certain signals whose default action is termination if it has not installed a corresponding handler. Therefore, you should not rely on the assumption that "SIGTERM will definitely kill PID 1 even if the application does not handle the signal."
3. **Reaps terminated child processes.** When a child process exits, its parent must call `wait`/`waitpid` to collect its exit status. Init in a PID namespace also needs to handle orphaned processes that get adopted and prevent **zombies** from accumulating.

Point 2 does not mean **PID 1 is immune to all signals**: `SIGKILL` still forcibly terminates it, and processes with an appropriate handler can handle `SIGTERM`. This lesson focuses on intentional design rather than relying on default signal luck.

## 2. In What Order Does Docker Stop a Container?

In a normal workflow such as `docker compose stop web`, Docker does not begin by cutting power to the process. Instead, it gives the application a **graceful shutdown window**:

1. Compose/Engine requests stopping the service/container.
2. Docker sends the **stop signal** to the container's main process, usually `SIGTERM` unless the image or service configures another signal.
3. The application or tiny init handles/forwards the signal: stops accepting new requests, finishes in-flight tasks, flushes data, and closes resources if programmed appropriately.
4. Docker waits for the **grace period**. If the process has still not exited when the timeout expires, the Engine may send **`SIGKILL`** to force termination.
5. The container exits; `stop` keeps the container object so it can be `start`ed again, whereas `down` goes on to remove containers and networks belonging to the project.

```mermaid
sequenceDiagram
    participant CLI as docker compose stop
    participant Engine as Docker Engine
    participant PID1 as PID 1 / init
    participant App as Application or request
    CLI->>Engine: Request container stop
    Engine->>PID1: SIGTERM (or stop_signal)
    PID1->>App: Handle or forward signal
    App->>App: Stop accepting new work, drain, flush, close
    alt Exits within grace period
        App-->>Engine: Main process exits
        Engine-->>CLI: Stop complete
    else Timeout exceeded
        Engine->>PID1: SIGKILL
        Engine-->>CLI: Container forcibly terminated
    end
```

**`SIGTERM` is not a guarantee that cleanup will complete.** It is only a signal giving the application an opportunity to handle shutdown. If the application has no handler, ignores the signal, gets stuck, or drains longer than the timeout, it can still be forcibly terminated.

### Comparing Common Signals

| Signal | Common Purpose | Key Takeaways |
|---|---|---|
| `SIGTERM` | Requests the process to terminate; the application can catch it to clean up. | Usually the default stop signal, but requires proper handler/forwarding. |
| `SIGINT` | Interrupt signal, commonly associated with Ctrl+C in a terminal. | Applications may handle it similarly to SIGTERM; delivery path and context differ. |
| `SIGHUP` | May be used by applications to reload configuration or for another purpose. | Meaning is application-defined; not all images use it for reload. |
| `SIGKILL` | Forces immediate process termination. | **Cannot be caught, blocked, or cleaned up in a handler**; do not use as the default shutdown signal. |

Some images have a Dockerfile `STOPSIGNAL` instruction that selects a different signal. Compose lets you override it with `stop_signal`; understand which signals the application process supports before changing it.

## 3. Exec Form and Shell Wrappers Determine Who Receives Signals

This is the most common source of bugs when an application is "not graceful" inside a container.

### 3.1. Running the Process Directly — The Preferred Approach

In a Dockerfile, exec form:

```dockerfile
ENTRYPOINT ["node", "server.js"]
```

Or directly in Compose:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint: ["node", "server.js"]
```

Without an external init process added, `node` becomes **PID 1 in the container**. Docker sends the stop signal directly to Node; if the code has a `SIGTERM` handler, the application can close the HTTP server and wait for in-flight requests.

**Note:** Dockerfile `ENTRYPOINT`/`CMD` and Compose `entrypoint`/`command` interact with one another. Compose `entrypoint` can override the image's entrypoint. Do not guess PID 1 solely from the image name; inspect the process tree and the effective configuration.

### 3.2. Shell Wrapper Without `exec` — A Risk

An example you should not use by default:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint:
      - /bin/sh
      - -c
      - "node server.js & wait"
```

This configuration intentionally makes **the shell PID 1**, runs Node as a child process, and waits for it. When Docker sends `SIGTERM`, the signal arrives at **shell PID 1**. The shell does not necessarily forward that signal to Node; as a result, Node may fail to run its handler, the child process may stay alive until the container is forcibly killed, or shutdown behavior may be unexpected.

You should not claim that every shell script breaks forwarding: behavior depends on the shell, script, `trap`, how children are launched, and the platform. However, **a wrapper that does not handle signals properly is a real risk**, especially when script authors simply invoke `sh -c` without knowing who holds PID 1.

### 3.3. Using `exec` to Replace the Shell with the Application

If you need a shell to prepare variables or check a few conditions before running the application, use `exec`:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint:
      - /bin/sh
      - -c
      - "exec node server.js"
```

`exec` **replaces the current shell process with Node** without keeping a parent shell layer above the application process. If the shell was previously PID 1, Node takes over PID 1 and receives stop signals directly.

If a script must launch **multiple children** and coordinate stopping them, simply adding `exec` in one place is not enough; you need explicit signal forwarding, `trap`, `wait`, and cleanup logic, or an appropriate process supervisor.

### 3.4. Do Not Equate a String Compose `command` with Dockerfile Shell Form

In a Dockerfile, `CMD node server.js` or `ENTRYPOINT node server.js` in shell form runs via a shell. However, with a **string Compose `command`**, you should not assume Compose automatically wraps it in `/bin/sh -c` like Dockerfile shell form; if you need shell features (pipes, redirects, variable expansion), invoke the shell explicitly:

```yaml
command: ["/bin/sh", "-c", "exec node server.js"]
```

When an application has its own entrypoint, you also need to consider how `command` is passed to the entrypoint. The safe rule is to verify the running process rather than inferring from YAML looking like a shell command.

## 4. When Is `init: true` Needed?

A main application may catch `SIGTERM` itself yet **handle child processes or zombies poorly**. On Linux systems, a child process whose parent has not collected its exit status after it terminates can appear in the **zombie** state. If an orphaned child process is adopted by PID 1 and PID 1 does not reap it, zombies can persist.

Compose supports:

```yaml
services:
  worker:
    image: node:22-alpine
    init: true
    entrypoint: ["node", "worker.js"]
```

With `init: true`, Docker runs a **tiny init** as PID 1; the Node application becomes a child process. The tiny init is responsible for **forwarding appropriate signals** to the application process and **reaping terminated child processes** in the scenarios it manages.

```mermaid
flowchart TB
    E["Docker Engine: stop signal"] --> I["PID 1: tiny init"]
    I -->|"forward signal"| A["Node app, PID other than 1"]
    A --> B["Child processes spawned by app"]
    B -.->|"On exit: status must be reaped"| A
    I -->|"Reap eligible children/orphans"| Z["Prevent zombie accumulation"]
```

**`init: true` does not make an application graceful by itself.** It only provides an init/forwarding/reaping layer. If the app lacks a handler, does not stop accepting new work, or cannot flush data within the timeout, tiny init cannot write business logic on its behalf. If the program actively manages multiple children, you still need to check who is responsible for stopping each child and waiting on them.

### Distinguishing the Three Models

| Model | PID 1 in Container | Where Does Stop Signal Go First? | Things to Watch |
|---|---|---|---|
| `entrypoint: ["node","server.js"]`, no init | Node | Directly to Node | App must handle SIGTERM; app/supervisor is responsible for its children. |
| `entrypoint: ["/bin/sh","-c","node server.js & wait"]` | Shell | Shell | Shell may not forward; Node may not receive SIGTERM. |
| `init: true` and Node entrypoint | Tiny init | Tiny init, then forwarded to Node | Tiny init helps with reaping/forwarding; Node must still shut down gracefully. |

Do not blindly add init to every service without checking actual runtime behavior: many images already include their own entrypoint/supervisor, and the interaction between two supervision layers must be clearly understood.

## 5. Lab: HTTP Server Receiving `SIGTERM` and Draining Requests

We will build a stack containing:

- **`web`**: A Node.js HTTP server with `SIGTERM`/`SIGINT` handlers and a `/slow` endpoint that intentionally responds after 7 seconds to observe graceful shutdown.
- **`cache`**: Redis persisting AOF to a named volume with a healthcheck; used to distinguish process shutdown from data persistence.
- **`probe`**: A background Alpine container on the same network as `web` to test HTTP using the service name.
- **`app_net`**: An internal Compose network; `web` also publishes a port only on host loopback.

The lab uses a **read-only bind mount** to supply server code to the container to avoid creating a Dockerfile for the example. This is convenient for dev/test; for production packaging, build the code into the image according to your versioning workflow.

### 5.1. Create `server.js`

Create the structure:

```text
pid1-lab/
├── compose.yaml
└── app/
    └── server.js
```

Contents of `app/server.js`:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || 3000);
let stopping = false;
let active = 0;

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(stopping ? 503 : 200, { "Content-Type": "text/plain" });
    res.end(stopping ? "stopping\n" : "ok\n");
    return;
  }

  if (stopping) {
    res.writeHead(503, { "Content-Type": "text/plain" });
    res.end("shutting down\n");
    return;
  }

  active += 1;
  res.on("finish", () => {
    active -= 1;
    console.log("[request] finished; active=" + active);
  });

  if (req.url === "/slow") {
    setTimeout(() => {
      res.writeHead(200, { "Content-Type": "text/plain" });
      res.end("slow request complete\n");
    }, 7000);
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("hello from node\n");
});

server.listen(port, "0.0.0.0", () => {
  console.log("[startup] pid=" + process.pid + "; port=" + port);
});

function gracefulShutdown(signal) {
  if (stopping) return;
  stopping = true;
  console.log("[shutdown] received " + signal + "; active=" + active);
  server.close((err) => {
    if (err) {
      console.error("[shutdown] close failed:", err);
      process.exitCode = 1;
      return;
    }
    console.log("[shutdown] HTTP server closed after draining");
    process.exitCode = 0;
  });

  setTimeout(() => {
    console.error("[shutdown] application deadline exceeded");
    process.exit(1);
  }, 12000).unref();
}

process.on("SIGTERM", () => gracefulShutdown("SIGTERM"));
process.on("SIGINT", () => gracefulShutdown("SIGINT"));
```

**How it works:**

1. When the server starts, Node prints its PID for inspection. With the direct entrypoint configuration below and no tiny init, the number inside the namespace is usually **1**.
2. `GET /health` returns 200 while the server is accepting traffic and 503 once shutdown has begun.
3. `GET /slow` holds a request for about **7 seconds** before returning 200.
4. When `SIGTERM` arrives, the handler sets the `stopping` flag to reject new work, then calls `server.close(...)`. Its callback runs once the server has no remaining connections/requests to close under Node's HTTP server semantics.
5. The **12-second** watchdog is an application-level deadline: if draining does not finish, the application exits with an error. This is separate from Docker's `stop_grace_period`.
6. `res.on("finish")` is used to log completed requests in the lab. Real systems must also track aborted connections, timeouts, and per-request IDs; a simple counter is not a comprehensive monitoring system.

This code uses no real data, database passwords, or tokens. For business requests that write data, graceful shutdown must also handle transactions, queue flushing, locks, checkpoints, and technology-specific idempotency.

### 5.2. Define `compose.yaml`

```yaml
name: pid1-lab

services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint: ["node", "server.js"]
    environment:
      PORT: "3000"
      CACHE_HOST: cache
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8097:3000"
    stop_signal: SIGTERM
    stop_grace_period: 15s
    healthcheck:
      test: ["CMD", "node", "-e", "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"]
      interval: 5s
      timeout: 3s
      retries: 8
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 8
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 60; done"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

Key fields:

| Field | Meaning |
|---|---|
| `entrypoint: ["node", "server.js"]` | Invokes Node directly, avoiding an unnecessary shell wrapper. With `init` disabled, Node is PID 1 inside the container. |
| `stop_signal: SIGTERM` | Explicitly specifies the signal Compose/Docker sends when stopping the container. |
| `stop_grace_period: 15s` | Gives Node up to ~15 seconds to clean up after the stop signal before forced termination. |
| `12s` watchdog in code | The app caps its own drain time **shorter than** Docker's grace period, logging an error and exiting cleanly if stuck. |
| `healthcheck` on `web` | Separate Node process checking `/health`; does not use host port 8097 for internal healthchecks. |
| `depends_on: service_healthy` on `probe` | Ensures `probe` starts only after `web` is healthy at startup; does not manage shutdown or later reconnection. |
| `redis_data:/data` | Named volume storing Redis data, decoupled from the container lifecycle. |
| `CACHE_HOST: cache` | Demonstrates referencing a service name on a Docker network; the sample server **does not connect to Redis yet**. |
| Read-only `./app:/app` bind | Mounts source code from the host without writing code into the container; not a persistent data volume. |

The Redis configuration does not publish a port and is intended for an **isolated lab environment**. For real applications, you must add authentication, secrets, and access restrictions; never expose Redis to the Internet just to test signals.

### 5.3. Run the Stack and Inspect Processes

Inside the `pid1-lab` directory:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
docker compose logs --tail=30 web
```

Wait for `web` to report healthy, then test HTTP from the **Docker host**:

```bash
curl -i http://127.0.0.1:8097/
curl -i http://127.0.0.1:8097/health
```

From the **`probe` container** on the Compose network:

```bash
docker compose exec probe wget -qO- http://web:3000/
```

Port `8097` is the host port, while port `3000` is the container port. The Compose network uses the service name `web`; **do not hard-code container IPs**.

Inspect PIDs:

```bash
docker compose exec web ps
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose top web
```

When `init: true` is not enabled, `/proc/1/comm` is typically `node`. `docker compose top` shows the process list from the host side, where the displayed PIDs may differ from the container's PID namespace. Do not confuse the PID of the `docker compose exec` command itself (a new process) with PID 1.

### 5.4. Verify Graceful Shutdown with an In-Flight Request

Open **two terminals** in the same lab directory.

In **Terminal A**, call the slow-responding endpoint:

```bash
curl -v http://127.0.0.1:8097/slow
```

While `curl` is waiting for roughly 7 seconds, immediately switch to **Terminal B**:

```bash
docker compose stop web
```

If timed fast enough, the expected sequence is:

1. Docker sends `SIGTERM` to **Node PID 1**.
2. Node logs `[shutdown] received SIGTERM; active=1` (the `active` count may differ if the request had not arrived yet or had already finished).
3. Node stops accepting new requests and waits for the `/slow` request to complete.
4. Terminal A receives `slow request complete` if draining finishes within the grace period and the connection is not dropped by another actor.
5. Logs show `[shutdown] HTTP server closed after draining`; the container transitions to exited.

Check the logs:

```bash
docker compose logs --timestamps --tail=100 web
docker compose ps --all
```

Because this experiment is timing-sensitive, **it is not guaranteed** that every attempt shows `active=1` or succeeds for `curl`: if you run `stop` too late, the request has already finished; if too early, the request has not reached the handler. Repeat with `docker compose start web` and wait for HTTP health if needed.

If the process continues running past `15s`, Docker may send `SIGKILL`. At that point the application can no longer clean up or write logs inside its handler; in-flight requests may fail. That is why grace periods must be chosen based on real workload duration.

### 5.5. Restart and Confirm Healthcheck

After `docker compose stop web`:

```bash
docker compose start web
docker compose ps --all
docker compose logs --tail=50 web
```

`start` restarts the **existing container** with the configuration created previously. If you edited `compose.yaml` (changing mounts, entrypoint, environment variables, or grace period), run `docker compose up -d` so Compose reconciles and recreates the container when needed; `restart` or `start` does not replace applying a new configuration.

## 6. Experiment Comparing Shell Wrapper and `exec`

You can modify **only the `web` service entrypoint** in `compose.yaml` to observe how signal delivery changes.

### Case A — Shell Wrapper Holding PID 1

```yaml
services:
  web:
    # Keep the remaining fields from the lab.
    entrypoint: ["/bin/sh", "-c", "node server.js & wait"]
```

The snippet above is **only the changed part**, not a complete Compose file. After editing and applying in the lab environment:

```bash
docker compose up -d --force-recreate web
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose exec web ps
```

PID 1 is now usually `sh`, while Node is a child process. When you run `docker compose stop web`, the signal is sent to the shell. **This shell script has no explicit forwarding logic** to pass `SIGTERM` to Node; shutdown behavior may differ from running Node directly. Do not generalize one result into an absolute rule for all shells; the goal is to **identify who holds PID 1 and who receives the signal**.

Do not run this experiment against a database containing important data or a worker executing real jobs.

### Case B — Using `exec` to Replace the Shell

Change to:

```yaml
services:
  web:
    # Keep the remaining fields from the lab.
    entrypoint: ["/bin/sh", "-c", "exec node server.js"]
```

Reapply:

```bash
docker compose up -d --force-recreate web
docker compose exec web sh -c 'cat /proc/1/comm'
```

Even though `/bin/sh -c` starts first, `exec` replaces the shell with Node, so Node is once again typically PID 1 and receives `SIGTERM` directly. This is a core technique when writing entrypoint scripts: **end the script with `exec "$@"` or `exec` the main application** if the shell does not need to stay alive to supervise child processes.

### Case C — Enabling Tiny Init

Restore the direct entrypoint and add `init: true`:

```yaml
services:
  web:
    # Keep the remaining fields from the lab.
    init: true
    entrypoint: ["node", "server.js"]
```

After `docker compose up -d --force-recreate web`, `/proc/1/comm` is typically the tiny init process name instead of `node`; Node is a child managed by init. Tiny init receives the stop signal from Docker and forwards it to Node. Node still needs its handler to drain requests.

**Important distinction:** With `init: true`, the statement "Node must be PID 1 to shut down properly" is no longer accurate. What matters is that **the signal reaches the application**, the app has an appropriate handler, and children are reaped. Tiny init can handle forwarding and reaping.

## 7. `stop_signal`, `stop_grace_period`, and Lifecycle Commands

### `stop_signal`

```yaml
services:
  worker:
    image: alpine:3.20
    stop_signal: SIGTERM
```

This field configures the **stop signal** Docker sends to the container during a normal shutdown. Many images default to `SIGTERM`, though a Dockerfile may declare another `STOPSIGNAL`; Compose `stop_signal` lets you set it per service.

**Do not switch to `SIGKILL` to fix an app that "stops slowly"** if cleanup is still needed. `SIGKILL` bypasses handlers, prevents flushing, and can corrupt data write consistency.

### `stop_grace_period`

```yaml
services:
  worker:
    image: alpine:3.20
    stop_grace_period: 30s
```

`stop_grace_period` is the allowed duration from sending the stop signal until Docker forcibly terminates a still-running process. In many Docker Compose setups, the default is typically around **10 seconds** if unspecified; if draining takes a specific amount of time, declare it explicitly and test in the target environment.

Durations can use seconds/minutes such as `15s` or `1m30s` per Compose syntax. Avoid setting an extremely long grace period without an application-level deadline: when an app deadlocks, deployments and teardowns will be delayed.

### Comparing Operations

| Operation | How the Application Is Stopped | Common Impact |
|---|---|---|
| `docker compose stop web` | Sends stop signal, waits for grace period, then forcibly terminates if needed. | Container remains and can be `start`ed again. |
| `docker compose restart web` | Stops and restarts the existing container. | Can interrupt requests; does not guarantee applying new Compose config. |
| `docker compose down` | Stops containers cleanly, then removes Compose-managed containers/networks. | Named volumes are normally preserved unless `--volumes` is passed. |
| `docker compose up -d --force-recreate web` | When replacing a container, stops the old one before creating the new one. | Signal/graceful shutdown must be considered to avoid dropping requests. |
| `docker compose kill web` | Sends a kill signal to the container (usually `SIGKILL` by default). | **Not graceful shutdown** by default; use only when forced termination is genuinely required. |

`docker compose stop` has a per-invocation timeout option on supported CLIs (see `docker compose stop --help`). In CI, if you pass a timeout different from the service's `stop_grace_period`, understand command precedence and do not assume the two values are always identical.

**A grace period does not guarantee zero data loss.** It only provides time for the application to proactively complete steps such as closing the HTTP listener, flushing queues, committing/rolling back transactions, closing connections, and releasing locks.

## 8. `SIGTERM` Differs from Healthchecks and Restart Policies

A service can have both a healthcheck and a restart policy, yet each mechanism answers a different question:

| Mechanism | Question It Solves | Limitation |
|---|---|---|
| `healthcheck` | Does the app pass the defined technical check? | Does not automatically send SIGTERM or restart when turning unhealthy. |
| `depends_on: condition: service_healthy` | Should the dependent service wait for the dependency to become healthy at startup? | Does not control draining or recovery after startup. |
| `restart: unless-stopped` | Should the Engine automatically restart the container when the main process exits per policy? | Does not automatically restart solely because a healthcheck reports unhealthy. |
| `stop_signal` | Which signal does Docker send when stopping the service? | Does not install a handler in application code. |
| `stop_grace_period` | How long does the Engine wait before forcing termination? | Does not finish tasks or keep transactions consistent by itself. |
| `init: true` | Should a tiny init forward signals and reap child processes? | Does not write graceful shutdown logic for the application. |

If a healthcheck fails because the app is missing a secret, lacks volume permissions, or cannot connect to the database, the fix is neither increasing the stop timeout nor changing `SIGTERM` to `SIGKILL`. You need to diagnose the actual runtime root cause.

### Shutdown Order Between Dependent Services

When service `api` depends on `db` via `depends_on`, Compose generally starts `db` before `api` and stops/removes `api` before `db` along the dependency graph. This gives the API an opportunity to finish tasks while the DB is still alive.

However, this is **not** a guarantee that every system external to Docker, every socket, or every business request will stay available throughout shutdown. An application must still implement graceful draining, timeouts, and disconnect handling.

## 9. Redis, Volumes, and Data Persistence on Container Stop

In the `pid1-lab` stack, Redis has the named volume `redis_data` and AOF enabled. You can write:

```bash
docker compose exec cache redis-cli SET lesson:pid1 retained
docker compose exec cache redis-cli GET lesson:pid1
```

Then stop only Redis and start it again:

```bash
docker compose stop cache
docker compose start cache
docker compose exec cache redis-cli GET lesson:pid1
```

When Redis handles the normal stop signal and AOF writes and the volume work properly, the data is usually preserved. Similarly, `docker compose down` does not remove named volumes by default; after `up -d`, Redis can read the data back from the volume.

**Do not use `docker compose kill cache` or `down --volumes` as routine cleanup.** Forced termination can interrupt an in-progress write, while `--volumes` can delete persistent data. Real systems also require backups, recovery, transaction management, and restore testing — graceful shutdown does not replace those guarantees.

### Security and Secrets During Shutdown

In a multi-container stack, a process may need credentials to flush data to a database or message broker. Those credentials should be managed via appropriate secrets/configs and must not be printed in `SIGTERM` handler logs. When logging shutdown, prefer recording timestamps, signal type, active request/task counts, and error codes **without sensitive payloads**.

If a worker must commit tasks to an external system, consider what happens if credentials are rotated or a dependency disconnects during shutdown. The grace period is only a time window, not a guarantee that external systems remain available.

## 10. Diagnosing Slow or Ungraceful Container Shutdown

### Basic Command Set

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 web
docker compose exec web ps
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose top web
```

**If the container has already stopped**, `docker compose exec web` cannot run. In that case, use `docker compose ps --all`, `logs web`, and inspect the `entrypoint`/`command` configuration; do not use an exec error on an exited container to conclude that application shutdown failed.

For a running container, `/proc/1/comm` shows the PID 1 process name; it does not replace viewing the full command line and process tree. For applications with children, `ps` can reveal parent-child relationships; output formats can vary across Alpine, Debian, and Docker Desktop.

### Symptom Analysis Table

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `docker compose stop` waits for the full grace period | PID 1 does not handle signals, wrapper does not forward, process is hung, or drain is slow. | Check `/proc/1`, entrypoint, and `SIGTERM` logs; measure actual request/task duration. |
| No `received SIGTERM` log from Node | Signal reached shell/tiny init improperly or app lacks a handler. | Inspect process tree, `entrypoint` and `init` settings; test direct exec in lab. |
| `/slow` request is cut off mid-flight | Grace period too short, app does not drain, or client/proxy timeout. | Compare request duration, app watchdog, stop grace, and proxy/client timeouts. |
| Service turns `unhealthy` during shutdown | Healthcheck keeps running while app no longer serves new requests. | Distinguish intentional shutdown from runtime failure; design readiness appropriately. |
| PID 1 is `sh` despite expecting direct Node execution | Entrypoint/script still has a shell wrapper. | Use exec form/`exec` or an init/supervisor with explicit forwarding. |
| Many `<defunct>` processes | Children exited without being reaped by parent/init. | Check child reaping in the app and consider `init: true`. |
| Ran `restart` but new entrypoint did not take effect | Old container was restarted without recreating from new YAML. | Run `docker compose up -d` to apply updated configuration. |
| Redis loses data after cleanup | Volume deleted, wrong mount, AOF unconfigured, or write incomplete. | Check `volumes`, `down --volumes`, persistence settings, and backups. |
| Service keeps restarting repeatedly | Process exits on error or restart policy triggers, not necessarily healthcheck. | Check exit code, startup/shutdown logs, and restart policy. |

### Distinguishing Exit Codes and Signals

When a process is terminated by a signal, some shells/tools represent the status using the convention **128 + signal number** (for example, 143 for SIGTERM, 137 for SIGKILL). This is a **common convention**, not the only way to determine cause across every image/runtime. Containers can also exit with codes returned explicitly by the application.

Cross-check **handler logs, Docker state, and stop timestamps**. Never conclude "exit 137 definitely means Docker killed it after the grace period" because other situations such as an OOM kill can also result in code 137.

### Step-by-Step Troubleshooting

1. **Identify the right project and service:** verify Docker context, Compose config, and service name before stopping.
2. **Inspect PID 1 and the process tree:** is the app directly PID 1, behind a shell wrapper, or under tiny init?
3. **Check the signal:** which `stop_signal` is Compose using; does the app handler log it?
4. **Measure the drain:** how long does the longest request/job take; does the app have its own deadline/timeout?
5. **Check the grace period:** is Docker's timeout large enough without waiting excessively when the app hangs?
6. **Read logs/healthchecks/exit codes:** were there write-permission, secret, volume, broker, or database errors during flush?
7. **Retest in a controlled lab:** never test `SIGKILL` or arbitrary entrypoint changes against production data.

## 11. Graceful Shutdown Design Checklist for Multi-Service Stacks

| Aspect | Practical Question | Example Measures |
|---|---|---|
| **PID 1** | Which process actually receives the stop signal? | Exec form or tiny init with explicit forwarding. |
| **Signal handler** | Does the app respond to SIGTERM/SIGINT? | Catch signals and invoke shutdown logic once, avoiding duplicate execution. |
| **New work** | When stopping, does the app keep accepting requests/jobs? | Mark readiness false, stop accepting new connections/requests, stop polling jobs. |
| **Draining existing work** | How long do in-flight tasks need? | Wait for requests to finish, commit/rollback appropriately, enforce a deadline. |
| **Child processes** | Does the app spawn subprocesses and reap zombies? | `wait`/process supervision or `init: true`. |
| **Grace period** | Does Docker wait long enough for the app to drain? | `stop_grace_period: 15s` or a value grounded in SLOs and workload. |
| **Dependencies** | Are databases/queues reachable while the app flushes? | Stop ordering, bounded retries, idempotency, durable storage. |
| **Security** | Do shutdown logs expose secrets or user data? | Log events/metrics; omit tokens or sensitive payloads. |
| **Testing** | Is there evidence the app receives SIGTERM and drains successfully? | Slow requests, `docker compose stop`, inspect logs, test crash cases in lab. |

**Especially for message queue workers:** the application should stop pulling new jobs, wait/ack processed messages properly or let the broker redeliver according to policy, and keep tasks idempotent. A handler that merely prints "shutdown" and exits immediately **does not** achieve graceful shutdown.

## 12. Self-Check Exercises

**Exercise 1 — Identifying PID 1.** For a `web` service using `entrypoint: ["node","server.js"]` without `init` enabled, which process is typically PID 1? Why might the PID you see in `docker compose top web` differ?

**Exercise 2 — Stop Signals.** Trace the flow from `docker compose stop web` through the stop signal, grace period, and `SIGKILL` if needed. Can an application catch `SIGKILL` to perform one last data save?

**Exercise 3 — Shell Wrapper.** Compare `entrypoint: ["/bin/sh","-c","node server.js & wait"]` with `entrypoint: ["/bin/sh","-c","exec node server.js"]`. Who holds PID 1, and why does the first approach risk preventing Node from receiving SIGTERM?

**Exercise 4 — HTTP Experiment.** Run the lab and call `/slow` from Terminal A, then stop `web` from Terminal B. Which log lines show that the server received `SIGTERM` and waited for the in-flight request? What happens if you run `stop` after the request has already finished?

**Exercise 5 — Choosing a Timeout.** An app has legitimate requests taking 20 seconds, yet `stop_grace_period` is only 5 seconds. What is the risk? What factors should be considered when choosing a timeout besides a fixed `sleep` value?

**Exercise 6 — Tiny Init.** When adding `init: true`, which component typically owns PID 1? What does tiny init help with, and why can it not replace the app's `server.close`/handler?

**Exercise 7 — Zombie Processes.** Explain how a zombie differs from an orphan process. If an app spawns many children, who must call `wait`/reap status, and when does tiny init help?

**Exercise 8 — Healthchecks and Restarts.** The `web` container is running but unhealthy. Does the `unless-stopped` restart policy automatically restart it by default solely because the healthcheck fails? Which logs should you inspect?

**Exercise 9 — Lifecycle and Data.** Write a Redis key in the lab, stop and start `cache`, then run `down` and `up -d`. Why do named volumes help preserve data, and why is `down --volumes` inappropriate when you only want to test signals?

**Exercise 10 — Security.** A worker plans to log request tokens and payloads when receiving `SIGTERM` for "debugging." Why is this dangerous? Which non-sensitive metrics or details should be logged instead?

**Exercise 11 — Real-World Operations.** When updating images for an API and a worker, draft a short checklist covering stopping new requests/jobs, draining, dependencies, grace periods, backups, and detecting forced `SIGKILL` shutdowns.

### Cleaning Up the Lab

After practicing, restore the direct entrypoint and `init` configuration according to what you want to keep studying; from inside the `pid1-lab` directory:

```bash
docker compose down
```

`down` does not remove named volumes by default, and `app/server.js` on the host is not deleted either. Only remove volumes once you are sure you no longer need the test data and understand the scope of `--volumes`.

## 13. Key Takeaways

- **PID 1 is the stop-signal target in a container.** An application running directly as PID 1 must handle signals and child processes appropriately; with tiny init, signals are forwarded to the application.
- **`SIGTERM` gives an opportunity to clean up; `SIGKILL` cannot be caught.** Docker waits for a grace window before forcibly terminating the container.
- **Use exec form or `exec` when appropriate** to avoid shell wrappers that lose signals. If multiple children are required, design explicit forwarding/reaping or use an init/supervisor.
- **`stop_signal` and `stop_grace_period` are Docker/Compose-level controls**; they do not replace application logic for request draining, data flushing, or queue/transaction handling.
- **Graceful shutdown must be verified** through logs, status, slow requests, and post-restart data checks; healthchecks, restart policies, secrets, and named volumes serve other parts of the stack lifecycle.
