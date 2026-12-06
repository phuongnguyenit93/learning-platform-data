# Running your first multi-service configuration and inspecting its state

## 1. From multiple `docker run` commands to a Docker Compose project

When first learning Docker, we typically launch containers one at a time with `docker run`. That works for a quick command, yet real applications consist of multiple components: web frontend, backend API, database, cache, or worker. Each component needs its own image, command, environment, network, mounts, and startup policy.

Suppose a web service needs to call an internal API. Managing it manually means remembering to create a network, start the API, start the web service, configure DNS/port mappings, and tear everything down in the right order. **Docker Compose** lets you describe related services in a single YAML file and use `docker compose` to create, run, observe, and clean up the resources of one **project**.

```mermaid
flowchart LR
    F["compose.yaml"] --> C["Docker Compose CLI"]
    C --> N["Project network"]
    C --> A["Service api<br/>Container API:9000"]
    C --> W["Service web<br/>Container web:8080"]
    W -->|"http://api:9000"| A
    H["Host browser/curl"] -->|"127.0.0.1:8088"| W
    N -.-> A
    N -.-> W
```

Crucially, Compose **is not a second container runtime**: it relies on Docker Engine and existing mechanisms such as images, containers, networks, volumes, port publishing, and healthchecks. Compose primarily declares and coordinates the **application's group of resources**.

**Lesson goal:** build your first Compose setup with two services that genuinely communicate, start it with `up`, inspect it with `ps`/`logs`/`exec`/`inspect`, understand health status and dependencies, distinguish updates/`restart`/`down`, and clean up the lab safely.

## 2. Preparation and minimum concepts

Before starting, you need:

1. A running Docker Engine reachable by the Docker CLI.
2. The modern Docker Compose plugin, invoked as **`docker compose`** (with a space).
3. Permission to pull `python:3.13-alpine` if not cached locally.
4. A fresh practice directory containing no production files/data and not colliding with any active project.
5. Host port `8088` free and unused by other apps.

Basic verification commands:

```bash
docker version
docker compose version
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

`docker compose` is the modern Compose plugin interface. The hyphenated `docker-compose` command is the older tool name; do not assume both share identical versions or features. If `docker compose version` fails, install/configure the plugin before doing the lab.

**Distinguishing key terms:**

| Term | Meaning in Compose | Lab example |
|---|---|---|
| **Project** | Group of resources managed by Compose under a project name | `first-compose-lab` |
| **Service** | Configuration declaration for one type of process/container | `api`, `web` |
| **Container** | Concrete instance running from a service config | Container created by Compose for `web` |
| **Image** | Packaged filesystem and metadata used to create containers | `python:3.13-alpine` |
| **Network** | Network enabling containers to communicate and resolve service names | Project default network |
| **Port mapping** | Path exposing a host port to a container port | `127.0.0.1:8088:8080` |
| **Healthcheck** | Periodic command checking container health | Probing `/health` or `/ready` |

A service can have multiple containers when scaled if configured suitably. However, service name `web` is not a "hardcoded name" for one permanent container; Compose manages container names and lifecycles itself.

## 3. What does a Compose file declare?

A file is normally named `compose.yaml` and contains a `services` key:

```yaml
services:
  service_name:
    image: example/image:tag
    command: ["example-command", "argument"]
    environment:
      CONFIG_KEY: "value"
```

This is purely a **structural example**, not an immediately runnable image. Depending on the app, a service can also declare:

- `build`: instructions to build an image from a Dockerfile instead of using only an existing image.
- `ports`: maps container ports to host ports.
- `volumes`: attaches volumes or bind mounts into the container.
- `networks`: specifies network membership.
- `depends_on`: describes dependencies and startup conditions.
- `healthcheck`: declares status-probing commands.
- `restart`: container lifecycle restart policy.
- `environment`: environment variables for the runtime process.

Modern Compose syntax **does not require** top-level `version: "3"`. Use keys from the Compose Specification and validate with `docker compose config`. Do not infer from a `.yaml`/`.yml` extension alone whether an app includes a Dockerfile or has been built.

### 3.1. `image` vs `build`

```yaml
services:
  from_registry:
    image: python:3.13-alpine

  from_source:
    build:
      context: .
      dockerfile: Dockerfile
    image: example/my-app:local
