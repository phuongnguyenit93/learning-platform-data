# The docker compose CLI and its relationship with Docker Engine

An application consisting of an API, proxy, database, and volume can be run using multiple `docker run`, `docker network create`, and `docker volume create` commands. However, when re-launching on another machine, managing startup order, attaching the right networks, mounting the right volumes, and upgrading images, operating container by container is very error-prone. **Docker Compose** solves this by declaring a **multi-container application model** in YAML and providing the `docker compose` command suite to create and manage the corresponding resources on **Docker Engine**.

This lesson belongs to the **Docker Compose** chapter of the Docker module covering Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, and operations. The focus is on distinguishing **Docker CLI, Compose CLI/plugin, Docker Engine API/daemon, and runtime**, understanding how project/service/container map to Engine resources, and properly using `config`, `up`, `down`, `build`, `ps`, `logs`, `exec`, and `run`. At the end, a two-service lab illustrates everything along with reading labels and `docker inspect` for verification.

**Scope:** Docker Compose v2, `docker compose` syntax, Docker Engine running Linux containers. Docker Desktop on Windows/macOS has its own VM/backend layer; remote daemons, Windows containers, or orchestrator environments may differ. Names, ports, and image tags in this lesson are for lab use only and are not guaranteed safe on every host.

## 1. Distinguishing Docker CLI, Compose plugin, and Engine

Running:

```bash
docker compose up -d
```

does not mean a persistent "Compose server" process keeps running to hold the containers alive. Typically:

1. **Docker CLI** receives the `docker` command and invokes the **Compose v2 CLI plugin**.
2. **Compose** reads `compose.yaml` files, environment variables, project name, service definitions, dependencies, and options.
3. Compose sends requests through the **Docker Engine API** to the daemon selected by the Docker context/connection.
4. **Docker Engine** creates/starts/stops/removes containers, networks, and volumes; the container runtime and kernel execute the processes.
5. If a service needs to build an image, Compose uses Docker's build system (typically Buildx/BuildKit), and the image is placed in the corresponding image store or registry.
6. After `up -d`, the Compose CLI exits while the containers continue to be managed and kept running by the Engine.

```mermaid
flowchart TB
    Y["compose.yaml + env + flags"] --> C["Compose CLI/plugin"]
    U["User or CI"] --> CLI["Docker CLI"]
    CLI --> C
    C -->|"Engine API"| E["Docker Engine daemon"]
    C -->|"Build when needed"| BK["Buildx / BuildKit"]
    BK --> I["Images/cache"]
    E --> CTR["Containers / processes"]
    E --> NET["Networks, DNS, port mappings"]
    E --> VOL["Volumes"]
    I --> E
```

**The Engine does not directly read `compose.yaml` like a daemon continuously watching files.** Compose translates the application model into requests to create/modify Engine resources. If you edit the YAML without running an appropriate apply command, running containers **do not automatically update**.

| Component | Responsibility | Verification example |
| --- | --- | --- |
| Docker CLI | Unified interface to manage daemon and objects | `docker ps`, `docker inspect` |
| Compose v2 | Builds project/service model and coordinates operations | `docker compose up/config/ps` |
| Buildx/BuildKit | Builds images from Dockerfile, cache, multi-platform | `docker compose build` |
| Docker Engine API/daemon | Manages container/image/network/volume objects | `docker ps`, `docker network ls` |
| Runtime + kernel | Starts processes, namespaces/cgroups/mounts | `docker top`, `docker stats` |
| Registry | Stores/distributes images and credential scopes | `docker pull`, `docker compose pull` |

**A Dockerfile differs from a Compose file.** A Dockerfile describes how to package **one image**; a Compose file describes **which services use which images, along with their networks, volumes, ports, environments, and dependencies**. Compose can run pre-built images using `image:` or build from `build:`.

## 2. Compose v2: `docker compose` vs `docker-compose`

| Syntax | Practical meaning |
| --- | --- |
| `docker compose ...` | Compose v2 integrated as a Docker CLI plugin; primary choice for new projects |
| `docker-compose ...` | Historical name for Compose v1 or compatibility standalone binary; do not assume identical behavior/version |
| `docker ...` | Docker CLI operating directly on Engine objects |

Check:

```bash
docker --version
docker compose version
docker version
docker info
docker context show
```

`docker compose version` shows the **Compose plugin** version; `docker version` separates **Client** and **Server/Engine**; `docker context show` shows the selected connection; `docker info` shows daemon capabilities. You could update Compose on a laptop while a remote daemon remains on an older version.

### Is `version: "3.8"` still required?

No. The current Compose Specification does not require top-level `version`. The `version` key is historical and may emit an **obsolete** warning. Minimal declaration:

```yaml
name: example
services:
  web:
    image: nginx:1.28-alpine
```

Do not add `version` expecting to enable a new feature on an unsupported CLI/Engine; check the documentation and version support for each specific feature.

## 3. Application model: project, service, container

- **Project**: a Compose application managed under a project name scope, e.g., `ps002-compose-lab`.
- **Service**: defines a type of workload such as `web`, `db`, or `client`. One service can correspond to multiple replicas.
- **Container**: a concrete runtime object with its own ID, image, PID, network endpoints, logs, and status.

```mermaid
flowchart TB
    P["Project: ps002-compose-lab"]
    P --> W["Service: web"]
    P --> C["Service: client"]
    P --> N["Default network"]
    P --> V["Named volume: app-data"]
    W --> WC["Container web-1"]
    C --> CC["Container client-1"]
    WC --> N
    CC --> N
    WC --> V
```

Compose attaches labels to Engine objects to identify project/service ownership:

```text
com.docker.compose.project = ps002-compose-lab
com.docker.compose.service = web
```

Do not manually set or modify labels under the reserved `com.docker.compose.*` prefix. Compose also usually generates container/network/volume names prefixed by project, but **names are less reliable than container IDs and labels** when you need to pinpoint the exact object. Avoid fixed `container_name` unless needed, because it can collide across projects and block service scaling.

### Compose resources are still Docker Engine resources

```bash
docker compose ps
docker ps
docker network ls
docker volume ls
```

