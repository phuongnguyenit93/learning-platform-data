# Creating and Running Containers with docker create, docker start, and docker run

## 1. From Image to a Running Container

An **image** is a template containing the filesystem and metadata needed to create a container. A **container** is an object managed by Docker Engine with its own configuration, writable layer, and lifecycle state. A container can be **created but not yet running**; only when it is started does the main process inside the container begin executing.

This is the core distinction behind the three commands:

- `docker create`: creates a container object from an image and stores its configuration, **without starting the main process**.
- `docker start`: starts an **existing** container, reusing that container's configuration and filesystem.
- `docker run`: provides a convenient operation to **create and then start** a new container in one command; depending on flags, the CLI may wait and display output or return immediately.

This lesson belongs to the **Container Lifecycle** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding these three operations helps learners grasp how Docker Engine turns an image into a process, run services with Compose, manage resources, distinguish creation errors from startup errors, and protect data when replacing containers.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between `create`, `start`, and `run`, including their behavior with existing containers and images.
2. Track the `created`, `running`, and `exited` states and relate them to the main process (PID 1).
3. Create a web container step by step, then compare it with the equivalent `docker run` command.
4. Choose the right flags for name, port, environment, mount, resource limits, background mode, and interactive mode.
5. Verify results using `docker ps -a`, `docker inspect`, and `docker logs`, and troubleshoot common errors.

> The example commands use Docker Engine running **Linux containers** and a Docker CLI connected to the daemon. You can use a Linux host or Docker Desktop configured for Linux containers. The exercises assume you are allowed to create, start, and remove the test containers named in this lesson.

## 2. Docker CLI, Docker Daemon, and the Two Lifecycle Phases

Users enter commands in the **Docker CLI**. The CLI sends requests via the Docker Engine API to the **Docker daemon (`dockerd`)**. The daemon manages container state and coordinates with `containerd`/OCI runtime to start processes when needed.

A `docker run` operation is not a different kind of container: it is a shortcut across multiple steps in the create-and-run workflow. Conceptually, the main flow corresponds to an API call to create the container followed by an API call to start it:

```mermaid
flowchart TD
    Image["Image: nginx:alpine"] --> Create["docker create: assign identifier and save configuration"]
    Create --> Created["Container in created state"]
    Created --> Start["docker start: request starting the main process"]
    Start --> Running["Container in running state"]
    Running --> Exit["Main process exits / docker stop"]
    Exit --> Exited["Container in exited state"]
    Exited --> StartAgain["docker start: restart the same container"]
    StartAgain --> Running
    Created --> RemoveA["docker rm"]
    Exited --> RemoveB["docker rm"]
```

Several important details:

- The **create** step establishes the container ID, name, selected image, `Cmd`/`Entrypoint` configuration, environment, network, mounts, resources, and writable filesystem layer. Some auxiliary resources may be prepared right at creation time.
- The **start** step instructs Docker to run the main process in the configured isolated environment. At this point the application can begin listening on ports, writing logs, creating files, or failing immediately.
- **A container in the running state** does not guarantee the application is ready to serve requests. You may need to check a `healthcheck` or a dedicated application readiness endpoint.
- When the main process terminates, the container typically transitions to **exited**; the object and its logs can still remain for inspection if not removed.
- `docker start` uses the **existing container**. It does not create a container from a new image and does not automatically replace the filesystem/configuration with the contents of a newly pulled image tag.

Docker also supports states such as `paused`, `restarting`, or `dead` in other scenarios. In this lesson, we focus on the common path: `created → running → exited → running` or `removed`.

## 3. Syntax and Differences Between the Three Commands

### 3.1. `docker create`: create without running

General syntax:

```bash
docker create [OPTIONS] IMAGE [COMMAND] [ARG...]
```

Example:

```bash
docker create --name web-created \
  --publish 127.0.0.1:8080:80 \
  nginx:alpine
```

Docker creates a container named `web-created`, returns the container ID, and saves the port to publish. The Nginx process is **not running yet**. Port `8080` is not yet serving web traffic from this container because the service has not been started.

You can check the state:

```bash
docker ps -a --filter name=web-created

docker inspect --format '{{.State.Status}}' web-created
```

