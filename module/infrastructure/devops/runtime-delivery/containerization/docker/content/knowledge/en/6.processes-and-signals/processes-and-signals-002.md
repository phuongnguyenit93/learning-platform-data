# Exec Form and Shell Form When Launching Processes

## 1. Why Do the Two Launch Forms Produce Different Behavior?

Every Linux container requires a program to act as its **main process**. Docker Engine reads the image configuration, combines it with `docker run` options, and instructs the runtime to create the process. How a Dockerfile expresses the startup command affects the executable, argument list, environment variable expansion, process tree, and how the application receives signals when stopping.

Dockerfiles have two common forms for `CMD` and `ENTRYPOINT`:

- **Exec form:** a JSON array, for example `ENTRYPOINT ["python", "-u", "/app/app.py"]`. Docker passes the elements to the executable **without automatically starting a shell**.
- **Shell form:** a command string, for example `ENTRYPOINT python -u /app/app.py`. For Linux images, the command is processed through the default shell, typically `/bin/sh -c`.

Both syntaxes may launch Python, but shell form can introduce an extra shell as PID 1, and that shell may fail to forward stop signals to the child application. Exec form does not automatically evaluate shell features such as `$VAR`, `&&`, or `>` redirection. This matters especially for long-running services, job workers, and deployments requiring graceful shutdown.

```mermaid
flowchart TD
    A["Docker Engine reads ENTRYPOINT and CMD"] --> B{"Syntax?"}
    B -->|Exec form| C["Executable + argv list"]
    B -->|Shell form| D["Shell parses command string"]
    C --> E["Main process inside container"]
    D --> F["Shell may spawn child application process"]
    F --> E
    E --> G["Receives signals, exits, returns exit code"]
```

**Scope:** Examples in this lesson use Linux containers. On Docker Desktop for Windows/macOS, Linux containers still run inside an environment with a Linux kernel; Windows containers have different shells, process models, and signal handling.

## 2. Exec Form: Program and Arguments Are Clearly Delimited

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--port", "8080"]
```

If not overridden at runtime, the program receives:

```text
argv[0] = "python"
argv[1] = "-u"
argv[2] = "/app/app.py"
argv[3] = "--port"
argv[4] = "8080"
```

In this case, Python is executed directly as requested by Docker; `--port` and `8080` are two arguments that the application must understand. Docker **does not perform any further parsing** of argument contents according to shell syntax.

### 2.1. Exec Form Requires a Valid JSON Array

```dockerfile
# Valid: elements are double-quoted JSON strings.
CMD ["echo", "Xin chao Docker"]

# Not valid JSON:
# CMD ['echo', 'Xin chao Docker']

# Wrong intent: the entire string below becomes the executable name.
# CMD ["python app.py --port 8080"]
```

The example `["echo", "Xin chao Docker"]` passes a single argument containing spaces to `echo`. If you combine multiple words in the first element, Docker will not split that element into an executable and arguments.

### 2.2. Exec Form Does Not Automatically Expand Environment Variables

```dockerfile
ENV PORT=8080
CMD ["echo", "$PORT"]
```

The argument `"$PORT"` is passed literally to `echo`. There is no shell performing variable expansion at runtime, so this example typically prints `$PORT` rather than `8080`.

The cleanest approach is for the application itself to read the variable:

```python
import os

