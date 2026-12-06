# Describing ports, commands, environment variables, and data storage

## 1. Why does Docker Compose need to describe these four configuration groups?

A Docker image captures **what is packaged**: the application, runtime, filesystem layers, `CMD`/`ENTRYPOINT` metadata, `ENV`, and `EXPOSE` if present. However, when running that same image across development, testing, and production, the following factors change:

- **Ports:** which hosts need to access the application, through which host port, and over which TCP/UDP protocol?
- **Command:** what process starts the container, does it need arguments, a different working directory, or an init process?
- **Environment variables:** which parameters enter the runtime process, where do they come from, and how do they vary across deployments?
- **Data storage:** do configuration files come from the host, does business data need to survive container recreation, or is it purely ephemeral?

Docker Compose lets you declare all of these in YAML and bring up a group of services consistently. Instead of memorizing a long `docker run` command with dozens of flags, you keep the configuration in `compose.yaml`, validate it with `docker compose config`, and create/run services with `docker compose up`.

Minimal example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    command: ["nginx", "-g", "daemon off;"]
    environment:
      APP_ENV: "development"
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

This configuration illustrates all **four field groups** in a single service. However, `APP_ENV` here merely enters the process environment; **Nginx does not automatically change behavior** just because that variable exists. You must also create `./site` with valid HTML files before running. Subsequent sections build a complete example that actively uses environment variables and persistent storage.

This lesson belongs to the **Docker Compose** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, connecting Docker Engine, images/containers, networking, volumes, Dockerfile/BuildKit, and controlled operations. It helps you understand runtime configuration by its **actual semantics**, avoiding the mistake of assuming "having YAML" means "the app is listening properly, reading the right variables, and persisting data safely."

After this lesson, you will be able to:

1. Read/write `services.<name>.ports` and distinguish host port, container port, host IP, and `expose`.
2. Use `command`/`entrypoint` and understand their relationship to `CMD`/`ENTRYPOINT` in the image.
3. Declare `environment`, `env_file`, and `.env` interpolation; identify variable sources and common precedence rules.
4. Use `volumes` with **bind mounts, named volumes**, read-only modes, and `tmpfs` for temporary data.
5. Build a Compose lab using a Python HTTP server to observe **ports, startup commands, environment variables, and data retained after recreation**.
6. Inspect configuration using `docker compose config`, `ps`, `logs`, `exec`, and `docker inspect`.
7. Identify port conflicts, wrong source files, missing env vars, nonexistent commands, and lost data.
8. Apply least-privilege permissions, secret management, and minimal-publishing principles.

> **Scope:** Examples use Docker Compose v2 via `docker compose` and Linux containers on Docker Engine, with a POSIX shell for terminal work. Docker Desktop/Windows, Compose version, cgroup driver, and network platform may alter certain details. Run labs only on authorized Docker Engines, and never run `down -v` or data-wiping commands on real data just to test an exercise.

## 2. Compose structure and what belongs to image, service, and project

A Compose file describes **services**, **networks**, **volumes**, and optionally **configs/secrets**. Each service defines how to create containers; a Compose project groups services along with shared networks and resources managed under one project name.

```mermaid
flowchart LR
    YAML["compose.yaml\nservices + volumes + networks"] --> CLI["docker compose config/up"]
    CLI --> Engine["Docker Engine"]
    Engine --> Web["Container web\nports + command + env"]
    Engine --> Data["Named volume\napp-data"]
    Engine --> Net["Project network\nservice discovery"]
    Data --> Web
    Net --> Web
```

Structural example:

```yaml
name: compose-training

services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_MODE: "training"
    ports:
      - "127.0.0.1:18090:8000"
    volumes:
      - "./server.py:/app/server.py:ro"
      - "app-data:/data"

volumes:
  app-data:
```

This snippet illustrates the fields; `server.py` must exist and be readable, and the program inside must listen on port 8000. Setting `name:` is optional to keep the project name stable; ensure it does not collide with another project on the same Docker Engine.

### 2.1. Which fields are configuration, and what happens at runtime?

| Field | What Compose instructs Docker to do | What does not happen automatically |
| --- | --- | --- |
| `image` | Uses/pulls matching image per policy | Does not prove the app runs properly |
| `build` | Builds image from source/Dockerfile | Does not publish any ports |
| `ports` | Sets up host-to-container port binding | Does not make the app open a listener |
| `command` | Overrides the image's default command | Does not modify bytes inside the image |
| `environment` | Sets variables in the container process environment | Does not force the app to read them |
| `env_file` | Reads env values from a file for the container | Does not turn that file into a secret store |
| `volumes` | Mounts storage paths into the container | Does not back up or sync data |
| `networks` | Attaches container to specified Docker networks | Does not create authentication between services |
| `healthcheck` | Configures how health checks run | Does not measure full SLOs or replace readiness routing |

Never claim Compose replaces a Dockerfile. **A Dockerfile builds an image**; **Compose describes how that image is run and wired to other resources**. Changing `command`, ports, variables, or volumes can make the exact same image behave very differently at runtime.

### 2.2. Basic commands before execution

```bash
docker compose version
docker compose config
docker compose config -q
docker compose ps
```

- `docker compose config` merges/processes Compose configs and prints the normalized, interpolated configuration; use it to catch YAML/path/variable errors **before creating containers**.
- `docker compose config -q` validates the config quietly where supported; the exit code reports success or failure.
- `docker compose ps` lists containers belonging to the **current Compose project**, not all containers on the host.
- Commands depend on working directory, `compose.yaml`, and `-f`/`--project-name`. Verify the **selected project** to avoid acting on the wrong workload.

**Warning:** `docker compose config` can print interpolated variable values, including **passwords if you place passwords in `environment`**. Never paste raw output into public tickets or logs.

## 3. `ports`: publishing container ports to the Docker host

`services.web.ports` creates a mapping from a **host port** to a **listening container port**. When the app serves on container port 8000 and a developer wants to open `http://127.0.0.1:18090` on the Docker host:

```yaml
services:
  app:
    image: example/my-api:1.0
    ports:
      - "127.0.0.1:18090:8000"
```

`example/my-api:1.0` is a **hypothetical** image. When a real app listens on `0.0.0.0:8000` inside the container, the mapping intent is:

```mermaid
flowchart LR
    Browser["Client on Docker host\n127.0.0.1:18090"] --> Host["Docker host\nloopback:18090"]
    Host --> Docker["Port publishing\nNAT/forwarding"]
    Docker --> Container["Container app\n:8000/TCP"]
```

### 3.1. Short syntax and long syntax

| Compose syntax | Purpose |
| --- | --- |
| `"18090:8000"` | Host port 18090 → container port 8000, default host IP per daemon/network |
| `"127.0.0.1:18090:8000"` | Binds host IPv4 loopback, typically suitable for local dev |
| `"8000"` | Publishes container port 8000 to an ephemeral host port chosen by Docker |
| `"127.0.0.1:1053:53/udp"` | Publishes UDP using the specified mapping |
| `"[::1]:18090:8000"` | Requests IPv6 loopback; depends on host/driver capabilities |

Long syntax example to separate every component explicitly:

```yaml
services:
  app:
    image: example/my-api:1.0
    ports:
      - target: 8000
        published: "18090"
        host_ip: 127.0.0.1
        protocol: tcp
```

- `target` is the **container port**.
- `published` is the **host port**.
- `host_ip` is the Docker host address to bind.
- `protocol` selects TCP or UDP. Docker does not convert TCP to UDP or HTTP to HTTPS.

