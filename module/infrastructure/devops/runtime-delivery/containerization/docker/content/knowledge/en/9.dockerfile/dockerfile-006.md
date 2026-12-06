# ENTRYPOINT and How It Coordinates with CMD

When writing a Dockerfile, many people ask: **which program will run when the container starts, and which parameters can operators change?** The `ENTRYPOINT` and `CMD` instructions answer that exact question. Their seemingly subtle differences directly affect `docker run` behavior, Docker Compose, stop-signal handling, and the ability to reuse one image across environments.

In the **Dockerfile** chapter of the Docker module on application packaging and operations, this lesson focuses on selecting the main process and default startup arguments for a container. It connects to Docker Engine, images, BuildKit, Compose, resource limits, and security: an image should present a clear execution interface, containers should receive signals reliably, and deployment-time configuration overrides should be predictable.

## 1. Core idea: fixed program, default parameters

An effective mental model is:

- **`ENTRYPOINT`** defines the **main executable/command** the container runs.
- **`CMD`** provides the **default command** when no `ENTRYPOINT` is set, or the **default arguments** passed to `ENTRYPOINT` when combined appropriately.

Suppose an application named `reporter` has the following CLI:

~~~text
reporter --format json --limit 100
~~~

We may want the image to always run `reporter`, while letting operators change `--format` or `--limit` when creating a container. In that case:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/reporter"]
CMD ["--format", "json", "--limit", "100"]
~~~

Expected result when no extra arguments are passed:

~~~text
/usr/local/bin/reporter --format json --limit 100
~~~

When running:

~~~bash
docker run --rm reporter-image:1.0 --format csv --limit 20
~~~

Docker keeps **`ENTRYPOINT` intact** and replaces the **entire default `CMD`** with the arguments after the image name. Expected result:

~~~text
/usr/local/bin/reporter --format csv --limit 20
~~~

This is a key point: new arguments **replace the entire default `CMD` list**, rather than merging into old `CMD` flags. Arguments placed inside `ENTRYPOINT` itself are retained.

### 1.1. What does Docker Engine receive when creating a container?

The Dockerfile supplies image configuration fields. When `docker run` executes, the Docker CLI sends the container-creation request to Docker Engine; the Engine combines the image's defaults with container-creation options to determine the effective startup command.

~~~mermaid
flowchart TD
    D["Dockerfile"] --> B["docker build / BuildKit"]
    B --> I["Image config<br/>Entrypoint + Cmd"]
    I --> R["docker run / Compose<br/>container creation options"]
    R --> C["Container config<br/>effective Entrypoint + Cmd"]
    C --> P["Main process<br/>and argv arguments"]
    P --> S["Stop signals / exit code<br/>container lifecycle"]
~~~

After creating a container, editing the Dockerfile or building a new image **does not alter** the startup config saved in the old container. `docker restart` merely restarts that container with its existing configuration. To apply ENTRYPOINT/CMD changes from a new image or new runtime options, you must **create/recreate the container**.

## 2. Role distinction decision table

| Image configuration | No command/args passed to `docker run` | Args passed after image name |
|---|---|---|
| Only `CMD ["python", "app.py"]` | Runs `python app.py` | New command/args **replace the entire CMD** |
| `ENTRYPOINT ["python", "app.py"]` and `CMD ["--verbose"]` | Runs `python app.py --verbose` | Keeps `python app.py`, replaces `--verbose` with new args |
| Only `ENTRYPOINT ["/app/server"]` | Runs `/app/server` | New args are **appended to ENTRYPOINT** |
| `ENTRYPOINT` in **shell form** | Runs command string via shell as defined in Dockerfile | `CMD` / `docker run` args are usually **not passed usefully to the main program** |
| No effective ENTRYPOINT/CMD | No default command to start | Command must be specified at container creation, if environment permits |

With exec-form `ENTRYPOINT` and exec-form `CMD`, Docker concatenates the argument lists to produce the effective command. This combination is predictable and generally recommended for images packaged as a single tool or primary service.

**Inheritance note:** a base image may already define `ENTRYPOINT` or `CMD`. A child Dockerfile can override inherited values; when setting a new `ENTRYPOINT`, do not assume the base image's old `CMD` stays intact. Declare the intended `CMD` explicitly and inspect the final image configuration.

