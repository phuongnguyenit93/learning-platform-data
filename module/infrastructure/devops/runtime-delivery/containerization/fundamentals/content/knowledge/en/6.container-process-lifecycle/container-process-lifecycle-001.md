# Creating Containers from Images with docker run and docker create

In the **Running Containers and Process Lifecycle Management** chapter, this lesson explains how to create a container from an image using two fundamental Docker commands: **docker run** and **docker create**. Both commands specify the image, command, and runtime configuration such as ports, environment variables, volumes, networks, or resource limits. The key difference lies in when the process starts: **docker run** creates and immediately starts the container, whereas **docker create** only creates the container in a non-running state so operators can inspect or prepare it before starting.

This is a core practical skill in the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module: learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Understanding how to create containers enables precise control over applied configurations and when the process starts running.

## Learning Objectives

After completing this lesson, learners can:

- Explain the syntax and execution flow of `docker run` and `docker create`.
- Distinguish container states after create, start, stop, and remove operations.
- Choose foreground, detached, interactive, and TTY modes appropriate for the execution goal.
- Configure names, ports, environment variables, volumes, networks, users, and resource limits when creating containers.
- Understand how `ENTRYPOINT`, `CMD`, and the command after the image name determine the running process.
- Inspect container configuration and status using `docker ps`, `docker inspect`, `docker logs`, and related commands.
- Choose `docker run` for standard create-and-run operations or `docker create` when separating preparation from startup.

## 1. Images, Containers, and the Started Process

An image is a filesystem template with metadata used to create a container. An image can contain binaries, libraries, default configurations, `ENTRYPOINT`, `CMD`, default user, and other metadata. When creating a container, Docker combines the image with runtime configuration passed via the CLI to create a uniquely identified entity.

A created container includes these main components:

- A reference to the image and startup configuration.
- The container's own writable layer along with declared mounts.
- Network configuration, port publishing, and hostname.
- Environment variables, user, working directory, capabilities, and security options.
- Resource limits and restart policy.
- Lifecycle state and process information once the container is started.

A container can exist in the **created** state even though the application process has not started running yet. When started, Docker instructs the runtime to prepare the execution environment and launch the main process according to the configuration. The container remains in the **running** state while the main process is active; when the main process exits, the container transitions to the **exited** state.

## 2. Basic Syntax of docker run and docker create

The two commands share a similar syntax:

~~~bash
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
docker create [OPTIONS] IMAGE [COMMAND] [ARG...]
~~~

Where:

- `OPTIONS` are container configurations such as name, ports, volumes, environment variables, networks, or resource limits.
- `IMAGE` is the image name and tag or digest used to create the container.
- `COMMAND` and `ARG` are the command and arguments that override or supplement the image's `ENTRYPOINT`/`CMD` combination rules.

Options must be placed before the image name. Everything after the image name is treated as the command and arguments for the process inside the container. Accidentally placing `-p`, `-v`, or `--name` after the image name is a common mistake that causes Docker to treat them as application arguments.

Example of creating and running an Nginx container:

~~~bash
docker run --name web -d -p 8080:80 nginx:alpine
~~~

Docker creates a container named `web` using the `nginx:alpine` image, publishes container port 80 to host port 8080, and runs in detached mode. If the image is not available locally, Docker typically pulls it automatically from the default registry according to the active pull policy.

Creating a container without starting it:

~~~bash
docker create --name web -p 8080:80 nginx:alpine
~~~

The command returns the container ID. The container has been created and can be viewed with `docker ps -a`, but the Nginx process is not running yet and ports are not published in an active state until the container is started.

## 3. What Steps Does docker run Perform?

Conceptually, `docker run` combines container creation and container startup. Simplified flow:

1. Docker resolves the image by name, tag, or digest; if needed, it pulls the image according to the pull policy.
2. Docker creates the container with its own writable layer and declared runtime configuration.
3. Docker sets up mounts, networking, port mappings, environment variables, user, resource limits, and security options.
4. Docker launches the main process according to `ENTRYPOINT`, `CMD`, and any command override.
5. The CLI handles output stream attachment depending on foreground or detached mode.

