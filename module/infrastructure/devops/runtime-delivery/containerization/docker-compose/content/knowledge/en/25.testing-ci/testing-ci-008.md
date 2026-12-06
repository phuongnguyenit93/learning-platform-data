# Managing Image Cache and Registry Credentials in CI

In the **Testing and CI** chapter of the **DEVOPS_DOCKER_COMPOSE** module, pipelines routinely use Docker Compose to spin up an integration test stack comprising an API, Redis or a database, healthchecks, networks, and volumes. The pipeline must also **build images**, potentially **pull private images**, and, once tests pass, **push images to a registry**. If every CI job starts on a fresh runner, rebuilding everything from scratch wastes time. Yet if registry credentials are mishandled, optimizing cache can easily expose tokens or overwrite another environment's image.

There are two related problems that must be solved separately:

1. **Performance and reproducibility:** Leverage Docker/BuildKit cache to avoid rebuilding unchanged layers while ensuring the image reflects the exact commit, target platform, and dependencies.
2. **Security and access control:** Grant CI jobs only the permissions needed to pull required images/caches; reserve push permissions for trusted pipelines, and never put passwords/tokens into Dockerfiles, images, logs, repositories, or unprotected artifacts.

This lesson explains caching mechanics, configuring `build.cache_from`/`build.cache_to` in Compose, using `docker login --password-stdin`, and separating registry read vs. write permissions. The hands-on lab builds a **Python API + Redis + one-shot test container** stack that runs on a developer machine **without a registry account**, and then adds a CI override file for **remote build cache** and pushing images to a TLS-enabled registry when appropriate access is configured.

## 1. Why Does CI Need Image Cache and Registry Management?

Consider a common Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py ./
CMD ["python", "server.py"]
```

If only `server.py` changes, fetching the base image, copying the dependency manifest, and installing packages **can** be reused from BuildKit cache. If `requirements.txt` or the base image changes, the affected steps must be recomputed/rebuilt.

In CI, however:

- **Long-lived runners** may keep local image/layer caches between runs.
- **Ephemeral runners** typically start with an empty Docker daemon or BuildKit cache. Relying solely on local cache from prior jobs is unreliable.
- **Multi-job shared runners** may enjoy warm caches yet require tenant isolation, separated credentials, and protection against wiping another job's images/caches.
- **Private registries** require authentication to pull runtime images or read/write remote BuildKit cache.

Practical setups combine a **cache-friendly Dockerfile order** with **reusable cache across CI runs**, such as BuildKit remote cache on a registry the runner can access. Still, **caching is solely a performance optimization**, not proof that an image is functionally correct or secure. Pipelines still need tests, security scans, and commit/digest-based releases.

### Diagram of Separate Flows

```mermaid
flowchart LR
    SRC["Git commit + Dockerfile"] --> CI["CI runner"]
    CI --> BK["BuildKit builder"]
    R[("TLS Registry")]
    R -->|"cache_from: read cache"| BK
    BK -->|"cache_to: export cache"| R
    BK -->|"local image: ci tag"| TEST["Compose integration test"]
    TEST -->|"publish only on pass"| PUSH["docker compose push"]
    PUSH -->|"runtime image: immutable tag"| R
    R -->|"pull exact image/tag/digest"| DEPLOY["Staging / deployment"]
    SEC["CI secret store"] -->|"least-privilege, short-lived token"| CI
```

The cache arrows and image arrows are **not the same operation**. `docker compose push` pushes the service's runtime image to the registry; `cache_to` instructs BuildKit to **export build cache** during the build. A dedicated cache tag must never be deployed as a production artifact tag.

## 2. Distinguishing Easily Confused Cache Concepts

| Concept | What does it store? | Who uses it? | Notes |
|---|---|---|---|
| **Local Docker/BuildKit build cache** | Build step results, layers, and metadata in the builder/daemon. | `docker compose build`, BuildKit. | Lost when ephemeral runners terminate or caches are pruned. |
| **BuildKit remote cache** | Cache records/layers exported to a backend like a registry. | `build.cache_from`, `build.cache_to`. | Requires a supported backend/driver and matching registry permissions. |
| **Runtime image** | Built and tagged image ready to pull/run. | `docker compose up`, `pull`, `push`. | Being able to pull an image does not mean full build cache is available. |
| **Registry cache tag** | Reference dedicated to storing build cache. | BuildKit cache importer/exporter. | Never deploy this tag as a production image. |
| **CI workspace/artifact cache** | Files cached by the CI tool, e.g., package manager cache. | CI provider/pipeline. | Not equivalent to Docker layer cache; protect contents and keys. |
| **Named volume** | Runtime state for databases/caches/apps. | Containers via `volumes`. | Not build cache; `down --volumes` can delete data. |

For instance, `redis_data:/data` in a test stack lets Redis retain data across container recreations. It **does not speed up `RUN pip install` builds**. Conversely, clearing BuildKit cache does not delete Redis's named volume.

### A Cache Hit Does Not Mean Testing Can Be Skipped

BuildKit prints `CACHED` when the tracked inputs for a step have not changed. That reflects **cache keys and the dependency graph**, not proof that the Python API is bug-free or packages have no vulnerabilities. A cached build must still pass the exact same test suite, provenance checks, and release policies.

## 3. Structuring Dockerfiles Deliberately for Caching

A well-structured Dockerfile separates **rarely changing** parts from **frequently changing** parts:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

# Copy manifest first: editing source code will not invalidate this step.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Source changes more often than the dependency manifest.
COPY server.py test_api.py ./

CMD ["python", "server.py"]
```

