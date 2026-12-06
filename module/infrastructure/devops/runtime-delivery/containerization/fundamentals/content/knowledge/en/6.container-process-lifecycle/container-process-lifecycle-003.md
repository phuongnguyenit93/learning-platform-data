# Running in Foreground, Detached, and Interactive Sessions with stdin or TTY

## Context and Objectives

When running a container, you must decide whether the process attaches to the current terminal or runs in the background, as well as whether the container needs to receive input via `stdin` and whether it needs a pseudo-terminal. These choices affect how output is viewed, signals are sent, commands are entered, shells are interacted with, and process lifecycles are managed.

A container normally runs a primary process declared by the image via `ENTRYPOINT` or `CMD`. The container engine prepares the execution environment and launches that process. The CLI can either wait for the process to exit and attach the user's terminal to its input/output streams, or return control immediately after launching the container in detached mode.

Two pairs of concepts should be distinguished:

- **Foreground vs. detached** describes how the container run command attaches to the user's terminal session.
- **stdin vs. TTY** describes input reception capability and allocation of a pseudo-terminal for the process inside the container.

These are independent choices. A container can run in the foreground without a TTY; it can also run detached while keeping stdin open or having a TTY allocated. Choosing the right options avoids issues such as programs hanging on input, malformed terminal output, signals failing to reach the process as expected, or misinterpreting logs.

This lesson belongs to the **Running Containers and Process Lifecycle Management** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images and managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, learners can:

- Distinguish foreground and detached container execution.
- Explain the roles of `stdin`, `stdout`, `stderr`, and pseudo-TTY.
- Distinguish `-i` and `-t` options and understand why they are frequently combined as `-it`.
- Choose the appropriate run mode for background services, interactive shells, batch commands, and pipelines.
- Distinguish `attach` from `exec` and know how to detach a terminal from a running container.
- Monitor output, send signals, stop, and clean up containers safely.

## Container Processes and the User Terminal

A container is typically created to run a primary process. This process might be a web server, worker, shell, or short-lived command. A container is considered running while its main process is active; once the main process terminates, the container transitions to a stopped state.

High-level flow:

    User Terminal
          |
          v
       Docker CLI
          |
          | API request
          v
    Container engine / runtime
          |
          v
    Container process (PID 1)
          |
          +---- stdout
          +---- stderr
          +<--- stdin (if configured)

In foreground/attached execution, the CLI connects the container's output streams to the terminal and can forward terminal input to the container's stdin. The CLI usually waits until the container process exits or the user disconnects cleanly.

In detached execution, the CLI asks the engine to start the container and returns terminal control immediately after creation/startup. The container process continues running under engine/runtime management. The user inspects output afterward with `logs`, checks status with `ps`, or connects to the container via `attach`/`exec`.

The user's terminal is not the container process itself. Closing a terminal or disconnecting the CLI does not always stop the container process; exact behavior depends on the run mode, signal handling, and engine.

## Foreground Execution

### How It Works

Foreground is the common default mode of `docker run` or `podman run` when no detached flag is specified. The CLI holds the session and attaches the container's output to the current terminal. The user sees logs live and can send input if stdin is open.

Example:

    docker run --name web-lab nginx:alpine

The `web-lab` container runs in the foreground. Nginx logs appear in the terminal. When pressing `Ctrl+C`, the terminal sends an interrupt signal through the attached session; the Docker CLI forwards the appropriate signal to the container process per the engine's mechanism. For processes handling `SIGINT`, the application can shut down. After the container terminates, the command returns the prompt.

Podman usage is similar:

    podman run --name web-lab docker.io/library/nginx:alpine

Foreground mode is useful when:

- Testing an image or short command.
- Observing startup logs immediately as the application launches.
- Running batch tasks where you need to wait for completion and exit code.
- Debugging a process in a lab environment.
- Running a program that needs terminal input.

### Foreground Does Not Automatically Provide Interactive stdin

Running in the foreground does not mean stdin is always open, nor does it mean the container has a TTY. A command like the following still runs in the foreground and prints output:

    docker run --name check alpine:3.20 sh -c 'echo started; sleep 2; echo finished'

