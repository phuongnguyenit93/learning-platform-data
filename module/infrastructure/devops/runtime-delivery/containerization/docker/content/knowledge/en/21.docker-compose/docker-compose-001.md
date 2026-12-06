# Compose solves describing and running multi-container applications

## 1. The problem: an application is not just one container

A real-world web service typically has multiple components: a reverse proxy receiving HTTP traffic, an API handling business logic, a database or cache storing state, and sometimes queues, workers, and observability tools. You can create each container using multiple `docker run` commands, but as the number of components grows, this approach quickly becomes hard to maintain:

- New team members do not know which container to run first, which network to attach it to, and which port to use.
- Containers need to find each other by name, but if dynamically assigned IP addresses or the wrong network are used, connections fail.
- Each environment has different ways of passing environment variables, bind mounts, named volumes, and resource limits.
- When stopping, restarting, or updating an image, operators must remember the command sequence and order of operations.
- Infrastructure configuration for running the application needs to be version-controlled alongside source code, rather than relying only on manual instructions.
- Data such as databases must reside in persistent volumes so it is not lost when containers are recreated.

**Docker Compose** solves this with a **declarative model** for multi-service applications. You describe services, images/builds, networks, volumes, ports, environment configurations, and dependency relationships in one or more YAML files. Then `docker compose` uses Docker Engine to create and manage the corresponding objects within the scope of a **project**.

This lesson belongs to the **Docker Compose** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. It connects knowledge of Docker Engine, images, containers, Dockerfiles, BuildKit, networking, and persistent storage with skills for multi-container deployment, resource control, supply-chain security, and operational troubleshooting.

After this lesson, you will be able to:

1. Explain **what problem Compose solves** and its limitations.
2. Distinguish between the **Compose Specification**, the `docker compose` CLI plugin, Docker Engine, and Dockerfile.
3. Understand the `services`, `networks`, `volumes`, `configs`, `secrets` blocks, and project name.
4. Distinguish `build:` from `image:`, service/container from image, and declarative configuration from actual state.
5. Know how service-to-service communication works via internal DNS and distinguish `ports` from `expose`.
6. Understand `depends_on`, healthcheck, restart policy, and why startup order does not replace application readiness.
7. Build an application with three services—**Nginx → Python API → Redis**—from a sample Compose file and Dockerfile.
8. Safely use `docker compose config`, `up`, `ps`, `logs`, `exec`, `run`, `build`, `pull`, `stop`, and `down`.
9. Protect data volumes, secrets, credentials, image/registry sources, and published ports.
10. Diagnose common errors when operating multi-container applications.

## 2. What is Compose and where does it sit in the Docker architecture?

### 2.1 Compose is not a second Docker Engine

Docker Engine (daemon) provides the API to create, run, stop, network, and manage container volumes/images. **Compose is a tool and declarative model sitting on top of the Engine**: it reads YAML, processes the configuration, and instructs the Engine to create the required objects.

```mermaid
flowchart TB
    DEV["Developer / CI"] --> CLI["docker compose CLI"]
    FILE["compose.yaml and additional files"] --> CLI
    CLI --> ENGINE["Docker Engine API"]
    ENGINE --> NET["Project networks"]
    ENGINE --> VOL["Named volumes / bind mounts"]
    ENGINE --> WEB["web service container(s)"]
    ENGINE --> API["api service container(s)"]
    ENGINE --> DB["database/cache service container(s)"]
    DOCKERFILE["Dockerfile + BuildKit"] --> IMAGE["Built image"]
    IMAGE --> ENGINE
    REGISTRY["Image registry"] --> ENGINE
```

When executing `docker compose up`, Compose may perform several tasks: build or pull images if needed, create networks/volumes, create containers, attach networks, pass configurations, and start services. However, **actual containers are still run by Docker Engine**, using the kernel/resource isolation of the underlying environment.

In the modern Docker ecosystem, the standard command is **`docker compose`** (with a space), typically implemented via the Compose CLI plugin. The hyphenated **`docker-compose`** command appears in many older documents and relates to the standalone/legacy Compose version; do not assume the two versions have identical behavior and support.

### 2.2 Compose Specification differs from the execution tool

The **Compose Specification** defines the configuration model for services, networks, volumes, and other components. **Docker Compose** is an implementation that uses that model with the Docker CLI/Engine.

This matters because:

- Support for individual attributes depends on the **Compose version** and runtime environment.
- Some attributes have different meanings or are only supported when using specific orchestration environments.
- You should not treat a YAML file as proof that every option will be enforced by the Engine/kernel across every platform.
- You must verify actual results with `docker compose config` and `docker inspect`, rather than trusting file contents alone.

Modern Compose versions do not require a top-level `version: "3"` or `version: "3.8"` field as seen in many older examples. The `version` field in newer Compose is considered obsolete and informational only; you should usually **omit that field** and write according to the Compose Specification supported by your CLI version.

### 2.3 Appropriate scope of Compose

Compose is especially useful for:

- **Development environments:** starting an API, database, cache, queue, and mock services with a single command.
- **Integration testing:** spinning up the same multi-service topology on a prepared runner.
- **Small applications on a single Docker Engine:** managing a set of services with version-controlled YAML.
- **Bug reproduction:** standardizing the containers, networks, and environment needed to reproduce an incident.
- **Local demos:** handing off a trial configuration to a new team member.
- **Controlled deployments:** using Compose together with CI/CD, secrets, registries, and monitoring systems when requirements fit.

Standalone Compose **does not automatically become a multi-host orchestrator** just because the YAML defines multiple services. It does not replace Docker Swarm, Kubernetes, or schedulers that provide placement, node self-healing, and multi-machine orchestration under their own models. A typical `docker compose up` command works against **a single Docker Engine selected by the Docker context**; that Engine may reside on a remote host.

## 3. From scattered Docker commands to a single declarative definition

### 3.1 Without Compose

Suppose an application needs an API and a cache. A manual workflow might look like:

```bash
docker network create demo-net

docker run -d --name cache \
  --network demo-net \
  redis:7.4-alpine

docker run -d --name api \
  --network demo-net \
  -e CACHE_HOST=cache \
  -p 127.0.0.1:18080:8080 \
  example-api:dev
```

The names/images in this example are illustrative; `example-api:dev` must exist beforehand for the API command to run. Two `docker run` commands create two containers without storing a **centralized description** of topology and configuration. If switching machines or removing containers, the operator must know all parameters to recreate them.

