# Multi-Environment Management

## Managing Project Names, Ports, and Data to Avoid Overlap

When developing a multi-container application, a team often wants to run **dev** and **qa** simultaneously on one Docker host. Both environments may share the same Dockerfile and **compose.yaml** file, yet need to run with separate containers, networks, host ports, and data. If only the environment name in the **APP_ENV** variable is changed, multiple risks remain:

- Both Compose commands accidentally use **the same project name**, so qa's **up** command can update/recreate containers serving dev.
- Two different project names, yet both APIs publish **127.0.0.1:8080**, leading to a **port is already allocated** error.
- Two Redis instances have separate containers but attach **an external volume**, a volume with a **fixed name**, or **the same host bind mount**, causing data to mix.
- Projects have separate internal networks, yet the APIs still point to **the same external database outside Docker**, sharing a bucket or credentials.
- A CI job forgets **-p** or uses a fixed name, and its cleanup command accidentally deletes containers and volumes of another job.

This lesson belongs to the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module covers declaring and operating multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data; the goal is to build reproducible development/integration-testing stacks and troubleshoot issues. The content focuses on **three non-interchangeable boundaries: project name, host port, and data**.

> **Principle:** Compose project name helps separate Compose-managed resources, but **does not automatically assign different host ports**, does not separate **bind/external volumes**, and does not replace access control. Each environment must be identified, verified, and cleaned up using a consistent configuration tuple.

### 1. Objectives

After this lesson, you can:

1. Explain how project name affects containers, default networks, volume names, and resource labels.
2. Determine the precedence of **-p/--project-name**, **COMPOSE_PROJECT_NAME**, top-level **name**, and the default directory name.
3. Use a single **compose.yaml** for two independent projects **env-dev** and **env-qa**.
4. Configure host ports **18081/18082** via **--env-file** instead of duplicating the entire topology.
5. Distinguish **--env-file** used during Compose interpolation from **services.*.env_file** passing variables to container processes.
6. Demonstrate two APIs using the same container port **8000** and two Redis instances using the same container port **6379** while running in parallel.
7. Verify independent volumes, networks, and Redis data using **docker compose ps**, **exec**, **network ls**, and **volume ls**.
8. Explain why fixed names, external resources, and bind mounts can break project isolation.
9. Verify Docker context, project, host port, volume, and database endpoint before migrations/backups/restores.
10. Organize parallel CI to avoid resource collisions and clean up environments within the proper scope.

### 2. Three Isolation Layers That Must Be Checked Separately

| Layer | Typical mechanism | Does project name help separate? | Weak point |
|---|---|---|---|
| **Compose-managed containers/networks/volumes** | **-p env-dev**, **-p env-qa** | Yes, if no shared resource names are set | Fixed/external names can bypass namespaces |
| **Published host port** | 127.0.0.1:18081, 127.0.0.1:18082 | **No** | Port/IP/protocol belong to the shared host |
| **Data in named volume** | `cache_data` left for Compose to name | Yes, if the volume belongs to the project | Reusing the same project preserves existing data |
| **Host bind mount** | `./data:/data` | **No** | Two projects with the same cwd can point to the same directory |
| **External volume/network** | `external: true`, `name: shared_resource` | **No** | Resource is shared intentionally or accidentally |
| **Image tag** | `company/api:latest` | Not guaranteed | Image tags are shared on the Docker daemon |
| **Cloud database/Redis, bucket, queue** | `DATABASE_URL`, cloud endpoint | **No** | Endpoints/credentials may be identical |
| **Secrets and Docker Engine permissions** | Secret files, daemon permissions | **Not a security boundary** | Processes/runners have broader permissions than the project |

A correct project name is a necessary condition, **not the entire isolation plan**.

### 3. What Is a Compose Project Name?

A simple file:

~~~yaml
services:
  api:
    build: ./api
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

When running:

~~~bash
docker compose -p env-dev -f compose.yaml up -d
~~~

Compose typically names resources by project, for example:

~~~text
env-dev-api-1
env-dev-cache-1
env-dev_default
env-dev_cache_data
~~~

The same configuration with **-p env-qa** creates a different group:

~~~text
env-qa-api-1
env-qa-cache-1
env-qa_default
env-qa_cache_data
~~~