~~~mermaid
flowchart TD
    A[docker run OPTIONS IMAGE COMMAND] --> B[Resolve image]
    B --> C[Pull image if needed]
    C --> D[Create container and writable layer]
    D --> E[Apply runtime configuration]
    E --> F[Start container process]
    F --> G{Detached?}
    G -->|No| H[Attach terminal streams]
    G -->|Yes| I[Return container ID]
~~~

This diagram illustrates usage-level behavior. Internal steps may be implemented differently by engines and runtimes, but the key outcome is that `docker run` creates and starts a container in a single CLI operation.

If the application exits quickly, `docker run` in foreground mode exits along with the process and returns its exit status. The container typically remains in the `exited` state unless `--rm` is used to automatically remove it upon termination.

## 4. docker create Separates Creation from Startup

`docker create` creates the container and persists its configuration without starting the main process. The result is a container in the `created` state. Operators can inspect metadata, mounts, network settings, and options before starting it.

Example:

~~~bash
# Create a non-running container
docker create --name report-job \
  --env REPORT_FORMAT=csv \
  --memory=512m \
  alpine:3.20 \
  sh -c 'echo preparing report'

# Verify the container was created
docker ps -a --filter name=report-job

# Inspect configuration
docker inspect report-job

# Start the container
docker start report-job

# View output after the process completes
docker logs report-job
~~~

For short-lived commands, the container can transition from `created` to `running` and then `exited` very quickly. `docker start` returning does not guarantee the application is still running; check the status and exit code.

### When Should You Use docker create?

- When you want to pre-create multiple containers and start them on a specific schedule or sequence.
- When you want to inspect the container configuration before the process runs.
- When you want to decouple container preparation from the start operation in an automated workflow.
- When you want to stage a container from a pre-pulled image in an environment requiring controlled startup timing.

For routine operations, `docker run` is more concise. `docker create` is useful when a workflow requires explicit separation between the two phases.

## 5. Basic Container Lifecycle States

Common states:

| State | Meaning | Commonly Related Commands |
|---|---|---|
| created | Container has been created, but the main process has not started | docker create |
| running | Main process is running | docker start, docker run |
| paused | Processes inside the container are suspended | docker pause |
| restarting | Docker is restarting the container according to its policy | Restart policy |
| exited | Main process has terminated | docker stop, process self-exit |
| dead | Container encountered a critical lifecycle management error | Check daemon/runtime and metadata |

Basic commands:

~~~bash
docker create --name demo alpine:3.20 sleep 300
docker start demo
docker pause demo
docker unpause demo
docker stop demo
docker start demo
docker rm demo
~~~

`docker start` restarts a created or stopped container, preserving its configuration and writable layer. If you need a fresh container from the same image, use `docker create` or `docker run` again.

`docker stop` sends a stop signal to the main process and waits for a grace period. If the process does not terminate in time, Docker can send `SIGKILL`. This command does not delete the container or its writable layer.

`docker rm` removes a stopped or non-running container and deletes its writable layer. Data stored solely in the writable layer is lost. Volumes have an independent lifecycle and are not deleted by default simply because a container is removed.

## 6. Running in Foreground, Detached, and Interactive Modes

### Foreground: Default for docker run

Without `-d`, Docker keeps the CLI attached to the container's output streams. The user sees stdout/stderr and can interact with stdin if configured.

~~~bash
docker run --name hello alpine:3.20 echo "Hello from container"
~~~

Once `echo` finishes, the command returns. The container normally stays in the `exited` state and is retained for inspection via `docker ps -a`, `docker logs`, or `docker inspect`.

### Detached: Background Execution

`-d` or `--detach` instructs Docker to run the container in the background and return the container ID:

~~~bash
docker run -d --name web -p 8080:80 nginx:alpine
~~~

Afterward, use separate commands to observe it:

~~~bash
docker ps
docker logs web
docker logs -f web
docker stats web
~~~

Detached does not guarantee the process will run forever. If the main process finishes or encounters an error, the container will still transition to `exited`. Status and logs must be monitored.

### Interactive and TTY

Two options commonly used together:

- `-i` (`--interactive`) keeps stdin open so data can be sent to the process.
- `-t` (`--tty`) allocates a pseudo-terminal for the process.

Example of opening an interactive shell:

~~~bash
docker run --rm -it ubuntu:24.04 bash
~~~

When exiting the shell, the container terminates and `--rm` instructs Docker to remove the container automatically after it stops. For images without Bash, use an available shell such as `sh`.