### 3.2 Compose describes the same intent declaratively

```yaml
services:
  cache:
    image: redis:7.4-alpine

  api:
    image: example-api:dev
    environment:
      CACHE_HOST: cache
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      - cache
```

Compose will normally create a **default project network** and attach both services to it. The API can call the name `cache` on the shared network. However, the short-form `depends_on` in this example primarily defines **startup and shutdown order**, not a guarantee that Redis is ready to accept commands; waiting for a healthy state requires a healthcheck and `condition: service_healthy` where supported.

**The biggest value** of Compose is not saving a few lines of commands. It makes **deployment intent** readable, reviewable, version-controlled, and repeatable across team members and environments. In practice, Compose files, Dockerfiles, runtime configuration, and secrets must still be managed with discipline.

### 3.3 Declaring state does not mean the application always reaches the desired state

Compose attempts to create/update objects when you run a command like `up`. However, an API can report `running` while unable to connect to the database; a container can start and then crash; a host can lose power.

Compose is not a continuous monitoring system for all business states. You must distinguish:

- **Declarative configuration:** desired services, images, ports, and volumes.
- **Docker Engine state:** existing containers, running/exited status, networks, and mounts.
- **Application health:** HTTP readiness, DB connectivity, request handling, metrics, and business invariants.
- **Resilience:** restart policies, backup/restore, monitoring, alerting, and deployment procedures.

## 4. Structure of a basic Compose file

A file is typically named `compose.yaml`, `compose.yml`, or explicitly specified via `-f`. A concise example:

```yaml
name: my-app

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend

  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
    environment:
      LOG_LEVEL: info
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  app_data: {}
```

This is a structural example, not a complete production stack. For `worker` to build, the `./worker` directory and Dockerfile must exist and be valid.

### 4.1 Key components

| Component | Meaning | Example |
| --- | --- | --- |
| `name` | Default project name for the Compose model | `my-app` |
| `services` | Application units managed as container(s) | `web`, `api`, `cache` |
| `image` | Image referenced from local store/registry | `nginx:stable-alpine` |
| `build` | How to build an image from context and Dockerfile | `build.context: .` |
| `command` | Overrides the image's default command | `["python", "app.py"]` |
| `entrypoint` | Overrides the entrypoint when needed | An executable compatible with the image |
| `environment` | Environment variables passed into the container | `LOG_LEVEL: info` |
| `ports` | Publishes host → container port | `"127.0.0.1:8080:80"` |
| `expose` | Documents ports for internal connections, not published to host | `"8080"` |
| `networks` | Networks the service joins | `frontend`, `backend` |
| `volumes` on service | Bind mount/named volume attached to container | `app_data:/var/lib/app` |
| Top-level `volumes` | Declares named volumes managed by Compose | `app_data: {}` |
| `healthcheck` | How to check process/service health | CMD or CMD-SHELL with timeout |
| `depends_on` | Dependency relationship during startup/shutdown | `condition: service_healthy` |
| `restart` | Container restart policy supported by Engine | `unless-stopped` |
| `profiles` | Enables optional services by group | `["debug"]` |
| `secrets` / `configs` | Supplies config/sensitive data per deployment capability | File mounted into the service |

**YAML requires consistent indentation.** Use spaces instead of tabs, avoid accidentally placing a service attribute outside `services`, or using the wrong data type for a field.

### 4.2 A service is not synonymous with an image

Two services can use the same image while having different commands, environments, or networks. For example, `api` and `worker` can share the same application image while running two separate commands. Conversely, a service can be scaled to multiple containers within what Compose/Engine supports.

An **image** is a software artifact, a **service** is the intent to run a role in Compose, and a **container** is the runtime entity created by the Engine. When debugging, identify clearly which concept you are referring to.

### 4.3 Project name and resource group isolation

Compose groups objects by **project**. The project name can come from top-level `name`, the `-p` flag, environment variables, or the CLI's default resolution, following the precedence rules of the Compose version in use.

Example:

```bash
docker compose -p checkout-dev config
docker compose -p checkout-dev up -d
docker compose -p checkout-dev ps
```

The commands above must be run inside a valid Compose project. Using `-p checkout-dev` identifies the resource group clearly, which is useful when one machine hosts multiple environments.

Do not assume exact container/network/volume names solely from the directory name. Verify with `docker compose ps`, `docker network ls`, and `docker volume ls`. Avoid using `container_name` unnecessarily: fixed names can cause conflicts across projects and prevent scaling services.

## 5. Networking: service names and internal ports

### 5.1 Compose establishes connectivity via a shared network

In standalone Compose with a standard Docker Engine, services that do not declare `networks` are usually placed on a user-defined default project network, where they can resolve each other by **service name** via Docker DNS.

```mermaid
flowchart LR
    USER["Browser on Docker host"] -->|"127.0.0.1:18080"| WEB["web / Nginx :80"]
    WEB -->|"http://api:8080"| API["api / Python :8080"]
    API -->|"cache:6379"| CACHE["cache / Redis :6379"]
    NET["User-defined Docker network"] -.-> WEB
    NET -.-> API
    NET -.-> CACHE
```

In the diagram, the names `api` and `cache` are resolved **inside the shared network**. There is no need to know the IP Docker assigns to each container; IPs can change upon recreate.

### 5.2 `localhost` inside a container is not another container

If the API runs in one container and Redis in another, a configuration like:

```text
REDIS_HOST=localhost
REDIS_PORT=6379
```

is usually **wrong**: `localhost` on the API side points to the loopback of the API container itself. The appropriate configuration when both services share a network is:

```yaml
environment:
  CACHE_HOST: cache
```

The application uses `cache:6379`, not `127.0.0.1:6379`. DNS name resolution does not guarantee the service is healthy; you need retry/backoff and/or healthcheck/readiness.

### 5.3 `ports` is not `expose`

Example:

```yaml
services:
  api:
    image: example-api:dev
    expose:
      - "8080"
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

- `ports:` creates a published port on the Docker host, e.g., host loopback port 18080 mapped to container `web` port 80.
- `expose:` indicates a port served between services, **without publishing it to the host**.
- On a user-defined bridge, container-to-container connectivity depends on a shared network and an active listener; declaring `expose` **is not a prerequisite** for two containers on the same network to communicate.
- `EXPOSE` in a Dockerfile is also only metadata/intended configuration, and does not publish ports automatically.
- You should **not publish** Redis/databases if only the API needs internal access.

If the Docker CLI is using a **remote Docker context**, the host IP/published port belongs to the host running the **Docker daemon**, not the user's laptop loopback. With a remote host, do not assume `curl 127.0.0.1:18080` on the laptop can reach the remote daemon.

### 5.4 Separating frontend and backend

Compose allows configuring multiple networks:

```yaml
services:
  web:
    image: nginx:stable-alpine
    networks: [frontend, backend]
    ports:
      - "127.0.0.1:18080:80"

  api:
    image: example-api:dev
    networks: [backend]

  cache:
    image: redis:7.4-alpine
    networks: [backend]