port = int(os.environ.get("PORT", "8080"))
```

When shell expansion is genuinely needed, you can **explicitly invoke a shell** inside exec form:

```dockerfile
CMD ["/bin/sh", "-c", "echo \"PORT=$PORT\"; exec python /app/app.py --port \"$PORT\""]
```

This example assumes the application supports `--port` and the image includes `/bin/sh`. The shell reads the `PORT` variable, and then `exec` replaces the shell with Python; thus the application becomes the main process after the expansion step.

## 3. Shell Form: The Shell Processes the Command String

```dockerfile
CMD echo "hello" && date
```

On a Linux image, this form is typically equivalent to:

```text
/bin/sh -c 'echo "hello" && date'
```

The shell handles quoting, `$VAR` expansion, `*.log` globbing, `|` pipelines, `&&` command chaining, and `>` redirection.

| Characteristic | Exec form | Shell form |
|---|---|---|
| Declaration | `["python", "app.py"]` | `python app.py` |
| Automatic shell | No | Usually uses `/bin/sh -c` on Linux |
| Argument boundaries | By each JSON array element | By shell parsing and quoting rules |
| `$PORT` variable expansion | Not expanded automatically | Yes, with appropriate shell syntax |
| Pipelines/redirection | Not handled automatically | Handled by the shell |
| PID 1 | Executable is usually main process if no init is used | Shell may be PID 1 and spawn a child process |
| Stop signal delivery | Can be sent directly to the executable | Depends on how the shell runs/forwards signals |
| Appending runtime args to ENTRYPOINT | Supported by exec-form ENTRYPOINT | Shell-form ENTRYPOINT does not append args this way |

Some shells optimize the final command by replacing themselves with the executable. Therefore, **do not assume** every shell form always creates one extra process; verify with `docker top`. When predictable behavior is required, choose exec form or use explicit `exec`.

### 3.1. The Shell Inside the Image Differs from the Host Shell

Even if you type `docker build` in PowerShell, shell-form `CMD` and `ENTRYPOINT` in a Linux image still typically use `/bin/sh -c`. The host shell only parses the Docker CLI command line before sending the request to the daemon.

A Dockerfile has the `SHELL` instruction to change the default shell for subsequent shell-form instructions:

```dockerfile
# Only applies if the image actually has Bash installed.
SHELL ["/bin/bash", "-c"]
CMD echo "Running in Bash"
```

The `SHELL` instruction does not make an exec-form `CMD ["python", "app.py"]` run through Bash. Windows images have different defaults (such as `cmd`), so read the Dockerfile according to the image's platform.

## 4. Relationship Between `ENTRYPOINT`, `CMD`, and `docker run` Arguments

`CMD` typically supplies the default command or default arguments for `ENTRYPOINT`. `ENTRYPOINT` defines the main executable. When using exec form, everything after the image name in `docker run IMAGE [COMMAND] [ARG...]` **replaces the entire CMD**; if an exec-form ENTRYPOINT is present, the new arguments are **appended to ENTRYPOINT**.

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--mode", "serve"]
```

```bash
# Runs: python -u /app/app.py --mode serve
docker run demo/app:1

# Runs: python -u /app/app.py --mode debug
docker run demo/app:1 --mode debug
```

| Image ENTRYPOINT | Image CMD | After IMAGE on run | Behavior |
|---|---|---|---|
| None | `["echo", "old"]` | None | `echo old` |
| None | `["echo", "old"]` | `echo new` | `echo new` |
| `["echo"]` | `["old"]` | None | `echo old` |
| `["echo"]` | `["old"]` | `new` | `echo new` |
| `["python", "app.py"]` | `["--mode", "serve"]` | `--mode test` | `python app.py --mode test` |
| Shell form `echo "fixed"` | `["old"]` | `new` | Shell form does not automatically pass `new` to the inner executable |

Note that **arguments after IMAGE are not Docker options**. In `docker run -p 8080:80 IMAGE --port 80`, `-p` is a Docker option for publishing ports, while `--port 80` is an argument to the program if ENTRYPOINT/CMD supports it. If you place `-p` after the image name, the application may mistakenly receive it as an argument.

### 4.1. Shell-Form ENTRYPOINT Usually Does Not Receive CMD as Expected

```dockerfile
ENTRYPOINT echo "Starting"; python /app/app.py
CMD ["--mode", "serve"]
```

The snippet above **does not** cause Python to receive `--mode serve`. Similarly, running `docker run IMAGE --mode test` does not append those arguments to the Python invocation inside the shell-form ENTRYPOINT. If you want an image to support flexible runtime arguments, use:

```dockerfile
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--mode", "serve"]
```

### 4.2. Overriding the Executable with `--entrypoint`

```bash
docker run --rm --entrypoint python demo/app:1 --version
```

Docker will use `python` as the new ENTRYPOINT and `--version` as its argument, instead of running the default application. The `--entrypoint` option goes **before IMAGE**, because it is a Docker option. When overriding ENTRYPOINT, do not rely on the old CMD: pass the required arguments after the image.

`--entrypoint` expects an executable name or path, not a shell string that gets split automatically. To run a shell:

```bash
docker run --rm --entrypoint /bin/sh demo/app:1 -c 'echo debug'
```

This only works if the image actually contains `/bin/sh`. Some minimal images have no shell.

## 5. PID 1 and How `docker stop` Sends Signals

In a typical Linux container, the executable started directly by the runtime has **PID 1 inside the container's PID namespace**. If there is an additional shell wrapper, the shell may be PID 1 and the actual program is a child process. On the Docker host, both remain Linux processes managed by the kernel with PIDs in the host's namespace.

```mermaid
sequenceDiagram
    participant U as Operator
    participant D as Docker Engine
    participant P as PID 1 in container
    participant C as Child app process
    U->>D: docker stop
    D->>P: Send stop signal (usually SIGTERM)
    opt Shell is PID 1
      P-->>C: May not forward signal
    end
    alt PID 1 exits within timeout
      P-->>D: Exit code
    else Timeout expires
      D->>P: SIGKILL
    end
    D-->>U: Container stopped
```

By default on Linux, `docker stop` sends `SIGTERM` to the main process; Docker may send `SIGKILL` if the timeout expires. `SIGKILL` cannot be caught by the application to clean up resources. The stop signal can be changed via `STOPSIGNAL` in the Dockerfile or configuration when creating/stopping the container.

**PID 1 is special on Linux:** several signals whose default action is termination do not take effect normally if PID 1 has not installed an appropriate handler. Thus exec form makes signals **arrive directly at the executable**, but the application still must implement valid shutdown handling; you cannot rely solely on using a JSON array.

When a parent process fails to reap the exit status of terminated child processes, zombie processes can appear. An application that spawns multiple processes/workers must manage its children properly. If needed, the `docker run --init` option adds a minimal init as PID 1 to help forward signals and reap zombies; in that case the application will **no longer be PID 1**.

### 5.1. Exec Form Usually Helps the Application Receive Signals Directly

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

If the application has a `SIGTERM` handler, it can stop accepting new requests, finish in-progress work, close resources, and exit. If it does not handle the signal or shutdown exceeds the timeout, Docker may still forcibly terminate the container.

### 5.2. A Shell Wrapper May Trap Signals at PID 1

```dockerfile
ENTRYPOINT echo "Booting"; python -u /app/app.py; echo "Exited"
```

In this case, the shell controls a sequence of multiple commands. If the shell does not forward `SIGTERM`, Python does not know the container is stopping. When the timeout expires, the container may be killed, leading to dropped requests or lost in-flight writes.

Do not launch a server like this:

```sh
python /app/app.py &
exit 0
```

Because the shell exits, the container may stop immediately, despite the newly spawned child process.

### 5.3. `STOPSIGNAL` and Shutdown Timeout

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` specifies the stop signal; it does not install a signal handler for the application. You can test with a specific timeout:

```bash
docker stop --time 10 my-container
```

When using Compose, you can set `stop_grace_period` for the stop timeout. With another orchestrator, check that orchestrator's timeouts and termination lifecycle. To test graceful shutdown, use `docker stop` and inspect logs rather than only using `docker kill`.

## 6. Entrypoint Scripts: Preserving Both Preparation Steps and Proper Signals

Many applications need to initialize files, validate configuration, or adjust directory permissions before running. You can use a startup script and then **replace the shell with the main program** via `exec`.

File `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Checking runtime configuration..."
# Perform brief, controlled preparation steps.