If created successfully and not yet started, `docker inspect` typically returns `created`. By default, `docker ps` **only displays running containers**; to see the newly created object, you must use `docker ps -a` or `docker container ls -a`.

**Why separate create?** Sometimes you want to prepare multiple containers beforehand, inspect configurations, assign names/mounts/ports upfront, or precisely control when startup happens. Management tools may also call the Engine API in two create/start phases. Creating a container does not mean the application has completed its startup phase.

### 3.2. `docker start`: run an existing container

Syntax:

```bash
docker start [OPTIONS] CONTAINER [CONTAINER...]
```

Continuing the example:

```bash
docker start web-created

docker ps --filter name=web-created

curl -I http://127.0.0.1:8080/
```

If the container starts normally, `docker ps` shows status `Up ...`, and `curl` receives an HTTP response from Nginx. The start command normally returns the container name/ID and does not automatically follow logs in the terminal.

Mechanically, `docker start` takes a **container ID or name**, not an image name as its required argument. If the container has been removed, the start command cannot recreate it. If you want to run a different image or change most creation-time configuration options, you usually have to create a new container.

Useful attach options to know:

```bash
# Create a short job to demonstrate attach without holding the terminal indefinitely.
docker create --name output-attach \
  alpine:3.21 sh -c 'echo started; echo done'

# Start the job and attach to its output stream.
docker start --attach output-attach
docker rm output-attach

# You can use -i with -a when you need to connect the container's stdin.
# Usually helpful for containers running an interactive shell.
# docker start --attach --interactive container-name
```

For long-running services such as Nginx, `--attach` keeps the terminal following the output stream until interrupted or detached. You do not need `--attach` when you only want the container to run in the background. To view logs after starting, use `docker logs` or `docker logs -f`.

To repeat the full lab in Section 4 with the same name and port, clean up this section's demo container first:

```bash
docker stop web-created
docker rm web-created
```

### 3.3. `docker run`: create a new container and start it

Syntax:

```bash
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
```

Example equivalent in terms of creating and running:

```bash
docker run -d \
  --name web-run \
  --publish 127.0.0.1:8081:80 \
  nginx:alpine
```

`docker run` creates a **new container** named `web-run`, starts the main Nginx process, and because `-d` (detached) is specified, returns the container ID without holding the terminal to display output. The example uses port `8081` to avoid conflicting with `web-created` running on `8080`.

Keep in mind:

- `docker run nginx:alpine` runs a **new container every time**; it does not look for an old container to reuse automatically.
- `docker run --name web-run ...` will report a name conflict if a container named `web-run` already exists, even if the old container is stopped.
- `docker run -d ...` does not mean the application is already ready. Inspect `docker ps`, logs, and healthchecks/check endpoints.
- If the image is not available locally, Docker may pull a matching image from the registry according to the command/configuration pull policy. If the image cannot be found or registry permissions are invalid, creation/startup may fail before any process appears.

### 3.4. Behavior Comparison Table

| Criterion | `docker create` | `docker start` | `docker run` |
| --- | --- | --- | --- |
| Input target | Image + configuration | Existing container ID/name | Image + configuration |
| Creates a new container | Yes | No | Yes |
| Starts the main process | No | Yes | Yes |
| Typical state after command succeeds | `created` | `running` or `exited` if process finishes quickly | `running` or `exited` if process finishes quickly |
| Can specify name/ports/mounts at this step | Yes | Most container creation settings are already fixed | Yes |
| Suitable when | Preparing/inspecting before startup | Running or re-running a container | Quickly launching a new workload |
| Can attach to output | No process to attach to before starting | Yes, with `-a`/`-i` | Yes, in foreground or with appropriate `-a`/`-i` |

Conceptually, `docker run` combines create and start, but **you should not treat all of its flags and output behavior as equivalent to concatenating two shell lines**: the CLI also handles terminal interaction, wait modes, image pulling, and certain error details. When analyzing issues, inspect the container's actual state and logs.

## 4. Full Walkthrough: create → inspect → start → stop → start → remove

This exercise uses Nginx to observe a container with a long-running process.

### 4.1. Step 0: Verify which Docker Engine you are accessing

```bash
docker version
docker context ls
docker info --format '{{.ServerVersion}}'
```