### 2.1. When to use standalone CMD?

If an image serves as a flexible runtime environment—such as a dev tools image whose default command opens a shell—standalone `CMD` fits well:

~~~dockerfile
FROM alpine:3.21
CMD ["/bin/sh"]
~~~

~~~bash
docker run -it --rm flexible-shell:lab
docker run --rm flexible-shell:lab echo hello
~~~

The second command **replaces the default command** `/bin/sh` with `echo hello`. With this style of image, users can easily run another program without needing `--entrypoint`.

The name `flexible-shell:lab` is illustrative; build the Dockerfile above with `docker build -t flexible-shell:lab .` before running.

### 2.2. When to use ENTRYPOINT together with CMD?

If the image is designed as **a specific application/tool** where users mainly change options, this pattern is clearer:

~~~dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo", "prefix:"]
CMD ["default-message"]
~~~

~~~bash
docker build -t greeting:lab .
docker run --rm greeting:lab
docker run --rm greeting:lab custom-message
~~~

Corresponding output:

~~~text
prefix: default-message
prefix: custom-message
~~~

`prefix:` lives in `ENTRYPOINT`, so it remains intact. The argument `custom-message` replaces `CMD ["default-message"]`. This tiny lab shows array concatenation logic without needing application code.

## 3. Two forms: exec form and shell form

Both `ENTRYPOINT` and `CMD` support two key syntaxes. Your choice impacts argument splitting, environment variable expansion, the process tree, and signals sent by Docker when stopping a container.

### 3.1. Exec form — JSON array

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/main.py"]
CMD ["--mode", "serve", "--port", "8080"]
~~~

Each element is a raw argument string, not a shell snippet to be re-parsed. Docker does not inject `/bin/sh -c` between ENTRYPOINT and the application. This:

- Preserves exact boundaries of every argument, including spaces.
- Reduces bugs from unexpected shell expansion or quoting.
- Eliminates an unnecessary shell layer between Docker and the application process.
- Makes the executed command and stop-signal delivery straightforward.

**JSON syntax requires double quotes** around strings, not single quotes as in Python:

~~~dockerfile
# Valid
ENTRYPOINT ["python", "/app/main.py"]

# Invalid JSON syntax for exec form
# ENTRYPOINT ['python', '/app/main.py']
~~~

Exec form does not perform automatic **shell expansion**. For example:

~~~dockerfile
ENV GREETING=hello
ENTRYPOINT ["echo", "$GREETING"]
~~~

`echo` receives the literal string **`$GREETING`**, not `hello` from a shell. If a program needs configuration via environment variables, it is best for the **application itself to read environment variables**, or to use an explicit startup script when shell logic is genuinely needed.

### 3.2. Shell form — command string via shell

~~~dockerfile
CMD python /app/main.py --mode serve
~~~

On Linux, shell form normally runs via `/bin/sh -c` (subject to the `SHELL` instruction). This allows shell constructs such as:

~~~dockerfile
ENV APP_MODE=serve
CMD echo "Mode=$APP_MODE" && python /app/main.py
~~~

However, shell form has consequences:

- Arguments are interpreted under shell rules, making quoting and special characters error-prone.
- The shell may become PID 1 while the app runs as a child process; depending on the shell/command structure, `exec` optimizations might occur, but do not rely on that assumption.
- If the shell does not forward signals, the application may miss `SIGTERM` when Docker stops the container.
- **Shell-form ENTRYPOINT** generally prevents `CMD` and trailing `docker run` arguments from reaching the app as intended.

Specifically avoid this confusing mix:

~~~dockerfile
ENTRYPOINT echo "server-starting" && python /app/main.py
CMD ["--port", "8080"]
~~~

In this example, `CMD ["--port", "8080"]` **does not become arguments to Python** via list concatenation as in exec form. If you want a fixed executable with customizable flags, switch to exec form.

### 3.3. Shell-form CMD paired with exec-form ENTRYPOINT

If you write:

~~~dockerfile
ENTRYPOINT ["python", "/app/main.py"]
CMD --mode serve
~~~

Shell-form `CMD` is a command intended for shell execution, **not** a plain argument array `["--mode", "serve"]`. When combined with exec-form ENTRYPOINT, the result can be unexpected because shell-wrapper tokens get passed to the program.