exec "$@"
```

Dockerfile:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "--label", "wrapper"]
```

**Why is this pattern useful?**

1. `ENTRYPOINT` specifies the startup script. The script must have a shebang, executable permissions, and Linux line endings; `COPY --chmod` is a modern Dockerfile frontend feature.
2. `"$@"` preserves each argument passed by Docker, including arguments with spaces. `"$*"` or unquoted `$@` can corrupt argument boundaries.
3. `exec` replaces the shell process with the main program, so when `docker stop` sends a signal, the application receives it directly (unless an intermediate init is present).
4. If you only run `"$@"` without `exec`, the shell remains the parent process and must actively manage signal forwarding.

In complex scripts with multiple processes, merely adding `exec` to one line does not solve the full problem of child management, cleanup, and timeouts. When a supervisor is needed, choose a supervision mechanism suited to the container lifecycle.

## 7. Lab: Comparing Two Images Running the Same Application

This lab uses only the Python standard library and opens no network ports, keeping the focus on **PIDs and signals**. Ensure you have Docker Engine/CLI and can pull the base image. Create a directory `process-forms-demo`:

```text
process-forms-demo/
├── app.py
├── Dockerfile.exec
└── Dockerfile.shell
```

### 7.1. Write a Program That Handles `SIGTERM`

File `app.py`:

```python
import argparse
import os
import signal
import threading

parser = argparse.ArgumentParser()
parser.add_argument("--label", default="demo")
parser.add_argument("--interval", type=float, default=1.0)
args = parser.parse_args()

stopping = threading.Event()


def request_stop(signum, frame):
    name = signal.Signals(signum).name
    print(f"received={name} pid={os.getpid()}", flush=True)
    stopping.set()


signal.signal(signal.SIGTERM, request_stop)
signal.signal(signal.SIGINT, request_stop)

print(
    f"started pid={os.getpid()} ppid={os.getppid()} label={args.label}",
    flush=True,
)
while not stopping.wait(args.interval):
    print(f"tick {args.label}", flush=True)

print("graceful shutdown complete", flush=True)
```

The program prints its PID and PPID, repeatedly logs `tick`, and stops when receiving `SIGTERM`/`SIGINT`. In a real web server, shutdown should close listeners and wait for in-flight requests up to a deadline.

### 7.2. Dockerfile Using Exec Form

File `Dockerfile.exec`:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--label", "exec"]
```

### 7.3. Dockerfile Using Shell Form

File `Dockerfile.shell`:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT echo "[wrapper] pid=$$"; python -u /app/app.py --label shell; echo "[wrapper] finished"
```

This intentionally uses a multi-command string so the shell must remain to control Python and the subsequent `echo` step. It illustrates the risk of the shell holding PID 1 and not forwarding signals; this is **not a recommended ENTRYPOINT pattern** for production.

### 7.4. Build, Run, and Observe

Inside `process-forms-demo`:

```bash
docker build -f Dockerfile.exec -t demo/process-exec:1 .
docker build -f Dockerfile.shell -t demo/process-shell:1 .

docker run -d --name process-exec demo/process-exec:1
docker run -d --name process-shell demo/process-shell:1

docker ps --filter name=process-
docker top process-exec
docker top process-shell
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' process-exec
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' process-shell
docker logs --tail 10 process-exec
docker logs --tail 10 process-shell
```

Typical observations: `process-exec` has Python at PID 1 inside the container; `process-shell` has the shell at PID 1 and Python as a child process. `docker top` may print Docker host PIDs rather than container-internal PIDs; compare the `pid` printed by the app against `docker top` to see the PID namespace difference.

### 7.5. Stop and Compare Results

```bash
docker stop --time 3 process-exec
docker stop --time 3 process-shell

docker logs process-exec
docker logs process-shell
docker inspect --format '{{.State.ExitCode}}' process-exec
docker inspect --format '{{.State.ExitCode}}' process-shell
```

