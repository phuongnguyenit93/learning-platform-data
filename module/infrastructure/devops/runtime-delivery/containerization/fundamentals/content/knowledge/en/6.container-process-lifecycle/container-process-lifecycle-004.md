# Listing Containers and Reading created, running, and exited States

> **Chapter:** Running Containers and Process Lifecycle Management

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. In operations, knowing which containers are running, which were just created, and which have terminated is fundamental for verifying deployments, investigating failures, and cleaning up resources.

Docker provides `docker ps` (also available in its full form `docker container ls`) to list containers. By combining options to display all containers, filters, output formatting, and `docker inspect`, operators can read container states consistently. The three focal states in this lesson are **created**, **running**, and **exited**.

## 1. Containers Are Objects with Their Own Lifecycle

An image is a read-only template used to create containers. When creating a container, Docker creates an object with its own configuration, a filesystem with a writable layer, network settings, mounts, resource limits, and lifecycle state. When the container runs, the runtime starts the main process declared in the image or passed at container creation.

The basic lifecycle can be visualized as follows:

```mermaid
flowchart TD
    I["Image"] --> C["docker create"]
    C --> CR["created"]
    CR --> S["docker start"]
    S --> R["running"]
    R --> X["exited"]
    X --> S
    CR --> D["docker rm"]
    X --> D
    R --> T["docker stop"]
    T --> X
```

A container can be started again after entering the `exited` state. When the main process terminates, the container does not vanish automatically; the container object and metadata typically remain so operators can inspect logs, exit codes, and configuration, or restart it. A container is removed only through an explicit remove operation, an auto-remove policy, or cleanup by a management tool.

Container state describes the lifecycle of the main process at the container engine layer. It does not replace checking whether the application is serving requests properly. For example, a web process can remain in the `running` state while failing to respond to requests; application status requires additional observation via health checks, logs, and functional checks.

## 2. The Three States: created, running, and exited

### 2.1. created — Created, Not Yet Started

A container is in the `created` state after Docker has created the container object without starting its main process. The configuration and metadata needed for execution are saved, but the application has not run yet.

A container can be created without starting using `docker create`:

```bash
docker create --name lifecycle-demo alpine:3.20 sh -c 'while true; do sleep 3600; done'
```

Inspect it:

```bash
docker ps -a --filter "name=lifecycle-demo"
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}}' lifecycle-demo
```

The expected output shows `Created` in the STATUS column and `State.Status` as `created`. The main process PID is normally `0` because the container has not been started yet.

This state is useful when staging a container first, inspecting its configuration, or controlling startup timing. A `created` container can be started with `docker start` or removed with `docker rm`.

### 2.2. running — Main Process Is Running

A container transitions to `running` once its main process has launched and has not terminated. For running containers, Docker shows the status in the default listing:

```bash
docker start lifecycle-demo
docker ps
```

Detailed inspection:

```bash
docker inspect --format 'status={{.State.Status}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}}' lifecycle-demo
```

A `running` container has a host PID for its main process. This PID is useful when inspecting process tables, namespaces, and cgroups from the Linux host.

Distinguish `running` from `healthy`. `running` only means the main process has not exited from the container engine's perspective. If an image defines a health check, Docker tracks a separate health status such as `starting`, `healthy`, or `unhealthy`. A container can be `running` yet `unhealthy` if the application fails the health check.

### 2.3. exited — Main Process Has Terminated

A container transitions to `exited` when its main process terminates. Causes include completing its work, self-exiting on error, receiving a stop signal, or being terminated by the kernel.

Example creating a container that runs a short command and exits:

```bash
docker run --name job-once alpine:3.20 sh -c 'echo "job completed"; exit 7'
```

After the command finishes, inspect the container:

```bash
docker ps -a --filter "name=job-once"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} finished={{.State.FinishedAt}}' job-once
```

In this example, the process returns exit code `7`, so the container state is `exited` and `State.ExitCode` reflects that code. Exit code `0` conventionally indicates successful completion; non-zero codes usually indicate an error or special outcome. Exact meanings depend on the application.