The command does not need an interactive shell. It executes a fixed sequence of commands and exits.

If a program needs to read data from stdin, open stdin with the appropriate flag. If a program requires terminal behavior like prompts, control key handling, or interactive CLI UIs, a TTY must usually be allocated as well.

### Tracking the Exit Code

When a container runs in the foreground and the main process exits, the CLI receives the exit status. Exit codes allow pipelines or scripts to determine whether a task succeeded or failed.

Example:

    docker run --rm alpine:3.20 sh -c 'exit 7'
    echo $?

In a Linux shell, `echo $?` displays the exit code of the preceding command. A non-zero value usually indicates an error by program convention. Not all non-zero exit codes share the same meaning; consult application documentation or logs.

The `--rm` flag tells the engine to remove the container automatically once it finishes. It suits test jobs or batch runs where retaining the stopped container for post-mortem inspection is unnecessary.

## Detached Execution

### How It Works

Detached mode launches the container in the background and returns terminal control to the user. In Docker, use `-d` or `--detach`:

    docker run -d --name web -p 8080:80 nginx:alpine

The CLI returns the container ID. Nginx continues running in the background managed by Docker Engine and the runtime.

With Podman:

    podman run -d --name web -p 8080:80 docker.io/library/nginx:alpine

Detached mode is suitable for:

- Web servers, API servers, and continuously running services.
- Databases or message brokers in development environments.
- Running multiple containers concurrently.
- Labs where the terminal is needed for other operations.
- Deployment workflows where container creation and log observation are separate steps.

### Managing Detached Containers

After launching, these commands can be used:

    # List running containers
    docker ps

    # View existing logs
    docker logs web

    # Follow new logs continuously
    docker logs -f web

    # Inspect status and configuration
    docker inspect web

    # Stop the container gracefully
    docker stop web

    # Remove the stopped container
    docker rm web

`docker logs -f` continues printing new logs until the user interrupts the follow command. Stopping the `logs` command does not stop the container. This is an important distinction between observing output streams and the lifecycle of the main process.

Podman supports equivalent commands:

    podman ps
    podman logs -f web
    podman inspect web
    podman stop web
    podman rm web

### Detached Does Not Mean Losing Output

Container process output can still be captured by the engine according to logging configuration. Users can view it later with `docker logs` or `podman logs` if the logging driver and configuration support it. Detached mode only separates the initial CLI session from the process lifecycle; it does not automatically disable application `stdout`/`stderr`.

Containerized applications should generally write logs to `stdout` and `stderr` so the engine or logging platform can collect them. If an application logs solely to files inside the writable layer, viewing logs requires accessing those files, and data may be lost if the container is removed without volume storage.

## stdin, stdout, and stderr

Unix processes typically use three standard streams:

| Stream | File Descriptor | Role |
|---|---:|---|
| stdin | 0 | Receives input data |
| stdout | 1 | Outputs standard results |
| stderr | 2 | Outputs error and diagnostic messages |

The container engine can connect these streams to the CLI, a logging driver, or other sources/destinations depending on how the container is created.

### stdin

`stdin` is the process's input data stream. If a program reads a line, file, or data piped from another command, `stdin` must be opened and wired properly.

Docker's `-i` or `--interactive` option keeps `stdin` open even when not attached. In foreground mode, it allows data from the CLI session to pass into the container. In detached mode, `-i` can keep `stdin` open for a process waiting on input, though an appropriate mechanism is needed to attach or feed data.

Example piping content:

    printf 'hello container\n' | docker run --rm -i alpine:3.20 cat

The `printf` command produces data on the host, `docker run -i` keeps container `stdin` open, and pipes the data into the `cat` process. `cat` reads until EOF and exits.

Omitting `-i` prevents container `stdin` from staying open in this manner, and the program may receive EOF immediately or fail to read input as expected.

### stdout and stderr

`stdout` and `stderr` are typically collected by the engine for logs. In attached foreground mode, content appears in the terminal. In detached mode, output can still be recorded by the logging driver and inspected later.

Output can be redirected in the host shell:

    docker run --rm alpine:3.20 sh -c 'echo normal; echo problem >&2' > output.txt 2> errors.txt