```

`image` selects an image reference; if missing locally, Docker pulls per policy and local store state. `build` specifies how to build an image from source. For services with `build`, `docker compose up --build` builds before creating/starting per Compose workflow.

**In the main hands-on lab**, both services use the official Python image and bind-mount two sample scripts so **no Dockerfile is needed**. This keeps the focus on Compose rather than BuildKit; a later section notes how to transition to packaged images for real deployments.

## 4. Self-contained lab: `web` calls `api` over the Compose network

We will create a three-file project:

```text
first-compose-lab/
├── compose.yaml
├── api.py
└── web.py
```

The application consists of:

- **`api`:** Python HTTP server listening on `0.0.0.0:9000`, returning `api-ready` and exposing `/health`.
- **`web`:** Python HTTP server listening on `0.0.0.0:8080`, accepting host requests, calling `http://api:9000/` via Docker DNS, and forwarding the response. Exposes `/health` and `/ready`.
- **Project default network:** created automatically by Compose so both services find each other by name.
- **Host port mapping on `web` only:** `127.0.0.1:8088:8080`, keeping `api` unpublished.

```mermaid
sequenceDiagram
    participant U as Host curl/browser
    participant W as Container web
    participant D as Compose DNS
    participant A as Container api
    U->>W: GET 127.0.0.1:8088/
    W->>D: Resolve api
    D-->>W: IP of container api
    W->>A: GET http://api:9000/
    A-->>W: 200 api-ready
    W-->>U: 200 web -> api-ready
```

### 4.1. Create `api.py`

Create `api.py` in the lab directory:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "healthy\n")
        elif self.path == "/":
            self.respond(200, "api-ready\n")
        else:
            self.respond(404, "not found\n")


print("API listening on 0.0.0.0:9000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
```

The app binds `0.0.0.0` **inside the container** to accept connections on the Docker network interface, rather than binding only container loopback `127.0.0.1`. This is normally required for another container on the same bridge to reach `api`.

### 4.2. Create `web.py`

Create `web.py` next to `api.py`:

```python
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

api_url = os.environ.get("API_URL", "http://api:9000").rstrip("/")


def read_api():
    with urllib.request.urlopen(api_url + "/", timeout=2) as response:
        return response.read(256).decode("utf-8").strip()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "alive\n")
            return

        if self.path not in ("/", "/ready"):
            self.respond(404, "not found\n")
            return

        try:
            result = read_api()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"API unavailable: {type(exc).__name__}", flush=True)
            status = 503 if self.path == "/ready" else 502
            self.respond(status, "api unavailable\n")
            return

        if self.path == "/ready":
            self.respond(200, "ready\n")
        else:
            self.respond(200, f"web -> {result}\n")


