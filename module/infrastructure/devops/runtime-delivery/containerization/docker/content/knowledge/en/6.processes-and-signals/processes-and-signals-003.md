# Delivering Signals to Applications and the Risk of Intermediate Shell Interception

An API container runs normally, yet every `docker stop` waits for the full timeout and Docker ends up forcibly terminating it. Logs show no shutdown messages at all, even though the application already has `SIGTERM` handling code. The cause may lie in the **signal delivery path**: Docker sends the signal to the container's main process, but that process is an intermediate shell that does not forward the signal to the application.

This lesson belongs to Docker's **Processes and Signals** chapter, focusing on Linux container signaling mechanics, the role of PID 1, differences between shell and exec forms in Dockerfiles, and how to verify and fix signal interception by a shell. Understanding this mechanism helps applications close connections, finish in-flight work, and release resources when deployed with Docker Engine, Docker Compose, or container orchestration platforms.

## Learning Objectives

After this lesson, you will be able to:

- Explain which process Docker sends signals to when running `docker stop`, `docker kill --signal`, and `docker restart`.
- Recognize when `/bin/sh -c` or an entrypoint script sits between Docker and the application, preventing signals from reaching the intended process.
- Compare exec and shell forms of `CMD`/`ENTRYPOINT`, and explain why `exec "$@"` is usually the right choice in entrypoint scripts.
- Distinguish the **signal-receiving process**, **signal handler**, **graceful shutdown workflow**, and **container exit code**.
- Use `docker top`, `docker inspect`, `docker logs`, `docker stop`, and `docker kill` to verify a signal-forwarding bug.
- Identify the roles and limitations of `--init`, `STOPSIGNAL`, `stop_grace_period`, and restart policies in operations.

## 1. Where Are Signals Sent Inside a Container?

On Linux, a **signal** is a notification sent by the kernel to a process to request an action or report an event. Common signals in container operations include:

| Signal | Common meaning | Key notes |
| --- | --- | --- |
| `SIGTERM` (15) | Request orderly process termination | Application can register a handler to stop accepting new work, close connections, flush data |
| `SIGINT` (2) | Interrupt request, typically associated with Ctrl+C in a terminal | May be handled identically to or differently from `SIGTERM` by the application |
| `SIGHUP` (1) | By convention, may request configuration reload | Not every application supports reloading |
| `SIGQUIT` (3) | Request to quit; exact behavior depends on the program | May generate a core dump or receive custom handling |
| `SIGKILL` (9) | Kernel terminates the process immediately | Cannot be caught, blocked, or ignored by a handler |

In a Docker Linux container, the main startup process typically holds **PID 1 in the container's PID namespace**. Docker Engine passes the control request to the runtime and sends the stop signal to this main process. **Docker does not automatically locate every child process and send `SIGTERM` individually to each application.**

A process can only handle a signal if the signal reaches that process and it has appropriate handling behavior. Three stages can be distinguished:

1. **Docker → PID 1:** Docker decides which signal to send and delivers it to the main process.
2. **PID 1 → Application:** If PID 1 is the application itself, the signal arrives directly; if PID 1 is a wrapper/supervisor, that component must have a suitable forwarding mechanism.
3. **Application → Shutdown:** The application's handler must stop accepting work, finish in-flight data processing, close resources, and exit within the allotted time.

```mermaid
flowchart LR
    D["docker stop"] -->|"SIGTERM"| P{"What is PID 1?"}
    P -->|"Application"| A["Application handler"]
    P -->|"Shell / wrapper"| S["Shell receives signal"]
    S -->|"Forwards"| A
    S -->|"Does not forward"| L["Child app does not know to stop"]
    A --> G["Cleanup and exit"]
    L --> T["Timeout expires"]
    T --> K["Docker forcibly terminates"]
```

### PID 1 Has Special Behavior

On Linux, PID 1 of a PID namespace has different signal-handling semantics from an ordinary process: for certain signals whose default action is termination, PID 1 **does not automatically terminate by default unless an appropriate handler is installed**. This is why a program that exits normally when run in a host shell may fail to stop as expected when it becomes PID 1 inside a container.