For Node.js apps, the same pattern copies `package.json`/lockfile, runs `npm ci`, and only then copies source code. For Java/Gradle, structure layers around dependency resolution, build outputs, and build tools.

**Note on pip's `--no-cache-dir`:** This flag disables **pip's own internal download/wheel cache inside that single step**; it is **not** equivalent to `docker compose build --no-cache` and does not stop BuildKit from reusing the **`RUN` layer** when valid.

### What Causes Cache Misses?

- Changing `requirements.txt`, lockfiles, or files copied by `COPY`.
- Editing the Dockerfile, relevant build args, or build env affecting cache keys.
- Changing the base image digest or target build platform.
- Modifying a source file copied into an earlier layer.
- Switching builders/cache backends, evicted remote cache, or cache read permission errors.
- Upgrading build tools/settings such that metadata/caches become incompatible.

**Never "fix" cache misses by freezing old dependencies forever.** Manage base images and security updates deliberately. `docker compose build --pull` checks/pulls updated base images for the referenced tag when possible; if pinned by digest, the same digest always resolves to identical content. `docker compose build --no-cache` rebuilds without reusing layer cache—useful for diagnostics or special cases, not as the default for every CI job.

### `.dockerignore` Protects the Build Context

Example `app/.dockerignore` for the lab:

```dockerignore
__pycache__/
*.pyc
.venv/
venv/
.env
.env.*
secrets/
coverage/
dist/
.git/
*.log
```

Purpose: keeps unrelated or sensitive files out of the build context, and prevents generated files or logs from accidentally invalidating cache.

**`.dockerignore` does not replace `.gitignore`, secret stores, or Dockerfile reviews.** If a build script fetches sensitive data, logs tokens, or copies credentials into an image, `.dockerignore` cannot undo those mistakes.

## 4. Local Lab: API + Redis + One-Shot Test Without a Registry

This lab validates the Compose setup and rebuilds on source changes **before** wiring up a corporate/CI registry. The app uses Python's built-in HTTP server and the `redis` package; Redis runs in its own container. The test container reuses the API image and **exits 0 or non-zero** so CI can determine pass/fail.

### 4.1. Creating the Structure

```text
ci-image-cache-lab/
├── compose.yaml
├── compose.ci.yaml             # Used only in Section 7 when a registry is available.
└── app/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    ├── server.py
    └── test_api.py
```

You **do not need `compose.ci.yaml` to run locally yet**. That file is introduced in Section 7. Never place credentials or tokens inside `app/` or the Git repository.

File `app/requirements.txt`:

```text
redis==5.2.1
```

This is a pinned dependency for the example; real projects need dependency locking, controlled package sources, and vulnerability patching policies.

### 4.2. Writing the Dockerfile

Contents of `app/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup -S app && adduser -S app -G app
COPY --chown=app:app server.py test_api.py ./

USER app
EXPOSE 8000
CMD ["python", "server.py"]
```

Contents of `app/.dockerignore`:

```dockerignore
__pycache__/
*.pyc
.venv/
.env
.env.*
secrets/
coverage/
dist/
.git/
*.log
```

Placing `COPY requirements.txt` before `COPY server.py test_api.py` gives the Redis Python client installation step a chance to reuse cache when only app or test code changes. Changing `requirements.txt` itself invalidates and rebuilds the dependency step for the new inputs.

### 4.3. Writing the HTTP Application

Contents of `app/server.py`:

```python
import json
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis, RedisError


redis_client = Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            try:
                redis_client.ping()
            except RedisError:
                self.respond(503, {"status": "cache_unavailable"})
                return
            self.respond(200, {"status": "ok"})
            return

        if path == "/counter":
            try:
                value = redis_client.incr("lab:counter")
            except RedisError:
                self.respond(503, {"error": "cache_unavailable"})
                return
            self.respond(200, {"counter": value})
            return

        self.respond(404, {"error": "not_found"})


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)

    def stop(signum, frame):
        print(f"[api] received signal {signum}", flush=True)
        # HTTPServer.shutdown must be called from a different thread than serve_forever.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"[api] listening on 0.0.0.0:{port}", flush=True)

    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


if __name__ == "__main__":
    main()
```

`/health` pings Redis from inside the API, avoiding running tests before service-to-service connectivity works. `/counter` increments a Redis counter to verify reads/writes across the Compose network.

This is a minimal lab HTTP server, **not a production server** with authentication, request limits, TLS, or high-throughput handling. Expose it only on Docker host loopback during practice.

### 4.4. Writing the One-Shot Integration Test

Contents of `app/test_api.py`:

```python
import json
import os
import time
import urllib.error
import urllib.request


API_URL = os.environ.get("API_URL", "http://api:8000")


def read_json(path):
    with urllib.request.urlopen(API_URL + path, timeout=3) as response:
        return response.status, json.load(response)


def wait_ready():
    for attempt in range(20):
        try:
            status, payload = read_json("/health")
            if status == 200 and payload.get("status") == "ok":
                return
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(1)
    raise SystemExit("TEST_FAIL: API readiness timeout")


def main():
    wait_ready()
    status_1, first = read_json("/counter")
    status_2, second = read_json("/counter")

    assert status_1 == status_2 == 200
    assert isinstance(first["counter"], int)
    assert second["counter"] == first["counter"] + 1

    print("TEST_PASS: API -> Redis counter increments")


if __name__ == "__main__":
    main()
```