**Expected outcomes, to be verified in your actual environment:**

- `process-exec` normally receives `SIGTERM` directly and logs `received=SIGTERM` followed by `graceful shutdown complete`.
- `process-shell` may not forward `SIGTERM` to Python; the app logs no signal receipt and Docker may have to forcibly terminate it after the timeout. Exact behavior depends on the shell/runtime.
- `State.ExitCode=137` can appear when killed by `SIGKILL`, though it can also relate to OOM; do not conclude the cause from exit code alone.

These two example containers **omit `--rm`** so you can read their logs and status after stopping. Once verified, clean them up:

```bash
docker rm process-exec process-shell
```

### 7.6. Test Overriding CMD with Runtime Arguments

In a foreground terminal:

```bash
docker run --name process-override demo/process-exec:1 --label override
```

Open a second terminal and run:

```bash
docker stop process-override
docker logs process-override
docker rm process-override
```

The application still runs under the exec-form `ENTRYPOINT`, but `--label override` replaced the entire default CMD `["--label", "exec"]`. The shell-form ENTRYPOINT in the other image does not support automatically appending runtime arguments by this rule.

## 8. When a Shell Is Needed: Use It Explicitly and Under Control

A shell is useful when you need pipelines, redirection, conditional checks, or dynamic configuration generation:

```dockerfile
# Explicit shell inside exec form.
CMD ["/bin/sh", "-c", "cat /app/input.txt | grep ERROR > /tmp/errors.txt"]
```

The command above exits once it finishes processing the file; the container also exits according to the main process lifecycle. To run a continuous service, invoke the appropriate application and design stop signal handling.

In particular, distinguish `RUN` from `CMD`/`ENTRYPOINT`:

```dockerfile
# Runs during build; filesystem effects are saved into the image.
RUN mkdir -p /app/data && echo ready > /app/data/status.txt

# Runs only when creating/starting a container.
CMD ["cat", "/app/data/status.txt"]
```

Do not use `RUN myserver` expecting the server to remain running after `docker build` finishes.

If you need to read environment variables before exec-ing an executable, create a script:

```sh
#!/bin/sh
set -eu
PORT="$(printenv PORT || echo 8080)"
exec python /app/app.py --port "$PORT"
```

This example assumes the application accepts `--port`. Values from environment variables still need validation by the application. Avoid interpolating untrusted input into a `sh -c` string, as that can cause command injection; pass data as separate argv elements instead.

## 9. Connection to Docker Compose and Deployment

With the `demo/process-exec:1` image from the lab, Compose can override CMD:

```yaml
services:
  worker:
    build:
      context: .
      dockerfile: Dockerfile.exec
    command: ["--label", "compose"]
    init: true
    stop_grace_period: 15s
```

Here `command` replaces CMD; the exec-form ENTRYPOINT still invokes Python. `init: true` adds a minimal init as PID 1, with Python as its child process. `stop_grace_period` gives the application time to clean up resources when stopping.

Keep in mind:

- Compose's array form of `command`/`entrypoint` preserves each argument's boundary.
- The string form of `command` in Compose **does not implicitly run through a shell** like a Dockerfile's shell-form CMD. When a shell is needed, specify `/bin/sh -c` explicitly.
- Compose may interpolate variables in the configuration file **before** creating the container; that stage differs from shell variable expansion **inside** the container.
- Changing `command`/`entrypoint` in Compose usually requires recreating the container to apply the new startup command. `docker exec` only starts an additional process inside a running container and does not change the main process.

In CI/CD pipelines, images should be built and tested once, while runtime commands/arguments are managed through deployment configuration. Do not pass passwords or tokens via argv, because that data can appear in process listings, tooling logs, or shell history.

## 10. Troubleshooting Startup and Signal Issues