For the same reason, **removing the intermediate shell is an important fix but not sufficient on its own**: an application running directly as PID 1 still needs to handle signals properly. Different programs and runtimes behave differently; verify with an actual stop test.

## 2. In What Sequence Does Docker Stop a Container?

The command:

```bash
docker stop --timeout 10 my-app
```

executes a stop sequence with a timeout:

1. Docker sends the default stop signal `SIGTERM` to the container's main process, unless the image or runtime options specify a different signal.
2. Docker waits for the main process to exit within the configured timeout.
3. If the timeout expires and the container has not stopped, Docker sends `SIGKILL` to force termination.
4. Docker records the status and exit code, and the container transitions to `exited` (unless configured for automatic removal or restart policies).

By default on Docker Linux, the wait time is typically **10 seconds**; it can be adjusted via `--timeout`/`-t` when stopping or via container stop timeout settings. Do not hardcode assumptions around one default when deploying to environments with custom policies.

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker Engine
    participant P as PID 1 in container
    participant C as Child application
    O->>D: docker stop my-app
    D->>P: SIGTERM
    alt PID 1 forwards signal to application
        P->>C: SIGTERM (if app is a child process)
        C->>C: Finish work and close connections
        C-->>P: Exit
        P-->>D: Exit
    else PID 1 does not forward signal
        Note over C: Child app may keep running
        D->>D: Wait until stop timeout
        D->>P: SIGKILL / force stop container
    end
```

For containers where the main application itself is PID 1, the flow omits the `PID 1 → Child application` step. The diagram above illustrates the wrapper case.

Comparing three commands:

| Command | Behavior | Has shutdown wait window like `stop`? |
| --- | --- | --- |
| `docker stop NAME` | Sends stop signal, waits, then forces stop if needed | **Yes** |
| `docker kill NAME` | Sends `SIGKILL` to main process by default | **No** `SIGTERM` wait phase |
| `docker kill --signal=TERM NAME` | Sends exact `SIGTERM` to main process | **Does not** automatically add timeout and `SIGKILL` like `stop` |

You can test sending `SIGHUP` with `docker kill --signal=HUP NAME` if **the application supports** reload. The command name `kill` does not mean it always sends `SIGKILL`: the `--signal` flag lets you specify another signal.

`docker restart` also performs a stop step with a timeout before starting the container again. In Compose, `docker compose stop` and `docker compose down` stop services using the corresponding mechanism.

## 3. Why Does an Intermediate Shell Drop the Application's Signal?

Consider a Dockerfile with:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
CMD python -u app.py
```

The line `CMD python -u app.py` is **shell form**. On Linux, Docker uses the configured shell (typically `/bin/sh -c`) to execute the command. The result can be:

```text
Docker stop
    |
    v
PID 1: /bin/sh -c "python -u app.py"
    |
    +--- Other PID: python -u app.py
```

Docker sends `SIGTERM` to the shell at PID 1. A shell without a handler/forwarding logic **does not automatically forward `SIGTERM` to every child process** it launched. The Python application may never receive the signal to run cleanup. Docker keeps waiting, then forcibly terminates the container when time runs out.

There is an important nuance: some shells can **optimize the final command by replacing their own process with the invoked program**. Therefore, do not claim that every shell-form command always produces two processes; optimization behavior depends on the shell and command. When predictable lifecycle and signal behavior is required, express the startup command explicitly.

### Shell Form vs. Exec Form in Dockerfiles

| Configuration | Entry process | Clarity of signal path |
| --- | --- | --- |
| `CMD python -u app.py` | Shell form; usually via `/bin/sh -c` | Risk of shell sitting in the middle |
| `CMD ["python", "-u", "app.py"]` | Docker invokes Python directly | Signal goes straight to Python if no other wrapper exists |
| `ENTRYPOINT ["./entrypoint.sh"]` | Script using shebang interpreter | Shell interpreter may be PID 1 |
| `ENTRYPOINT ["sh", "-c", "python -u app.py"]` | Still a shell despite JSON array | Risk of shell intercepting signal |
| `ENTRYPOINT ["./entrypoint.sh"]` with script ending in `exec "$@"` | Interpreter replaced by application process | Signal reaches application directly |