The output of `docker version` should include both **Client** and **Server** details. If Server is missing, resolve permissions/socket/context or daemon issues before continuing. If your machine has multiple contexts, verify the target of your commands; do not accidentally run tests on a production host.

### 4.2. Step 1: Create the container and inspect its state

```bash
docker create \
  --name web-created \
  --publish 127.0.0.1:8080:80 \
  --memory 256m \
  --cpus 1 \
  nginx:alpine

docker ps -a --filter name=web-created

docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}}' \
  web-created
```

Expected output:

```text
status=created running=false
```

The `docker create` command set the name, port mapping, and resource limits. The container does not yet have an Nginx process serving HTTP. A `docker logs web-created` command at this point normally shows no application logs because it has not started.

### 4.3. Step 2: Start and observe the running container

```bash
docker start web-created

docker ps --filter name=web-created
docker inspect --format '{{.State.Status}}' web-created

curl -I http://127.0.0.1:8080/
docker logs --tail 20 web-created
```

After starting, the status is usually `running`. The `curl` response from Nginx indicates the web server can serve requests on the published port. If the application fails to start, `docker start` may return an error or the container may quickly transition to `exited`. Therefore, in addition to the start output, verify the actual state with `docker ps -a` and `docker logs`.

### 4.4. Step 3: Stop the container without removing it

```bash
docker stop --time 10 web-created

docker ps -a --filter name=web-created
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  web-created
```

`docker stop` requests the main process to stop following the platform-appropriate signal sequence. On Linux, Docker typically sends a stop signal to PID 1, waits up to the limit specified by `--time`, and then forcefully terminates it if the process has not exited. In this example, Nginx can exit cleanly with exit code `0`.

The container object, name, and configuration still remain. Default `docker ps` does not show it because it has stopped; `docker ps -a` lists it.

### 4.5. Step 4: Run the same container again

```bash
docker start web-created

docker inspect --format \
  'name={{.Name}} status={{.State.Status}}' \
  web-created

curl -I http://127.0.0.1:8080/
```

This is the **same container** that was created earlier, with the unchanged name `web-created` and container ID. The main process is started again, while the container's initial configuration remains intact. The start command does not rebuild the image and does not automatically switch from the `nginx:alpine` tag to a newer image published on the registry.

### 4.6. Step 5: Clean up lab resources

```bash
docker stop web-created
docker rm web-created

# If you created web-run from the earlier example, you can clean it up separately:
docker stop web-run
docker rm web-run
```

If either container does not exist because you skipped an example, the cleanup command for that container will report not found; this is not a Docker Engine error. `docker rm` normally only removes containers that are not running. You can use `docker rm -f` to force-remove a running container, but reserve it for intentional test environments and stop applications cleanly when there is data to preserve.

> **Data note:** removing a container can lose data stored in the container's writable layer. Named volumes are managed separately and are normally not deleted by `docker rm` unless volume removal is requested. When running databases or files that need long-term persistence, prepare appropriate volumes and backups before removing containers.

## 5. Containers with Short-Lived Processes: Why Do They Exit Immediately?

Not every container is meant to run forever. A container used to run a command, migrate a database, or process files can finish its work and stop with exit code 0.

Example of creating a container running a short shell command:

```bash
docker create --name job-once \
  alpine:3.21 \
  sh -c 'echo "job begin"; date; echo "job done"'

docker inspect --format '{{.State.Status}}' job-once

# Start and simultaneously attach the output stream to see the result.
docker start -a job-once

# After the command completes, the state is exited.
docker ps -a --filter name=job-once
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  job-once

# Starting again re-runs the command in the same container.
docker start -a job-once

docker rm job-once
```

An important distinction: **exit code 0** generally indicates the process completed successfully, not necessarily a container error. Conversely, a web container that immediately becomes `exited` right after running may be due to misconfiguration, a main process crash, or completing an unintended command.

For the command above, you can replace create/start with a single `docker run`:

```bash
docker run --rm alpine:3.21 \
  sh -c 'echo "job begin"; date; echo "job done"'
```

`--rm` tells Docker to automatically remove the container when it finishes. This option suits experimental jobs where you do not need to keep the container to inspect its state or restart it. If you want to investigate failures after running, **do not use `--rm`** on the first run so you can run `docker inspect` and `docker logs`.