networks:
  frontend: {}
  backend:
    internal: true
```

`web` can talk to `api` over `backend`, while `api` and `cache` do not directly publish host ports. `internal: true` aims to restrict outbound connectivity from the network per Docker Engine mechanisms; **it does not replace** authentication, TLS, firewalls, runtime permissions, and Docker host policies. If a container is attached to both `backend` and another network with egress, do not infer that all egress from that container is blocked.

## 6. Data: named volumes, bind mounts, and container lifecycle

### 6.1 Why are volumes needed?

A container's writable filesystem layer is generally not a safe place to keep data that must survive after the container is removed. For important data, you need a **named volume**, bind mount, or storage backend chosen by the application/workflow.

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This example only illustrates PostgreSQL 17 with a data path suitable for this major version. The `./secrets/db_password.txt` file must be created and protected outside source control. It **is not the main Compose lab** of this lesson, and does not include production operations/backup policies.

Characteristics:

- `pg_data` is a Compose-managed named volume, which typically persists when the container is recreated.
- `/var/lib/postgresql/data` is the path inside the PostgreSQL 17 container; do not use a single fixed path for every major version without checking the image.
- `secrets` allows a secret file to be provided to the container in supported deployment modes; local Compose **is not a fully encrypted secret management system on its own**.
- Persistent data requires separate backup/restore testing, ownership, permissions, and disk capacity monitoring.

### 6.2 Bind mounts suit local configuration and source code

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
```

A bind mount maps a file/directory from the **Docker host** filesystem into the container. Docker Desktop has its own filesystem sharing layer for the user's machine; with a remote Engine, bind paths are interpreted on the daemon host according to the deployment mechanism.

Use `read_only: true` for configuration files when the container only needs to read them. Do not bind-mount entire sensitive directories or the Docker socket into a container just for "debugging convenience" unless genuinely necessary.

### 6.3 Which commands can cause data loss?

| Command / action | Typical effect | Notes |
| --- | --- | --- |
| `docker compose stop` | Stops project containers | Does not automatically remove named volumes |
| `docker compose start` | Starts existing containers | Does not recreate all configuration from scratch |
| `docker compose up -d` | Creates/updates and runs services | May recreate containers when image/config changes |
| `docker compose down` | Removes containers and project-managed networks | Keeps named volumes by default, but verify project scope |
| `docker compose down --volumes` | May delete declared named volumes and associated anonymous volumes | **Dangerous for databases and real data** |
| `docker volume rm` / `docker volume prune` | Deletes volumes based on scope and conditions | Do not use as a routine cleanup command on a shared Engine |

**A volume is not a backup.** Data surviving an `up`/`down` cycle does not protect against host loss, accidental deletion, application bugs, or database corruption.

## 7. Startup order, health, and readiness

### 7.1 Short-form `depends_on` solves only part of the problem

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      - cache
  cache:
    image: redis:7.4-alpine
```

This form asks Compose to consider service order and may start `cache` before `api`, but **the cache container running** does not mean Redis has finished initializing and is accepting connections. Race conditions can still occur.

### 7.2 Waiting for a service to become healthy with healthcheck

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example-api:dev
    depends_on:
      cache:
        condition: service_healthy
```

Where Compose supports this condition, `api` will be started after `cache` is **healthy**, rather than merely after the `cache` container is created. However, keep three things in mind:

1. **The healthcheck must measure the right required condition.** Checking an open TCP port does not mean the database is ready to serve business queries.
2. **Readiness at startup does not guarantee health forever.** The API still needs timeouts, retry/backoff, and handling for cache disconnects at runtime.
3. **Do not assume Compose automatically restarts downstream services on every upstream unhealthy event.** `depends_on` does not replace application recovery mechanisms and orchestration workflows.

### 7.3 `service_started`, `service_healthy`, `service_completed_successfully`

In Compose versions that support long syntax, you may encounter:

| Condition | Appropriate meaning |
| --- | --- |
| `service_started` | The dependency service has been started per Compose logic |
| `service_healthy` | The service has a healthcheck and has been reported healthy |
| `service_completed_successfully` | A one-shot job service has completed with a successful exit result |

Use `service_completed_successfully` for setup/migration tasks **only when** the job can be re-run safely (idempotent), is race-free, and was designed as a gate. Never embed migrations inside a healthcheck because probes run periodically.

### 7.4 Restart policy handles process lifecycle, not every application error

```yaml
services:
  api:
    image: example-api:dev
    restart: unless-stopped
```

`restart: unless-stopped` instructs Docker Engine to restart the container according to policy conditions; it **does not fix database schemas, network partitions, misconfigurations, or an application returning HTTP 500 while the process remains running**.

An `unhealthy` container is not automatically restarted by standalone Docker Compose just because its healthcheck fails. Proper monitoring, alerting, retries, and recovery mechanisms outside Compose are needed for more complex behavior.

## 8. Building images with Dockerfile and running with Compose

### 8.1 Clearly separating Dockerfile and Compose

**Dockerfile** defines how to build an image: base image, `COPY`, `RUN`, `USER`, `ENTRYPOINT`/`CMD`. **Compose** defines how to **use images**: service count, environment, networks, ports, volumes, dependencies, and resource options.

```mermaid
flowchart LR
    SRC["App source + Dockerfile"] --> BUILDKIT["Docker build / BuildKit"]
    BUILDKIT --> IMG["Image artifact"]
    IMG --> SERVICE["Compose service api"]
    FILE["compose.yaml"] --> SERVICE
    SERVICE --> ENGINE["Docker Engine runs containers"]
    ENGINE --> NETWORK["Networks / ports"]
    ENGINE --> STORAGE["Volumes / mounts"]
```