Not every application needs a TTY. Programs running in pipelines or processing stdin data typically only need `-i`; allocating a TTY unnecessarily can alter how the program formats output or handles terminal signals.

## 7. ENTRYPOINT, CMD, and Command Overrides

An image can declare `ENTRYPOINT` and `CMD` in its Dockerfile. The two instructions work together to define the default process.

- `ENTRYPOINT` defines the primary executable of the container.
- `CMD` provides the default command or default arguments for `ENTRYPOINT`.
- The command portion placed after the image name in `docker run` or `docker create` overrides `CMD` according to the `ENTRYPOINT` combination rules.
- The `--entrypoint` option overrides the image's configured entrypoint executable.

Example image declaration:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["/bin/echo"]
CMD ["hello"]
~~~

Result:

~~~bash
# Run ENTRYPOINT with default CMD
docker run --rm demo-image
# Output: hello

# Override CMD with arguments after the image
docker run --rm demo-image "hello from CLI"
# Output: hello from CLI

# Override ENTRYPOINT
docker run --rm --entrypoint /bin/sh demo-image -c 'echo custom command'
~~~

The exec form (JSON array) is generally preferred for `ENTRYPOINT` and `CMD` so the application process receives signals directly. The shell form introduces an intermediate shell; if the shell does not forward signals or does not use `exec`, stopping the container may not behave as expected.

## 8. Naming, Pull Policies, and Image Identification

### Container Name

`--name` assigns a human-readable name to a container:

~~~bash
docker run -d --name api-v1 my-api:1.0
~~~

The name must be unique within the daemon's scope. If another container already uses the name, Docker returns an error. A container can be renamed after creation using `docker rename`.

### Image Pull

If an image is not present locally, Docker usually pulls it automatically. The `--pull` option controls pull behavior in supported versions:

~~~bash
docker run --pull=missing alpine:3.20 echo ready
docker run --pull=always nginx:alpine
docker run --pull=never local-test:1.0
~~~

`missing` pulls only when the image is absent locally, `always` checks/pulls from the registry, and `never` disallows automatic pulling. Exact behavior and supported values depend on the Docker CLI version.

Tags such as `latest` or `1.0` are human-readable labels, but registries can update them to point to different content. When exact reproducibility is required, specify the image by digest:

~~~bash
docker run --rm nginx@sha256:REPLACE_WITH_REAL_DIGEST
~~~

The digest example above only illustrates syntax; it must be replaced with an actual digest retrieved from a registry or image metadata.

## 9. Port and Network Configuration

The `-p` or `--publish` option maps a host port to a container port:

~~~bash
docker run -d --name web \
  -p 8080:80 \
  nginx:alpine
~~~

In this example, host port 8080 forwards to container port 80. A specific bind address can be specified:

~~~bash
docker run -d --name internal-web \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
~~~

This restricts the published port to listen only on the host loopback interface, suitable when access is intended only from the host itself or through a local proxy. Omitting the host IP causes Docker to bind on appropriate host interfaces according to configuration.

An existing network can be selected:

~~~bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
~~~

The network must exist before creating the container when specified by name. If a container needs to join multiple networks, additional networks can be attached after creation via `docker network connect`.

## 10. Environment Variables, Volumes, and Mounts

### Passing Environment Variables

`-e` or `--env` passes environment variables into the container:

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=info \
  my-api:1.0
~~~

`--env-file` can read multiple variables from a file:

~~~bash
docker run --env-file ./app.env my-api:1.0
~~~

Avoid putting sensitive passwords or tokens directly on the command line if they might be recorded in shell history, CI logs, or process listings. Use an environment-appropriate secrets mechanism and restrict read permissions.

### Attaching a Named Volume

~~~bash
docker volume create app-data

docker run -d --name app \
  --mount type=volume,source=app-data,target=/var/lib/app \
  my-app:1.0
~~~

A named volume separates data from the writable layer and can be reattached to a new container. Removing a container does not automatically delete named volumes.

### Bind Mount

~~~bash
docker run --rm -it \
  --mount type=bind,source="$PWD",target=/workspace \
  -w /workspace \
  node:22-alpine sh
~~~