In this example, the CLI command's `stdout` goes to `output.txt` and `stderr` goes to `errors.txt`. Exact redirection syntax depends on the shell in use.

Do not assume every application writes logs to `stdout`/`stderr`. Configure applications appropriately for container environments and log collection systems.

## TTY and Pseudo-Terminals

### What Is a TTY?

A TTY is a terminal device that programs can use to read input and render output according to terminal conventions. When running a container with `-t` or `--tty`, the engine allocates a pseudo-terminal (PTY) for the process inside the container.

A PTY typically has two ends:

- **Master:** the end managed by the engine/CLI to exchange data with the terminal session.
- **Slave:** the terminal device visible inside the container, typically as `/dev/pts/N`.

A pseudo-TTY emulates a real terminal. It supports behaviors such as line discipline, character echoing, control key handling, terminal sizing, and interactive traits programs can check via `isatty`.

### The -t Option

The `-t` flag requests TTY allocation. It does not automatically keep `stdin` open. A process might have a TTY without `stdin` kept open as expected; for normal interactive shell sessions, `-i` and `-t` are usually combined.

A TTY can affect how an application emits output. Some programs enable colors, progress bars, or in-place terminal updates only when `stdout` is a terminal. Certain libraries also switch buffering modes when output goes to a TTY.

A TTY is unnecessary for most background services. Allocating an unnecessary TTY can alter output formatting or buffering behavior, complicating log collection systems.

### How Do -i and -t Differ?

| Option | Effect | What It Does Not Guarantee |
|---|---|---|
| -i | Keeps stdin open | Does not allocate a pseudo-TTY |
| -t | Allocates a pseudo-TTY | Does not keep stdin open |
| -it | Keeps stdin open and allocates a pseudo-TTY | Does not turn a batch process into an interactive shell |
| Neither | Does not keep stdin open or allocate a TTY | Still runs foreground commands and captures output |

Therefore, `docker run -it alpine sh` is commonly used to launch an interactive shell. `docker run -i alpine cat` reads piped data without needing a TTY. A standard detached service usually does not need `-it`.

## Running Interactive Shell Sessions

### Combining -i and -t

Example:

    docker run --rm -it alpine:3.20 sh

- `-i` keeps stdin open so the shell receives commands.
- `-t` allocates a pseudo-TTY so the shell recognizes a terminal session and supports interactivity.
- `sh` is the container's main process.

Users can type commands, see prompts, and use control keys. Typing `exit` or pressing `Ctrl+D` terminates the shell; because the shell is the main process, the container stops as well. Due to `--rm`, the container is deleted upon termination.

With Podman:

    podman run --rm -it docker.io/library/alpine:3.20 sh

### Receiving stdin Without a TTY

A program can read input from stdin without needing a terminal:

    printf 'line one\nline two\n' | docker run --rm -i alpine:3.20 sh -c 'while read line; do echo "received: $line"; done'

This is stream-based interaction suited for pipelines and automation. The program needs neither a prompt nor control-key processing.

### Having a TTY Without an Interactive Shell

Some CLI tools require a terminal to render UI elements or query screen dimensions even when they are not shells:

    docker run --rm -it alpine:3.20 sh -c 'test -t 0 && echo stdin-is-tty'

This command tests whether file descriptor 0 is a terminal. Without `-t`, the result differs. This illustrates how applications detect a TTY.

## Attach vs. Exec: Two Different Connection Methods

### docker attach

`attach` connects the current terminal to the `stdin`/`stdout`/`stderr` streams of the main process running inside the container. It does not start a new application process.

Example:

    docker run -d -it --name shell-lab alpine:3.20 sh
    docker attach shell-lab

After attaching, the user interacts with the main shell launched inside the container. Entering `exit` terminates the main shell and stops the container.

To detach the terminal from a running container without stopping the process, Docker supports the default detach sequence `Ctrl+P` followed by `Ctrl+Q` in an attached session. This sequence only detaches the terminal session; the container continues running. Detach keys can be customized.

Do not confuse `Ctrl+C` with detaching. In an attached session with a TTY, `Ctrl+C` typically sends `SIGINT` to the terminal's foreground process group, which can terminate the application. When the goal is simply to leave the session, use the detach sequence.

