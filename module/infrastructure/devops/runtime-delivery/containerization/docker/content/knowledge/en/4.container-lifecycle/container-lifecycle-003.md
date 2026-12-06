# Interactive Execution, TTY Allocation, and Detached Mode with -i, -t, and -d

When running a container with Docker, we must decide **how the process inside the container receives input, where it sends output, and whether the Docker CLI continues holding the terminal**. Three `docker run` flags address three distinct needs: `--interactive` (`-i`), `--tty` (`-t`), and `--detach` (`-d`).

This is foundational knowledge for the **container lifecycle**. Choosing the right execution mode lets you open a shell for troubleshooting, feed data into a program from a pipeline, launch an HTTP service in the background, read logs, and stop applications safely. When combined with Dockerfiles, BuildKit, images, networks, volumes, and Docker Compose, these options also affect test automation, deployment, and application observability in operations.

After this lesson, you will be able to:

- Distinguish **STDIN**, **STDOUT**, **STDERR**, and **pseudo-TTY** when running processes inside a container.
- Explain accurately the independent effects of `-i`, `-t`, and `-d`, and how they combine into `-it` or `-dit`.
- Run an interactive shell, pipe data from a pipeline, and launch a web service in detached mode.
- Distinguish `docker attach`, `docker exec -it`, and `docker logs`, avoiding accidentally stopping the main process.
- Track container state, exit codes, and termination behavior; troubleshoot common issues in CI and on Docker Desktop.

## 1. Three Concepts Before Using the Flags

Every container has a **main process** specified by the image's `ENTRYPOINT`/`CMD` or command arguments provided at runtime. When the main process exits, the container transitions to `Exited`; Docker does not keep a container `Running` merely because it was started with `docker run`.

A process has three standard streams:

| Stream | File descriptor | What is it used for? |
| --- | --- | --- |
| **STDIN** | `0` | Receives input data, such as user-typed lines or piped input |
| **STDOUT** | `1` | Prints normal output, responses, application logs |
| **STDERR** | `2` | Prints errors, warnings, or diagnostic information |

In a terminal environment, a **TTY** provides terminal-device behavior: an application can detect interactive user presence, render prompts, support line control, colors, or line-editing features. Docker allocates a **pseudo-terminal (PTY)** for the container process when `-t` is used. A PTY is different from simply keeping STDIN open: a program can read data via a pipe without having a terminal screen.

~~~mermaid
flowchart LR
    A["Terminal, script, or CI on host"] --> B["Docker CLI"]
    B --> C["Docker Engine"]
    C --> D["Container: main process (PID 1)"]
    E["STDIN (fd 0)"] --> D
    D --> F["STDOUT (fd 1)"]
    D --> G["STDERR (fd 2)"]
    H["-i: keep STDIN open"] -.-> E
    I["-t: allocate pseudo-TTY"] -.-> D
    J["-d: CLI returns immediately"] -.-> B
~~~

**Keep the distinction clear:** `-i` governs input connectivity, `-t` governs whether the process gets a terminal device, and `-d` governs whether the Docker CLI **detaches** from the container after startup. They address separate concerns and can be combined.

## 2. Quick Comparison of `docker run` Modes

| Invocation | STDIN | Pseudo-TTY | Docker CLI | Suitable use cases |
| --- | --- | --- | --- | --- |
| `docker run IMAGE COMMAND` | Not kept open for interaction | No | Waits for process and prints output | One-off commands, short jobs |
| `docker run -i IMAGE COMMAND` | Kept open | No | Usually waits and forwards data | Pipes, batch input, reading from STDIN |
| `docker run -t IMAGE COMMAND` | Not automatically kept open | Yes | Usually waits | Programs needing TTY formatting without input |
| `docker run -it IMAGE sh` | Kept open | Yes | Attaches to interactive session | Shells, REPLs, manual diagnostics |
| `docker run -d IMAGE COMMAND` | Closed for interaction by default | No | Returns container ID immediately | Web servers, workers, long-running daemons |
| `docker run -dit IMAGE sh` | Kept open | Yes | Returns container ID immediately | Keeping a background shell ready to `attach` later |