**Exec form** is the JSON array syntax; what matters most is **which program ultimately holds PID 1**. Merely using square brackets while invoking `sh -c` does not eliminate the intermediate shell.

In a Dockerfile, `ENTRYPOINT` and `CMD` also govern how the program and arguments are combined. A clear pattern is:

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

or, when a preparation script is needed:

```dockerfile
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
```

In the second case, **the script must actively replace itself with the main program**, as shown in the next section.

## 4. Why Does `exec "$@"` Solve the Wrapper Problem?

An entrypoint script often needs to check configuration, prepare file permissions, or wait for dependencies before running the application.

**Error-prone pattern:**

```sh
#!/bin/sh
set -eu

echo "Checking configuration..."
python -u /app/app.py
```

This shell remains the outer process around Python. When Docker sends `SIGTERM` to PID 1, the shell does not necessarily pass that signal along to the running Python process.

**Recommended pattern:**

```sh
#!/bin/sh
set -eu

echo "Checking configuration..."
exec "$@"
```

`exec` is a shell builtin: it **replaces the current shell process** with the given program rather than spawning a child process and waiting. `"$@"` passes along the arguments from the Dockerfile intact, preserving boundaries for arguments containing spaces.

If `ENTRYPOINT ["/entrypoint.sh"]` and `CMD ["python", "-u", "/app/app.py"]`, `exec "$@"` executes Python directly. Once the application starts, the shell no longer sits between Docker and Python; PID 1 is now the Python process.

```mermaid
flowchart LR
    D["Docker sends SIGTERM"] --> P["PID 1: python -u app.py"]
    P --> H["Python signal handler"]
    H --> C["Cleanup / exit"]
```

Using `exec` also helps Docker receive the application's exit code more cleanly. However, **`exec` does not install a signal handler for you**; the application still has to decide how to shut down when `SIGTERM` or `SIGINT` arrives.

### When Is `exec` Alone Not Enough?

If an entrypoint must supervise multiple concurrent child processes, the script cannot `exec` into one program and continue managing the rest. In that case, the wrapper author must actively:

- Set up `trap` to catch signals received from Docker.
- Forward the appropriate signals to the relevant child processes.
- Call `wait` and reap child processes to avoid zombies.
- Perform cleanup and return an exit code reflecting the desired outcome.
- Handle multiple processes, grandchildren spawned by children, unexpected crashes, and timeouts.

Writing a rock-solid shell supervisor is harder than a one-line `trap 'kill ...'` because `wait` can be interrupted when the shell receives a signal while child processes are still stopping. For ordinary services, prefer **a single main process running in the foreground**, or use an init/supervisor designed for the job.

## 5. Lab: Same Application, Two Ways of Launching

The experiment below intentionally builds **a Python application with a SIGTERM handler**, then observes the difference between running directly and running through a shell. You need Docker Engine or Docker Desktop running Linux containers and permission to pull the `python:3.12-alpine` base image.

### 5.1. Create an Application That Handles Signals

Create a lab directory containing three files: `app.py`, `entrypoint.sh`, and `Dockerfile`.

File `app.py`:

```python
import signal
import threading

stop_requested = threading.Event()

def handle_stop(signum, _frame):
    print(f"Application received signal {signum}", flush=True)
    stop_requested.set()

signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

print("Application is ready", flush=True)
while not stop_requested.wait(timeout=1):
    print("heartbeat", flush=True)

print("Graceful cleanup finished", flush=True)
```

The application simulates a continuously running worker. Upon receiving `SIGTERM`, the handler sets the stop flag; the loop exits, prints the cleanup message, and the program exits successfully. In a real application, cleanup might include finishing transactions, closing connection pools, flushing logs, or canceling consumer subscriptions.

File `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Starting application via exec"
exec "$@"
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app

COPY app.py /app/app.py
COPY --chmod=755 entrypoint.sh /entrypoint.sh

STOPSIGNAL SIGTERM
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
```

If creating files on Windows, save the shell script with **LF** line endings and keep the `#!/bin/sh` shebang. The example uses `COPY --chmod` based on modern Dockerfile syntax supported with BuildKit.

Build the image:

```bash
docker build -t signals-lab:1 .
```

### 5.2. Good Case: Script Using `exec`

Start and inspect the process:

```bash
docker run -d --name signal-good signals-lab:1
docker top signal-good
docker logs --tail 5 signal-good
```

Then stop it:

```bash
docker stop --timeout 5 signal-good
docker logs signal-good
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' signal-good
docker rm signal-good
```

Expected observations:

- `docker top` shows the Python program as the main process; on Linux, the PID shown by `docker top` may be the host-side PID rather than PID 1 inside the namespace.
- Logs contain `Starting application via exec`, `Application is ready`, and upon stopping, `Application received signal 15` along with `Graceful cleanup finished`.
- Final status is `exited` with expected exit code `0` because Python completed shutdown.
- Docker typically does not need to wait the full timeout.

### 5.3. Bad Case: Intentionally Letting the Shell Trap Signals

Use **the same image**, but override the entrypoint to run a shell as PID 1 with Python as a child:

```bash
docker run -d --name signal-shell --entrypoint /bin/sh \
  signals-lab:1 -c 'python -u /app/app.py & wait'

docker top signal-shell
docker logs --tail 5 signal-shell
```

The shell runs the background command `python ... &` and then `wait`, so it must stay alive waiting on Python. Expected process structure:

```text
PID 1: /bin/sh -c "python -u /app/app.py & wait"
  └── Python: python -u /app/app.py
```

Attempt to stop it:

```bash
docker stop --timeout 3 signal-shell
docker logs signal-shell
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' signal-shell
docker rm signal-shell
```

In a typical shell configuration, the shell does not forward the `SIGTERM` received from Docker to Python waiting in the child process. Consequently, the application log **may not show** `Application received signal 15`; Docker must forcibly terminate the container after the timeout. Exit code is often `137` when terminated by `SIGKILL`, though you must rely on actual output in your test environment.

This is a deliberate experiment to observe wrapper risk; do not deploy this variant as a production entrypoint.

### Lessons from the Experiment

Both containers use the same Python code and the same image. The difference is **which process receives the signal first**. When the wrapper steps aside via `exec`, Python receives `SIGTERM` and cleans up. When the shell keeps PID 1 without forwarding, Python's handler may never run even though it is written correctly.

If results on your OS/shell differ from this description, re-read `docker top` and `docker inspect` to identify the actual PID 1 and processes. Some shells and command forms have their own optimizations or signal-handling behavior.

## 6. Distinguishing Signals to the Container from Signals to Other Processes

Signals sent by Docker via `docker kill --signal` target the **container's main process**. By contrast, a `kill` command executed **inside the container** can target any PID to which the calling process has permission to send signals.

For example, while `signal-good` is running:

```bash
docker exec signal-good sh -c 'ps -o pid,ppid,args'
```

If `ps` is present in the image, the output shows PIDs and parent–child relationships seen inside the container. In minimal base images, `ps` may be missing or lack certain options; in that case, use `docker top signal-good` from the host.

The following command sends `SIGTERM` to PID 1 from inside the Linux container, provided the shell has permission:

```bash
docker exec signal-good sh -c 'kill -TERM 1'
```

This causes an application with a proper stop handler to stop the container. Do not run `kill -TERM 1` arbitrarily in operational containers; here it merely illustrates that PID 1 is the signal target.

Important note: **using `docker exec` to launch an additional process does not turn that process into the main process**. If PID 1 stops, the container still terminates and any remaining processes do not keep the container alive.

### Process Groups Do Not Automatically Receive Signals

An application may spawn workers or subprocesses. Docker sends the stop signal to the main process, and does not automatically broadcast it to the entire process group. A supervisor may need to signal a process group or relevant children according to the application model, but doing so requires proper management of permissions, group membership, and cleanup. Do not assume `kill -TERM PID_1` automatically means every descendant receives `SIGTERM`.

## 7. Does `--init` Solve the Shell Signal-Trapping Problem?

Docker supports launching a **tiny init process** with `--init`:

```bash
docker run --init -d --name signal-init signals-lab:1
docker top signal-init
docker stop signal-init
docker rm signal-init
```