**Always quote** port mapping strings in YAML and check `docker compose config`; avoid letting the YAML parser misinterpret colons or numbers.

### 3.2. Omitting host IP: risk of overly broad publishing

```yaml
ports:
  - "18090:8000"
```

This syntax can bind the port on **multiple host interfaces** depending on Docker Engine/network defaults—it does not mean "local-only access." If you only need a browser on the Docker host, prefer:

```yaml
ports:
  - "127.0.0.1:18090:8000"
```

Loopback binding must still be verified against your Docker Engine version, Docker Desktop/remote context, routing, and firewall policies. It narrows reachability in standard setups, without providing TLS, access control, or absolute protection across all network topologies.

### 3.3. `expose` vs `ports`

```yaml
services:
  api:
    image: example/my-api:1.0
    expose:
      - "8000"
```

`expose` documents a **container port** the service intends to serve; it **creates no host port binding**. Services **on the same user-defined Docker network** can usually reach `http://api:8000` even without `expose`, provided the app actually listens on that port.

Meanwhile, `ports` is for clients connecting through a **Docker host** endpoint or dedicated ingress routing. Internal-only databases, queues, or APIs **do not need host-published ports** for other containers to reach them.

### 3.4. Host port is not container port

Suppose you declare `"127.0.0.1:18090:8000"`:

| Client | Address to call | Why? |
| --- | --- | --- |
| Directly on the Docker host | `http://127.0.0.1:18090` | Goes through host published port |
| Container `worker` on the same Compose network | `http://app:8000` | Uses service DNS name and **container port** |
| Container `worker` calling `http://localhost:18090` | Usually **wrong** | `localhost` refers to `worker` itself |
| Laptop using a remote Docker context | `http://127.0.0.1:18090` on laptop typically **does not reach the remote server** | Loopback belongs to the caller's machine, not the remote host |

Likewise, declaring `ports` does not force the app to open a port. If the app listens only on `127.0.0.1:8000` **inside the container**, forwarding to the container IP can fail. The app must listen on an interface accepting external/network traffic, typically `0.0.0.0:8000` for IPv4.

### 3.5. Verifying actual port mappings

```bash
docker compose up -d
docker compose ps
docker compose port app 8000

# Get actual container ID for service app:
docker compose ps -q app
```

Cross-check:

```bash
docker inspect --format '{{json .NetworkSettings.Ports}}' YOUR_CONTAINER_ID
```

`YOUR_CONTAINER_ID` is a placeholder; substitute the ID returned by `docker compose ps -q app`. The `PORTS` column in `docker compose ps`, `docker compose port`, or `docker port` provides better evidence than reading YAML alone. Never assume the system is healthy just because a port mapping exists.

### 3.6. Less obvious caveats

- `ports` can create multiple bindings and protocols. Fixed host ports can **collide** across services/projects on the same host.
- `docker compose run` creates a one-off container and normally **does not publish service ports by default**, unless `--service-ports` or `-p` is passed to `run`. This differs from `docker compose up`.
- When using `network_mode: host` on supported platforms, bridge port publishing is inapplicable, and Compose may error if `ports` is combined with host network mode.
- With multiple replicas, binding a fixed host port per replica causes conflicts; use a proxy/ingress or dynamic host ports.
- Docker Desktop and rootless Docker forward ports differently from native Linux Engine hosts; always test from the **intended client location**.

## 4. `command` and `entrypoint`: what will the container execute?

A Docker image can define `ENTRYPOINT` and `CMD`. Compose lets you override them via `entrypoint` and `command` **per service** without modifying the built image.

### 4.1. Relationship between Dockerfile and Compose

Example Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py ./server.py
ENTRYPOINT ["python", "-u"]
CMD ["/app/server.py"]
```

Without Compose overrides, Docker combines these into `python -u /app/server.py`. When Compose specifies:

```yaml
services:
  app:
    image: example/my-api:1.0
    command: ["/app/other.py"]
```

`command` replaces `CMD` (default arguments) in the image, **not `ENTRYPOINT`**. Thus execution becomes `python -u /app/other.py` if the image entrypoint matches the example. `example/my-api:1.0` is still hypothetical; a real build/pulled image is required to run.

### 4.2. Exec/list syntax vs string syntax

Prefer list syntax for clarity:

```yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
```

String syntax is also accepted:

```yaml
command: python -u /app/server.py
```

**Important:** Never assume a string `command` in Compose is automatically executed inside `/bin/sh -c`. Per the Compose Specification, string commands do not implicitly run in a shell as learners sometimes assume from Dockerfile `CMD`. When you need shell features like `|`, `>`, `&&`, shell variables, or chained commands, invoke the shell **explicitly**:

```yaml
services:
  oneoff:
    image: alpine:3.21
    command:
      - /bin/sh
      - -c
      - 'echo "start"; sleep 3; echo "done"'
```

Do not hide long, untestable scripts inside inline shell commands. When an app already provides an explicit executable/entrypoint, list syntax makes signal handling and argument passing cleaner.

### 4.3. Meaning of null, empty string, and empty list

| Compose value | Typical applied behavior |
| --- | --- |
| Omit `command` or `command: null` | Uses the image's default `CMD` |
| `command: ["arg1", "arg2"]` | Overrides `CMD` with the specified list |
| `command: "..."` | Overrides command with the string value |
| `command: []` or `command: ""` | Overrides command to **empty**, not the same as default |

An image relying on `CMD` to launch its server may fail to behave as expected if configured with `command: []`. Never remove or empty `command` just "to tidy YAML" without checking the image's startup contract.

Similarly, `entrypoint: null` uses the image's entrypoint, whereas `entrypoint: []` or an empty string clears the default entrypoint. When setting a non-null `entrypoint`, Compose has semantics that reset the image's default `CMD`; inspect the final container with `docker inspect` when overriding both fields.

### 4.4. Only override `entrypoint` with a clear reason

```yaml
services:
  task:
    image: python:3.12-alpine
    entrypoint: ["python", "-u"]
    command: ["/app/task.py", "--once"]
```

This example expects `/app/task.py` inside the image/mount; otherwise it fails with file-not-found. Do not override `entrypoint` to bypass initialization or permission logic in third-party images without reading the image's contract: many official images use entrypoints to prepare environments, drop privileges, or render configs. Improperly overriding it can break the app even when `command` looks reasonable.

### 4.5. `command` does not modify the image or guarantee the process stays alive

Changing `command` only affects **containers created from that config**. It does not install missing executables, edit image filesystem contents, keep processes alive, or make app code read `ENV`.

If `command` is a short-lived job, the container **exits once the job finishes**, which is not necessarily an error. Long-running HTTP services require a foreground process listening and holding PID 1 open.

Observe via:

```bash
docker compose ps
docker compose logs --tail 100 app
docker compose exec app ps
```

`exec app ps` only succeeds if the image includes `ps` and the `app` container is running. Minimal images may lack `ps`; use logs, `docker inspect`, or other observability tools instead.

### 4.6. Signals, graceful shutdown, and `init`

Docker sends a signal to PID 1 on stop per runtime rules, escalating to SIGKILL if the process does not exit within the timeout. If `command` uses `sh -c "python ... & ..."` and the shell does not forward signals properly, the app may fail to shut down gracefully.

Prefer exec-form commands directly for the main service. Workloads spawning child processes may benefit from:

```yaml
services:
  app:
    image: python:3.12-alpine
    init: true
    command: ["python", "-u", "/app/server.py"]
    stop_grace_period: 15s