Logs and configuration remain inspectable for an `exited` container:

```bash
docker logs job-once
docker inspect job-once
```

An `exited` container can be started again with `docker start job-once`. Docker re-runs the saved command/entrypoint configuration for that container; if the command always finishes immediately, the container will quickly return to `exited`.

## 3. Why Does docker ps Not Show Every Container?

By default, `docker ps` lists only running containers. This is a convenient default for checking active workloads, though it can mislead beginners into thinking stopped or newly created containers disappeared.

Use `-a` or `--all` to display all containers, including `created`, `running`, `exited`, and other states:

```bash
# Show only running containers
docker ps

# Show all containers, including stopped ones
docker ps -a

# Equivalent full syntax
docker container ls --all
```

To retrieve IDs only:

```bash
docker ps -aq
```

This command is useful in scripts, but never pass ID lists into delete commands without filtering and verifying the exact target objects first.

The STATUS column in the listing is a human-readable string, for example:

```text
CONTAINER ID   IMAGE       COMMAND                  CREATED          STATUS                     PORTS     NAMES
a1b2c3d4e5f6   alpine      "sh -c 'while true…'"   2 minutes ago    Up 2 minutes                         lifecycle-demo
b2c3d4e5f6a1   alpine      "sh -c 'exit 7'"        1 minute ago     Exited (7) 1 minute ago              job-once
c3d4e5f6a1b2   nginx       "/docker-entrypoint…"   30 seconds ago   Created                              web-pending
```

This is illustrative data. Timestamps and truncated COMMAND strings vary per actual container. For reading states in scripts, use filters or structured fields from `docker inspect` rather than parsing the human-facing STATUS column.

## 4. Filtering Containers by State

`docker ps` supports the `status` filter to select lifecycle states. It can be combined with `-a` to locate stopped containers as well.

List running containers:

```bash
docker ps --filter "status=running"
```

List newly created but not yet started containers:

```bash
docker ps -a --filter "status=created"
```

List terminated containers:

```bash
docker ps -a --filter "status=exited"
```

List `exited` containers with exit code `0`:

```bash
docker ps -a --filter "status=exited" --filter "exited=0"
```

Find `exited` containers with exit code `7`:

```bash
docker ps -a --filter "status=exited" --filter "exited=7"
```

The `status` filter selects the container state; the `exited` filter selects the exit code. These can be combined with other filters such as name or label:

```bash
docker ps -a --filter "status=running" --filter "name=api"
docker ps -a --filter "status=exited" --filter "label=org.example.project=catalog"
```

Different filter keys combine to narrow results. When passing multiple values for the same filter key, combination can follow OR logic depending on the filter; check command help or test actual output if scripts rely on that rule.

List supported options on your installed Docker version:

```bash
docker ps --help
```

Do not confuse the container `status` filter with `health`. `health=healthy` or `health=unhealthy` reflects health check status, if configured in the image or container setup.

## 5. Reading docker ps Output

`docker ps -a` typically displays these columns:

| Column | Meaning |
|---|---|
| CONTAINER ID | Shortened container ID |
| IMAGE | Image used to create the container |
| COMMAND | Main command, possibly truncated |
| CREATED | Time when the container object was created |
| STATUS | Lifecycle state and associated duration |
| PORTS | Published or mapped ports |
| NAMES | Container name |

The STATUS column should be read carefully:

- `Created`: container has been created, not yet running.
- `Up 5 minutes`: container has been `running` for the displayed duration.
- `Exited (0) 2 minutes ago`: main process terminated with exit code 0.
- `Exited (1) 2 minutes ago`: main process terminated with exit code 1.
- `Restarting (1) 10 seconds ago`: runtime is applying a restart policy after the process exited.
- `Paused`: container is paused.
- `Dead`: container is in a critical lifecycle management error state.

Docker has states beyond the three core ones, including `restarting`, `paused`, `removing`, and `dead`. When investigating, do not force every STATUS value into just `created`/`running`/`exited`.

### 5.1. Customizing Displayed Columns