Both `ps` commands inspect the **same daemon** but have different scopes: `docker ps` lists Engine containers broadly, while `docker compose ps` filters to the current Compose project. If a service does not appear in `docker compose ps`, check project name, working directory, `-f`, and context before concluding the container is gone.

## 4. Project name and flags before the subcommand

Common precedence order for project name (highest to lowest):

1. Flag `-p`/`--project-name`.
2. Environment variable `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` in the final model (merging multiple files has specific rules).
4. Basename of the project directory or the directory containing the first Compose file.
5. Basename of the current directory when no file is specified.

Example:

```bash
docker compose -p feature-a -f compose.yaml config
docker compose -p feature-a -f compose.yaml up -d
docker compose -p feature-a -f compose.yaml ps
```

All three commands target the **same project and model**. If you invoke `up` with `-p feature-a` but `down` without `-p`, you may end up managing a **different project**.

| Element | Meaning |
| --- | --- |
| Shell working directory | Starting point for finding files and some relative CLI paths |
| `-f compose.yaml` | Specifies the Compose file |
| `-p example` | Specifies the project namespace for resources |
| `--project-directory PATH` | Sets the project directory/base for many relative paths |
| `build.context: ./app` | Build context sent to the builder |
| `working_dir: /app` | Working directory inside the container |
| `docker --context NAME compose ...` | Uses the specified Docker context to reach the Engine |

### Using multiple Compose files

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Subsequent files are merged according to Compose rules rather than simply replacing earlier files wholesale. Relative paths across `-f` files typically resolve relative to the first Compose file (aside from mechanisms with specific rules). **Always use `docker compose config` to inspect the merged model**; do not guess from individual YAML files.

## 5. Preparing the lab: web, client, volume

We will create:

- **`web`**: Python HTTP server returning JSON containing a message, hostname, and request counter; the counter resides in a **named volume**.
- **`client`**: Alpine container with `wget` to test internal connectivity to `http://web:8000` via Compose DNS.
- **Project**: `ps002-compose-lab`; host port `127.0.0.1:18082` published to `web:8000`.

**Requirements:** Docker Engine running Linux containers, Compose v2, permission to pull `python:3.13-alpine` and `alpine:3.23`; port `18082` available. Example commands use Bash/POSIX syntax; on PowerShell you can create files with an editor and run the same Docker commands. Only operate on an authorized Docker daemon and project.

Create directory layout:

```text
ps002-compose-lab/
├── compose.yaml
├── .env
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
```

### 5.1. File `app/app.py`

```python
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COUNTER_FILE = "/data/requests.txt"
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            payload = {"status": "ok"}
            code = 200
        elif self.path == "/":
            with LOCK:
                try:
                    with open(COUNTER_FILE, encoding="utf-8") as f:
                        number = int(f.read().strip())
                except FileNotFoundError:
                    number = 0
                number += 1
                with open(COUNTER_FILE, "w", encoding="utf-8") as f:
                    f.write(str(number))
            payload = {
                "message": os.getenv("APP_MESSAGE", "hello"),
                "request_count": number,
                "container_hostname": socket.gethostname(),
                "pid": os.getpid(),
            }
            code = 200
        else:
            payload = {"error": "not found"}
            code = 404

        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(json.dumps({"path": self.path, "status": code}), flush=True)


if __name__ == "__main__":
    os.makedirs("/data", exist_ok=True)
    httpd = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("Listening on 0.0.0.0:8000", flush=True)
    httpd.serve_forever()
```

`threading.Lock` only synchronizes within **one process** in the lab; it does not prevent races across multiple replicas. A counter file does not replace a transactional database; do not scale this lab into multiple `web` replicas writing to the same volume.

### 5.2. Files `app/Dockerfile` and `app/.dockerignore`

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

```dockerignore
__pycache__/
*.pyc
.git/
.env
.env.*
*.log
```

The Dockerfile allows the image to run independently of the host source. The lab uses the base image's default user for writing the counter file on the volume. In production, prioritize a **non-root user**, proper ownership/permissions, and transactional/locked storage.

### 5.3. Non-secret `.env` file

```dotenv
APP_MESSAGE=hello-from-compose-cli
```

Here `.env` is used by Compose **to interpolate variables in YAML**. It does not automatically inject every variable in the file into service processes. Do not commit real tokens into `.env` or print raw configurations containing secrets into logs.

### 5.4. File `compose.yaml`

```yaml
name: ps002-compose-lab

services:
  web:
    build:
      context: ./app
    image: ps002-compose-web:dev
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-hello-default}"
    ports:
      - "127.0.0.1:18082:8000"
    volumes:
      - type: volume
        source: app-data
        target: /data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  client:
    image: alpine:3.23
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy

volumes:
  app-data:
```

| YAML field | Meaning | Related object/component |
| --- | --- | --- |
| `name` | Identifies the project | Labels and resource names |
| `services.web.build` | Builds image from `app/Dockerfile` | Buildx/BuildKit |
| `services.web.image` | Tags the built image | Docker image store |
| `environment` | Passes `APP_MESSAGE` into process | Container `Config.Env` |
| `ports` | Host loopback 18082 → web 8000 | Engine port binding |
| `volumes` | Persists counter across recreates | Named Docker volume |
| `healthcheck` | Checks `/healthz` inside container | Container health status |
| `depends_on` | Waits for `web` healthy before starting `client` | Compose dependency ordering |
| No `networks` declared | Uses project default network | Docker user-defined bridge |

**Service `client` has no `ports`**; it can still call `web:8000` on the project network. `depends_on` assists startup ordering and does not keep the application healthy after startup. `EXPOSE` does not publish host ports automatically.

## 6. Lab 1 — Inspect the Compose model before creating resources

In `ps002-compose-lab`:

```bash
docker context show
docker compose version
docker compose config
docker compose config -q
docker compose config --services
docker compose config --images
```

`config` parses YAML, merges/interpolates variables, and prints the **normalized model**; `config -q` validates without printing the whole model; `--services` and `--images` list service and image names. **These commands do not create containers, networks, or volumes.**