```

`init: true` instructs Compose to inject a lightweight init process to forward signals and reap child processes where supported. It **does not automatically solve every shutdown issue**; the application must still handle signals, drain connections, and flush data properly.

## 5. `environment`, `env_file`, and `.env`: three layers to separate

Docker supplies **environment variables** (`KEY=VALUE`) to processes inside containers. Compose supports multiple sources, but you must separate **Compose file interpolation** from **variables injected into containers**.

### 5.1. Declaring directly via `environment`

Mapping syntax:

```yaml
services:
  app:
    image: python:3.12-alpine
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "info"
      FEATURE_ENABLED: "false"
      REQUEST_TIMEOUT_SECONDS: "5"
```

Environment variables are **strings** to a process. Quote `"false"` or `"5"` so the YAML parser does not coerce them into booleans or numbers unexpectedly. Applications must parse strings into booleans or numbers themselves.

Equivalent list syntax:

```yaml
environment:
  - APP_MODE=development
  - LOG_LEVEL=info
```

Merely setting `APP_MODE` does not make Python, Nginx, or a JVM automatically change mode: **your program must read and act on the variable**.

### 5.2. `.env` for Compose YAML interpolation

Example `.env` in the project directory:

```dotenv
APP_PORT=18090
APP_MESSAGE="Hello from Compose"
```

Used inside `compose.yaml`:

```yaml
services:
  app:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:${APP_PORT:-18090}:8000"
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-Hello}"
```

`${APP_PORT:-18090}` interpolates the **host port**, whereas `${APP_MESSAGE:-Hello}` interpolates and assigns the process environment variable.

**Common mistake:** simply writing `APP_MESSAGE=...` in `.env` **does not pass** that variable into the container. It only appears if Compose YAML references it via `environment`, `env_file`, or an equivalent mechanism. Conversely, host shell environment variables can override `.env` during interpolation per Compose precedence; never treat `.env` as the sole source.

```bash
docker compose config
```

This verifies interpolation results, **but can print sensitive values** if passwords/tokens appear in Compose environment configs. Never post raw output into public tickets or logs.

### 5.3. Defaults, required variables, and escaping `$`

| Syntax | Effect during Compose interpolation |
| --- | --- |
| `${NAME}` | Substitutes `NAME`; if missing, may warn and evaluate empty |
| `${NAME:-fallback}` | Uses `fallback` if variable is unset **or empty** |
| `${NAME-fallback}` | Uses `fallback` only if variable is **unset** |
| `${NAME:?NAME required}` | Errors out if variable is unset or empty |
| `${NAME?NAME required}` | Errors out if variable is unset |
| `$$` | Preserves a literal `$` for later execution instead of immediate Compose interpolation |

If a shell **inside the container** needs to read a variable, invoke the shell explicitly and escape `$`:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      APP_MODE: "development"
    command: ["sh", "-c", "echo $$APP_MODE"]
```

Here Compose keeps `$` for the container shell. Mistakenly writing `$APP_MODE` in YAML causes Compose to interpolate from the client environment before the container even starts.

### 5.4. `env_file` to inject variables into the container environment

An `app.env` file containing:

```dotenv
APP_MODE=staging
LOG_LEVEL=debug
APP_MESSAGE="Message from env_file"
```

Compose:

```yaml
services:
  app:
    image: python:3.12-alpine
    env_file:
      - ./app.env
    environment:
      LOG_LEVEL: "warn"
```

`env_file` reads key/value pairs into the service's container environment. Here `LOG_LEVEL=warn` under `environment` **overrides** `LOG_LEVEL=debug` from `env_file`.

`.env` serves **Compose interpolation**, whereas `env_file` serves the **container environment**. Their roles remain distinct even when someone accidentally points both to the same file. Relative paths and advanced options like `required`/`format` depend on Compose version; verify with `docker compose version` and `config` when using newer features.

### 5.5. Environment precedence: verify the final value

Practical mental model:

| Source | Role |
| --- | --- |
| Dockerfile/image `ENV` | Image default values |
| Compose `env_file` | Typically overrides matching image variables |
| Compose `environment` | Typically overrides `env_file` |
| `docker compose run -e KEY=VALUE` | Overrides inside the **one-off container** spawned by `run` |
| Shell/`.env`/`--env-file` | Interpolation sources for Compose YAML; not automatically injected into containers |

This table is **simplified**: full precedence distinguishes literal vs interpolated values, unset vs empty, multiple env files, and multiple Compose files. Inspect resolved output with `docker compose config`, then verify a **non-sensitive** variable inside the container:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE"))'
```

Never dump the entire `env` when a container holds credentials. To enforce required variables:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: "${DB_HOST:?DB_HOST is required}"
```

The image is a placeholder; do not run verbatim. `:?` catches missing config before creating containers.

### 5.6. Never treat `environment` as a secret store

Environment variables can show up in `docker inspect`, logs, crash dumps, or debug tools. Never commit files containing passwords or API keys to Git; separate non-sensitive env configs from secrets, and use file/secret-store delivery mechanisms. Compose `secrets` is one option covered in the security section.

## 6. `volumes`: where does container data live?

A container's writable layer belongs to that **container instance**. When the container is removed and recreated, changes sitting solely in that writable layer are lost. Compose therefore uses `volumes` or external managed storage for persistent state.

### 6.1. Comparing bind mounts, named volumes, anonymous volumes, and tmpfs

| Mechanism | Example | Intent |
| --- | --- | --- |
| **Bind mount** | `"./config:/etc/app:ro"` | Uses a specific file/directory on the Docker host |
| **Named volume** | `"app-data:/data"` | Docker-managed named storage, normally surviving recreate |
| **Anonymous volume** | `"/data"` | Allocated volume lacking an easily inventoried logical name |
| **Tmpfs** | `tmpfs: ["/tmp"]` | Ephemeral storage; no persistence guarantee across container lifecycle |

### 6.2. Bind mounts: host-managed configs and static files

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

- `./site` is a path on the **Docker host** resolved per Compose path rules.
- `/usr/share/nginx/html` is the target **inside the container**.
- `:ro` allows reads while blocking writes **through the mount point**; it does not stop the host or another container from modifying the source.
- The mount obscures existing image contents at the target; Docker does not merge image files with host files.

For a single file:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - "./server.py:/server.py:ro"
    command: ["python", "-u", "/server.py"]
```

`./server.py` must exist on the Docker daemon host before running. Short syntax may create an empty **directory** for a missing bind source, causing a file-vs-directory type error. To catch typos early, use long syntax where supported by your Compose version:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false
```

When controlling a remote Docker Engine, the bind source resides on the **daemon host**, not your local laptop. Docker Desktop provides its own directory-sharing layer into its Linux VM.

### 6.3. Named volumes: persistent data across recreates

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - "app-data:/data"

volumes:
  app-data:
```

`app-data` under the service is a **logical name**, while the top-level declaration instructs Compose to create/manage the volume. The physical name normally carries a project prefix (e.g., `compose-training_app-data`), unless configured as external or given a custom `name:`.

Key facts to remember:

- `docker compose up` creates the volume and mounts it into the container.
- `docker compose up --force-recreate` replaces the container while **preserving the named volume**.
- Standard `docker compose down` removes project containers and networks while **preserving named volumes**.
- `docker compose down -v` can **delete named volumes** declared by the project and anonymous volumes attached to containers. Never run it on important data without approval and backups.
- Changing the project name or volume name causes Compose to attach a **new volume**, misleading operators into thinking data disappeared.
- External volumes managed outside Compose have their own lifecycle and normally **must already exist** prior to running Compose.

When mounting a **new empty named volume** over a container directory that already contains image files, Docker may **copy those initial files** from the image into the volume (volume copy-up). This differs from bind mounts, which obscure the target. Never rely on copy-up in place of database migrations or backup strategies.

### 6.4. Long syntax and write restrictions

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - type: volume
        source: app-data
        target: /data
        read_only: false
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
        bind:
          create_host_path: false

volumes:
  app-data:
```