A bind mount shares a host path with the container. The source path must exist or be handled according to mount options and platform rules. When the Docker daemon is remote, bind mounts operate on the daemon host; a path on the local terminal machine does not automatically map to the remote host.

## 11. User, Filesystem, and Resource Limits

Permissions and resources can be constrained from container creation:

~~~bash
docker run -d --name worker \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --memory=512m \
  --cpus=1.5 \
  --pids-limit=128 \
  --cap-drop=ALL \
  my-worker:1.0
~~~

This example runs under a non-privileged UID/GID, sets the root filesystem to read-only, provides `/tmp` as tmpfs, limits memory, CPU, and process count, and drops Linux capabilities. Real applications may require specific capabilities, writable mounts, or tailored security options; verify functionality after reducing privileges.

Common resource options:

| Option | Purpose |
|---|---|
| --memory | Limits container memory usage |
| --cpus | Limits CPU usage in equivalent CPU cores |
| --cpu-shares | Relative CPU weight under resource contention |
| --pids-limit | Limits number of tasks/processes |
| --read-only | Mounts the root filesystem in read-only mode |
| --user | Sets the process UID/GID |
| --cap-drop / --cap-add | Drops or adds Linux capabilities |
| --security-opt | Configures security policies such as seccomp or no-new-privileges |

Resource limits are enforced via cgroups and kernel mechanisms. They help control resource consumption but do not replace monitoring and designing applications to tolerate CPU or memory pressure.

## 12. Restart Policies and Automatic Removal

Docker supports restart policies so the daemon decides whether to restart a container after its process exits or the daemon restarts:

~~~bash
docker run -d --name api \
  --restart unless-stopped \
  my-api:1.0
~~~

Common policies:

| Policy | Behavior |
|---|---|
| no | Does not restart automatically; this is the default |
| on-failure[:N] | Restarts when exit code is non-zero, optionally limiting retry count |
| always | Always attempts to restart when stopped, including across daemon restarts per Docker rules |
| unless-stopped | Similar to `always`, but preserves manual stop state across daemon restarts |

Restart policies do not replace health checks or application recovery logic. If the process starts and fails repeatedly, the container can enter a restart loop. Inspect logs, exit codes, and root causes.

The `--rm` option instructs Docker to automatically remove the container after its process exits:

~~~bash
docker run --rm alpine:3.20 echo one-shot
~~~

`--rm` suits short-lived tasks, tests, or temporary shells. Since the container disappears from the list once removed, collect any needed logs or output before it terminates. Do not combine `--rm` with a restart policy, as a self-removed container leaves no object to restart.

## 13. Pre-create Then Start: Full Example with docker create

Suppose you need to prepare a report-processing container that is only allowed to run after an operator verifies its configuration:

~~~bash
# Create container in created state
docker create --name report-worker \
  --env REPORT_DATE=2026-12-01 \
  --env REPORT_FORMAT=csv \
  --mount type=volume,source=report-data,target=/data \
  --memory=1g \
  --cpus=1 \
  --pids-limit=128 \
  report-worker:2.0 \
  /app/generate-report --output /data/report.csv

# Inspect saved configuration
docker inspect report-worker

# Start the process when ready
docker start report-worker

# Monitor status and logs
docker ps -a --filter name=report-worker
docker logs -f report-worker
~~~

For an already-created container, `docker start` uses the saved configuration. You cannot arbitrarily change initial creation parameters by passing new flags to `docker start`; if a different configuration is needed, you generally must remove the old container and create a new one with the updated settings. Persistent data should live in volumes or bind mounts with independent lifecycles.

## 14. Inspecting a Container After Creation

Do not rely solely on the printed container ID to conclude an application is ready. Inspect status and configuration:

~~~bash
# List running containers
docker ps

# List all containers, including stopped or created
docker ps -a

# View detailed configuration and status
docker inspect web

# View only status and exit code
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' web

# View logs
docker logs --tail 100 web

# View processes inside the container
docker top web

# View resource usage
docker stats web
~~~

`docker inspect` displays the configuration saved by Docker, including image, command, environment variables, mounts, network settings, and state. `docker logs` reads stdout/stderr provided by the logging driver; applications that write logs only to internal files may not appear here without appropriate log collection setup.

To enter a running container and spawn a new shell process:

~~~bash
docker exec -it web sh
~~~

