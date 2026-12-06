# Running Containers and Managing the Process Lifecycle

## Relationship Between Startup Command, Main Process, and Container State

A container is created to run a configured process alongside necessary resources such as filesystems, networking, namespaces, and resource limits. The startup command determines the program and arguments the runtime executes. The process launched by the runtime as the container's main process is commonly called **PID 1** inside the container's PID namespace. The lifecycle of this process governs the running state of the container: when the main process exits, the container transitions to a stopped state, even if the application had spawned child processes.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how images package applications, how runtimes spawn processes in isolated environments using namespaces and cgroups, and practice running images while managing resources, networking, storage, security, and deployment lifecycles. Understanding the relationship between the startup command, PID 1, and container state helps in writing proper Dockerfiles, handling stop signals, diagnosing early container exits, and building reliable restart workflows.

### 1. From Startup Command to Container Process

When a user executes `docker run`, the Docker CLI sends a request to the Docker daemon. The daemon prepares the image, filesystem, networking, mounts, resource limits, and container configuration. Next, the daemon coordinates with a low-level runtime to create and start the process according to the configuration resolved from the image and `docker run` arguments.

High-level flow:

```mermaid
flowchart TD
    U[User: docker run IMAGE ARGS] --> C[Docker CLI]
    C --> D[Docker daemon]
    D --> I[Prepare image, rootfs, network, mounts, limits]
    I --> R[Container runtime]
    R --> P[Launch process.args]
    P --> M[Main process PID 1]
    M --> S{Main process still running?}
    S -->|Yes| RUN[Container running]
    S -->|No| EXIT[Container exited]
```

The runtime launches a program within the provisioned container environment. A container does not necessarily run a full guest operating system with an init system like a virtual machine. In the common model, a container runs the application directly or a lightweight init process as PID 1.

Components to distinguish:

- **Image:** provides the filesystem and default metadata such as `ENTRYPOINT`, `CMD`, `ENV`, `WORKDIR`, and user.
- **`docker run` command:** creates a new container and can override command/arguments, environment variables, mounts, networks, or resources.
- **Runtime:** sets up the isolated environment and executes the configured program.
- **Main process (PID 1):** the first process launched inside the container's PID namespace; its state determines whether the container remains running or has exited.
- **Container state:** the lifecycle state managed by the engine/runtime, such as `created`, `running`, `paused`, or `exited`.

### 2. `ENTRYPOINT` and `CMD` Determine Which Program Runs

In a Dockerfile, `ENTRYPOINT` and `CMD` together specify the default command and arguments. They can be written in exec form (JSON array) or shell form. The exec form is generally more predictable because the program executes directly without automatically inserting an intermediate shell.

Example:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--port", "8080"]
```

With this image:

```bash
# Run with default arguments from CMD
docker run --name api my-api:1.0

# Override arguments of CMD
docker run --name api-test my-api:1.0 --port 9090

# Override ENTRYPOINT as well
docker run --rm --entrypoint python my-api:1.0 --version
```

When exec-form `ENTRYPOINT` is combined with exec-form `CMD`, Docker combines the executable from `ENTRYPOINT` with the arguments from `CMD`. Arguments placed after the image name in `docker run` replace the default `CMD`. The `--entrypoint` flag replaces the executable configured in the image.

| Dockerfile Configuration | Role | Typical Result |
|---|---|---|
| Only `CMD ["app", "--port", "8080"]` | Default command and arguments | Runs `app --port 8080`; command after image replaces CMD |
| `ENTRYPOINT ["app"]` and `CMD ["--port", "8080"]` | Fixed ENTRYPOINT, CMD provides default arguments | Runs `app --port 8080`; arguments after image replace CMD |
| `ENTRYPOINT ["app"]` without CMD | Fixed executable, no default arguments | Runs `app`; arguments after image are appended to ENTRYPOINT |
| Shell-form `ENTRYPOINT app` | Executed via a shell | Shell becomes the first process; argument handling and signal forwarding differ from exec form |

The shell form is written such as `CMD python /app/app.py` or `ENTRYPOINT python /app/app.py`. Docker runs a shell—typically `/bin/sh -c` on Linux—to interpret the command string. The shell can become PID 1 and launch the application as a child process. In that case, the application does not necessarily receive signals Docker sends to PID 1 directly. With shell-form `ENTRYPOINT`, arguments from `CMD` or the `docker run` CLI are also not appended in the same manner as exec form.

For containerized services, prefer exec form whenever possible. If a shell script is needed to prepare the environment, the script should hand over control using `exec` when starting the application.

### 3. Main Process and PID 1

A PID is a process identifier inside a PID namespace. The first process in a PID namespace has PID 1 within that namespace, even though it holds a different PID on the host. The runtime launches the container command as the first process; thus, the application usually becomes PID 1.

PID 1 has special Linux behaviors:

- It is the root of the process tree inside that PID namespace.
- It is responsible for adopting orphaned processes when their parent processes exit.
- It must reap terminated child processes using `wait()` or an equivalent mechanism; otherwise, zombie processes can accumulate.
- For signals whose default action is termination, PID 1 follows special rules; applications should install explicit signal handlers rather than relying on default behavior like an ordinary process.

When PID 1 exits, the PID namespace no longer has an init process. The kernel terminates all remaining processes in the namespace, and the container is considered stopped. Therefore, running an initialization shell script that starts an application in the background and exits can cause the container to terminate unexpectedly.

#### 3.1. Why Should You Not Background an Application and Exit?

An unsuitable pattern for containers:

```bash
#!/bin/sh
python /app/server.py &
echo "server started"
exit 0
```

The script launches the server in the background and exits with code 0. Since the shell is the main process, the container stops when the shell exits. The kernel terminates any remaining processes in the PID namespace. A container status of `exited` does not mean the server stayed running cleanly.

Instead, keep the application running in the foreground:

```bash
#!/bin/sh
set -eu