Here `./config` must exist. `volumes[].read_only: true` applies only to that specific mount; it **differs** from `services.app.read_only: true`, which makes the container's root filesystem read-only. A container with a read-only rootfs can still write to a writable **volume** mount if filesystem permissions permit.

### 6.5. Tmpfs for disposable data

```yaml
services:
  app:
    image: alpine:3.21
    read_only: true
    tmpfs:
      - /tmp
    command: ["sh", "-c", "echo temporary > /tmp/value.txt; cat /tmp/value.txt"]
```

Tmpfs is suitable for temporary scratch files or regenerable caches, **never** for databases or recoverable uploads. Tmpfs consumes host RAM and may require size limits, mode, and ownership configuration. Exact properties depend on the host OS/runtime.

### 6.6. Write permissions and non-root users

Named volume ownership depends on the image/host and initialization behavior. If a service sets `user: "10001:10001"` yet `/data` is root-owned, the application may fail with `Permission denied`.

In production, prepare directory ownership/ACLs properly, use least-privilege UID/GIDs, and design volume initialization workflows. Never "fix" permissions with `chmod 777` or `--privileged`. A read-only bind mount does not stop host users from editing the source file; named volumes also need backups, retention policies, and controlled deletion procedures.

## 7. Integrated lab: ports + command + environment variables + storage

This lab uses a Python HTTP server **using only the standard library**, backed by a named volume storing an event log. You will observe how environment variables shape responses, how host ports route requests to the container, and how data survives container recreation.

**Prerequisites:** Docker Compose v2, authorized Docker Engine running Linux containers, `python:3.12-alpine` image, host port 18090 free. Never use production projects/volumes; the lab has no TLS/authentication and binds only to IPv4 host loopback.

### 7.1. Create directory layout

```text
compose-fields-lab/
├── compose.yaml
├── .env
└── server.py
```

In a POSIX shell, if the directory does not exist yet:

```bash
mkdir compose-fields-lab
cd compose-fields-lab
```

Run only inside a dedicated lab directory. If an existing directory shares that name and holds data, pick a different name to avoid overwriting files. The blocks below represent **file contents**, not already-executed commands.

### 7.2. File `server.py`: HTTP service reading environment and writing to volume

```python
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MESSAGE = os.environ.get("APP_MESSAGE", "Hello")
DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
EVENT_FILE = DATA_DIR / "events.log"
DATA_DIR.mkdir(parents=True, exist_ok=True)

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body):
        content = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, {"status": "ok"})
        elif self.path == "/":
            n = 0
            if EVENT_FILE.exists():
                n = len(EVENT_FILE.read_text(encoding="utf-8").splitlines())
            self.reply(200, {"message": MESSAGE, "events": n})
        else:
            self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/events":
            self.reply(404, {"error": "not found"})
            return
        with EVENT_FILE.open("a", encoding="utf-8") as file:
            file.write("event\n")
        self.reply(201, {"saved": True})

if __name__ == "__main__":
    print("Listening on 0.0.0.0:8000, data =", EVENT_FILE, flush=True)
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Three endpoints are exposed:

- `GET /health`: returns basic status for the healthcheck.
- `GET /`: returns JSON with `APP_MESSAGE` and saved event count.
- `POST /events`: appends an `event` line to `/data/events.log` and returns 201.

The script has no upload handling, arbitrary command execution, or writes to sensitive host paths. **Do not expose to the Internet or use in production:** the sample server lacks auth, TLS, rate limiting, and multi-worker write synchronization; run only in a local lab.

### 7.3. File `.env` for interpolating host port and message

```dotenv
APP_PORT=18090
APP_MESSAGE="Hello from Compose lab"
```

### 7.4. File `compose.yaml` combining all four field groups

```yaml
name: compose-fields-lab

services:
  app:
    image: python:3.12-alpine

    # 1. Host port -> container port.
    ports:
      - "127.0.0.1:${APP_PORT:-18090}:8000"

    # 2. Run Python with the mounted script.
    command: ["python", "-u", "/server.py"]
    init: true

    # 3. Pass variables into the container process.
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-Hello}"
      APP_DATA_DIR: "/data"

    # 4. Read-only script + persistent data volume.
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app-data
        target: /data

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

volumes:
  app-data:
```

Meaning of each field: `ports` binds host localhost only while the process still listens on `8000` inside the container; `command` overrides the default command with `python -u /server.py`; `environment` passes the message and data path to runtime; the bind mount supplies source code `ro`; the named volume persists events outside the container's writable layer. `healthcheck` calls the process **inside the container** on port 8000, not host port 18090.

**Permissions:** the lab container runs as the image's default user to avoid complicating named volume seeding/ownership steps. In production, build a dedicated non-root image, set proper ownership/ACLs on `/data`, and restrict privileges as needed. Do not treat the lab config as a production security template.

## 8. Running the lab and proving volume survival after recreate

### 8.1. Validate config before starting

From the directory containing the three files:

```bash
docker compose version
docker compose config
docker compose config -q
```

Verify host port 18090/TCP → container port 8000, `APP_MESSAGE` holds the value from `.env`, command targets `/server.py`, the file mount is `read_only`, and `app-data` is a named volume.

If `create_host_path` is rejected by an older Compose version, check feature support in your installed version; if the source is missing, create the **file** `server.py` rather than letting Compose create a mis-typed directory. If `config` prints sensitive data in another project, do not share the output.

### 8.2. Start the service and check port mapping

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 50 app
docker compose port app 8000
```

If host port 18090 is already used by another app, choose an unused lab port in `.env` and re-check `config`; never stop containers outside this lesson.

### 8.3. Call endpoints and verify environment

On the Docker host itself or a Desktop host with supported forwarding:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18090/

curl --fail --silent --show-error \
  http://127.0.0.1:18090/health
```

The first `GET /` on an empty volume typically returns:

```json
{"message": "Hello from Compose lab", "events": 0}
```

If the project previously ran and the volume already held data, `events` may be greater than 0. If the Docker daemon runs on a **remote server**, `127.0.0.1` on your laptop will not reach the remote loopback; test directly on that host or over an authorized tunnel rather than widening host bindings for convenience.

### 8.4. Intentionally write data

```bash
curl --fail --silent --show-error \
  -X POST http://127.0.0.1:18090/events

curl --fail --silent --show-error \
  -X POST http://127.0.0.1:18090/events

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

After two POST requests, `events` increases by 2. Inspect the actual file inside the volume:

```bash
docker compose exec app \
  python -c 'from pathlib import Path; print(Path("/data/events.log").read_text())'
```

`/data/events.log` resides inside the named volume rather than the container's writable layer. Never assume "data is saved on the host at `./data`" since the YAML does not bind-mount `./data`.

### 8.5. Cross-check ports, command, variables, and mounts with Docker inspect

```bash
docker compose ps -q app
```

Substitute the returned ID for `YOUR_CONTAINER_ID`:

```bash
docker inspect --format '{{json .Config.Cmd}}' YOUR_CONTAINER_ID
docker inspect --format '{{json .NetworkSettings.Ports}}' YOUR_CONTAINER_ID
docker inspect --format '{{json .Mounts}}' YOUR_CONTAINER_ID
```