Container naming formats may vary across versions; **project labels** and **docker compose -p ... ps** output are the primary source of verification. Without customizing **volumes.cache_data.name** or **external**, the default Docker volume name is project-prefixed.

A per-project default network lets each API use the hostname **cache** to reach **its own project's** Redis; no IP hardcoding is needed. Project name does not create a new Docker daemon: host CPU/RAM, Docker Engine, and host-published resources can still be shared.

### 4. Determining Project Name: Which Source Takes Precedence?

Normally, Compose determines the project name in this order:

1. **-p** or **--project-name** on the CLI.
2. The **COMPOSE_PROJECT_NAME** variable.
3. The top-level **name** field in the effective Compose model.
4. The project/working directory name according to file selection rules.

Example:

~~~bash
docker compose -p env-dev -f compose.yaml up -d
~~~

Or environment variable in a POSIX shell:

~~~bash
COMPOSE_PROJECT_NAME=env-qa docker compose -f compose.yaml up -d
~~~

In PowerShell:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "env-qa"
docker compose -f compose.yaml up -d
Remove-Item Env:COMPOSE_PROJECT_NAME
~~~

This lab prefers **explicit -p on every command** to eliminate dependence on folder names or shell variables left over from previous runs.

Valid project names typically use lowercase letters, digits, hyphens, or underscores; the first character is a letter or digit. Choose recognizable, unique names on the current Docker Engine, such as **env-dev**, **env-qa**, or **ci-12345-1**. Two CI checkouts with the same directory name can produce the same default project if run on one daemon; therefore CI must not rely solely on directory names.

### 5. Different Projects Can Still Contend for Host Ports

Suppose a Compose file has:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

Two commands:

~~~bash
docker compose -p env-dev up -d
docker compose -p env-qa up -d
~~~

still request the same **host IP 127.0.0.1 + TCP port 8080** binding on the same Docker host. Docker cannot grant that fixed host binding to two API containers under standard publishing, so the second project typically reports **port is already allocated**.

**How to handle it:** keep container port **8000** for both, but assign different host ports: **18081** in dev and **18082** in qa. Redis only needs the Docker network, so do not publish port 6379 to the host.

| Port declaration | What happens |
|---|---|
| **127.0.0.1:18081:8000** | Host loopback 18081 forwards to API container port 8000 |
| **127.0.0.1:18082:8000** | Can run concurrently with the mapping above |
| **8080:8000** | May bind wildcard host interfaces; not inherently secure |
| **0.0.0.0:8080:8000** | Publishes across IPv4 interfaces, easily expanding access surface |
| **expose: ["8000"]** | Describes internal port only; does not publish a host port |
| **ports: ["8000"]** | Lets Docker assign a dynamic host port; no stable URL |

**Host loopback is not authentication.** Although it limits access scope from the host in the lab, real deployments must add authentication, TLS/ingress, and appropriate network policies.

### 6. One Shared Topology File, Different Environment Values

Recommended structure:

~~~text
compose-multi-env-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── env/
    ├── dev.compose.env
    └── qa.compose.env
~~~