A Compose service can use:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: example-api:dev
```

Here, `build` specifies how to create the image, while `image` names/references the image used for the service. Pull/build rules when both are present may depend on `pull_policy`, local image state, CLI commands, and Compose version. To be explicit in the lab, use `docker compose up -d --build` to require building before running.

### 8.2 Production Dockerfiles differ from runtime configuration

Do not store passwords via `ARG`/`ENV` in a Dockerfile or copy `.env` into the image. Runtime values are injected via Compose/secret manager according to policy. Even though Compose helps manage multiple services, image building still requires BuildKit, dependency lockfiles, supported base images, and scanning workflows.

In production, prefer images built and tested in CI, pushed to a registry, **pinned by digest or immutable tag** per policy, and promoted as the exact same artifact across environments. Avoid having each server rebuild different images from source or floating registry tags and assuming every environment runs the same version.

### 8.3 Compose does not automatically guarantee dependency versions

An image name like `nginx:stable-alpine` or `redis:7.4-alpine` is a mutable tag. Listing a tag in a Compose file does not prove that the image bytes at two points in time are identical. In sensitive pipelines, manage digests, release records, SBOM/provenance, vulnerability scanning, and base/dependency update plans.

## 9. Complete hands-on lab: Nginx → Python API → Redis

**Goal:** build a working three-service application with one public port on loopback, one backend network, service discovery via DNS, healthchecks, and startup dependencies. Use only the Python standard library so the API does not need to download package dependencies from PyPI during build.

**Prerequisites:** working Docker Engine with Linux containers and the Compose CLI plugin, ability to pull `nginx:stable-alpine`, `python:3.13-slim-bookworm`, and `redis:7.4-alpine`, and sufficient lab resources. This guide does not execute these containers on your system. Only run this in an **isolated lab directory**; never run `docker compose down` in a repository containing real workloads.

### 9.1 Directory structure

```text
compose-multi-001/
├── compose.yaml
├── Dockerfile
├── app.py
├── nginx.conf
└── .dockerignore
```

The project name is declared in YAML to avoid depending on the directory name. Ensure the project name and host port 18080 are not already in use by another system.

### 9.2 Create the Python HTTP application

Create `app.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import socket


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    # Redis RESP: PING. Suitable only for a lab Redis without authentication enabled.
    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2.0) as conn:
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        reply = conn.recv(64)
    return reply.startswith(b"+PONG")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status, body = 200, b"alive\n"
        elif self.path in ("/ready", "/"):
            try:
                ready = redis_ping()
            except (OSError, ValueError):
                ready = False
            status = 200 if ready else 503
            body = b"api and cache ready\n" if ready else b"cache unavailable\n"
        else:
            status, body = 404, b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Meaning:

- The API listens on `0.0.0.0:8080` **inside the container** so the `web` service on the same network can connect.
- `GET /health` is a basic HTTP process check that does not require Redis.
- `GET /ready` and `GET /` attempt a `PING` to Redis by the name `cache` and return HTTP 503 when unable to connect.
- Using raw Redis RESP directly is a **network-protocol learning shortcut** for this demo; real projects require a proper Redis client, authentication/TLS, timeouts, and pooling.
- `HTTPServer` here is a simple single-process server, **not a production web server**. Do not use it as a template for production deployments under real load.

### 9.3 Dockerfile for the Python API

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

The image does not contain Redis server or Nginx. It only runs the API. Using a non-root UID/GID reduces privileges, while network, dependencies, healthcheck, and host port configurations live in Compose. For production, control digests, base image updates, and vulnerability scanning.

### 9.4 Nginx reverse proxy to API via service DNS name

Create `nginx.conf`:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Nginx calls `api:8080` over the shared Compose network. `api` is a **service name**, not a fixed IP. If the API container is recreated, its IP may change; production reverse proxy configurations need to consider DNS refresh/reload and upstream-change behavior. For this simple Compose demo, restarting `web` when needed is enough to explore that behavior.

### 9.5 Compose file connecting the three services

Create `compose.yaml`:

```yaml
name: compose-multi-001

services:
  cache:
    image: redis:7.4-alpine
    # Redis holds only ephemeral data in this lab; do not use this configuration for a real DB.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

  api:
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - backend

  web:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
    networks:
      - frontend
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

How the configuration implements the exact intent:

| Service | Image or build | Role | Network | Host port |
| --- | --- | --- | --- | --- |
| `cache` | `redis:7.4-alpine` | Receives `PING` from API | `backend` | **Not published** |
| `api` | Built from `Dockerfile` | HTTP API, calls Redis by name | `backend` | **Not published** |
| `web` | `nginx:stable-alpine` | HTTP reverse proxy | `frontend` and `backend` | `127.0.0.1:18080` only |

**Technical warning:** Redis in this lab **has no password/TLS enabled and disables persistence** via `--save "" --appendonly no`; use it only inside a lab network, and never adopt this configuration as-is for a production database or public cache. There is no volume persisting Redis because this lesson focuses on Compose topology and lifecycle. If persistent data is needed, you must separately design volumes, AOF/snapshots, backups, and authentication.

### 9.6 .dockerignore

Create `.dockerignore`:

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
```

Purpose: prevent unrelated or sensitive files from entering the build context. Even though the Dockerfile only runs `COPY app.py`, excluding extra files reduces the risk of accidentally including data in the future when the Dockerfile changes. **Do not treat `.dockerignore` as an absolute secret management mechanism:** do not store secrets in the build context or source control in the first place.

### 9.7 Validate configuration before running

In the `compose-multi-001` directory:

```bash
docker version
docker compose version
docker context show
docker compose config
docker compose config --services
```

- `docker compose config` normalizes/merges the configuration and catches many syntax/reference errors.
- `docker compose config --services` lists the service names: `api`, `cache`, `web`.
- `docker context show` shows the target Engine. If it is a remote Engine, the `./nginx.conf` bind mount and loopback published port may not behave as you expect; this lab assumes a **local Docker Engine** or an environment with appropriate file sharing configured.
- Some configurations contain secret values via environment interpolation; **do not send `docker compose config` output containing sensitive information to public logs**.

Before running, confirm port 18080 is unused and no other project named `compose-multi-001` exists on the same Engine.