The clean, predictable form is:

~~~dockerfile
ENTRYPOINT ["python", "/app/main.py"]
CMD ["--mode", "serve"]
~~~

**Rule of thumb:** when `CMD` supplies *default arguments* to `ENTRYPOINT`, write **both in exec form**.

## 4. Runtime override mechanisms

Consider this image:

~~~dockerfile
FROM alpine:3.21
ENTRYPOINT ["echo", "fixed"]
CMD ["default"]
~~~

Build it as `entry-cmd:lab`:

~~~bash
docker build -t entry-cmd:lab .
~~~

These commands demonstrate how Docker resolves arguments at **container creation time**:

| Command | Effective command (conceptual) | Expected output |
|---|---|---|
| `docker run --rm entry-cmd:lab` | `echo fixed default` | `fixed default` |
| `docker run --rm entry-cmd:lab alpha beta` | `echo fixed alpha beta` | `fixed alpha beta` |
| `docker run --rm --entrypoint echo entry-cmd:lab hello` | `echo hello` | `hello` |
| `docker run --rm --entrypoint /bin/sh entry-cmd:lab -c "echo override"` | `/bin/sh -c "echo override"` | `override` |

Docker command syntax splits into:

~~~text
docker run [Docker options] IMAGE [COMMAND] [ARG...]
~~~

Everything after the image name overrides the default `CMD`. To replace the `ENTRYPOINT` executable itself, pass `--entrypoint` **before the image name**.

### 4.1. What happens when using `--entrypoint`?

`--entrypoint` overrides the entrypoint defined in the image. When overriding with this option, **the image's default CMD is not automatically preserved**. You must therefore supply appropriate commands/arguments after the image name if the replacement executable needs them.

Example quick check inside an image containing `/bin/sh`:

~~~bash
docker run --rm --entrypoint /bin/sh entry-cmd:lab -c 'printf "debug-ok\n"'
~~~

This is useful for debugging an image whose default entrypoint fails, and does not modify the image itself. The container uses the entrypoint chosen for this run; running the image again without `--entrypoint` restores the image defaults.

### 4.2. `docker exec` is not overriding ENTRYPOINT

While a container is **running**, you can run:

~~~bash
docker exec <container-name> ps
~~~

Replace `<container-name>` with a real name. `docker exec` launches an **additional process** inside an already-running container; it **does not alter PID 1, ENTRYPOINT, or CMD used to create the container**.

Key distinction:

- `docker run --entrypoint ...`: chooses the main process when **creating a new container**.
- `docker exec ...`: runs an extra command in an **existing running container**.
- `docker restart ...`: stops and restarts the **old container**, keeping the entrypoint/cmd saved at creation time.

## 5. PID 1, container lifecycle, and stop signals

A container's main process normally runs as **PID 1 inside the container's PID namespace** if no init or wrapper precedes it. When Docker Engine stops a container via `docker stop`, the Engine sends the **stop signal** (default typically `SIGTERM`) to the main process, waits a grace period, and then sends `SIGKILL` if the process has not exited.

Consequently, ENTRYPOINT choice determines not just **what runs**, but **where signals go**.

~~~mermaid
flowchart TD
    D["docker stop container"] --> P{"Who is PID 1?"}
    P -->|"Exec ENTRYPOINT"| A["Application runs as PID 1"]
    P -->|"Shell wrapper"| SH["/bin/sh runs as PID 1"]
    P -->|"Docker --init / Compose init"| IN["Tiny init runs as PID 1"]
    A --> H["App must handle SIGTERM"]
    SH --> F["Shell must forward signals or exec"]
    IN --> FW["Init forwards signals and reaps orphans"]
    FW --> H
    F --> H
~~~

### 5.1. Why is exec form usually preferred?

With:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

Docker runs Python directly rather than wrapping it in a shell spawned by shell form. Without a separate init, the Python process becomes PID 1 and receives stop signals directly.

However, PID 1 on Linux has **special semantics for signals whose default action is termination**. Never assume an application gracefully shuts down merely because it runs as PID 1. The app needs **explicit signal handlers / shutdown logic**, especially to close connections, flush buffers, and clean up child processes.