On request/JSON/assertion errors, the Python process exits non-zero; when both increments succeed, it prints `TEST_PASS` and exits 0. `wait_ready` polls up to 20 times with a wait interval instead of relying on a fixed `sleep 30`. Strict CI should bound total network timeouts and capture logs on failure.

### 4.5. Declaring `compose.yaml`

Contents of `compose.yaml`:

```yaml
name: ci-image-cache-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  api:
    image: ${API_IMAGE:-ci-cache-lab-api:dev}
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    ports:
      - "127.0.0.1:${API_PORT:-8092}:8000"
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
    networks:
      - app_net

  test:
    image: ${API_IMAGE:-ci-cache-lab-api:dev}
    profiles: ["test"]
    command: ["python", "test_api.py"]
    environment:
      API_URL: http://api:8000
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

Key points:

| Declaration | Meaning |
|---|---|
| `api.image: ${API_IMAGE:-ci-cache-lab-api:dev}` | Local runs use `ci-cache-lab-api:dev`; CI can inject a commit-scoped image tag. |
| `api.build.context: ./app` | Dockerfile and `.dockerignore` sit inside the `app` build context. |
| `test.image` matches `api.image` | Test container runs the **exact built API image**, overriding `command` to execute tests. |
| `test.profiles: ["test"]` | Omits the one-shot test from default `up -d`; selected only when needed. |
| `test.depends_on.api.condition: service_healthy` | Signals API readiness before starting tests. |
| `REDIS_HOST: cache` | API uses service name on the network without hardcoding IPs. |
| `redis_data:/data` | Named volume persists Redis state across recreates; **not build cache**. |
| `127.0.0.1:8092:8000` | Publishes API only on Docker host loopback; Redis publishes no port. |

**Security:** Lab Redis has no password, suitable only for an isolated practice environment. In production or CI handling sensitive data, enforce credentials, secrets, network isolation, and never push real data into lab caches/queues.

## 5. Running Locally and Observing Cache Behavior

### 5.1. Build First, Then Start Long-Running Services

From `ci-image-cache-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d --no-build cache api
docker compose ps --all
```

`docker compose build api` builds the image and tags it per `api.image`. `up -d --no-build` launches services from the already-built image instead of triggering implicit rebuilds, separating **build** from **run/test** clearly while learning caching.

Check from the Docker host:

```bash
curl http://127.0.0.1:8092/health
curl http://127.0.0.1:8092/counter
```

If Redis/API are still initializing on the first run, wait for healthchecks to pass and retry. The host uses port 8092; the test container calls `http://api:8000` over the network.

### 5.2. Run the One-Shot Test and Check Exit Code

```bash
docker compose --profile test run --rm test
```

Expected output:

```text
TEST_PASS: API -> Redis counter increments
```

The `test` container exits and is removed by `--rm`; `cache` and `api` stay running as long-lived services. `run` returns the test process's exit code; if tests fail, CI must treat the job as failed and **must not push the image as verified**.

If CLI/runners vary in startup handling, `test_api.py` includes a bounded readiness loop. Still, an unhealthy `api` service must be investigated via `ps`/`logs`, not masked by infinite retries.

### 5.3. Run a Second Build and Observe `CACHED` Layers

Without editing source or Dockerfile, rebuild:

```bash
docker compose build api
```

In BuildKit output, steps should show `CACHED`. If you edit **only `app/server.py`** and rebuild, `RUN pip install` can still hit cache while `COPY server.py test_api.py` runs again. If you edit `app/requirements.txt`, the dependency installation step is invalidated.

**Never guarantee cache hits on every run.** Hits depend on builder, base image/digest, platform, versions, and whether cache persists. The local lab proves Dockerfile ordering allows cache reuse; it does not benchmark exact savings across every environment.

### 5.4. Clean Up the Stack Without Wiping Global Cache

```bash
docker compose down
```

`down` removes project-scoped containers and networks, **preserves the Redis named volume by default**, and leaves the Docker host's BuildKit cache intact. Never run `docker builder prune -a` or `docker system prune -a` blindly on shared runners: it wipes caches/images belonging to other jobs and teams, slowing subsequent builds and affecting out-of-scope projects.

## 6. Registry Login in CI: Tokens, Scopes, and Permissions

With a private registry, CI jobs need authentication for one or more actions:

- **Pull** runtime images, private base images, or remote build cache.
- **Push** the application image after tests pass.
- **Push cache** to a cache ref when using BuildKit's registry cache exporter.
- Possibly access multiple registries for base images vs. published artifacts, with different credentials.

**Principle:** Issue **least-privilege** credentials scoped to exact repositories with short lifetimes, restricted to trusted branches/jobs. A cache-read token need not have write privileges; pull requests from forks **must never receive production push tokens**.

### 6.1. Never Pass Tokens via `docker login -p` on the Command Line

Avoid:

```bash
docker login registry.example.com -u ci-user -p my-plain-text-token
```