### 9.8 Build and start the entire application

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50
```

Expected outcome when images are pulled/built successfully:

1. Compose creates the project's `frontend` and `backend` networks.
2. The `cache` container runs and the Redis healthcheck returns success.
3. The `api` container is created/started; the `/ready` healthcheck receives a response from Redis.
4. `web`/Nginx starts after `api` is determined to be healthy.
5. `docker compose ps` shows the services in the appropriate running state.

`up -d` runs in detached mode. It **does not prove HTTP is working by itself**; further checks are required. If the registry/network is unavailable or the build fails, inspect the logs and specific errors rather than assuming the states above occurred.

### 9.9 Verify communication hop-by-hop

On the host running the local Docker Engine:

```bash
curl http://127.0.0.1:18080/
curl http://127.0.0.1:18080/health
curl http://127.0.0.1:18080/ready
```

Expected responses when all services are healthy:

```text
api and cache ready
alive
api and cache ready
```

The three lines above correspond to **three separate requests** and represent only the expected output from the sample source code.

Check Redis from the `cache` container:

```bash
docker compose exec cache redis-cli ping
```

Expected output: `PONG`.

Check DNS from the `api` container using Python already present in the image:

```bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
```

The displayed IP belongs to the `backend` network and may change after recreate. Do not copy this IP into production configuration files.

### 9.10 Observe networks and service health

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker compose logs --tail=100 web
docker network ls
```

You can use `docker compose ps -a` to see stopped services, and `docker compose logs -f --tail=50` to follow logs when needed.

If the API reports `cache unavailable`, check from the API: whether the name `cache` resolves, whether TCP 6379 is reachable, whether Redis is healthy, or whether another network setting caused `api` and `cache` to no longer share a network.

### 9.11 Controlled fault test: cache stops

In your **isolated lab**:

```bash
docker compose stop cache
docker compose logs --tail=30 api
```

The running API may continue running; `/ready` or `/` requests will return HTTP 503 when unable to reach Redis. The API healthcheck may transition to `unhealthy`. This demonstrates that **`depends_on` only manages conditions when Compose creates/starts services where supported, and does not automatically keep every dependent service healthy forever**.

Restart `cache`:

```bash
docker compose start cache
docker compose ps
```

Once Redis is ready, API requests can recover. Depending on timing, healthcheck, and application policy, restarting a service does not mean all in-flight requests automatically complete. Perform this experiment only in a learning environment.

### 9.12 Safely clean up lab resources

```bash
docker compose down
```

This command removes containers and Compose-managed networks in the project; do not use `--volumes` on stateful projects without understanding the impact. The main lab has no named volume, so no separate data deletion is needed. If the project name collides with another workload, `down` may affect that workload; check `docker compose ps` first.

Do not run `docker system prune`, `docker image prune -a`, or delete shared images/volumes just to finish this lab.

## 10. Typical lifecycle of a Compose project

### 10.1 Key commands

| Command | Role | Key points |
| --- | --- | --- |
| `docker compose config` | Displays/validates the final configuration | Does not run containers; may expose sensitive values from interpolation |
| `docker compose up -d` | Creates/updates and runs services | May recreate when config or image changes |
| `docker compose up -d --build` | Requests build before running per config | Does not guarantee external Internet packages are the latest |
| `docker compose build` | Builds services with a `build` config | Does not automatically run containers after build |
| `docker compose pull` | Pulls referenced images from registry per options | Does not replace digest/supply-chain checks |
| `docker compose ps` | Lists project containers | `running` does not mean ready |
| `docker compose logs -f` | Views service logs | Depends on the app writing to stdout/stderr |
| `docker compose exec SERVICE CMD` | Runs a command inside an already-running container | May fail if service is not running or out of resources |
| `docker compose run SERVICE CMD` | Creates a one-off container for the service | **Does not publish service ports by default** unless requested |
| `docker compose stop` | Stops containers, keeping objects for `start` | Not the same as tearing down the whole project |
| `docker compose start` | Starts previously created containers | Does not automatically apply all YAML changes |
| `docker compose restart` | Restarts existing containers | Does not automatically apply image/environment/config changes |
| `docker compose down` | Removes project-managed resources within scope | Normally preserves named volumes |
| `docker compose down --volumes` | Also removes volumes within supported scope | Risks deleting persistent data |

### 10.2 `up` vs `start` and `restart`

- `up` is the standard command to **apply the declarative model**, which may create/recreate containers.
- `start` only starts existing containers that were already created.
- `restart` restarts existing service containers; it **does not replace `up`** when you have changed an image, environment, mount, or many configuration attributes.
- When changing a Dockerfile/source in development, you can use `up -d --build` to build a new image and apply it.
- When deploying to production, prefer a pipeline with versioned/digested images, testing, and approvals before rollout.

### 10.3 `exec` vs `run`

Example:

```bash
docker compose exec api python -c "print('hello from running api')"
docker compose run --rm api python -c "print('one-off container')"
```

`exec` uses the **running API container**. `run` creates a **new container for a one-off task** using the appropriate service configuration, rather than entering the running API container. It can join networks, mounts, and environment, but its lifecycle and port publishing differ.

By default, `docker compose run` **does not publish service ports**, unless supported options like `--service-ports` or `-p` are used. For migrations/tooling, consider concurrency, dependencies, and the risk of running the same command multiple times.

## 11. Environment variables, interpolation, and multiple environments

### 11.1 Two types of variables easily confused

1. **Variables for substitution in Compose YAML (interpolation):** the Compose CLI reads from the shell environment, `.env` file, and supported sources per precedence rules.
2. **Container environment:** variables that actually enter the process inside the container, usually declared via `environment` or `env_file`.

A value present in `.env` **does not automatically enter every container** unless you declare it for the service appropriately.

Example:

```yaml
services:
  api:
    image: example-api:dev
    environment:
      APP_MODE: "development"
      HTTP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
```

If you want to use Compose interpolation:

```yaml
services:
  api:
    image: example-api:dev
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-18080}:8080"
```

In the second example, `${HOST_HTTP_PORT:-18080}` is a Compose expression using the `HOST_HTTP_PORT` variable, defaulting to `18080` when unset. In the actual Markdown file, that expression uses the `$` symbol as official Compose syntax.

### 11.2 Do not treat `.env` as an encrypted secret store

`.env` can be convenient for configuring non-sensitive development parameters, but this text file **is not encrypted just because its name starts with a dot**. Passwords and tokens should not be committed to Git or printed to pipeline logs.

You can use secrets files, a secret manager, cloud authentication mechanisms, or appropriate Docker/Compose secrets. In local Compose, mounting secrets from files still requires **protecting the source files and host permissions**.

### 11.3 Override files and merge order

To separate dev/prod configs or add tooling services:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Compose merges configurations according to Compose Specification rules; some mappings are overridden, while some lists follow specific merge strategies. Do not assume every list simply appends or that every value in a later file replaces the entire block.