### 5.1. Distinguishing image, command, and container lifecycle

The syntax `IMAGE [COMMAND] [ARG...]` means the command after the image name can override the default `CMD` declared in the image, while `ENTRYPOINT` may still govern how the command/arguments are used.

Example:

```bash
docker run --rm alpine:3.21 echo "hello Docker"
```

Here the container runs the `echo` program and then exits. If you simply type `docker run alpine:3.21`, behavior depends on the `CMD`/`ENTRYPOINT` defined by the image. With an image that only runs a shell without interactive stdin, the process may exit immediately. Do not treat the `Exited` state as sufficient evidence to conclude that Docker is broken.

## 6. Foreground, Detached, and Interactive Terminal Modes

The Docker CLI can run the same image yet display very different output depending on the flags.

### 6.1. Foreground: follow output in the terminal

```bash
docker run --name log-foreground \
  alpine:3.21 \
  sh -c 'echo "starting"; sleep 2; echo "finished"'
```

The CLI waits for the process to finish and streams logs/output to the terminal. Afterward, the container is retained because `--rm` was not used.

```bash
docker ps -a --filter name=log-foreground
docker logs log-foreground
docker rm log-foreground
```

Suitable for scripts, short jobs, or when you want to observe the exit code and output directly.

### 6.2. Detached: process runs independently of the terminal

```bash
docker run -d \
  --name web-detached \
  --publish 127.0.0.1:8082:80 \
  nginx:alpine

docker ps --filter name=web-detached
docker logs -f --tail 10 web-detached
```

The `-d` flag returns control of the terminal after the daemon accepts the run request. `docker logs -f` continues following logs; exiting log-follow mode does not mean stopping the container. Clean up the lab:

```bash
docker stop web-detached
docker rm web-detached
```

### 6.3. Interactive + TTY: working inside the container's shell

```bash
docker run -it --name shell-lab alpine:3.21 sh
```

Inside the container shell, try:

```sh
echo "inside container"
pwd
exit
```

`-i` keeps stdin open; `-t` allocates a pseudo-TTY. Typing `exit` to terminate the shell exits the container's main process, and the state usually transitions to `exited`. Because `--rm` was not used, you can reopen the **same container**:

```bash
docker start -ai shell-lab

# After exiting the shell again:
docker rm shell-lab
```

If you run `docker run --rm -it alpine:3.21 sh`, the container is deleted when the shell exits and you cannot `docker start` that object again.

To open an additional shell **inside an already running container**, a different operation is `docker exec -it CONTAINER sh`. `docker exec` does not replace `docker start`: exec requires a running container, whereas start launches the main process of a stopped or unstarted container.

## 7. Choosing Configuration at Container Creation Time

One of the most important practical differences: **most container configuration options are set at create/run time**. Start does not accept that full set of options again.

| Goal | Flag during `docker create` or `docker run` | Practical meaning |
| --- | --- | --- |
| Assign an identifiable name | `--name app-demo` | Used with start, inspect, logs; name must not conflict |
| Run in background | `-d` (used with `docker run`) | CLI returns immediately after the container is started |
| Pass environment variable | `-e APP_ENV=dev` | Sets env for the process inside the container |
| Read variables from file | `--env-file path/to/file` | Passes multiple environment variables via a config file |
| Publish port | `-p 127.0.0.1:8080:80` | Binds host localhost port 8080 to container port 80 |
| Attach named volume | `--mount type=volume,src=demo-data,dst=/data` | Data at `/data` resides in a Docker-managed volume |
| Mount host path | `--mount type=bind,src=...,dst=...` | Shares files between host and container |
| Limit RAM | `--memory 512m` | Sets the container's memory limit |
| Limit CPU | `--cpus 1.5` | Limits how much CPU the container can use |
| Select network | `--network network-name` | Connects to the specified network |
| Restart policy | `--restart unless-stopped` | Controls whether the daemon restarts the container under given conditions |
| Auto-remove on stop | `--rm` (appropriate with `docker run`) | Container is removed after exiting; unsuitable when needing to restart/inspect afterward |

Read each flag in context. For example, `-d` is how `docker run` runs detached; `docker create` does not start the container anyway, so it does not need that flag. Furthermore, not every command or mode can combine arbitrary flags, and Docker may enforce constraints on them.