### 5.2. Entrypoint scripts and `exec "$@"`

Many apps need setup before launching, such as checking configuration, creating temp directories, or fixing file permissions. You can write an entrypoint script:

~~~sh
#!/bin/sh
set -eu

# Minimal environment prep; never log secrets
umask 077

# Replace shell process with the command received from CMD
exec "$@"
~~~

And corresponding Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "--mode", "serve"]
~~~

`exec "$@"` replaces the current shell with the program and arguments provided by `CMD` or container-creation overrides. It retains the existing PID rather than leaving a shell wrapper sitting between Docker and the application.

**Compare the two Dockerfile patterns:**

| Pattern | ENTRYPOINT | CMD | When to use |
|---|---|---|---|
| **Fixed executable** | `["python", "-u", "/app/app.py"]` | `["--mode", "serve"]` | Users mainly override **options** of one application |
| **Prep script then exec full command** | `["/usr/local/bin/entrypoint.sh"]` | `["python", "-u", "/app/app.py", "--mode", "serve"]` | Users can replace the **entire command** after prep runs |

In the second pattern, running `docker run image --mode check` causes the script to attempt `exec --mode check` and fail because `--mode` is not an executable. To alter execution there, pass the **full command**, such as `docker run image python -u /app/app.py --mode check`, or adapt the script to prepend the executable to incoming flags.

### 5.3. Should you use a tiny init?

If an app spawns multiple child processes, consider zombie/orphan reaping responsibilities. Docker supports:

~~~bash
docker run --init --rm your-app-image:1.0
~~~

Docker injects a **tiny init** (commonly Tini) as PID 1, launches the application underneath, forwards signals, and reaps adopted orphan processes. In Compose, set `init: true`.

A tiny init does not fix every shell wrapper issue: if init forwards a signal to a shell that fails to forward it to the real app, shutdown can still break. Init also cannot `wait` on behalf of a still-alive parent neglecting its own direct children.

For orderly shutdown, combine **exec form or a wrapper using `exec`**, application signal handlers, an adequate stop grace period, and init if orphan management is needed.

## 6. End-to-end lab: a Python image with defaults that accepts flag overrides

This lab demonstrates `ENTRYPOINT` + `CMD` end-to-end: by default it runs an HTTP service, and when needed it runs a quick check via `--mode check` without **modifying the image**.

**Prerequisites:** Docker Engine running Linux containers, Docker CLI, host port 8080 free. Create a new directory `entry-cmd-demo` with three files:

~~~text
entry-cmd-demo/
├── Dockerfile
├── app.py
└── compose.yaml   # created in section 7
~~~

No external Python packages are needed; the example uses the standard library.

### 6.1. File `app.py`

~~~python
import argparse
import os
import signal
from http.server import BaseHTTPRequestHandler, HTTPServer

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["serve", "check"], default="serve")
parser.add_argument("--port", type=int, default=8080)
parser.add_argument("--message", default="hello-from-container")
args = parser.parse_args()

print(
    f"startup pid={os.getpid()} mode={args.mode} message={args.message}",
    flush=True,
)

if args.mode == "check":
    print("config-check-ok", flush=True)
    raise SystemExit(0)

stopping = False