print(f"Web listening on 0.0.0.0:8080; API_URL={api_url}", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Meaning of the three endpoints:

| URL in `web` service | What it checks | Behavior |
|---|---|---|
| `/health` | Whether `web` process handles local requests | Typically returns 200 even if `api` is down |
| `/ready` | Whether `web` can reach `api` | Returns 200 when `api` responds, 503 when unreachable |
| `/` | Sample business request routed through `web` to `api` | Returns `web -> api-ready` or HTTP 502 if `api` fails |

The example uses a 2-second timeout and basic error handling. It is an **illustrative app**, not a full reverse proxy: it lacks authentication, controlled retries, TLS, tracing, graceful shutdown, and overload protection.

### 4.3. Create `compose.yaml`

```yaml
name: first-compose-lab

services:
  api:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "api.py"]
    volumes:
      - "./api.py:/app/api.py:ro"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  web:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "web.py"]
    environment:
      API_URL: "http://api:9000"
    volumes:
      - "./web.py:/app/web.py:ro"
    ports:
      - "127.0.0.1:8088:8080"
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

Reading the config:

1. `name: first-compose-lab` sets the project name so Compose groups resources; avoid colliding with any active project.
2. Each block under `services` is a **service**: `api` and `web`.
3. Both services share `python:3.13-alpine` yet **run different scripts**.
4. `volumes: "./api.py:/app/api.py:ro"` is a **bind mount of a host script file**, not a named volume. `:ro` enforces read-only.
5. `API_URL` is injected into the **`web` container**; `api` is the internal hostname resolved by Compose/Docker DNS.
6. `ports` appears only on `web`, so only `web` requests a host port mapping.
7. `depends_on: condition: service_healthy` tells Compose to wait for `api`'s healthcheck to report `healthy` before starting `web`.
8. `healthcheck` executes **inside each container** against its respective endpoint. `web`'s healthcheck probes `/ready`, reflecting when `api` is unreachable.
9. `networks` is omitted because Compose automatically creates a **default network** for the project.

**Important:** create `api.py` and `web.py` in the exact same directory as `compose.yaml` before running. Relative bind-mount paths resolve per Compose file/project location rules; wrong paths cause mount errors or auto-created directories. On Docker Desktop, ensure proper file-sharing permissions. With a remote Docker Engine, bind mounts resolve on the **Docker daemon host's filesystem**, not automatically transferring files from your laptop.

### 4.4. Why don't two services sharing an image share a container?

An image is a template; each service spawns its own container with distinct processes, network namespaces, environments, and bind mounts. Sharing a base image does not make processes share `localhost` or a writable filesystem.

`web` reaches `api` over the network via DNS; if `web.py` used `http://localhost:9000`, `web` would look for port 9000 inside the **`web` container itself** and fail. Compose service names are far more reliable than container IPs.

## 5. Validate configuration before running

Change terminal directory to `first-compose-lab` containing all three files. These commands target the modern Docker Compose plugin:

```bash
docker compose version
docker compose config
docker compose config --services
docker compose config --quiet
```

`docker compose config` parses, normalizes, and prints the processed Compose config—very useful before creating resources. `--services` lists the expected service names `api` and `web`. `--quiet` (or `-q`) validates quietly, printing nothing when valid.

**Safety note:** `docker compose config` can display interpolated environment values, including sensitive info if secrets are placed into Compose. Never share raw output publicly when configs hold passwords or tokens; this lab uses only a non-sensitive internal URL.

If you get a YAML error, check **space** indentation, nesting under `services`, `:` colons after keys, quotes, and list formatting. Syntactically valid YAML can still fail at runtime if images are missing, bind sources don't exist, or host ports are occupied.

### 5.1. Verify the active Docker context

```bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

All containers, networks, and port mappings are created on the **currently connected Docker Engine**. With a remote context, port `8088` is published on the remote daemon host; `curl 127.0.0.1:8088` on your laptop will not automatically connect to the remote host.

## 6. Start both services with `docker compose up`

Inside the lab directory:

```bash
docker compose up -d
```

`up` creates or updates the resources needed to run the project: containers, default network, and other configured objects. `-d` (*detached*) returns the terminal while services continue running.

In this lab:

- Compose pulls the Python image if absent locally.
- Compose creates the project network, typically named `first-compose-lab_default`.
- The `api` container runs `api.py` and gets healthchecked.
- Compose waits for `api` to become `healthy` before starting `web`, per `web`'s `depends_on`.
- `web` listens on container port 8080 and publishes to `127.0.0.1:8088` on the Docker host.
- `web`'s healthcheck transitions to `healthy` once `api` responds.

Do not expect everything to become `healthy` instantaneously: probe intervals, image pulls, or Docker Desktop startup can vary timing.

**Running in foreground to observe:**

```bash
docker compose up
```

Without `-d`, logs stream directly to the terminal attached to the `up` session. Interrupting the foreground command (Ctrl+C) can stop containers depending on mode; to detach from logs while keeping containers running, use `up -d` followed by `docker compose logs --follow`.

### 6.1. `up` vs `run`

| Command | Primary behavior | When to use |
|---|---|---|
| `docker compose up -d` | Creates/runs project services in background | Starting a multi-service application |
| `docker compose up -d api` | Starts specified service plus required dependencies per Compose rules | Focusing on a subset |
| `docker compose run --rm web ...` | Creates a **one-off** container to run a command using service config; may start dependencies; does not publish service ports by default | Running an ad-hoc command, test, or migration |
| `docker compose exec web ...` | Runs a command inside a **running `web` container** | Inspecting/debugging or controlled maintenance |

In this lab, you do not use `docker compose run` to launch the two main services; `up -d` is the right command to bring up managed services continuously.

### 6.2. Conveniently waiting for service readiness

Modern Compose versions support:

```bash
docker compose up -d --wait --wait-timeout 60
```

`--wait` blocks until services reach `running` or `healthy` per config, while `--wait-timeout` sets a deadline. **This flag is optional** for completing the lab; check `docker compose up --help` on your installed version first. Waiting successfully once does not guarantee dependencies stay ready forever.

## 7. Check status with `docker compose ps`

This is a key step after launching:

```bash
docker compose ps
docker compose ps -a
docker compose ls
```

`docker compose ps` lists containers belonging to the **current Compose project**, typically showing name, image, command, status, and ports. Depending on version and config, status may show `Up`, `running`, `healthy`, or `starting`.

`-a`/`--all` also includes exited containers. `docker compose ls` lists all Compose projects known to the tool, not just containers in the current project.

Illustrative example table (not live environment output):

| Service | Expected steady-state status | Published port |
|---|---|---|
| `api` | `running (healthy)` | No host port |
| `web` | `running (healthy)` | `127.0.0.1:8088->8080/tcp` |

Actual container names look like `first-compose-lab-api-1` and `first-compose-lab-web-1`. Never hardcode container names in application code; use service names `api`/`web` over Docker DNS and `docker compose exec web` when targeting services.

### 7.1. Understanding three easily confused states

- **`running`:** main process is running. Does not prove HTTP endpoints work.
- **`healthy`:** recent healthchecks passed the declared test command. Does not guarantee all API routes or business tasks work.
- **`unhealthy`:** enough consecutive probe failures occurred per healthcheck policy. The container may keep running; Docker Engine **does not automatically restart solely for `unhealthy`**.

If a container is `exited`, check its exit code and logs. If `starting`, probes may simply not have completed enough cycles yet.

### 7.2. Verify port mapping on the right service

```bash
docker compose port web 8080
docker compose ps
```

`docker compose port web 8080` shows the host address/port published for **`web`'s container port 8080** (expected `127.0.0.1:8088` in the lab). `api` has no `ports:`, yet `web` still calls `api:9000`.

Port mapping is a **networking rule**, not proof the process is handling requests. Combine it with live HTTP checks.

## 8. Verify HTTP from host and from container

### 8.1. From the machine running Docker Engine

With local Docker Engine or Docker Desktop on a laptop:

```bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/ready
curl http://127.0.0.1:8088/health
```

Expected responses respectively:

```text
web -> api-ready
ready
alive
```

On Windows PowerShell, use `curl.exe` to avoid PowerShell's `Invoke-WebRequest` alias differences. When using a remote Docker context, `127.0.0.1` on the CLI machine is not the Docker host; test via the remote host or an approved tunnel.

These succeed only when both services are active, host port 8088 has no conflict, listeners bind properly, and network policies allow connections.

### 8.2. From the `web` container calling `api`

No extra client container is needed:

```bash
docker compose exec -T web python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:9000/', timeout=2).read().decode())"
```

Expected output: `api-ready`. This shows two containers talking via service name `api` on the project network using **internal port 9000**. `api` **needs neither `ports:` nor `-p`** to accept traffic from `web`.

`-T` disables pseudo-TTY allocation for `exec`, ideal for scripting and piping; omit `-T` when interactive input is needed.

### 8.3. Comparing `api:9000` with `localhost:9000`

Run inside `web`:

```bash
docker compose exec -T web python -c \
  "import socket; print('api ->', socket.gethostbyname('api'))"
```

Docker DNS returns `api`'s address on the project network. That exact IP can change when Compose recreates the container. Inside `web`, `localhost`/`127.0.0.1` points to **`web` itself**, not `api`. Hence app config uses `API_URL=http://api:9000` rather than hardcoding a container IP.

## 9. Reading logs for the project and individual services

```bash
# View recent logs from both services.
docker compose logs --tail=50

# API only.
docker compose logs --tail=50 api

# Web only.
docker compose logs --tail=50 web

# Stream continuously; press Ctrl+C to stop watching.
docker compose logs --follow --tail=20
```

Python scripts run with `-u` to disable stdout/stderr buffering so logs appear promptly. In the lab, Python's HTTP server also logs each request.

**Pressing Ctrl+C during `docker compose logs --follow`** only stops tailing logs in your terminal; background containers started with `up -d` keep running.

### 9.1. What should you look for in logs?

| Log clue | Initial interpretation | Next step |
|---|---|---|
| `API listening on 0.0.0.0:9000` | API process started listening internally | Check `ps` health, test calling `api:9000` |
| `Web listening on 0.0.0.0:8080` | Web process is running | Test host port 8088 |
| `API unavailable: URLError` | Web failed to reach API on a request | Check API status, DNS, network, listener |
| HTTP `502` on `/` | Web failed calling backend | Check logs of both `web` and `api` |
| HTTP `503` on `/ready` | Web readiness failed | Check API/healthcheck and timing |
| Python traceback | Bug or missing file in process/command | Read traceback and container exit code |

Logs are essential for observing behavior, though they do not replace metrics, tracing, and business monitoring at scale. Never log secrets, tokens, or sensitive data.

## 10. Inspecting real containers via `inspect`

`docker compose ps` summarizes project status, while `docker inspect` reveals detailed **container** metadata. In a POSIX shell, grab container IDs from Compose:

```bash
docker compose ps -q api
docker compose ps -q web

docker inspect "$(docker compose ps -q api)" \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'

docker inspect "$(docker compose ps -q web)" \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'
```

`$(...)` is POSIX shell syntax; in PowerShell, store the ID from `docker compose ps -q` first and pass it to `docker inspect`. Because both lab services define healthchecks, `.State.Health.Status` is expected to exist.

Check networks, mounts, and ports:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .NetworkSettings.Ports}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Mounts}}'
```

What to confirm:

- `web` joined `first-compose-lab`'s default network.
- Container port `8080/tcp` is bound to host `127.0.0.1:8088`.
- Bind mount `web.py` is a file mounted read-only at `/app/web.py`.

In real projects, use `docker compose ps --format json` where supported to parse structured state rather than scraping human-readable tables.

### 10.1. Inspecting healthcheck history

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

When healthchecks fail, `State.Health` (if present) contains exit codes and output from recent probe attempts. Keep tokens and passwords out of healthcheck arguments/output because metadata and logs are visible to anyone permitted to query Docker.

## 11. Stopping a dependency intentionally to observe state rather than guessing

Run this experiment only on your active **lab project**. Goal: observe that when `api` stops, `web`'s process keeps running while `web`'s readiness drops.

### 11.1. Stop `api`

```bash
docker compose stop api
docker compose ps -a