Use `--format` to select fields and create readable tables:

```bash
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

Labels can also be displayed:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Labels}}'
```

Common placeholders include `.ID`, `.Image`, `.Command`, `.CreatedAt`, `.RunningFor`, `.Ports`, `.Status`, `.Size`, `.Names`, `.Labels`, `.Mounts`, and `.Networks`. The exact set of placeholders depends on the Docker version; check `docker ps --help` to verify.

### 5.2. Displaying Full IDs

By default, Docker truncates container IDs for readability. Use `--no-trunc` to view full IDs and commands:

```bash
docker ps -a --no-trunc
```

Full IDs are helpful when cross-referencing logs, events, APIs, or system information. In daily interactive tasks, container names are usually easier to remember.

## 6. Reading Detailed State with docker inspect

`docker ps` is suited for quickly scanning multiple containers. When inspecting a specific container, `docker inspect` returns structured configuration and state.

View basic state:

```bash
docker inspect --format '{{.State.Status}}' lifecycle-demo
```

View multiple `State` fields:

```bash
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} Restarting={{.State.Restarting}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}' lifecycle-demo
```

Key fields:

| Field | Meaning |
|---|---|
| `.State.Status` | Lifecycle state as a string |
| `.State.Running` | Boolean indicating whether the container process is running |
| `.State.Paused` | Boolean indicating whether the container is paused |
| `.State.Restarting` | Boolean indicating whether the container is restarting |
| `.State.ExitCode` | Exit code of the most recent run |
| `.State.Error` | Startup error message if any |
| `.State.OOMKilled` | Indicates whether the container was terminated due to OOM |
| `.State.Pid` | Host PID of the main process when running |
| `.State.StartedAt` | Timestamp when the run started |
| `.State.FinishedAt` | Timestamp when the run finished |

`ExitCode` is most meaningful after a process has terminated. For a container that has never run, do not interpret the default value as the result of an execution. Timestamp fields may also hold zero values if the container has not started or completed a corresponding run.

View full JSON:

```bash
docker inspect lifecycle-demo
```

Or extract only the `State` object:

```bash
docker inspect --format '{{json .State}}' lifecycle-demo
```

Using `inspect` to extract machine-readable data is more reliable than scripting against the STATUS column, which is intended for human display.

## 7. Running State Does Not Equal a Healthy Application

The container engine knows whether the main process is still running or has exited. It does not inherently know whether the application is handling requests properly.

If an image declares `HEALTHCHECK`, Docker runs the check periodically and records a health status. Common health states include:

- `starting`: insufficient checks completed yet to determine stability.
- `healthy`: check succeeded.
- `unhealthy`: check failed beyond the configured retry threshold.

Dockerfile example:

```dockerfile
FROM nginx:stable
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD curl -f http://localhost/ || exit 1
```

The actual image must contain `curl`; if the base image lacks it, use an appropriate check tool installed in the image. Inspect health state with:

```bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' web-demo
```

A container can have `State.Status=running` while `State.Health.Status=unhealthy`. This indicates the main process is alive, yet the application check is failing. In that scenario, inspect application logs, health check logs, networking, dependencies, and resources.

`docker ps` can append `(healthy)` or `(unhealthy)` to the STATUS column when a health check is configured. Inspect `.State.Health` via `inspect` to review results from individual checks.

## 8. Tracking Exit Codes and Causes of Container Termination

An exit code is the result returned by the main process to the operating system. When a container becomes `exited`, Docker stores this code in `.State.ExitCode`.

Examples:

| Exit Code | Common Interpretation |
|---|---|
| `0` | Process terminated according to success convention |
| `1` | General error per application convention |
| `2` | May indicate misuse or invalid arguments depending on the program |
| `137` | Typically corresponds to the process receiving `SIGKILL`; may be due to OOM or forced termination |
| `143` | Typically corresponds to `SIGTERM` |

Root cause cannot be concluded from exit code alone. For example, `137` does not by itself prove an OOM kill. Combine `.State.OOMKilled`, logs, Docker events, cgroup details, and kernel logs to confirm.

