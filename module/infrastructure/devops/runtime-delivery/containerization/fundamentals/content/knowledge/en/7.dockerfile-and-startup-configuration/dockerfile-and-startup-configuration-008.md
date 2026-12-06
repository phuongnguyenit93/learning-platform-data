# Passing Arguments and Forwarding Signals Through an Entrypoint Script

A container often needs to perform preparation steps before running the application: creating data directories, validating configuration, setting permissions, or generating config files from environment variables. Docker allows packaging these steps in an entrypoint script. However, the script must properly receive arguments passed from `CMD` or `docker run` and hand off control to the application process cleanly. If the script stays as the parent process without forwarding signals, container stop commands may never reach the application.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners build images, configure startup, and manage process lifecycles inside containers. This topic connects how Docker combines `ENTRYPOINT` with `CMD`, how shells handle positional parameters, and how the kernel delivers signals to the main process so containers start flexibly and stop gracefully.

## 1. Roles of ENTRYPOINT and CMD

`ENTRYPOINT` specifies the main program launched when the container starts. `CMD` provides the default command or default arguments for `ENTRYPOINT`. The two instructions are often used together:

```dockerfile
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["/app/server", "--port", "8080"]
```

When running the image without additional arguments:

```bash
docker run my-app:1.0
```

Docker launches the entrypoint with the arguments from `CMD`, conceptually equivalent to:

```text
/usr/local/bin/docker-entrypoint.sh /app/server --port 8080
```

If a user passes a command after the image name:

```bash
docker run my-app:1.0 /app/server --port 9090
```

the default arguments in `CMD` are replaced by the new command-line arguments. With exec-form `ENTRYPOINT`, those command-line arguments are appended after `ENTRYPOINT`:

```text
/usr/local/bin/docker-entrypoint.sh /app/server --port 9090
```

This lets you keep a common preparation routine in the entrypoint while changing the target program or parameters whenever needed.

### 1.1. Exec form and shell form

Dockerfiles support two ways to write `ENTRYPOINT` and `CMD`:

| Form | Example | Characteristics |
|---|---|---|
| Exec form | `ENTRYPOINT ["/app/server"]` | Invokes executable directly without automatically adding a shell |
| Shell form | `ENTRYPOINT /app/server` | Runs through the default shell, usually `/bin/sh -c` on Linux |

For an entrypoint that needs to accept parameters and handle signals, exec form is usually easier to control. Shell form can cause the shell to become the main process, changing how `CMD` and `docker run` arguments are handled.

When using `ENTRYPOINT` to accept default arguments from `CMD`, write both in exec form:

```dockerfile
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["/app/server", "--port", "8080"]
```

If `ENTRYPOINT` uses shell form, Docker executes it via a shell and does not process `CMD` or command-line overrides using the standard argument-appending behavior of exec-form entrypoints. Shell form can also cause stop signals to land on the shell instead of reaching the application directly.

### 1.2. What do arguments after the image name override?

With an exec-form `ENTRYPOINT`:

- `CMD` provides default arguments to the entrypoint.
- A command passed after the image name replaces the default `CMD`.
- `--entrypoint` replaces the entrypoint program declared in the image; this is typically used for diagnostics or special tasks.

Example:

```bash
# Use default ENTRYPOINT and CMD
docker run --rm my-app:1.0

# Replace CMD arguments with a new command
docker run --rm my-app:1.0 /app/server --port 9090

# Override ENTRYPOINT to open a diagnostic shell
docker run --rm -it --entrypoint /bin/sh my-app:1.0 -i
```

When overriding the entrypoint with `--entrypoint`, supply an appropriate command or arguments for the new program yourself. Do not assume the image's preparation script still runs.

## 2. How does an entrypoint script receive arguments?

A shell script receives arguments through positional parameters:

- `$0`: name or path used to invoke the script.
- `$1`, `$2`, ...: individual positional arguments.
- `$#`: number of arguments.
- `"$@"`: all arguments, preserving the exact boundaries of each parameter.
- `"$*"`: all arguments joined into a single string according to shell rules.

For entrypoint scripts, `"$@"` is the standard way to forward the received command and arguments intact to the final program.

Simple script example:

```sh
#!/bin/sh
set -eu

echo "Preparing application environment..."
mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  echo "No command was supplied" >&2
  exit 64
fi

exec "$@"
```

If Docker invokes the script with:

```text
/app/server --message "hello container" --port 8080
```