The token can appear in shell history, process command lines, pipeline logs, or crash reports. In automation, use **`--password-stdin`**:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Assume `REGISTRY_TOKEN` was injected securely from a CI secret store, `REGISTRY_HOST` is a real registry with valid TLS, and `REGISTRY_USER` is an appropriately scoped account/identity.

**Never print token variables to the terminal** to debug. Never enable `set -x` in a shell holding credentials; CI should mask secrets and restrict log access. `--password-stdin` prevents exposing the token in CLI arguments, **yet does not stop credentials from being written to Docker client config**.

### 6.2. Isolate `DOCKER_CONFIG` per Runner Job

The Docker CLI stores or reads credentials inside `DOCKER_CONFIG` (typically `~/.docker`). Depending on credential helpers/stores, auth is managed differently; without a helper, auth may be stored as Base64-encoded strings (**not encryption**) in `config.json`.

On a Bash runner, create an isolated temporary config directory per job:

```bash
CI_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$CI_DOCKER_CONFIG"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

# ... build / test / push ...

docker logout "$REGISTRY_HOST"
# Remove temporary folder in a guaranteed CI cleanup step.
```

Never place a token-bearing `DOCKER_CONFIG` on a shared Docker volume or upload it as a CI artifact. On **self-hosted runners**, separating permissions between jobs, configuring credential helpers, running in clean workspaces/workers, and **cleaning up even on pipeline failure** are critical.

### 6.3. Never Embed Tokens in Dockerfiles, Build Args, or Images

Dangerous pattern:

```dockerfile
ARG REGISTRY_TOKEN
RUN echo "$REGISTRY_TOKEN" > /app/token.txt
```

The token can persist in layers, build history, cache, or image artifacts. Never use `ARG`/`ENV` to pass secret credentials to a `RUN` instruction for convenience.

If a build must fetch private dependencies, use **BuildKit secret mounts** and configure the secret source for the builder/Compose instead of copying tokens into committed layers. Snippet **illustrating a Dockerfile fragment, not a standalone runnable command**:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=private_repo_token \
    test -s /run/secrets/private_repo_token
```

You must still configure the `private_repo_token` secret source for BuildKit and CI permissions before running. This fragment only verifies a secret was mounted temporarily during build; it does not cover authenticating a specific package manager. **Never `cat`/`echo` the secret value to logs**, and never copy it into a persisted layer.

## 7. Using Registry Remote Cache via a Compose Override

The local lab needs no registry. When sharing cache **across ephemeral runners**, create **`compose.ci.yaml`** in the **same root directory** as `compose.yaml`:

```yaml
services:
  api:
    build:
      cache_from:
        - "type=registry,ref=${CACHE_REF:?CACHE_REF_is_required}"
      cache_to:
        - "type=registry,ref=${CACHE_REF:?CACHE_REF_is_required},mode=max"
```

`build.context` and `build.dockerfile` are inherited from `compose.yaml` per merge rules when invoking `-f compose.yaml -f compose.ci.yaml`. Do not replace the entire `api` service with this short override; it only adds **build** cache directives.

- **`cache_from`**: BuildKit attempts to read existing cache from the registry ref. On the first run, the ref may not exist yet; depending on builder/registry, the build continues normally with a warning.
- **`cache_to`**: After building, BuildKit exports eligible cache records/layers to that ref.
- **`mode=max`**: Where supported by the exporter, exports more intermediate layers than `mode=min`, improving reuse at the cost of extra registry storage and bandwidth.
- **`CACHE_REF`**: Must point to a reference the job is authorized to read/write appropriately, e.g. `registry.example.com/team/ci-cache-api:buildcache`.

**Environment requirements:** Docker Compose CLI, BuildKit, builder driver, and registry must all support `type=registry`. Some `docker` driver configs or legacy image stores do not support registry cache exports this way. Before automating, check:

```bash
docker compose version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

If the builder reports `cache export is not supported for the docker driver`, switch to a supporting Buildx builder/BuildKit backend (e.g., `docker-container` driver per runner policy) or an alternative CI cache mechanism. **Never assume having a registry guarantees cache export works**; some registries also restrict manifest/OCI media types.

### 7.1. Keep Product Image Tags and Cache Refs Separate

Example variables for a pipeline with an assigned registry:

```bash
export REGISTRY_HOST=registry.example.com
export REGISTRY_NAMESPACE=team-example
export CI_COMMIT_SHA=replace-with-real-commit-sha

export API_IMAGE="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:$CI_COMMIT_SHA"
export CACHE_REF="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:buildcache"
```

`registry.example.com`, `team-example`, and `replace-with-real-commit-sha` are **placeholders**. Substitute a real TLS registry, authorized repository, real commit SHA, and valid CI credentials. Otherwise builds/cache pushes will fail with auth or repository-not-found errors.

**Why not use `:latest` as the sole release identifier?** Tags can be overwritten; for exact traceability, tag by commit SHA and/or record the **image digest** printed after push. A `sha256:...` digest uniquely identifies exact image contents; release pipelines can pin digests to prevent "same tag name pointing to a different image."

**`CACHE_REF=:buildcache` can be updated repeatedly** because it holds the latest cache for a branch/cache scope; it is not an immutable deployable artifact. To mitigate cache poisoning and cross-branch churn, restrict writable cache refs to trusted branches or scope them separately.