### 7.1. Port publishing: host port vs. container port

Example:

```bash
docker run -d \
  --name port-demo \
  -p 127.0.0.1:8083:80 \
  nginx:alpine

docker port port-demo
curl -I http://127.0.0.1:8083/

docker stop port-demo
docker rm port-demo
```

The `127.0.0.1:8083` part specifies the address and port on the **host** side; `80` is the port inside the container's network namespace. Choosing to bind `127.0.0.1` for the lab restricts access to host loopback rather than exposing it on all interfaces. Connectivity between host and container also depends on the networking layer of Docker Desktop, VM, firewall, and Docker version in real environments.

If the host port is already occupied, the container may fail to start. In that case, check host ports or change the published port; `docker start` has no option to alter port mappings configured at creation time. A common approach is to remove the test container and create a new container with a different port.

### 7.2. Environment variables and command at create/run

```bash
docker create \
  --name env-lab \
  --env APP_ENV=development \
  alpine:3.21 \
  sh -c 'echo "APP_ENV=$APP_ENV"'

docker start -a env-lab

docker inspect --format '{{json .Config.Env}}' env-lab
docker rm env-lab
```

Single quotes in the Bash example ensure `$APP_ENV` is passed literally to the shell **inside the container**, which then expands the environment variable. When using PowerShell or another shell, quoting and variable expansion rules may differ; verify the command after passing it.

**Security:** regular env vars may appear in container metadata during inspect or in tools with daemon access. Do not pass passwords, API keys, or sensitive tokens directly in command-line arguments in shell history or committed examples. Production environments need a secret management mechanism appropriate to the deployment platform.

### 7.3. Volumes preserve data across container replacements

Create a small container that writes a file to a named volume:

```bash
docker run --rm \
  --mount type=volume,src=lifecycle-data,dst=/data \
  alpine:3.21 \
  sh -c 'echo "persisted" > /data/message.txt'

docker run --rm \
  --mount type=volume,src=lifecycle-data,dst=/data \
  alpine:3.21 \
  cat /data/message.txt
```

The two commands create two different containers and both auto-remove after running, yet the file still exists on the **named volume** `lifecycle-data`. Verify and clean up when no longer needed:

```bash
docker volume ls --filter name=lifecycle-data

# ONLY run when you are certain this is a lab volume with no data to keep.
docker volume rm lifecycle-data
```

This illustrates that the **container** lifecycle and the **volume** lifecycle are separate. If an application holds important state, store it in a volume/data service and maintain separate backups rather than relying on the container's writable layer.

### 7.4. Which settings can be changed after creation?

Some container attributes can be adjusted with specialized management commands (such as `docker update` for certain resource limits or restart policies, or attaching additional networks). However, changing the image, command/entrypoint, mount configuration, and many container creation parameters generally requires **creating another container**.

For example: after creating `web-created` with port 8080, you cannot solve needing port 9090 by running `docker start web-created -p 9090:80`. The `-p` flag is not part of `docker start` syntax. Instead, create a new container with `-p 9090:80` (and migrate necessary configuration/data in a real environment).

## 8. States, Main Process, and Exit Codes

Docker primarily tracks container lifecycle through the **main process**. When this process terminates, the container usually stops, even if it previously spawned child tasks. With Linux containers, the main process runs inside the container's PID namespace and typically has PID 1 in that namespace.

```mermaid
stateDiagram-v2
    [*] --> Created: docker create
    [*] --> Running: docker run (create + start)
    Created --> Running: docker start
    Running --> Exited: PID 1 exits / docker stop
    Exited --> Running: docker start
    Running --> Paused: docker pause
    Paused --> Running: docker unpause
    Created --> Removed: docker rm
    Exited --> Removed: docker rm
    Running --> Removed: docker rm -f
    Removed --> [*]
```

Common states:

| State | Meaning | What can you do next? |
| --- | --- | --- |
| `created` | Container object exists, main process not yet started | `docker start`, `docker inspect`, `docker rm` |
| `running` | Main process is running | `docker logs`, `docker exec`, `docker stop`, `docker inspect` |
| `exited` | Main process has terminated; object still exists | Check exit code/logs; `docker start` to re-run or `docker rm` |
| `paused` | Processes inside the container are suspended | `docker unpause` to resume |
| `restarting` | Docker is attempting to restart according to restart policy | Inspect `docker logs`, `docker inspect`, and restart policy |