# Web can still return its own error responses.
curl -i http://127.0.0.1:8088/
curl -i http://127.0.0.1:8088/ready
curl -i http://127.0.0.1:8088/health
```

Expected behavior from the Python code:

- `/` returns **HTTP 502** with `api unavailable`.
- `/ready` returns **HTTP 503** because `web` cannot reach `api`.
- `/health` still returns **HTTP 200** because the `web` process remains responsive.
- `web`'s healthcheck transitions to **unhealthy after enough failed probes**; this takes a few intervals, not instantaneously.

This illustrates why **liveness** and **readiness** must be separated. `web` does not necessarily need restarting during a brief `api` outage; constantly restarting `web` can worsen incidents.

### 11.2. Start `api` again

```bash
docker compose start api
docker compose ps -a
docker compose logs --tail=30 api web
curl http://127.0.0.1:8088/
```

Once `api` recovers, `web` resumes serving requests **without recreating the `web` container**. `web`'s healthcheck returns from `unhealthy` to `healthy` as subsequent probes pass.

**Important limit:** `depends_on: service_healthy` primarily governs Compose create/start order. It **does not guarantee** Compose stops/restarts `web` on runtime `api` restarts or fixes broken connections. Real applications need timeouts, retry/backoff, and per-request error handling.

## 12. Distinguishing `stop`, `start`, `restart`, `up`, and `down`

| Command | Primary effect | Key points |
|---|---|---|
| `docker compose stop` | Stops project service containers | Containers remain and can be `start`-ed again |
| `docker compose start` | Starts previously created service containers | Does not apply updated YAML configs |
| `docker compose restart web` | Restarts existing container for `web` | Does not guarantee applying new YAML/image edits |
| `docker compose up -d` | Creates/runs and recreates containers to match config/image | Standard command after editing Compose files |
| `docker compose up -d --force-recreate` | Recreates containers even if Compose thinks config didn't change | Disrupts active connections/state; watch data and sessions |
| `docker compose down` | Stops and removes project-managed containers/networks | Normally preserves declared named volumes unless `--volumes` is passed |
| `docker compose down --volumes` | Also removes supported scoped volumes | **Can wipe persistent data** |

### 12.1. `start` is not `up`

If you edit `compose.yaml`—for instance changing an environment variable or port mapping—and run `docker compose start`, the existing container keeps the configuration from when it was originally created. To apply updated Compose config, run `docker compose up -d` and verify Docker recreated the affected service.

In the lab, if you change host port 8088 to 8089, run `up -d` and verify:

```bash
docker compose config
docker compose up -d
docker compose port web 8080
```

Never change ports on a live user-facing deployment casually just to observe behavior; recreating containers interrupts connections.

### 12.2. `restart` does not guarantee reloading config changes

`restart` restarts the process inside an existing container, not rebuilding, pulling, or rolling out a new release. After editing source code or a Dockerfile in a packaged app, use `build`, `pull`, `up --build`, or recreate per your delivery workflow.

### 12.3. Watch persistent data during `down`

This lab uses no named volumes for app state; both Python files live on the host and remain untouched after `down`. In real apps, named volumes hold database data, so never use `docker compose down -v` as a routine cleanup command.

## 13. Compose project and resource scope

Project names group resources:

```bash
docker compose ls
docker compose ps
docker network ls
```

With top-level `name: first-compose-lab`, Compose uses that project name per config precedence and flags. Operators can specify an explicit project name:

```bash
docker compose -p lab-b ps
```

This **queries a different project named `lab-b`**, so if it doesn't exist, the list is empty. A different project name selects a different container/network group; it is not a command to rename already-running containers in an older project.

### 13.1. Why shouldn't you set `container_name` arbitrarily?

Compose already gives containers stable service names to call each other: `api`, `web`. Setting a fixed `container_name` prevents running multiple instances of a project or scaling services. Use it only with a genuine requirement and clear naming scope; prefer `docker compose exec SERVICE` and service DNS names over hardcoded container names.

### 13.2. Running two independent lab copies

To run two differently named projects concurrently, changing `-p` is not enough—you must also avoid **host port** conflicts. Two projects both publishing `127.0.0.1:8088` on one Docker host fight for the same port.

Change the port mapping in the second project or use override files/controlled variables; Compose will not pick a different host port automatically when `8088` is hardcoded.

## 14. Networks and ports: why doesn't `api` need `ports:`?

Compose creates a default network giving services in the same project internal DNS. `web` calls `api` at `http://api:9000/`:

```text
Host:
  http://127.0.0.1:8088
          |
   published host port
          |
Container web: 0.0.0.0:8080
          |
   default network + DNS "api"
          |
Container api: 0.0.0.0:9000
```

Principles:

- **`ports`** opens a path from a host port to a container port.
- **`expose`** only documents service ports without creating host mappings; unnecessary for same-network container calls.
- **`localhost` inside `web`** points to `web` itself, not `api`.
- Never hardcode container IPs; they can change upon container recreation.
- When adding a DB service, **omit host port publishing** if only `api` connects internally.
- Not publishing a port **is not authentication**. Other containers on the same network can still connect to listening ports.

### 14.1. Docker Desktop vs native Linux

On a native Linux Docker Engine host, bridge networking sits directly in the host's kernel network stack. On Docker Desktop for macOS/Windows, Linux containers run inside a Desktop-managed Linux VM, so bridge IPs live inside that VM. Even so, Compose configs like `api:9000` and `127.0.0.1:8088:8080` work with the exact same intent.

Never take a bridge IP from `docker inspect` to browse from a Docker Desktop host; the host normally connects via the **published port**. If the CLI uses a remote daemon, the host port lives on the remote machine, not your laptop.

## 15. Are the lab's environment and bind mounts production-ready?

The lab bind-mounts scripts to skip building images. That is handy for learning, whereas in delivery/CI/CD you should **package applications into tested images** identified by digest/version via a registry.