In `.Mounts`, the `/server.py` bind mount shows `RW=false`, while the `/data` volume shows `RW=true`. You can inspect **non-sensitive** variables:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE")); print(os.environ.get("APP_DATA_DIR"))'
```

Never print all environment variables in production, as it can leak credentials.

### 8.6. Force recreation while keeping data

Run only in the lab project:

```bash
docker compose up -d --force-recreate
docker compose ps

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

The new container still mounts the same project `app-data` named volume; hence `events` **does not reset to 0** when data was already written. If expected values disappear, verify project name, volume name, mount target, and `APP_DATA_DIR` before creating or deleting volumes.

A deeper lifecycle check:

```bash
docker compose down
docker compose up -d

curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

Normal `down` preserves the named volume. **Do not add `-v`**: `docker compose down -v` can delete `app-data` and all event data.

### 8.7. Update `.env` and apply the new configuration

Edit `.env` to:

```dotenv
APP_PORT=18090
APP_MESSAGE="Hello after change"
```

Then:

```bash
docker compose config
docker compose up -d
curl --fail --silent --show-error \
  http://127.0.0.1:18090/
```

The returned message should change while `events` stays intact because the volume is preserved. If you only run `docker compose restart`, **do not expect** the old container to be recreated with updated environment variables. Likewise, changes to `ports` or `volumes` in YAML must be applied via an appropriate create/recreate workflow.

### 8.8. Clean up within lab scope

```bash
docker compose down
```

This stops and removes containers and networks for the **current project**, leaves learning files untouched, and normally preserves the named volume. Use `docker volume ls`/`docker volume inspect` to manage volumes later; deleting a volume requires a separate decision after confirming no needed data remains.

## 9. Understanding Compose lifecycle when modifying configurations

Writing valid YAML is only the first step. Docker Engine already holds **existing** containers, networks, and volumes; editing files on disk does not update runtime objects until you apply the new configuration.

### 9.1. Comparing lifecycle commands

| Command | Primary effect | Key points |
| --- | --- | --- |
| `docker compose config` | Parses, interpolates, normalizes config | May expose sensitive interpolated variables |
| `docker compose up -d` | Creates/starts/updates services per config | Recreates containers when config/image changes |
| `docker compose up -d --force-recreate` | Forces new container creation | Named volumes usually persist unless deleted |
| `docker compose restart app` | Restarts existing container | Do not expect new env/command/port/mount to apply |
| `docker compose stop` | Stops containers | Does not delete containers or volumes |
| `docker compose start` | Starts existing containers | Not equivalent to `up` after YAML changes |
| `docker compose exec app ...` | Runs command in a running service container | Does not create a new container or change startup command |
| `docker compose run --rm app ...` | One-off container with temporary command | Normally does not publish service `ports` unless requested |
| `docker compose logs --tail 100 app` | Reads service logs | Logs do not replace backups, health checks, or SLOs |
| `docker compose down` | Stops/removes project containers and networks | Named volumes normally preserved |
| `docker compose down -v` | Also deletes scoped named/anonymous volumes | **Risk of data loss**; requires review/approval first |

### 9.2. Project name and actual volume name

`app-data` in YAML is a **logical volume name**. Compose typically prefixes the project name to form the physical volume name. If you change `name:`, pass `docker compose -p other-name`, run from a different project directory, or specify a different file, Docker may attach a **different volume** even though YAML still says `app-data`.

```bash
docker compose ls
docker compose ps
docker volume ls
```

If an app appears to "lose data" after switching projects, do not immediately run `down -v` or write into the new volume. First check project identity, volume mount source/target, and `docker volume inspect`. External volumes require explicit ownership, policies, and prior creation through external governance.

### 9.3. Each modified field group must be applied appropriately

- **Ports:** Host port bindings are configured at **container creation**. Editing YAML and running `restart` does not apply new host bindings.
- **Command/entrypoint:** Startup process changes apply only when creating a new container, never altering an already-running process.
- **Environment:** Variables are a snapshot taken when the container/process is created; editing `.env` and running `restart` on an existing container does not update its snapshot.
- **Volumes:** Changing mount targets, sources, or read-only flags requires recreation to take effect; named volumes preserve data across recreates.
- **Bind-mounted file content:** Edits to a host file may become visible inside the container without recreating depending on filesystem mechanics; however, an app might read files only at startup or hold an old inode after an atomic rename.

Proper workflow: `docker compose config` → `docker compose up -d` per release procedure → `docker compose ps`, `logs`, `port`, or `inspect` → application smoke test. Never treat the Compose file as proof that containers were configured properly.

### 9.4. `docker compose run` is not `up`

Suppose service `app` sets `ports: ["127.0.0.1:18090:8000"]`. When running:

```bash
docker compose run --rm app \
  python -c 'print("one-off task")'
```

Compose spawns a **one-off** container to execute the command, normally skipping service port publishing by default to avoid colliding with the running `app` service. When mapping is genuinely required, `--service-ports` or `-p` exists on `run` depending on version.

One-off tasks still inherit the service's environment, mounts, and networks. Thus a migration command can **touch real named volumes or databases**. Never run `run` carelessly in production assuming it is "just a dry run that writes nothing."

## 10. Multi-service stacks: internal ports and avoiding unnecessary host publishing

In a three-tier application, a Compose project might consist of a reverse proxy, an API, and a database. The objective is establishing clean **access paths** and **state ownership**, rather than exposing host ports for every service.

```mermaid
flowchart LR
    Host["Docker host / browser"] -->|host port 18091| Web["web\nport 80"]
    Web -->|Docker DNS api:8080| API["api\nport 8080"]
    API -->|Docker DNS db:5432| DB["db\nport 5432"]
    DB --> PV["Named volume\npostgres-data"]
```

### 10.1. Example Compose topology with network segmentation

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - "./site:/usr/share/nginx/html:ro"
    networks:
      - frontend

  api:
    image: registry.example.com/team/api:1.0
    command: ["./app", "serve", "--port", "8080"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - "postgres-data:/var/lib/postgresql/data"
    networks:
      - backend

volumes:
  postgres-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt

networks:
  frontend: {}
  backend: {}
```

**This is an architectural template, not a directly runnable deployment stack.** `registry.example.com/team/api:1.0` is a placeholder; real images and executables are needed. `./site` and `./secrets/db_password.txt` must exist with proper permissions, and Nginx needs a reverse proxy configuration to actually forward HTTP requests to `api`—merely sharing a network does not make Nginx proxy automatically. The database also needs backup, migration, credential, volume permission, and healthcheck policies.

Key ideas:

1. **`web`** publishes a host port for access on the Docker host and bind-mounts static assets read-only.
2. **`api`** joins both `frontend` and `backend`; internal clients on shared networks call `api:8080`.
3. **`db`** joins only `backend` with no host `ports`; `api` calls `db:5432` without publishing PostgreSQL to the host.
4. Database state resides in named volume `postgres-data`, not in the container's writable layer.
5. Passwords are supplied via a secret file path; **do not put plaintext passwords in YAML `environment`**.
6. Services find each other via **service names on shared Docker networks**, though listeners, authentication, and real permissions are still required.