### 7.2. Running Cached Builds with Both Compose Files

With the variables above set and after a successful `docker login`:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet

docker compose -f compose.yaml -f compose.ci.yaml build --pull api
```

On subsequent builds using a compatible builder, BuildKit imports cache from `CACHE_REF` and hits unchanged layers. On cache misses, read build logs to check for cache read errors, changed base digests/platforms, changed context, or expired retention; **never judge cache health solely by build duration**.

Once tests pass and the pipeline is authorized to publish:

```bash
docker compose -f compose.yaml -f compose.ci.yaml push api
```

`push api` pushes the **runtime image** named by `API_IMAGE`. Exporting cache via `cache_to` happens **during the build step**, not as a second push via `docker compose push`. If registry cache export or retention policies misbehave, keep cache errors distinct from image publishing errors.

### 7.3. When to Pull an Image Instead of Building?

If an earlier trusted CI job already built and published an image for the commit/digest, a downstream test/deploy job can **pull that exact image**:

```bash
docker compose pull api
docker compose up -d --no-build api cache
```

When `api` specifies both `build` and `image` in YAML, understand your Compose CLI version's pull/build rules. `--no-build` prevents silently rebuilding during testing; the job must pull or prepare the exact image beforehand. If a `test` service shares the same image, test against that exact chosen tag/digest. A pipeline should choose explicitly between **build once then test/run that image** or **pull a verified artifact built by a trusted pipeline**, avoiding mutable tags mixed with uncontrolled rebuilds.

## 8. Bash Pipeline Pattern: Build → Integration Test → Push, Always Clean Up

The snippet below is a **template for Bash CI runners**, not commands to run locally without registry credentials. Assume CI provides:

- `CI_JOB_ID`: safely normalized job identifier for the project name.
- `CI_COMMIT_SHA`: real commit SHA.
- `REGISTRY_HOST`, `REGISTRY_NAMESPACE`, `REGISTRY_USER`.
- `REGISTRY_TOKEN`: secret token from a secret store, **available only on trusted jobs/branches**.
- `API_PORT`: an unused loopback port **unique to this job** if multiple jobs share one Docker Engine.

**Never run push-privileged jobs on untrusted pull requests or unreviewed code.** Configure publish permissions at the **CI provider level** (protected branches/environments, approvals, scoped read/write tokens) rather than relying solely on an `if` line editable inside the PR itself.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID is required}"
: "${CI_COMMIT_SHA:?CI_COMMIT_SHA is required}"
: "${REGISTRY_HOST:?REGISTRY_HOST is required}"
: "${REGISTRY_NAMESPACE:?REGISTRY_NAMESPACE is required}"
: "${REGISTRY_USER:?REGISTRY_USER is required}"
: "${REGISTRY_TOKEN:?REGISTRY_TOKEN must come from CI secrets}"
: "${API_PORT:?Assign a unique free host port for this CI job}"

# CI_JOB_ID must be supplied in safe form, e.g. [a-z0-9-] only.
PROJECT="ci-cache-${CI_JOB_ID}"
export API_IMAGE="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:$CI_COMMIT_SHA"
export CACHE_REF="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:buildcache"

# Isolate Docker auth from user/other-job config.
CI_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$CI_DOCKER_CONFIG"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

compose=(docker compose -p "$PROJECT" -f compose.yaml -f compose.ci.yaml)

cleanup() {
  result=$?
  # Lab logs contain no secrets; real pipelines must redact sensitive data.
  "${compose[@]}" ps --all || true
  "${compose[@]}" logs --no-color --tail=100 api cache || true
  "${compose[@]}" down || true
  docker logout "$REGISTRY_HOST" >/dev/null 2>&1 || true
  if [ -n "$CI_DOCKER_CONFIG" ] && [ -d "$CI_DOCKER_CONFIG" ]; then
    rm -rf -- "$CI_DOCKER_CONFIG"
  fi
  exit "$result"
}
trap cleanup EXIT

printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

"${compose[@]}" config --quiet
"${compose[@]}" build --pull api
"${compose[@]}" up -d --no-build cache api

# One-shot integration test: non-zero => CI fails, push is skipped.
"${compose[@]}" --profile test run --rm test

# Reached only if tests exit 0.
"${compose[@]}" push api
echo "Published tested image: $API_IMAGE"
```

**Reading the pattern layer by layer:**

1. `set -euo pipefail` keeps the pipeline from silently continuing after a critical failure; `pipefail` is vital for `printf | docker login`.
2. Isolated `DOCKER_CONFIG` prevents credentials from landing in a shared user's `~/.docker/config.json` on self-hosted runners.
3. `trap cleanup EXIT` stops/removes the exact project's resources even if login, build, tests, or push fails. `result=$?` preserves the pipeline's failure code.
4. Build first, `up --no-build` next, and tests run **the exact image tag** in `API_IMAGE`; never build one image and test a different tag.
5. `docker compose --profile test run --rm test` returns the test process exit code. `push` runs only if all prior steps succeed.
6. `CACHE_REF` speeds up subsequent builds; it may be updated during `build` **before tests complete**. If policy requires only trusted jobs to write cache, enforce that via registry and CI permissions.