If using the `.env` file in the lab, the interpolated output should show `APP_MESSAGE: hello-from-compose-cli` for `web`. **Not all `.env` values are automatically injected into containers**: in the lab, the `environment` line explicitly defines which variable is passed in.

**Security warning:** `docker compose config` can expose values interpolated or declared in `environment`. Do not share raw output in tickets/CI logs when a Compose project contains secrets.

`config` succeeding **does not prove the application can run**: it has not pulled images, verified host port availability, checked bind mount paths, registry auth, runtime health, or actual networking.

## 7. Lab 2 — Compose `up` creates real resources in Docker Engine

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 web
```

General sequence of actions:

1. Compose checks existing project resources and sends a build request for the `web` image when needed.
2. The Engine obtains the image, creates the default network and named volume per the model.
3. The Engine creates/starts the `web` container with its environment, port binding, volume mount, and healthcheck.
4. Compose waits for `web` to become healthy per `depends_on`, then starts `client`.
5. `-d` makes the CLI exit, while the Engine keeps the container processes running.

Test from the host:

```bash
curl -i http://127.0.0.1:18082/healthz
curl -i http://127.0.0.1:18082/
curl -i http://127.0.0.1:18082/
```

The JSON from `/` may look like:

```json
{
  "message": "hello-from-compose-cli",
  "request_count": 2,
  "container_hostname": "<hostname-assigned-by-Docker>",
  "pid": 1
}
```

These are **illustrative values**, not output executed on the learner's machine. The counter increments once per request to `/`; `/healthz` does not update the counter. If port 18082 is occupied, change it to an **available** port in the file and test commands; do not stop other applications just to force the lab to run.

After `up`, inspect resources using regular Docker CLI commands:

```bash
docker ps
docker network ls
docker volume ls
docker images
```

All resources are Docker Engine objects; Compose does not create a separate daemon container. Expected lab-scoped names may be `ps002-compose-lab_default` and `ps002-compose-lab_app-data`.

## 8. Lab 3 — From `docker compose ps` to `docker inspect`

### 8.1. Getting the exact container ID

```bash
docker compose ps
docker compose ps -q web
docker compose ps -q client

# Variable assignments below are for Bash/POSIX shells.
WEB_ID="$(docker compose ps -q web)"
CLIENT_ID="$(docker compose ps -q client)"
```

With one replica per service, `WEB_ID` and `CLIENT_ID` are single container IDs. If `web` is scaled to multiple replicas, `docker compose ps -q web` may return **multiple lines**; do not pass a multi-line string of IDs as a single ID.

### 8.2. Checking project/service labels

```bash
docker inspect --format \
  'id={{.Id}} status={{.State.Status}} image={{.Config.Image}}' \
  "$WEB_ID"

docker inspect --format \
  'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}' \
  "$WEB_ID"
```

Expected output: `project=ps002-compose-lab service=web`. This is proof that **this Engine object is bound to the Compose project and service**. Find all project containers via Docker CLI:

```bash
docker ps --filter 'label=com.docker.compose.project=ps002-compose-lab'
docker ps --filter 'label=com.docker.compose.service=web'
```

Querying by label is more reliable than memorizing container names because names can change upon recreate or if users set a different project name.

### 8.3. Cross-checking ports, networks, and volume

```bash
docker compose port web 8000
docker port "$WEB_ID"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$WEB_ID"
docker inspect --format '{{json .NetworkSettings.Networks}}' "$WEB_ID"
docker inspect --format '{{json .Mounts}}' "$WEB_ID"
```

You should observe:

- Host `127.0.0.1:18082` bound to port `8000/tcp` of `web`.
- `web` and `client` attached to the **same default network** of the Compose project.
- `web` has a mount of `Type: volume` with `Destination: /data`.
- Service `client` does not need a host-published port to access `web:8000`.

Inspect directly:

```bash
docker network inspect ps002-compose-lab_default
docker volume inspect ps002-compose-lab_app-data
```

These resource names are **expected when keeping the lab's project name**. If you used `-p` or `COMPOSE_PROJECT_NAME`, look up the actual names via `docker network ls`/`docker volume ls`; do not guess a name and delete the wrong resource.

### 8.4. Inspecting environment variables in Engine

```bash
# Use only in a lab with no secrets:
docker inspect --format '{{json .Config.Env}}' "$WEB_ID"
```

`APP_MESSAGE=hello-from-compose-cli` is present because Compose interpolated it into `environment` when creating the container. In production projects, `.Config.Env` may contain secrets; **do not paste the full output** into logs, issues, or chat.

## 9. Lab 4 — DNS and internal connectivity without publishing ports

Test reaching `web` from the running `client` container:

```bash
docker compose exec client wget -qO- http://web:8000/healthz
docker compose exec client wget -qO- http://web:8000/
```

`web` is the **service name** that the user-defined network's built-in DNS resolves. Communication `client → web:8000` flows over the internal network, **not through host port 18082**.

### Why is `localhost` inside `client` wrong?

```bash
# Expected to fail: client has no HTTP server on loopback :8000.
docker compose exec client wget -T 3 -qO- http://127.0.0.1:8000/
```

Here `127.0.0.1` refers to **`client`'s network namespace**, not the Python web service and not the host. Service-to-service connections must use `http://web:8000` or properly configured network aliases.