### 10.2. `depends_on` does not mean the dependency is ready

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: postgres:17-alpine
```

Short-form `depends_on` coordinates startup/shutdown order per Compose semantics; **it does not guarantee the database is accepting connections or finished initializing**. To wait for a healthy service condition, use `healthcheck` and `condition: service_healthy` on supported Compose versions, while keeping retry/backoff/timeouts inside the application.

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Both snippets only illustrate health-condition syntax; running real PostgreSQL still requires initialization variables, volumes, and secrets. `$$POSTGRES_USER` preserves `$` so the shell inside the container expands the variables instead of Compose interpolating them beforehand.

A basic `pg_isready` healthcheck signals the database can accept connections, **without proving** schemas are migrated, credentials work, or API queries succeed. If the DB becomes unavailable after startup, `depends_on` does not handle runtime retries.

### 10.3. Database initialization config and migrations

`command` only changes process argv; it does not create database schemas by itself. `environment` may be read by image startup scripts to initialize config **when initializing a fresh data directory**, yet not every restart re-runs initialization logic.

Specifically for database images:

- Do not edit `POSTGRES_USER`/`POSTGRES_DB` on an already-initialized volume expecting existing database accounts to update automatically.
- Never run `docker compose down -v` just "to reset so new initialization config takes effect" if the volume holds important data.
- Migrations must be versioned, executed once or idempotently, and backed by rollback/backup plans.
- Running migrations via `docker compose exec`/`run` must strictly control privileges and blast radius.

## 11. Configuration safety: secrets, least privilege, and traceability

### 11.1. Where should each piece of information live?

| Information | Appropriate channel | Warning |
| --- | --- | --- |
| Local dev host ports | `.env` + `ports` | Avoid ports already serving other processes |
| Startup command | `command`/`entrypoint` | Never pass untrusted user input directly into shells |
| Non-sensitive log levels / feature flags | `environment` or `env_file` | App must explicitly read the variables |
| API tokens / DB passwords | `secrets` or an approved secret manager | Never commit plaintext in images/YAML/`.env` |
| Static configs / templates | `:ro` bind mounts or Compose configs | Do not mount entire home directories when one file suffices |
| Databases / uploads | Named volumes, external storage | Require backups, ownership, retention, and migrations |
| Disposable scratch / caches | Tmpfs or bounded temp directories | Do not mistake for persistent storage |

### 11.2. What are Compose secrets and their limitations?

In a Compose service:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token
    environment:
      APP_TOKEN_FILE: "/run/secrets/app_token"

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

The contents of `./secrets/app_token.txt` must be provisioned through secret governance, never committed as real passwords in Git. Compose normally provides the secret inside the container as `/run/secrets/app_token`. **The application must support reading from that file** (e.g., via an app-supported `APP_TOKEN_FILE` variable); setting `APP_TOKEN_FILE` does not teach arbitrary images to read tokens from files.

On standalone Docker Compose, file-based secrets may rely on bind mounts/runtime files and **do not automatically offer the encryption or management features of Swarm secrets or cloud secret stores**. Protect source files, read permissions, rotation lifecycles, logs, and backups per policy.

### 11.3. Least privilege for ports, commands, and volumes

- **Ports:** Publish only services needed by clients outside the Docker network; prefer `127.0.0.1` bindings for local dev labs and never expose DBs/caches onto a LAN needlessly.
- **Command:** Avoid `sh -c` with untrusted inputs concatenated into strings containing shell metacharacters. Use list syntax and explicit executables/args.
- **Environment:** Keep secrets out of public variables, Compose files, and logs; never let apps dump their entire environment on startup.
- **Volumes:** Bind-mount only needed files/directories; use `read_only` for code/configs; never mount the Docker socket or host root just "to make debugging easier."
- **Named volumes:** Set proper ownership, filesystem quotas, backups, and retention. Guard `down -v` carefully since it destroys persistent data.
- **Process identity:** In production, run non-root with `read_only` rootfs where suitable, minimal capabilities, health/readiness probes, and graceful shutdown.
- **Supply chain:** Pin image versions/digests per release, scan images, and verify provenance; `image:latest` does not guarantee reproducibility.

### 11.4. Verifying without leaking sensitive data

`docker compose config`, `docker inspect`, and logs can all expose runtime details. When debugging, inspect only non-secret keys, redact outputs, or restrict access by group. Never paste full interpolated YAML into public tickets.

Do not run `docker compose exec app env` to dump every variable if credentials exist; read only an illustrative non-secret key:

```bash
docker compose exec app \
  python -c 'import os; print(os.environ.get("APP_MESSAGE"))'
```

In production, maintain audit trails of config changes, image digests, and sanitized test outputs rather than relying on operator memory.

## 12. Troubleshooting by configuration group

When `docker compose up` succeeds yet the app misbehaves, do not blindly tweak ports or restart endlessly. First check **what the container was actually created with**, then trace layer by layer: Compose interpolation → Engine config → process runtime → network/storage → business output.

### 12.1. Symptom and investigation table

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `port is already allocated` / `address already in use` | Host IP/port/protocol occupied by another service | `docker compose ps`, `docker ps`; pick free host port or address owner |
| Compose sets `ports` yet browser cannot connect | App not listening, binds container loopback, wrong port/host IP, remote daemon | `docker compose port`, logs, app listener, Docker context |
| Internal container uses `localhost:18090` to reach `app` | `localhost` is the client container itself | Use `app:8000` on shared Docker network |
| `expose: ["8000"]` set yet host cannot reach it | `expose` creates no host binding | Use `ports` if host access is genuinely required |
| Port changed in Compose yet old port remains active | Container not recreated, only `restart` run | `docker compose config`, `up -d`, `port`/`inspect` |
| `exec: "python": executable file not found` | Command binary missing from image or `PATH` | Inspect image, `command`/`entrypoint`, build/pull right image |
| App starts and exits immediately | One-off command or process crashed | `docker compose ps -a` (if supported), `logs`, exit code |
| Command with `&&`/`|` ignores shell operators | Compose command does not auto-run in a shell | Use `["sh", "-c", "..."]` when shell features are genuinely needed |
| Dockerfile `ENTRYPOINT` bypassed unexpectedly | Compose `entrypoint` altered startup contract | Inspect `docker inspect .Config.Entrypoint`/`Cmd` |
| App misses values from `.env` | `.env` only interpolates YAML; missing `environment`/`env_file` | `docker compose config`, check non-sensitive key inside container |
| `LOG_LEVEL` differs from expectation | `environment` overrides `env_file`, or shell env overrides `.env` | Trace final value and source precedence |
| YAML variable `$VAR` disappeared | Compose interpolated it on client before runtime | Use `$$` to pass literal `$` into container shell/process |
| `variable is required` during `config` | `${VAR:?message}` caught missing/empty value | Supply variable from right source and verify `config` |
| Bind-mounted source file turned into a directory | Path typo with short syntax where source didn't exist | Check file on daemon host; use long syntax `create_host_path: false` |
| `not a directory` during mount | File vs directory mismatch between source and target | Verify source and target types |
| `Permission denied` when app writes `/data` | Named volume/bind source root-owned while app runs non-root | Check UID/GID/ACL/SELinux; grant least privilege |
| App misses default files baked into image | Bind mount or volume obscured target | Inspect mount target, image contents, and copy-up behavior |
| Data disappears after container recreate | Data written only to writable layer, or wrong volume target | `docker inspect .Mounts`, mount named volume at actual write path |
| Data "vanishes" after moving Compose directory | Project name changed, changing physical volume name | `docker compose ls`, `docker volume ls`, locate old volume |
| Data wiped after cleanup | Likely ran `down -v` or deleted named volume | Check logs/audit/backups; stop writing to suspect storage |
| DB ignores updated user/password in `.env` | Init variables typically apply only to fresh data directories | Consult image docs, migrate/rotate credentials properly without resetting volume |
| `docker compose run app` lacks host port binding | One-off `run` skips service port publishing by default | Use `up` or `run --service-ports` intentionally |
| `depends_on` set yet API fails connecting to DB | Startup order ≠ readiness | Healthcheck condition (if supported) + app retries |
| `docker compose config` passes yet container errors | Valid YAML with broken app/port/file/permissions | Check logs, actual `inspect`, and smoke tests; config validation is not runtime QA |

Never assume one symptom has only one cause. `connection refused`, for instance, can happen because an app is not ready yet, the wrong container port was used, or the listener bound only `127.0.0.1` inside the container.

### 12.2. Verification steps before making fixes

**Step 1 — Confirm Docker context and project.**

```bash
docker context ls
docker compose ls
docker compose version
docker compose config
docker compose ps
```

If `config` fails, fix YAML/interpolation first rather than retrying repeatedly until containers happen to start.

**Step 2 — Check logs and container status.**

```bash
docker compose logs --tail 100 app
docker compose ps
```

If a service hasn't stayed running, `docker compose exec` will not work. Read startup errors in `logs`/`ps` before altering mounts or commands.

**Step 3 — Inspect process config, ports, and mounts.**

```bash
docker compose ps -q app
```

Substitute the returned ID for `YOUR_CONTAINER_ID`:

```bash
docker inspect --format \
  'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}' \
  YOUR_CONTAINER_ID

