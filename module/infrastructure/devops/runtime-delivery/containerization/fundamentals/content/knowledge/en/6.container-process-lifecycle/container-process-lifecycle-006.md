# Running Additional Commands with docker exec and Limitations When Stopped

In the **Running Containers and Process Lifecycle Management** chapter, Docker provides the **docker exec** command to run an additional process inside a running container. This command is useful for inspecting configuration, checking logs or process states, running diagnostic tools, and performing brief maintenance tasks.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images and managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on the relationship between a container's main process and processes spawned by **docker exec**, especially the limitations when a container is stopped.

After completing this lesson, learners can:

- Explain how **docker exec** creates an additional process inside a running container.
- Distinguish **docker exec**, **docker attach**, **docker logs**, and **docker run**.
- Use interactive, TTY, user, working directory, and environment variable options.
- Check container state before running an additional command.
- Explain why **docker exec** cannot be used when a container is stopped or paused.
- Choose the appropriate method to inspect, restart, or create a debug environment when a container is no longer running.

## 1. What Is docker exec Used For?

The **docker exec** command instructs Docker to spawn a new process inside an existing, running container. The new process shares the container's environment, including its namespaces, filesystem, mounts, and resource limits.

For example, suppose a web application is running in a container named **web-api**. An operator wants to inspect the image's OS version or check a configuration file:

~~~bash
docker exec web-api cat /etc/os-release
docker exec web-api ls -la /app
~~~

These commands spawn **cat** and **ls** processes inside the **web-api** container. They do not create a new container, nor do they restart the main application process.

General syntax:

~~~text
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
~~~

Where:

- **OPTIONS** are options for the additional process.
- **CONTAINER** is the name or ID of an existing container.
- **COMMAND** is the program to run inside the container.
- **ARG...** are the arguments passed to that program.

The command requires a container in the **running** state. If the container has stopped, Docker has no active process environment in which to launch a new command.

## 2. The Main Process vs. Processes Created by docker exec

When creating a container, the runtime launches the main process, commonly referred to as **PID 1** inside the container's PID namespace. The container's lifecycle is tied to this main process: when the main process exits, the container transitions to stopped or exited.

**docker exec** spawns an additional process inside the running container's environment. That process does not replace PID 1 and does not become the container's main process.

~~~mermaid
flowchart TB
    D["Docker Engine"] --> C["Container: web-api"]
    C --> P1["PID 1: application process"]
    C --> E1["Secondary process from docker exec"]
    C --> E2["Another secondary process from docker exec"]
    P1 --> S["Container running"]
    E1 --> S
    E2 --> S
~~~

This leads to several important consequences:

1. Running **docker exec** does not restart the main application.
2. When the additional command exits, the container stays running as long as PID 1 remains active.
3. When PID 1 exits and the container stops, processes belonging to the container lose their active execution environment and cannot continue.
4. A process created with **docker exec** exists only within the current container lifecycle; it is not saved as startup configuration to automatically re-run when the container restarts.

Example:

~~~bash
docker run -d --name web-api nginx:alpine
docker exec web-api nginx -v
docker ps
~~~

The **nginx -v** command runs an additional process to print the Nginx version. After this process finishes, the **web-api** container keeps running because the main Nginx process is still active.

## 3. Running One-Off Commands and Opening an Interactive Shell

### Running a Command and Receiving Output

If only a quick result is needed, invoke the program directly:

~~~bash
docker exec web-api cat /etc/hostname
docker exec web-api printenv PATH
docker exec web-api ps
~~~

The command runs inside the container and its output streams back to the terminal calling the Docker CLI. There is no need to open a shell if the required executable already exists in the image.

### Opening an Interactive Shell

To run multiple commands interactively, open a shell with:

~~~bash
docker exec -it web-api sh
~~~

Meaning of the two options:

- **-i** or **--interactive** keeps standard input open so the user can enter commands.
- **-t** or **--tty** allocates a pseudo-terminal so the shell behaves like a normal terminal session.

Combining **-it** suits opening a shell, running multiple commands, and exiting via `exit` or an appropriate key sequence.

Not every image contains a shell. Minimal images may lack **bash** or even **sh**. In those cases, invoke an executable present in the image directly or use a dedicated debug tool. For example, Alpine usually includes **sh**, whereas **bash** may not be installed.

If only **-i** is passed without a TTY, the process can still accept stdin data without a full interactive terminal interface. If **-t** is passed without stdin, a terminal is allocated, yet input may not be received as expected.

### Running in Background Mode

The **-d** or **--detach** option runs the additional process in the background:

~~~bash
docker exec -d web-api sh -c 'sleep 300'
~~~

Docker returns terminal control immediately after spawning the process. The **sleep** process belongs to the container and can be observed via process tools inside the container.

Detached mode does not turn the process into an independent container. If the container stops, this process also terminates with the container's lifecycle.

## 4. User, Working Directory, and Environment of the Additional Process

A process created by **docker exec** defaults to the user and working directory configured for the container. Specific values can be overridden for that execution.

### Selecting the User

The **-u** or **--user** option selects the user or UID to run the command:

~~~bash
docker exec --user www-data web-api id
docker exec -u 1001:1001 web-api id
~~~

The chosen user must exist or be resolved appropriately by the container's OS for the specified UID/GID. Avoid defaulting to running all debug commands as root; use the least privilege needed for the task.

### Selecting the Working Directory

The **-w** or **--workdir** option sets the working directory for the new process:

~~~bash
docker exec --workdir /app web-api pwd
docker exec -it --workdir /app web-api sh
~~~

If **--workdir** is omitted, Docker uses the container's configured working directory. The target path should exist (or be handled per runtime/version support); pick a directory known to exist in the image.

### Adding Environment Variables

The **-e** or **--env** option passes environment variables to the spawned process:

~~~bash
docker exec -e LOG_LEVEL=debug web-api printenv LOG_LEVEL
~~~

In this example, **LOG_LEVEL** applies only to the **printenv** process spawned by this command. It does not alter the container's initial environment configuration or automatically modify environment variables of the running PID 1 process.

The additional process inherits the container's creation-time environment plus variables explicitly passed via **--env**. Each process has its own environment block; changing environment variables in one process does not update another running process.

## 5. How Does docker exec Differ from Related Docker Commands?

The commands below all interact with containers, yet their purposes and preconditions differ.

| Command | Purpose | Creates a New Process? | Main Condition |
|---|---|---|---|
| **docker exec** | Runs an additional command in an existing container | Yes | Container must be running |
| **docker attach** | Connects terminal to the main process's I/O streams | Does not create a new application process | Container has a running process |
| **docker logs** | Reads stdout/stderr collected by Docker | No | Container has available logs |
| **docker start** | Restarts an existing, stopped container | Launches the configured main process again | Container already exists |
| **docker run** | Creates a new container from an image and starts it | Yes, via a new container | Image and creation settings |

### docker exec vs. docker attach

**docker exec** spawns a new process. **docker attach** connects to the `stdin`, `stdout`, and `stderr` streams of the main process already running in the container. Use **docker exec -it** to open a new shell; consider **docker attach** when connecting to the main process's streams.

### docker exec vs. docker logs

**docker logs** reads output sent by the container process to `stdout`/`stderr` and captured by Docker per its logging driver. It neither opens a shell nor executes commands inside the container. It is usually the first choice when investigating why a main process exited.

### docker exec vs. docker run

**docker run** creates a brand-new container from an image with its own writable layer, configuration, network, and lifecycle. **docker exec** reuses an existing container and its current filesystem. To run a shell against an image for testing without depending on a stopped container, launch a temporary container via **docker run**.

## 6. Checking Status Before Using docker exec

Before running an additional command, verify whether the container is active.

List running containers:

~~~bash
docker ps
~~~

List stopped containers as well:

~~~bash
docker ps -a
~~~

Check exact status:

~~~bash
docker inspect --format '{{.State.Status}}' web-api
~~~

Common states include **created**, **running**, **paused**, **restarting**, **exited**, and **dead**. Only a container in the **running** state is a valid target for **docker exec**.

A container can be in the `running` state yet its internal application may not be ready to serve traffic. `running` only indicates the main process is active; it does not confirm endpoints are ready or dependencies are connected. Combine health checks, logs, and service checks when verifying application readiness.

## 7. Limitations When a Container Has Stopped

When the main process terminates, the container transitions to **exited** or **stopped**. The container may still appear in **docker ps -a** and retain its metadata and writable layer, yet no running process remains inside the container environment.

The following command will fail:

~~~bash
docker exec web-api cat /etc/hostname
~~~

Docker returns an error stating the container is not running. **docker exec** cannot:

- Start a stopped container.
- Run a shell inside the writable layer of a stopped container.
- Relaunch the main process with an arbitrary command.
- Modify the container's startup configuration or base image.
- Resume a previous `exec` process after the container has stopped.

The reason is that **docker exec** requires the runtime to spawn a new process inside the active namespaces and environment of the container. Once stopped, that active process environment no longer exists to attach new commands to.

### Distinguishing stopped from paused