### Proof that service name differs from container IP

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' "$WEB_ID"
```

Compose may assign a new IP when recreating a container, yet `client` still uses `web`. Never hardcode a container IP from a single inspect into application config unless static IPAM was explicitly designed with a real justification.

### When you want to test an unpublished service

You do not need to add `ports` to `client` just to run `wget` via `docker compose exec`. `ports` primarily serves access from the host or external networks, whereas services on the same bridge can communicate via container ports. Publishing extra ports can expose an unintended attack surface.

## 10. How `docker compose logs`, `ps`, and `top` relate to Engine logs/metrics

Compose offers a **project/service-scoped** view:

```bash
docker compose ps
docker compose logs --tail 50 web
docker compose logs --follow --tail 20 web
docker compose top
docker compose stats --no-stream
```

- `ps` shows the status of containers belonging to the project.
- `logs` aggregates stdout/stderr of service containers according to the daemon's log driver configuration/readability.
- `top` displays process information per container/service.
- `stats` summarizes runtime metrics from the Engine; it is not a long-term time-series store.

From the direct Engine perspective:

```bash
docker logs --tail 50 "$WEB_ID"
docker top "$WEB_ID"
docker stats --no-stream "$WEB_ID"
```

Both sets of commands pull data from the **same containers**, differing primarily in filtering, service/project aggregation, and output formatting.

**Do not mistake the Compose CLI for a standalone monitoring/alerting system.** If you need long-term request latency, CPU throttling, OOM history, or auditing, collect metrics from Engine/cgroups and an appropriate observability stack.

## 11. `docker compose exec` vs `docker compose run`

These are two of the most frequently confused commands:

| Command | Target | Creates new container? | Best suited for |
| --- | --- | --- | --- |
| `docker compose exec SERVICE COMMAND` | Executes inside a **running service container** | **Does not** create a new service container | Inspecting files, querying app, quick debugging |
| `docker compose run SERVICE COMMAND` | Creates a **one-off container** from service config | **Yes** | Migrations, tests, one-time jobs |
| `docker compose up SERVICE` | Creates/starts/recreates service container per model | Possibly | Normal service operation |
| `docker exec CONTAINER COMMAND` | Executes inside a specific Engine container | No | Debugging by container ID |
| `docker run IMAGE COMMAND` | Creates an Engine container from an image | Yes | Standalone commands outside the Compose model |

### 11.1. `exec` inside an existing container

```bash
docker compose exec web python -c \
  'import os; print(os.getpid())'
```

**PID warning:** this command runs **a new Python process** spawned by `exec`, not the PID of the HTTP server handling requests. To find the actual PID/worker, inspect application logs, `docker top`, and the container's process tree.

Read the counter file inside the volume:

```bash
docker compose exec web cat /data/requests.txt
```

Only read files you are genuinely authorized to inspect; many production applications hold sensitive data.

### 11.2. `run` creates a one-off container

```bash
docker compose run --rm client wget -qO- http://web:8000/healthz
```

`run` creates a **new temporary** container based on the `client` service, overrides the service command with `wget`, and removes the one-off container upon completion thanks to `--rm`. It is not `exec`-ing into the running `client-1`.

By default, `docker compose run` **does not publish the service's ports** for the one-off container to avoid port conflicts with the running service. When publishing is intentionally needed, options like `--service-ports`/`-p` exist, though they should not be used just to run a migration.

An example of reading volume state using a one-off `web` container:

```bash
docker compose run --rm --no-deps web \
  python -c 'print(open("/data/requests.txt").read())'
```

Here `--no-deps` skips starting dependencies for the one-off; the new container still attaches the named volume as configured for `web` in the model. **Do not run data-writing jobs concurrently with a production service** unless the application/storage implements proper synchronization/transactions.

## 12. Lifecycle: `up`, `stop`, `start`, `restart`, and `down`

| Command | Typical behavior | What not to infer |
| --- | --- | --- |
| `docker compose up -d` | Creates/starts services; recreates when config/image changes appropriately | Does not mean every container is deleted and recreated |
| `docker compose up -d --build` | Builds images before (re)starting as needed | Does not guarantee all external dependencies updated if cache/tags didn't change |
| `docker compose stop` | Stops existing containers | Does not remove containers, networks, or volumes |
| `docker compose start` | Restarts **previously created** containers | Does not create services/containers that never existed |
| `docker compose restart` | Restarts existing service containers | **Does not** automatically apply all YAML changes like env/ports/mounts |
| `docker compose down` | Stops and removes project service containers + networks | Preserves project-declared named volumes by default |
| `docker compose down -v` | Performs `down` and also deletes Compose-managed named/anonymous volumes | **Can cause data loss** |
| `docker compose rm` | Removes stopped service containers | Does not replace `down` when you also need to remove project networks |

### Is `up` idempotent?

Running `up -d` again with the same config/image usually reuses running containers when recreation is unnecessary. However, **desired-state idempotency does not mean output or container IDs never change**: when config/image changes, containers may be recreated. Always re-read the container ID before reusing old inspect results.

### Changing `.env` and using `restart`

Change `.env` from:

```dotenv
APP_MESSAGE=hello-from-compose-cli
```

to:

```dotenv
APP_MESSAGE=hello-after-change
```

`docker compose restart web` only restarts the **existing container**; the environment inside the container remains whatever the Engine set when creating it. To apply model changes:

```bash
docker compose config
docker compose up -d --no-deps --force-recreate web
curl -i http://127.0.0.1:18082/
```

The counter file in the named volume continues incrementing because the new container attaches the **old volume**, while hostname/PID and container ID may change. This behavior clearly illustrates **ephemeral containers, persistent volumes, and Compose managing desired configuration**.

### Distinguishing `stop` from `down`

```bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
```

Because containers were not removed, `start` can reuse them. After `docker compose down`, containers are gone, so `start` **cannot recreate them**; `up` is required.

## 13. Lab 5 — Volumes persist across recreate and `down`

Before running operations, check the request count:

```bash
curl -i http://127.0.0.1:18082/
docker compose exec web cat /data/requests.txt
docker volume inspect ps002-compose-lab_app-data
```

Then:

```bash
docker compose down
docker volume inspect ps002-compose-lab_app-data
docker compose up -d
curl -i http://127.0.0.1:18082/
```

**Expected:** the named volume still exists after `down`; when `up` creates a new `web` container and reattaches it, the counter file is preserved. This is behavior of **Docker named volumes**, not Compose storing database contents itself.

**Data warning:**

```bash
# Do not run on a project with data you need to keep:
docker compose down -v
```

The `-v` flag can delete named volumes declared in the Compose file and anonymous volumes attached to containers; `external: true` volumes managed by other systems follow separate rules and are not deleted by Compose under normal behavior.

If you want to reset the lab from scratch, it is best to use a **new test project/volume** rather than deleting production volumes. `docker volume prune` is not a safe reset step on a shared daemon.

## 14. Build, pull, and push: Compose coordinates but does not replace registry/BuildKit

In the `web` service:

```yaml
web:
  build:
    context: ./app
  image: ps002-compose-web:dev
