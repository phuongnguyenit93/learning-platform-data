# Distinguishing `docker exec` from `docker attach`

## 1. Two Commands Accessing Containers That Do Very Different Things

While operating Docker, a container might be running a web server, a queue worker, or an interactive program. Operators often want to see what the program is doing, run extra checks, or interact directly with its terminal. `docker exec` and `docker attach` address distinct needs:

- **`docker exec` launches a new process inside a running container.** This process uses the container's runtime environment (namespaces, filesystem, network, etc.), yet **does not replace the main process** started when the container was created.
- **`docker attach` connects your current terminal to the standard streams of the container's main process**: stdout/stderr and, if configured, stdin. It **does not start a new shell or new program**.

This is the core distinction: `exec` starts a new activity; `attach` interacts with the existing primary activity. Picking the wrong command can make an operator think they opened a shell when they are actually sending input or signals to a live serving process.

```mermaid
flowchart LR
    T["Operator terminal"]
    D["Docker Engine"]
    M["Container: main process"]
    X["Additional process"]
    T -->|"docker attach"| D
    D -->|"Connects I/O streams"| M
    T -->|"docker exec COMMAND"| D
    D -->|"Starts new process"| X
    X -.->|"Shares container environment"| M
```

For example, in a container running `nginx`, `docker attach web` connects to the output/input of the main Nginx process (if any); it does **not** open a Bash prompt. `docker exec -it web sh` spawns a new shell to inspect the filesystem or processes, while Nginx keeps running independently.

## 2. Syntax and How to Read Each Command

### 2.1. `docker exec`

```text
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
```

Examples:

```bash
docker exec web ps
docker exec -it web sh
docker exec web sh -c 'echo "hello"; date'
```

Here `web` is the **name or ID of a running container**, and `ps` and `sh` are new programs launched in the container's environment. Docker locates the executable within the container environment. `docker exec` does not interpret `COMMAND` through a shell automatically, so `docker exec web 'echo a && echo b'` is not equivalent to `docker exec web sh -c 'echo a && echo b'`.

### 2.2. `docker attach`

```text
docker attach [OPTIONS] CONTAINER
```

Example:

```bash
docker attach web
```

`attach` takes only the target container because it connects to the existing main process. There is no `COMMAND [ARG...]` parameter to request a shell or run `ps`. If the main process is a web server that only writes logs and ignores stdin, typing commands into an attached session **does not turn the web server into a terminal shell**.

### 2.3. Quick Comparison Table

| Criterion | `docker exec` | `docker attach` |
|---|---|---|
| Action | Starts an additional process inside a running container | Connects to the standard streams of the main process |
| Specifies a new program? | Yes: `COMMAND [ARG...]` | No |
| Replaces container `CMD`/`ENTRYPOINT`? | No | No |
| Opens an inspection shell? | Yes, if the image contains a shell | Only if the **main process itself is an interactive shell** |
| Impact on main process | Usually indirect; shared-resource side effects remain possible | Can send input or signals directly to the main process depending on config |
| Exiting a shell | `exit` or EOF normally ends only the `exec` process | `exit` may terminate the **main shell**, stopping the container |
| Leaving session while keeping container alive | End the `exec` process; container continues if main is alive | Use the **detach** key sequence, typically `Ctrl+P` followed by `Ctrl+Q` |
| Reading past logs | Not its primary purpose | Does not replace log history; use `docker logs` |
| Best suited for | Diagnostics, inspection commands, or controlled short tasks | Directly observing or interacting with the main process |

A container can hold multiple processes. `exec` simply adds another process inside the same container rather than creating a second container. Nevertheless, the new process shares container resources and can modify files, network connections, or data used by the main application.

## 3. Understanding `stdin`, `stdout`, `stderr`, and TTY

When distinguishing `exec` from `attach`, recognize the standard I/O streams:

| Stream | Role | Example |
|---|---|---|
| **stdin** (file descriptor 0) | Process input data | Keystrokes typed by a user or piped data |
| **stdout** (file descriptor 1) | Standard output | Application logs, `ls` output |
| **stderr** (file descriptor 2) | Error/diagnostic output | Exception messages, config errors |
| **TTY / pseudo-TTY** | Terminal interface handling characters, display formatting, and interactive signals | `sh`, `bash`, colored output, programs requiring a TTY |

`docker attach` connects your terminal to the I/O streams **already configured for the main process**. `docker exec` can ask Docker to set up **separate I/O streams for the new process**.

Common flags on `docker run` and `docker exec`:

- `-i` (interactive): keeps stdin open/connected so data can be sent to the process.
- `-t` (tty): allocates a pseudo-TTY; can affect how programs format or buffer output and how keystrokes are handled.
- `-it`: commonly paired when a genuine interactive shell is desired.
- `-d`: runs detached from the terminal; with `docker exec -d`, the additional command runs in the background without becoming the container's new main process.

The `-t` flag **does not turn an arbitrary program into a shell**, and `-i` **does not guarantee a program reads stdin**. If the main process does not accept interactive commands, `attach` cannot invoke `ls` or `ps` through it.

When running `docker run -it IMAGE sh`, `sh` starts **as the main process**, so `docker attach` on that container interacts with that same shell. When running `docker run IMAGE nginx`, the main process is Nginx, so `attach` does not provide a new shell.

## 4. Process Lifecycle: How Each Command Affects the Container

Linux containers normally follow the lifecycle of the **main process** started by the runtime. When the main process exits, the container transitions to a stopped state. Unless an init process is enabled, the main process is typically PID 1 in the container's PID namespace.

```mermaid
flowchart TB
    A["docker run IMAGE"] --> M["Main process (typically PID 1)"]
    M -->|"Running"| R["Container running"]
    R -->|"docker exec CONTAINER sh"| E["Additional sh process"]
    E -->|"exit"| R
    R -->|"docker attach CONTAINER"| I["Terminal connected to main process"]
    I -->|"Detach"| R
    M -->|"Main process exits"| S["Container exited"]
```

Key lifecycle behaviors:

1. **`docker exec` does not keep a container alive after the main process exits.** Once the main process stops, the container exits and secondary processes do not sustain a live container independently.
2. **`exit` inside a shell opened by `docker exec -it ... sh`** terminates only that secondary shell; if the main process stays alive, the container keeps running.
3. **`exit` inside a shell that is the main process**, accessed via `docker attach`, exits that main shell and can stop the container.
4. **Leaving an attached session via the detach sequence** only detaches your terminal from the main process without stopping the container.
5. `docker exec` normally requires a container in a runnable state. It cannot launch commands in an `exited` container, and if a container is `paused`, Docker may refuse `exec` until it is unpaused.

Beyond lifecycle, an `exec` command can still cause **indirect side effects** on the application: modifying configs, deleting data, consuming RAM/CPU, or changing filesystem permissions. "Not replacing the main process" does not mean `exec` is always harmless.

## 5. Lab: Observing the Same Container Three Ways

This lab uses `alpine:3.20` with a working Docker CLI and Docker Engine. Pull the image if it is not yet cached locally. Launch commands use POSIX shell syntax (Linux/macOS); in PowerShell, enter Docker commands on **a single line** and account for quoting differences.

### 5.1. Create a Container Whose Main Process Continuously Emits Logs

```bash
docker run -dit --name io-demo alpine:3.20 \
  sh -c 'n=0; while :; do echo "main tick=$n"; n=$((n+1)); sleep 2; done'
```

This command:

- Uses `-d` so Docker CLI returns the prompt immediately after creating the container.
- Uses `-i` to keep stdin open and `-t` to allocate a pseudo-TTY, enabling `docker attach` testing.
- Runs `sh -c ...` as the main command, printing `main tick=...` continuously to stdout.
- Omits `--rm` so you can still inspect the container if it stops during practice.