then `"$@"` preserves four argument tokens after the executable name: `--message`, `hello container`, `--port`, and `8080`. Each remains a distinct argument, including the string containing a space.

### 2.1. Why must `"$@"` be quoted?

In shell scripts, using unquoted `$@` subjects parameters to word splitting and pathname expansion. For instance, the argument `hello container` can split into two words; a `*` character can expand into a list of filenames in the current directory.

Compare:

```sh
# Preserves each argument intact
exec "$@"

# Risks word splitting and wildcard expansion
exec $@
```

Avoid using `eval` to concatenate commands from strings and execute them. `eval` re-interprets data as shell code, which can break quoting and introduce command injection risks if arguments contain untrusted input.

### 2.2. Forwarding a default command

An entrypoint can receive a command from `CMD`, or supply a default command when invoked directly with no arguments:

```sh
#!/bin/sh
set -eu

mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  set -- /app/server --port 8080
fi

exec "$@"
```

`set --` replaces the positional parameters list with the default command. Then `exec "$@"` runs that command. If Docker already passed a command from `CMD` or the user overrode the command, the default branch does not run and the script forwards the supplied arguments.

### 2.3. Adding flags while preserving user-supplied commands

If you need to add a default option, construct the argument list deliberately rather than concatenating strings arbitrarily. For example, a script might append a config flag after the command:

```sh
#!/bin/sh
set -eu

if [ "$#" -eq 0 ]; then
  set -- /app/server
fi

exec "$@" --config /app/config.yaml
```

This example only works if the program accepts `--config` at the end of the command. Many programs require options to appear before subcommands or follow specific parsing rules. Design argument ordering according to the application's CLI contract.

To prepend arguments at the beginning, construct a new positional parameter list:

```sh
set -- /app/server --config /app/config.yaml "$@"
exec "$@"
```

Do not apply this pattern when `"$@"` already includes the executable to run, as that would duplicate the command. Before modifying the argument list, confirm clearly whether `ENTRYPOINT` receives a full command or only flags for a fixed executable.

## 3. Dockerfile pattern with an entrypoint script

The example below uses a Python image to demonstrate an HTTP server. The script creates a data directory and forwards the final command. The application runs in the foreground so Docker tracks its process lifecycle properly.

### 3.1. File docker-entrypoint.sh

```sh
#!/bin/sh
set -eu

mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  set -- python -m http.server 8080 --bind 0.0.0.0
fi

exec "$@"
```

### 3.2. File Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint
RUN chmod 0755 /usr/local/bin/docker-entrypoint

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/docker-entrypoint"]
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

Because `CMD` already supplies the default command, the entrypoint receives the Python arguments when the container starts. Even without `CMD`, the fallback branch in the script still launches the HTTP server.

Build the image:

```bash
docker build -t entrypoint-demo:1.0 .
```

Default run:

```bash
docker run --rm --name entrypoint-demo -p 8080:8080 entrypoint-demo:1.0
```

Open `http://localhost:8080` to test the server. The Python process becomes the process tracked by Docker because the shell script was replaced by `exec`.

### 3.3. Overriding the command and checking arguments

You can replace the default command with another task:

```bash
docker run --rm entrypoint-demo:1.0 \
  python -c 'import sys; print(repr(sys.argv))' \
  'value with spaces' '*'
```

The entrypoint script receives the Python command along with two data arguments, and `exec "$@"` passes them intact to Python. The string with spaces remains a single argument; `*` remains a literal asterisk rather than expanding into a file list inside the script.

## 4. Why `exec` matters for signals

Docker manages a container based on its main process. On Linux, the first process in a container's PID namespace normally has PID `1`. When an operator stops a container, Docker sends a stop signal to the main process according to the stop signal configuration. By default this is `SIGTERM`; if the process does not exit within the timeout, the Engine sends `SIGKILL`.

If an entrypoint script launches the application as a child process without `exec`, the process tree may look like:

```text
PID 1  /bin/sh /usr/local/bin/docker-entrypoint.sh
  └─ PID 7  /app/server
```

Docker sends `SIGTERM` to PID `1`, which is the shell script. Shells do not automatically forward signals to child processes in all cases. The application may never receive the stop request and continue running until Docker's timeout expires and `SIGKILL` is sent.

When the script uses:

```sh
exec "$@"
```

the shell is replaced by the application program. The PID stays the same during replacement:

```text
PID 1  /app/server
```