```

`build` describes **how to create the image**. `image` sets the name/tag for the built artifact or for pull/push. Not every service needs a Dockerfile; the `client` service only uses `image: alpine:3.23`.

Different commands serve different goals:

```bash
# Build image for a service that defines build:
docker compose build web

# Pull service image from registry when needed and authorized:
docker compose pull client

# Run services from appropriate images/configs:
docker compose up -d
```

Do not think of `docker compose pull` as "rebuilding the Dockerfile"; it pulls images from a registry. Do not think of `docker compose build` as "running the app"; it builds an image, and no new runtime container exists until `up` or an equivalent command is run.

### BuildKit cache and Compose

Compose forwards build configuration to the Docker/Buildx/BuildKit backend. Caching mechanisms, base images, build secrets, target platforms, and provenance belong to the **build workflow**, separate from runtime networking/volumes. If you need to install private packages in a Dockerfile, use BuildKit `RUN --mount=type=secret` or appropriate mechanisms rather than embedding tokens in `ARG`/`ENV` or committing credentials.

### Push does not happen automatically just because `image` is present

```bash
# Only run when a real project has an image tag pointing to a registry you are allowed to push to.
docker compose push
```

This command can push service images to a registry, provided the image tag, credentials, and permissions are valid. **Do not run against production namespaces** unless authorized for release. For the lab's `ps002-compose-web:dev`, there is no registry host and it is not intended for an organization push; you do not need to run push.

### Image tags and digests

A tag can point to different artifacts at different times. In production, record digests/scans/provenance per policy and ensure deployed platforms have matching variants. `docker compose up` only confirms the model was requested to run; it does not certify image safety.

## 15. Docker context: which daemon does Compose operate on?

The Compose CLI uses the Docker CLI's selected connection, including Docker contexts and certain environment variables:

```bash
docker context ls
docker context show
docker version
docker compose ls
```

When targeting a specific context:

```bash
docker --context YOUR_CONTEXT compose ls
docker --context YOUR_CONTEXT compose ps
```

`YOUR_CONTEXT` is a placeholder, **not a context name you need to create**. Check context and permissions before running `up`/`down` on a remote server. `docker compose ls` lists Compose projects detected on the current daemon/context, not a global list across all environments.

### Files processed on client, resources hosted on daemon

| Data/operation | Where is it typically processed? |
| --- | --- |
| Reading `compose.yaml`, `.env`, CLI flags | Machine running the Compose CLI |
| Variable resolution, config merge, project determination | Compose CLI |
| Image build context `./app` | Sent from client/workspace to the appropriate builder |
| Actual containers/volumes/networks | Docker daemon (or backend pointed to by context) |
| Runtime bind mount `./data:/data` | File/directory on the **daemon host** or Docker Desktop's file sharing backend |
| Registry authentication | CLI/builder/daemon depending on auth flow and integration in use |

With a remote Docker daemon, a bind mount pointing to a laptop folder may fail because **the daemon cannot see that folder**. Do not compensate for a wrong Docker context by adding privileged flags. Docker Desktop has a file sharing layer from Windows/macOS into its Linux VM, so its experience differs from a plain remote Engine.

### When the Docker CLI works but Compose errors

If `docker ps` succeeds while `docker compose version` reports a missing command/plugin, Docker Engine is not necessarily broken; the **Compose CLI plugin may not be installed, may not be on the plugin search path, or may have an incompatible version**. Conversely, if `docker compose version` succeeds while `docker compose up` reports failing to connect to the daemon, the plugin works, whereas the **Docker context/daemon socket/permissions** have an issue.

## 16. `.env`, `env_file`, `environment`, and Engine configuration

Three layers are commonly confused:

1. **Interpolation before building the model:** variables in the shell, `.env`, or `--env-file` can substitute expressions in Compose YAML.
2. **Container environment:** `environment` and `env_file` (on a service) determine which variables enter the container process.
3. **Engine metadata:** once Compose requests container creation, variables passed to the container can be seen via `docker inspect .Config.Env`, carrying corresponding secret leakage risks.

### Example of interpolation

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-1.28-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

If `.env` defines `NGINX_TAG=1.28-alpine` and `APP_MODE=staging`, Compose interpolates these values into the model. However, `NGINX_TAG` **does not automatically become an environment variable inside the container** because you only used it to specify the image tag.

### `--env-file` vs service `env_file`

```bash
# --env-file is a Compose CLI option to select the interpolation source:
docker compose --env-file ./config/.env.dev config
```

In YAML, a service can define:

```yaml
services:
  web:
    image: nginx:1.28-alpine
    env_file:
      - ./config/service.env
```

`env_file` inside `services.web` supplies variables **to the container**, whereas `docker compose --env-file ...` supplies sources for the **Compose CLI to interpolate/configure the project**. The two mechanisms are related but do not share the same scope or precedence.

Do not use `.env` as a default secret store. Environment variables can still be exposed via inspect, process diagnostics, or logs if misconfigured; use a secret manager, Compose secrets, or platform mechanisms with proper access controls.

### Image config and container config also have precedence

`ENV` in a Dockerfile sets default image environment variables. Compose `environment` can override them for new containers. When changing Compose environment variables, **you must recreate the container** to update values passed to the process; `docker compose restart` on the old container does not change `Config.Env`.

## 17. Dependency ordering, healthchecks, and Compose limits

In the lab:

```yaml
client:
  depends_on:
    web:
      condition: service_healthy