# Configuration prep or directory checks can go here
exec python /app/server.py
```

The `exec` command replaces the shell process with the Python process. The application becomes PID 1 and receives stop signals directly from the runtime/daemon.

#### 3.2. When Is a Lightweight Init Process Needed?

If a container must manage multiple child processes, reap zombies, or run a main process that does not handle signals or child processes properly, a lightweight init process like `tini` can be used. The init process acts as PID 1, forwards signals to the application process, and reaps terminated child processes.

Docker provides the `--init` option to run a lightweight init process shipped with Docker:

```bash
docker run -d --init --name worker my-worker:1.0
```

An init process does not replace proper application lifecycle design. The application still needs to handle shutdown cleanly, stop accepting new work, finish or cancel in-flight work, and close resources before exiting.

### 4. The Main Process Determines Container State

The container engine monitors the main process launched by the runtime. While that process stays active, the container typically remains in the `running` state. When the main process exits, the engine records its exit code and transitions the container to `exited` (unless a restart policy automatically restarts it).

Common Docker states:

| State | Meaning | What Usually Happens Next? |
|---|---|---|
| `created` | Container has been created, but the main process has not started | `start` can be called |
| `running` | Main process is running | Can stop, kill, pause, or wait for the process to finish |
| `paused` | Processes inside the container are temporarily frozen | Can unpause to resume |
| `restarting` | Engine is executing a restart policy | Can return to running or stop if startup fails |
| `exited` | Main process has terminated and the container is no longer running | Can inspect exit code and logs, then restart or remove |
| `dead` | Engine failed to complete container management in an error scenario | Check daemon/runtime and logs to resolve |

`created`, `running`, `paused`, `restarting`, `exited`, and `dead` are standard states seen in Docker Engine. Exact display details and transitions may vary by engine version. Container state is also distinct from health check status: a container can be `running` yet `unhealthy`.

Example:

```bash
# Create container without starting it
docker create --name one-shot alpine:3.20 echo "hello"
docker ps -a

# Start the main process
docker start one-shot

# Check whether the container is still running or has exited
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' one-shot
```

With `alpine echo "hello"`, the `echo` process executes its task and exits immediately. The container can transition to `exited` almost instantaneously, even though creation and startup succeeded.

### 5. `docker run`, Foreground, Detached, and Attached

`docker run` creates a new container and starts its main process. In the default attached mode, the client receives stdout/stderr; stdin is kept open when `-i` is used, and a pseudo-terminal is allocated when `-t` is used. The client waits for the process to exit. Adding `-d` (detached) makes the client return after launching and runs the container in the background; it does not turn the application process into a daemon, nor does it keep the container alive once the command exits.

```bash
# Run a short command and wait for output
docker run --rm alpine:3.20 echo "done"

# Run a web server in detached mode
docker run -d --name web -p 8080:80 nginx:alpine

# Follow logs of the main process
docker logs -f web

# Attach terminal to the streams of a running container
docker attach web
```

Concepts to distinguish:

- **Foreground/attached:** the client is connected to the container's streams; closing the terminal or pressing keys depends on TTY settings and how the client handles signals.
- **Detached:** the client returns, and the container keeps running as long as the main process remains alive.
- **Daemon process inside a container:** an application process might self-daemonize, but if main process PID 1 exits, the container still stops. Services should run in the foreground.
- **`docker exec`:** spawns an additional process inside a running container; this process does not replace PID 1, and its termination does not stop the container.

`docker exec` example:

```bash
# Open an additional shell inside a running container
docker exec -it web sh