docker inspect --format \
  'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}' \
  YOUR_CONTAINER_ID

docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}}' \
  YOUR_CONTAINER_ID
```

Verify command/entrypoint executables, port bindings, and mount source/target/types. Never dump full `.Config.Env` on services holding credentials.

**Step 4 — Test from the exact client side.**

```bash
# On the Docker host with the matching lab host binding:
curl --fail --silent --show-error http://127.0.0.1:18090/health
```

If the client is a container on the **same Docker network**, use service name and container port, e.g., `http://app:8000/health`. If using a remote Docker daemon, `localhost` on your laptop is not the remote server's loopback. Never open host bindings to all interfaces just to compensate for testing from the wrong location.

**Step 5 — Verify where the application actually writes.** If data should be at `/data/events.log`, verify `Destination=/data`, `RW=true`, UID/GID, and volume name. If data is missing, do not delete volumes or overwrite state before investigating.

**Step 6 — Change one config group at a time and re-test.** Changing `command`, `environment`, `ports`, or `volumes` may require recreation; once applied, re-verify all four groups and run a smoke test.

### 12.3. Avoid "workarounds" that mask root causes

- Never add `privileged: true` or run as root merely to bypass volume permission errors.
- Never bind `0.0.0.0` on the host when local dev access is all you need.
- Never put real passwords into `compose.yaml` and commit them to Git.
- Never run `docker compose down -v` for a "quick reset" without knowing what the volumes contain.
- Never put fixed `container_name` on every service just for short commands; Compose service DNS usually suffices and `container_name` blocks scaling.
- Never interpolate untrusted user input into shell command strings without sanitization.
- Never override a third-party image's `ENTRYPOINT` without understanding what initialization it performs.
- Never treat a `healthy` container as proof the app meets latency or error SLOs under real load.

## 13. Real-world scenarios to apply

### 13.1. Scenario A — Web runs but is unreachable from the developer's machine

Compose:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

The learner opens `http://127.0.0.1:18080` on a laptop, yet the active Docker context points to a remote Linux server.

**Analysis:** `127.0.0.1` is loopback on the **Docker host configured in the binding**, not mapped automatically to the laptop's localhost. Test directly on the server host, use authorized SSH port forwarding, or route through a managed proxy/firewall. Never drop the host IP blindly, as that may publish the service onto the LAN.

### 13.2. Scenario B — `.env` changed, yet the app uses the old value

`.env` sets `APP_MODE=production`, yet YAML declares neither `environment.APP_MODE` nor `env_file`. An operator runs `docker compose restart app` expecting the app to pick up the new `APP_MODE`.

**Analysis:** `.env` performs **Compose interpolation**; if YAML does not pass the variable, the container never receives it. Even once YAML is updated to pass the variable, running `restart` on the old container leaves its environment snapshot unchanged. Run `docker compose config`, apply with `up`/recreate, then verify the **non-sensitive** variable inside the process.

### 13.3. Scenario C — App needs a shell pipeline yet `command` fails to run as expected

Compose:

```yaml
services:
  job:
    image: alpine:3.21
    command: "echo hello && echo world"
```

**Analysis:** A string `command` in Compose **is not guaranteed to run inside a default shell**. When operators like `&&` are required, specify the shell explicitly:

```yaml
command: ["/bin/sh", "-c", "echo hello && echo world"]
```

In production, prefer direct executables/list args and tested scripts; never build shell strings from untrusted user input.

### 13.4. Scenario D — Database "loses data" after renaming the project

Project `inventory-dev` uses logical volume `db-data`; a learner copies `compose.yaml` to another folder, changes the project to `inventory-test`, and the database initializes an empty schema.

**Analysis:** Compose likely created a **new project-prefixed volume**. Do not assume the old volume was deleted. Check `docker volume ls`/`inspect`, old container mappings, and project identity. Use an explicit data migration/copy workflow if transferring state between projects—never carelessly point two database writers at one volume concurrently.

### 13.5. Scenario E — Bind-mounted config file turned into a directory

Compose uses short syntax `"./config.yml:/etc/myapp/config.yml:ro"`, yet `config.yml` did not exist on the host yet.

**Analysis:** On some Compose/Engine paths, short syntax auto-creates a **directory** named `config.yml`; the file mount then fails with a type mismatch. Mount only existing source files, prefer long syntax `type: bind`/`create_host_path: false`, and verify target files before deploying.

### 13.6. Scenario F — Postgres started, yet API times out

API and DB share a Compose project with `depends_on` set, yet the API connects while the DB is still initializing its data directory.

**Analysis:** Startup order does not guarantee DB readiness. Add a healthcheck and `condition: service_healthy` on compatible versions, alongside app-level retry/backoff, and verify migrations/credentials. Internal DBs do not need `ports: ["5432:5432"]` just for the API to reach `db:5432`.

### 13.7. Scenario G — Volume holds data yet non-root process cannot write

An image is hardened with `user: "10001:10001"`. A named volume at `/data` remains root-owned, and the app throws `Permission denied`.

**Analysis:** A mount being writable does not grant filesystem permissions to arbitrary UIDs. Establish least-privilege ownership/ACL preparation, verify rootless/user-namespace mappings and policies, and never work around it with `chmod 777` or `privileged: true`.

### 13.8. Scenario H — How to confirm configurations actually took effect

A developer edits `ports`, `command`, `APP_MESSAGE`, and `volumes`, sees `docker compose config` succeed, and declares the release complete.

**Analysis:** `config` only proves Compose can parse and interpolate YAML; you must recreate containers as needed, inspect `.NetworkSettings.Ports`/`.Config.Cmd`/`.Mounts`, read a non-sensitive variable inside the process, call endpoints, and verify persistence across restart/recreate. A successful deployment requires a **chain of evidence**, not just valid YAML syntax.

## 14. Reinforcement exercises and self-check questions

### 14.1. Exercise 1 — Trace request paths

Given service `app`:

```yaml
services:
  app:
    image: example/app:1.0
    ports:
      - "127.0.0.1:18090:8000"
```

Explain these three access paths:

1. A browser **on the Docker host** calling `127.0.0.1:18090`.
2. A `worker` service **on the same Compose network** calling `app:8000`.
3. A `worker` service calling `localhost:18090` **from inside the `worker` container**.