```

Compose waits for `web`'s healthcheck to report **healthy** before starting `client` per this dependency. That helps reduce start-order failures, but **it is not a service mesh or continuous availability monitor**.

| Intent | Configuration/mechanism | Limitation |
| --- | --- | --- |
| Start service A before B | Short-form `depends_on` | Does not wait for A to be ready for business requests by default |
| Wait for healthcheck pass | `condition: service_healthy` | Checked during dependency orchestration; healthcheck may be overly simplistic |
| Run job until success | `condition: service_completed_successfully` when appropriately supported | Job must be idempotent and have rollback handling |
| Restart `web` if it dies | Service `restart` policy per Engine | Unhealthy containers do not necessarily auto-restart on healthcheck failure alone |
| Handle DB dying while services are running | App-level retry/backoff, orchestration/monitoring | Compose `depends_on` does not repair broken connections automatically |

### Healthcheck does not equate to production readiness

In the lab, `/healthz` simply returns HTTP 200 from Python. It does not prove the volume is not nearly full, an external database is healthy, or business requests succeed. Design health/readiness probes tailored to your application and avoid probes that cause side effects.

### Configuration changes may trigger recreate, not continuous reconciliation

The Compose CLI **syncs desired configuration at the container level**, rather than continuously deciding placement/reconciliation like a cluster orchestrator. If a Docker Engine host goes down, the Compose CLI is not an HA controller migrating containers to another host.

## 18. Profiles, scaling, and single-host limits

### Profiles to enable services on demand

Example **independent of the main lab**:

```yaml
services:
  app:
    image: alpine:3.23
    command: ["sleep", "3600"]

  debug:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["tools"]