### docker exec

`exec` starts a new process inside a running container. It is commonly used to open a shell for inspection or run diagnostic commands:

    docker exec -it web sh

This command creates a new shell inside the `web` container. The new shell is not the main process that started the container. Typing `exit` ends the `exec`-spawned shell, while the `web` container keeps running as long as its main process stays alive.

Commands can also be run non-interactively:

    docker exec web nginx -t
    docker exec web cat /etc/os-release

`exec` is helpful for debugging, but you should not rely on manually entering containers to configure applications in deployment environments. Configuration belongs in images, environment variables, volumes, or orchestration systems.

| Operation | Connects To | Creates New Process? | Does Exiting Session Stop Container? |
|---|---|---:|---|
| attach | Main process streams | No | Possibly, if the main process exits |
| exec | New process inside container | Yes | Usually no, provided the main process keeps running |
| logs -f | Log stream collected by engine | No | No; stopping log follow does not stop the container |

### Starting with Attach and Interactive

A stopped container can be restarted using `docker start`. The `-a` and `-i` options attach output and open stdin for the run:

    docker start -ai shell-lab

`-a` attaches `stdout`/`stderr`; `-i` keeps `stdin` open. If the container was originally created with a TTY, the restarted session can continue using that configured TTY. `start` does not alter the container's original TTY configuration.

## Choosing Modes by Workload Type

| Workload Type | Common Run Mode | Reason |
|---|---|---|
| Web server or API server | `-d`, no `-it` needed | Service runs in background; logs viewed via `logs` |
| Shell for learning Linux in a container | `-it` | Needs stdin and pseudo-TTY |
| Short batch command | Foreground, usually no `-t` | Waits for output and exit code |
| Receiving piped data | Foreground with `-i`, usually no `-t` | Program reads stdin as a stream |
| Continuous background worker | `-d`, no TTY unless required by app | Decouples terminal from worker lifecycle |
| Debugging a running container | `exec -it` | Opens a new shell process for inspection |
| Following service logs | `logs -f` | Observes output without attaching to main process |
| Task that self-deletes upon completion | `--rm` with foreground or detached as needed | Cleans up container after process exits |

Quick selection rules:

1. Need the current terminal to wait for the process and display live output: run in foreground.
2. Need the service to keep running while freeing the terminal for other tasks: run detached.
3. Need the program to read data from stdin: enable `-i`.
4. Need a shell prompt, control keys, or terminal UI: allocate `-t`, usually paired with `-i`.
5. Only need to view logs: use `logs` instead of `attach`.
6. Need to run a new diagnostic command: use `exec`.

## Signals and Lifecycle in Foreground vs. Detached Mode

### Ctrl+C and SIGINT

In an attached foreground session, `Ctrl+C` is normally interpreted by the terminal as a `SIGINT` sent to the foreground process group. The engine/CLI handles signal forwarding to the container depending on the run mode. If the application handles `SIGINT`, it can perform cleanup and exit.

When running detached, the original terminal is no longer attached to the process. Pressing `Ctrl+C` in the current terminal only affects the command currently running in that terminal, such as `logs -f`; it does not by default send `SIGINT` to the detached container.

### docker stop

To stop a container gracefully:

    docker stop web

The engine sends a stop signal (typically `SIGTERM` or the signal configured on the image) to the main process, waits for a grace period, and only sends `SIGKILL` if the process has not exited. The wait duration can be adjusted with a timeout option.

Podman has a corresponding command:

    podman stop web

Applications should handle stop signals to close connections, flush data, and release resources. If an application runs as PID 1, ensure it receives and handles signals properly; a lightweight init process can be used when managing child processes and forwarding signals is needed.

### Container Exits When the Main Process Exits

Detached mode does not keep a process alive forever. If the main process finishes, the container stops even though the CLI returned the prompt earlier. Check stopped containers as well with:

    docker ps -a

If a container exits early, inspect:

    docker logs web
    docker inspect web

Exit codes, logs, and state help identify whether the main process exited due to configuration errors, application failures, or normal completion.

## Common Mistakes

### Shell Exits Immediately After Starting