# Run a check command without replacing PID 1
docker exec web nginx -t
```

If a process created via `docker exec` exits, the main container continues running as long as the main process is alive. Conversely, if PID 1 exits, the container stops even if an `exec` process is active.

### 6. Stop Signals and Graceful Shutdown Duration

When a user runs `docker stop`, Docker sends a stop signal (default `SIGTERM`) to the container's main process. The engine waits for a grace period so the application can terminate cleanly. If the process has not exited before the timeout expires, the engine sends `SIGKILL` to force termination.

```bash
# Request stop and wait up to 20 seconds
docker stop --time 20 web

# Send a specific signal to the main process
docker kill --signal SIGUSR1 web

# Force immediate termination with SIGKILL
docker kill --signal SIGKILL web
```

`docker stop` is appropriate for routine shutdowns. The initial signal defaults to `SIGTERM`, though an image can specify another signal via the `STOPSIGNAL` instruction. `docker kill` sends the specified signal (defaulting to `SIGKILL` if unspecified), so use it carefully in production. If an application needs to flush data, finish requests, or close connections, allow sufficient time for graceful shutdown.

Applications should register signal handlers to process shutdown signals cleanly:

1. Stop accepting new work.
2. Complete or cancel in-flight tasks according to policy.
3. Flush buffers and persist necessary data.
4. Close network connections, file descriptors, and other resources.
5. Exit with an exit code reflecting the outcome.

If using a shell wrapper, use `exec` to replace the shell with the application or implement explicit signal forwarding logic. If the shell remains PID 1 without forwarding signals, the child application may never receive `SIGTERM` and instead be terminated by `SIGKILL` upon timeout.

### 7. Exit Codes and Diagnosing Container Termination

When the main process exits, the engine records its exit code. By common Unix convention, `0` indicates success, while non-zero values indicate an error or special termination condition. Common codes include `137` (typically killed by `SIGKILL`, i.e., 128 + 9) or `143` (typically `SIGTERM`, i.e., 128 + 15), though context must be checked to determine the actual cause.

A container may exit because:

- The command completed as designed, such as `echo`, a batch job, or a migration.
- The application encountered an error and returned a non-zero exit code.
- The process received a signal from an operator or the system.
- The container was OOM-killed after exceeding its memory limit or host memory exhaustion.
- The entrypoint script exited early due to a wrong executable path, missing dependency, or invalid configuration.
- PID 1 exited while child processes were still running.

Inspection commands:

```bash
# List running and stopped containers
docker ps
docker ps -a

# Inspect status, exit code, error, and OOMKilled
docker inspect --format '{{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' web

# Read stdout/stderr logs
docker logs --timestamps web

# Wait for container termination and retrieve exit code
docker wait web
```

`docker logs` only contains output if the application writes to stdout/stderr or the logging driver stores logs as configured. If the application writes solely to files inside the writable layer, those files must be accessed via appropriate tools, and migrating logs to stdout/stderr or a centralized log collector should be considered.

### 8. Restart Policies Do Not Replace Main Process Design

Docker provides restart policies to automatically restart a container when its main process exits. These policies are helpful for services needing automatic recovery after process failures, but they do not fix the underlying reason why an application exits.

| Policy | General Behavior |
|---|---|
| `no` | Does not automatically restart; this is the default |
| `on-failure` | Restarts when the process exits with a non-zero exit code; retry count can be capped |
| `always` | Restarts whenever the container stops; manual stops follow specific rules, and containers can restart on daemon restart |
| `unless-stopped` | Similar to `always`, but preserves manual stop state across daemon restarts |

Example:

```bash
docker run -d \
  --name api \
  --restart unless-stopped \
  my-api:1.0