Check status:

```bash
docker ps --filter name=io-demo
docker logs --tail 5 io-demo
docker inspect --format 'Running={{.State.Running}} Tty={{.Config.Tty}} OpenStdin={{.Config.OpenStdin}}' io-demo
```

Expected output: container is `running`, with `Tty=true`, `OpenStdin=true`, and `main tick=...` lines. Tick numbers depend on timing.

### 5.2. Try `docker exec`: Spawn an Additional Shell

```bash
docker exec -it io-demo sh
```

Inside the newly opened shell, run:

```sh
echo "I am inside the exec process"
ps
pwd
exit
```

In `ps`, you will typically see the main `sh -c ...` process, the loop's `sleep` process, and the additional `sh` spawned by `docker exec`. Exact PIDs vary by timing and environment. `exit` closes the **additional** shell and returns you to the host terminal.

Verify after exiting:

```bash
docker ps --filter name=io-demo
docker logs --tail 3 io-demo
```

The container remains running because the main loop has not exited. The `echo` line from the `exec` shell appeared in the **exec session's** terminal, not automatically in the main logs read by `docker logs`. An exec process has its own I/O session; behavior differs only if a process intentionally routes output to the container's logging stream or main process streams.

### 5.3. Try `docker attach`: View the Main Program's Stream

```bash
docker attach io-demo
```

Your terminal displays `main tick=...` lines from the main process. No new `sh` shell is created because `attach` hooks into the active program's streams. Here the main process runs a continuous shell script—it is **not an interactive prompt waiting for commands**—so typing `ls` will not invoke `ls`.

To return to the host terminal **while keeping the container running**, press sequentially:

```text
Ctrl+P, then Ctrl+Q
```

This is the default **detach** key sequence for Docker attach sessions. It can be customized via `--detach-keys` or Docker CLI configuration. Some terminal emulators intercept certain shortcuts; test in an interactive terminal. Do not press `Ctrl+C` just to exit `attach` unless you know how the application handles signals.

Verify:

```bash
docker ps --filter name=io-demo
docker logs --tail 3 io-demo
```

You should still see the main process logging if detach succeeded. Pressing `Ctrl+C` can send `SIGINT` or trigger signal handling in the main process depending on TTY, terminal, `--sig-proxy`, and program settings—potentially stopping the container. Never assume `Ctrl+C` behaves like detach.

### 5.4. Try `docker logs`: Read Logs Without Touching `stdin`

```bash
docker logs --tail 10 --timestamps io-demo
docker logs -f --tail 5 io-demo
```

`docker logs` reads records supplied by Docker's logging driver, normally from the main process's stdout/stderr. `--tail` limits recent lines, `--timestamps` adds timestamps, and `-f` streams new lines. While running `docker logs -f`, pressing `Ctrl+C` stops watching **in the CLI**, without intending to signal the main process inside the container as `attach` might.

Note: readability and history retention with `docker logs` depend on the daemon's logging driver and configuration. Some drivers do not support reading logs the same way `json-file` or `local` do, and if an app writes to an internal file instead of stdout/stderr, `docker logs` will not collect that file automatically.

### 5.5. Inspect Processes and Clean Up the Example

```bash
docker top io-demo
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' io-demo
docker stop io-demo
docker ps -a --filter name=io-demo
docker rm io-demo
```

`docker top` lists active processes; `docker inspect` shows the main command configured at container creation. `docker stop` stops the main process using signals and a timeout, transitioning the container to `exited`; `docker rm` deletes the test container. The `alpine:3.20` image remains cached unless removed explicitly.

If the container already stopped before the final step, `docker stop io-demo` may report it is not running; inspect `docker ps -a` and `docker logs`, then remove it with `docker rm io-demo` instead of guessing the cause.

## 6. Using `docker exec` for Diagnostics