When `--init` is used, the init process becomes PID 1, forwards signals to its direct child process, and reaps terminated child processes. This is helpful if the application spawns subprocesses or needs reaping. In Compose, you can configure `init: true`.

However, **`--init` does not automatically know that the real application lives as a grandchild/descendant under a shell wrapper**. If init forwards `SIGTERM` to a shell that is its direct child, the shell can still fail to forward it to Python underneath. Therefore:

- `--init` helps with signal forwarding and reaping at the init layer.
- `exec "$@"` in entrypoint scripts eliminates unnecessary shell wrappers.
- Applications must still implement graceful shutdown.
- When managing multiple processes, use a proper supervisor and test signal delivery to all processes that need to stop.

Do not use init as a way to hide broken lifecycle logic in a startup script or application.

## 8. How Do Dockerfiles and Compose Configure Stop Signals?

There are three common configuration groups:

### 8.1. Choosing the Stop Signal

In a Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

When creating a container, you can specify:

```bash
docker run --stop-signal=SIGTERM --name signal-app signals-lab:1
```

In Compose:

```yaml
services:
  app:
    build: .
    image: signals-lab:1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
```

`stop_signal` sets the stop signal; `stop_grace_period` increases the time allowed for the application to complete cleanup. `init: true` requests the init process; `restart` only governs restart policy and **does not fix signal-forwarding bugs on its own**.

If an application intentionally supports a stop signal other than `SIGTERM`, you can configure it specifically after verifying the handler. Changing `STOPSIGNAL` **has no effect** if the new signal still only reaches an intermediate shell that does not forward it.

### 8.2. Timeout Must Fit the Workload

Shutdown time should reflect application characteristics:

- A web API may need to stop accepting new requests, wait for active requests, and close connection pools.
- A message worker may need to stop consuming messages, complete or requeue in-flight jobs, and acknowledge processed state.
- A database needs flush/checkpoint mechanisms and enough time to terminate safely for data integrity.

If the timeout is too short, Docker may send `SIGKILL` while the application is still cleaning up; if it is too long, rollouts or service stops can drag on if the application hangs. Choose timeouts through realistic testing, combined with monitoring shutdown durations and orchestrator-level deadlines.

### 8.3. Restart Policy Cannot Fix Wrong Signal Handling

`restart: unless-stopped`, `restart: always`, or `on-failure` can restart a container when its main process exits according to configured rules. They do not replace handling `SIGTERM`. During rollouts, a service still needs orderly shutdown to avoid dropped requests, data loss, or slow container replacement.

Similarly, `HEALTHCHECK` only reports application health; a container can still be `running` while `unhealthy`. Health checks do not guarantee that a program receives or properly handles stop signals.

## 9. Diagnosing Slow Stops or Forced Termination

When you observe `docker stop` waiting for the full timeout or an application being cut off abruptly, trace the signal path:

```mermaid
flowchart TD
    A["docker stop hits timeout"] --> B["docker top / docker inspect"]
    B --> C{"What is PID 1 actually?"}
    C -->|"sh, bash, wrapper"| D["Inspect CMD / ENTRYPOINT / script"]
    D --> E{"Has exec or forwarding?"}
    E -->|"No"| F["Use exec or forwarding supervisor"]
    E -->|"Yes"| G["Check if wrapper waits for cleanup"]
    C -->|"Application"| H["Check SIGTERM handler"]
    H --> I["Logs, cleanup time, connections, tasks"]
    F --> J["Re-run docker stop with timeout"]
    G --> J
    I --> J
    J --> K["Compare logs, exit code, duration"]
```

Basic observation commands:

```bash
docker ps -a
docker top <container-name>
docker logs --tail 100 <container-name>
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  <container-name>
docker inspect --format \
  'path={{.Path}} args={{json .Args}} stop_signal={{.Config.StopSignal}}' \
  <container-name>
```

Replace `<container-name>` with the actual container name or ID. The `{{...}}` syntax is Go template syntax for `docker inspect` and does not need modification.