`docker exec` creates a new process inside the container. This differs from `docker attach`, which connects the terminal to the streams of the running main process. For debugging, `exec` is usually more suitable because it does not take over the main process's interactive stream.

## 15. Common Errors When Creating Containers

### Image Does Not Exist or Cannot Be Pulled

Verify image name, tag, digest, registry access permissions, and network connectivity. If using a private registry, log in via `docker login` or the authentication mechanism configured for the pipeline.

### Container Name Already in Use

Docker does not allow two containers on the same daemon to share a name, even if the older container is stopped. Use a different name, remove the old container after verification, or rename it with `docker rename`.

### Host Port Already in Use

If the host port specified in `-p` is already occupied by another process, Docker cannot bind the port. Choose another port or identify the service using that port before making changes.

### Invalid Command or Entrypoint

Check `ENTRYPOINT`, `CMD`, command overrides, image architecture, and file execute permissions. A container can be created successfully yet exit immediately upon start if the executable does not exist or cannot run.

### Container Starts and Exits Immediately

A container's lifetime is tied to its main process. If the command is a short-lived task or the application terminates, the container transitions to `exited`. Inspect `docker logs`, `docker inspect`, and the exit code to find the cause. Do not add `-d` merely to mask that the process has exited.

### Inaccessible Volume or Bind Mount

Verify the source path, container user permissions, mount mode, and the host running the daemon. For named volumes, confirm the volume is created and mounted at the expected target.

### Application Does Not Receive Stop Signals

Verify whether the application runs directly as the main process, whether any shell wrapper forwards signals, and whether the application handles `SIGTERM`. Prefer the exec form or use a lightweight init when child process management is required.

## 16. Choosing docker run or docker create?

| Need | Choice |
|---|---|
| Run a command or application immediately | docker run |
| Open a temporary interactive shell | docker run -it --rm |
| Run a service in the background | docker run -d |
| Run a short task and clean up the container automatically | docker run --rm |
| Prepare a container and inspect configuration before starting | docker create, then docker inspect and docker start |
| Pre-create multiple containers and start on a schedule | docker create for each container, then start per workflow |
| Re-run a stopped container with the same configuration | docker start |
| Change initial creation configuration | Remove and create a new container with new settings; store data in a separate volume |

`docker run` is convenient for most daily workflows. `docker create` fits scenarios requiring a distinct preparation step before the process begins. Both create a container from an image; the choice depends on how operational workflows are structured.

## Common Misconceptions

### docker create already runs the application

`docker create` only creates the container and saves its configuration. The container does not run its main process until `docker start` is called.

### docker run -d guarantees the application runs in the background forever

`-d` only detaches the CLI from output streams and returns terminal control. If the main process exits or crashes, the container still stops. Restart policy is a separate setting and likewise does not guarantee the application functions properly.

### docker stop deletes the container and data

`docker stop` stops the container while keeping the container object and writable layer. `docker rm` removes the container; data in the writable layer is lost upon removal, whereas named volumes have independent lifecycles.

### Every parameter after the image name is a Docker option

Parameters after the image name are the command and arguments for the process inside the container. Docker options like `-p`, `-v`, and `--name` must precede the image name.

### docker exec and docker attach are the same

`exec` starts a new process inside the container; `attach` connects to the streams of the running main process. They serve different purposes.

### A container in the running state means the application is ready

`running` only indicates the main process is active. It does not prove the application is ready to accept requests or that dependencies are healthy. Appropriate health checks, endpoint checks, and monitoring are still required.

## Self-Check

1. What are the differences in state and process start timing between `docker run` and `docker create`?
2. Why is `docker create` useful when configuration needs to be inspected before running a workload?
3. Explain the meaning of `-d`, `-i`, `-t`, and `--rm`.
4. How do `ENTRYPOINT`, `CMD`, and a command placed after the image name combine?
5. After `docker stop`, does the writable layer still exist? What happens upon `docker rm`?
6. Why should host port 8080 be checked when running `docker run -p 8080:80 nginx`?
7. When a container transitions to `exited` immediately after starting, what information should be inspected?
8. When should a named volume be used instead of a container's writable layer?

Once you can create containers with explicit configurations, choose the right startup timing, and verify post-start status, you have mastered the first step of the container lifecycle from image to application process.
