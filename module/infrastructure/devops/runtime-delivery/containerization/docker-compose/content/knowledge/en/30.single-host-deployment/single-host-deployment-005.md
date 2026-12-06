# Updating Images and Configurations and Understanding Which Containers May Be Recreated with Docker Compose

## Learning Objectives

When deploying a multi-container application on a **single host**, application versions change not only when images are newly built or pulled. Container configuration can also change: environment variables, commands, port bindings, mounts, healthchecks, networks, or secrets. Docker Compose must reconcile the **desired model** against existing containers to decide which services need to be created, which containers need to be **recreated**, and which services can remain untouched.

Within the **Single-Host Deployment** chapter of the `DEVOPS_DOCKER_COMPOSE` module, this lesson focuses on one critical operational task: **updating images alongside configurations, observing how containers are replaced, and keeping data and dependencies safe**.

After this lesson, you will be able to:

1. Explain the differences between **image reference/tag**, **image ID/digest**, **effective service model**, and **container instance**.
2. Understand that `docker compose pull` or `build` only prepares images, whereas `docker compose up -d` reconciles the model and can recreate running containers.
3. Recognize when changing images, environment variables, healthchecks, ports, mounts, commands, or networks **may** recreate which services, and when editing bind-mounted file contents does not trigger recreation automatically.
4. Distinguish `docker compose restart` from `docker compose up -d`, `--force-recreate`, `--no-recreate`, `--no-deps`, and `--no-build`.
5. Build a single-host lab with an Nginx gateway, Python API, and Redis featuring a named volume, healthchecks, a network, and a one-shot smoke test.
6. Execute four scenarios: **config-only change**, **image-only change**, **changing both in a single update**, and **rolling back to the previous version**.
7. Capture `container ID`, `image ID`, effective config, and request responses before/after to **prove** which container was recreated—rather than guessing from the command run.
8. Analyze the impacts of `depends_on`, healthchecks, changing container IPs, reverse proxies, restart policies, graceful shutdown, and single-host downtime.
9. Protect named volumes/data, runtime secrets, and rollback capability; never use `down -v`, `prune`, or mutable tags as default release operations.
10. Design a deployment checklist covering preflight, image approval, configuration review, observation, smoke tests, failure handling, and evidence capture.

> Scope: Docker Compose v2, one Docker Engine with Linux containers. The lab uses loopback HTTP to study Compose recreation mechanics; images are built on the host so no private registry is needed. Staging/production must use CI-built/published artifacts, approved versions/digests, TLS/auth, secrets, backups, and proper change control. **No `up -d` command in this lesson should be viewed as guaranteeing zero downtime.**

## 1. Four Concepts Easily Confused During Updates

Before discussing recreation, separate four concepts:

| Concept | Example in Lab | Meaning |
|---|---|---|
| **Image reference** | `rollout-api:v1`, `rollout-api:v2` | Name/tag Compose uses to locate an image. A tag can be reassigned to different contents. |
| **Image ID/digest** | `sha256:...` | Content identifier for an image in its respective scope; local image IDs and registry manifest digests are not always identical. |
| **Service configuration** | `services.api.environment.APP_MESSAGE`, `healthcheck`, `networks` | Container specification Compose intends to create, after interpolation and merging. |
| **Container instance** | `rollout-lab-api-1` and specific container ID | A runtime instance with an ID, creation timestamp, PID, network attachments, and mounts. |

One image can be used by multiple containers. A Compose service may be represented by one or more containers depending on scaling. In this lab, each service runs **one container** to make comparisons straightforward.

### A New Image Does Not Equal a New Container

~~~mermaid
flowchart LR
    Source["Source code / registry"] --> Prep["docker build or docker pull"]
    Prep --> LocalImage["Image ready on daemon"]
    LocalImage --> Up["docker compose up -d"]
    Desired["Effective Compose model<br/>image + environment + ..."] --> Up
    Old["Existing container"] --> Compare{"Compose compares"}
    Up --> Compare
    Compare -->|No change needed| Keep["Keep old container"]
    Compare -->|Image/config changed| New["Stop & recreate<br/>affected containers"]
    New --> Validate["Healthcheck + smoke"]
    Keep --> Validate
~~~

- `docker build` creates/updates an image in the daemon or builder; it does **not** replace running processes using the old image.
- `docker compose pull` downloads images from the registry; it does **not** automatically recreate existing containers.
- `docker compose up -d` creates missing containers and can **stop/recreate** existing containers when service configs or images require updates.
- `docker compose restart api` only restarts the existing container per command semantics, **applying neither new images nor new Compose configs**. The container ID usually stays the same while `StartedAt` changes.
- `docker compose down` stops and removes project containers/networks; it is not a minimal-downtime release method.

**Key point:** Changing a tag in a file, pulling an image, or editing an env file only changes the **inputs**. A proper reconciliation/recreation step is needed, followed by real verification using IDs and requests.

## 2. What Does Compose Use to Decide on Recreation?

When `docker compose up` runs for an existing service, Compose compares the desired service model against the recorded configuration/image fingerprint of the current container. It creates a new container if a change must be applied at **container create** time.

Changes that commonly trigger this:

- `image`: changing the image reference, or updating the local image via pull/build so the target image ID differs.
- `environment` and `env_file`: different runtime values, even when source code is unchanged.
- `command`, `entrypoint`, `user`, `working_dir`, healthchecks, restart policies, and many other container properties.
- `ports`: adding/removing host bindings, changing host ports or IPs.
- `volumes` and `mounts`: changing mount sources or targets, read-only flags, or mount types in the model.
- `networks`: changing network attachments, aliases, or related configs.
- `secrets`/`configs`: grants or mount configurations in the model.

**Do not treat this list as an absolute recreation contract across all versions.** Compose implementations have normalization/merge rules, version nuances, and flags affecting the plan. In particular, editing the **contents** of a bind-mounted file without changing the path or YAML fields usually does **not** cause Compose to treat the model as changed; the daemon sees the updated file inside the mount, and the app itself may require a reload.

### Initial Decision Table

| Change | Typically Affected Service | Correct Way to Apply | What to Verify |
|---|---|---|---|
| `API_IMAGE=v1` → `v2` | API | Ensure image exists/pulled, then `up -d` | Did the API container ID and `.Image` change? |
| `APP_MESSAGE=hello` → `welcome` | API | `up -d` to recreate with new env | `/api/info` and container ID. |
| Change both `API_IMAGE` and `APP_MESSAGE` together | API | Single `up -d` with single target config | Single reconciliation; smoke test matches new version/config. |
| `WEB_PORT=8080` → `8081` | Gateway | `up -d` with new port config | Did gateway recreate? What is the actual host mapping? |
| Nginx config **contents** changed at same bind path | Nginx process | `nginx -t` + controlled reload/restart | Compose may keep the same container ID. |
| Redis image/command/mount changed | Redis; may affect dependents per config/flags | `up` and verify availability | Did Redis recreate? Are volume and data intact? |
| API code `COPY`ed into image changed on host | No new image yet | Build new image, then `up` | Did Image ID/binary change, is API running the right build? |
| Only comments or equivalent YAML ordering changed | Usually no recreation needed | `config` to inspect normalized model | Do not infer recreation solely from file timestamps. |
| `restart api` after editing env file | Old API container | **Insufficient**; use `up` | Process env usually still holds old values. |
| `up --force-recreate api` with unchanged config | API | Intentionally creates a new container | ID changes even though image/config are equivalent. |
| `up --no-recreate` when image must change | Skips applying changes requiring recreation | Do not use to roll out new releases | May still be running old image/config. |

A change can impact **one service, several services, or all services**. For instance, running a bulk `pull` with unpinned tags can update Redis and gateway images alongside the API; the subsequent `up` may recreate more containers than you intended.

## 3. Single-Host Lab Diagram

The lesson uses three persistent services and one temporary test service:

~~~mermaid
flowchart LR
    Host["Browser / curl<br/>127.0.0.1:8080"]
    GW["gateway:80<br/>Nginx"]
    API["api:8000<br/>Python v1/v2"]
    Redis["redis:6379<br/>Redis + named volume"]
    Smoke["smoke<br/>tests profile"]
    Host -->|"published host port"| GW
    GW -->|"/api/*"| API
    API -->|"GET/INCR"| Redis
    Smoke -->|"HTTP via gateway"| GW
~~~

**Architecture and measurement goals:**

- Only `gateway` publishes a host port, defaulting to `127.0.0.1:8080`; `api` and `redis` talk on the Compose `backend` network.
- API reads `APP_MESSAGE` from the environment **when the container is created**. `APP_VERSION` is baked into the image when building `v1` or `v2`.
- Redis stores the counter in named volume `redis_data`. When the **API** is recreated, Redis and its volume do not need replacement.
- Gateway uses **dynamic name resolution** via Docker embedded DNS to avoid holding an API IP resolved once before recreation. This is an explicit lab choice; Nginx configs with static upstreams may need reloading after API IP changes.
- `smoke` runs once, depends on a healthy gateway, and validates API version/config. It needs neither the Docker socket nor registry credentials.
- We will capture **container IDs before/after** every `up`. An unchanged ID is meaningful for an existing service, though it does not prove the service stayed healthy or suffered zero dropped requests.