Symptom-reading table:

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Application log has no SIGTERM message | Docker sent it to shell/wrapper, handler not registered, or process died earlier | `docker top`, `Entrypoint`/`Cmd`, application handler |
| `docker stop` always nears full timeout | Process doesn't handle signal or cleanup hangs | Signal path, timestamp when TERM was received, stop duration |
| Exit code `137` | Usually terminated by `SIGKILL`; could be stop timeout or OOM | `OOMKilled`, host logs, stop/kill command history |
| Exit code `143` | Typically related to `SIGTERM` (128 + 15) | Check handler and how runtime returns exit codes |
| `exited (0)` yet requests dropped | Application exited cleanly code-wise, but cleanup didn't satisfy business guarantees | Request logs, queue state, data, shutdown tests |
| `--init` enabled yet app still doesn't receive TERM | Init passed signal to shell, shell didn't forward to child | Inspect process tree and replace wrapper with `exec` |
| `docker stop` works, `docker kill NAME` loses data | Default `docker kill` sends SIGKILL without allowing cleanup | Use stop and a grace period aligned with business requirements |

**Do not treat exit code `137` as definitive proof of OOM.** Both `docker kill` and forced termination after a `docker stop` timeout produce the same code. Cross-check `.State.OOMKilled`, host resources, and Docker events.

After modifying a Dockerfile or entrypoint, you must **build a new image and create a new container** to verify. Editing a Dockerfile on the host does not alter the startup program of an already created container.

## 10. Design Principles So Signals Reach the Right Application

For a typical Docker service, follow this design workflow:

1. **Run the main program in the foreground**, without self-daemonizing or backgrounding with `&` and letting the parent exit.
2. **Prefer exec form** for `CMD`/`ENTRYPOINT`, avoiding a shell unless shell syntax logic is genuinely required.
3. If an entrypoint script is needed, end it with **`exec "$@"`** whenever possible.
4. **Implement a SIGTERM handler** in the application, ensuring it completes before the stop timeout and returns a meaningful exit code.
5. If the application spawns child processes, design proper **forwarding, reaping, and cleanup**; consider `--init` when appropriate.
6. **Test actual container stops** using `docker stop` and inspect `docker logs`, `docker inspect`, and shutdown duration before promoting the image to staging/production.

### Self-Check

**Question 1.** A Dockerfile has `CMD ["sh", "-c", "node server.js"]`. Why does this still carry signal-delivery risk despite being written as a JSON array?

**Hint:** The JSON array makes the program Docker starts explicit, but the specified program is `sh`; Node.js may end up as a child process.

**Question 2.** Why might changing `STOPSIGNAL SIGTERM` to `STOPSIGNAL SIGINT` not fix an application that fails to shut down?

**Hint:** If PID 1 is a non-forwarding shell, the application still will not receive the signal; additionally, the application must support the chosen signal.

**Question 3.** Is `docker kill --signal=TERM` equivalent to `docker stop`?

**Hint:** Both may start with TERM, but `docker stop` waits and then forces termination; `kill --signal=TERM` only sends the selected signal.

**Question 4.** Why can an application directly at PID 1 still fail to handle TERM properly?

**Hint:** Linux has special semantics for PID 1; the program needs an actual handler and cleanup logic.

**Question 5.** A container stopped with code 137 and logs show no shutdown messages. What will you check?

**Hint:** Inspect PID 1, shell wrappers, signal configuration, `stop timeout`, `OOMKilled`, and recent stop/kill events around the failure time.

**Question 6.** When should a supervisor be used instead of `exec "$@"`?

**Hint:** When the entrypoint must continue managing multiple child processes, forwarding signals, and reaping them; ensure the supervisor has consistent shutdown logic.

## Conclusion

Docker stops a Linux container by **sending a signal to its main process**, usually PID 1, and waiting before forcing termination. If PID 1 is a shell created by `CMD`/`ENTRYPOINT` or a wrapper script that does not forward signals, the underlying application may never receive `SIGTERM` to shut down.

For a predictable application lifecycle, prefer exec form, use `exec "$@"` when a script only performs initialization, handle signals inside the application itself, and verify `docker stop` alongside logs and exit codes. When an init or supervisor is required, know which process receives the signal and who is responsible for forwarding, waiting on, and reaping child processes. That is the foundation for protecting data, shortening deployment times, and running containers reliably.