**Always inspect `docker compose config` before applying**: an accidental `ports:` override could expose Redis/databases to the host or change a production volume path.

### 11.4 Profiles to run optional services only

```yaml
services:
  api:
    image: example-api:dev

  debug:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    profiles:
      - debug
```

Where Compose supports it, a service tagged with `profiles` typically does not start with the default service set when the profile is inactive. You can run:

```bash
docker compose --profile debug up -d
```

Use profiles for testing environments, debuggers, admin tools, or auxiliary jobs. Do not treat them as a security boundary: when a profile is enabled, its containers and declared mounts/credentials still have real effects.

## 12. Compose in CI/CD: building, testing, and controlled releases

### 12.1 Local development differs from production release

In dev, `docker compose up -d --build` can be very convenient. In production, however, rebuilding from source directly on the server carries risks:

- Base image tags or dependency versions change unexpectedly.
- The same commit yields different outputs due to build args, platform, or toolchain differences.
- There is no proof the image was tested/scanned.
- You lose certainty about the exact running digest.
- Build-time secrets are improperly leaked into metadata/logs/cache.

A solid pipeline typically:

1. Builds the application with Dockerfile/BuildKit from an approved source revision.
2. Runs unit/integration tests and security checks.
3. Produces the image, records the digest, and generates SBOM/provenance/attestation per policy.
4. Pushes the image to a controlled registry.
5. Deploys via Compose using the **approved image version/digest**.
6. Observes, verifies health/readiness, and rolls back by digest when needed.

### 12.2 Compose can support integration tests

A test job can use Compose to run databases/caches and test services in an ephemeral environment. Example flow:

```mermaid
flowchart LR
    SRC["Commit"] --> BUILD["Build image for API"]
    BUILD --> TESTENV["Compose starts API + Redis + DB/test dependencies"]
    TESTENV --> TESTS["Integration tests"]
    TESTS --> GATE{"Passed?"}
    GATE -->|"No"| FAIL["Keep logs / block release"]
    GATE -->|"Yes"| PUBLISH["Push/promote tested image"]
    PUBLISH --> DEPLOY["Compose deploy in authorized environment"]
```

CI must include cleanup scoped to the right project/name to avoid port or volume collisions between parallel jobs. Do not use a production database or shared mutable state in integration tests just because Compose makes connecting easy.

### 12.3 Compose does not replace an orchestrator

If your requirements include:

- Container placement across multiple hosts via a scheduler.
- High availability when a node fails completely.
- Multi-node rolling rollouts/rollbacks.
- Cluster-level metric-based autoscaling.
- Cross-node service discovery and networking via a control plane.
- Multi-tenant secrets/config/quota management at scale.

then you should evaluate Docker Swarm, Kubernetes, or an appropriate orchestration platform. Compose remains useful for local dev/test or small deployments, but **a file with three services does not provide an HA cluster**.

## 13. Security and resource limits in Compose applications

### 13.1 Common risks

- **Overly broad port publishing:** `"8080:8080"` may bind on multiple interfaces depending on defaults; if public access is not desired, use an appropriate host IP, firewall, and reverse proxy.
- **Containers running as root:** do not run as root if the workload does not need it; control UID/GID and filesystem permissions.
- **Mounting the Docker socket:** `/var/run/docker.sock` grants privileged operations on Docker Engine according to socket permissions—it is not a harmless mount.
- **Secrets in environment/logs:** avoid hardcoding passwords/tokens in Compose YAML, source code, build args, and CI logs.
- **Image version drift:** tags can be updated; control digests, registry trust, scanning, and attestations.
- **Overly broad mounts:** binding whole-home or the host root filesystem into a container increases data exposure risks.
- **Database services publishing ports directly:** if internal-only, do not publish; still enforce authentication.
- **No backups:** named volumes survive container recreate but can still be lost or corrupted.

### 13.2 Example additional resource limits

```yaml
services:
  api:
    image: example-api:dev
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 128
    init: true
    restart: unless-stopped
```

These attributes may be supported by Linux Compose/Engine depending on version and backend. Understand that:

- `cpus` limits average CPU share via the appropriate cgroup mechanism.
- `mem_limit` sets a memory cap, which can trigger OOM if configured too low.
- `pids_limit` caps the number of Linux tasks, including threads in the container cgroup where applicable.
- `init: true` helps forward signals and reap some child processes; it does not fix process leaks on its own.
- `restart` does not fix application bugs or `unhealthy` conditions.

Do not copy these numbers into production without measuring peak CPU, RAM, threads, and workload. Not all Docker Desktop/rootless/Windows environments offer identical cgroup isolation capabilities.

### 13.3 Runtime privilege configuration

Consider attributes such as:

```yaml
services:
  worker:
    image: example-worker:dev
    user: "65532:65532"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

This is a **hardening template that must be tuned to the application and runtime**, not a universal config for every image. Only set `read_only` when the application does not need to write to the root filesystem outside granted mounts; cache/upload/log directories must have suitable writable targets. `cap_drop: [ALL]` may break specialized programs that require capabilities.

### 13.4 Configs, secrets, and release policies

Compose models `configs` and `secrets`, but delivery, permission guarantees, encryption, limits, and lifecycles vary across local Compose, Swarm, and other backends.

To reduce risk:

- Do not commit secret files or sensitive backups.
- Set least-privilege permissions on host files containing secrets.
- Avoid putting credentials in container environment variables when better options exist.
- Separate production, staging, and development accounts.
- Retain audit logs of who ran stack-modifying commands.
- Protect registries/tags, use digests, and verify images before deploy.

## 14. Observing and troubleshooting Compose

### 14.1 Basic diagnostic command sequence

When a service is unreachable:

```bash
docker context show
docker compose version
docker compose config
docker compose ps -a
docker compose logs --tail=100
docker network ls
docker volume ls
```

Then work from immediate causes to deeper ones:

1. **Is the YAML valid?** `docker compose config`.
2. **Are the project and Engine right?** `docker context show`, `docker compose ls`.
3. **Are the service containers created/running?** `docker compose ps -a`.
4. **Did the application start?** `docker compose logs SERVICE` and exit code.
5. **Are DNS/networks right?** Service-to-service on a shared network, using the right name and port.
6. **Are published ports right?** Host port/container port and bind address.
7. **Are dependencies ready?** Healthcheck, timeouts, readiness, and retry logic.
8. **Are data/permissions right?** Named volumes, bind mounts, UID/GID, and secret files.
9. **Are resources sufficient?** CPU/RAM/PIDs, OOM, disk space, and registry network.
10. **Are image/config versions right?** Build output, image digest, override files, and project name.

### 14.2 Common scenarios

| Symptom | Common cause | Verification or remediation |
| --- | --- | --- |
| `docker compose` not recognized | Compose CLI plugin missing or not detected | `docker compose version`, install compatible tooling |
| `services must be a mapping` or YAML error | Indentation, tabs, invalid key type | `docker compose config` and inspect error location |
| Container running but unreachable from browser | Missing `ports`, app binds localhost in container, remote Engine | `docker compose ps`, listener, and host IP binding |
| API cannot reach database via `localhost` | Loopback belongs to the API container | Use service name on shared network |
| `api` cannot resolve `cache` | Services not on a shared network, wrong alias or name | `docker compose config`, network inspect, DNS test from API |
| API starts before DB is ready | Short-form `depends_on` does not ensure readiness | Add healthcheck and retry/backoff |
| Service `running` but HTTP 503 | App not ready, downstream failing | Check `/ready`, logs, and dependencies |
| `port is already allocated` | Host port occupied by another service | Choose a different host port; do not forcibly stop other workloads |
| Nginx reports unable to resolve `api` | Not on same network, service does not exist, or DNS/recreate | Check topology and DNS refresh behavior |
| Bind mount shows empty/wrong file | Relative path, remote Engine, wrong host file | Check `docker context show`, `compose config`, source path |
| `docker compose down` yet DB still has data | Named volume was preserved | Expected typical behavior; backups are still required |
| `docker compose down --volumes` wiped DB | Volumes deleted within scope | Restore from backup; prevent destructive commands |
| Edited Dockerfile yet container runs old version | Not rebuilt/recreated | Use `up -d --build` in dev or deploy new image digest |
| `docker compose restart` does not apply new env | Restart does not recreate service config | Use `up -d` to apply configuration |
| `docker compose exec` fails | Container not running, image lacks shell/tool, or PID exhaustion | `ps -a`, logs, host-side inspect/top |
| Test service still running unexpectedly | Profile or multiple files active | `docker compose config --services`, profiles, and overrides |
| Two projects both set `container_name` | Engine-wide name collision | Remove `container_name` if unnecessary; use project names |
| Scaling service hits port error | Replicas attempt to publish the same fixed host port | Do not bind fixed host ports per replica; use gateway/load balancer |
| One CI job deletes another CI job's containers | Shared project name/Engine without isolation | Use a unique project name per job |
| `docker compose pull` fails authentication | Missing registry credentials or repo permissions | Verify registry, token scope, and network |
| Container `OOMKilled` | Memory limit too low or memory leak | `docker inspect`/`docker stats` and metrics |
| Unhealthy container does not auto-restart | Healthcheck does not imply auto-restart | Design separate remediation/app retry/monitoring |

### 14.3 Do not jump to conclusions from a single signal

`docker compose ps` showing `Up` only indicates the process/container is alive according to the Engine. It does not guarantee HTTP routes, DB transactions, or queue processing are working properly.

Conversely, `docker compose logs` showing a transient connection error at startup is not enough to conclude the service is still broken; check the latest status, healthcheck, test requests, and metrics.

### 14.4 Monitoring after applying changes

A sensible sequence:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --since=5m --tail=100
```

`--since=5m` is a time-based log filter supported by the Docker Compose CLI in many versions; verify with `docker compose logs --help` if needed. Always verify the target project and any changes that could impact data.

## 15. Misconceptions to avoid

### 15.1 "One Compose file equals one container"

False. A Compose file can declare multiple services; each service maps to one or more containers. A project also has networks, volumes, secrets/configs, and metadata. Docker Compose reads an **application model**, not just a single `docker run` configuration.

### 15.2 "Having `depends_on` means the database is definitely ready"

False. Short form does not wait for readiness. Long form with `service_healthy` gates startup but does not replace application timeouts/retries or handle downstream failures later on.

### 15.3 "Having `expose` opens a port on the host"

False. `expose` does not publish. Only `ports` creates a host-to-container port mapping per supported driver/platform.

### 15.4 "Editing YAML and running `restart` picks up every change"

False. `restart` does not rebuild images or recreate containers with new configs. Use `up`/appropriate deploy workflows and verify state afterward.

### 15.5 "`down` always deletes the database"

False for typical named volumes, because `down` preserves named volumes by default; however, `down --volumes` can delete data. Do not rely on volume persistence as a backup mechanism.

### 15.6 "Compose automatically turns three services into high availability"

False. On a single Engine, if the host loses power or a disk fails, multiple services are impacted together. Scaling multiple replicas on the same host does not replace multi-node HA design.

### 15.7 "Because `.env` is at the root, every service gets those variables"

Generally untrue. `.env` can provide interpolation, while container environments are set via service attributes and mechanisms. Check `docker compose config` and `docker inspect` when needed.

### 15.8 "Having a healthcheck automatically replaces unhealthy containers"

Not by default in standalone Compose. Healthchecks report status for observation and serve as startup conditions where supported; recovery must be designed separately.

## 16. Extension exercises from the lab application

After completing **Nginx → API → Redis**, perform the following controlled modifications **in an isolated lab directory**:

1. **Remove host port:** delete `ports` from `web` and run `docker compose up -d`. Explain why the host can no longer access `127.0.0.1:18080`, yet `api` and `cache` can still communicate on `backend`.
2. **Wrong service DNS:** change `CACHE_HOST` from `cache` to a nonexistent name; inspect `/ready` and logs, then restore. Do not hardcode an IP instead.
3. **Break healthcheck:** intentionally change the API healthcheck path to `/does-not-exist`; observe `unhealthy` and its effect on `depends_on` during create/recreate. Then fix it.
4. **Remove health dependency:** replace `condition: service_healthy` with short form and test a fresh startup. Observe why races sometimes occur, without treating one successful run as proof there is no race.
5. **Add network:** create a utility service attached only to `frontend`; explain why it cannot use the name `cache` on `backend` without a shared endpoint.
6. **Inspect logs:** use `docker compose logs --tail=30 api` and `docker compose exec api ...` to correlate logs/processes and state.
7. **Compare build/restart:** change the Python API's response message, run `docker compose restart api`, and compare with `docker compose up -d --build`. Analyze why `restart` does not update source baked into the image.
8. **Create an override:** write `compose.dev.yaml` to increase logging or change the host port; inspect `docker compose -f compose.yaml -f compose.dev.yaml config` before running.
9. **Add Redis persistence:** only once you understand Redis AOF/RDB, add a named volume, design retention/backup, and analyze the data-persistence differences from the current lab cache.
10. **Security sign-off:** list which services have host ports, the API runtime user, image tags, and what must be added before production deployment.