| Symptom | Possible cause | Check / Resolution |
|---|---|---|
| `executable file not found` | Exec form put the whole command into a single element, or the image lacks the executable. | Inspect `Config.Entrypoint`/`Config.Cmd`, file path, and execute permissions. |
| `$PORT` printed literally | Exec form does not perform shell expansion. | Have the app read env vars or invoke a shell deliberately. |
| Arguments after image don't reach app | Shell-form ENTRYPOINT, or CMD was replaced entirely. | Check image config and actual command; switch to exec form for a stable argv interface. |
| `docker stop` takes a long time | Shell PID 1 doesn't forward signal, app lacks SIGTERM handler, or cleanup hangs. | Check `docker top`, logs, ENTRYPOINT, and timeout. |
| Container exits immediately | Main process finished; shell script exited early; invalid arguments. | `docker ps -a`, `docker logs`, `State.ExitCode`. |
| Zombie processes appear | Parent process is not reaping children. | Fix child management or consider `--init`. |
| `--entrypoint "sh -c"` fails to run | Docker does not split the string into executable and arguments. | Use `--entrypoint sh IMAGE -c '...'` if the image has a shell. |
| Exit code 137 immediately assumed to be OOM | Process may have received SIGKILL due to timeout or another cause. | Cross-check `State.OOMKilled`, logs, stop timestamps, and metrics. |
| Container `running` but service fails | Program is alive but not ready, bound to wrong port, or hung. | Healthcheck, logs, port mapping, and test requests. |

Useful inspection commands, assuming the container still exists:

```bash
docker image inspect demo/process-exec:1 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
docker inspect process-exec \
  --format 'Path={{.Path}} Args={{json .Args}}'
docker top process-exec
docker logs --tail 50 process-exec
docker inspect process-exec \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}'
```

When reproducing errors, temporarily **omit `--rm`** so exited containers retain logs/inspect metadata for investigation. The `COMMAND` column in `docker ps` may be truncated; `docker inspect` is better suited for exact inspection.

## 11. Self-Check Questions

1. How does `ENTRYPOINT ["python", "app.py"]` differ from `ENTRYPOINT python app.py` in command parsing and process tree?
2. Why does `CMD ["echo", "$PORT"]` not automatically print the value of `PORT` inside the container?
3. With an exec-form ENTRYPOINT and default CMD, which component do arguments after `docker run IMAGE` modify?
4. Why can a shell-form ENTRYPOINT prevent `--mode debug` arguments after IMAGE from being passed to the application?
5. During `docker stop`, what signal does PID 1 usually receive? What happens if it does not exit before the timeout?
6. How does `exec "$@"` in an entrypoint script differ from `"$@"` without `exec`?
7. How does enabling `--init` change PID 1, and what problems does it help solve?
8. Why is exit code 137 alone not enough to confirm a container was OOM-killed?
9. When is it reasonable to use `/bin/sh -c` inside exec form?
10. Does Compose's string-form `command` automatically shell-expand `$PORT` like shell-form CMD?

### Reference Hints

- **Questions 1–2:** Exec form passes argv directly without invoking a shell or expanding variables; shell form passes through the shell parser.
- **Questions 3–4:** Runtime args replace the entire CMD and append to an exec-form ENTRYPOINT; a shell-form ENTRYPOINT does not append arguments to the inner executable according to that rule.
- **Questions 5–6:** Docker usually sends SIGTERM to PID 1, and may send SIGKILL after timeout; `exec "$@"` replaces the shell with the executable while preserving argv boundaries.
- **Questions 7–8:** `--init` runs an init as PID 1 to forward signals and reap zombies. Code 137 can stem from multiple SIGKILL sources; check `OOMKilled` and events.
- **Questions 9–10:** Invoke a shell only when shell syntax is required and lifecycle is explicitly managed; Compose string commands are not implicitly shell form.

Choosing exec form vs. shell form properly ensures containers receive the exact executable and arguments intended, while reducing signal, zombie, and shutdown failures when operating Docker Engine, Dockerfiles, and Compose.