The flags have equivalent long forms:

~~~bash
docker run --interactive --tty alpine:3.21 sh
docker run -it alpine:3.21 sh

docker run --detach nginx:alpine
docker run -d nginx:alpine
~~~

Both commands in each pair are equivalent regarding those options. The image name, command, and arguments inside the container go **after** the `docker run` flags.

Do not equate `-it` with "running a container" or `-d` with "an active container." In both cases, the container stays running only as long as its main process stays alive. For example, `docker run -d alpine:3.21 echo done` exits very quickly because `echo` completes immediately.

## 3. Preparing the Practice Environment

You need a running Docker Engine, the Docker CLI, and registry connectivity to pull images for the first time. You can practice in a Linux/macOS terminal or PowerShell/Windows Terminal with Docker Desktop.

~~~bash
docker version
docker info
docker pull alpine:3.21
docker pull nginx:alpine
~~~

`docker version` must show both **Client** and **Server** sections. If only Client appears, start Docker Engine or Docker Desktop and check your Docker context before continuing.

In these examples, `alpine:3.21` is a small Linux image with a shell and basic utilities; `nginx:alpine` illustrates a long-running service. Tags are for practice only; in release workflows, image versions should be managed and can be pinned by digest after testing.

All example commands only affect practice containers named `demo-shell`, `demo-web`, and `demo-job`. If those names already exist, inspect with `docker ps -a` before deciding to remove or rename them. Never remove containers holding important data.

## 4. `-i`: Keep STDIN Open to Pass Input

`-i` stands for `--interactive`. It instructs Docker to **keep the container's STDIN open**, even when no terminal is directly attached. This flag does not create a TTY on its own and does not necessarily mean the container displays a command prompt.

### 4.1. Using a pipeline from the host

Example in PowerShell, Bash, or zsh:

~~~bash
echo hello | docker run --rm -i alpine:3.21 cat
~~~

Expected output:

~~~text
hello
~~~

What happens: the host produces the line `hello` and pipes it to the Docker CLI; thanks to `-i`, Docker forwards that data into STDIN of `cat` inside the container; `cat` copies input to STDOUT. When the pipe closes, `cat` sees EOF and exits, after which `--rm` automatically removes the container.

Try the same command **without `-i`**:

~~~bash
echo hello | docker run --rm alpine:3.21 cat
~~~

Typically the container receives no piped data on STDIN and `cat` exits without printing `hello`. This is a difference in data piping, not a difference in the image.

Useful cases for `-i`: testing programs that read JSON or CSV from STDIN, passing input to a text-processing tool, feeding commands via pipe, and running CI tasks. When using input redirection or pipelines, **only `-i`** is normally sufficient; a TTY is not needed.

### 4.2. Distinguishing from `--rm`

`--rm` has nothing to do with interactive mode: it simply tells Docker to automatically delete the container once its main process exits. This flag suits short tasks and one-off experiments. If you want to keep an exited container to inspect its status or exit code with `docker inspect`, omit `--rm` and run `docker rm` manually when done.

## 5. `-t`: Allocate a Pseudo-TTY for the Process

The `-t` (`--tty`) flag makes the program inside the container see a terminal. This affects calls such as `isatty()` and how programs format their output.

Compare:

~~~bash
docker run --rm alpine:3.21 tty
docker run --rm -t alpine:3.21 tty
~~~

The first command usually prints `not a tty` and returns a failure code because STDIN is not attached to a terminal device; the second typically prints a PTY path such as `/dev/pts/0`. The exact path varies per container. This is an intentional test: failure of the first command is expected.

Because `-t` creates a PTY, applications can:

- Display prompts or colors as if running in a terminal.
- Use certain input behaviors, window sizing, and line-editing features.
- Alter buffering or log presentation compared to writing to a pipe.

**A TTY does not mean STDIN is open.** Using `-t` alone may allocate a terminal yet still fail to accept interactive input as desired. For shells, REPLs, or tools requiring continuous input, it must generally be paired with `-i`.