Possible causes include closed stdin, a shell lacking a TTY while expecting interactivity, or a command that finishes immediately. For an interactive shell, try:

    docker run --rm -it alpine:3.20 sh

If only piped input is needed, use `-i` without necessarily allocating a TTY.

### Detached Container Exits Immediately

Detached mode only disconnects the CLI from the process. If the main command finishes, the container still stops. A long-running container must have an active main process, such as a web server or worker. Do not use an infinite `sleep` command to hide an application lacking proper lifecycle handling in production environments.

### Cannot Type Characters or See a Prompt

Verify that `-i` is used to keep stdin open and `-t` is used to allocate a TTY. Also verify the command is actually an interactive shell and has a prompt configured properly.

### Broken Colors or Progress Bars

The application may detect that stdout is not a TTY and switch to plain output or different buffering behavior. Allocate a TTY when terminal UI is needed; for service logs, line-oriented output is generally preferable for collection and parsing.

### Ctrl+C Accidentally Stops the Container

`Ctrl+C` is not a detach sequence. To leave an attached session while keeping the container running, use the engine's detach keys. To stop a container cleanly, use the `stop` command so the process gets time to handle the signal.

### No Logs Visible When Detached

Check whether the application writes to `stdout`/`stderr`, whether the logging driver stores output, and whether the container is actually running. If the application logs to internal container files, access those files directly or configure appropriate volumes/log collectors.

## Comprehensive Hands-On Lab

Perform the following steps with Docker or Podman. Examples use Docker; substitute `podman` for `docker` and fully qualified image names as needed.

### Step 1: Run in Foreground

    docker run --rm --name foreground-lab alpine:3.20 sh -c 'echo started; sleep 3; echo finished'

Observe the terminal wait roughly three seconds, display `started` then `finished`, and return the prompt.

### Step 2: Run Detached

    docker run -d --name detached-lab nginx:alpine
    docker ps
    docker logs detached-lab

Observe that the CLI returns a container ID and the terminal can run other commands. Then stop and remove:

    docker stop detached-lab
    docker rm detached-lab

### Step 3: Use stdin Without a TTY

    printf 'alpha\nbeta\n' | docker run --rm -i alpine:3.20 cat

Observe `cat` receiving data from the pipe and exiting upon EOF.

### Step 4: Open a Shell with TTY

    docker run --rm -it alpine:3.20 sh

Try `id`, `pwd`, `ls`, and `exit`. Observe the prompt and terminal responsiveness.

### Step 5: Compare attach vs. exec

    docker run -d -it --name attach-lab alpine:3.20 sh
    docker attach attach-lab

In the attached session, use `Ctrl+P` then `Ctrl+Q` to detach while keeping the container running. Afterward:

    docker ps
    docker exec -it attach-lab sh
    docker logs attach-lab
    docker stop attach-lab
    docker rm attach-lab

Observe that the `exec` shell is a new process. Exiting the `exec` shell leaves the container running until its main process exits or the container is stopped.

### Step 6: Summary Review

| Experiment | Question to Answer |
|---|---|
| Foreground | When does the CLI return the prompt? |
| Detached | Which command shows the container is still running? |
| stdin via pipe | What causes `cat` to exit? |
| -it shell | What are the separate roles of `-i` and `-t`? |
| attach | How do you detach the terminal without stopping the main process? |
| exec | Why does exiting an `exec` shell not stop the container? |
| logs -f | Does interrupting log following stop the container? |

## Key Takeaways

Foreground execution keeps the CLI session attached to the container process to display live output and wait for completion. Detached execution returns the terminal immediately while the engine/runtime continues managing the process; logs can be viewed later via `logs`. These two modes determine how the user connects to the process, not whether the container persists indefinitely.

`stdin` is the input data stream, while `stdout` and `stderr` are the two output streams. `-i` keeps `stdin` open; `-t` allocates a pseudo-TTY. Combining `-it` suits shells or programs needing an interactive terminal. Use `-i` alone for data pipelines, and generally avoid allocating a TTY for background services.

`attach` connects to the main process's streams; `exec` creates a new process inside the container; `logs` simply follows output collected by the engine. Choosing the right operation enables inspecting, debugging, and managing containers without accidentally terminating the main process.