Inspect exit code, OOM flag, and finish timestamp:

```bash
docker inspect --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}} Error={{.State.Error}}' job-once
```

View logs:

```bash
docker logs --timestamps job-once
```

`docker wait` can block until a container finishes and print its exit code:

```bash
docker wait job-once
```

`docker wait` waits if the container is still running. Use it in scripts when synchronizing on process termination, not as a quick status check on potentially long-running containers.

If OOM is suspected, cross-reference `OOMKilled`, Docker memory limits, cgroup memory events, and kernel logs. An application can also exit on its own due to misconfiguration, unavailable dependencies, initialization errors, or normal command completion.

## 9. Common State Transition Operations

| Command | Effect | Typical Resulting State |
|---|---|---|
| `docker create` | Creates a non-running container | created |
| `docker start` | Starts a created or stopped container | running, or exited if command finishes immediately |
| `docker stop` | Sends stop signal and waits for grace period | exited |
| `docker restart` | Stops then starts the container again | running or exited depending on the application |
| `docker pause` | Suspends container processes | paused |
| `docker unpause` | Resumes paused processes | running |
| `docker rm` | Removes a stopped container | No longer listed |
| `docker rm -f` | Forces stop and removes container | No longer listed |

Example stopping and starting again:

```bash
docker stop lifecycle-demo
docker ps -a --filter "name=lifecycle-demo"
docker start lifecycle-demo
docker ps --filter "name=lifecycle-demo"
```

`docker stop` typically sends `SIGTERM` to the main process, waits for a grace period, and then sends `SIGKILL` if the process has not exited. Timeout duration can be specified via `--time`. Applications should handle stop signals to close connections and release resources.

An `exited` container can be started again with its saved configuration. To change the image, command, ports, or most creation-time settings, you normally need to create a new container with the desired configuration. `docker start` does not update container configuration.

Avoid removing containers before collecting logs, exit codes, or diagnostic data. Removing a container destroys data in its writable layer; data in volumes has an independent lifecycle and must be managed per storage policy.

## 10. Restart Policies and the restarting State

Docker supports restart policies to automatically restart a container after its process terminates. Common options:

- `no`: do not restart automatically.
- `on-failure`: restart when the process exits with a non-zero code; retries can be capped.
- `always`: always restart per Docker policy, including when the process terminates.
- `unless-stopped`: restarts when the Docker daemon or host restarts, unless the container was intentionally stopped in a manner tracked by the policy.

Example:

```bash
docker run -d --name worker-retry --restart on-failure:5 alpine:3.20 sh -c 'exit 1'
```

If the process repeatedly exits and the restart policy still permits retries, the container can appear in the `restarting` state. In `docker ps`, distinguish `restarting` from `running` or `exited`. This state indicates the runtime is handling a restart attempt; it does not mean the application is ready.

Inspect restart policy:

```bash
docker inspect --format 'RestartPolicy={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} RestartCount={{.RestartCount}} Status={{.State.Status}}' worker-retry
```

If a container restarts continuously, check logs, exit codes, command configuration, environment variables, mounts, dependencies, and health checks. Restart policies do not fix root errors; they only govern how the runtime reacts after the process exits.

## 11. Auto-Removing Containers and Impact on Observability

The `--rm` flag tells Docker to automatically remove the container after its process terminates:

```bash
docker run --rm alpine:3.20 echo "one-time task"
```

This is useful for short commands or temporary jobs. However, once removed, the container disappears from `docker ps -a`; operators can no longer run `docker inspect` to view the status or exit code of that deleted object.

When learning to read lifecycle states, create containers without `--rm`, observe the `exited` state, and gather logs first. Enable auto-removal only when you have decided container metadata is not needed after completion.

For data that must persist across runs, use volumes or appropriate persistent storage. `--rm` removes the container object; never treat a container's writable layer as durable data storage.

## 12. Hands-On Workflow: Creating and Observing the Three States