## 4. Preparing Files and Directories

~~~text
compose-single-host-rollout/
├── compose.yaml
├── .env.v1
├── .env.config-only
├── .env.image-only
├── .env.v2
├── .gitignore
├── api/
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── requirements.txt
│   └── server.py
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
└── tests/
    └── smoke.py
~~~

The `.env.*` files in this lab contain only **non-sensitive** variables. Never put DB passwords, registry PATs, SSH keys, or production tokens into sample files and commit them.

`.gitignore`:

~~~gitignore
.env.local
.env.production
secrets/
artifacts/
__pycache__/
*.pyc
~~~

Because the build command uses **`./api` as the build context**, `.dockerignore` must sit inside that directory. Contents of `api/.dockerignore`:

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
~~~

This file limits unwanted files from entering the build context; it **does not encrypt or revoke** credentials already committed or baked into an earlier image layer. Keep real secrets out of the build source directory.

## 5. Python API: Version Baked in Image, Message in Runtime Config

This separation is intentional to distinguish the two update types.

### 5.1. `api/requirements.txt`

~~~text
redis==5.2.1
~~~

Uses the Redis driver so the API can check readiness and read/write the counter. Pinning a direct package is not a complete dependency lock; production needs lockfiles/hashes or an approved dependency management process.

### 5.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=v1

WORKDIR /app

ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY server.py /app/server.py

# Internal port, not a host published port.
EXPOSE 8000

CMD ["python", "-u", "/app/server.py"]
~~~

`ARG APP_VERSION` is a **public build argument for the lab**, containing no secrets. `ENV APP_VERSION` stamps the version string into the image. Building `v1` and `v2` with different values gives two distinct images even with identical Python code.

**Never use `ARG` or `ENV` to bake tokens/passwords into an image.** In real releases, versions usually come from build metadata, VCS revisions/labels, and immutable image digests—not just a self-declared `APP_VERSION` string.

### 5.3. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

from redis import Redis
from redis.exceptions import RedisError

