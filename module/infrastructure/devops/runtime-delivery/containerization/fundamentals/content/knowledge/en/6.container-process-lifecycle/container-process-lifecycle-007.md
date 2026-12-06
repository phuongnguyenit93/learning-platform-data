# Distinguishing docker attach vs. docker exec When Interacting with Applications

In the **Running Containers and Process Lifecycle Management** chapter, this lesson explains two ways of interacting with a running container: `docker attach` and `docker exec`. Both allow working with a container from a terminal, yet they connect to different targets. `attach` connects your terminal to the input/output streams of the main process already running inside the container; `exec` launches a new process inside the container.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. When operating containers, understanding the main process, `stdin`/`stdout`/`stderr` streams, and the lifecycle of spawned processes is essential for reading logs, sending input, opening debug shells, and troubleshooting safely.

## 1. Core Differences

| Criterion | `docker attach` | `docker exec` |
|---|---|---|
| Connects to or creates? | Connects to the `stdin`/`stdout`/`stderr` streams of the running main process | Creates and runs a new process inside a running container |
| New process | Does not spawn a new application process | Yes; the specified command becomes a child process inside the container |
| Interaction target | Main process (PID 1 in the container) and its I/O streams | A new process, such as a shell, inspection tool, or admin command |
| What is it used for? | Interacting directly with the main application if it reads `stdin` or emits `stdout`/`stderr` | Opening a shell, running diagnostics, inspecting files/processes, or performing tasks inside the container |
| Container requirement | Container must be running | Container must be running |
| TTY and stdin | Attaches to streams configured when the container was created; cannot allocate a new TTY | Can allocate `stdin` and a pseudo-TTY for the new process via `-i` and `-t` |
| Lifecycle | Does not alter main process lifecycle; sending input or signals can affect the application | The new process exits independently; the container keeps running while the main process is alive |

Keep these two scenarios in mind: to reconnect to the interactive session of the main process, use `attach`; to run an extra command or open a shell in a running container, use `exec`.

## 2. Containers Have a Main Process and I/O Streams

When a container starts, the runtime creates an isolated environment and launches the main process defined by the image's `ENTRYPOINT` and `CMD`, or by the command passed to `docker run`. This process normally holds PID 1 inside the container's PID namespace. The container's lifecycle is tied to the main process: once the main process terminates, the container transitions to a stopped state.

A process has three standard streams:

- **stdin (standard input):** incoming data that the process can read.
- **stdout (standard output):** stream for normal program output.
- **stderr (standard error):** stream for error or diagnostic messages.

Docker can wire these streams to the user's terminal, forward them to a logging driver, or manage them per container settings. When running a container with `-i`, Docker keeps `stdin` open. When using `-t`, Docker allocates a pseudo-terminal (PTY) so the application detects a terminal environment and can enable interactive features accordingly.

Diagram illustrating the two commands:

```mermaid
flowchart TB
    subgraph C[Running Container]
        P[Main process PID 1]
        E[New process created by exec]
        PIO[stdin / stdout / stderr of PID 1]
        EIO[stdin / stdout / stderr of new process]
        P --- PIO
        E --- EIO
    end

    A[docker attach] -->|Connects to I/O streams| PIO
    X[docker exec] -->|Creates new process| E
    EIO -->|I/O of new command| X
```

`attach` operates on the existing I/O streams of the main process. `exec` instructs Docker Engine to spawn a new process, wire dedicated I/O streams for that command, and place the process inside the container's environment.

## 3. Using `docker attach`

### 3.1. Connecting to the Main Process

Suppose a container runs an application reading commands from `stdin`:

```bash
docker run -d -i --name console-app alpine:3.20 sh -c 'while read line; do echo "received: $line"; done'
```

The container runs in the background. The `-i` option keeps `stdin` open so the application can read data. Connect to the main process:

```bash
docker attach console-app
```

Type a line and press Enter; the application reads the line and prints its response to `stdout`. `attach` does not open a new shell; it connects your terminal to the I/O streams of the running `sh -c ...` process.

When the main application is a web server, worker, or database that does not read `stdin`, `attach` typically only displays process output (if any). Typing shell commands into the terminal will not execute them as shell commands; the input is simply fed into the application's `stdin`.

### 3.2. Detaching the Terminal from an Attached Session

By default, Docker supports the detach key sequence `Ctrl-p` followed by `Ctrl-q`. This sequence disconnects the terminal from the container without stopping the main process. You can configure a custom detach sequence using `--detach-keys`.

Example:

```bash
docker attach --detach-keys="ctrl-x,x" console-app
```

Once detached, the container and main process continue running. You can reattach with `docker attach console-app`.

Do not press `Ctrl-c` out of habit without understanding how the running application behaves. When attaching with signal proxying enabled, Docker by default forwards signals from the client to the main process; `Ctrl-c` in the terminal can send `SIGINT` and terminate the application. To disable signal proxying:

```bash
docker attach --sig-proxy=false console-app
```