**Template limitations:** It allocates a per-job host port; if two jobs pick the same `API_PORT`, they still collide despite unique project names. In isolated runner environments, use an override omitting host ports so tests communicate strictly over the Compose network. The template also assumes the runner's builder already supports registry cache export; configure builders in runner bootstrapping per org policy rather than running ad-hoc `docker buildx create` in every pipeline.

### Why Not Push Before Integration Tests?

If a buggy image is pushed and its tag gets deployed immediately, failing tests afterward cannot stop the bad artifact from escaping. Some org workflows push a **temporary/quarantine artifact** for testing on another machine and only then promote the passing digest; that requires separate repositories and permissions. The invariant remains **promote only verified artifacts to release scope**.

### When CI Uses a Different Runner for Testing

If runner A builds and runner B tests:

- Runner A builds and pushes to a **trusted intermediate registry/repository**.
- Runner B logs in **read-only** and pulls that **exact image digest**.
- Only upon test pass is the digest promoted/tagged/published to the deployment repository.
- Never let runner B rebuild from source and claim it tested runner A's artifact.

In this model, build cache and registry images remain separate flows: cache accelerates future builds, while image digests identify exact tested artifacts.

## 9. Registry Permissions by Pipeline Phase and Trust Level

A CI pipeline can include several job types:

| Job / code source | Recommended registry permissions | Should it receive a push token? |
|---|---|---|
| Pull request from fork / untrusted source | No sensitive secrets; allowed public images or read-only cache. | **No** push token. |
| Build & test job from trusted internal branch | Read images/cache, write cache in scoped ref if allowed. | Only if policy permits; never default production push rights. |
| Publish job on protected branch after tests | Required reads; write to controlled artifact repository. | **Yes, short-lived, least-privilege token.** |
| Staging/production deploy job | Read exact promoted digest/tag; separate deploy auth if needed. | Usually **needs no** build-artifact push rights. |
| Cache maintenance job | Read/write assigned cache scope, retention, and quotas. | Needs no production image push rights. |

**Cache poisoning risk:** If an untrusted job can write to a cache ref read via `cache_from` by a trusted release job, it can tamper with build/cache inputs undesirably. Separate caches by branch/trust tier, restrict write permissions, and enforce build/provenance checks. **Never treat a registry cache as inherently trusted merely because it lives alongside official images.**

Prefer short-lived job-scoped tokens or CI federated identity (OIDC, where supported by registry/provider) over long-lived personal passwords. When rotating tokens, review read/push scopes for both images and caches.

### Do Not Reuse One Account Across All Registries

If pulling base images from one registry and pushing products to another, credentials should be distinct. Log in to the **exact hostname** with least-privilege credentials per registry. Never share production push tokens with a registry used solely for pulling base images or dependencies.

## 10. Tags, Digests, Platforms, and Reproducibility

### Tags Are Mutable; Digests Identify Content

Examples:

```text
registry.example.com/team/ci-cache-api:4d2e...    # commit-based tag
registry.example.com/team/ci-cache-api@sha256:...  # real digest after push
registry.example.com/team/ci-cache-api:buildcache  # cache ref, never deploy
```

These strings illustrate formatting, not live images. If a tag is re-pushed, it **can** point to a different image. CI should record the **actual digest** of the published artifact, especially across build/test/deploy runners.

Never assume a commit SHA tag guarantees an image was built only once: anyone with push rights can overwrite a mutable tag. Registry immutability rules, branch protections, and provenance attestations provide real guarantees.

### Platforms Affect Cache Reuse and Compatibility

`linux/amd64` images differ from `linux/arm64`; native-compiled dependencies are architecture-specific. Remote cache built on one architecture may not satisfy layers for another. Multi-platform releases require compatible builders and verification of manifests/digests.

**Never "fix" a platform cache miss by forcing an image of the wrong architecture to run.** Specify target platforms, builders, and per-platform cache layout deliberately.

### Pin Base Images and Dependencies

`FROM python:3.12-alpine` is convenient for labs yet changes over time. In strict CI/production, pin reviewed base image digests, lock dependencies with lockfiles/hashes, and run scheduled update cycles. An image built quickly from stale cache does not mean it has recent security patches.

## 11. Verifying Cache Hits and Troubleshooting Cache Misses

When builds turn unexpectedly slow, isolate the cause:

| Symptom | Common cause | How to verify |
|---|---|---|
| Every fresh runner job reinstalls dependencies | Local cache only; ephemeral runners start empty. | Are `cache_from/cache_to` configured with a shared backend; did import/export succeed? |
| `cache_from` reports access denied | Token lacks cache pull permission or wrong registry login. | Verify repository, token read scope, and `docker login` on the runner. |
| `cache_to` fails denied though pull works | Read-only token, protected cache ref, or unsupported registry. | Check scoped write permissions, quotas, and registry backend. |
| `cache export is not supported` | Builder driver/backend lacks exporter support. | Check `docker buildx ls`, `inspect --bootstrap`, pick supported builder. |
| Editing one source file reruns `pip install` | `COPY . .` too early, lockfile changed, or earlier layer invalidated. | Check Dockerfile order, `.dockerignore`, and BuildKit output. |
| `CACHED` appears yet tests fail | Cache hit does not prove correctness; code/logic/test bugs still happen. | Check test logs, reproducer, dependency versions, image digest. |
| Cache from another branch is ignored | Scoped cache ref, different platform, or unreadable importer. | Check `CACHE_REF`, architecture, builder, and trust boundaries. |
| Build cache fills up the registry | `mode=max` exports many layers without retention/quotas. | Enforce retention policies, scope limits, and controlled cache ref rotation. |
| Builds suddenly slow after host maintenance | Shared runner/builder cache was pruned. | Check cache pruning policies; avoid indiscriminate pruning on shared hosts. |
| `docker compose pull` succeeds yet build stays slow | Pulling a runtime image differs from importing build cache. | Check `cache_from` and BuildKit; `pull` alone is not build cache. |
| Cache hits yet image ships outdated packages | Long-pinned base/tag or stale lockfile. | Run intentional update, scan, and rebuild workflows. |

