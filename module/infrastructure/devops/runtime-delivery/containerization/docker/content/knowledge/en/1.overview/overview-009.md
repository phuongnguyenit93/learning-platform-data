# Learning Progression from Running Prebuilt Images to Operating Multi-Service Applications

Docker becomes much easier to learn when approached as a progressive sequence of tasks: **running a prebuilt image → understanding container lifecycle → managing networking and data → packaging your own application → coordinating multiple services with Compose → observing, securing, and troubleshooting**. Every step should produce a command-verifiable result rather than relying on rote memorization of syntax.

This lesson belongs to the **Overview** section of Docker in application delivery and operations. Its goal is to establish a concrete hands-on roadmap so learners gradually master Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, and Docker Compose while understanding what must be prepared before going to production.

## 1. Visualizing the System Before Starting

Docker Engine is the component that creates and manages containers. The `docker` command is the user-facing CLI that sends requests to the Engine. An **image** is a package of content and configuration used to create containers; a **container** is a running or stopped instance created from that image. A registry is where images are distributed, such as Docker Hub or an internal registry.

~~~mermaid
flowchart LR
    R["Registry<br/>(prebuilt images)"] -->|docker pull| I["Local image"]
    S["Source code + Dockerfile"] -->|docker build / BuildKit| I
    I -->|docker run| C["Container"]
    C --> N["Network<br/>inter-service communication"]
    C --> V["Volume<br/>persistent data"]
    F["compose.yaml"] -->|docker compose up| C
~~~

Distinguish several core operations from the outset:

| Operation | Meaning | Result |
|---|---|---|
| `docker pull` | Downloads an image from a registry | Image exists on the Docker host |
| `docker build` | Builds an image from a Dockerfile and build context | Custom-built image version exists locally |
| `docker run` | Creates and starts a container from an image | A new container exists |
| `docker start` / `docker stop` | Restarts or stops an existing container | Preserves container identity and configuration |
| `docker compose up` | Creates/updates and starts declared services | Project-scoped containers, networks, and volumes exist |
| `docker compose down` | Stops and removes containers and networks created by Compose | Named volumes remain unless explicitly removed |

**Practice prerequisites:** a machine with a running Docker Engine and the Docker Compose plugin (`docker compose`). Docker Desktop on Windows/macOS also provides these components. Sample commands use standard shell syntax; in PowerShell, you can use `curl.exe` instead of `curl` to send HTTP requests.

~~~bash
docker version
docker compose version
docker info
~~~

If `docker version` displays only the Client and reports it cannot connect to the Server, start or inspect Docker Engine before continuing.

## 2. Learning Map and Checkpoints

| Stage | Question to answer | Hands-on deliverable | Sign of mastery |
|---|---|---|---|
| 1. Run prebuilt image | How does an image become a container? | Nginx web server running on a localhost port | Can view page, logs, status; can stop and restart |
| 2. Data and connectivity | How do containers communicate and persist state? | Redis with a dedicated network and named volume | Reach Redis by container name; delete and recreate container without losing data |
| 3. Build custom image | How do you turn source code into a deployment package? | Web app with Dockerfile and `.dockerignore` | Build image, run app, explain layer ordering |
| 4. Multi-service setup | How do you manage the app and Redis together? | `compose.yaml` with app, Redis, healthchecks, volume | One command starts the whole stack; app reaches Redis by service name |
| 5. Operations and security | What do you do when a service is slow, broken, disconnected, or needs updates? | Set of inspection, verification, and recovery commands | Pinpoint failure layer, protect data, restrict privileges and resources |

Move to the next stage only when you can **explain the observed output**. For instance, if accessing `localhost:8080` works but you cannot explain `8080:80`, stay on Stage 1 and explore further.

## 3. Stage 1 — Running a Prebuilt Image and Understanding Container Lifecycle

Start with Nginx to focus on Docker itself rather than application code. The `nginx:alpine` image is used as a learning example; for real releases, select vetted versions and digests.

~~~bash
docker pull nginx:alpine
docker image ls
docker run -d --name web-demo -p 127.0.0.1:8080:80 nginx:alpine
docker ps
curl http://127.0.0.1:8080/
~~~