Common commands:

```bash
# Run a single command and print its output.
docker exec io-demo ps

# Open an interactive shell (if the image has /bin/sh).
docker exec -it io-demo sh

# Run multiple operations through an explicit shell.
docker exec io-demo sh -c 'pwd; ls -la /tmp'

# Choose a working directory for the new process.
docker exec -w /tmp io-demo pwd

# Set an environment variable only for the exec process.
docker exec -e CHECK_MODE=debug io-demo printenv CHECK_MODE
```

These examples assume `io-demo` is **running**; execute them before cleaning up in Section 5.5 or recreate the container.

`docker exec -e CHECK_MODE=debug` passes the variable only to the **newly created process**. It does not alter image `ENV` defaults, update the running main process's environment, or cause the main app to reload configuration. Likewise, `-w` sets the working directory only for the `exec` command, not for the main process.

If the image lacks `sh` or `bash` (such as distroless images), `docker exec -it CONTAINER sh` will fail. Use diagnostic tools already inside the image, `docker inspect`, `docker logs`, metrics, or platform-supported debug helpers. Avoid modifying production images just to add a shell when safer observability options exist.

### 6.1. Detached `exec` Processes

```bash
docker exec -d io-demo sh -c 'date > /tmp/last-check.txt'
```

`-d` tells the Docker CLI not to wait for the secondary process's output. It still runs **inside the live container**, without becoming the main process or changing the container's startup command. When you need to know whether an operation succeeded, prefer foreground execution or explicit exit-status/log recording rather than assuming a detached command succeeded just because the CLI accepted it.

### 6.2. When Is `docker exec -it` Inappropriate?

In CI automation, terminals usually lack a real TTY. Passing `-t` can cause `the input device is not a TTY`. When simply running a command for output, use:

```bash
docker exec io-demo ls /tmp
```

To pass stdin via a pipe, use `-i` without requesting a TTY. Allocate a TTY only when a program genuinely requires interactive terminal capabilities. Choosing accurately avoids encoding artifacts, control characters, or TTY-altered output.

## 7. When Should You Use `docker attach`?

`attach` is appropriate when **you intentionally need to connect to the main program's I/O session**, for example:

- A container started with `-it` runs an interactive shell as its main process and you want to reconnect to that exact shell.
- An operational CLI program genuinely reads interactive commands from stdin and you understand the effects of sending input/signals to it.
- A debugging session requires direct visibility into the main process's terminal output while you accept the implications of attaching a terminal.

For web servers, workers, and background services, watching logs with `docker logs -f` and inspecting via `docker exec` is far safer and easier to control.

### 7.1. Attaching to a Main Shell vs. Exec-ing a New Shell

Create a container whose main process is a shell:

```bash
docker run -dit --name primary-shell alpine:3.20 sh
docker attach primary-shell
```

In this attached session, you are controlling the **main shell**. If you run:

```sh
pwd
exit
```

`exit` terminates the PID 1 shell process, stopping the container. To leave the shell and keep the container alive for later reconnection, use `Ctrl+P` followed by `Ctrl+Q` instead of `exit`.

If you detached without exiting the main shell, you can reattach later with `docker attach primary-shell`. When finished, stop and remove the container from the host terminal:

```bash
docker stop primary-shell
docker rm primary-shell
```

If you typed `exit` and the container stopped, inspect `docker ps -a` and then remove the container. In production applications, attaching to a primary shell carries real risk because an accidental `exit` or signal can take down the entire service.

### 7.2. Attach-Related Options

```bash
docker attach --no-stdin io-demo
docker attach --detach-keys="ctrl-]" io-demo
```

- `--no-stdin` avoids forwarding stdin to the main process while attached, useful when you only want to observe output.
- `--detach-keys` overrides the detach key combination if the default conflicts with your terminal.
- `--sig-proxy` controls whether signals received by the Docker CLI are proxied to the main process; with TTYs, signal delivery also depends on terminal handling.