Example Dockerfile to package both scripts into an image:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY api.py web.py /app/
USER 65532:65532
```

When switching to Dockerfile-built images, update `build`/`image` definitions and remove unnecessary dev bind mounts from Compose. **Never assume placing a Dockerfile in the directory automatically changes how Compose starts**: Compose uses a Dockerfile only when a service defines `build` or uses an image built/published by another step.

### 15.1. What are environment variables used for?

In the lab:

```yaml
environment:
  API_URL: "http://api:9000"
```

This enters the `web` container's runtime environment. If `API_URL` is misconfigured as `http://localhost:9000`, `web` still starts yet fails readiness. When changing variables in Compose, verify with `docker compose config` and apply via `up -d`.

**Never embed passwords/tokens directly in `environment` of shared public files.** Depending on app and environment, use a secret manager, Compose secrets, or secure secret delivery. `docker compose config`, `docker inspect`, and observability tools can expose environment variables.

### 15.2. What risks do bind mounts carry?

In the lab:

```yaml
volumes:
  - "./web.py:/app/web.py:ro"
```

`:ro` blocks writes **through the mount** to this host file. Without `:ro`, a privileged or write-capable process inside the container could alter host files. In production, ship immutable images containing code, restrict sensitive bind mounts, run least-privilege containers, and never mount the Docker socket into untrusted services.