In addition, with a PTY, stdout and stderr are typically merged into the terminal stream. Carriage returns, color codes, and terminal control sequences can appear in the output. Therefore, avoid blindly adding `-t` to CI tasks that parse JSON, CSV, or compare output byte-for-byte.

## 6. `-it`: Open an Interactive Shell in a Container

This is the most common combination when learning Docker or exploring an image:

~~~bash
docker run --rm -it alpine:3.21 sh
~~~

Once the command runs, the prompt looks something like `/ #`. You are now entering commands inside the **container's** shell:

~~~sh
pwd
hostname
ps
echo "Hello from container"
exit
~~~

The `exit` command is typed **inside the container shell**. When the shell is the container's main process, exiting the shell transitions the container to `Exited`; because `--rm` was used, the container is automatically deleted afterward.

### 6.1. What happens when pressing control keys?

| Action in an interactive shell | Typical behavior |
| --- | --- |
| Type a command and press Enter | Shell executes the command and prints output |
| `exit` | Exits the shell; if it is the main process, the container stops |
| `Ctrl+D` | Sends EOF in the terminal; at a shell prompt this usually exits |
| `Ctrl+C` | Sends interrupt signal to the foreground process; effect depends on process/shell |
| `Ctrl+P` then `Ctrl+Q` | Docker's default detach sequence: leaves the attach session without intentionally terminating the main process |

Do not treat `Ctrl+C` as a way to "exit Docker while keeping the container running." If you want to leave a session while the container keeps running, use the detach sequence. Exact key behavior also depends on the application, operating system, and terminal in use.

### 6.2. Practice detaching and re-attaching

To observe a container that is not deleted immediately upon leaving the terminal, run **without `--rm`**:

~~~bash
docker run -it --name demo-shell alpine:3.21 sh
~~~

At the prompt inside the container, type:

~~~sh
echo "Shell is running"
~~~

Then press **Ctrl+P**, followed by **Ctrl+Q** (a key sequence, not literal text). The Docker CLI returns to the host terminal while the container's shell keeps running.

From the host terminal:

~~~bash
docker ps --filter name=demo-shell
docker attach demo-shell
~~~

You are returned to the exact same shell session. Use `exit` inside the shell to terminate the main process; back on the host, check its status and clean up:

~~~bash
docker ps -a --filter name=demo-shell
docker rm demo-shell
~~~

If attached from a terminal that does not support the detach sequence as expected, you can open a **second terminal** and use `docker ps` and `docker exec` to inspect. There is no need to keep creating new containers while the old session is still running.

## 7. `-d`: Background Execution Without Creating a Fake Daemon

`-d` stands for `--detach`. Docker creates and starts the container, then returns the **container ID** instead of keeping the process output attached to the current terminal. Whether the container keeps running still depends on the main process.

### 7.1. Running a web server in detached mode

~~~bash
docker run -d --name demo-web -p 127.0.0.1:8088:80 nginx:alpine
docker ps --filter name=demo-web
docker logs --tail 30 demo-web
~~~

Open `http://127.0.0.1:8088` in a browser on the host. If you see the Nginx welcome page, the web server inside the container is accepting connections through the published port. `127.0.0.1:8088:80` means port `8088` on the host loopback forwards to port `80` of the container. Only use public bind forms when external clients outside the host truly need access.

Follow logs in real time:

~~~bash
docker logs -f --tail 20 demo-web
~~~

Pressing **Ctrl+C** on `docker logs -f` only ends the log-following session; the web server process inside the container keeps running. Verify again with `docker ps`.

Open an auxiliary shell to inspect the running container:

~~~bash
docker exec -it demo-web sh
~~~

Inside that shell you can run:

~~~sh
pwd
ls /usr/share/nginx/html
exit
~~~

Here `exit` closes **the auxiliary shell created by `docker exec`**, without stopping the main Nginx process. Finally, stop and remove the practice container:

~~~bash
docker stop demo-web
docker rm demo-web
~~~