This option disables proxying signals from the client over `attach`. It does not alter how the application handles signals sent from other sources.

### 3.3. When Should You Use attach?

`attach` is appropriate when:

- The main application is designed to accept commands or data via `stdin`.
- You need to reconnect to a console session provided by the main process.
- You want to directly observe `stdout`/`stderr` of the main process while interacting.
- You need to resume working with a foreground process that was started earlier.

Do not use `attach` to open a shell when the main process is a web server or background application without a CLI prompt. In those situations, use `exec` to open a shell or run inspection tools.

## 4. Using `docker exec`

### 4.1. Launching a New Command Inside the Container

`docker exec` spawns a new process inside a running container. For example, opening an interactive shell:

```bash
docker exec -it web-api sh
```

If the image includes Bash, you can use:

```bash
docker exec -it web-api bash
```

`-i` keeps `stdin` open; `-t` allocates a pseudo-TTY. Combining `-it` is standard for interactive shells. This shell is a new process with its own PID inside the container's PID namespace. Exiting the shell with `exit` ends the shell process while the container's main process keeps running.

If a minimal image lacks `sh` or `bash`, the command fails because the executable does not exist. Some distroless images are intentionally built without shells or administrative tools. In that case, invoke available executables, rely on application logs/metrics, or use platform-approved debugging workflows; never assume every image has Bash.

### 4.2. Running a Command and Exiting

You do not need to open a shell for a brief task. Run it directly:

```bash
docker exec web-api ps aux
docker exec web-api cat /etc/os-release
docker exec web-api printenv
```

The command executes inside the container's filesystem, namespaces, and configuration. When the command completes, the `exec`-created process exits; the main process's state is not changed simply because the `exec` command finished.

### 4.3. Running a Command as Another User or Directory

You can specify the user and working directory for the new process:

```bash
docker exec --user 10001 --workdir /app web-api id
docker exec --user app --workdir /app web-api ./healthcheck.sh
```

`--user` picks the user or UID/GID for running the command. `--workdir` sets the working directory for the new process. These settings apply only to that `exec` invocation and do not alter the default `USER` or `WORKDIR` of the image/container.

You can also supply command-specific environment variables:

```bash
docker exec --env DIAGNOSTIC=1 web-api printenv DIAGNOSTIC
```

The variable is passed to the new process; this does not update the environment of the main process or any previously started processes.

### 4.4. Running a Command in the Background

The `-d` option runs the `exec` command in detached mode:

```bash
docker exec -d web-api sh -c 'touch /tmp/exec-marker'
```

Docker returns terminal control while the new process runs inside the container. `docker exec` can run brief maintenance tasks, though you should consider how that task's output, status, and lifecycle are managed.

## 5. Comparing I/O Streams, TTY, and Signals

### 5.1. What Do `-i` and `-t` Mean?

The `-i` and `-t` flags often appear together yet perform two distinct tasks:

| Flag | Meaning | When Needed |
|---|---|---|
| `-i` / `--interactive` | Keeps `stdin` open so data can be sent to the process | When the app reads input or a shell receives commands |
| `-t` / `--tty` | Allocates a pseudo-terminal for the process | When the app needs a terminal for prompts, control keys, or terminal formatting |
| `-it` | Combines open `stdin` and a pseudo-terminal | When opening an interactive shell via `docker exec -it` |

With `docker attach`, `stdin`/`stdout`/`stderr` streams are wired from the container's creation-time settings. `attach` cannot retroactively create a PTY for the main process if the container was originally created without a TTY. With `docker exec -t`, Docker allocates a dedicated PTY for the newly spawned process.

### 5.2. Signals and Ctrl-C

In an `attach` session, Docker by default proxies signals from the client to the main process. When using a terminal with a TTY, `Ctrl-c` typically generates `SIGINT` for the foreground process group and can stop the main application. `Ctrl-p`, `Ctrl-q` is Docker's default detach sequence; it disconnects the attach session without sending a stop signal to the process.

In a `docker exec -it` session, `Ctrl-c` normally affects the foreground process inside the `exec` command's PTY—such as the shell or a command running inside that shell. It does not automatically send `SIGINT` directly to the container's main process. Nevertheless, processes can still send signals to one another if permissions and configuration permit.

Which signals PID 1 receives and how it handles them depend on the application, init process, and how the container was started. Never use `attach` followed by `Ctrl-c` as a generic way to close your terminal; use the detach sequence when leaving a session while keeping the container running.

## 6. Practical Example: Interacting with a Web Server

Run Nginx in the background:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

### Viewing Output of the Main Process

```bash
docker attach web-demo
```

If Nginx does not continuously write to `stdout`/`stderr` and does not read `stdin`, the attached session may display little of use. To leave the session while keeping the container running, press `Ctrl-p`, `Ctrl-q`. If you only want to follow logs, a more suitable command is:

```bash
docker logs -f web-demo
```