Run this lab on a started Linux Docker Engine or Docker Desktop instance. Names in the examples are dedicated to this lab; on shared engines, append a learner identifier to avoid collisions.

### Step 1: Create a Container in the created State

```bash
docker create --name lifecycle-created-lab alpine:3.20 sh -c 'while true; do sleep 3600; done'
docker ps -a --filter "name=lifecycle-created-lab"
docker inspect --format '{{.State.Status}}' lifecycle-created-lab
```

Record the state. The expected result is `created`.

### Step 2: Start and Confirm running

```bash
docker start lifecycle-created-lab
docker ps --filter "name=lifecycle-created-lab"
docker inspect --format 'Status={{.State.Status}} PID={{.State.Pid}} StartedAt={{.State.StartedAt}}' lifecycle-created-lab
```

Expected result is `running` and a non-zero PID.

### Step 3: Stop and Confirm exited

```bash
docker stop --time 10 lifecycle-created-lab
docker ps -a --filter "name=lifecycle-created-lab"
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} FinishedAt={{.State.FinishedAt}}' lifecycle-created-lab
```

Expected result is `exited`. Actual exit code depends on how the process handles the stop signal.

### Step 4: Create a Task Exiting with a Non-Zero Code

```bash
docker run --name lifecycle-failed-lab alpine:3.20 sh -c 'echo "simulate failure"; exit 7'
docker ps -a --filter "name=lifecycle-failed-lab"
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' lifecycle-failed-lab
docker logs lifecycle-failed-lab
```

Expected result is an `exited` container, exit code `7`, and the message line in logs. Observe how Docker preserves metadata after the main process ends.

### Step 5: Filter by State and Cross-Reference Results

```bash
docker ps -a --filter "status=created"
docker ps -a --filter "status=running"
docker ps -a --filter "status=exited"
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
```

Cross-reference each container with `docker inspect` output. Note the state, PID, exit code, and finish timestamp where applicable.

### Step 6: Clean Up Lab Resources

After gathering results:

```bash
docker rm lifecycle-created-lab lifecycle-failed-lab
```

The first container is `exited` after step 3 and can be removed directly. If a container is still running, stop it before removing. Avoid `-f` unless you understand the impact of forcefully stopping a container.

## 13. Common Mistakes When Reading Container States

**Newly created container missing from `docker ps`.** The default command lists only `running` containers. Use `docker ps -a` or `docker container ls -a`.

**Container transitions to `exited` right after starting.** Check the command/entrypoint. A container ends when its main process exits; a command that prints a message and exits does not create a long-lived background service.

**Container is `running` yet the application is unreachable.** Check health checks, logs, published ports, networks, dependencies, and resource usage. `running` only reflects that the main process has not exited.

**Container is `exited` without a clear cause.** Inspect `.State.ExitCode`, `.State.Error`, `.State.OOMKilled`, logs, and related events. An exit code alone is insufficient to diagnose root cause.

**Container disappears after finishing.** Check whether `--rm` was used or whether a management tool enforces an auto-cleanup policy. Once removed, object metadata is no longer available to inspect.

**Container stuck in `restarting` state.** Inspect the restart policy, logs, and exit code. The application may be exiting repeatedly immediately after each startup.

**`docker start` does not alter the command configuration.** `start` re-runs the container's stored configuration. To change the command, image, or creation settings, create a new container object.

**Parsing STATUS in scripts yields brittle results.** STATUS is a human-oriented string. Use `docker inspect --format` to read `.State.Status`, `.State.ExitCode`, and boolean fields.

## 14. Conclusion

`docker ps` lists running containers; `docker ps -a` adds created and terminated containers. The `created` state indicates the object has been staged without starting its main process, `running` indicates the main process is active, and `exited` indicates that process has terminated. Other states such as `restarting`, `paused`, and `dead` must also be recognized during investigations.

In operations, filter listings by state, use `docker inspect` to read `State` and exit codes, check logs before removing containers, and distinguish `running` from application health status. This workflow builds a solid understanding of the container lifecycle and supports informed decisions to start, stop, restart, or remove containers based on observed data.