### 7.2. Why can `docker run -d` exit immediately?

Try running a short task:

~~~bash
docker run -d --name demo-job alpine:3.21 echo done
docker ps
docker ps -a --filter name=demo-job
docker logs demo-job
docker inspect --format '{{.State.ExitCode}}' demo-job
docker rm demo-job
~~~

The `demo-job` container typically enters `Exited (0)` because `echo done` succeeded and finished. This is **not a bug** with `-d`. The Docker CLI returning immediately does not mean Docker Engine will keep the container alive indefinitely.

For a service to run continuously, the application must maintain a **foreground process as PID 1**. For example, the official Nginx image configures its server process suitably for containers. Do not use infinite loops or `tail -f /dev/null` to hide that the main application has exited; fix the root cause of the application exiting.

### 7.3. Can `-i`, `-t`, and `-d` be combined?

Yes. For example:

~~~bash
docker run -dit --name demo-shell alpine:3.21 sh
docker ps --filter name=demo-shell
docker attach demo-shell
~~~

`-dit` creates a shell with STDIN open and a TTY, while the Docker CLI detaches immediately after startup. When you `attach`, you can interact with that shell; use `Ctrl+P` then `Ctrl+Q` to detach. Clean up the container from the host terminal after practicing:

~~~bash
docker stop demo-shell
docker rm demo-shell
~~~

This illustrates the flag combination. For a typical background service, `docker run -d` is sufficient; allocating a TTY to a server application is generally unnecessary and can alter log formatting.

## 8. Distinguishing `attach`, `exec`, `logs`, and `start`

Many incidents happen because "entering a container" is confused with "attaching to the main process."

| Command | What does it do? | When to use? | Notes |
| --- | --- | --- | --- |
| `docker attach NAME` | Connects terminal STDIN/STDOUT/STDERR to the container's **running main process** | Returning to a main shell session or watching main process interaction | Does not start a new shell; control keys may affect the main process |
| `docker exec -it NAME sh` | Launches a **new shell process** inside a running container | Debugging filesystem, network, config, processes | Exiting the auxiliary shell does not stop the main process |
| `docker logs NAME` | Reads logs collected by the logging driver, primarily from main process stdout/stderr | Inspecting service errors without attaching a terminal | Not a shell tool; logs may not include output from an interactive `exec` session |
| `docker start NAME` | Restarts an already-created, stopped container | Re-running a container while keeping creation-time configuration | Does not create a new image or container |
| `docker start -ai NAME` | Starts and attaches, also opening STDIN for an appropriately created session | Returning to a previously stopped interactive container | Does not turn a non-TTY container into a TTY container |

For example, running `docker attach demo-web` on Nginx does not turn the container into a terminal shell. It merely attaches to the web server process streams, and certain keystrokes/signals are forwarded to that process. To inspect a running service, prefer `docker logs` or `docker exec -it`.

If a container is already in the `Exited` state, `docker exec` fails because no main process is running. You can inspect the cause with `docker logs NAME` and `docker inspect NAME`, then consider `docker start NAME` or recreating the container with corrected settings.

## 9. Execution Modes and Container Lifecycle

From Docker Engine's perspective, container state does not depend on whether the Docker CLI currently has a terminal open:

~~~mermaid
flowchart TD
    A["Image"] -->|"docker create / docker run"| B["Created"]
    B -->|"docker start (docker run auto-starts)"| C["Running"]
    C -->|"PID 1 exits or docker stop"| D["Exited"]
    D -->|"docker start"| C
    D -->|"docker rm"| E["Removed"]
    C -->|"docker rm -f (force stop/remove)"| E
~~~

Monitoring commands:

~~~bash
docker ps
docker ps -a
docker inspect --format '{{.State.Status}}' demo-job
docker inspect --format '{{.State.ExitCode}}' demo-job
~~~

The two `inspect` commands only work while `demo-job` still exists; if `--rm` or `docker rm` was used, there is no object left to inspect. Common states are `created`, `running`, `exited`; error/other states such as `restarting`, `paused`, or `dead` may appear depending on circumstances.