When no separate init process is used, Docker sends signals directly to the application process. When the application exits, its exit status becomes the exit status of the container's main process. If the container runs with `--init`, the init process becomes PID `1` and forwards signals to the application process beneath it.

```mermaid
flowchart TD
    A[Docker stop] --> B[Engine sends SIGTERM to PID 1]
    B --> C{Does entrypoint use exec?}
    C -->|Yes| D[Application is PID 1]
    D --> E[Application receives SIGTERM]
    E --> F[Application shuts down gracefully]
    C -->|No| G[Shell remains PID 1]
    G --> H[Signal arrives at shell]
    H --> I[Child application may miss signal]
    I --> J[Grace period expires: Engine sends SIGKILL]
```

`exec` does not spawn an additional child process. It replaces the shell's process image with the new executable, keeping the same PID and open file descriptors per operating system rules. This is why entrypoint scripts normally end with `exec`.

## 5. Handling stop signals in the application

`exec` ensures the application receives signals directly, yet the application still must handle them properly. For a server, upon receiving `SIGTERM`, the application typically needs to:

On Linux, PID `1` in a PID namespace has special signal-handling rules: the kernel does not apply default actions for many catchable signals to PID `1` the way it does for ordinary processes. Therefore, an application running directly as PID `1` must register handlers for the stop signals it intends to handle. `SIGKILL` and `SIGSTOP` have special rules and can never be caught.

1. Stop accepting new requests or jobs.
2. Complete or cancel in-flight work according to policy.
3. Close sockets, database connections, and open resources.
4. Log shutdown status if needed.
5. Exit before Docker's stop timeout expires.

Example illustrating a Python application handling `SIGTERM`:

```python
import signal
import time

stopping = False

def request_shutdown(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("server started", flush=True)
while not stopping:
    # Replace with the application's request-serving loop.
    time.sleep(1)

print("server shutting down", flush=True)
```

This is a simple example of a loop capable of receiving stop requests. Real web applications should use the graceful shutdown mechanisms of their framework/server to drain in-flight requests and close resources cleanly.

The stop signal can be configured in the Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` defines the signal Docker uses when stopping the container per image configuration. If an application expects a different signal, choose the signal the application actually handles and align with operational procedures.

A timeout can be specified when stopping a container:

```bash
docker stop --timeout 20 entrypoint-demo
```

If the application does not exit within the timeout, Docker forcefully terminates it with `SIGKILL`. `SIGKILL` cannot be caught or handled by the application, so unflushed data or unfinished tasks may be lost.

## 6. When the entrypoint needs to manage child processes

The `exec "$@"` pattern works when the script only prepares the environment and then launches one main process. If the script must act as a supervisor managing multiple child processes, it becomes responsible for forwarding signals, waiting on children, and reaping their exit statuses.

A hand-written shell script managing multiple processes easily runs into bugs:

- Receiving a signal without forwarding it to child processes.
- Sending a signal to a PID that changed or no longer exists.
- Exiting before child processes terminate.
- Failing to call `wait`, leaving terminated child processes unreaped.
- Incomplete handling of multiple child processes or grandchildren spawned by children.

If the application has only one main process, use `exec`. If the container needs an init process to forward signals and reap orphan/zombie processes, you can use the lightweight init provided by Docker:

```bash
docker run --init --name app my-app:1.0
```

The `--init` flag places a minimal init process at PID `1`; the entrypoint and application run beneath it. The init process forwards signals and performs child-process reaping as designed. In Docker Compose, this can be enabled similarly with:

```yaml
services:
  app:
    image: my-app:1.0
    init: true
```

If a container genuinely needs to run multiple daemons or interdependent processes, consider a proper process supervisor and explicitly design how each process stops. Avoid using a short shell script as a general-purpose supervisor without thoroughly handling the child process lifecycle.

## 7. Common mistakes in entrypoint scripts

| Mistake | Consequence | Fix |
|---|---|---|
| Using unquoted `exec $@` | Arguments with spaces are split; wildcards may expand | Use `exec "$@"` |
| Running `"$@"` without `exec` | Shell keeps PID `1`; signals may not reach the application | Use `exec "$@"` for the main process |
| Using shell form `ENTRYPOINT script.sh` | Shell wrapper may become PID `1`; `CMD` arguments are not combined as intended | Use `ENTRYPOINT ["/path/script.sh"]` |
| Using `eval "$*"` | Loses argument boundaries and may execute data as shell code | Pass arguments via `"$@"` |
| Starting application in background with `&` then exiting script | Container may exit while child processes still run or get killed | Run in foreground with `exec`, or use a proper supervisor |
| Script ignores application exit status | Container status does not reflect command outcome | Let `exec` replace the shell or explicitly return captured exit status |
| Stopping application without sufficient timeout | Container may be hit with `SIGKILL` before finishing work | Implement graceful shutdown and set an adequate timeout |

### 7.1. Distinguishing command errors from argument-passing errors

If a container exits immediately on startup, inspect the exact command the entrypoint receives. You can temporarily log the count and each argument:

```sh
printf 'argc=%s\n' "$#" >&2
for arg do
  printf 'arg=<%s>\n' "$arg" >&2