# Inspect restart policy and restart count
docker inspect --format '{{.HostConfig.RestartPolicy.Name}} {{.RestartCount}}' api
```

Restart policies apply to the container lifecycle managed by the daemon. If the command is wrong, configuration is missing, or the application exits immediately, the container may enter a restart loop. Check logs, exit codes, and `RestartCount`; never use restart policies to mask startup failures.

Restart policies also differ from health checks. A health check evaluates application health via a test command; a container can remain `running` while its health is `unhealthy`. By default, Docker Engine does not automatically restart a container merely because its health check reports unhealthy. Orchestration platforms can use health/readiness probes to take separate actions.

### 9. Health Checks and Process State Are Distinct Concepts

Lifecycle state indicates whether the main process is running. Health checks indicate whether the application passes a verification condition. A server can still hold PID 1 and the `running` state while failing to serve requests due to a deadlock or lost database connection. Conversely, a batch job can run normally without needing an HTTP-style health check.

Dockerfile example:

```dockerfile
FROM nginx:alpine
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
```

Health checks can report `starting`, `healthy`, or `unhealthy`. They provide additional operational visibility without replacing main process tracking, exit codes, or restart policies. Choose probes that reflect genuine serving capability and avoid probes that are too heavy or overly dependent on external services.

### 10. Example: Designing an Entrypoint Correctly

Suppose an application needs to create a data directory, validate configuration, and then launch a server. An entrypoint script can be written as:

```sh
#!/bin/sh
set -eu

mkdir -p /var/lib/app

if [ ! -r /etc/app/config.yml ]; then
  echo "configuration file is missing or unreadable" >&2
  exit 1
fi

exec /usr/local/bin/app-server --config /etc/app/config.yml "$@"
```

Dockerfile:

```dockerfile
FROM alpine:3.20
COPY app-server /usr/local/bin/app-server
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN adduser -D -H -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0755 /usr/local/bin/app-server /usr/local/bin/entrypoint.sh
USER 10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--port", "8080"]
```

When the image runs, the script performs checks and then executes `exec` on the application. `"$@"` forwards default arguments from `CMD` or arguments supplied to `docker run`. Because `exec` replaces the shell process, `app-server` becomes PID 1 and receives stop signals directly.

If the application needs to write to `/var/lib/app`, that directory must have appropriate permissions or be mounted with a volume having matching ownership/group settings. Creating a directory in the entrypoint does not guarantee writability if the root filesystem is read-only or the user lacks permissions.

### 11. Tracing the Relationship Between Command, PID 1, and State

When a container exits unexpectedly, inspect in this sequence:

1. **Identify the effective command:** use `docker inspect` to view `Config.Entrypoint`, `Config.Cmd`, `Path`, and `Args`.
2. **Inspect processes:** while the container is running, use `docker top` or `docker exec` to observe the process tree; determine whether PID 1 is the intended application or a shell wrapper.
3. **Check state and exit code:** inspect `.State.Status`, `.State.ExitCode`, `.State.Error`, `.State.OOMKilled`, and `.RestartCount`.
4. **Read logs:** use `docker logs` to look for configuration errors, missing files, port bind failures, or dependency initialization errors.
5. **Check signals:** determine whether the container was stopped manually, hit timeout and received `SIGKILL`, suffered an OOM kill, or exited on its own.
6. **Check restart policy and health:** distinguish between an exited process, a restarting container, and an unhealthy application.

Supporting commands:

```bash
# View effective command and arguments
docker inspect --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} path={{.Path}} args={{json .Args}}' api

# View processes inside the container
docker top api

# View detailed state
docker inspect --format '{{json .State}}' api

# View recent logs
docker logs --tail 100 api
```

If a container exits immediately, `docker exec` cannot run because no container is in the `running` state. In that case, use `docker logs`, `docker inspect`, or create a diagnostic container with an alternate command to inspect the filesystem/configuration without modifying the original image.

### 12. Design and Operational Principles

- Clearly define the executable and default arguments using `ENTRYPOINT`/`CMD`; prefer exec form so the application process receives signals directly.
- Keep the main application in the foreground; avoid backgrounding it and letting the entrypoint shell exit.
- If a shell script is needed, use `exec` to replace the shell with the application after preparation steps.
- Use a lightweight init process when a workload spawns multiple child processes and requires reaping/signal forwarding.
- Design applications to handle `SIGTERM`, graceful shutdown, and meaningful exit codes.
- Set a stop timeout sufficient for the application to close connections and finish work; use `SIGKILL` only when forced termination is required.
- Distinguish `docker run`, `docker exec`, `docker attach`, detached mode, and lifecycle states.
- Use restart policies for controlled recovery while monitoring exit codes, logs, and restart counts.
- Distinguish container state from health status; probes should reflect actual serving capability.
- Check the effective command, PID 1, and filesystem permissions when a container exits early or fails to stop cleanly.

A container is an execution unit managed around a main process. The image and startup command determine the program and arguments; the runtime sets up the environment and launches that process. While the main process stays alive, the container keeps running; when it exits, the container transitions to stopped and the engine records the exit code. Mastering this relationship helps in writing accurate entrypoints, handling signals safely, distinguishing application bugs from lifecycle issues, and building observable, recoverable deployment workflows.