APP_VERSION = os.getenv("APP_VERSION", "unknown")
APP_MESSAGE = os.environ["APP_MESSAGE"]

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        try:
            if path == "/healthz":
                # Readiness probe via Redis, not merely checking the TCP port.
                redis_client.ping()
                self.respond(200, {"status": "ready"})

            elif path == "/info":
                self.respond(200, {
                    "version": APP_VERSION,
                    "message": APP_MESSAGE,
                })

            elif path == "/counter":
                value = int(redis_client.get("counter") or 0)
                self.respond(200, {"counter": value})

            else:
                self.respond(404, {"error": "not found"})

        except RedisError as exc:
            print("redis read error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.respond(404, {"error": "not found"})
            return

        try:
            value = int(redis_client.incr("counter"))
            self.respond(200, {"counter": value})
        except RedisError as exc:
            print("redis write error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API version={APP_VERSION} listening on 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Each `/info` request returns two fields **from different origins**:

| Response Field | When Is It Set? | When Does a New Value Appear? |
|---|---|---|
| `version` | Image build (`ARG` → image `ENV`) | New container running an image built/pulled with the new version. |
| `message` | Compose `services.api.environment.APP_MESSAGE` at container create | Container recreated with updated runtime environment. |

If you only run `docker compose restart api` after editing `.env.v2`, the old container keeps using the environment recorded at **create** time. Thus `/info` acts as a direct probe to catch "thought it updated, actually still running old config."

The API is for the local lab only. The POST endpoint has no authentication and Redis has no ACL in this example; do not publish this stack as-is to the Internet.

## 6. Nginx Gateway: Using Service Hostname and Handling Changing API IPs

With Nginx, a simple block like:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

may resolve `api` once when Nginx loads its config. Once Compose recreates the API container with a new IP, Nginx can hold onto the old upstream IP and return 502 until reloaded. That is an operational consequence **separate** from which service gets recreated.

To make the lab repeatable without manual reloads after every API IP change, we use a variable in `proxy_pass` and Docker's embedded DNS resolver. File `nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Docker embedded DNS inside user-defined networks.
    resolver 127.0.0.11 valid=5s ipv6=off;
    resolver_timeout 3s;

    location /api/ {
        set $api_host "api:8000";

        # Rewrite /api/info to /info for server.py.
        rewrite ^/api/(.*)$ /$1 break;

        # proxy_pass uses a variable WITHOUT a URI;
        # uses the URI rewritten above.
        proxy_pass http://$api_host;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

This configuration fits the lab's **Docker Compose user-defined network**, where Docker DNS is typically `127.0.0.11`. The variable-based resolver/`proxy_pass` behaves **differently** from a static `proxy_pass` with a trailing `/`; hence an explicit `rewrite ... break` ensures the backend receives `/info` instead of `/api/info`.

Dynamic DNS only mitigates stale-IP problems; **it does not guarantee a ready backend** during the window when the API is stopped/recreated. The resolver still caches briefly and in-flight requests can fail. Production needs proper proxy/service discovery, retries/backoff, readiness/traffic draining, and controlled release pipelines.

### `site/index.html` File

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose single-host rollout</title>
</head>
<body>
  <h1>Compose single-host rollout</h1>
  <p>API image and runtime configuration can be updated independently.</p>
  <pre id="info">Loading /api/info ...</pre>
  <script>
    fetch("/api/info")
      .then(response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(value => {
        document.getElementById("info").textContent =
          JSON.stringify(value, null, 2);
      })
      .catch(error => {
        document.getElementById("info").textContent =
          "Error: " + error.message;
      });
  </script>
</body>
</html>
~~~

The browser loads HTML from the gateway and calls the API on the **same origin** `http://127.0.0.1:8080`, without publishing a separate API port on the host.

## 7. `compose.yaml` File — Shared Model of the Single-Host Stack

~~~yaml
services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  api:
    image: "${API_IMAGE:?Set API_IMAGE in the deployment env file}"
    environment:
      APP_MESSAGE: "${APP_MESSAGE:?Set APP_MESSAGE in the deployment env file}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    read_only: true
    tmpfs:
      - /tmp
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s
    stop_grace_period: 10s

  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/api/healthz || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    environment:
      EXPECTED_VERSION: "${EXPECTED_VERSION:-v1}"
      EXPECTED_MESSAGE: "${EXPECTED_MESSAGE:-welcome-v1}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]

networks:
  backend:

volumes:
  redis_data:
~~~

### Reading Compose by Responsibility

| Service | Image | Network | Host Port | Primary Change in Lab |
|---|---|---|---|---|
| `redis` | `redis:7.4-alpine` | `backend` | None | Image/config unchanged across API updates. |
| `api` | `${API_IMAGE}` | `backend` | None | Image and `APP_MESSAGE` change. |
| `gateway` | `nginx:1.27-alpine` | `backend` | `127.0.0.1:8080→80` | Unchanged in API scenarios; proxies to API. |
| `smoke` | `python:3.12-alpine` | `backend` | None | One-shot tester, runs only when profile/target is invoked. |

**What stays unchanged in standard scenarios:**

- No edits to `compose.yaml`, network definition, Redis image, or Redis volume.
- Do not enable `depends_on.restart: true`, so Compose is not instructed to restart gateway whenever Compose updates the API.
- Do not pass `--always-recreate-deps` or `--force-recreate`, as those flags widen the scope of changes.
- Redis keeps named volume `redis_data`. When the API is recreated, Redis **does not need** to be deleted or recreated for the API to use the new image/config.

**Note:** When running Compose with mutable registry image tags and pulling all services, Redis/Nginx images can also update even though YAML did not change. This lesson intentionally builds **only the API** locally and skips pulling base images on each rollout so measurements stay clear.

## 8. Smoke Test Verifying Version, Config, and Data Together

File `tests/smoke.py`:

~~~python
import json
import os

from urllib.request import Request, urlopen

BASE = "http://gateway"


def call(path, method="GET"):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        method=method,
    )
    with urlopen(request, timeout=8) as response:
        assert response.status == 200, response.status
        return json.load(response)


def main():
    expected_version = os.environ["EXPECTED_VERSION"]
    expected_message = os.environ["EXPECTED_MESSAGE"]

    info = call("/api/info")
    assert info["version"] == expected_version, info
    assert info["message"] == expected_message, info

    before = call("/api/counter")["counter"]
    after = call("/api/counter", method="POST")["counter"]
    assert after == before + 1, (before, after)

    print(
        "smoke passed",
        json.dumps(info, ensure_ascii=False),
        f"counter={after}",
        flush=True,
    )


if __name__ == "__main__":
    main()
~~~

The smoke test runs **from a separate container through the gateway** and performs:

1. `GET /api/info` to check the active image version and runtime configuration.
2. `GET /api/counter` to read Redis state.
3. `POST /api/counter` to prove state writes work.
4. Assert the counter increments by exactly 1, without assuming the volume starts at 0.

This separates three checks: whether the new image is running, whether the new config applied, and whether Redis data communication works.

This test does **not** prove zero downtime or Redis backup/restore. It verifies only the HTTP/Redis path and expected values at execution time.

## 9. Four Env Files to Isolate Each Change Factor

### 9.1. Baseline `.env.v1`

~~~dotenv
API_IMAGE=rollout-api:v1
APP_MESSAGE=welcome-v1
EXPECTED_VERSION=v1
EXPECTED_MESSAGE=welcome-v1
WEB_PORT=8080
~~~

### 9.2. Config-Only Change `.env.config-only`

~~~dotenv
API_IMAGE=rollout-api:v1
APP_MESSAGE=welcome-config-only
EXPECTED_VERSION=v1
EXPECTED_MESSAGE=welcome-config-only
WEB_PORT=8080
~~~

### 9.3. Image-Only Change `.env.image-only`

~~~dotenv
API_IMAGE=rollout-api:v2
APP_MESSAGE=welcome-config-only
EXPECTED_VERSION=v2
EXPECTED_MESSAGE=welcome-config-only
WEB_PORT=8080
~~~

Moving from **config-only** to **image-only**, `APP_MESSAGE` remains `welcome-config-only`; only `API_IMAGE` changes from `v1` to `v2`. The `EXPECTED_*` variables affect only the **temporary smoke test container**, not the `api` or `redis` services directly.

### 9.4. Both Image and Config Changed `.env.v2`

~~~dotenv
API_IMAGE=rollout-api:v2
APP_MESSAGE=welcome-v2
EXPECTED_VERSION=v2
EXPECTED_MESSAGE=welcome-v2
WEB_PORT=8080
~~~

To isolate the **changing both in a single `up`** scenario, the lab explicitly resets the API to `.env.v1` before jumping straight to `.env.v2`, rather than stepping from `.env.image-only`.

### Note on Precedence

`docker compose --env-file .env.v2` provides interpolation values when Compose parses the model; variables with the same names exported in the shell can override values from this file. If `/api/info` differs from expectations, inspect the **effective model** and non-sensitive shell variables. Do not assume `.env.v2` existing guarantees its values won.

In this lab, `API_IMAGE`/`APP_MESSAGE` are non-sensitive values. Never treat `--env-file` as a secret vault.

## 10. Build Two Local API Images Before Rollout

From `compose-single-host-rollout`:

~~~bash
docker version
docker compose version
docker context show

docker build \
  --build-arg APP_VERSION=v1 \
  -t rollout-api:v1 \
  -f api/Dockerfile \
  api

docker build \
  --build-arg APP_VERSION=v2 \
  -t rollout-api:v2 \
  -f api/Dockerfile \
  api
~~~

Inspect both images:

~~~bash
docker image inspect rollout-api:v1 --format 'v1 image ID={{.Id}}'
docker image inspect rollout-api:v2 --format 'v2 image ID={{.Id}}'
~~~

Expect distinct image IDs due to `APP_VERSION` inside the image. If both builds share the same ID, check whether `--build-arg` was passed accurately, whether the build ran on the expected daemon/context, and whether image tags point to the intended artifacts.

**Local tags can still be overwritten.** They are only a lab convenience for observation. For staging/prod, build in CI, push artifacts with verified digests, validate provenance/signatures per policy, and use **immutable image references** rather than relying on two local tags on one host.

## 11. Standardize Compose Invocations to Avoid Touching the Wrong Project

In Bash, define a helper for the lab session:

~~~bash
dc() {
  local env_file="$1"
  shift
  docker compose \
    -p rollout-lab \
    --env-file "$env_file" \
    -f compose.yaml \
    "$@"
}
~~~

From here:

~~~bash
dc .env.v1 config -q
dc .env.v1 config --services
dc .env.v1 config --images
~~~

`-p rollout-lab` ensures you stay on the same project as you switch env files. **Do not change the project name between steps** and then compare container IDs: different projects create separate containers and volumes even with identical configs.

Before major operations, check `docker context show` to ensure Docker CLI targets the authorized host. `-p` only groups resources inside one daemon; it does **not** prevent operating on the wrong daemon from another context.

### Container State Snapshot Helper

~~~bash
snapshot() {
  local env_file="$1"
  local service cid

  echo "=== snapshot with $env_file ==="
  dc "$env_file" ps -a

  for service in redis api gateway; do
    cid="$(dc "$env_file" ps -q "$service")"

    if [ -z "$cid" ]; then
      echo "$service: no running container"
      continue
    fi

    docker inspect --format \
      '{{.Name}} id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
      "$cid"
  done
}
~~~

Fields to read:

| Field | Meaning |
|---|---|
| `.Id` | Container identity. **An ID change** proves a new container was created. |
| `.Image` | Actual image ID currently used by the container. |
| `.Config.Image` | Image reference when the container was created; the tag could be reassigned later. |
| `.Created` | Creation time of the **container instance**, changes on recreate. |
| `.State.StartedAt` | Most recent process start time; changes on restart, even inside the same container. |
| `.RestartCount` | Recorded runtime restart count, not a "how many times deployed" counter. |

Not every process change alters the container ID. Conversely, an ID change **alone does not prove** the app has the right version or is ready.

### Capture Effective Configuration Too

~~~bash
dc .env.v1 config -q
dc .env.v1 config
~~~

`config` output shows the **interpolated and normalized** model, helpful for checking `api.image`, `api.environment.APP_MESSAGE`, host ports, volumes, and healthchecks. In real environments, `config` may print interpolated sensitive values—never upload raw output to public artifacts without filtering.

## 12. Scenario A — Initial Startup from Image v1

From the project directory, after building both images:

~~~bash
dc .env.v1 config -q
dc .env.v1 up -d --no-build
dc .env.v1 ps -a
dc .env.v1 logs --timestamps --no-color --tail=60 redis api gateway

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/counter

dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

If host port 8080 is already used by another app, stop and inspect its owner; you may switch to another free loopback port, **but keep `WEB_PORT` consistent across all env files** for every scenario.

Expected `/api/info` response:

~~~json
{
  "version": "v1",
  "message": "welcome-v1"
}
~~~

`/api/counter` returns an integer, and smoke increments it by one. A fresh Redis volume typically starts at 0, though **never assert 0 as a strict requirement**, as an older volume for the same project might already exist.

### Capture IDs Before Updating

~~~bash
redis_before="$(dc .env.v1 ps -q redis)"
api_before="$(dc .env.v1 ps -q api)"
gateway_before="$(dc .env.v1 ps -q gateway)"

printf 'redis_before=%s\n' "$redis_before"
printf 'api_before=%s\n' "$api_before"
printf 'gateway_before=%s\n' "$gateway_before"
~~~

In the default lab, the three variables hold three distinct, **non-empty** container IDs after clean startup. We will compare against them in the next steps.

### Why Use `--no-build`?

This lesson's `compose.yaml` **declares no `build` section for `api`**. We explicitly built `rollout-api:v1` and `rollout-api:v2` with `docker build`. `--no-build` underscores that deploy uses pre-built images without triggering implicit builds.

On staging/prod, the same principle applies: **deliver pre-built/published/digest-approved images to the host first**, then run `up` against the target config. Never build uncontrolled source code directly on a production host.

## 13. Scenario B — Config-Only Change, Image Remains v1

First, compare:

| Variable | `.env.v1` | `.env.config-only` |
|---|---|---|
| `API_IMAGE` | `rollout-api:v1` | **Unchanged `rollout-api:v1`** |
| `APP_MESSAGE` | `welcome-v1` | **Changed to `welcome-config-only`** |
| `EXPECTED_VERSION` | `v1` | `v1` |
| `EXPECTED_MESSAGE` | `welcome-v1` | `welcome-config-only` |
| `WEB_PORT` | `8080` | `8080` |

Note `EXPECTED_MESSAGE` is passed only to `smoke` during its one-shot run; the API does not receive it. The changed setting for the **API service** is specifically `APP_MESSAGE`.

### 13.1. Verify Target Model

~~~bash
dc .env.config-only config -q
dc .env.config-only config
~~~

In the effective output, verify:

~~~text
api.image = rollout-api:v1
api.environment.APP_MESSAGE = welcome-config-only
~~~

These two lines **express the expected outcome**, not verbatim YAML syntax printed by `config`. You do not need to edit the Dockerfile or rebuild the image to change a config string.

### 13.2. Apply Config to Container

~~~bash
dc .env.config-only up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info

dc .env.config-only --profile tests run --rm -T smoke
snapshot .env.config-only
~~~

Expected result:

~~~json
{
  "version": "v1",
  "message": "welcome-config-only"
}
~~~

### 13.3. Compare Container IDs

~~~bash
redis_after_config="$(dc .env.config-only ps -q redis)"
api_after_config="$(dc .env.config-only ps -q api)"
gateway_after_config="$(dc .env.config-only ps -q gateway)"

printf 'Redis same?  %s\n' "$([ "$redis_before" = "$redis_after_config" ] && echo yes || echo no)"
printf 'API same?    %s\n' "$([ "$api_before" = "$api_after_config" ] && echo yes || echo no)"
printf 'Gateway same?%s\n' "$([ "$gateway_before" = "$gateway_after_config" ] && echo yes || echo no)"
~~~

**Expected with Compose and the standard lab:**

- **API:** container ID **changed**, because the runtime environment changed and required a new container. `.Image` still points to the v1 image ID.
- **Redis:** container ID **unchanged**, because Redis image/config did not change.
- **Gateway:** container ID **unchanged**, because gateway config/image did not change and we did not enable `depends_on.restart: true` to restart gateway on API updates.
- **Smoke:** temporary test container created during `run --rm` and removed afterward; not a resident service for the ID comparison above.

If an ID differs from expectations, do not force theory over facts. Check `config`, `ps -a`, Docker events/logs, Compose version, and whether someone else modified the same project/daemon.

### Why Doesn't `restart api` Replace This Scenario?

`APP_MESSAGE` is an environment variable injected when the container is created. If you switch `.env.v1` to `.env.config-only` and only run:

~~~bash
dc .env.config-only restart api
~~~

Compose **does not recreate the container from the new environment** under `restart` semantics. The process restarts with the environment already saved inside the old container. In this lab, only `up` reconciles the new model and recreates where needed.

## 14. Scenario C — Image-Only Change, Keeping Runtime Message

Here `.env.image-only` comes into play. From the prior **config-only** state, it changes only the API image from `v1` to `v2`.

### 14.1. Verify Image v2 Is Available

~~~bash
docker image inspect rollout-api:v2 --format '{{.Id}}'
dc .env.image-only config -q
dc .env.image-only config --images
~~~

`docker image inspect` confirms the local tag resolves to a readable image ID; it **does not prove the image came from trusted CI**. This lab uses the image you built locally.

### 14.2. Update Image

~~~bash
dc .env.image-only up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info

dc .env.image-only --profile tests run --rm -T smoke
snapshot .env.image-only
~~~

Expected result:

~~~json
{
  "version": "v2",
  "message": "welcome-config-only"
}
~~~

This point is crucial: **the image version changed while the runtime message did not**. Checking only `/api/info.version` misses whether a runtime flag/config is right; checking only `message` misses which binary/image is running.

### 14.3. Compare States

~~~bash
api_after_image="$(dc .env.image-only ps -q api)"
redis_after_image="$(dc .env.image-only ps -q redis)"
gateway_after_image="$(dc .env.image-only ps -q gateway)"

printf 'API recreated since config-only? %s\n' \
  "$([ "$api_after_config" != "$api_after_image" ] && echo yes || echo no)"

printf 'Redis stayed? %s\n' \
  "$([ "$redis_after_config" = "$redis_after_image" ] && echo yes || echo no)"

printf 'Gateway stayed? %s\n' \
  "$([ "$gateway_after_config" = "$gateway_after_image" ] && echo yes || echo no)"
~~~

**Expected:**

- API has a new ID and `.Image` points to the `rollout-api:v2` image ID.
- Redis and gateway did not need recreation.
- The Redis counter remains intact; each smoke run increments it once more.

If `docker compose up` reports "running" yet the response remains `v1`, check image ref, image ID, env-source precedence, context, and container ID. Do not try fixing it by deleting the Redis volume: Redis does not determine the API version.

## 15. Scenario D — Changing **Both** Image v1→v2 and Config v1→v2 Together

The previous two scenarios isolated individual factors. In real deployments, a release typically brings **both a reviewed image and reviewed runtime configuration**. To illustrate that exact situation, first return the API to the known `v1` baseline:

~~~bash
dc .env.v1 config -q
dc .env.v1 up -d --no-build
dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

Capture IDs of the API and stable services:

~~~bash
api_v1_before_release="$(dc .env.v1 ps -q api)"
redis_v1_before_release="$(dc .env.v1 ps -q redis)"
gateway_v1_before_release="$(dc .env.v1 ps -q gateway)"
~~~

Now compare the two files:

| Value | Before | After |
|---|---|---|
| `API_IMAGE` | `rollout-api:v1` | **`rollout-api:v2`** |
| `APP_MESSAGE` | `welcome-v1` | **`welcome-v2`** |
| `EXPECTED_VERSION` | `v1` | `v2` |
| `EXPECTED_MESSAGE` | `welcome-v1` | `welcome-v2` |
| `WEB_PORT` | `8080` | **Unchanged** |
| Redis image/volume | Redis `7.4` + `redis_data` | **Unchanged** |
| Nginx image/config | Nginx `1.27` + same bind-mounted config | **Unchanged** |

### 15.1. Why Use a **Single** `up`?

Operational reason: instead of updating config first and image second—creating two API interruptions—prepare both inputs completely, validate the target model, and let Compose reconcile **once**.

~~~bash
dc .env.v2 config -q
dc .env.v2 config --images
dc .env.v2 up -d --no-build
~~~

In this lab, API is the service whose image/config changed. Compose creates a new API container from the v2 model when needed, avoiding an intermediate API container holding only half the release.

**Do not treat "a single `up`" as a distributed transaction with automatic rollback.** Compose may finish several steps before another service fails. When deploying multiple services, capture state and maintain a recovery plan.

### 15.2. Observe Results

~~~bash
curl -i http://127.0.0.1:8080/api/healthz
curl -i http://127.0.0.1:8080/api/info

dc .env.v2 --profile tests run --rm -T smoke
snapshot .env.v2
~~~

Expected:

~~~json
{
  "version": "v2",
  "message": "welcome-v2"
}
~~~

Compare IDs:

~~~bash
api_v2_after_release="$(dc .env.v2 ps -q api)"
redis_v2_after_release="$(dc .env.v2 ps -q redis)"
gateway_v2_after_release="$(dc .env.v2 ps -q gateway)"

printf 'API recreated? %s\n' \
  "$([ "$api_v1_before_release" != "$api_v2_after_release" ] && echo yes || echo no)"

printf 'Redis same? %s\n' \
  "$([ "$redis_v1_before_release" = "$redis_v2_after_release" ] && echo yes || echo no)"

printf 'Gateway same? %s\n' \
  "$([ "$gateway_v1_before_release" = "$gateway_v2_after_release" ] && echo yes || echo no)"
~~~

### 15.3. Expected Outcome Matrix Across Four Scenarios

| Stage | API Image | Runtime Message | API ID | Redis ID | Gateway ID |
|---|---|---|---|---|---|
| Initial `.env.v1` | v1 | `welcome-v1` | Created | Created (if new project) | Created (if new project) |
| `.env.config-only` | v1 | `welcome-config-only` | **Changed** | Kept | Kept |
| `.env.image-only` | v2 | `welcome-config-only` | **Changed** | Kept | Kept |
| Return to `.env.v1` | v1 | `welcome-v1` | **Changed** | Kept | Kept |
| Jump straight to `.env.v2` | v2 | `welcome-v2` | **Changed** | Kept | Kept |

This predicts behavior for **a single host and this exact lab configuration**, not a universal promise that every Compose release preserves dependencies in all cases. Enabling other flags/fields or updating base images can yield different results; always verify actual IDs.

## 16. Distinguishing Restart, Recreate, and Commonly Misused Commands

### 16.1. `docker compose restart api`

~~~bash
dc .env.v2 restart api
~~~

- Stops/restarts the process in the existing API container.
- Container ID normally **stays unchanged**.
- `.State.StartedAt` updates, while `.Created` and `.Image` stay from the old container.
- Does not reload Compose configs into the container as a fresh container.
- Does not swap the image used by the container, even if the local tag now points to a new image ID.

**Use cases:** restarting a process after a glitch or after updating a bind-mounted file read only at startup, when confirmed appropriate. Never use to deploy new images or configs.

### 16.2. `docker compose up -d`

~~~bash
dc .env.v2 up -d --no-build
~~~

- Compares service configs/images against existing containers.
- Creates missing containers, recreates containers whose image or config requires updating.
- Can leave unchanged service containers untouched.
- Does not turn a single host into a rolling-update/zero-downtime system by default.
- An exit code of 0 alone does not guarantee the API works properly; verify readiness and smoke tests.

### 16.3. `--force-recreate`

~~~bash
dc .env.v2 up -d --no-build --force-recreate api
~~~

Use when you genuinely need a fresh container even though the model did not change—for example, recovering from a specific container state. **Do not use by default** on every deployment if your goal is minimizing downtime and avoiding disturbing stable services.

This flag applies to targeted services and may interact with dependencies per Compose rules. To limit dependency involvement when dependencies are already ready, consider `--no-deps`.

### 16.4. `--no-recreate`

~~~bash
dc .env.v2 up -d --no-build --no-recreate
~~~

This flag prevents Compose from recreating existing containers even if the model or image changed. Useful when preserving existing instances is desired, **yet counterproductive for rolling out new versions** that require container replacement.

Never conclude "deploy succeeded" just because a command with `--no-recreate` exited 0; `/api/info` may still serve the old release.

### 16.5. `--no-deps`

~~~bash
dc .env.v2 up -d --no-build --no-deps api
~~~

Targets only the API and skips starting dependencies from `depends_on` in that invocation. This can **narrow the blast radius** on an already healthy stack, provided:

- Redis is already ready beforehand.
- The API may still be recreated and briefly interrupted.
- The gateway must handle updated upstream IPs; the lab uses dynamic DNS, which not every Nginx config supports.
- Never use `--no-deps` to bypass missing or unhealthy dependencies.

### 16.6. `--no-build`, `build`, and `pull`

~~~bash
docker build -t rollout-api:v2 \
  --build-arg APP_VERSION=v2 \
  -f api/Dockerfile api

dc .env.v2 up -d --no-build
~~~

In the lab, `docker build` prepares the image; `up` uses it. In production, replace local builds with:

~~~bash
# Template: image already published and env file points to approved digest.
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml pull api

docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml up -d --no-build
~~~

These production commands are **templates**: `.env.production` does not exist in the lab, the image must exist in the registry, and permissions/context/ingress must be verified beforehand.

**Pull does not recreate.** If `docker compose pull api` downloads a new image under the same tag, the old API container keeps running the image ID recorded at creation until a matching `up` recreates it. Conversely, if neither image nor config changed, `up` can leave the container untouched.

### 16.7. Not All Image Tags Are Immutable

The tag `rollout-api:v2` can be rebuilt or reassigned to another image. When the same tag points to a new image ID, Compose can detect the difference and recreate the container on `up`. **Matching tag names do not prove binaries did not change.**

For tightly controlled releases, use verified registry digests:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<verified-digest>"
~~~

This is an illustrative snippet; replace the digest placeholder with an actual value. Local Docker image IDs, registry manifest digests, and multi-platform manifest list digests must be interpreted in their exact contexts rather than treating every `sha256` string as identical.

## 17. Why Can Changing One Service Affect Another Service?

### 17.1. Dependencies in Compose

In the lab:

~~~yaml
services:
  api:
    depends_on:
      redis:
        condition: service_healthy

  gateway:
    depends_on:
      api:
        condition: service_healthy
~~~

Starting from an empty project, Compose orders startup using these relationships and `service_healthy` conditions. When **the API is already running and gets recreated**, distinguish carefully:

- Compose stops and recreates the API due to its new image/config.
- Redis does not need recreation if Redis image/config stayed the same.
- Gateway has no config/image change, so it usually retains its existing container instance.
- Gateway can **experience transient HTTP errors** while the API is unready, even though the Nginx container itself was not recreated.
- Gateway's healthcheck in the lab queries `/api/healthz`, so gateway may also temporarily report `unhealthy` while the backend is down.

That last point is vital: **an un-recreated container does not mean the user-facing layer stays unaffected**.

### 17.2. `depends_on.restart: true` Differs from Container Restart Policies

Some Docker Compose versions support long-form dependency syntax:

~~~yaml
services:
  gateway:
    depends_on:
      api:
        condition: service_healthy
        restart: true
~~~

This is an **optional example**, not present in the lab. `restart: true` **inside `depends_on`** instructs Compose to restart the dependent during certain Compose-driven updates/restarts of the dependency; it is not a service restart policy and does not automatically restart dependents for every daemon-driven crash restart of a dependency.

Comparison:

| Setting | Meaning |
|---|---|
| `services.api.restart: unless-stopped` | Docker Engine policy restarting the API when its process exits / per runtime conditions. |
| `services.gateway.depends_on.api.restart: true` | Orchestration link when Compose actively updates/restarts `api`, subject to Compose version support. |
| `services.gateway.depends_on.api.condition: service_healthy` | Startup readiness condition; does not keep the backend healthy forever. |

If you enable `depends_on.restart: true` or pass `up --always-recreate-deps`, **the restart/recreation scope can be wider** than in the lab. In operations, inspect container IDs and events to distinguish whether a dependent was restarted or recreated—those two operations are not identical.

### 17.3. Backend IP Changes; Proxy May Cache the Old IP

Docker Compose attaches services to a network and provides DNS for hostname `api`. When the API container is recreated, it can get a new IP. Static Nginx upstreams that resolve names only at startup can keep the old IP and return 502.

The lab uses:

~~~nginx
resolver 127.0.0.11 valid=5s ipv6=off;
set $api_host "api:8000";
proxy_pass http://$api_host;
~~~

alongside `rewrite` so Nginx re-resolves the hostname per defined TTL. When using different configs, test path rewriting and DNS caching carefully. Do not assume "service hostname stayed the same" means every process automatically picks up the new IP without config adjustments.

### 17.4. Healthchecks Do Not Make Recreation Atomic

Healthchecks verify when the new API is ready at probe time. They do not keep a second copy serving all old requests while the first copy is stopped. Requests traversing the gateway as the API gets replaced can fail, time out, or reset.

For single-host deployments, zero-interruption strategies usually require **multiple instances**, proxy/load-balancer coordination, connection draining, true readiness, backward-compatible data/schemas, and suitable orchestration. Default Compose `up -d` does not automatically deliver rolling deployments with zero-downtime guarantees.

## 18. Updating Ports, Mounts, Healthchecks, and File Contents

The lab primarily changes API image/config, though real runbooks update many other fields. Know which edits require recreation.

### 18.1. Changing the Gateway Host Port

Suppose you change `WEB_PORT=8080` to `WEB_PORT=8081` in a new env file. On `up`, `gateway.ports` changes, so Compose can recreate gateway to bind the new mapping.

Do not do this:

~~~bash
dc .env.v2 restart gateway
~~~

expecting Docker to change host port mappings. `restart` does not recreate the container with new port bindings; run `up` with the target model.

Verify afterward:

~~~bash
dc .env.v2 port gateway 80
~~~

When switching ports in a new env file, invoke the helper **with that exact new file**. Do not rely on old ports documented elsewhere.

### 18.2. Editing Contents of a Bind-Mounted Nginx Config

If you only edit `nginx/default.conf` without changing the mount source/target in YAML, Compose may see no difference in the service config hash. Nginx also does not reload automatically merely because the host file changed.

While gateway is running:

~~~bash
dc .env.v2 exec -T gateway nginx -t
dc .env.v2 exec -T gateway nginx -s reload
~~~

Test real requests after reloading. If a bad config prevents gateway from starting, inspect `docker compose logs gateway`, fix the host source file, and start per runbook. Never edit files directly inside a container expecting them to survive recreation.

### 18.3. Changing Mount Paths or Targets

Changing `./site/index.html:/usr/share/nginx/html/index.html:ro` to a different source or target in the Compose model alters container configuration and normally triggers service recreation. Changing the **contents** of `site/index.html` at the same bind mount lets Nginx serve the new content without changing the container ID.

This illustrates why **changing a file** and **changing a mount declaration** are two different events to Compose.

### 18.4. Changing Command, Entrypoint, or Environment

Changing the API command, user, or runtime environment generally requires a new container under the effective model. `restart` alone keeps using the configuration captured at container creation.

If an entrypoint script baked inside the image changes while the old image/container runs, you must build/pull the new image and reconcile via `up`; editing host source files does not alter an already built image.

### 18.5. Changing Healthcheck

Updating `healthcheck` in the service model can trigger recreation to apply the new `Config.Healthcheck`. Never **remove a healthcheck to hide readiness failures**; any probe change must have clear justification and testing.

Editing the contents of a host-mounted healthcheck script differs from editing YAML healthcheck fields: the check process may read the updated script without Compose viewing the model as changed, depending on mount/invocation. Always verify both effective config and actual health logs.

## 19. Redis Volumes and Data Preservation During API Updates

### 19.1. What Survives API Recreation?

Redis declares:

~~~yaml
services:
  redis:
    volumes:
      - redis_data:/data

volumes:
  redis_data:
~~~

Across this lesson's scenarios, **the Redis container does not need to be recreated**, so its volume remains untouched. The counter incremented by smoke tests stays in Redis and remains readable after every API change.

Verify:

~~~bash
curl -fsS http://127.0.0.1:8080/api/counter

dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=80 redis
~~~

Redis enables AOF persistence via its command. Even so, **a named volume is not a backup**, and a small smoke test does not prove durability across every crash, power loss, or disk-full event. Production still needs backup/restore verification and proper data durability policies.

### 19.2. What If Redis Itself Is Recreated?

If you update the Redis image, command, or Redis config and `up` recreates the Redis service, named volume `redis_data` can still reattach to the new container as long as volume settings, project name, and actual data were not deleted.

However, **data/format compatibility** across Redis versions must be evaluated. Changing the Redis image is a data-service change carrying separate risks and should not be bundled blindly into every API release.

### 19.3. Why Avoid `down -v` When Updating the API?

~~~bash
# DO NOT use as a standard deploy command if data must be preserved:
docker compose down -v
~~~

`-v` can delete Compose-managed named volumes, wiping Redis data. Similarly, `docker volume prune` or `docker system prune` on a shared daemon can destroy resources belonging to other stacks.

A new API release **has no reason** to delete the Redis volume if the schema/data contract has not changed. If an incompatible migration is needed, create a dedicated migration/backup/rollback plan—never treat wiping data as a "clean deployment."

### 19.4. Do Not Mix Runtime Secrets with Image Registry Credentials

The lab needs no Redis password because it runs on an isolated local network for learning. In production, Redis/DB and API need dedicated authentication, secrets, and access controls.

If the Compose model changes how a secret is granted or its mount path, affected services may need recreation/reloading to pick up the new configuration. However, **editing secret contents** or rotating backend credentials also depends on mount mechanics and how the app reads/reloads them; do not treat `up` as a complete rotation mechanism.

Registry credentials for pulling private images belong in the Docker CLI/daemon workflow—never put them into `services.api.environment` just to pull images.

## 20. Rollback: Reverting **Both** Image and Config to the **Same** Known-Good Release

A common rollback mistake is reverting only the image reference while leaving the broken release's config active. For instance, reverting the API image to `v1` while leaving `APP_MESSAGE=welcome-v2` can cause code/config mismatches in real systems.

In this lab, `.env.v1` defines a previously tested **image + runtime config pair**. If v2 fails and `rollout-api:v1` remains available locally:

~~~bash
# Capture evidence before replacing containers again.
dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=100 api redis gateway

# Verify rollback model.
dc .env.v1 config -q
dc .env.v1 config --images

# Reconcile API image and message back to v1.
dc .env.v1 up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info
dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

Expected `/api/info`:

~~~json
{
  "version": "v1",
  "message": "welcome-v1"
}
~~~

The API is recreated **once more** to restore the v1 image/config. Redis and gateway keep their existing containers. The Redis counter does **not** rewind to its pre-v2 value; smoke tests run in between still incremented it.

### Application Rollback Does Not Equal Data Rollback

If v2 ran database migrations, wrote state in a new schema, or emitted events to other systems, merely reverting the image/config to v1 may not be safe. Evaluate:

- Can API v1 understand the data/schema written by v2?
- Were migrations backward-compatible (expand-contract), or is a forward fix required?
- Would restoring a backup lose valid transactions committed after v2 went live?
- Are other workers/clients/caches already relying on the v2 API contract?
- Must writes be paused, traffic quiesced, or change approvals obtained?

In the lab, Redis holds only a simple counter, so rolling back image/config requires no migration. **Never generalize that simplicity to SQL systems or production workloads.**

### Retain Prior Images Long Enough to Roll Back

On a single host, rollback works only if the referenced image remains pullable/readable and pull credentials remain valid. Never wipe old images right after deploy with `docker image prune -a` or overwrite tag `v1` with a new image.

In production, record approved digests for both prior and current releases, verify registry retention and pull access, and consider retaining prior images locally during the rollback window. Never treat copying the Docker image cache as a data backup strategy.

## 21. Uptime Impact During Updates on a **Single Host**

### 21.1. `up -d` Can Cause a Service Gap

When a running API container is replaced by a new one, Compose may:

1. Ask the old process to stop.
2. Wait through the grace period or force-stop if the process does not exit.
3. Remove the old container and create a new container with the target image/config.
4. Attach the new container to networks/mounts and start the process.
5. Wait for dependency/healthcheck conditions per operation and Compose version.

During that interval, the gateway may still be running yet **lack a healthy upstream API to handle requests**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Nginx gateway
    participant O as API v1 container
    participant P as Compose
    participant N as API v2 container
    participant R as Redis

    C->>G: GET /api/info
    G->>O: HTTP v1
    O-->>G: 200 v1
    G-->>C: 200 v1
    P->>O: stop/recreate
    Note over G,O: Upstream may be unavailable
    C->>G: GET /api/info
    G-->>C: May 502/503 or timeout
    P->>N: create & start v2
    N->>R: PING
    R-->>N: PONG
    N-->>P: healthcheck ready
    C->>G: GET /api/info
    G->>N: HTTP v2
    N-->>G: 200 v2
    G-->>C: 200 v2
~~~

This diagram illustrates **possible behavior**, not a measured runtime trace. Exact operation order and dependency handling vary by model, Compose version, and flags. **What cannot be promised** is that every client request succeeds across the update command.

### 21.2. Healthchecks Are Not Traffic Draining

A healthcheck confirms when a probe passes; it does not keep the old API serving until the new one is ready. If the gateway keeps sending requests to the old API IP just as it is removed, requests fail. The lab uses dynamic DNS to avoid long-lived stale-IP errors, yet an interruption window can still occur.

For user-heavy systems, consider:

- Two or more instances so backends never drop to zero simultaneously.
- Reverse proxies/load balancers supporting endpoint updates and removing unready instances.
- Draining in-flight requests, graceful SIGTERM handling, and tuned timeouts.
- Backward compatibility across APIs, schemas, and data while two versions coexist.
- Externalized session/state and idempotency for retried requests.
- Monitoring 5xx rates/latency and rollback triggers.

These techniques go beyond default single-host Compose rollouts. You can build partial mechanisms on one host with proxies, multiple instances, and custom scripts, yet **Compose does not inherently provide HA rolling-deployment orchestration like a dedicated platform**. The host also remains a single point of failure.

### 21.3. Graceful Shutdown Must Be Implemented by the Application

`stop_grace_period: 10s` in the lab is the duration Compose/Docker may wait after a stop signal before force-killing. It **does not automatically implement** graceful shutdown inside the Python process.

The lab API uses Python's simple standard server for readability, lacking request draining or sophisticated signal handling. Production servers/runtimes must handle signals, close listeners cleanly, finish in-flight work, reject new requests, and exit with appropriate codes.

### 21.4. Restart Policies Are Not Rollout Mechanisms

`restart: unless-stopped` helps restart a container when its process exits per policy. It does not pull new images or apply edited environments. A process crash/restart preserves the **same container ID, same image ID, and same runtime env**, completely different from recreation via `up`.

## 22. Readiness, Health, and Exit Codes: Never Rely Only on `up` Returning 0

Verify four separate questions:

| Signal | Meaning | Pitfall to Avoid |
|---|---|---|
| `docker compose up -d` exit code 0 | Reconcile/start command finished per CLI semantics. | Not equivalent to a business smoke test. |
| `docker compose ps -a` | Whether containers are running, exited, or their health status. | Running does not guarantee the API serves the right version. |
| API/gateway healthcheck | HTTP/Redis probe passed at check time. | May test only one endpoint, missing release config. |
| `smoke.py` exit code | Whether version/message/counter assertions passed. | Only proves tested cases, not zero interruption. |

### Post-Deploy Checks

~~~bash
dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=100 api gateway redis
dc .env.v2 port gateway 80

curl -i http://127.0.0.1:8080/api/healthz
curl -i http://127.0.0.1:8080/api/info

dc .env.v2 --profile tests run --rm -T smoke
~~~

If your Compose version supports `docker compose up --wait`, that flag can wait for services to reach running/healthy per model instead of fixed `sleep` scripts. However, **`--wait` does not replace smoke tests** asserting versions and configs; check `docker compose up --help` on your runner first.

### Read Service-Specific Logs

~~~bash
dc .env.v2 logs --timestamps --no-color --tail=80 api
dc .env.v2 logs --timestamps --no-color --tail=80 gateway
dc .env.v2 logs --timestamps --no-color --tail=80 redis
~~~

For a `502` after recreation, distinguish:

- Is the API actually stopped or not listening on port 8000?
- Is the API unhealthy because of Redis?
- Did Nginx fail to resolve `api` or retain a stale IP per config?
- Is the `/api/info` → `/info` rewrite working?
- Did the API v2 process crash at startup due to missing environment variables?
- Did the gateway healthcheck simply check too early?

Never run `docker compose down -v` or reset Redis just over a proxy 502 error.

## 23. Limiting Update Scope and Preserving Reproducibility

### 23.1. Target Specific Services to Reduce Blast Radius

If API is the only changed service and dependencies are already healthy, consider:

~~~bash
dc .env.v2 up -d --no-build --no-deps api
~~~

Then test HTTP via gateway and check logs. This avoids actively reconciling Redis/gateway, lowering the chance of unintended changes to those services in the same operation. However, **never pass `--no-deps` when Redis is not ready**.

When gateway, Redis, or top-level networks need updating, plan around the full scope and data compatibility. Targeting only the API cannot magically apply system-wide changes.

### 23.2. Controlling Base Images

In the lab, `redis:7.4-alpine` and `nginx:1.27-alpine` are left as illustrative tags. If a pipeline runs `docker compose pull` across the whole stack before every deploy, those tags can advance to newer images, causing the next `up` to recreate Redis/gateway **even when you thought you were only releasing the API**.

In production, use immutable digests/identifiers for **all** critical services, schedule separate updates for Redis/gateway, and scan vulnerabilities per policy. Security updates to base images are important, yet belong in scoped releases with backups and proper testing.

### 23.3. Controlling Effective Configuration

Compose interpolates variables from files/shell and merges the model. For the lab env files:

~~~bash
dc .env.v1 config -q
dc .env.config-only config -q
dc .env.image-only config -q
dc .env.v2 config -q
~~~

To ensure a deploy shares identical inputs between CI and the host, record:

- Source revision/commit of `compose.yaml`, Nginx config, and API source.
- Approved image references and digests/image IDs.
- Compose files + exact `-f` order, `--env-file`, and **non-sensitive** variables affecting interpolation.
- Docker context, project name, Engine/Compose versions.
- Services planned to be affected.
- Backup/data migration versions where databases/volumes exist.
- UTC timestamp, operator/change ID, and health/smoke results.

Never dump full `docker compose config`, environments, `docker inspect`, or secret files into public CI artifacts. Those outputs can leak sensitive data.

### 23.4. Configuration Fingerprints on Containers

Compose attaches labels/metadata to manage containers. When investigating, you can inspect the implementation's config hash label:

~~~bash
cid="$(dc .env.v2 ps -q api)"

docker inspect --format \
  '{{index .Config.Labels "com.docker.compose.config-hash"}}' \
  "$cid"
~~~

Some Compose versions also provide tools to inspect model hashes; syntax and scope vary by version. **Do not rely solely on a hash as complete proof**: combine container ID, image ID, effective `config`, and smoke requests. A label/hash can change due to model normalization or metadata, while image reference/tag and image ID represent different facts.

## 24. Workflow for Deploying Both Image and Configuration in **One Release**

A reliable single-host runbook typically enforces these gates:

~~~mermaid
flowchart TD
    A["Prepare release<br/>image digest + config revision"]
    B["Verify context/project<br/>daemon and registry permissions"]
    C["Validate effective Compose model"]
    D["Backup/migration plan<br/>and compatibility review"]
    E["Pull approved image<br/>without altering running containers"]
    F["Snapshot pre-deploy IDs/logs/state"]
    G["Single Compose up<br/>with target image + config"]
    H["Health + smoke/monitoring"]
    I{"Meets acceptance criteria?"}
    J["Record release evidence<br/>finish successfully"]
    K["Preserve failure evidence<br/>analyze rollback/forward fix"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Yes| J
    I -->|No| K
~~~

### Step 1 — Lock Down the Release Artifact

Do not vaguely state "deploy `v2`" if `v2` is a mutable tag. Record explicitly:

~~~text
release_id: example-2026-11
api_image: registry.example.com/team/api@sha256:<approved-digest>
config_revision: <reviewed-source-commit>
environment: production
docker_context: <approved-context>
project_name: <approved-project>
~~~

This is a **metadata template**, not real values. Image digest and context name must be replaced with verified CI/registry data.

### Step 2 — Verify Daemon and Permissions

~~~bash
docker context show
docker compose version
docker version
~~~

If a remote context is required, specify it explicitly and verify authorized identity/daemon. Having pull access does not imply Docker socket access, and Docker daemon access does not automatically grant private registry access.

### Step 3 — Run Config Preflight Against the Target Files

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml config -q
~~~

If an environment uses multiple Compose files, **keep the exact `-f` list and order across all commands**. `.env.production` in this example must be generated through a secure process containing real references/values; never deploy with placeholder digests.

### Step 4 — Review Impact on Services

Read the effective model carefully against the current revision:

- Which services change `image`/image ID?
- Which services change environment, command, health, mounts, or ports?
- Are networks, secret grants, or volumes added/removed?
- Are `--force-recreate`, `--no-deps`, or `depends_on.restart: true` used?
- Do data services/DBs need migrations or backup/restore?
- Does the gateway retain stale upstream DNS after recreation?
- Do rollback artifacts and backward-compatible configs exist?

### Step 5 — Fetch the Image Without Touching Runtime Yet

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml pull api
~~~

For private registries, the CLI needs `pull` access to the exact image/digest; never mount a registry PAT into the API container. If pull fails, **stop before `up`**—never "fix" it by mounting the Docker socket into a container.

### Step 6 — Reconcile Once

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml up -d --no-build
~~~

Do not run this on a host serving real data without approval, backups, and a runbook. With image and config prepared **together**, Compose can recreate the required services in one pass, though it does not guarantee an atomic stack-wide deploy.

### Step 7 — Accept the Release Using Evidence

Inspect `ps -a`, logs, HTTP readiness, image IDs, container IDs, and **read-only** smoke tests suitable for production. The lab smoke test `POST /counter` **mutates data**, so never run it unmodified against production data.

Record results, 5xx errors/latency, timestamps, Redis/DB state, and the decision to keep, roll back, or forward-fix. If verification fails, capture failure evidence **before** changing containers again.

## 25. A Lab Rollout Verification Script That Preserves Exit Codes

To avoid missing cases where `up -d` succeeds yet smoke fails, you can create an **optional** script `ops/release-check.sh` (the `ops` directory is not part of the minimal file set and must be created if you want to use it).

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

env_file="${1:-.env.v2}"

case "$env_file" in
  .env.v1|.env.config-only|.env.image-only|.env.v2)
    ;;
  *)
    echo "Only the four lab env files are supported" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

compose=(
  docker compose
  -p rollout-lab
  --env-file "$env_file"
  -f compose.yaml
)

on_exit() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true
    "${compose[@]}" logs --timestamps --no-color --tail=200 \
      > artifacts/services.log 2>&1 || true
  fi

  # Do not auto-down: this lesson observes containers remaining after rollout.
  exit "$original_rc"
}

trap 'on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --no-build \
  > artifacts/deploy.log 2>&1

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "Release verification PASS for $env_file"
~~~

Run from the lab directory:

~~~bash
mkdir -p ops artifacts
# Save the script above as ops/release-check.sh.
bash ops/release-check.sh .env.v2
~~~

### Why Doesn't the Script Auto-`down`?

This lesson teaches observing **which containers were kept or recreated** after rollout. Running `down` at the end would remove the containers before you can `inspect` them, making before/after ID comparisons meaningless.

In disposable CI integration tests, cleanup can run after collecting evidence; on a user-facing single-host deployment, **never run `down` on the entire stack by default**.

### Why Preserve the Original Exit Code?

- `set -Eeuo pipefail` halts the script immediately if config/up/smoke fails.
- `trap 'on_exit "$?"' EXIT` captures the initial exit code.
- Diagnostic logs/ps commands use `|| true` so a log-capture error does not overwrite the original failure.
- Finally `exit "$original_rc"` returns the true failure code to CI or the caller.

The `artifacts/` files use fixed names; in real CI, isolate per workspace/run ID to avoid overwriting or confusing old artifacts. This script does not replace image digest preflight, authorization, or security reviews.

## 26. Post-Update Troubleshooting Flowchart

~~~mermaid
flowchart TD
    A["up -d ran"] --> B["ps -a + container IDs"]
    B --> C{"Did API container ID change?"}
    C -->|No| D["Check if image/config actually changed:<br/>--no-recreate, env precedence, wrong context?"]
    C -->|Yes| E["inspect .Image and effective config"]
    E --> F{"API health ready?"}
    F -->|No| G["Read API/Redis logs,<br/>mounts/env/ports/healthcheck"]
    F -->|Yes| H{"Gateway /api/info right?"}
    H -->|No| I["502/404/path rewrite,<br/>stale DNS, gateway/ports"]
    H -->|Yes| J["Smoke version + message + state"]
    J --> K{"Pass?"}
    K -->|No| L["Test expectations, code/data,<br/>runtime config and logs"]
    K -->|Yes| M["Record accepted release<br/>within smoke scope"]
    D --> N["Reconcile right model or<br/>execute controlled rollback"]
    G --> N
    I --> N
    L --> N
~~~

### Common Error Table

| Symptom | Possible Cause | Targeted Check/Fix |
|---|---|---|
| `API_IMAGE=v2` yet `/api/info.version` stays v1 | Didn't run `up`, ran `restart`, wrong env/context/project, or tag points to v1. | `config`, `docker image inspect`, `docker inspect .Image`, container ID. |
| New config missing after `restart api` | Runtime env was bound at container creation. | Run `up -d` with target model; verify ID and `/info`. |
| API ID changed while image ID stayed the same | Config-only change or forced recreate. | Compare image ID and runtime env; check flags used. |
| Image ID changed while API ID stayed the same | Built/pulled only; running container not recreated yet. | `up -d` with target config after preflight. |
| Same image tag yet API recreated | Tag was reassigned to a new image ID, config differed, or force flag used. | Compare image ID, config hash/labels, and logs. |
| Gateway ID unchanged yet `/api/info` returns 502 | API is replacing/unready or Nginx cached old upstream IP. | API health, DNS/resolver, gateway logs, paths/proxy. |
| API healthy yet smoke fails | APP_VERSION/APP_MESSAGE mismatched expectations or wrong test logic. | Check `/api/info`, `EXPECTED_*`, and env precedence. |
| Gateway HTTP 200 yet API route 404 | Wrong `rewrite`, upstream path, or Nginx config not reloaded. | `nginx -t`, `nginx -T`, proxy path, and API logs. |
| Redis ID changed when expecting only API update | Redis image/tag or config changed, dependency flag, or external daemon action. | Before/after `ps`, `config`, Redis image ID, Compose events/logs. |
| Redis counter disappeared | Volume/project/context changed, volume deleted, or Redis persistence disabled. | `-p`, volume mapping, `down -v`/prune history, Redis logs. |
| `up` fails because port 8080 is in use | Host port occupied or previous gateway still holds it. | `port gateway 80`, host sockets, logs, other projects. |
| `up` succeeds yet `ps` stays unhealthy | Probe/Redis not ready or app listening on wrong interface/path. | Service logs, healthcheck command, and dependencies. |
| `docker compose pull` says unauthorized | Wrong registry permissions/identity/image ref. | Login/config/pull scope, registry host, digest. |
| `docker compose config -q` reports missing API_IMAGE | Env file omitted or overridden/empty. | `--env-file`, shell vars, real host file. |
| `down` prevented inspecting containers | Teardown removed containers before capturing evidence. | Capture IDs/logs/inspect before rollback or cleanup. |
| `--no-recreate` makes deploy "green" with old code | Flag explicitly blocks replacing existing containers. | Omit when rollout requires recreation. |
| Data migration breaks v1 image rollback | API v1 cannot read new schema/data. | Compatibility review, backup/migration/forward fix. |
| Some requests fail during update | Recreation has downtime; gateway lacks healthy backend briefly. | 5xx/latency monitoring, graceful drain, multi-instance rollout strategy. |

## 27. Hands-On Exercises

### Exercise A — Prove Building an Image Does Not Update the Running Process

Build `rollout-api:v2` while the stack is running v1. Do not run `up`. Check `/api/info` and `docker inspect .Image` on the API.

**Passing criterion:** Image v2 exists on the daemon, yet the v1 API container does not turn into v2 on its own.

### Exercise B — Config-Only Change

Switch from `.env.v1` to `.env.config-only`. Record API/Redis/gateway container IDs before and after, `/api/info` response, and counter.

**Passing criterion:** API ID changes, version stays v1, message updates; Redis/gateway keep their IDs and Redis data remains.

### Exercise C — Image-Only Change

Switch from `.env.config-only` to `.env.image-only`. Keep the runtime message unchanged. Check API image ID and response.

**Passing criterion:** Version v2, message `welcome-config-only`, API recreated; host port and Redis volume remain untouched.

### Exercise D — Change Both Image and Config in One `up`

Reset to `.env.v1`, then update straight to `.env.v2`. Prove the API did not pass through an intermediate container changing only one input.

**Passing criterion:** Compare before/after models and IDs; smoke passes `version=v2`/`message=welcome-v2`.

### Exercise E — Compare `restart` and `up`

From v1, run `dc .env.v2 restart api` first and observe `.Id` and `.State.StartedAt`. Then run `dc .env.v2 up -d --no-build`.

**Passing criterion:** `restart` keeps the container ID and old image/env; `up` recreates to apply the v2 model.

### Exercise F — Preserve Redis Across Rollouts

Increment the counter several times, roll API v1→v2→v1, and check the counter. Why should `down -v` not be run when updating only the API?

**Passing criterion:** Distinguish API container lifecycle from the Redis named volume and backups.

### Exercise G — Unrecreated Gateway Still Experiences Downtime

In a disposable lab, poll `/api/info` continuously while transitioning v1→v2 and record HTTP status/timing. Do not assume every request succeeds.

**Passing criterion:** Understand gateway ID stays unchanged yet requests can fail while API is replaced, and dynamic DNS does not create zero downtime.

### Exercise H — Change Host Port

Create a copy of the lab env file with `WEB_PORT=8081`. Run `up`, then inspect gateway ID and `docker compose port gateway 80`. Why is `restart gateway` insufficient?

**Passing criterion:** Host bindings are container-creation configs, not Nginx runtime env vars.

### Exercise I — Edit Bind-Mounted Nginx File

Change a line in `nginx/default.conf` (in a lab copy), run `nginx -t`, reload, and compare container IDs before/after. Distinguish editing **file contents** from changing the **mount path** in YAML.

### Exercise J — Analyze `depends_on.restart`

Add `depends_on.api.restart: true` to gateway in a lab copy. Run a Compose update on the API and observe whether gateway restarts or recreates compared to the original config. Explain how it differs from `services.gateway.restart`.

### Exercise K — Distinguish Image Tags and Digests

Suppose tag `team/api:stable` gets overwritten by a new image. How do you verify which image a container actually runs? Propose using verified registry digests and release metadata records.

### Exercise L — Roll Back the Paired Image and Config

After `.env.v2`, roll back to `.env.v1`. Why can reverting only image v1 while keeping `APP_MESSAGE=welcome-v2` be dangerous in production? State conditions for backward-compatible database migrations.

### Exercise M — Design a Real-Host Release

Propose a checklist covering context, project name, image digest/provenance, env-file, secrets, backups, schema compatibility, recreation scope, readiness, smoke tests, logs, rollback, and deploy permissions.

**Passing criterion:** Never treat `up -d` exiting 0 as sufficient to declare a production release accepted.

### Exercise N — Explain "Redis Suddenly Recreated"

A pipeline runs `docker compose pull` across the whole stack before `up`, while images use floating tags. After deploy, the Redis container ID also changed.

**Passing criterion:** Identify that the Redis image may have updated or config/flags changed, and explain scoping releases by pinning digests.

### Exercise O — Capture Failure Evidence Before Rollback

An API v2 comes up unhealthy after `up`. List the sequence of `config`, `ps -a`, `logs`, `inspect`, responses, container change events, and only then rollback. Why not `down -v`?

### Exercise P — No Building in Production

Adapt the local lab workflow to a registry: CI builds and pushes the image, staging verifies the digest, production pulls the exact digest, checks config, and runs `up --no-build`. Distinguish CI build/push permissions from host pull/deploy permissions.

## 28. Review Questions

1. How do image reference/tag, image ID, and container ID differ?
2. Why does a successful `docker build` not automatically change the running API process?
3. Why does a successful `docker compose pull api` not automatically recreate the API container?
4. How does `docker compose up -d` use the configuration model and images to decide on recreation?
5. When changing only `APP_MESSAGE`, can the API be recreated even though the image did not change?
6. When changing only `API_IMAGE`, must Redis/gateway be recreated?
7. Can a single `up` apply both image and runtime environment updates together?
8. Why must you compare actual image IDs rather than just displayed tags?
9. Which two different events do `.Created` and `.State.StartedAt` record?
10. Does an unchanged container ID prove HTTP requests experienced zero interruption?
11. Does `docker compose restart api` apply new images/configs?
12. How do `--force-recreate` and `--no-recreate` differ in purpose?
13. `--no-deps` narrows update scope, yet what risk does it carry?
14. What purpose does `--no-build` serve when deploying pre-built/published images?
15. Why does modifying bind-mounted file contents usually not trigger Compose recreation?
16. Why does changing a host port usually require recreating the gateway?
17. Why can Nginx return 502 after API recreation even though hostname `api` stayed the same?
18. In this lab, what are the roles of `resolver 127.0.0.11` and `rewrite`?
19. How does `depends_on.condition: service_healthy` differ from `depends_on.restart: true`?
20. Does restart policy `unless-stopped` pull new images from a registry automatically?
21. Why can a still-running gateway temporarily become unhealthy during an API update?
22. Do `up -d` and healthchecks guarantee zero downtime?
23. How does changing `APP_VERSION` in the image differ from changing `APP_MESSAGE` via env?
24. Why must smoke tests verify both version and message?
25. Why should counter tests verify a relative increment instead of assuming Redis always starts at 0?
26. What does a named volume preserve when the API container is recreated?
27. What data loss can `down -v` cause?
28. What risk arises when the Redis image also changes during an API release?
29. When can an image/config rollback fail to roll back schema/data?
30. Why should production use immutable digests instead of overwritable tags?
31. Which metadata must be saved to tell which containers were recreated after a deploy?
32. Why should full Docker inspect/config/environment outputs not be uploaded to public CI logs?
33. Under what conditions can service-targeted `up ... api` narrow update scope safely?
34. Why does single-host Compose require extra strategies if requests must stay uninterrupted through releases?
35. What is the best response flow when API v2 is unhealthy before executing a rollback?

## 29. Control Checklist for a Combined Image + Config Update

| Check | Required Evidence/Output |
|---|---|
| Operating on the right host/daemon? | `docker context show`, approved endpoint/identity. |
| Right Compose project? | Consistent `-p` across config, pull, up, logs, and rollback. |
| Right image to update? | Registry digest/CI artifact or local lab image ID. |
| Right runtime variable set? | `--env-file`, controlled shell precedence. |
| Target Compose model valid? | `docker compose config -q` with exact files/env. |
| Change scope clear? | Image/config/ports/mounts/networks/health/service list. |
| Any unintentional Redis/Nginx image/tag change? | Reference/digest diff and scoped pull plan. |
| Volumes keep intended purpose and ownership? | Effective `volumes`, project/daemon, backups/restore. |
| Runtime secrets granted to right services? | Secret grants, no extra credential printing/mounting. |
| API and dependency readiness defined? | Healthchecks, Redis readiness, retries/reconnects. |
| Gateway resilient to API container IP changes? | DNS refresh/service discovery and proxy route tests. |
| Downtime/in-flight request handling planned? | Graceful shutdown, traffic routing, error budget. |
| Pre-deploy container ID/image ID captured? | `snapshot`, logs, UTC timestamp. |
| Pull/build finished before `up`? | Image exists from an approved source. |
| Only required services reconciled? | Reviewed `up`/targets/flags. |
| Post-deploy state captured? | IDs, `ps -a`, health, and per-service logs. |
| Both image **and** runtime config tested? | `/api/info` + smoke/read-only prod probes. |
| Data verified intact? | Controlled counter/DB query or business check. |
| Schema-compatible rollback plan ready? | Prior image + config, migration/data plan. |
| Not using `down -v`/prune to deploy? | Cleanup policy restricted to disposable resources. |
| If failed, evidence captured before rollback? | Logs, ps, inspect, exit codes, test results. |
| Release properly documented? | Commit, digest, config revision, timestamp, approver. |

**Remember:** **A new image and new configuration do not automatically turn running containers into the new release.** `docker compose build`/`pull` prepares images; `docker compose up -d` compares desired images/configs against existing containers and **recreates only the services needing updates**, while unchanged services typically retain their container IDs. `restart` merely restarts the existing container without changing its image or creation-time environment. Measure container IDs, image IDs, runtime versions/configs, and smoke tests before and after, keep volumes/data safe, avoid pulling/recreating unrelated services, and plan for downtime and rollback as standard parts of **single-host** deployment.