For each exercise, document **goal, change, observation commands, result, root cause, and recovery steps**. Never use these exercises directly against a project serving real users.

## 17. Checklist for operating a Compose application

### Before running

- [ ] Verified the Docker Engine context and Compose plugin version.
- [ ] `compose.yaml` is version-controlled and contains no credentials.
- [ ] Ran `docker compose config`; no missing interpolated values or unintended overrides.
- [ ] Distinct project name, avoiding network/container/volume conflicts with other environments.
- [ ] Each service uses an image from a trusted source, scanned and locked by version/digest per policy.
- [ ] Only necessary ports are published, with host IP binding/firewalls checked.
- [ ] Internal services share the right networks; DNS uses service names instead of container IPs.
- [ ] Dependencies have healthchecks/readiness and the application implements retry/backoff.
- [ ] Persistent data uses suitable named volumes/backends, with backup and restore drills.
- [ ] Bind mounts/secret files exist, have proper permissions, and do not expose leaked data.
- [ ] CPU, memory, and PID limits are set where required and sized against expected load.
- [ ] Rollback plan, service logs, metrics, and alerting are in place.

### During deployment and monitoring

- [ ] `docker compose ps` shows containers created/running as expected.
- [ ] Healthchecks pass, not just running status.
- [ ] HTTP/DNS/TCP tested hop-by-hop and via appropriate host access paths.
- [ ] Image IDs/digests match approved builds.
- [ ] Service accounts/users and mounts have no excess privileges.
- [ ] Data in volumes survives controlled container recreates.
- [ ] No connection errors, OOMs, process exhaustion, or disk pressure.
- [ ] Recorded operator/timestamp/deployment changes and smoke test results.

### When stopping or tearing down an environment

- [ ] Verified the right project and Engine, especially on shared machines.
- [ ] Understood the difference between `stop`, `down`, and `down --volumes`.
- [ ] Not deleting production named volumes or registry images outside the plan.
- [ ] Captured logs/evidence before teardown if investigating an incident.
- [ ] Do not run `docker system prune` to clean up one project without checking impact.
- [ ] Backups/secrets/artifacts existing outside Compose are managed separately.

## 18. Self-check questions

1. **What difficulty does Docker Compose solve for multi-container apps?** Centralized description of services, networks, volumes, ports, config, and lifecycle; one command creates/updates the entire project.
2. **Does Compose replace Docker Engine?** No. It reads the model and calls the Docker Engine API; the Engine still runs the containers.
3. **How do Dockerfile and Compose differ?** Dockerfile builds an image; Compose declares how multiple services use images and runtime resources.
4. **Does a Compose service always map to a single container?** No; a service can be scaled within Compose/Engine capabilities.
5. **What is `services`?** The set of definitions for runtime roles in the application such as web, API, cache, worker, or database.
6. **Does Compose require `version: "3.8"` in every modern file?** No; this field is obsolete in modern Compose.
7. **How can Compose enable services to communicate?** Via a shared Docker network and appropriate service-name/alias DNS.
8. **Why shouldn't the API use `localhost` to connect to a cache in another container?** Because the API's `localhost` points to the API container itself.
9. **Is `ports` the same as `expose`?** No; `ports` publishes to the host, `expose` does not.
10. **Do two services on the same network need to publish ports to talk to each other?** Usually no; they use internal container ports.
11. **If using a remote Docker context, which machine does a `127.0.0.1` published port belong to?** The host running the Docker daemon, not automatically the laptop running the CLI.
12. **Does short-form `depends_on` wait for a database to be ready?** No; proper healthchecks/conditions are needed and the app must still retry.
13. **Does `service_healthy` solve all downstream runtime errors?** No; it is a startup condition within supported scope.
14. **Does `restart: unless-stopped` fix business logic bugs?** No; it is a process/container restart policy.
15. **If you edit a Dockerfile and run `docker compose restart`, does it rebuild the image?** No; you must build and apply the image via `up`/an appropriate workflow.
16. **How does `docker compose run` differ from `exec`?** `run` creates a new one-off container; `exec` runs a command inside an existing running container.
17. **Does `docker compose down` always delete named volumes?** Not by default; adding `--volumes` introduces the risk of deleting them.
18. **Is a named volume automatically a backup?** No; data can still be lost with the host/volume or by accidental deletion.
19. **What is `.env` for, and does it automatically encrypt secrets?** It typically supports interpolation/config, not an encrypted secret vault.
20. **Why run `docker compose config` before `up`?** To catch syntax errors and inspect merged/overridden configuration.
21. **Which services are profiles suitable for?** Debuggers, admin tools, optional test dependencies; not an authorization mechanism.
22. **Do changes to `pids_limit` or `mem_limit` need verification after applying?** Yes; verify via `config`, recreate when needed, and inspect runtime state.
23. **Does Compose orchestrate multiple Docker hosts like Kubernetes?** Not in the standalone `docker compose up` model.
24. **To ensure production runs the exact tested image, what should you do?** Build/test/scan in CI, record the digest, and deploy/promote that exact artifact.
25. **Why does a `running` container not mean the application is ready?** The process may not have opened its listener, connected to the DB, or may still be returning errors.
26. **Why should the lab Redis not be used as-is in production?** Redis has no authentication/TLS enabled and disables persistence; it only illustrates network topology.
27. **If `web` cannot resolve `api`, what should you check?** Service name, project, shared network, container status, and Docker DNS.
28. **If an app needs long-term data storage, what is needed beyond Compose YAML?** Suitable volumes/backends, backup/restore drills, secrets, permissions, and operational procedures.

**Remember:** Docker Compose turns a scattered set of `docker run` commands into a **reproducible declarative multi-service model**, connecting Dockerfiles/images with networks, volumes, ports, environment, healthchecks, and project lifecycle. Compose's value lies in **consistency, reviewability, and organized operations**. Always distinguish running from ready, internal from published ports, volumes from backups, YAML from actual state, and standalone Compose from multi-node orchestration systems. Measure, test, and protect real services before deploying.