To view state and exit code:

```bash
docker ps -a

docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}}' \
  CONTAINER_NAME

docker logs --tail 100 CONTAINER_NAME
```

`CONTAINER_NAME` is a placeholder; replace it with a real name/ID. Some common exit codes:

- `0`: process exited successfully by Unix convention.
- `1` or another program-returned code: application error or condition defined by the program itself.
- `137`: commonly associated with the process receiving SIGKILL (128 + 9), potentially from an OOM kill, `docker kill`, or forced stop; also inspect `.State.OOMKilled` and logs before concluding.
- `143`: commonly associated with SIGTERM (128 + 15), which can appear when the process receives a stop request.

These codes are **hints**, not complete diagnoses. An application can choose its own exit codes; inspect logs, start/finish timestamps, and daemon context to understand the root cause.

```bash
docker inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  CONTAINER_NAME
```

A successful `docker start` only proves that the start request was handled by the daemon at the appropriate level. For web or database applications, you still need to check service connectivity and readiness.

## 9. Troubleshooting by Phase: Create, Start, or Process?

Splitting failures into three steps helps avoid treating the wrong cause:

1. **Client → daemon:** Can the CLI connect to Docker Engine?
2. **Container creation:** Are the image, name, mount parameters, network, policies, and resources valid?
3. **Startup and execution:** Can the daemon/runtime start it; does PID 1 stay running and can the application serve traffic?

### 9.1. Common Symptoms Table

| Symptom | Suspected phase | How to check |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Client/context/socket/daemon | `docker version`, `docker context ls`, daemon status on host |
| Image not found or pull denied | Before or during creation | Tag/platform, registry, credentials, DNS/proxy |
| `Conflict. The container name ... is already in use` | Container creation | `docker ps -a` to find the container holding the name; restart it or pick a new name |
| `invalid reference format` | Image/tag/command syntax | Check image position, quotes, and shell syntax |
| `port is already allocated` or bind failed | Port allocation on startup | Check host ports and container creation mappings; pick a different port |
| Container transitions immediately to `Exited` after start | Main process terminated | `docker ps -a`, `docker logs`, `docker inspect` exit code |
| `No such container` when using `docker start` | Container no longer exists/wrong daemon | `docker ps -a` and Docker context |
| Container is `Up` but web is unreachable | Application, port, firewall, readiness | `docker port`, logs, health/readiness endpoints |
| `permission denied` with mount or execution | Filesystem/SELinux permissions, user in container, or command | `docker logs`, `docker inspect`, host path permissions |
| Container keeps restarting | Restart policy or crashing application | `docker inspect` state, `docker logs --tail 100` |

### 9.2. Ordered Diagnostic Procedure

```bash
# 1. Confirm client-server connectivity and where commands are running.
docker version
docker context ls

# 2. List stopped and created containers as well.
docker ps -a

# 3. Read state and termination details.
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME

# 4. Read application logs.
docker logs --tail 100 CONTAINER_NAME

# 5. Check ports if needed.
docker port CONTAINER_NAME
```

If an error occurs **right at create** and the container does not exist yet, there may be no application logs to read. Read the message from the CLI/daemon and verify arguments. If create succeeds but start fails, inspect networking/mounts/runtime and daemon logs. If the container starts and then exits, prioritize process logs and exit code.

### 9.3. A Common Pitfall: "start does not update the image"

Suppose you run:

```bash
docker create --name api-old my-api:latest
docker start api-old
```

Later, a pipeline builds/pushes a new image still tagged `my-api:latest`. Running:

```bash
docker stop api-old
docker start api-old
```

**does not turn `api-old` into a container running the new image.** The container is bound to the image and configuration fixed at creation time. If the goal is to deploy the new build, you must pull/build the new image and **create a new container**, migrate necessary configuration and volumes, verify operation, and replace the old container using an appropriate deployment workflow. With multiple services, Compose or an orchestrator can perform this recreation declaratively.

A tag like `latest` is just a movable reference name and does not guarantee immutability. In deployment environments requiring traceability, prefer managed version tags and/or image digests.