Named volumes suit persistent data surviving container recreation; bind-mounting code in a lab is a separate case. Compose supports both, provided you understand lifecycles before running `down --volumes`.

## 16. Diagnosing when `docker compose up` behaves unexpectedly

| Symptom | Common cause | Verification/fix |
|---|---|---|
| `docker compose` not recognized | Compose plugin missing or unsupported Docker CLI | `docker compose version`, check official installation |
| YAML parse error / invalid type | Bad indentation, list/map mismatch, quoting, invalid keys | `docker compose config` and inspect error line |
| `no configuration file provided` | Wrong directory or non-standard filename | Move to right directory or pass `-f` |
| Compose cannot find `api.py`/`web.py` | Bad bind source or files not created yet | Check actual Compose file and host file paths |
| `python: can't open file '/app/api.py'` | Wrong bind mount source or target | `docker compose config`, `docker inspect .Mounts` |
| Port `8088` already allocated | Another process/container binds host port | `docker compose ps`, check listeners, pick free port |
| `web` fails to start because `api` unhealthy | `condition: service_healthy` gate unmet | `docker compose ps -a`, `api` logs, healthcheck output |
| `api` running yet `web` returns HTTP 502 | `web` cannot reach `api` or `api` errors | `logs api web`, check `api:9000` and DNS |
| `web` running yet `unhealthy` | `/ready` call to `api` failing | Check `api`, logs, healthcheck, network |
| `curl localhost:8088` refused | Port unpublished, `web` not listening, wrong Docker host | `docker compose port web 8080`, `ps`, listener |
| With remote context, laptop `127.0.0.1:8088` fails | Host port lives on remote daemon server | Verify context and approved remote endpoint/tunnel |
| Container A calls `localhost` failing to reach B | A's own loopback, not B | Use service name `api` on shared network |
| Edited `compose.yaml` then `start` didn't update config | `start` merely resumes existing containers | `docker compose up -d` and confirm recreation |
| Logs show no Python output | Output buffering or process exited | Use `-u`, inspect `ps -a` and tracebacks |
| `docker compose down` leaves host files intact | Bind-mounted files belong to host, not containers | Expected behavior; track data lifecycle |
| Another project shares the name causing confusion | Overlapping project name/Compose context | `docker compose ls`, `name`/`-p`, `docker context show` |
| `api` healthy yet business request fails | Health probe does not cover all requirements | Check logs, dependencies, data, auth/schema |
| Docker Desktop lacks folder sharing permission | Host file sharing restricted | Fix file sharing/permissions; never disable protections carelessly |

### 16.1. Ordered debugging workflow

```bash
# 1. Configuration and Engine target.
docker context show
docker compose config

# 2. Active projects and container status.
docker compose ls
docker compose ps -a

# 3. Logs for affected services.
docker compose logs --tail=100 api web

# 4. Host ports and networks.
docker compose port web 8080
docker network ls

# 5. Run a command inside a running container.
docker compose exec -T web python -c \
  "import socket; print(socket.gethostbyname('api'))"

# 6. Lower-level detail: inspect exact container ID.
docker compose ps -q web
```

`exec` commands work only when the target container is **running**. If `api` fails to start or exits immediately, run `docker compose ps -a` and `docker compose logs` first rather than trying to `exec` into a dead container.

### 16.2. When to use `docker compose run`?

When running a one-off command using a service's config without altering the running `web` container's process:

```bash
docker compose run --rm web python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:9000/', timeout=2).read().decode())"
```

Compose launches a **one-off** container from `web` with the overridden command, unlike `exec` which enters the existing container. `run` does not publish service ports by default; never use it instead of `up` when launching the full application.

## 17. Short status-verification routine after every edit

After modifying configuration, a minimal routine is:

```bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail=50
docker compose port web 8080
curl http://127.0.0.1:8088/
```

**Four distinct verification layers:**

1. **Configuration:** `docker compose config` confirms Compose parses the interpolated config with no structural errors.
2. **Process/container:** `docker compose ps -a` reports whether containers started, exited, or are `healthy`/`unhealthy`.
3. **Connectivity:** `docker compose port` and host HTTP probes test ingress; `docker compose exec` verifies inter-service traffic.
4. **Application:** HTTP status/body and logs prove the actual use case works; production also needs functional tests and monitoring.

In real deployments, `up -d` succeeding **does not mean** images passed security scans, data migrated, all replicas are ready, or business requests cannot fail. Compose manages container groups; it does not replace full CI/CD, observability, or cluster HA orchestrators.

### 17.1. Clean up the lab

Inside `first-compose-lab`:

```bash
docker compose ps -a
docker compose down
docker compose ls
```

Standard `down` stops and deletes Compose-managed containers and networks. It **does not delete `compose.yaml`, `api.py`, or `web.py` on the host**. Pulled images stay in the local image store; you do not need `docker system prune`.

On systems with real data, avoid `docker compose down --volumes` or uncontrolled pruning commands. Always verify ownership, backups, and blast radius before deleting volumes.

## 18. Self-check questions

1. What problem does Docker Compose solve that standalone `docker run` commands make difficult to manage?
2. How do `service`, `container`, `project`, and `image` differ in Compose?
3. Is `version: "3"` needed in modern Compose files?
4. In the lab, why do `api` and `web` use the same Python image yet run different processes?
5. Why does `web` call `http://api:9000` instead of `http://localhost:9000`?
6. What three parts make up `127.0.0.1:8088:8080`, and which is the container port?
7. Why can `web` call `api` even though `api` declares no `ports:`?
8. What do `docker compose config` and `docker compose config --services` check?
9. How does `docker compose up -d` differ from `docker compose up` in terminal behavior?
10. How does `docker compose ps` differ from `docker compose ps -a`?
11. What levels of state do `running`, `healthy`, and `unhealthy` indicate?
12. Does `depends_on: condition: service_healthy` eliminate the need for retries in the app?
13. Why doesn't `docker compose port web 8080` replace end-to-end HTTP checks?
14. Does pressing Ctrl+C during `docker compose logs --follow` stop containers started with `up -d`?
15. How does `docker compose exec web` differ from `docker compose run --rm web`?
16. Why might `docker compose start` miss edits just saved to a Compose file?
17. Stopping `api` makes `web /health` return 200 while `web /ready` returns 503: what do those two endpoints measure?
18. Why doesn't `unhealthy` mean Docker Engine always restarts the container automatically?
19. When running Compose against a remote Docker context, which machine owns the published host port?
20. When running `docker compose down`, what happens to containers, networks, bind-mounted files, and named volumes?

### Suggested reference answers

- **Q1–4:** Compose declaratively manages service groups by project; a service is a template while a container is a live instance. Modern Compose omits `version`; two services can use the same image with different commands.
- **Q5–7:** Docker DNS resolves service name `api` on the shared network; `8088` is the host port and `8080` is `web`'s container port; `api` only needs internal container port 9000.
- **Q8–11:** `config` validates config, `up -d` runs detached, `ps -a` shows exited containers too; health status reflects probe results rather than raw process existence.
- **Q12–14:** Startup gates help only at startup; apps still need retries. Port mappings do not prove HTTP works; `logs --follow` can detach from viewing without stopping services.
- **Q15–18:** `exec` runs inside an existing running container, while `run` creates a one-off; `start` does not apply all new configs; liveness and readiness measure different things, and `unhealthy` does not trigger automatic restarts by default.
- **Q19–20:** Host ports live on the connected daemon host; `down` cleans containers/networks, preserves named volumes by default, and leaves host bind-mounted files untouched.

**Conclusion:** Your first Compose project should be verified not just by `docker compose up -d` returning without errors, but through **parsed configuration**, **container/health status**, **internal service-name connectivity**, **published ports**, and **actual HTTP responses**. Once comfortable with `config`, `up`, `ps`, `logs`, `exec`, `inspect`, `start`, and `down`, you have a solid foundation for scaling multi-service applications with volumes, databases, BuildKit, and controlled operations.