Helpful diagnostic commands:

```bash
docker compose version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
docker compose -f compose.yaml -f compose.ci.yaml build api
```

Read BuildKit logs for `CACHED`, cache import/export messages, and which build step invalidated. When reporting registry incidents, **never paste outputs containing tokens, auth headers, or Docker client configs** into issues.

### Distinguishing `build`, `pull`, `push`, and `prune`

| Command | Primary purpose | Do not confuse with |
|---|---|---|
| `docker compose build api` | Builds the API image per Compose config. | Does not run tests or publish the image. |
| `docker compose build --pull api` | Requests checking/pulling the base image when possible. | Does not update pinned app dependencies or guarantee security. |
| `docker compose build --no-cache api` | Builds without reusing normal layer cache. | Not a universal fix for build errors; costs time. |
| `docker compose pull api` | Pulls the runtime image per config/tag and registry auth. | Not the same as `build.cache_from`. |
| `docker compose push api` | Pushes the runtime image tagged by `image`. | Does not mean pushing build caches for every step. |
| `docker compose down` | Tears down project containers/networks. | Not a command to wipe all BuildKit cache. |
| `docker builder prune` | Cleans builder build cache. | Can impact other jobs on shared runners; requires clear scope/policy. |

## 12. Registry Authentication Errors and Safe Diagnostics

| Error | Likely cause | Remediation |
|---|---|---|
| `unauthorized: authentication required` | Not logged in, expired token, or private registry/repo. | Verify registry host, CI secret injection, and read/push scopes. |
| `denied: requested access to the resource is denied` | Token lacks repo/tag permissions or protected registry policy blocks it. | Verify registry permissions; never escalate all tokens to admin. |
| `no basic auth credentials` | BuildKit/Docker job cannot read credentials from client config. | Inspect `DOCKER_CONFIG` and credential helper in the **exact process/builder context**. |
| `x509: certificate signed by unknown authority` | Runner does not trust registry TLS/CA cert. | Install org-approved CA or fix server TLS; never disable TLS verification blindly. |
| `manifest unknown` | Tag/digest/cache ref missing or evicted. | Verify repo/tag name, publish ordering, and retention. |
| `rate limit exceeded` | Registry pull/push rate limit hit. | Review policy, approved mirrors/caches, auth tiers, concurrency limits. |
| Cache pull works, push fails | Read-only token or protected cache ref. | Separate permissions by phase, target writable scope, or use read-only cache. |
| Token appears in logs | Script printed env vars, enabled `set -x`, or used `-p TOKEN`. | Revoke/rotate credential immediately, scrub logs/artifacts, fix pipeline. |
| Fork job lacks token | CI protects secrets from untrusted code. | Intended behavior; build/test without push credentials or use allowed read-only cache. |
| Self-hosted runner retains `config.json` | Unisolated `DOCKER_CONFIG` or skipped cleanup. | Isolate config per job, use proper helpers, reliable teardown, check permissions. |

**Never work around TLS errors with `--insecure-registry` or disabling certificate verification by default.** If an internal registry uses a private CA, configure the trust store properly on the Docker daemon, BuildKit builder, and runner per organizational ops guidelines.

### Secret-Safe Investigation Steps

1. Check `docker compose version` and `docker buildx ls`; verify the active builder/driver.
2. Confirm registry host, repository, tag, and cache ref config **without printing tokens**.
3. Check whether the CI job is eligible to receive secrets (protected branch, pipeline permissions, fork PR).
4. Verify the token carries **read** scope for pull/`cache_from` and separate **write** scope for push/`cache_to`.
5. Inspect the job's `DOCKER_CONFIG` and credential helper with proper file permissions.
6. Run a controlled build/test and inspect exit codes plus importer/exporter logs.
7. If secret exposure or untrusted cache tampering is suspected, **revoke the token**, rotate the cache ref, and audit image provenance per security policy.

## 13. Balancing Speed, Reproducibility, and Reliability in CI

More aggressive caching does not automatically make a pipeline better. Weigh **correctness, speed, and risk**:

- **Build from the exact commit and pinned base/dependencies** for intentional reproducibility.
- **Remote cache** saves fresh runners from rebuilding unchanged layers, though import/export consumes bandwidth and registry storage.
- **Cache from trusted branches** should have controlled write access; untrusted PR jobs must never overwrite release caches.
- **Commit-based tags and digests** separate tested artifacts from mutable tags.
- **Integration tests** must exercise the actual image built or pulled for that commit, never unverified build output from an unrelated job.
- **Read-only registry tokens** suffice for pull/test jobs; publish rights stay separate and short-lived.
- **Runner cleanup** must never wipe other jobs' caches or volumes on shared Engines.
- **Secret hygiene** spans CI secret stores, credential helpers, isolated `DOCKER_CONFIG`, log masking, and rapid rotation on exposure.
- **Observability**: track cache hit rates, build durations, import/export times, failure rates, and registry reliability.