Which paths work under normal setups, which fail, and why? `example/app:1.0` is a placeholder image; success also assumes the real app listens on `0.0.0.0:8000`.

### 14.2. Exercise 2 — Explain command overrides

An image defines:

```dockerfile
ENTRYPOINT ["python", "-u"]
CMD ["/app/main.py"]
```

Compose declares:

```yaml
services:
  worker:
    image: example/worker:1.0
    command: ["/app/worker.py", "--once"]
```

Determine the resulting execution command given that `ENTRYPOINT`/`CMD` relationship. If you add `entrypoint: ["sh", "-c"]` without checking `command`, what might happen? Why doesn't `command: []` mean "use default `CMD`"?

### 14.3. Exercise 3 — Distinguish `.env` and `env_file`

Given `.env`:

```dotenv
HOST_HTTP_PORT=18090
LOG_LEVEL=debug
```

And service:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-18090}:8000"
    environment:
      LOG_LEVEL: "warn"
```

Answer: Which host port is selected without shell overrides? What `LOG_LEVEL` does the container process receive? If `environment.LOG_LEVEL` is removed from YAML, will the process automatically receive `debug` simply because `.env` exists? What must you declare to pass variables from a file into the container?

### 14.4. Exercise 4 — Verify persistence

Using the lab from Sections 7–8, send three `POST /events` requests and note the `events` count. Then:

1. `docker compose up -d --force-recreate`.
2. Check `GET /` again.
3. Run `docker compose down` followed by `up -d`.
4. Check the event count, physical volume name, and mount target again.

Explain why data survives when using a named volume. **Do not run `down -v`** to demonstrate data loss unless in an isolated test environment where deleting the lab volume is explicitly intended.

### 14.5. Exercise 5 — Harden an unsafe dev configuration

A dev Compose file contains:

```yaml
services:
  db:
    image: postgres:17-alpine
    ports:
      - "5432:5432"
    environment:
      POSTGRES_PASSWORD: "plaintext-password-in-repo"
    volumes:
      - "./db-data:/var/lib/postgresql/data"
```

Identify the risks: wide host port exposure, plaintext password in repo, unclear host directory ownership/backups, and unpinned image tag. Propose moving the DB to an internal `backend` network, using a secret file/store, managed volume/storage, and lifecycle/migration policies. This is an **unsafe configuration example**; never deploy it verbatim.

### 14.6. Review questions

1. What responsibilities do a Dockerfile and Compose each describe?
2. How does `services.web.ports` differ from `services.web.expose` regarding host publishing?
3. In `"127.0.0.1:18090:8000"`, which parts represent host IP, host port, and container port?
4. From a container on the same Compose network, do you call the service name with the **container port** or host-published port?
5. Why might an app listening only on `127.0.0.1` inside a container fail to receive traffic forwarded through a Docker port binding?
6. When should you specify `protocol: udp` in Compose long syntax?
7. Does `command` override an image's default `CMD` or `ENTRYPOINT`?
8. Why shouldn't a string `command` be assumed to run as a shell script?
9. When is `["sh", "-c", "..."]` required, and what injection risk must be avoided?
10. How does `command: null` differ from `command: []`?
11. What problem does `init: true` solve, and what does it not solve?
12. Is `.env` for YAML interpolation or for passing every variable into container processes?
13. How do `env_file` and `environment` differ? Which normally takes precedence on duplicate keys?
14. How does `${NAME:-fallback}` differ from `${NAME-fallback}` when the variable is set to an empty string?
15. When is `$$` needed in Compose?
16. Why should secrets be kept out of YAML `environment` and `docker compose config` output?
17. How do bind mounts differ from named volumes in storage location and reproducibility?
18. Does `:ro` prevent the host from modifying the source file?
19. Why is the container's writable layer unreliable for data that must survive recreation?
20. How do `docker compose down` and `docker compose down -v` differ regarding volumes?
21. How does changing the project name affect the physical volume name?
22. How does `services.app.read_only` differ in scope from `volumes[].read_only`?
23. When should you use `tmpfs` instead of a named volume?
24. Why might a non-root container fail to write to a named volume?
25. Does `docker compose restart` pick up updated ports, env vars, or commands?
26. Does `docker compose run` publish service ports by default?
27. Why can't `depends_on` replace application retry/readiness logic?
28. Does `docker compose config` passing prove the application is healthy?
29. Which `docker inspect` fields verify command, ports, and mounts?
30. When should you check service-name DNS and network attachments instead of adding host ports?

## 15. Complete pre-deployment Compose checklist

### 15.1. Configuration correctness checks

- [ ] Correct Compose project, working directory, `-f` files, and Docker context.
- [ ] Approved image/build sources with managed versions/digests.
- [ ] `docker compose config` parses/interpolates cleanly without missing required variables.
- [ ] `ports` accurately specifies host IP, host port, container port, and protocol.
- [ ] Only services needing external network access publish host ports; internal services use service DNS names.
- [ ] `command`, `entrypoint`, and `working_dir` match the image's executables and startup contract.
- [ ] Shell operators run through an explicit shell only when genuinely needed; no shell strings built from untrusted input.
- [ ] `environment` and `env_file` have clear sources with no unintended stale/empty values.
- [ ] Interpolation `.env` files are not confused with secret stores or auto-injected container env vars.
- [ ] Bind sources actually exist on the Docker daemon host with matching file/directory type and permissions.
- [ ] Named volumes have clear names, mount targets, and owners; business files write to persistent paths.
- [ ] Config/code files mount `read_only` when writes aren't needed; rootfs/tmpfs designed per requirements.
- [ ] Healthcheck/readiness signal and app-appropriate retry/timeout policies configured.

### 15.2. Post-startup verification

- [ ] `docker compose ps` shows expected container counts and start/health states.
- [ ] `docker compose logs` shows no command, permission, missing config, or dependency connection errors.
- [ ] `docker compose port` or `docker inspect .NetworkSettings.Ports` confirms host bindings.
- [ ] `docker inspect .Config.Cmd`/`.Config.Entrypoint` matches the expected process.
- [ ] Non-sensitive variables verified in-process without dumping credentials.
- [ ] `docker inspect .Mounts` confirms source/target/RW for bind mounts and named volumes.
- [ ] HTTP/client smoke test executed from the **right location**: host or same-network container.
- [ ] Config updates applied via appropriate create/recreate workflow, not `restart` alone.
- [ ] Critical data survives recreate/`down` per policy, and backup restores have been tested.
- [ ] Docker host ports, secret permissions, filesystem ownership, and network exposure reviewed.
- [ ] Logging, monitoring, resource limits, rollback, and image update plans established.

### 15.3. Final four self-review questions

| Group | Decisive question |
| --- | --- |
| **Ports** | Which clients need to connect? Host IP/port or service name/container port? |
| **Command** | What exact argv does the container run, who is PID 1, and does it shut down cleanly? |
| **Environment** | Which values come from Compose interpolation, `env_file`, `environment`, and image `ENV`? Does the app read them? |
| **Storage** | Do files reside on a bind mount, named volume, tmpfs, or writable container layer? Will they survive recreate/`down`? |

**Remember:** In Docker Compose, `ports` defines **access paths**, `command`/`entrypoint` defines the **runtime process**, `environment`/`env_file` defines **configuration passed to the process**, and `volumes`/`tmpfs` defines **data and storage lifecycle**. These four groups act independently yet together determine whether an application runs correctly. Validate declarations with `docker compose config`, apply with `docker compose up -d`, and verify with `ps`, `logs`, `port`, `inspect`, and application checks. **Never run `docker compose down -v` unless you deliberately accept deleting volume data.**