Open `http://127.0.0.1:8080/` in a browser. The default Nginx page confirms that requests from the host reach the web process inside the container.

Explanation of `docker run`:

- `-d`: runs the container in detached (background) mode.
- `--name web-demo`: assigns a name for easier reference.
- `-p 127.0.0.1:8080:80`: maps port **8080 on the Docker host** to port **80 in the container**, bound solely to the machine's loopback address.
- `nginx:alpine`: specifies the image. Docker pulls it automatically if not present locally.

Continue inspecting and controlling that same container:

~~~bash
docker logs --tail 30 web-demo
docker exec web-demo nginx -v
docker inspect web-demo
docker stop web-demo
docker ps -a
docker start web-demo
docker rm -f web-demo
~~~

`docker logs` reads process output; `docker exec` runs an extra command inside a running container; `docker inspect` prints configuration and state as JSON. After `docker stop`, the container still appears in `docker ps -a`. `docker start` restarts that exact container, while `docker rm` deletes it.

**Self-check:** why does `docker start web-demo` work after `docker stop`, yet fail after `docker rm -f web-demo`? Your answer should distinguish *starting an existing container* from *creating a new container from an image*. Also explain why accessing port 80 on the host is not the same as accessing port 8080 in this example.

## 4. Stage 2 — Networks, Volumes, and Application State

A container has its own filesystem. When a container is removed, data stored only in its writable layer is lost. **Named volumes** persist data independently of container lifecycles. **User-defined networks** let containers locate each other by name via Docker's built-in DNS.

Practice with Redis, a key-value data store. Create the network and volume first:

~~~bash
docker network create lab-net
docker volume create redis-lab-data
docker run -d --name redis-lab --network lab-net -v redis-lab-data:/data redis:7-alpine redis-server --appendonly yes
docker exec redis-lab redis-cli SET topic docker
docker run --rm --network lab-net redis:7-alpine redis-cli -h redis-lab GET topic
~~~

The final Redis command launches an ephemeral client container on `lab-net`, connecting to Redis at hostname `redis-lab`. There is no need to publish Redis port 6379 to the host. The expected return value is `docker`.

Test data lifecycle persistence:

~~~bash
docker stop redis-lab
docker rm redis-lab
docker run -d --name redis-lab --network lab-net -v redis-lab-data:/data redis:7-alpine redis-server --appendonly yes
docker exec redis-lab redis-cli GET topic
~~~

The data persists because Redis enables AOF (`--appendonly yes`), writing to `/data` where the named volume is mounted. Here, Redis is stopped gracefully before removing the container so the process can flush data cleanly. Volumes protect data from container deletion, yet important data still needs a backup strategy.

Clean up temporary test resources:

~~~bash
docker stop redis-lab
docker rm redis-lab
docker network rm lab-net
docker volume ls
~~~

The `redis-lab-data` volume is **intentionally kept** to demonstrate persistence. Run `docker volume rm redis-lab-data` only when you are sure you no longer need the practice data.

Three essentials to grasp before moving on:

1. `localhost` inside a container means that container itself. To call another service on the same Docker network, use its DNS name such as `redis-lab`.
2. Networks answer **who can connect to whom**; volumes answer **whether data survives container replacement**.
3. Bind mounts (such as mounting source code from the host) are useful during development; named volumes suit Docker-managed application data areas. Control write permissions for both.

## 5. Stage 3 — Packaging Your Own Application with a Dockerfile

After running and inspecting prebuilt images, package a small app to see clearly what a Dockerfile solves. Our running example is **visit-counter**: a Flask API that handles requests, increments a counter in Redis, and returns JSON. Choosing this setup naturally leads to coordinating two services in the next stage.

Create the `visit-counter` directory structure:

~~~text
visit-counter/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
└── compose.yaml       # created in Stage 4
~~~

**File `app.py`:**

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