A **paused** container still exists, yet its processes are suspended. You cannot treat `paused` the same as `running` to execute additional commands. Unpause it first:

~~~bash
docker unpause web-api
docker exec web-api cat /etc/hostname
~~~

If the container is `stopped`, it must be started again before running `exec`. If the container immediately transitions to `exited` right after starting, there may be no window in which to run `exec`.

## 8. How to Handle Working with a Stopped Container

While **docker exec** cannot be used directly on a stopped container, several investigation or recovery paths remain available depending on the goal.

### Viewing Logs and State Details

Start with commands that do not require the container to be running:

~~~bash
docker ps -a
docker logs web-api
docker inspect web-api
~~~

**docker logs** reveals `stdout`/`stderr` stored by the logging driver. **docker inspect** reveals configuration, state, exit code, finish timestamp, restart count, and more. If the application writes logs to internal container files instead of `stdout`/`stderr`, those logs may not appear in **docker logs**.

Quickly inspect exit code and errors:

~~~bash
docker inspect --format '{{.State.ExitCode}}' web-api
docker inspect --format '{{.State.Error}}' web-api
docker inspect --format '{{.State.FinishedAt}}' web-api
~~~

Exit codes help determine the main process outcome. Combine logs and configuration to isolate root cause; an exit code alone does not explain the full incident.

### Copying Files from a Stopped Container

**docker cp** can copy files between the host and either a running or stopped container:

~~~bash
docker cp web-api:/var/log/app.log ./app.log
docker cp web-api:/etc/app/config.yml ./config.yml
~~~

This helps retrieve logs or configs stored inside the container's writable layer. For data residing in volumes, identify the proper mount and ensure appropriate access methods. Do not confuse volume data with writable-layer data.

### Inspecting Filesystem Changes

The **docker diff** command lists filesystem modifications in the writable layer relative to the original image:

~~~bash
docker diff web-api
~~~

Output typically flags items that were added, changed, or deleted. This is a quick way to see which paths the container created or modified. It does not copy file contents or replace data inspection tools.

### Restarting the Container Before Calling exec

If the configuration and main process can run again:

~~~bash
docker start web-api
docker ps
docker exec -it web-api sh
~~~

**docker start** relaunches the container's original command and entrypoint. Once the container enters `running`, **docker exec** can be invoked.

If the main process finishes very quickly and exits, **docker start** may return the container to `exited` before an operator can run `exec`. In that situation, choose another debugging approach instead of repeatedly attempting `exec`.

### Creating a Temporary Debug Container from the Image

If the goal is opening a shell to inspect the image or test another command, create a new container with an overridden entrypoint:

~~~bash
docker run --rm -it --entrypoint sh web-api-image:1.0
~~~

This creates a new container from **web-api-image:1.0** and opens a shell. The new container gets its own writable layer and does not carry over changes residing only in the stopped **web-api** container's writable layer.

If you need to inspect the modified data from the old container itself, use **docker cp**, **docker diff**, or an appropriate backup procedure first. A fresh debug container from the image cannot recover transient writes from the old container.

## 9. Hands-On Scenario: Inspecting a Running Application

Suppose you want to run an Nginx web server and inspect the configuration inside the container.

### Step 1: Create the Container

~~~bash
docker run -d --name exec-lab -p 8088:80 nginx:alpine
docker ps
~~~

Confirm **exec-lab** is running.

### Step 2: Run Additional Commands

~~~bash
docker exec exec-lab nginx -v
docker exec exec-lab cat /etc/os-release
docker exec exec-lab ls -la /usr/share/nginx/html
~~~

These commands run inside the same container and terminate independently of the main Nginx process.

### Step 3: Open a Shell and Check the User

~~~bash
docker exec -it exec-lab sh
~~~

Inside the shell, try:

~~~sh
hostname
id
pwd
exit
~~~

After exiting the shell, the Nginx container stays running. Verify with:

~~~bash
docker ps
~~~

### Step 4: Stop the Container and Retry

~~~bash
docker stop exec-lab
docker ps -a
docker exec exec-lab hostname
~~~

The last command fails because the container has stopped. This highlights an important limit: an existing container does not mean a running container.

### Step 5: Inspect the Stopped Container

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exec-lab
docker logs exec-lab
docker diff exec-lab
~~~

These commands inspect status, logs, and filesystem changes without needing to spawn a new process inside the container.

### Step 6: Start Again and exec

~~~bash
docker start exec-lab
docker exec exec-lab nginx -v
~~~

Once the main Nginx process is running again, `exec` can launch additional processes. Clean up after the lab:

~~~bash
docker rm -f exec-lab
~~~

## 10. Practice: One-Shot Containers and Debug Commands

Some containers are designed to run a single task and exit. Example:

~~~bash
docker run --name report-job alpine:3.20 sh -c 'echo report-created'
docker ps -a
~~~

Once **echo** completes, the main process exits and the container becomes `exited`. You cannot run:

~~~bash
docker exec report-job sh
~~~

To open a shell in the image and test other commands, create a new container:

~~~bash
docker run --rm -it --entrypoint sh alpine:3.20
~~~

To re-run the configured task in the old container:

~~~bash
docker start -a report-job
~~~

The **-a** flag attaches the main process's output to the terminal. This re-runs the original command; it does not open an arbitrary shell like **docker exec -it**.

For one-shot jobs, keep the main command clear and capture logs and exit codes. If an extended debugging session is needed, launch a separate debug container from the image and mount required data.

## 11. Data and Security Notes When Using docker exec

The `exec` command can modify the container's filesystem. Changes are written to either the writable layer or mounted volumes:

- Files written to the writable layer are tied to the container's lifecycle. Deleting the container removes those changes.
- Files written to named volumes or bind mounts have independent lifecycles and can outlive container removal.
- Modifications made via `exec` are never written back into the source image.

Therefore, do not use **docker exec** as a long-term manual deployment method in production. Editing config files inside a running container is lost whenever the container is replaced. Update the image or deployment configuration through repeatable pipelines.

Regarding security:

- Avoid running `exec` as root if the operation does not require elevated privileges.
- Do not pass passwords or tokens directly on the command line where they might appear in shell history or process lists.
- Grant Docker daemon access only to personnel needing administrative control; daemon control often equates to very high host-level privileges.
- Log maintenance operations affecting application data or state.
- Avoid running commands that modify data while an application is actively writing without consistency safeguards.

In orchestrators or multi-replica setups, verify the exact target container/replica before running `exec`. Modifying a single replica causes state drift from its peers.

## 12. Common Misconceptions

**"If a container is in `docker ps -a`, I can run exec on it."** A container can still exist while being `exited`. `exec` requires the `running` state.

**"docker exec restarts the main application."** `exec` only creates an additional process. To restart a stopped container, use `docker start` or an appropriate restart mechanism.

**"Exiting an exec shell stops the container."** The shell is a secondary process. When the shell exits, the container continues running while PID 1 stays alive.

**"docker attach is the same as docker exec -it."** `attach` connects to the main process's I/O; `exec` spawns a new process inside the container.

**"You can exec into a paused container."** Processes in the container are suspended. Unpause first before running `exec`.

**"docker run --entrypoint sh opens a shell in a stopped container."** That command creates a brand-new container from the image. It does not open a shell inside the old container and does not carry over the stopped container's writable layer.

**"Editing a file via exec updates the image."** Changes stay only in the writable layer or volumes. To include changes in a release artifact, update source/Dockerfile and build a new image.

## 13. Checking Comprehension

Explain or perform the following scenarios:

1. A container has a web server as PID 1. When running **docker exec container ps**, what process is created and why does the container keep running after the command finishes?
2. A container is `exited` yet still appears in **docker ps -a**. Why can **docker exec** not launch a shell inside that container?
3. A container is `paused`. What operation is required before running an inspection command via `exec`?
4. When reading log files from a stopped container, when should you use **docker logs** versus **docker cp**?
5. A one-shot container exits after a few seconds. Why is calling `exec` afterward unsuitable, and how can a debug environment be created instead?
6. When running **docker exec -u 1001 -w /app -e MODE=debug api ./inspect.sh**, how are the user, working directory, and environment of the new process determined?
7. A file is edited via `exec` inside the writable layer. What happens to that file when the container is deleted and recreated from the same image?

## 14. Key Takeaways

- **docker exec** creates an additional process inside a running container. This process neither replaces PID 1 nor creates a new container.
- **-i**, **-t**, **-d**, **-u**, **-w**, and **-e** respectively configure stdin, pseudo-TTY, background execution, user, working directory, and environment variables for the additional process.
- A container must be in the **running** state to use `exec`. **exited** or **paused** containers cannot accept new `exec` processes.
- When a container stops, use `logs`, `inspect`, `diff`, or `cp` to investigate; use `start` followed by `exec` if the main process can run again; or create a fresh debug container if you need a shell in the image.
- Filesystem changes made via `exec` reside in the writable layer or volumes and do not update the image. Repeatable changes belong in build and deployment pipelines.
- Use `exec` with access controls, verify the target container, and consider impacts on data and application processes.