done
```

Never log sensitive arguments such as passwords or tokens. Once the issue is identified, remove unnecessary diagnostic logging.

Inspect container configuration:

```bash
docker inspect --format '{{json .Config.Entrypoint}}' entrypoint-demo
docker inspect --format '{{json .Config.Cmd}}' entrypoint-demo
docker inspect --format '{{.State.ExitCode}} {{.State.Error}}' entrypoint-demo
```

View logs:

```bash
docker logs entrypoint-demo
```

If a container exits too quickly, use `docker ps -a` to find stopped containers. When debugging in a test environment, you can temporarily swap the command to print arguments or open a shell with `--entrypoint`.

## 8. Lab: verifying argument passing and signal forwarding

Perform these steps in a Docker test environment using the example image from section 3.

### Step 1: Start the default command

```bash
docker run -d --name entrypoint-test -p 8080:8080 entrypoint-demo:1.0
```

Check command and state:

```bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' entrypoint-test
docker top entrypoint-test
```

With an entrypoint using `exec`, the Python process will be the main application process tracked by Docker. Depending on display tools, the executable name and arguments may be formatted slightly differently.

### Step 2: Override the default command

```bash
docker run --rm entrypoint-demo:1.0 \
  python -c 'import sys; print(len(sys.argv), repr(sys.argv))' \
  'argument with spaces' 'two'
```

Observe the output to confirm that the string with spaces remains one argument and the new command replaced the default `CMD`.

### Step 3: Stop the container and observe the result

```bash
docker stop --timeout 10 entrypoint-test
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' entrypoint-test
docker logs entrypoint-test
```

Python's default HTTP server can exit when receiving the stop signal. For real applications, check logs or metrics to confirm graceful shutdown completed.

### Step 4: Clean up the test environment

```bash
docker rm entrypoint-test
```

If the container was run with `--rm`, Docker removes it automatically once the process exits and a separate `docker rm` is unnecessary.

## 9. Entrypoint script design checklist

- Use exec form for `ENTRYPOINT` and `CMD` when wanting Docker to combine arguments cleanly.
- Determine whether the script accepts a complete command or only flags for a fixed executable.
- Use `"$@"` to preserve argument boundaries.
- Avoid `eval`, manually concatenated command strings, and shell form unless a shell is truly needed.
- Perform preparation steps before launching the application.
- End with `exec "$@"` when running a single main process.
- Ensure the application runs in the foreground and handles stop signals properly.
- Use `STOPSIGNAL` when the application expects a signal other than the default.
- Use `--init` or a suitable supervisor when child process management is required.
- Test the default command, command overrides, and argument data containing spaces.
- Test graceful shutdown with `docker stop` and observe exit status/logs.

## 10. Key takeaways

- `ENTRYPOINT` specifies the main program; `CMD` provides the default command or arguments.
- With exec-form `ENTRYPOINT`, a command after the image name replaces `CMD` and is appended to the entrypoint.
- Using exec form for both `ENTRYPOINT` and `CMD` keeps argument passing and signal delivery clear.
- In shell scripts, `"$@"` preserves each argument; unquoted `$@` can break parameter boundaries.
- `exec "$@"` replaces the shell with the application, keeping the PID and letting the application receive signals directly.
- Docker sends the stop signal to the main process—`SIGTERM` by default—followed by `SIGKILL` after the timeout.
- The application itself must implement graceful shutdown; `exec` does not write shutdown logic for the application.
- Use `--init` or a process supervisor when a container must manage child processes.
- Inspect `ENTRYPOINT`, `CMD`, logs, running processes, and exit status to diagnose startup failures.

When an entrypoint passes arguments intact and ends with `exec` in a single-main-process model, Docker tracks the application accurately, delivers stop signals directly, and receives an exit status aligned with the container lifecycle.