## 10. Safety When Operating Container Lifecycles

The three commands create/start/run can execute code, mount host directories, and consume host resources. Some practical principles:

- **Verify Docker context before creating/removing.** Commands run from a laptop may be controlling a remote daemon over SSH/TLS.
- **Do not use `--privileged` or mount the Docker socket without explicit justification and controls.** Those options widen host access.
- **Publish ports intentionally.** For local testing only, bind the appropriate loopback address; do not expose database or admin API ports to public networks.
- **Limit resources and monitor workloads.** Use `--memory`, `--cpus`, and inspect `docker stats`; limits set too low may cause application OOM, while overly high limits can cause resource contention.
- **Do not assume data in the writable layer persists forever.** Plan volumes, backups, and shutdown procedures before removing containers.
- **Avoid passing secrets in CLI arguments and logs.** Sensitive information can end up in shell history, container environment variables, or output.
- **Separate dev and production configurations.** Lesson examples may use convenient image tags; operational environments should control image sources, scan images, and pin versions/digests according to policy.

`docker rm -f` should only be used when you intentionally accept force-stopping/removing a running container. The command does not automatically address backup requirements or application data integrity.

## 11. Comprehensive Practice: Choosing create/start vs. run

### Exercise A: Observing three lifecycle points

Use a new Nginx container (change name/port if already in use):

```bash
docker create --name learn-a -p 127.0.0.1:8090:80 nginx:alpine

docker inspect --format '{{.State.Status}}' learn-a
docker start learn-a
docker inspect --format '{{.State.Status}}' learn-a

docker stop learn-a
docker inspect --format '{{.State.Status}}' learn-a

docker rm learn-a
```

Record the state after create, start, and stop in turn, and explain why there is no image-creation command in this sequence.

### Exercise B: Comparing two-step and one-step

```bash
# Approach 1: create and run in two steps.
docker create --name learn-b1 alpine:3.21 \
  sh -c 'echo b1; sleep 1'
docker start -a learn-b1

# Approach 2: create and run with a single command.
docker run --name learn-b2 alpine:3.21 \
  sh -c 'echo b2; sleep 1'

docker ps -a --filter name=learn-b
docker rm learn-b1 learn-b2
```

Compare: how many containers does each approach create? Do the containers remain after the process finishes? Can `docker start -a` be used to re-run both? What changes if `--rm` is added to `docker run`?

### Exercise C: Stopped containers and data

Use a named volume for test data:

```bash
docker create --name learn-c \
  --mount type=volume,src=learn-c-data,dst=/data \
  alpine:3.21 \
  sh -c 'echo first > /data/output.txt; cat /data/output.txt'

docker start -a learn-c
docker start -a learn-c

docker run --rm \
  --mount type=volume,src=learn-c-data,dst=/data \
  alpine:3.21 \
  cat /data/output.txt

docker rm learn-c
```

Explain why after the second `docker start -a`, `/data/output.txt` still exists, though its contents may have been overwritten by the shell command. Only remove the lab volume after confirming the data is no longer needed:

```bash
docker volume rm learn-c-data
```

### Knowledge Self-Check

1. `docker create` succeeds but `docker ps` does not show the container: what is the most likely reason? Which command verifies it?
2. If you want to start a stopped container again while preserving its name and configuration, should you use `docker run` or `docker start`?
3. Why does a `docker run -d` command returning a container ID still not confirm that the HTTP application is ready?
4. What is the difference between `docker start -a` and `docker logs -f`?
5. Why is `docker run --rm` convenient for short jobs, yet disadvantageous when you need to investigate state after a job fails?
6. If you created a container publishing port 8080 and want to switch to 9090, why is `docker start -p ...` not a solution?
7. How do you distinguish exit code `0` of a completed job from an unexpected exit of a web service?
8. Why does pulling a new image with the same tag not replace the image of a previously created container?
9. How do data in the writable layer and data in a named volume differ during `docker rm`?
10. In a CI/CD system, why must you check the Docker context before running commands that create or replace containers?

**Takeaway:** `docker create` produces a container object in the `created` state; `docker start` launches an existing object; `docker run` creates a new object and launches it. Whether a container is **running**, **has finished running**, or **is successfully serving the application** are distinct determinations that must be confirmed via state, logs, and application checks.