def handle_stop(signum, _frame):
    global stopping
    print(f"received={signal.Signals(signum).name}", flush=True)
    stopping = True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (args.message + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

server = HTTPServer(("0.0.0.0", args.port), Handler)
server.timeout = 0.5
print(f"listening=0.0.0.0:{args.port}", flush=True)

while not stopping:
    server.handle_request()

server.server_close()
print("graceful-shutdown-complete", flush=True)
~~~

The script has two modes: `serve` starts an HTTP server, and `check` exits immediately after validating arguments. The `SIGTERM` handler only sets a flag; the `handle_request()` loop uses a timeout so the program exits the loop cleanly and closes the socket without calling `server.shutdown()` inside the signal handler.

### 6.2. File `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

# App only needs to read code and bind port 8080
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["--mode", "serve", "--port", "8080"]
~~~

Meaning of the final lines:

- `ENTRYPOINT` defines **Python + script path** as the main executable; `-u` disables standard Python stdout/stderr buffering.
- `CMD` supplies default args `--mode serve --port 8080`, appended to ENTRYPOINT at container creation.
- `USER` runs the app under a non-root UID/GID. Port 8080 requires no root privileges in standard Linux configurations.
- `EXPOSE` documents the port the app expects to listen on; it **does not publish the port to the host**.
- `COPY` puts code into the image, while BuildKit manages builds/caching relative to the Dockerfile and build context.

### 6.3. Build and inspect image config

In `entry-cmd-demo`:

~~~bash
docker build -t entry-cmd-demo:1.0 .
docker image inspect entry-cmd-demo:1.0 --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
~~~

Output resembles:

~~~text
entrypoint=["python","-u","/app/app.py"] cmd=["--mode","serve","--port","8080"]
~~~

Note that `docker image inspect` displays **image defaults**. To inspect the effective config of a specific container, run `docker inspect` on that container.

### 6.4. Use default CMD to serve HTTP

~~~bash
docker run -d \
  --name entry-cmd-web \
  -p 127.0.0.1:8080:8080 \
  entry-cmd-demo:1.0
docker ps --filter name=entry-cmd-web
docker logs --tail 20 entry-cmd-web
curl http://127.0.0.1:8080/
~~~

On PowerShell, enter `docker run -d --name entry-cmd-web -p 127.0.0.1:8080:8080 entry-cmd-demo:1.0` on **one line** and use `curl.exe http://127.0.0.1:8080/` to avoid alias differences.

Expected HTTP output:

~~~text
hello-from-container
~~~

The container runs Python with `--mode serve --port 8080` supplied by default CMD.

Stop gracefully and inspect logs:

~~~bash
docker stop -t 10 entry-cmd-web
docker logs --tail 20 entry-cmd-web
docker inspect entry-cmd-web --format 'exit={{.State.ExitCode}}'
docker rm entry-cmd-web
~~~

Logs should show `received=SIGTERM` and `graceful-shutdown-complete`. This confirms that choosing exec-form ENTRYPOINT for a signal-aware app makes `docker stop` work as designed.

### 6.5. Replace the entire CMD with new arguments

No image rebuild needed. Run:

~~~bash
docker run --rm entry-cmd-demo:1.0 --mode check
~~~

Expected output:

~~~text
startup pid=1 mode=check message=hello-from-container
config-check-ok
~~~

The list `--mode check` **replaces `CMD ["--mode", "serve", "--port", "8080"]`**, while `ENTRYPOINT ["python","-u","/app/app.py"]` stays intact. The script falls back to `argparse` defaults for unpassed flags like `--port`; those defaults come **from the application**, not from Docker keeping part of the old CMD.

You can customize further:

~~~bash
docker run --rm entry-cmd-demo:1.0 --mode check --message "preflight-accepted"
~~~

### 6.6. Override ENTRYPOINT to inspect the environment

~~~bash
docker run --rm --entrypoint python entry-cmd-demo:1.0 --version
docker run --rm --entrypoint /bin/sh entry-cmd-demo:1.0 -c 'id && ls -l /app'
~~~

The first swaps the executable to `python`; the second opens a shell in a short-lived container to check user and copied files. The original image retains its built ENTRYPOINT/CMD; `--entrypoint` affects only the container created for that run.

When debugging an image without a shell, `--entrypoint /bin/sh` fails if `/bin/sh` is absent. That is expected in distroless or minimal images; use appropriate debugging methods rather than assuming a shell is always present.

## 7. Combining with Docker Compose

Compose lets you configure container startup per service. The corresponding fields are:

- **`entrypoint`:** overrides the image's ENTRYPOINT when set to a non-`null` value.
- **`command`:** overrides the image's CMD when set to a non-`null` value.

File `compose.yaml` in the lab directory:

~~~yaml
services:
  web:
    build:
      context: .
    image: entry-cmd-demo:1.0
    command:
      - --mode
      - serve
      - --port
      - "8080"
      - --message
      - "hello-from-compose"
    ports:
      - "127.0.0.1:8080:8080"
    init: true
    stop_grace_period: 15s
    restart: unless-stopped
~~~

Because the service **does not declare `entrypoint`**, Compose uses the image's ENTRYPOINT. The `command` field overrides the default CMD and passes new arguments to Python.

- `init: true` instructs Docker to run a tiny init as PID 1 to forward signals and reap orphans. Python is **no longer PID 1**, though it remains the main application.
- `stop_grace_period: 15s` gives the app time to shut down before being forcefully killed.
- `restart: unless-stopped` sets the container restart policy; it does not rebuild images or pick up new source code.
- `ports` publishes the HTTP port only on host loopback.

Run:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail 20 web
curl http://127.0.0.1:8080/
~~~

Expected HTTP response:

~~~text
hello-from-compose
~~~

You can launch a one-off check container through Compose while preserving the image's ENTRYPOINT:

~~~bash
docker compose run --rm web --mode check
~~~

With `docker compose run`, arguments after the service name override the service's default command for that run; it typically **does not publish service ports** unless `--service-ports` is passed. This suits one-off checks or migrations.

### 7.1. When should you override `entrypoint` in Compose?

Suppose you want a service to run a different executable present in the image:

~~~yaml
services:
  debug:
    image: entry-cmd-demo:1.0
    entrypoint: ["python", "--version"]
~~~

When Compose specifies a non-`null` `entrypoint`, it does not retain the image's default CMD as arguments to pass along. Thus, the config above prints the Python version and the container exits. If the new executable needs arguments, declare `command` explicitly.

This is a separate example for a `debug` service, **not a block to insert into the running `web` service**.

### 7.2. Avoid confusing `command` with a shell script

A string-form Compose `command` **is not automatically executed inside a shell the way Dockerfile shell-form CMD is**. If you need shell features like `&&`, pipes, or shell env expansion, explicitly invoke a shell, e.g.:

~~~yaml
services:
  tool:
    image: alpine:3.21
    command: ["/bin/sh", "-c", "echo start && echo done"]
~~~

Shell syntax must be handled carefully if parameters come from untrusted input. For normal applications, prefer **exec-form lists** and keep logic inside the application or a controlled script.

### 7.3. Is changing `command` and running `restart` enough?

No. `docker compose restart web` normally restarts the existing container with its **creation-time configuration**. After editing `command`, `entrypoint`, image tags, or Dockerfile, run a **recreate** workflow with `docker compose up -d --build` and verify the active container/image.

After the lab:

~~~bash
docker compose down
~~~

Do not casually run `docker compose down --volumes` when services hold persistent data; cleaning containers and cleaning volumes have very different impacts.

## 8. Inspecting the actual command with `docker inspect`

Reading the Dockerfile is not enough to know how a running container was configured. An image may inherit instructions from its base, while Docker CLI/Compose can override fields at container creation.

Useful commands:

~~~bash
docker image inspect entry-cmd-demo:1.0 --format '{{json .Config.Entrypoint}}'
docker image inspect entry-cmd-demo:1.0 --format '{{json .Config.Cmd}}'
docker ps -a
docker inspect <container-name> --format '{{json .Config.Entrypoint}}'
docker inspect <container-name> --format '{{json .Config.Cmd}}'
docker inspect <container-name> --format '{{.Path}} {{json .Args}}'
~~~

Replace `<container-name>` with a real container name/ID. `.Path` and `.Args` show the exact command Docker recorded for the container—very helpful when asking: "Why is this container running a different program than expected?"

Distinguish:

| Inspection target | Question answered |
|---|---|
| `docker image inspect ... .Config.Entrypoint` | What default ENTRYPOINT is recorded in the **image**? |
| `docker image inspect ... .Config.Cmd` | What default CMD is recorded in the **image**? |
| `docker inspect container ... .Config.Entrypoint` | Which effective ENTRYPOINT did this specific container receive at creation? |
| `docker inspect container ... .Config.Cmd` | Which CMD/argument list did this specific container receive? |
| `docker inspect container ... .Path/.Args` | What command did the Engine record to start the container? |
| `docker top <container>` | Which processes are **currently running** inside the container? |

With a shell wrapper, the application may spawn child processes. Combine `docker top`, application logs, and `inspect` when diagnosing signals or shutdown behavior.

## 9. Design principles for ENTRYPOINT/CMD in deployable images

### 9.1. Give an image a clear command-line interface

For a CLI tool, a common pattern is:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/report-generator"]
CMD ["--format", "json"]
~~~

Users change only flags:

~~~bash
docker run --rm report-image:1.0 --format csv
~~~

For an image intended to run **multiple distinct commands**, standalone CMD or a wrapper ending in `exec "$@"` may fit better. Pick one consistent style so operators don't have to guess whether arguments after the image name are "flags" or a "new command."

### 9.2. Shutdown handling and PID 1 must be verified

Images should cooperate cleanly with `docker stop`, supervision systems, and Compose. Check:

1. Does the main process actually receive the stop signal?
2. Does the application finish in-flight requests, flush data, and close connections within the grace period?
3. If there is a shell wrapper, does it use `exec` or forward signals properly?
4. If spawning workers/subprocesses, does the parent reap children and handle orphans appropriately?
5. Do exit codes accurately reflect success/failure for Docker and orchestrators?

Do not see a container enter `Exited` and assume it shut down cleanly. Logs and exit codes distinguish graceful shutdown from being killed by `SIGKILL` after timeout.

### 9.3. Security and supply chain protection

ENTRYPOINT/CMD determine which code runs when containers start. Keep in mind:

- **Pin image/dependency versions** and verify sources in the build chain; patches in a new image apply only after deploying new containers.
- **Minimize privileges:** run as non-root whenever possible; avoid requiring `--privileged` or mounting the Docker socket just so an entrypoint can run setup steps.
- **Never put secrets in command-line arguments:** arguments can appear in inspect metadata, process listings, or logs. Use appropriate secret-delivery mechanisms instead of placing passwords/tokens in CMD/ENTRYPOINT.
- **Avoid shell injection:** when using `sh -c` or `eval`, never concatenate user-controlled input directly into command strings.
- **Limit startup side effects:** entrypoints should not run destructive migrations on every restart without explicit synchronization/rollback design.
- **Do not write critical data to the writable layer** expecting it to survive container recreation. Use volumes or suitable data services with backups.
- **Log to stdout/stderr** and configure logging drivers/rotation; sensitive prep steps must not print secrets.

These decisions allow Dockerfiles to be built cleanly with BuildKit, verified in CI/CD, and deployed consistently with Docker Compose or other operational platforms.

## 10. Common errors and fixes

| Symptom | Common cause | How to verify/fix |
|---|---|---|
| `docker run image --flag` says "executable file not found" | Image only uses CMD, and new args replace whole CMD so `--flag` is treated as executable | Check `docker image inspect`; add fixed ENTRYPOINT or pass full executable |
| Passed `--port 8081` yet app uses old port | Shell-form ENTRYPOINT ignores args, or app doesn't parse flag | Check effective ENTRYPOINT/CMD, switch to exec form, verify CLI parser |
| Dockerfile has `CMD ["--flag"]` but container unexpectedly runs a shell | ENTRYPOINT/CMD mixed exec and shell forms | Write both ENTRYPOINT and CMD in exec form when CMD supplies args |
| Container refuses to stop on `docker stop` | Shell wrapper fails to forward SIGTERM, app ignores signals, or timeout too short | `docker top`, `docker logs`, inspect Path/Args; use `exec "$@"` and signal handlers |
| `docker run --entrypoint ...` fails due to missing args | Default CMD is no longer kept as expected when overriding entrypoint | Pass full required args after image name |
| `docker exec` shows another process but restart changes nothing | `docker exec` only runs an auxiliary process | Create a new container with the right ENTRYPOINT/CMD |
| Edited Dockerfile CMD, yet `docker restart` runs old command | Container keeps creation-time config; image rebuild doesn't update existing container | Rebuild and recreate container; check image ID and Config |
| Changed Compose `command`, yet container keeps old flags | Only ran `docker compose restart` | Run `docker compose config` then `docker compose up -d` |
| Entrypoint script fails with `permission denied` | Missing execute bit or file permissions | Check `COPY`, `chmod +x`, `USER`, and file permissions |
| Script reports `/bin/sh^M` or fails on Linux | Shell script has CRLF line endings or bad shebang | Convert to LF, verify interpreter exists in image |
| `exec "$@"` fails with missing command | Empty CMD, or only flags passed when wrapper expected full command | Declare CMD with executable and args; check section 5 patterns |
| Variable `$APP_VAR` not expanded | Exec form does not invoke a shell | Have the app read env directly or use an explicit wrapper |
| `--entrypoint /bin/sh` fails on minimal image | Image contains no shell | Use image-appropriate debugging strategies rather than assuming a shell exists |
| CMD unexpectedly changed in multi-stage Dockerfile | Value in final stage or base image differs from expectation | Inspect final image; declare ENTRYPOINT/CMD explicitly in final stage |

### 10.1. Diagnostic checklist when a "container runs the wrong command"

Follow in order:

1. **Inspect image config:** `docker image inspect IMAGE --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'`.
2. **Inspect container config:** `docker inspect CONTAINER --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'`.
3. **Inspect live processes:** `docker top CONTAINER` (if running) and `docker logs CONTAINER`.
4. **Trace override points:** arguments after image name in `docker run`, `--entrypoint`, or `command`/`entrypoint` in Compose.
5. **Separate build from deploy:** identify which image ID the container uses; to apply a new image, recreate the container instead of merely restarting.
6. **Verify signals and exit code:** perform a graceful stop with adequate grace period, inspect shutdown logs and exit code.

This sequence pinpoints root causes without deleting volumes, making blind Dockerfile edits, or endlessly restarting projects.

## 11. Capstone exercise and completion criteria

**Scenario:** A team releases an image containing a report-processing app. By default, containers must run an HTTP server; when CI/CD needs to validate config, the same image must run in `check` mode and exit with code 0. In production, Compose must customize the message and configure graceful stop timeout. The team noticed `docker restart` didn't apply updated `CMD` changes and a container was once force-killed before closing connections.

Perform and explain the following evidence:

| Evidence | What to explain |
|---|---|
| Dockerfile with exec-form ENTRYPOINT and default CMD | Which part is the fixed executable, and which is default arguments? |
| `docker image inspect` showing Entrypoint and Cmd | How are these two fields stored as image metadata? |
| `docker run --rm image --mode check` | Why does `--mode check` replace the entire CMD while preserving ENTRYPOINT? |
| `docker run --entrypoint python image --version` | Why is the default CMD no longer passed automatically? |
| HTTP container receiving `docker stop` and logging cleanup | How do PID 1, SIGTERM, and grace period interact? |
| Compose overriding args via `command`, with `init: true` | Why isn't overriding ENTRYPOINT needed, and who becomes PID 1? |
| Before/after results of `docker compose up -d --build` | Why must the container be recreated when config/image changes? |
| Explanation of choosing shell wrapper vs. exec form | When is `exec "$@"` needed, and when is no shell needed? |
| Security measures list | Why keep tokens out of CMD, and why run as non-root? |

**Quick self-check:**

- **When both ENTRYPOINT and CMD are in exec form, what does Docker run?** Concatenates the ENTRYPOINT array with the CMD array to build the command and default args.
- **What do args after the image name in `docker run` override?** The entire default CMD, keeping ENTRYPOINT intact unless `--entrypoint` is used.
- **How do you override the main executable?** `docker run --entrypoint ...`, or `entrypoint` in Compose; check what CMD/command args must be passed.
- **Why do shell-form ENTRYPOINTs often break stopping?** The shell can sit at PID 1 and fail to forward SIGTERM to the main app.
- **Why is `exec "$@"` useful?** It replaces the shell wrapper with the target program, preserves argument boundaries, and avoids an unnecessary parent process.
- **Does `init: true` automatically fix every signal problem?** No. A tiny init forwards signals and reaps orphans within its scope; scripts and apps still must handle signals properly.
- **Why does editing CMD in a Dockerfile and running restart have no effect?** Existing containers keep the image ID and config chosen at creation; rebuild/deploy and recreate the container.
- **Why avoid storing secrets in CMD/ENTRYPOINT?** Commands and args can leak via metadata, process inspection tools, and logs.

Once you can explain **who the main executable is, where default arguments come from, what can be overridden at container creation, and how PID 1 receives signals**, you understand how ENTRYPOINT coordinates with CMD. From this foundation, Dockerfiles can package apps with stable runtime interfaces; BuildKit produces verifiable artifacts, while Docker Compose and operational platforms can override parameters, monitor, and stop services predictably.