`docker logs` reads logs written by the container to `stdout`/`stderr` through the logging configuration; it does not connect `stdin` or spawn a shell.

### Opening a Shell to Inspect Inside the Container

```bash
docker exec -it web-demo sh
```

Inside the shell, you can check configurations or processes:

```sh
ps
ls -la /etc/nginx
nginx -t
```

Exit the shell:

```sh
exit
```

After exiting, verify the container is still running:

```bash
docker ps --filter name=web-demo
```

Finally, clean up the test container:

```bash
docker rm -f web-demo
```

This example shows `exec` spawning a temporary shell process to inspect the environment while Nginx remains the main process managing the container lifecycle.

## 7. Conditions and Limitations of docker exec

`docker exec` only works when a container is in the `running` state. If the main process exits and the container stops, Docker cannot spawn an `exec` process inside it. You must either start the container again or create a new container from the image via an appropriate workflow.

An `exec` process depends on the container's lifecycle. If the container stops, any running `exec` processes are also terminated. `exec` processes are not saved as persistent configuration and do not automatically re-launch when the container restarts.

Additional limitations:

- The command must be an executable present in the container or a valid path; `docker exec` does not automatically spawn a shell to parse command strings.
- If shell syntax such as pipes, redirects, or shell variables is required, invoke a shell explicitly, e.g., `sh -c 'command1 | command2'`.
- `--env` adds variables only for the new `exec` process; it does not modify PID 1's environment.
- `--user` and `--workdir` apply only to the new command.
- Minimal images may lack a shell, `ps`, `curl`, `cat`, or a package manager.
- Do not use `exec` as a long-term configuration deployment process; in-place edits inside a container are lost when the container is replaced with a new instance.

Example using shell syntax:

```bash
docker exec web-api sh -c 'printenv | sort | head'
```

If an image lacks `sh`, use an available tool or design a different debugging workflow. Avoid installing extra tools directly into running production containers, as doing so makes environments harder to reproduce.

## 8. Troubleshooting with attach, exec, and logs

| Need | Recommended Command | Reason |
|---|---|---|
| Follow application `stdout`/`stderr` | `docker logs -f <container>` | Reads logs per logging setup without occupying `stdin` |
| Reconnect to main process console | `docker attach <container>` | Connects directly to the main process's I/O streams |
| Open a shell for inspection | `docker exec -it <container> sh` | Spawns a new shell with a PTY and interactive `stdin` |
| Run a single diagnostic command | `docker exec <container> <command>` | Runs an isolated command without opening a shell |
| Inspect processes | `docker exec <container> ps` | Spawns a utility process to list processes if `ps` exists in the image |
| View container state and config | `docker inspect <container>` | Reads metadata and state from Docker Engine |

A common diagnostic sequence:

1. Use `docker ps -a` to check whether the container is running or stopped.
2. Use `docker logs --tail 100 <container>` to inspect recent logs.
3. Use `docker inspect <container>` to inspect the command, state, exit code, and configuration.
4. If the container is still running and filesystem or process inspection is needed, use `docker exec`.
5. Use `docker attach` only when you need to interact with the main process's console.

If the container has already stopped, `docker logs` and `docker inspect` remain useful for investigation. `docker exec` and `docker attach` require a running container. When a dedicated debug environment is needed, launch a temporary container from the same image or use organization-approved debugging tools.

## 9. Safety When Interacting with Containers

Direct interaction can alter application state. Before attaching or exec'ing into sensitive environments, verify the exact container, user, command, and impact of input or signals.

- Prefer `docker logs` when you only need to read output.
- Run `docker exec` with the least-privileged user required; avoid root unless necessary.
- Do not enter destructive or state-mutating commands in a production shell unless you understand their consequences.
- Do not press `Ctrl-c` in `docker attach` when your goal is merely closing the terminal; use the detach sequence.
- Avoid mounting or reading unrelated secrets during debugging.
- Record any required fixes in the Dockerfile, configuration, or pipeline so future deployments are reproducible.
- Restrict access to the Docker daemon, since users who control the daemon can typically launch containers with broad host access.

`exec` is an operational and diagnostic tool, yet manual edits inside a running container are rarely durable. When an application fix is needed, update the source, build a new image, and deploy a managed release.

## 10. Conclusion

`docker attach` connects your terminal to the `stdin`/`stdout`/`stderr` streams of the main process already running inside a container. It does not spawn a new shell or application process; typed input goes to the main process's `stdin`, and signals may be proxied to that process. The default `Ctrl-p`, `Ctrl-q` sequence detaches the terminal without stopping the container.

`docker exec` spawns a new process inside a running container. It is the right approach for opening a shell, running inspection commands, or performing independent diagnostic tasks. Options `-i`, `-t`, `-d`, `--user`, `--workdir`, and `--env` control how the new process starts.

Choosing the right command lets you interact with applications without accidentally terminating the main process, while supporting container lifecycle management, log investigation, and controlled operational tasks.