```

By default, `debug` is not started by a normal `docker compose up` because the service has profile `tools`. Enable the profile:

```bash
docker compose --profile tools config
docker compose --profile tools up -d
```

This example illustrates syntax only—**do not run it in the main lab directory without adding the `debug` service**. Profiles control service inclusion in the model/command; they are not a security boundary or full project isolation mechanism.

### Scaling services

```bash
# Example syntax; only scale services designed to be stateless,
# without conflicting container_name or port bindings.
docker compose up -d --scale worker=3
```

A service with a fixed host port like `127.0.0.1:18082:8000` **cannot arbitrarily scale three containers all binding that same host port** on one Engine. A stateful service writing to a file without inter-process locking like `web` in the lab is also **unsuitable for scaling** while sharing a data volume.

Compose is great for multi-container workflows on a single Engine/context, yet **it does not turn a single Docker Engine into an HA cluster**. For multi-node workload distribution, autoscaling, rolling updates, or cross-host service discovery, evaluate an appropriate orchestration platform/architecture.

## 19. Practical scenarios: which command to choose?

| Goal | Usually appropriate command | Notes |
| --- | --- | --- |
| Validate merged YAML/config only | `docker compose config -q` or `config` | Creates no resources |
| Build image after editing Dockerfile | `docker compose build SERVICE` | Then `up` is needed to run the new image |
| Create and start project | `docker compose up -d` | Creates/recreates as needed |
| Build and run new version | `docker compose up -d --build` | Does not automatically pull all new base images |
| Check service status | `docker compose ps` | Scoped to currently selected project |
| View logs for one service | `docker compose logs -f SERVICE` | Stopping the stream does not stop the container |
| Run command in running service | `docker compose exec SERVICE CMD` | Does not create a new service container |
| Run one-off job using service config | `docker compose run --rm SERVICE CMD` | New one-off container; does not publish service ports by default |
| Stop to resume later | `docker compose stop`, then `start` | Preserves containers |
| Apply new env/mount/port | `docker compose up -d --force-recreate SERVICE` | Recreates; account for brief interruption |
| Remove project containers/networks | `docker compose down` | Keeps named volumes by default |
| Also delete lab project volume data | `docker compose down -v` | **Destructive to data**; only after verification |
| Query resource by Docker Engine ID | `docker inspect CONTAINER_ID` | Same daemon, bypassing project abstraction |
| List Compose projects on daemon | `docker compose ls` | Not all projects across all contexts |
| Check host port of a service | `docker compose port web 8000` | Host port differs from container port |
| Stream container/project events | `docker compose events` | Runtime event stream; not infinite history |

**Never use `docker compose down -v` just for a "clean restart".** It can delete real databases/upload storage. `stop`, `up`, and `restart` serve distinct purposes; never pick a command just because the name sounds familiar.

## 20. Distinguishing Compose from Swarm, Kubernetes, and Docker Engine

| Criterion | Docker Compose (CLI) | Docker Engine | Swarm / Kubernetes |
| --- | --- | --- | --- |
| Primary role | Declaring and coordinating multi-service projects | Running, storing, and managing container resources | Cluster-level workload orchestration by design |
| Input | Compose Specification YAML | Docker API/CLI requests | Stack manifests or Kubernetes manifests |
| Underlying resources | Engine containers/networks/volumes | Engine objects | Services/tasks or Pods/Deployments/Services |
| Multi-host scheduling | Not a default `compose up` capability | Single daemon managing its host/backend | Built-in cluster scheduler/networking |
| Continuous desired-state reconciliation | Compose CLI acts when invoked; Engine has restart policies | Container states, restart policies | Platform controllers/reconcilers |
| Resource limits | Compose fields map to Engine constraints | Cgroups/runtime constraints | Dedicated requests/limits/scheduler policies |

Docker historically had `docker stack deploy` sharing partial Compose-like syntax. **Do not equate `docker compose up` with `docker stack deploy`**: resource backends and supported fields differ. Similarly, Kubernetes does not execute `compose.yaml` directly via the Engine API without a translation layer/deployment workflow.

In development, Compose excels at defining and testing multiple services in sync; on a single-host production server, Compose can be viable when operations, backups, updates, and security are properly engineered. Still, Compose **does not automatically provide HA, strong secret management, historical monitoring, or cluster rollbacks** simply because everything is in YAML.

## 21. Security and governance practices with Compose

### 21.1. Docker socket/daemon privileges are very powerful

Anyone who can invoke Docker Engine with full privileges can create containers, mount host files, and manipulate sensitive resources. **Do not treat Docker socket access as harmless log-viewing access.** On Linux, Docker daemon privileges typically equate to high-privilege control over the host.

Do not mount `/var/run/docker.sock` into an untrusted service just to let an app call Compose or the Docker CLI. If an automation system must use the Engine API, control identity, permissions, auditing, and scope according to your security architecture.

### 21.2. Least-privilege settings for services

A production Compose project should consider:

- Running as an **unprivileged user** inside containers, with matching user/ownership declarations.
- Publishing only required ports; development can bind `127.0.0.1:HOST:CONTAINER` instead of all host interfaces.
- Separating frontend/backend networks as needed; do not give every service access to the database.
- Mounting configurations read-only where allowed, limiting bind mounts, and avoiding wide host directory mounts.
- Managing secrets through appropriate mechanisms; never store tokens/passwords in Git or `docker compose config` output.
- Setting CPU/memory/PIDs constraints, healthchecks, and logging policies suited to real observability requirements.
- Managing digests/image provenance, vulnerability scanning, and controlled base image updates.
- Backing up and testing restores of named volumes; persistent volumes **do not equal backups**.

### 21.3. Do not assume Compose secrets are encrypted like a vault

Compose supports `secrets`/`configs` according to platform mechanisms and support levels. With local Docker Compose, the source may be a **host file mounted/provided into the container** per CLI/runtime implementation; do not assume encryption at rest, rotation, or policies equivalent to Vault, Kubernetes Secrets, or Swarm secrets. Check your specific environment and protect source files/permissions.

### 21.4. Tags, volumes, and changing project names

Changing the project name can create a **different set of resources**, including a differently prefixed named volume; operators may think "the database lost data" while the old volume still sits under the previous project name. Before changing `name`/`-p`, inventory named volumes, labels, and data migration plans.

Do not use `docker volume rm` or `docker system prune` as a default troubleshooting step when a volume name looks unexpected.

## 22. Layered troubleshooting across Compose CLI and Engine

### Outside-in inspection workflow

1. **Does the CLI have the Compose plugin?** `docker compose version`.
2. **Is the Docker context right?** `docker context show` and `docker version`.
3. **Is Compose reading the right file/project?** `pwd`, `docker compose -f ... -p ... config`.
4. **Is the YAML right after interpolation?** `docker compose config -q`, inspect the model when no secrets are present.
5. **Do registry/builds work?** `docker compose build` or `pull` on the target service.
6. **Which resources did Engine create?** `docker compose ps`, `docker ps`, network/volume inspect.
7. **Are ports and networks right?** `docker compose port`, `inspect` Ports/Networks.
8. **What are process and health states?** `docker compose logs`, `docker inspect State`, `docker top`.
9. **Was the new config applied?** Compare `docker compose config` against `docker inspect` Config.Env/HostConfig/Mounts.
10. **Is data still in the right volume?** `docker volume inspect`, check project name and backups.

### Common error reference table

| Symptom | Possible cause | Check and remediation |
| --- | --- | --- |
| `docker: 'compose' is not a docker command` | Compose v2 plugin missing or misinstalled | Check `docker compose version` and OS plugin install docs |
| `Cannot connect to the Docker daemon` | Engine stopped, wrong context/socket, insufficient permissions | `docker context show`, `docker version`, daemon/service permissions |
| `no configuration file provided` | Wrong directory or file missing/misnamed | `pwd`, specify file explicitly with `-f` |
| `docker compose config` warns of unset variable | Missing interpolation variable or wrong env file | `--env-file`, shell environment, inspect interpolated model |
| `up` reports port already allocated | Host IP/port already bound | `docker ps`, host socket diagnostics, choose a free port without disrupting existing services |
| Service `Up` yet unreachable by client | App binds loopback in container, confused host/container port | Check `ports`, `0.0.0.0` listener, and app logs |
| Container cannot see `db` service | Different network/project, wrong DNS alias, DB not ready | `docker inspect .NetworkSettings.Networks`, `docker network inspect`, health |
| `depends_on` set yet app gets connection refused | Short form only orders startup; service not ready or crashed later | Healthcheck, app-level retries/backoff |
| `docker compose ps` empty yet `docker ps` shows containers | Different project name, directory, `-f`, or context | Check Compose labels, `-p`, `docker context show` |
| `restart` still uses old environment | Restart does not recreate container with new model | `docker compose config` and `up -d --force-recreate SERVICE` |
| `docker compose start` does not start new service | `start` only operates on already-created containers | Use `up` to create/start |
| `run` does not listen on service port | One-off `run` does not publish service ports by default | Use `up` or `run --service-ports` if genuinely needed |
| Source bind mount missing on remote daemon | Source file on laptop, daemon on another machine | Use image/builder/proper daemon host path or platform file sharing |
| Image updated yet container runs old version | Built/pulled image not applied to container | Check digest/ID, use `up` to recreate target service |
| Data "lost" after container recreate | Project name/volume name changed, new anonymous volume, wrong mount | `docker volume ls/inspect`, `.Mounts`; do not delete volumes before checking |
| Service healthy yet business endpoint fails | Healthcheck checks too narrow a condition | Integration checks, logs, database/connectivity |
| `down -v` caused data loss | Flag removes Compose-managed volumes | Restore from backup; enforce policies against destructive commands |
| `--scale` hits port conflict | Replicas compete for the same fixed host port | Avoid scaling stateful/fixed-port services; design reverse proxy/load balancer |
| Compose works locally but fails in CI | Different plugin/Engine version, file paths, env/secrets/context | Record versions, check config, runner permissions, and sources |

### Recording evidence for bug reports

When reporting incidents, prioritize **metadata and status without printing secrets**:

```bash
docker compose version
docker context show
docker compose config -q
docker compose ps -a
docker compose logs --tail 50 web
docker compose port web 8000
```

When you must verify resources, fetch the container ID and read details selectively. Avoid attaching raw `docker inspect`, `docker compose config`, or `.env` files if they contain passwords, tokens, personal paths, or internal data.

## 23. Pre-operation checklist for a Compose project

- **Have you verified the target Docker context/daemon?** Especially on machines with both Desktop and remote Engines.
- **Are Compose CLI/plugin and Engine versions compatible?** Check `docker compose version`, `docker version`.
- **Did you pick a non-conflicting project name?** For CI runners, use `-p` with job/branch identifiers.
- **Are Compose files and interpolation correct?** `docker compose config -q` and inspect resolved config carefully.
- **Which services build, and which pull?** Check Dockerfiles, registry auth, base images, and tags/digests.
- **Are networks and published ports appropriate?** Service names for internal traffic; expose only required host ports.
- **Was the new configuration applied?** `up`/recreate differs from `restart`.
- **Which volumes hold critical data?** Verify names, mounts, backups, and never casually run `down -v`.
- **Do services have sensible healthchecks/readiness?** Do not confuse startup order with business readiness.
- **Are environments/secrets protected?** Never commit tokens or leak sensitive data in logs/inspect.
- **Are unprivileged users and resource limits configured?** Evaluate against runtime needs/capabilities.
- **Did you verify with Engine tools?** `inspect` labels, networks, ports, and mounts.
- **Do you have a rollback plan?** Record image digests, migration/backup plans, and post-recreate checks.
- **Is cleanup scoped to the right project?** Do not prune/delete resources belonging to other projects.

## 24. Self-check questions and exercises

**Q1.** How does `docker compose up -d` interact with Docker Engine? Why do containers keep running after the CLI exits?

**Q2.** Distinguish a Dockerfile, a Compose file, and the Docker Engine API.

**Q3.** How do `docker compose version` and `docker version` answer two different questions?

**Q4.** Can a single Compose service `web` have multiple containers? If so, what can `docker compose ps -q web` return?

**Q5.** Why might `docker ps` show the `web` container while `docker compose ps` run in another directory does not?

**Q6.** Name two Compose labels used to identify containers belonging to a project/service.

**Q7.** Does `docker compose config -q` cause the Engine to create networks/volumes? What does it validate, and what does it not validate?

**Q8.** The lab `.env` defines `APP_MESSAGE`—why must `environment` also be added on the service for Python to receive the variable?

**Q9.** How does `docker compose --env-file ...` differ from `services.web.env_file`?

**Q10.** After `docker compose restart web`, why does a changed `APP_MESSAGE` in `.env` not appear yet?

**Q11.** How does `docker compose run web CMD` differ from `docker compose exec web CMD`? Is port publishing the same?

**Q12.** How do `docker compose stop`, `start`, `up`, and `down` differ?

**Q13.** Why does `docker compose down` typically preserve named volumes while `down -v` can cause data loss?

**Q14.** Container `client` has no `ports`—why can it still call `http://web:8000`?