**Exit codes** reflect the outcome of the main process: typically `0` indicates successful completion; non-zero indicates an error by application convention. When a process is terminated by a signal, the exit code depends on signal handling and the runtime; check logs/inspect to determine the cause. `-d` mode does not turn a process failure into a success.

**Graceful stopping:** `docker stop` sends the stop signal configured in the image (usually `SIGTERM` on Linux by default), waits a grace period, and may force-kill if the process does not exit. Server applications should catch the signal and cleanly close connections and resources. `docker kill` is typically used when immediate termination is required. These commands differ from `Ctrl+C` in a terminal session, especially when a TTY or child processes are involved.

**Restart policy:** `-d` provides no auto-restart capability. Depending on the environment, you can configure `--restart unless-stopped` or an orchestrator; a restart policy does not fix recurring configuration errors. Do not combine `--rm` with a restart policy because the two mechanisms serve conflicting lifecycle goals and Docker disallows that combination.

## 10. Applying This in Docker Compose and Automation Environments

In Compose, certain properties have corresponding meanings:

| Docker CLI | Docker Compose | Meaning |
| --- | --- | --- |
| `docker run -i` | `stdin_open: true` | Keeps STDIN open |
| `docker run -t` | `tty: true` | Allocates a TTY |
| `docker run -it` | `stdin_open: true` and `tty: true` | Suitable for apps needing an interactive terminal |
| `docker run -d` | `docker compose up -d` or `docker compose run -d` | Runs detached from the invoking terminal |
| `docker exec -it NAME sh` | `docker compose exec SERVICE sh` | Opens an auxiliary command/shell inside a running service container |