**compose.yaml** describes services, volumes, healthchecks, dependencies, and internal ports. The two **env/*.compose.env** files only supply environment-specific configuration values.

Commands must maintain the exact triplet:

~~~text
DEV
  -p env-dev
  --env-file env/dev.compose.env
  -f compose.yaml

QA
  -p env-qa
  --env-file env/qa.compose.env
  -f compose.yaml
~~~

Keeping **-p** in the same script/deployment definition as the env file name prevents changing environment values while still operating on the old project.

### 7. Distinguishing `--env-file` and `services.*.env_file`

Example interpolating host port and runtime variable:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT}:8000"
~~~

Command:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config
~~~

**--env-file** makes Compose load variables to interpolate the model, such as **HOST_PORT** and **APP_ENV**.

The service field **env_file**, by contrast:

~~~yaml
services:
  api:
    env_file:
      - ./env/app-runtime.env
~~~

provides variables from the file into **the container process environment**. It does not determine **project name** and does not adjust **ports** in the model.

**Precedence warning:** Variables exported in the shell can override values used for interpolation from **--env-file**. If the shell already has **HOST_PORT=18081**, choosing the qa file does not guarantee the port becomes 18082. Check **docker compose ... config** or **config --environment** before running `up`.

**Do not store real passwords in lab files.** Plain env files do not encrypt credentials; real environments need a secret store/permissions and must avoid printing sensitive values in logs.

### 8. Lab: One Compose Model, Two Independent APIs + Two Independent Redis Instances

#### 8.1. Prerequisites

Requires Docker Engine, Compose v2 plugin, terminal/editor, and Internet access the first time to pull **python:3.12-slim** and **redis:7-alpine**. Host loopback TCP ports **18081** and **18082** must not be occupied by other processes. Create a new directory matching the structure in section 6; do not use production data.

~~~bash
docker version
docker compose version
docker info
~~~

All Compose commands below are run from **compose-multi-env-lab**.

#### 8.2. Python API communicating with real Redis

Create **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


APP_ENV = os.environ.get("APP_ENV", "unknown")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
COUNTER_KEY = os.environ.get("COUNTER_KEY", "counter")


def redis_command(*parts):
    encoded = [str(part).encode("utf-8") for part in parts]
    packet = f"*{len(encoded)}\r\n".encode("ascii")
    for item in encoded:
        packet += f"${len(item)}\r\n".encode("ascii") + item + b"\r\n"

    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(packet)
        with conn.makefile("rb") as stream:
            prefix = stream.read(1)
            line = stream.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode()
            if prefix == b":":
                return int(line)
            if prefix == b"$":
                size = int(line)
                if size == -1:
                    return None
                value = stream.read(size)
                if stream.read(2) != b"\r\n":
                    raise RuntimeError("Bad Redis response")
                return value.decode()
            raise RuntimeError("Redis request failed")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/counter", "/health"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            if self.path == "/health":
                ok = redis_command("PING") == "PONG"
                self.send_json(
                    200 if ok else 503,
                    {"environment": APP_ENV, "healthy": ok},
                )
                return

            value = redis_command("GET", COUNTER_KEY)
            self.send_json(
                200,
                {
                    "environment": APP_ENV,
                    "counter_key": COUNTER_KEY,
                    "counter": 0 if value is None else int(value),
                    "cache_host": CACHE_HOST,
                },
            )
        except (OSError, RuntimeError, ValueError):
            self.send_json(503, {"error": "cache_unavailable"})

    def do_POST(self):
        if self.path != "/increment":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            value = redis_command("INCR", COUNTER_KEY)
            self.send_json(
                200, {"environment": APP_ENV, "counter": value}
            )
        except (OSError, RuntimeError, ValueError):
            self.send_json(503, {"error": "cache_unavailable"})


if __name__ == "__main__":
    print(
        f"API environment={APP_ENV} listening 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Supported API endpoints:

| Endpoint | Function |
|---|---|
| **GET /health** | PINGs real Redis, returns 200 when ready |
| **GET /** and **GET /counter** | Reads counter from Redis and returns `APP_ENV` label |
| **POST /increment** | Increments counter via Redis `INCR` |

The code uses minimal Redis RESP to avoid installing external packages, **not a production Redis library**. The demo application has no authentication; use only in the lab on loopback host ports. Do not expose this write endpoint to the Internet.

#### 8.3. Dockerfile

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**EXPOSE 8000** does not automatically publish a host port; both API containers can listen on 8000 simultaneously because they are in separate network namespaces.

#### 8.4. Shared Compose model

Create **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      COUNTER_KEY: "${COUNTER_KEY:?Set COUNTER_KEY}"
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

volumes:
  cache_data:
~~~

Points to observe:

1. **No top-level `name`**: project name comes from **-p**.
2. **No `container_name`**: Compose can name containers by project.
3. **No `volumes.cache_data.name` or `external`**: the Redis data volume is named by project.
4. **No fixed network name**: each project gets its own default network.
5. **Redis has no `ports`**: the API in the same project connects to **cache:6379** via Docker DNS.
6. **API `ports`** is interpolated from **HOST_PORT**, while the container port stays 8000.
7. **`depends_on` `cache`: `service_healthy`** makes the API wait for Redis readiness at startup.
8. **API healthcheck** tests HTTP `/health` which actually queries Redis.

Named volumes help Redis keep data across normal container recreates/downs, but they are **not backups**.

#### 8.5. Dev and qa value files

Create **env/dev.compose.env**:

~~~dotenv
APP_ENV=dev
HOST_PORT=18081
COUNTER_KEY=dev:visits
~~~

Create **env/qa.compose.env**:

~~~dotenv
APP_ENV=qa
HOST_PORT=18082
COUNTER_KEY=qa:visits
~~~

These are non-sensitive values. **Different `COUNTER_KEY` values are only an auxiliary trace**; the more important data separation lies in two separate Redis instances and **different named volumes**.

### 9. Preflight: Comparing the Two Effective Models

Dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config --quiet
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config
~~~

Qa:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config --quiet
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config
~~~

Expected:

| Property | Dev | Qa |
|---|---|---|
| Project name | **env-dev** | **env-qa** |
| API `APP_ENV` | **dev** | **qa** |
| API host binding | **127.0.0.1:18081** | **127.0.0.1:18082** |
| API internal port | **8000** | **8000** |
| Redis internal DNS | **cache:6379** | **cache:6379** |
| `COUNTER_KEY` | **dev:visits** | **qa:visits** |
| Logical volume key | **cache_data** | **cache_data** |
| Expected Docker volume name | **env-dev_cache_data** | **env-qa_cache_data** |

The **config --quiet** command only confirms valid syntax and model; it **does not check whether host ports are free** and does not start containers. **config** displays interpolated variables; in real environments, avoid storing output containing secrets in logs.

If the Compose plugin supports it:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config --environment
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config --environment
~~~

Use this to inspect **environment variables used for interpolation**, especially when the shell has stale `HOST_PORT`/`APP_ENV`. Exported shell variables can take higher precedence than values in **--env-file**. Fix the wrong variable source before running `up`.

### 10. Starting Dev

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d --build
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml ps -a
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml logs --tail=40 cache api
~~~

Once Redis/API are healthy:

~~~bash
curl -i http://127.0.0.1:18081/health
curl -i http://127.0.0.1:18081/
~~~

Example JSON from `GET /` on a completely fresh project:

~~~json
{
  "environment": "dev",
  "counter_key": "dev:visits",
  "counter": 0,
  "cache_host": "cache"
}
~~~

**If counter is not 0**, the volume **env-dev_cache_data** may already exist from a previous run. Do not delete the volume without confirming; a non-empty state may indicate persistence working properly.

### 11. Starting Qa Concurrently, Without Stopping Dev

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml up -d --build
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml ps -a
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml logs --tail=40 cache api
~~~

Query both host ports:

~~~bash
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

On a fresh run with empty volumes, dev returns **environment=dev, counter=0**, while qa returns **environment=qa, counter=0**. **Two projects both having a service named `cache` still do not mix up Redis** because their default networks are separate.

### 12. Verifying Data Non-Overlap

Increment the counter only in dev:

~~~bash
curl -i -X POST http://127.0.0.1:18081/increment
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

Expected from a clean state:

| Measurement | Dev | Qa |
|---|---|---|
| Initial | 0 | 0 |
| After one POST to dev | **1** | **0** |
| After a separate POST to qa | **1** | **1** |

Send POST to qa then check:

~~~bash
curl -i -X POST http://127.0.0.1:18082/increment
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

**Important:** Both final counters equaling 1 does not mean storage is shared; the proof is that **an operation in one project does not change the counter in the other project**.

You can directly read dev and qa keys using Redis CLI inside the respective service/container:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T cache redis-cli GET dev:visits
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T cache redis-cli GET qa:visits
~~~

Check the other environment's key:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T cache redis-cli GET qa:visits
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T cache redis-cli GET dev:visits
~~~

Keys not belonging to that environment are expected to return **nil** if never created there. This is a useful check, though confirming full isolation also requires inspecting mounts/volumes and external endpoints.

### 13. Verifying Resource Ownership via Labels

Inspect each project:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml ps -a
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml ps -a
~~~

Inspect networks:

~~~bash
docker network ls --filter label=com.docker.compose.project=env-dev
docker network ls --filter label=com.docker.compose.project=env-qa
~~~

Inspect volumes:

~~~bash
docker volume ls --filter label=com.docker.compose.project=env-dev
docker volume ls --filter label=com.docker.compose.project=env-qa
~~~

In the lab, expected names:

~~~text
env-dev_default
env-qa_default
env-dev_cache_data
env-qa_cache_data
~~~

Actual resource names must be confirmed from Docker CLI; **do not guess names to run volume deletion commands**.

Check Redis DNS from the dev API:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Similarly for qa:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Docker IPs can differ and change after recreate. Continue using **service DNS `cache`**, and do not hardcode addresses in application config.

### 14. Testing Persistence: Down/Up Does Not Reset Data

Stop only dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml down
~~~

Qa is still running; check:

~~~bash
curl http://127.0.0.1:18082/counter
~~~

Then start dev again with the same project:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d
curl http://127.0.0.1:18081/counter
~~~

The dev counter value **persists** because **down** does not remove named volumes. This is persistence across container lifecycles, **not a backup**. For critical data, separate backup/restore, retention, and recovery plans are required.

### 15. Configurations That Still Cause Two Projects to Share Resources

#### 15.1. Volume with a fixed name

~~~yaml
# Anti-pattern if independent data is needed.
volumes:
  cache_data:
    name: shared_cache_data
~~~

When declaring a fixed Docker volume name, Compose no longer project-prefixes that volume. Two projects may reference the same volume or encounter ownership issues depending on configuration. With Redis/PostgreSQL, **never attach the same live data directory to two server processes**: there is a risk of data corruption and loss of consistency.

**Solution:** Omit **name** and let Compose assign a per-project name, or set genuinely distinct per-environment names and verify carefully.

#### 15.2. External volume

~~~yaml
# Use only when data sharing is intentionally designed.
volumes:
  cache_data:
    external: true
    name: shared_cache_data
~~~

An **external** resource sits outside a project's normal ownership lifecycle. This can be useful for a team-managed shared resource, but is inappropriate when the goal is independent database state for dev/qa.

#### 15.3. Bind mount to a shared directory

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - ./data:/data
~~~

If both commands use the same project directory, **./data** usually points to the same host directory. Changing **-p** does not automatically turn it into **./env-dev-data** and **./env-qa-data**. Use project-scoped named volumes or separate verified host paths.

#### 15.4. Fixed `container_name`

~~~yaml
services:
  api:
    image: example/api:dev
    container_name: my-api
~~~

A fixed Docker container name must be unique across the daemon. Two projects both defining **container_name: my-api** can collide, even with different project names. Moreover, a service with a fixed `container_name` cannot normally scale to multiple replicas. Let Compose generate names automatically.

#### 15.5. Fixed network name or external network

~~~yaml
networks:
  default:
    name: shared_bridge
~~~

Setting a fixed network name bypasses the project-prefix mechanism; Compose may warn or reject when the resource belongs to another project. If intentionally using a shared **external network**, containers from different projects end up on the same network and service aliases must be managed to avoid ambiguity. For isolated dev/qa, keep separate **default networks** created by Compose.

#### 15.6. Shared image tag

~~~yaml
services:
  api:
    image: company/api:latest
    build: ./api
~~~

Image/tag names are scoped to the Docker daemon and are not automatically project-prefixed when a fixed **image** is declared. One project rebuilding a shared tag can replace the artifact the other project uses on recreate. Tag by commit/digest and manage registry and deployment approvals. In the lab, we **do not declare a fixed `image` for `api`**.

### 16. Databases and Secrets Outside Compose Can Still Overlap

Configuration:

~~~yaml
services:
  api:
    environment:
      DATABASE_URL: "${DATABASE_URL:?Set DATABASE_URL}"
~~~

can cause both dev/qa to connect to the same cloud PostgreSQL if both environments receive **the same `DATABASE_URL`**. Project name does not change endpoints.

Similarly, check:

- Object storage bucket/prefix, message queue/topic, and hosted Redis.
- Cloud credentials, file-backed Compose secrets, and SSH/Kubernetes contexts.
- Backup directories on the host or backup repositories sharing file names.
- DNS and external networks connecting to the same resource.
- Docker context/daemon: a CLI command may target a different remote host than the operator assumes.

Before migrations/restores, **do not look only at `APP_ENV=qa`** in a response. Verify the server, database, schema, credential scope, and recovery point.

### 17. Avoiding Wrong Project When Switching Env Files

Correct example:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml up -d
~~~

Wrong-intent example:

~~~bash
# DO NOT run if the goal is to add a separate qa project.
docker compose --env-file env/qa.compose.env -p env-dev -f compose.yaml up -d
~~~

The wrong command still targets **env-dev**. Compose may recreate the dev service with the new qa variables, **yet still use volume `env-dev_cache_data`**. The app printing the `qa` label in JSON does not prove it is using qa's volume/data. Keep **-p**, **--env-file**, and **-f** as an inseparable tuple in workflows.

Similarly, a command using:

~~~bash
# ONLY illustrates collision; no need to run.
docker compose --env-file env/dev.compose.env -p another-dev -f compose.yaml up -d
~~~

can contend for **host 18081** with the running `env-dev` project because it uses the same dev values file. A different project name **does not allocate a different host port**.

### 18. Parallel CI: Separate Project Names Are Not Enough

In CI on the same Docker daemon, each job can set:

~~~text
ci-<pipeline-id>-<job-id>-<attempt>
~~~

The name must be normalized to a valid project name without collisions on the same daemon. Illustrative Bash example, run only when CI provides both actual input variables:

~~~bash
project="ci-${CI_PIPELINE_ID}-${CI_JOB_ID}"
docker compose --env-file env/qa.compose.env -p "$project" -f compose.yaml config --quiet
~~~

Yet if every job still publishes **HOST_PORT=18082**, they will still collide. To run tests in parallel:

1. **Prefer running the test runner inside the same Compose network**, calling the API via **http://api:8000** without publishing a host port.
2. If tests must run from the host, use a **dynamically allocated** host port and look it up via **docker compose port**.
3. Or use a **dedicated Docker daemon/runner per job** if tests require fixed ports.
4. Do not use **container_name**, fixed network/volume names, or unintended external paths.
5. Clean up the right project when the job completes; if tests can reset and volumes hold no data worth keeping, consider **down --volumes** after verification.

A long-syntax example for Docker to assign a dynamic host port in **a dedicated CI configuration**:

~~~yaml
services:
  api:
    ports:
      - target: 8000
        host_ip: 127.0.0.1
        protocol: tcp
~~~

The **published** field is omitted so the runtime assigns an available host port, as supported by the Compose/Engine version. **Do not merge this example into the lab `compose.yaml` which already has a fixed host port**, because `ports` list merge rules can leave both mappings active. CI should have an explicitly chosen/adjusted model and validate **config** before running.

Command to inspect the port with a real project/file:

~~~bash
docker compose -p ci-example -f compose.ci.yaml port api 8000
~~~

This is a syntax example; **compose.ci.yaml is not a file created in the lab**. Dynamic host ports suit debugging/testing, not stable URLs for production.

### 19. What Happens on `down` and When Changing Project Name?

| Action | Default data volume | Warning |
|---|---|---|
| **up -d with same -p** | Reuses existing volume | Test data is not automatically reset |
| **up -d with different -p** | Creates a different volume per project | Increases storage; requires cleanup |
| **down** | Usually keeps named volumes | Data remains after containers/networks are removed |
| **down --volumes** | Removes volumes within command scope per Compose | Can cause data loss if targeted at the wrong project |
| **volume prune** | Can delete many volumes outside the project | Do not use to clean up a single environment |
| **Mount external/fixed-name volume** | Can be shared despite different -p | Does not count as data isolation |

For Redis/PostgreSQL holding real data, backups must include **the right database, version, credentials/roles, and external data**; do not treat an existing named volume as a backup. When restoring, use a separate target environment and verify before overwriting sources.

### 20. Always Verify the Target Before Migration or Restore

A practical checklist:

| Question | What to confirm |
|---|---|
| **Which Docker context?** | Local host, staging, or production |
| **Which project name?** | Exact `-p`, not an accidental shell value |
| **Which file set?** | `-f` base/override and merge order |
| **Which env file and shell vars?** | Effective interpolated values after `config` |
| **Which containers/services?** | Service names and labels belonging to the project |
| **Which database endpoint?** | Host, port, database, schema, credential scope |
| **Which volume?** | Project-scoped named or shared external/bind |
| **Which backup?** | Timestamp, checksum, restore test, RPO/RTO |
| **Is the command destructive?** | `down --volumes`, `rm`, migration, or overwriting restore |
| **Who approved?** | Owner/team responsible for the environment and data |

**Start with verification, not with deleting volumes.** An API returning **environment=qa** only reflects an application variable; it does not prove the underlying cloud database/volume was chosen correctly.

### 21. Troubleshooting

| Symptom | Common cause | How to resolve |
|---|---|---|
| Running qa changes dev config | Using the same project name | Check **-p** and `COMPOSE_PROJECT_NAME` |
| **port is already allocated** | Two projects share a host port | Pick a different `HOST_PORT` or remove host publish |
| Qa config still shows 18081 | Shell `HOST_PORT` overrides env file | Check **config --environment** and shell variables |
| Dev API displays qa | Mismatched `-p`/`--env-file` pair | Check model, containers, and project labels |
| Qa sees dev data | Shared external volume, host bind, or DB URL | Verify actual mounts and endpoints |
| Volume names lack project prefix | Fixed `name` or `external` | Remove shared name when data separation is needed |
| Redis data directory written concurrently | Multiple server processes share a volume/path | Stop the misconfigured model, assess integrity, and restore |
| Container name conflict | Hardcoded `container_name` | Let Compose name containers |
| Duplicate network alias causes wrong routing | Shared external network | Separate networks or disambiguate aliases |
| Changing `-p` resets counter to 0 | Using a new volume | Expected behavior with a new project |
| Counter persists across down/up | Named volume was preserved | Proper persistence behavior |
| Dev Docker image overwrites qa tag | Shared `image: company/api:latest` | Use digest/commit tagging |
| Redis healthy but API fails | App env, service DNS, or healthcheck | Check logs, config, and DNS inside the container |
| Separate CI projects still clash | Shared host ports or host bind/external | Network-only tests, dynamic ports, or separate daemons |
| Host overloaded when running two stacks | Shared CPU/RAM/disk | Capacity planning, limits, intentional cleanup |
| Qa backup overwrites dev backup | Shared host path/filename | Separate backup paths, prefixes, and retention |
| **down -v** deletes wrong data | Cleaned up wrong project | Verify project/volume, take backups beforehand |

The diagnostic order should be: **Docker context → -p → --env-file → -f → config → ps/logs → port binding → network/volume labels → external endpoints**. Only after pinpointing the root cause should you recreate, edit config, or clean up.

### 22. Mistakes to Avoid

**Mistake 1: Using the directory name as the project for every environment.** Two jobs or commands from the same directory can act on the same project. Use `-p` intentionally.

**Mistake 2: Assuming different project names provide full isolation.** Host ports, external resources, credentials, and image tags can still be shared.

**Mistake 3: Both Redis instances using one `./data:/data` bind mount.** Different projects do not automatically change host paths; for active datastores, this is especially dangerous.

**Mistake 4: Setting `container_name: api` for easy recall.** Fixed names cause daemon-wide collisions; service DNS names are already sufficient for most apps.

**Mistake 5: Using `volumes.cache_data.name: shared_cache_data` in both dev and qa.** A fixed volume name bypasses project prefixing.

**Mistake 6: Thinking changing `APP_ENV` to qa switches to the qa database.** Environment variables are application labels/settings; inspect actual data endpoints.

**Mistake 7: Every CI job publishing 8080 with different `-p` values.** Host ports are not namespaced by project.

**Mistake 8: Running `down --volumes` to refresh a network error.** That is a potentially destructive data action, not a fix for ports or DNS.

**Mistake 9: Using the same `company/api:latest` for building and deploying everywhere.** Mutable tags can cause drift, especially when CI/qa/dev share a daemon.

**Mistake 10: Storing credentials in committed env files.** Separate secrets, enforce permissions, and control log output appropriately.

### 23. Exercises

**Exercise 1 — Resource ownership.** Same `compose.yaml` with `api`/`cache`/`cache_data` run with `-p env-dev` and `-p env-qa`. Which network/volume names are created by default? Which configurations break project prefixing?

**Exercise 2 — Project precedence.** Shell has `COMPOSE_PROJECT_NAME=old`, Compose has top-level `name: sample`, and CLI has `-p env-dev`. Which project is selected? Explain.

**Exercise 3 — Host ports.** Both dev/qa use `ports: ["8080:8000"]`. Why can they still not run in parallel on the same host IP despite different `-p` values? Replace them with two distinct host ports.

**Exercise 4 — Interpolation.** Distinguish `--env-file env/dev.compose.env` from `services.api.env_file`. Why can an exported `HOST_PORT` variable in the shell cause QA to use the wrong port?

**Exercise 5 — Running in parallel.** Write the two complete `up -d --build` commands for `env-dev` and `env-qa`. State the `config` commands to run beforehand.

**Exercise 6 — Independent counters.** From a clean state, send one POST to dev. What counter values will dev and qa APIs return? Prove it with `curl`.

**Exercise 7 — Cache DNS.** Why do two APIs using the same hostname `cache` not confuse Redis instances when they have separate default networks?

**Exercise 8 — Data persistence.** Stop dev with `down` then bring it back up with the same project. Is the counter preserved? Does this count as a backup?

**Exercise 9 — Fixed volume name.** Two projects both configure `cache_data.name: shared_cache_data`. State the risks if two Redis containers share a volume containing live data.

**Exercise 10 — Bind directory.** Both use `./data:/data` in the same project directory. Why does `-p` not isolate the host path? Propose two fixes.

**Exercise 11 — `container_name`.** Why does `container_name: my-api` prevent two projects from running the same service on one daemon? What is the solution?

**Exercise 12 — Cloud database.** Dev/qa have separate Redis containers but share the production `DATABASE_URL`. What happens if qa runs a migration? What must be verified?

**Exercise 13 — Parallel CI.** Two jobs have distinct project names but the same `HOST_PORT=18082`. State three ways to eliminate host port conflicts.

**Exercise 14 — Image tags.** Why can `company/api:latest` cause one environment to pick up an image built by another environment? Propose commit/digest tagging.

**Exercise 15 — Safe cleanup.** Write the `down` command for qa only. Under what circumstances can test project volumes be deleted, and why should this not be done on databases holding data that must be kept?

**Exercise 16 — Fixing misconfiguration.** An engineer uses `env/qa.compose.env` with `-p env-dev`, and the API returns the `qa` label. Describe how to diagnose the actual project/volume.

### 24. Completion Checklist

- [ ] I can explain how project name affects Compose-managed containers, networks, and named volumes.
- [ ] I use **-p** explicitly in important commands.
- [ ] I know project name precedence and do not blindly rely on directory names.
- [ ] I distinguish project names from service names.
- [ ] I distinguish **--env-file** from **services.*.env_file**.
- [ ] I inspect effective interpolated variables using **config**.
- [ ] I know shell variables can override env files.
- [ ] I understand host ports belong to the host, not the project namespace.
- [ ] I choose distinct host ports for two environments running in parallel.
- [ ] I do not publish the Redis port when only internal networking is needed.
- [ ] I can run two API+Redis stacks with `-p env-dev`/`env-qa`.
- [ ] I verified changing the dev counter does not alter the qa counter.
- [ ] I know named volumes are project-prefixed by default.
- [ ] I avoid sharing host bind directories for database state.
- [ ] I do not use shared/external volumes when independent data is required.
- [ ] I avoid fixed `container_name` in multi-environment stacks.
- [ ] I avoid unintended external networks/aliases.
- [ ] I know image tags and cloud DBs outside Docker are not isolated by `-p`.
- [ ] I know `down` preserves named volumes, while `down --volumes` can delete data.
- [ ] I understand project name is not a security boundary.
- [ ] I verify Docker context, database endpoint, and backups before migrations/restores.
- [ ] I know CI requires unique projects and unique host port/data strategies.
- [ ] I can clean up each project without affecting the remaining project.

### 25. Cleaning Up the Right Lab Project

Stop and remove dev containers/networks:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml down
~~~

Stop and remove qa containers/networks:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml down
~~~

**Do not add `--volumes` if Redis data needs to be kept.** Named volumes usually remain after `down`, so a subsequent run with the same project will see the old counter. To reset data for a fresh test, use a new test project or a procedure that removes the exact test volume after verifying ownership and confirming no data needs to be preserved. Do not run `prune`/`down -v` unchecked on a Docker host with multiple environments.

If you only want to stop qa while keeping dev, **run the command only with `-p env-qa`**. If a host port is still occupied, find the exact container/process holding that port; do not delete data volumes to "free a port."

**Expected outcome:** You can bring up **dev and qa simultaneously** with different project names, different host ports, and independent Redis named volumes; and independently verify that data on one side is not altered by requests to the other. You also understand that **-p does not automatically isolate bind/external resources, image tags, host ports, or cloud endpoints**, thereby reducing the risk of overlap and accidental data deletion during development, integration testing, and deployment.