Run the two examples above **one after the other** while `io-demo` is still alive, detaching between each test. When you only need to watch logs, `docker logs -f` is usually sufficient and far less intrusive.

## 8. Comparing `docker attach`, `docker logs -f`, and `docker exec -it`

These three commands are often confused because all three print output in your terminal:

| Goal | Recommended Command | Why |
|---|---|---|
| Read recent log lines | `docker logs --tail 50 web` | Provides stored history based on logging driver retention. |
| Stream new logs without sending input | `docker logs -f --tail 20 web` | Streams via logging subsystem; `Ctrl+C` stops watching cleanly. |
| Run `ps` or `ls` inside a container | `docker exec web ps` or `docker exec web ls /` | Starts an isolated process to run the requested command. |
| Open a temporary inspection shell | `docker exec -it web sh` | Launches a new shell without taking over the main session. |
| Reconnect to an existing primary shell | `docker attach primary-shell` | Connects to stdin/stdout/stderr of the main shell. |
| Send stdin to a main program reading stdin | `docker attach` (after checking config) | Interacts directly with the active main process. |
| Capture exit code of a diagnostic command | `docker exec web COMMAND` (without `-d`) | Exec session exit status reflects the executed command. |

`docker attach` may show a bit of buffered output upon connecting, yet it **is not a tool for reading full log history**. `docker logs` reads via the logging driver; `docker exec` has its own stdout/stderr stream for the new command. Each has distinct data sources and operational risks.

## 9. Production Risks and Operating Principles

Before touching a container serving live traffic, define your objective: read logs, inspect state, or control the main process.

### 9.1. `exec` Shares Resources and Privileges

A `docker exec` shell can read config files, available environment variables, volume data, open connections, or edit files in the container's writable layer according to its privileges. Thus, anyone with Docker Engine/socket access holds substantial power over workloads; on rootful Docker daemons, socket access is highly sensitive to host security.

Enforce least privilege, audit actions, and minimize mutating commands. For quick checks, stick to read-only commands like `ps`, `cat /proc/1/status`, or directory listings; avoid installing packages or "hot-patching" production containers outside your build and release pipeline.

Options like `docker exec --user` pick the user for the secondary process, though allowed users and filesystem access still depend on container/daemon settings. Never escalate privileges unnecessarily just to run a basic check.

### 9.2. Attach Can Disrupt the Main Process

If the main program reads stdin, attaching can directly interfere with application control flow. If the terminal forwards `Ctrl+C` or other signals to the main process, the app may shut down. Some programs also print sensitive prompts or output upon attach, requiring access controls.

For production containers, rely primarily on designed observability interfaces: structured logs, metrics, healthchecks, tracing, and controlled diagnostic tools. `attach` belongs mostly to programs intentionally designed for interactive stdin operation.

### 9.3. Never Treat `exec` as Persistent Configuration Management

`docker exec web sed -i ...` edits a file in one container's writable layer without updating source code or the image. When a new container is deployed from the old image, the manual edit disappears. Update the Dockerfile, config/volume data, and release pipeline, then deploy a new container so deployments remain reproducible and rollback-safe.