A pipeline can be both fast **and** safe by ordering layers carefully, scoping cache exports properly, and always testing the built artifact instead of skipping tests after a "cache hit."

## 14. Practice Exercises and Self-Check Questions

**Exercise 1 — Cache classification.** Distinguish BuildKit local cache, BuildKit registry cache, runtime images, and Redis named volumes. Why is `docker compose down` not a command to clean all build cache?

**Exercise 2 — Dockerfile optimization.** In the lab, why does `COPY requirements.txt` precede `RUN pip install`, while `COPY server.py test_api.py` follows it? If only `server.py` changes, which steps can hit cache?

**Exercise 3 — One-shot testing.** Build the API, start Redis/API, and run `docker compose --profile test run --rm test`. Why is the test exit code better evidence than seeing `up -d` succeed?

**Exercise 4 — `.dockerignore`.** If `app/.venv` or `app/.env` enters the build context, what caching, compatibility, and security risks arise? Can `.dockerignore` replace `.gitignore`?

**Exercise 5 — Remote cache across fresh runners.** A CI runner is destroyed after every job. Why is local cache insufficient? Explain the roles of `cache_from` and `cache_to` in `compose.ci.yaml`.

**Exercise 6 — Separating permissions.** Does a job pulling a tested image to deploy to staging need a production image push token? What extra permission does exporting `cache_to` need compared to importing `cache_from`?

**Exercise 7 — Secure login.** Why is `docker login -p TOKEN` risky? Which leak vectors does `--password-stdin` close, and why must `DOCKER_CONFIG` still be controlled?

**Exercise 8 — Stored credentials.** On a shared self-hosted runner, if `~/.docker/config.json` keeps credentials from an earlier job, what can happen? Design a per-job temporary config directory and cleanup.

**Exercise 9 — Never push on failure.** If integration tests exit non-zero, what must the sample pipeline do with `docker compose push api`? When might an artifact be pushed to a quarantine repository prior to testing?

**Exercise 10 — Tags and digests.** A `:latest` tag is overwritten after testing. How do you deploy the exact tested content? Why are commit tags and registry immutability better than reusing a shared tag?

**Exercise 11 — Cache poisoning.** Two branches, one trusted and one from a fork, both have write access to `:buildcache`. What is the risk? Propose cache scoping and registry permissions by code trust level.

**Exercise 12 — Unsupported exporter.** A runner reports `cache export is not supported`. How will you check `docker buildx ls`, Compose CLI, and the backend before modifying the pipeline?

**Exercise 13 — Platforms.** Why isn't cache built for `linux/amd64` guaranteed reusable for `linux/arm64`? What changes when releasing multi-platform images?

**Exercise 14 — Registry auth failures.** Distinguish `unauthorized`, `denied`, `manifest unknown`, and TLS errors. Why shouldn't you resolve errors by granting admin rights or disabling TLS?

**Exercise 15 — Parallel CI.** Two jobs use different project names yet both publish host port 8092. Why do they still collide? Propose per-job ports or running tests on the Compose network without host publishing.

**Exercise 16 — Data retention and cleanup.** Which command tears down the test stack while preserving the Redis volume by default? If a job must wipe test data completely, which project/volume checks are required first?

**Exercise 17 — Full verification chain.** Write a checklist covering remote-cached builds, one-shot testing, commit-tagged push, digest recording, least-privilege tokens, safe failure logging, and cleanup on pipeline failure.

### Lab Cleanup

After practicing locally, inside `ci-image-cache-lab`:

```bash
docker compose down
```

This does not wipe all images/build caches and **preserves named volume `redis_data` by default**. If you need to remove test Redis data, verify the exact project intentionally before deleting volumes; never use `down --volumes` to troubleshoot registry or cache failures.

In CI, always finish with reliable teardown, `docker logout` where needed, temporary Docker config cleanup, and never leave credentials or sensitive images in unauthorized artifacts.

## 15. Takeaways

- **Build cache differs from runtime images and volumes.** BuildKit cache reuses layers; `pull`/`push` transfer images; volumes store runtime state.
- **Ephemeral runners usually need remote cache** to reuse layers across jobs; Compose provides `build.cache_from` and `build.cache_to` where CLI/BuildKit/registry support them.
- **Dockerfiles and `.dockerignore` govern cache quality**: copy manifests before source code, and exclude host dependencies, generated files, and secrets from the build context.
- **CI registry auth uses short-lived, least-privilege tokens and `docker login --password-stdin`**; isolate `DOCKER_CONFIG`, keep tokens out of Dockerfiles/`ARG`/logs, and never grant push rights to untrusted jobs.
- **Test the exact commit's image/tag before publishing**; prefer digests/immutability to deploy verified artifacts, while updating cache refs under trusted policies.
- **A cache hit proves neither quality nor security**. Still run integration tests, image/provenance scans, failure observability, and exact-project cleanup.