**Q15.** If a Compose project runs against a remote Docker daemon, is a local laptop bind source `./config` guaranteed to mount?

**Q16.** Does `depends_on.condition: service_healthy` replace retry/backoff in the application?

**Q17.** Why shouldn't you hardcode `container_name` and fixed host ports when scaling multiple replicas?

**Q18.** Why does Compose not automatically turn a single-host Docker Engine into a multi-node HA platform?

**Q19.** Does `docker compose build` automatically deploy the new image into running containers?

**Q20.** Outline a non-destructive workflow to verify that `web`'s environment, ports, network, and volume were applied accurately.

### Suggested answers

1. Compose sends requests through the Engine API; the daemon keeps containers running after the Compose CLI exits.
2. Dockerfile builds an image; a Compose file declares multiple services and resources; the Engine API receives requests to manage runtime objects.
3. The former shows the Compose plugin version; the latter reflects Docker client/server versions.
4. Yes. When scaled, `ps -q web` can print multiple container IDs.
5. `compose ps` filters by the project derived from file, `-p`/`name`/working directory, and context; `docker ps` is daemon-wide.
6. `com.docker.compose.project` and `com.docker.compose.service`.
7. No. `config -q` validates the model; it does not prove images can be pulled, ports are free, or apps are healthy.
8. `.env` is an interpolation source; variables only enter a container when requested by service `environment`/`env_file`/image config.
9. `--env-file` supplies variables for Compose CLI interpolation; service `env_file` supplies the container environment.
10. `restart` does not recreate containers with a new `Config.Env`; use `up`/appropriate recreate.
11. `run` creates a new one-off container and does not publish service ports by default; `exec` runs a command inside an existing container.
12. `stop` preserves containers, `start` only starts created containers, `up` creates/recreates/starts, `down` removes project containers/networks.
13. Named volumes have an independent lifecycle; `down -v` explicitly deletes volumes and their data.
14. Both services share a Docker network and use service-name DNS and the container port; no host port is needed.
15. Not guaranteed. Runtime bind sources live on the daemon host or depend on platform-supported file sharing.
16. No. Healthchecks/dependency ordering primarily address startup readiness; apps still need resilience if dependencies fail later.
17. Fixed names and fixed host ports collide across replicas, causing scaling to fail.
18. Compose CLI lacks an automated multi-node cluster scheduler/reconciler; an appropriate orchestration architecture is required.
19. No. `build` creates the image; applying it requires recreating/starting containers via `up` or another rollout process.
20. Verify project/context; `docker compose config`; `docker compose ps -q`; `docker inspect` Labels/Config.Env/Ports/Networks/Mounts; test endpoints and logs.

## Official references

- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/): application model, services, networks, volumes, and CLI.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): subcommands and global options.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): creating, starting, recreating, and detached mode.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): removal scope for containers/networks/volumes.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): parsing, merging, interpolating, and rendering the model.
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers, `--rm`, default port behavior.
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): running commands inside a running service container.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, `name`, and precedence.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service DNS, default network, and ports.
- [Docker Docs — Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): interpolation and `--env-file`.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): variable precedence entering containers.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): build, image, healthcheck, depends_on, ports, volumes, and labels.
- [Docker Docs — Compose file version and name](https://docs.docker.com/reference/compose-file/version-and-name/): historical `version` and current `name`.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): connecting to local/remote daemons.
- [Docker Docs — Docker Engine API](https://docs.docker.com/reference/api/engine/): API for managing Docker resources.
- [Docker Docs — Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): distinguishing `up`, `run`, and `start`.

**Key takeaway:** `docker compose` is the **Compose CLI/plugin** that reads and resolves the **project/service model**, then instructs **Docker Engine** to create, run, and manage actual containers, networks, and volumes. When debugging, distinguish **desired configuration in YAML**, **applied configuration in Docker Engine**, and **observed service behavior**. Use `config` to verify the model, `up` to apply, `ps/logs` to observe, and `inspect` to verify actual objects; exercise extra caution with `-p`, Docker context, `restart`, and `down -v`.