## 10. Common Errors and How to Check Them

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `docker exec ... sh` reports executable not found | Image lacks `sh`/`bash` or path is wrong | Inspect image and available binaries; rely on `docker logs`/`inspect` or external debug helpers. |
| `docker exec` reports container is not running | Container stopped, restarting, or not runnable | `docker ps -a`, `docker logs`, `docker inspect`; diagnose why main process exited. |
| `docker exec -it` reports input device is not a TTY | Running in CI/non-TTY terminal | Drop `-t` for automated runs; keep `-i` only if stdin is actually needed. |
| `docker attach` shows logs only, ignores `ls` | Main process is a server/worker not reading shell commands from stdin | Use `docker exec -it CONTAINER sh` if a new shell is needed. |
| Container stops right after leaving attach | Typed `exit` in primary shell or sent signal stopping main process | Check `docker ps -a`, exit code, and logs; use detach keys to leave without stopping. |
| `Ctrl+C` stopped the service | Signal reached main process or terminal sent control char | Use `Ctrl+P` then `Ctrl+Q` to detach; use `docker logs -f` to watch logs. |
| `echo` output from `exec` missing in `docker logs` | Exec output stays in its own I/O session, separate from main logger | Read output directly in the exec terminal; use proper logging for persistent records. |
| `docker attach` cannot show older logs | Attach connects to current I/O, not full log history | Use `docker logs --since ... --tail ...` or centralized logging. |
| `docker logs` has no data | App writes to private file, logging driver differs, or logs rotated/deleted | Check log driver, app output config, and retention policy. |
| `exec` succeeded yet app behavior unchanged | Exec process is separate from PID 1; exec env does not change main env | Update official runtime config and recreate container if needed. |
| Attach is not interactive as expected | Container lacks open stdin/TTY or app ignores input | Inspect `Config.Tty` and `Config.OpenStdin` via `docker inspect`; configure interactive mode properly. |

Read-only host-side diagnostics that do not alter container state:

```bash
docker ps -a --filter name=io-demo
docker inspect --format 'Status={{.State.Status}} PID={{.State.Pid}} Tty={{.Config.Tty}} OpenStdin={{.Config.OpenStdin}}' io-demo
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' io-demo
docker logs --tail 50 --timestamps io-demo
docker top io-demo
```

`docker top` works only while the container is running; `docker logs` and `docker inspect` generally still work on stopped containers **as long as they have not been removed**. Therefore, when debugging startup crashes, consider temporarily omitting `--rm` to preserve test container state and logs.

## 11. Self-Check Exercises

1. A container runs a web server as PID 1. To inspect files in `/etc` without stopping the server, should you use `docker exec` or `docker attach`? Why?
2. Does `docker exec -it web sh` create a new container, start an additional process, or attach to an existing process?
3. Why does running `exit` after `docker exec -it web sh` usually keep the container alive, whereas `exit` inside a primary shell accessed via `attach` can stop the container?
4. When attached, which default key sequence returns you to your terminal while keeping the container running?
5. How do `docker attach web` and `docker logs -f web` differ regarding stdin/signal forwarding and reading log history?
6. Why doesn't text printed by `echo` inside a `docker exec` shell automatically appear in `docker logs`?
7. In automation, why prefer `docker exec CONTAINER COMMAND` over `docker exec -it` when no interactive terminal is needed?
8. If `docker exec` reports the container is not running, which commands identify the exit code and why the main process stopped?
9. An engineer edits a file inside a container with `exec`, and later the container is replaced by a fresh instance from the old image. What happens to that edit?
10. When is `attach` a better fit than `exec`? State the requirements for the main program and stdin.

### Answer Guide

- **Q1–2:** Use `exec` to run a new command inside the existing container; it does not create a second container or replace PID 1.
- **Q3–4:** `exit` in an exec shell closes the secondary process; `exit` in a primary shell can stop the container. Detach normally uses `Ctrl+P` followed by `Ctrl+Q`.
- **Q5–6:** `attach` connects to primary I/O; `logs -f` streams logger output; exec output uses its own session and does not automatically enter the main process's logs.
- **Q7–8:** Avoid requesting a TTY in non-interactive runs; when the main process has exited, inspect `docker ps -a`, `docker inspect`, and `docker logs`.
- **Q9–10:** Direct edits via exec are not baked into the image. `attach` fits when interacting directly with the stdin/stdout of the already-running main program.

Understanding `exec`, `attach`, and `logs` lets you choose the right way to observe, inspect, and interact with containers. It is a foundational skill for diagnosing Docker issues while controlling impact on live serving processes and runtime data.