Create a dedicated practice directory and save `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8088:80"

  console:
    image: alpine:3.21
    command: sh
    stdin_open: true
    tty: true
    profiles:
      - tools
~~~

Run:

~~~bash
docker compose up -d web
docker compose ps
docker compose run --rm console
~~~

Once Compose opens the `console` shell, enter `echo hello` and then `exit`. The `web` service remains running. `profiles` keeps `console` as a utility service that does not automatically start during a regular `docker compose up`. When `console` is explicitly specified in `docker compose run`, Compose allows launching that utility session.

Continue from the host terminal:

~~~bash
docker compose exec web ls /usr/share/nginx/html
docker compose logs --tail 20 web
docker compose down
~~~

**In CI/CD:** shells executing pipeline commands typically lack an interactive terminal. Use `docker run --rm IMAGE COMMAND` for jobs needing no input, or `-i` if data must be piped via STDIN. Avoid `-it` when CI lacks a TTY, as it can trigger `the input device is not a TTY`. With Compose, `docker compose exec -T` disables pseudo-TTY allocation when invoking automated commands from scripts.

A container run in CI solely to execute tests generally needs to **exit with the proper error code** so the pipeline knows whether it passed or failed; it usually does not need `-d`. Conversely, integration tests may start a database/web server in detached mode, run the test suite, and then tear down the related containers.

## 11. Common Issues and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Used `-d` but `docker ps` does not show the container | Main process completed or crashed immediately | Run `docker ps -a`, `docker logs NAME`, `docker inspect`; fix command/entrypoint |
| Shell container exits immediately when run without `-i` | STDIN is not kept open; shell hits EOF | For interactive typing, run `-it`; for pipelines reading STDIN, use `-i` |
| `the input device is not a TTY` | Attempted `-it` from CI or a non-TTY terminal | Drop `-t` and keep `-i` if providing input; use `docker compose exec -T` |
| Ran `-t` but cannot type commands | TTY exists but STDIN is not open interactively | Add `-i`; use `-it` with a real terminal |
| Ran `attach` but got no prompt | Main process is a web server or other program, not a shell | Use `docker exec -it NAME sh` to open an auxiliary shell |
| Exiting the shell stops the container | That shell is PID 1 | Use `Ctrl+P` then `Ctrl+Q` to detach, or run the main service properly |
| Pressing `Ctrl+C` while following logs / attached | `logs -f` only stops following, whereas `attach` can forward signals to the main process | Distinguish the two commands; use `logs` when you only want to observe |
| `docker exec` reports container is not running | Container is in `Exited` | Check `ps -a`, `logs`, and exit code; restart or fix configuration |
| `exec ... sh` reports shell not found | Minimal image lacks `sh`/`bash` at expected path | Check image documentation; use approved debug tooling instead of assuming every image includes a shell |
| `port is already allocated` | Host port is already used by another service/container | Change `8088` to an unused port; inspect `docker ps` and host processes |
| `docker logs` has weird colors/control characters | Application ran with a PTY so output has terminal formatting | Do not allocate `-t` for jobs/services that do not need a TTY; configure machine-readable logging |
| Works on laptop but fails in CI | CI lacks TTY, differs in architecture, permissions, or Docker Engine setup | Decouple input steps from a terminal; check platform, daemon, env vars, and exit codes |

### Frequently Confused Questions

**Does using `-d` alone make an application auto-restart?** No. `-d` only changes how the Docker CLI attaches to the container; restart policies and orchestration are separate concerns.

**Is `-it` required to access a container's network or volumes?** No. Networking, mounts, and port publishing are configured independently of TTY/STDIN. `docker run -d -p ...` still serves HTTP normally.

**Why shouldn't `docker attach` be used to debug a service?** `attach` connects to the main process; it does not spawn a shell. `docker exec -it` creates a separate diagnostic process and is generally safer when reading files or running commands.

**Should `-it` be used in production deployments?** For web servers, workers, and automated tasks, a TTY is generally unnecessary. Have the main process log to STDOUT/STDERR, handle stop signals, and expose health checks. Open interactive shells only for incident troubleshooting per operational policies and access controls.

**What security points should be noted?** An interactive terminal is not a security boundary. `docker exec` and daemon access grant powerful capabilities; enforce least privilege, avoid `--privileged` containers or mounting the Docker socket, keep secrets out of command history, and use proper secret management.

## 12. Comprehensive Exercises

### Exercise A: Data via STDIN

1. Run `echo hello | docker run --rm -i alpine:3.21 cat` and confirm the output is `hello`.
2. Omit `-i` and run it again. Explain why the process no longer receives the piped line.
3. Run the two `tty` commands with and without `-t`. Compare the results to demonstrate the effect of a PTY.

### Exercise B: Interactive session and detach

1. Run `docker run -it --name demo-shell alpine:3.21 sh`.
2. Inside the container, run `hostname`, `ps`, and `echo "hello"`.
3. Press `Ctrl+P` then `Ctrl+Q` to detach; on the host run `docker ps` and confirm the shell is still running.
4. Use `docker attach demo-shell`, then type `exit` to terminate the main process.
5. Run `docker ps -a`, observe the `Exited` state, and remove the container with `docker rm demo-shell`.

### Exercise C: Background service and auxiliary shell

1. Run `docker run -d --name demo-web -p 127.0.0.1:8088:80 nginx:alpine`.
2. Open `http://127.0.0.1:8088` to verify host → container connectivity.
3. View `docker logs demo-web`, then use `docker exec -it demo-web sh` to inspect files inside the container. Type `exit` and confirm `docker ps` still shows Nginx.
4. Stop with `docker stop demo-web` and then remove with `docker rm demo-web`.
5. Run the `demo-job` example once, inspect `Exited (0)`, and explain why `-d` did not keep the container running.

### Completion Criteria

This practice is complete when you can explain why `-i` differs from `-t`, when `-it` is needed, why `-d` can still result in `Exited`, and the differing effects of `attach`, `exec`, and `logs`. You should also know how to leave a shell session while keeping the container running, read exit codes, and stop services cleanly. These are core skills before automating tests, optimizing images, configuring Docker Compose, or operating containers in deployment environments.

### References

- [Docker: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker: docker container attach](https://docs.docker.com/reference/cli/docker/container/attach/)
- [Docker: docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Docker: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Compose: Define services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