app = Flask(__name__)
store = Redis(
    host=os.environ.get("REDIS_HOST", "redis"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/")
def index():
    try:
        visits = store.incr("visits")
    except RedisError:
        return jsonify(error="Redis unavailable"), 503
    return jsonify(service="visit-counter", visits=visits)


@app.get("/health")
def health():
    try:
        store.ping()
    except RedisError:
        return jsonify(status="unhealthy"), 503
    return jsonify(status="ok")
~~~

The `/` endpoint returns the total request count and depends on Redis. The `/health` endpoint reports data connectivity via HTTP 200 or 503, convenient for service health monitoring.

**File `requirements.txt`** pins explicit versions for the example:

~~~text
Flask==3.1.1
redis==6.2.0
gunicorn==23.0.0
~~~

**File `Dockerfile`:**

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 10001 appuser
COPY --chown=appuser:appuser app.py .

USER appuser
EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
~~~

Key decisions explained:

- `FROM` picks a base image with Python; `WORKDIR` sets the working directory.
- Copying `requirements.txt` before application code leverages the **build cache**: editing `app.py` does not force reinstalling packages when dependencies haven't changed.
- `RUN` installs libraries at build time. `CMD` sets the default startup command when the container runs; the app uses Gunicorn as its HTTP server.
- `USER appuser` reduces container process privileges; `COPY --chown` assigns proper file ownership.
- `EXPOSE 8000` documents the port the app uses. It **does not publish the port to the host**; `-p` or `ports` is still needed.

**File `.dockerignore`:**

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
*.log
backups/
~~~

Docker sends the **build context** from the current directory to the builder. Excluding unneeded files reduces context transfer size and limits accidental inclusion of sensitive configs in the build.

Build the image from inside `visit-counter`:

~~~bash
docker build -t visit-counter:dev .
docker image ls visit-counter
docker image history visit-counter:dev
~~~

Modern Docker builders use BuildKit for caching, build step execution, and Dockerfile features. You can pass `docker build --progress=plain -t visit-counter:dev .` for verbose build logs, or `docker buildx build` where Buildx is configured. For compiled applications, learn **multi-stage builds** so only runtime artifacts enter the final image; in this small Python example, a simple, layer-transparent Dockerfile is preferred.

Test running the newly built image alongside a standalone Redis container on a dedicated network:

~~~bash
docker network create visit-net
docker run -d --name redis-one --network visit-net redis:7-alpine
docker run -d --name app-one --network visit-net -e REDIS_HOST=redis-one -p 127.0.0.1:8000:8000 visit-counter:dev
curl http://127.0.0.1:8000/
docker logs --tail 30 app-one
~~~

The expected output is JSON containing `service` and an incrementing `visits` count on each request. If the first request returns HTTP 503, run `docker exec redis-one redis-cli ping` to confirm Redis is ready and retry. This demonstrates why **container launch order does not guarantee internal service readiness**.

Clean up the manual containers and network before moving to Compose:

~~~bash
docker rm -f app-one redis-one
docker network rm visit-net
~~~

**Self-check:** edit the `"visit-counter"` string in source code, rebuild with the same tag, and run again. Explain why a new image build is required when code changes and why the dependency installation layer can be reused.

## 6. Stage 4 — Using Docker Compose to Operate Multiple Services

The `docker run` commands above clarify individual components, yet become cumbersome once an application spans multiple services that must restart together. Compose lets you declare a **project's desired state** in YAML: images/builds, environment variables, ports, volumes, healthchecks, and inter-service relationships.

Create **`compose.yaml`** inside `visit-counter`:

~~~yaml
services:
  app:
    build:
      context: .
    image: visit-counter:dev
    environment:
      REDIS_HOST: redis
    ports:
      - "127.0.0.1:8000:8000"
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    restart: unless-stopped

volumes:
  redis_data:
~~~

In this configuration:

- Compose creates a **default network** so `app` finds Redis via hostname `redis`, its service name. No manual network creation is needed.
- Redis defines no `ports`, so it is not exposed on the host; only the web app publishes a host port.
- `redis_data` is a Compose-managed named volume mounted at Redis's `/data`.
- `depends_on` with `service_healthy` makes Compose wait until Redis passes its healthcheck before creating/starting `app`.
- `app`'s healthcheck queries `/health`. `restart: unless-stopped` restarts processes/containers after unexpected exits; **reporting healthcheck status does not mean Docker Engine automatically fixes application bugs**.

Run and verify the entire project:

~~~bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
docker compose logs --tail 50 app
docker compose exec redis redis-cli GET visits
~~~

`docker compose config --quiet` validates configuration syntax before creating resources. `up --build -d` builds `app`'s image, creates the network and volume, and starts services in the background. `ps` reports state and health; `logs` surfaces errors and HTTP requests.

Test lifecycle changes while preserving data:

~~~bash
docker compose restart app
curl http://127.0.0.1:8000/
docker compose down
docker compose up -d
docker compose exec redis redis-cli GET visits
docker compose down
~~~

The `visits` value keeps incrementing across app restarts and container recreates because Redis data lives in the volume. Standard `docker compose down` preserves named volumes. **`docker compose down --volumes` deletes project volumes and their data**; use it only when you intentionally want to wipe data.

> **Limit to understand:** Compose primarily manages a group of services on the selected Docker host or Docker context. Declaring `depends_on` handles initial startup ordering, yet the application must still tolerate Redis failures occurring later, reconnect, and return appropriate errors. Multi-host high availability and rolling updates require matching orchestration architecture and tooling.

## 7. Stage 5 — From "It Runs" to "It's Operable"

A configuration running cleanly on a study machine is only the first milestone. Operations requires knowing **whether the service is healthy, how many resources it consumes, whether data is safe, and how to recover when failures occur**.

### 7.1. Observing Status and Diagnosing Issues

Inside the directory containing `compose.yaml`, run these while the stack is up:

~~~bash
docker compose ps
docker compose logs --tail 100 app
docker compose logs --tail 100 redis
docker compose exec redis redis-cli ping
docker stats --no-stream
docker compose top
~~~

`docker compose ps` shows running/exited containers and healthcheck status. `logs` exposes app errors, connection failures, and service activity; `docker stats` displays point-in-time CPU, memory, and network I/O. Application logs should write to stdout/stderr so Docker and log collectors can aggregate them centrally.

To inspect any individual container in detail:

~~~bash
docker ps -a
docker inspect <container-name-or-id>
docker logs <container-name-or-id>
~~~

Replace `<container-name-or-id>` with the real name or ID from `docker ps -a`. `inspect` reveals exit codes, status, networks, mounts, and effective config; read the relevant fields rather than glancing only at "Up."

### 7.2. Managing Resources and Logs

Containers share the host kernel (on Linux); physical resources remain finite. After measuring load and real demand, you can add limits to the `app` service:

~~~yaml
services:
  app:
    cpus: 0.5
    mem_limit: 256m
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

This is an **illustrative snippet to merge into the existing `app` service**, not a second Compose file. `0.5 CPU` and `256 MiB` are sample figures; limits set too low can starve memory or degrade performance. The `local` log driver with file size and count caps prevents unbounded log growth, though actual retention must satisfy observability and incident investigation requirements.

### 7.3. Controlled Updates and Rollbacks

When modifying application code, rebuild, watch healthchecks, and confirm API functionality:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 50 app
curl http://127.0.0.1:8000/health
~~~

To roll back to a previous version, you must retain the **older image under an explicit tag/digest** along with compatible config, then redeploy that version. Continuously reusing `latest` makes it hard to know which version is running or revert cleanly. Data format changes or migrations require separate compatibility and recovery planning.

With Redis, distinguish **volume**, **persistence**, and **backup**:

- A volume survives container deletion and recreation.
- Redis AOF/RDB controls how Redis writes data to disk.
- A backup is a recoverable copy stored independently and regularly restore-tested. A volume on the same disk is not a backup.

### 7.4. Security from Build to Operations

Apply in practical priority order:

1. **Control input images:** use trusted registries and explicit versions; track CVEs and patch on schedule. When strict reproducibility is required, pin images by digest and manage digest updates deliberately.
2. **Minimize image contents:** choose appropriate base images, use `.dockerignore`, place build cache appropriately, and use multi-stage builds for compiled apps. Scan images and review SBOMs/dependencies prior to release.
3. **Reduce runtime privileges:** run processes as non-root whenever possible; avoid `--privileged` or mounting the Docker socket without strict justification.
4. **Keep secrets out of images:** never write passwords/API keys into Dockerfiles or commit them to source control. Environment variables are convenient for dev settings, not a secret-protection mechanism; production environments require proper secret stores or Compose secrets.
5. **Narrow network exposure:** publish only necessary ports, prefer loopback bindings during local testing, place data services on internal networks, and enforce HTTPS/TLS and authentication for external traffic.
6. **Limit and monitor:** watch logs, CPU, RAM, volume capacity, and healthchecks; enforce access controls and backup plans.

The sample Dockerfile already runs as `appuser` and the sample Compose binds the web port only to `127.0.0.1`. These are foundational practices; production deployments still require reviewing patches, secrets, filesystem permissions, network policies, and infrastructure outside Docker.

## 8. Troubleshooting Reference Table

| Symptom | First things to check | Resolution path |
|---|---|---|
| `docker version` fails to connect to Server | Is Docker Engine/Docker Desktop running? Check active Docker context | Start the Engine or point CLI/context to the right host |
| Error "port is already allocated" | `docker ps` and other host services holding the port | Change host port e.g. `127.0.0.1:8081:8000` or free the port |
| Container exits immediately after starting | `docker ps -a`, `docker logs ...`, state via `docker inspect` | Inspect app error, `CMD`, env vars, and exit code |
| App returns HTTP 503 | `docker compose ps`, app/Redis logs, `docker compose exec redis redis-cli ping` | Check Redis readiness, `redis` hostname, network, and retry logic |
| App cannot reach Redis though Redis is running | Does `REDIS_HOST` match service name? Are both on the same network? | Use service/container name on shared network; never use `localhost` for another container |
| Data lost after recreating container | Check `volumes`, persistence settings, and any `down --volumes` history | Attach the proper volume; restore from backup if data was genuinely wiped |
| Source edited, but container runs old code | Was `docker compose up -d --build` run? Which image is running? | Rebuild and recreate the container; check tag/digest and build cache |
| Slow build or oversized image | Build context, `.dockerignore`, `COPY`/`RUN` order, `docker image history` | Preserve dependency cache, exclude unneeded files, consider multi-stage |
| Container slow or killed due to memory | `docker stats`, `docker inspect`, and app logs | Profile workload, tune limits appropriately, fix memory leaks |

When investigating, follow **symptom → affected container → logs/health → network/volume/resource config → root cause**. Never delete volumes or wipe an entire project just to troubleshoot a connectivity error.

## 9. Capstone Exercise and Completion Criteria

Complete the following scenario independently without referencing sample commands while working:

**Prompt:** a web service counts visits using Redis. Restarting the application does not lose the visit count. Redis exposes no port on the host. You can inspect logs, check health status, and reproduce the system on another Docker host from source code and configuration.

| Required evidence | What the learner must explain |
|---|---|
| Command successfully running Nginx from a registry | How images differ from containers; how port mapping works |
| Redis running on a dedicated network with data in a volume | Container DNS, persistence, and data lifecycle |
| `Dockerfile`, `.dockerignore`, and `visit-counter:dev` image | Build context, layers/cache, `RUN` vs. `CMD`, runtime user |
| `compose.yaml` and `docker compose ps` output | Why the app reaches `redis` by service name; role of `depends_on` and healthcheck |
| Two requests before and after `docker compose down` and `up` | Why the counter keeps incrementing; why not to run `down --volumes` casually |
| App logs, health status, CPU/RAM observations | Handling HTTP 503 or unexpected container exits |
| List of security, update, and backup decisions | Published ports, process privileges, image versions, secrets, data recovery |

A great way to self-verify is performing three variations:

- **Change the host port** from 8000 to 8081 without changing the app's internal port; explain which configuration changes.
- **Pause/stop Redis** to observe the app returning 503 and healthcheck status changing, then restart Redis and confirm recovery.
- **Edit source code**, rebuild the image, and redeploy with Compose; record image versions for a clear rollback point.

Once you can explain every piece of evidence, you have completed the full progression from **running prebuilt images** to **packaging and operating a multi-service application**. From this foundation, you can dive deeper into BuildKit cache optimization, multi-stage builds, vulnerability scanning and SBOMs, private registries, centralized observability, CI/CD, and high-availability orchestration models.
