# Declaring services from existing images or from a Dockerfile

When building an application with Docker Compose, a service can use an **already-built image stored in an image store/registry**, or be **built from a Dockerfile and source code**. Both approaches can yield containers with the same functionality, yet they differ significantly in **artifact origin, build timing, reproducibility, update workflows, and security responsibilities**.

For example, a team might run Nginx from `nginx:alpine` without writing a Dockerfile, while building a business API from source using its own Dockerfile. Compose describes both services, networks, ports, volumes, and runtime settings within one project; however, Compose does not automatically decide that modified source code is always rebuilt, nor does it guarantee an image tag was pulled at its latest version without an explicit policy.

This lesson belongs to the **Docker Compose** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, images/layers, Dockerfiles, BuildKit, container lifecycle, networks, volumes, resource limits, and supply-chain security. The focus is on **writing `image` or `build` properly, knowing when both are needed, verifying the actual running artifact, and using the right Compose commands across development and release workflows**.

## 1. A Compose service differs from an image or container

In Compose, a **service** is a configuration definition for creating and managing one or more containers sharing a role. A service can describe:

- Which image is used, or how to build an image from source.
- Startup command, environment variables, user, and permissions.
- Network attachments and service name for container connections.
- Published ports, volumes, resource limits, and healthchecks.
- Dependencies and replica count where supported by deployment mechanisms.

An **image** is an artifact describing the initial filesystem/config. A **container** is a runtime instance created by the Engine from an image and run with runtime settings. Whether a service defines `image` or `build` **does not replace** creating the container, attaching networks, mounting volumes, and running the process.

```mermaid
flowchart TD
    SOURCE["Artifact source"] --> SELECT{"Compose service"}
    REG["Registry / local image store"] --> IM["image: name or digest"]
    DOCKER["Dockerfile + build context"] --> BUILD["build: context / dockerfile"]
    IM --> SELECT
    BUILD --> SELECT
    SELECT --> ENG["Docker Engine"]
    ENG --> CON["One or more containers"]
    CON --> NET["Networks / ports"]
    CON --> VOL["Volumes / bind mounts"]
    CON --> HC["Healthcheck / resources"]
```

A Compose file is normally named `compose.yaml` or `compose.yml`. With the modern Docker Compose CLI plugin, the command is **`docker compose`** (with a space), differing from the legacy standalone `docker-compose` tool. Field support varies by Compose and Docker Engine version, so always verify your target environment.

## 2. Two minimal declaration patterns

### Using an existing image

```yaml
services:
  web:
    image: nginx:alpine
```

Here Compose uses the image referenced by `nginx:alpine`. Depending on local cache, pull policy, and CLI flags, the Engine may reuse a locally cached image or pull from a registry. Compose **does not need an Nginx Dockerfile in this project**.

### Building from a Dockerfile

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
```

Here Compose has enough config to instruct the builder to build an image from the `./api` directory and the `Dockerfile` inside that build context. Without `image:`, Compose typically assigns a project/service-managed image name to the build output.

### Declaring both `image` and `build`

```yaml
services:
  api:
    image: example/api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
```

This is **valid**: `image` is the name/reference of the image used and can serve as the tag applied to the built image; `build` tells Compose how to build the artifact when a build is chosen. However, **never assume Compose always builds first**. Pull-vs-build selection depends on `pull_policy`, local image presence, and CLI options.

### Comparison table

| Criterion | `image` only | `build` only | Both `image` and `build` |
| --- | --- | --- | --- |
| Dockerfile needed in project? | No | Yes per build source | Yes |
| Artifact source | Image store/registry | Build context + Dockerfile | Depends on pull/build policy and command |
| Image name after build | As specified in `image` | Compose generates managed name | As specified in `image` when built |
| Easy registry distribution? | Yes if already published | Must tag/push separately | Convenient since tag is explicit |
| Misconfiguration risks | Mutable tags, wrong platform/registry auth | Wrong context, Dockerfile, cache | Both, plus pulling instead of building |
| Common use cases | Databases, proxies, vendor or released images | Local development from source | CI/release requiring controlled tags |

## 3. `image`: referencing a tag or digest, not a Dockerfile

Examples:

```yaml
services:
  web:
    image: nginx:alpine

  worker:
    image: registry.example.com/team/worker:1.4.2
```

`registry.example.com/team/worker:1.4.2` is an **illustrative address**, not an image guaranteed to exist. When using a private registry, configure access and authentication properly.

### Tags are mutable pointers

A tag such as `nginx:alpine`, `latest`, or `team/api:1.4.2` normally points to an image manifest/index. The repository owner can overwrite what that same tag points to. Therefore:

- The same tag **does not necessarily** resolve to the same digest at different times.
- An Engine with a locally cached image may keep running an older copy unless instructed to pull.
- In multi-platform environments, one tag can point to an **OCI image index** holding distinct `linux/amd64` and `linux/arm64` manifests.
- Successfully pulling a tag **does not guarantee** its entrypoint, healthcheck, dependencies, or architecture fit the host.

When content-addressable immutability is needed, use a digest:

```yaml
services:
  web:
    image: nginx@sha256:<ACTUAL_DIGEST>
```

`<ACTUAL_DIGEST>` is a placeholder—**never copy it literally to run**. Obtain digests from an approved registry/image. For multi-platform images, know whether the digest identifies an index or a specific manifest and which platform the Engine will select.

### `image` does not mean the machine already has the image

Compose may pull the image during `up` depending on policy. If the registry is unreachable, the image does not exist locally, or credentials are wrong, creating the service will fail. Never conclude valid YAML means the service is already running.

## 4. `build.context`: what the builder is allowed to see

When using `build`, the most important setting is the **build context**:

```yaml
services:
  api:
    build:
      context: ./api
```

Given this layout:

```text
project/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── app.py
│   ├── requirements.txt
│   └── .dockerignore
└── notes/
    └── design.md
```

`context: ./api` defines the primary source file set for the build. Paths in Dockerfile `COPY`/`ADD` instructions are normally resolved **relative to the build context**, not where the shell command is invoked.

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
```

In this structure, `COPY app.py` points to:

```text
project/api/app.py
```

It **does not** point to `project/app.py` or files outside `./api`.

### Where does a relative `context` resolve from?

In standard Compose workflows, a relative `build.context` resolves from the project directory / base Compose file per Compose rules. When combining multiple files with `-f` or using `--project-directory`, verify the actual base path; do not assume it is always the current working directory.

Run:

```bash
docker compose config
```

to inspect how Compose resolved the configuration before building.

**Do not confuse:** `build.context` is a **build-time** input, whereas a bind mount in `volumes` is a **runtime** source accessed by Docker Engine. When the CLI talks to a remote daemon, transmitting the build context works differently from the daemon bind-mounting a host path; do not infer that bind-mounting `./api` will work simply because `build.context: ./api` built fine.

### You cannot arbitrarily `COPY ../secret` outside the context

A Dockerfile cannot read arbitrary laptop files outside the build context simply by using relative parent paths. If additional build inputs are needed, structure the context cleanly, use supported named/additional build contexts, or use proper secret mounts.

Do not widen `context: .` to the entire repository just for one `COPY` if doing so exposes secrets, huge binaries, or unrelated folders.

## 5. `build.dockerfile`: path to the selected Dockerfile

Example:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: docker/Dockerfile.release
```

**The `dockerfile` path resolves relative to the build context.** Here Compose looks for:

```text
project/api/docker/Dockerfile.release
```

It does not look for `project/docker/Dockerfile.release` by default.

If the Dockerfile lives elsewhere in the project layout, select an appropriate context and specify the path per Compose rules. Unusual or absolute paths make configurations less portable; maintain a clean source structure.

### Short syntax

```yaml
services:
  api:
    build: ./api
```

Typically equivalent to setting context `./api` with the default `Dockerfile` inside it, if present. Long syntax is preferred when specifying `dockerfile`, `args`, `target`, `secrets`, or other build options.

### Multi-stage Dockerfiles are supported

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app .

FROM alpine:3.21 AS runtime
COPY --from=build /out/app /app
CMD ["/app"]
```

With multiple stages, you can specify:

```yaml
services:
  api:
    build:
      context: ./api
      target: runtime
```

`target` tells the builder which stage to build up to. The Dockerfile above is illustrative, assuming `./api` holds compatible Go sources; real binaries also require checking CGO/libc, UID, architecture, and security controls. **The build stage** will not automatically become the runtime container unless the final/target stage selects it.

## 6. When both `image` and `build` are set: understanding `pull_policy`

This is a major source of confusion in Compose.

```yaml
services:
  api:
    image: example/api:dev
    build:
      context: ./api
```

An author might think, "since a Dockerfile is declared, running `up` will rebuild from the new code." However, under the Compose Build Specification, when both attributes appear, Compose checks **`pull_policy`** to decide whether to prefer pulling or building. Without an explicit policy, Compose may attempt to pull the image first and only build if unavailable in the registry/cache per defined rules. Exact behavior also depends on Compose version and CLI flags.

### Intentional patterns

| Intent | Approach to consider |
| --- | --- |
| Run only vetted registry images | Use `image`; omit `build` if building is unnecessary |
| Always build from Dockerfile in dev | Use `build` with `docker compose up --build`, or `pull_policy: build` on supported Compose |
| Build from source while tagging for push | Use `image` + `build` with controlled `pull_policy` and pipeline |
| Use local image if present, otherwise pull | Consider `pull_policy: missing` / equivalent policy |
| Always check registry | Consider `pull_policy: always` for image-only services, after assessing tag mutability |

Example requesting build via policy on supported Compose versions:

```yaml
services:
  api:
    image: example/api:dev
    pull_policy: build
    build:
      context: ./api
      dockerfile: Dockerfile
```

`pull_policy: build` requests building from source per the Compose specification. **Check `docker compose version`** because `pull_policy` values, semantics, and support vary across versions. In multi-environment labs, a less ambiguous approach is declaring `build` alone and running `up --build`.

### Tagging notes when combining `image` + `build`

If a built image receives a tag matching an image already in the local store or present on a registry, users easily lose track of which artifact is running. You should:

- Use distinct dev tags such as `my-api:local-dev`, avoiding generic `latest`.
- Record the artifact's image ID/digest.
- Separate **building**, **pushing to registry**, and **deploying by digest**.
- Never assume Compose pushes an artifact just because it built successfully.
- Avoid running uncontrolled pulls in pipelines intended to run the freshly built image.

## 7. Comparing `pull`, `build`, `up`, and `restart`

These commands handle **different tasks**.

| Command | Primary function | What not to infer |
| --- | --- | --- |
| `docker compose config` | Parses, interpolates, and prints resolved configuration | Does not guarantee images can pull/build or containers will run |
| `docker compose pull web` | Downloads image from registry for selected service | Does not rebuild API source code |
| `docker compose build api` | Builds image for services defining `build` | Does not automatically replace the running API container |
| `docker compose up -d` | Creates/runs services; may pull/build per config/policy | Does not necessarily rebuild every source change |
| `docker compose up -d --build` | Builds images before starting/updating needed services | Does not guarantee volume data is migrated properly |
| `docker compose up -d --no-build` | Skips building during `up` | Still requires an appropriate image to run |
| `docker compose restart api` | Restarts the existing container | Does not apply new source/Dockerfile/config by recreating |
| `docker compose down` | Stops/removes project containers and networks by default | Does not normally remove named volumes and images |
| `docker compose push api` | Pushes named image to publish if configured/authorized | Does not automatically test or attest the artifact |

Depending on the command, options like `--pull`, `--no-cache`, `--force-recreate`, and `--no-deps` act differently. Do not pass the same flags blindly across commands and guess their behavior.

### Source change example

1. A developer edits `api/app.py`.
2. The file on the host changes, yet the running API image **has not** changed.
3. `docker compose restart api` merely restarts the old container and **does not rebuild the image**.
4. `docker compose build api` creates a new image, yet the old container **is not necessarily replaced yet**.
5. `docker compose up -d --build api` triggers a build and updates the container per changes detected by Compose.

If source code is bind-mounted into the container, host file edits **can** appear directly inside the container without rebuilding, subject to the application's hot-reload support. This is a **completely different mechanism** from `COPY`-ing into the image at build time.

## 8. Comprehensive lab: Nginx using `image`, Python API using `build`

The goal of the lab is running **two working services inside one Compose project**:

- `stock-web`: uses a pre-built Nginx image from the registry.
- `local-api`: uses a project Dockerfile to build a Python HTTP server.

No database or external service is used to minimize dependencies. The lab also demonstrates network DNS, host ports, environment config, build context, and why rebuilding is required after source changes.

### Prerequisites

- Docker Engine or Docker Desktop running **Linux containers**.
- Docker CLI with Compose plugin (`docker compose version`).
- Permission to pull `nginx:alpine` and `python:3.12-alpine`.
- A fresh project directory dedicated to this lab; avoid project names or ports colliding with active workloads.
- Shell examples primarily use Bash/sh. PowerShell has different file-creation and quoting syntax; `compose.yaml`/Dockerfile contents remain identical.
- Host ports `18089` and `18090` unused on the Docker host. If occupied, change the left-hand port in the mapping before running.

### 8.1. Directory structure

```text
compose-image-build-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── server.py
```

Note: the Dockerfile sits at `api/Dockerfile`, while the Compose file sits in the parent directory. `context: ./api` scopes `COPY` instructions in the Dockerfile to only the contents of the API context.

### 8.2. File `api/server.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            response = {
                "service": "local-api",
                "greeting": os.environ.get("GREETING", "Hello"),
            }
            status = 200
        elif self.path == "/healthz":
            response = {"status": "ok"}
            status = 200
        else:
            response = {"error": "not found"}
            status = 404

        body = json.dumps(response, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("local-api listening on :8080", flush=True)
    server.serve_forever()
```

Explanation:

- The process listens on `0.0.0.0:8080` so Docker networking/port publishing can forward requests to it.
- `GREETING` is a runtime environment variable modifying only the response message and containing no secrets.
- `/healthz` is just a sample endpoint, **not a Docker HEALTHCHECK yet**.
- `ThreadingHTTPServer` belongs to the standard library and is sufficient for a lab; do not consider it a full production HTTP server with timeouts, request limits, security hardening, or graceful shutdown.

### 8.3. File `api/Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

COPY server.py /app/server.py

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 65532:65532

EXPOSE 8080

CMD ["python", "/app/server.py"]
```

The Dockerfile produces a Python image baking `server.py` at build time.

- `COPY` copies files from the **build context** into the image—not a runtime bind mount.
- `ENV` sets image defaults; here it prevents `__pycache__` creation at runtime and keeps Python logs unbuffered.
- `USER` uses numeric UID/GID so no username lookup in `/etc/passwd` is required for this example.
- `EXPOSE 8080` only documents the port and does not publish it to the host.
- The image is based on `python:3.12-alpine`; in production, verify tag/digest, patches, SBOM, and native library/architecture compatibility.

### 8.4. File `api/.dockerignore`

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
*.pem
*.key
```

`.dockerignore` lives at the **root of the build context** (`api/`). It keeps unnecessary files, secret files, and logs out of the build context. However, `.dockerignore` does not replace secret controls: never store credentials in source, and ensure patterns match your real project (so you do not accidentally ignore files required to build).

### 8.5. File `compose.yaml`

```yaml
name: compose-image-build-lab

services:
  stock-web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18089:80"

  local-api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      GREETING: "Hello from the built image"
    ports:
      - "127.0.0.1:18090:8080"
```

Compare carefully:

| Service | Image source | Container port | Docker host port |
| --- | --- | --- | --- |
| `stock-web` | `image: nginx:alpine` | 80 | `127.0.0.1:18089` |
| `local-api` | `build.context: ./api` | 8080 | `127.0.0.1:18090` |

Because `networks` is omitted, Compose normally creates a **user-defined default network** for the project and attaches both services. `stock-web` and `local-api` can reach each other by service name on that network if supported by the apps.

`name: compose-image-build-lab` fixes the project name for the lab; on a shared host, if an existing project shares that name, **change the name** before running. Top-level `name` is supported in modern Compose; confirm with `docker compose config`.

### 8.6. Validate syntax before creating containers

From `compose-image-build-lab/`:

```bash
docker compose version
docker context show
docker compose config
```

Once Compose resolves cleanly, check `services`, `build.context` paths, port mappings, and `environment`.

**Important:** `docker compose config` only proves Compose can parse and normalize the configuration; it does not prove the Dockerfile builds, the registry is reachable, or the application will run.

### 8.7. Pull the pre-built image, build the API, and start the project

You can separate each step to observe the mechanics:

```bash
docker compose pull stock-web
docker compose build local-api
docker compose up -d
```

Or use a single command asking Compose to build services configured with `build` before starting:

```bash
docker compose up -d --build
```

In real pipelines, command selection depends on whether you want explicit base/registry updates and pinned versions/digests. Do not confuse `docker compose pull stock-web` with updating `python:3.12-alpine` used in the API's Dockerfile; the build's base image is governed by the builder and its pull policy.

Check status:

```bash
docker compose ps
docker compose images
docker compose logs --tail=30 local-api
```

Observe both containers running, matching service names, and API logs showing `local-api listening on :8080`.

### 8.8. Call both services from the host

On the **Docker host** (or Docker Desktop machine with supported port forwarding):

```bash
curl --fail --show-error http://127.0.0.1:18089/
curl --fail --show-error http://127.0.0.1:18090/
curl --fail --show-error http://127.0.0.1:18090/healthz
```

- `:18089` returns the default Nginx welcome page.
- `:18090/` returns JSON with `service` and `greeting`.
- `:18090/healthz` returns JSON `{"status": "ok"}`.

If the Docker CLI talks to a **remote daemon**, `127.0.0.1` on your laptop will not automatically reach the remote server's published ports. Test directly on the right host or over an approved secure access path.

### 8.9. Call Nginx from the API using service name

Do not use host port `18089` when both containers share a network. You can test from the API container since the Python image includes `urllib` in the standard library:

```bash
docker compose exec local-api \
  python -c "from urllib.request import urlopen; print(urlopen('http://stock-web:80/', timeout=2).status)"
```

Expected output:

```text
200
```

This is a **container → container** call via service name `stock-web` and **destination container port 80**. No published port is needed for this direction; `ports` in the lab is only for inspecting from the host.

### 8.10. Inspect the actual image and container in use

```bash
docker compose images
docker compose ps -q local-api
```

Then inspect the actual container ID (the value below is a placeholder):

```bash
docker container inspect --format \
  'image_id={{.Image}} image_ref={{.Config.Image}}' \
  CONTAINER_ID
```

`image_ref` may be the image name Compose generated for a build-only service; `image_id` identifies the actual container's image config. This helps distinguish "source changed" from "container still running old image."

### 8.11. Clean up only the lab's resources

```bash
docker compose down
```

This stops and removes project-managed containers and networks under normal conditions; **it does not automatically delete pulled or built images** and does not delete arbitrary host data.

Never add `-v` or `--rmi all` casually when moving to projects with databases/volumes or images shared with other workloads. Only delete verified test resources after checking impact.

## 9. Testing a source change: why `restart` is not enough

The lab above copies `server.py` into the image via `COPY`. Test this after running the first time.

### Modify the source code

Edit `server.py`, for instance adding a field to the JSON response:

```python
response = {
    "service": "local-api",
    "greeting": os.environ.get("GREETING", "Hello"),
    "build_marker": "v2",
}
```

This snippet **replaces the response branch** for `/`, rather than pasting standalone code outside `Handler.do_GET`. Once saved, the running image still holds the code `COPY`-ed during the previous build.

### Insufficient command

```bash
docker compose restart local-api
```

This restarts the existing container and **does not** rebuild from the new source. Likewise for image-only services: `restart` does not pull an updated tag from a registry.

### Required command for source `COPY`-ed into an image

```bash
docker compose up -d --build local-api
```

Compose triggers a build and recreates the container when config/image changes per `up` rules. Then check the JSON response:

```bash
curl --fail --show-error http://127.0.0.1:18090/
```

You should see `build_marker: "v2"` if the source edit was valid and the container runs the newly built image.

You can also split the steps:

```bash
docker compose build local-api
docker compose up -d local-api
```

Confirm the container actually updated, because `build` **alone** does not replace a running container. To force recreation in an isolated test:

```bash
docker compose up -d --no-deps --force-recreate local-api
```

Use this only when sure the new image is built and recreating the service is safe. For databases or services storing state in the writable layer, recreating can lose data not backed by a volume.

### Changing `environment` differs from changing source

If you only change:

```yaml
environment:
  GREETING: "Hello from updated config"
```

you generally do not need to rebuild the Dockerfile; you just need to **recreate the container with the updated runtime configuration**:

```bash
docker compose up -d local-api
```

`restart` does not recreate the container from modified Compose config, so do not use it to apply environment, port, or mount changes.

## 10. Distinguishing build-time configuration and runtime configuration

These two groups differ in entry points and when they take effect:

| Attribute | Applied when | Example | Effect |
| --- | --- | --- | --- |
| `build.context` | Build time | `./api` | Defines builder input source |
| `build.dockerfile` | Build time | `Dockerfile` | Selects Dockerfile |
| `build.args` | Build time | `BUILD_VERSION=1.0` | Supplies Dockerfile `ARG` values |
| `build.target` | Build time | `runtime` | Selects build stage |
| `build.secrets` | Build time if BuildKit/Compose supports | Secret mount for package registries | Avoids baking secrets into layers |
| `image` | Artifact selection/naming | `example/api:1.0` | References image to run or tag after build |
| `environment` | Runtime | `APP_ENV=production` | Environment variables for container process |
| `env_file` | Runtime | `./runtime.env` | Loads env vars for the service |
| `command` | Runtime | `["python", "server.py"]` | Overrides image `CMD` |
| `entrypoint` | Runtime | `["/app/start"]` | Overrides image `ENTRYPOINT` |
| `ports` | Runtime | `127.0.0.1:18090:8080` | Host port publishing |
| `volumes` | Runtime | `app-data:/data` | Mounts data outside writable layer |
| `healthcheck` | Runtime config / image default | Internal HTTP probe | Monitors health status |

### Example: `ARG` is not `environment`

Dockerfile:

```dockerfile
ARG BUILD_VERSION=dev
LABEL org.opencontainers.image.version=$BUILD_VERSION
```

Compose:

```yaml
services:
  api:
    build:
      context: ./api
      args:
        BUILD_VERSION: "1.2.3"
    environment:
      APP_ENV: production
```

`BUILD_VERSION` is passed into the build process; `APP_ENV` is passed into the running container process. A Dockerfile `ARG` does not automatically become a runtime environment variable simply by appearing in the Dockerfile.

**Never pass passwords, API tokens, or private keys through `build.args` assuming they vanish safely.** Build arg values can persist in image metadata, history, provenance, or logs depending on the pipeline. Use proper BuildKit secrets for sensitive data, and control access to the builder and cache.

## 11. How build context, `.dockerignore`, and BuildKit cache affect builds

When Compose builds a service, the builder consumes the build context and Dockerfile. Speeding up builds is not just about `docker compose build`; it also depends on how the Dockerfile is structured.

### Wider build context means higher risk

Setting:

```yaml
build:
  context: .
```

in a repository with huge folders, sensitive files, or unrelated artifacts increases context transfer overhead and risks leaking files if `COPY . .` is used carelessly.

Best practices:

- Pick the smallest context containing all needed inputs.
- Place `.dockerignore` in the exact context root.
- Separate dependency manifests from frequently edited source files to optimize layer caching.
- Avoid `COPY . .` if you can copy only specific required files.
- Never bake `.env`, private keys, logs, or production data into images.
- Use multi-stage builds so runtime images do not carry compilers/toolchains.

### A cache hit does not mean new source is running

A builder reuses cached layers whenever inputs remain unchanged. That is desirable for build speed. However:

- Changing files outside the context **does not** invalidate the cache.
- Files excluded by `.dockerignore` will not be copied into the image just because they changed on the host.
- A newly built image does not update running containers until recreated.
- Build cache does not verify whether a base image tag changed in the registry.
- A successful build does not prove the image runs on every target platform.

When you need to test rebuilding without cache:

```bash
docker compose build --no-cache local-api
```

`--no-cache` instructs the builder not to reuse cached build steps, **without guaranteeing base images are updated**. Where supported, you can ask to pull newer base images:

```bash
docker compose build --pull local-api
```

Still, enforce version/digest policies so you do not unexpectedly shift build foundations when reproducible artifacts are required. Never run `docker builder prune` or wipe shared build caches on a shared host just to debug one service.

## 12. When to use tags/digests and when to publish to a registry

In local development:

```yaml
services:
  api:
    build: ./api
```

Compose builds the image for use on the connected Docker Engine. No push happens automatically simply because `up` ran.

In pipelines distributing images to staging/production:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    pull_policy: build
    build:
      context: ./api
```

This is an **illustrative** config when Compose supports the `build` policy; replace the registry path with a real address. For controlled releases:

1. Build the artifact on an approved builder/CI runner.
2. Run tests and vulnerability scanning/SBOM/provenance per policy.
3. Apply clear tags or identify by digest.
4. Push to an authorized registry in an explicit step.
5. Record the index/manifest digest after pushing.
6. In deployment, prefer **running the published image** by `image`/digest without needing source code or compilers on production hosts.
7. Verify containers use the expected digest/platform and pass healthchecks.

Example pushing with Compose when the image has a registry name:

```bash
# Run only on CI/hosts authorized to publish.
docker compose push api
```

**Do not run** this command in a local lab without a repository and push permissions. A common pattern is keeping `build` in a development `compose.yaml` while deployment configs reference only published images, keeping the **build vs deploy** boundary crisp.

## 13. `.env`, variable interpolation, and `env_file`: avoid confusion

Compose can use variables to parameterize image/tag selection:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
```

In this configuration, `${NGINX_TAG:-alpine}` is **interpolated by Compose when reading the file** from supported variable sources. It does not create a `NGINX_TAG` runtime environment variable inside the Nginx container.

Example using `.env` in the project directory:

```dotenv
NGINX_TAG=alpine
```

Running `docker compose config` shows the resolved value based on environment and variable precedence rules.

Distinguish three mechanisms:

| Mechanism | Purpose | Warning |
| --- | --- | --- |
| `${VAR}` in Compose YAML | Compose config interpolation | Unset variables may evaluate empty or error per syntax |
| `environment:` | Sets runtime env for container processes | Exposed in inspect/logs; not a secret vault |
| `env_file:` | Passes variables from a file into service runtime | Does not automatically pass all variables to build steps |

Do not treat `.env` as a default secure store for credentials. Env files can be accidentally committed; `docker compose config` or `docker inspect` output can also expose sensitive values. For secrets, use your deployment environment's secret management mechanisms.

### Example `env_file`

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./runtime.env
```

`runtime.env` holds runtime config; this is a structural example, not a recommendation to put plaintext production passwords in your repository. Validate relative file paths with `docker compose config`, especially with multiple files or custom project directories.

## 14. Networks and volumes work regardless of where the image comes from

Whether a service uses `image` or `build`, Compose configures runtime networks/volumes the same way.

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18089:80"
    networks:
      - front

  api:
    build: ./api
    networks:
      - front
      - data
    volumes:
      - api-data:/var/lib/api

networks:
  front: {}
  data:
    internal: true

volumes:
  api-data:
```

**Limitation of this example:** the lab Dockerfile/API does not write to `/var/lib/api`; this volume snippet simply shows how to mount a path for an app **explicitly programmed to use it**. Mounting a path does not make app data persistent if the app writes somewhere else.

Key principles:

- `COPY /app/...` at build time creates files inside the image; `volumes` at runtime can **shadow image contents** at the mount target.
- `web` has a published host port, whereas `api` on the same `front` network communicates via service DNS name and container port without publishing an API host port.
- `internal: true` applies only to that network and does not replace authentication/authorization.
- Named volumes persist across recreates by design; they still need backups and deletion safeguards.
- A recreated container gets a fresh writable layer; never store business data solely in the container's writable layer.

Do not view `build` as a live mount syncing source into runtime. For instant code updates in development, configure dedicated `volumes` bind mounts and an appropriate reload mechanism.

## 15. Multi-environment configs: build from source in dev, deploy from artifacts in prod

A project can combine a base Compose file with environment overrides. However, understand **merge rules**, relative paths, variable interpolation, and Compose versions—rather than treating YAML merging like plain text concatenation.

Example **development** config:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:18090:8080"
```

Example **deployment** config using a published image:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<ACTUAL_DIGEST>
    ports:
      - "127.0.0.1:18090:8080"
```

These two snippets are **alternative configurations**, not files you can merge arbitrarily expecting one to delete the other's `build` block automatically. When merging over a base file containing `build`, the merged output may **retain `build`** without an explicit reset/override mechanism. To avoid accidentally building from local source during deployment:

- Maintain an independent deployment config omitting `build`, or
- Use override/reset mechanisms supported by your Compose version and **verify the result with `docker compose config`**.
- Enforce policies allowing only images from approved registries with verified digests.
- Restrict Docker daemon privileges on production hosts; do not build untrusted code there.

**A good goal:** the pipeline builds the image once; staging and production run the exact same digest with environment-appropriate runtime configuration. Rebuilding per deployment host risks diverging base tags, dependencies, or CPU architectures.

## 16. Selecting platforms and multi-platform builds in Compose

`image` can point to a multi-platform image; Docker Engine picks the manifest matching the host or requested `platform`. To enforce a platform:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.2.3
    platform: linux/arm64
```

This does not install QEMU or recompile binaries automatically. If the tag lacks an ARM64 manifest, the runtime is incompatible, or the host lacks emulation/native support, the container can fail.

When a service defines `build`, the Compose Specification also allows listing build target platforms in supported environments:

```yaml
services:
  api:
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
    image: registry.example.com/team/api:1.2.3
```

**Do not assume `docker compose up` on every local image store can load a multi-platform image.** Depending on Docker Engine/containerd image store and builder/exporter support, loading multi-platform images into the local Docker image store has limitations; release workflows typically build and push multi-platform indexes directly to a registry via Buildx or supported Compose tooling. Validate each platform with native runtime tests rather than trusting build success alone.

When combining runtime `platform` and `build.platforms`, ensure the target runtime platform is included in the built platform list.

## 17. Security considerations for pre-built vs self-built images

Each approach carries distinct threat models.

### Using existing images

Main risks:

- Image originates from a spoofed or unapproved registry/repository.
- Mutable tags resolve to unexpected versions upon pull.
- Image ships vulnerable packages, malicious entrypoints, or overly privileged default users.
- Missing target architecture or incompatible native libraries.
- Release lacks SBOM, signatures, or provenance verification.

Controls:

1. Use trusted registries and publishers; pin image digests where immutability is required.
2. Verify provenance, signatures/attestations, and organizational policies where supported.
3. Scan for CVEs, inspect base images, and maintain update schedules.
4. Review `USER`, entrypoint, ports, volumes, and Linux capabilities.
5. Never grant Docker socket access or sensitive mounts to unvetted images.

### Building from a Dockerfile

Additional risks:

- `COPY . .` accidentally bakes secrets, private keys, or internal files into the image.
- Build args or `RUN` commands leak credentials into layers, history, logs, or cache.
- Build context holds unreviewed or malicious files.
- Dependencies downloaded during build shift without lockfiles.
- Builder holds overly broad registry push tokens or Docker daemon permissions.
- Source edits fail to land in the running image due to stale cache or wrong context.

Controls:

1. Review Dockerfiles and minimize build contexts.
2. Use `.dockerignore` and BuildKit secret mounts for sensitive build inputs.
3. Pin base images/dependencies and apply controlled updates.
4. Run tests, scan images, generate SBOM/provenance, and record digests.
5. Build images inside isolated, least-privilege CI runners.
6. Run containers non-root where feasible, enforcing memory/CPU, filesystem, and network limits.
7. Never equate **build succeeded** with **image approved for deploy**.

### Both require runtime controls

Even a signed image can be launched with `privileged: true`, mount host root, or mistakenly publish a database port. Thus **image provenance** and **runtime security** must be enforced together.

## 18. Common troubleshooting table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `docker compose config` passes yet build fails | Bad Dockerfile/source/dependencies | Run `docker compose build SERVICE`, inspect builder output |
| Compose reports Dockerfile not found | `dockerfile` resolves relative to `build.context` | Verify context and Dockerfile path |
| `COPY app.py` reports file not found | File outside context or excluded by `.dockerignore` | Check context, actual files, and ignore rules |
| Build context is huge | Overly broad `context: .`, missing `.dockerignore` | Narrow context and exclude unnecessary files |
| Edited source then `restart` runs old code | Restart does not rebuild image | `up -d --build SERVICE`, verify image ID |
| Ran `docker compose build` yet API is unchanged | Build does not recreate running containers | `docker compose up -d SERVICE` and verify |
| Both `image` + `build` set yet Compose pulls | `pull_policy`/command prioritized pull | Check policy; use `pull_policy: build` if supported |
| `pull_policy: build` rejected | Compose version lacks support | Check version; use explicit build/up flags |
| Image-only service fails to start | Nonexistent image/tag, registry/auth/network failure | Check reference, pull permissions, and daemon |
| Private registry returns `unauthorized` | Not logged in or token lacks scope | Use valid registry login / secret manager |
| `nginx:alpine` unchanged after upstream update | Local cache/tag and pull policy | Explicitly pull, verify new digest |
| Same image tag yet containers run different versions | Mutable tag or local vs remote divergence | Compare `.Image`, registry digest, and rollout record |
| `no matching manifest` | Image lacks target OS/architecture | Check image manifest/platform, build/pull matching variant |
| `exec format error` | Binary compiled for wrong architecture or bad entrypoint | Inspect platform and executable |
| API unreachable via host | Port unpublished, app binds container loopback, or wrong port | Inspect `ports`, listener, and Docker context |
| API calls `localhost` instead of DB service | `localhost` refers to source container | Use service DNS name and internal port |
| Host mount hides code copied into image | `volumes` bind mount shadows `/app` | Check mount and source on daemon host |
| Build on remote Engine misses source files | Confused build context with runtime bind mount or ignored files | Distinguish build-time context from mount-time paths |
| `env_file` has no effect during Dockerfile `RUN` | Runtime env differs from build args | Use intentional build args and proper build secrets |
| Changed `environment` then `restart` has no effect | Container was not recreated with new config | `docker compose up -d SERVICE` |
| Merged Compose files still build in production | `build` inherited from base file | Inspect `docker compose config`, separate deploy file |
| `docker compose down` loses DB data | DB wrote to writable layer without a volume | Attach named volume, configure backups and recovery |
| `pull` updates service image yet build uses old base | Pulling service image differs from pulling Dockerfile `FROM` | Use builder `--pull`, base digests, and cache controls |
| New image built yet service stays unhealthy | Build/pull does not guarantee runtime readiness | Check logs, healthcheck, dependencies, resources |
| Local port already occupied | Host port mapping collides with another service | Change host port, keep container port if appropriate |
| `docker compose push` skips or fails on API | Service lacks registry `image` tag or credentials | Assign registry image ref and verify auth |
| Docker Desktop behaves differently from Linux server | VM/file sharing/port forwarding/architecture differences | Verify context, host filesystem, and platform |

### Ordered investigation workflow

1. **Identify service:** service name, Compose file used, and project name.
2. **Inspect resolved config:** `docker compose config`, checking `image`, `build`, `pull_policy`, `ports`, `volumes`, and `environment`.
3. **Identify Engine:** `docker context show`, `docker version`—local or remote Engine.
4. **Identify artifact:** pulled from registry or built from source; which image ID/digest?
5. **Identify container:** which image is it running, created before or after changes, does it need recreation?
6. **Read logs/build errors:** Dockerfile/context issue, networking, permissions, or application bug?
7. **Check network/volume/health:** is the container running cleanly, responding on endpoints, mounting data properly?
8. **Fix and verify:** modify only the necessary service/config, rerun tests, and record the exact running artifact.

**Never use `docker system prune -a`, `docker compose down -v`, mass image/volume deletion, or disable security** as default workarounds for misconfigured `image`/`build`.

## 19. Pre-deployment checklist for Compose services

| Question | Required evidence |
| --- | --- |
| Does the service use a pre-built image or self-build? | Explicit `image`, `build`, and intentional policy |
| With both `image` and `build`, which takes precedence? | Matching `pull_policy` or explicit build/pull steps |
| Has the image origin been verified? | Registry, digest, signatures/provenance per policy |
| Does the Dockerfile have the right context? | `docker compose config`, directory layout, and `COPY` |
| Is `.dockerignore` thorough? | Excludes secrets, caches/unneeded artifacts |
| Are dependencies/base images locked? | Digests/lockfiles and update process |
| Are build-time args/secrets separated from runtime env? | No credentials leaked in image metadata/logs |
| Does the image match the target platform? | Inspected manifest/index and tested natively |
| Does the container run the updated image after updates? | Image ID, container recreate, functional tests |
| Are host ports properly scoped? | Loopback/public bind per design, firewall rules |
| Does service discovery use internal names/ports? | Compose network and app listener config |
| Do volumes protect data across recreates? | Mount paths, backups, restore tests |
| Does the service have CPU/RAM limits and healthchecks? | Actual config, metrics, and readiness tests |
| Does CI separate build and deploy? | Artifact tag/digest recorded and promoted |
| Are registry permissions least-privilege? | Pull-only for deploy, push restricted to release jobs |
| Does Compose version support all used fields/options? | `docker compose version`, config/runtime verification |
| Are rollback and safe cleanup planned? | Preserves active volumes and in-use images |
| Do logs/monitoring identify the exact instance? | Container ID, image digest, network, and health |

## 20. Self-check questions

1. How do service, image, and container differ in Docker Compose?
2. Where do `image: nginx:alpine` and `build: ./api` obtain their artifacts?
3. Can a service declare both `image` and `build`? If so, what must be controlled?
4. Why shouldn't you assume every `up` command rebuilds modified code?
5. How do `build.context` and `build.dockerfile` resolve relative paths?
6. Given `api/Dockerfile`, why does `COPY server.py .` typically search inside context `./api`?
7. What does `.dockerignore` help with, and does it replace secret management?
8. Does an image-only service require a Dockerfile in the project?
9. Without `image:`, how does Compose typically name a built image?
10. How does a mutable tag differ from an immutable digest for identifying artifacts?
11. When both `image` and `build` are set, what does `pull_policy` control?
12. Why does using `pull_policy: build` require checking your Compose version?
13. How does `docker compose pull stock-web` differ from `docker compose build local-api`?
14. Does `docker compose build` automatically replace running containers?
15. Why doesn't `docker compose restart` load newly edited source code into the image?
16. In the lab, why must the API bind `0.0.0.0:8080` instead of only `127.0.0.1:8080`?
17. Does `EXPOSE 8080` automatically publish host port 18090?
18. Why does the API container call `http://stock-web:80/` instead of `localhost:18089`?
19. How do `build.args` and `environment` differ in timing and scope?
20. Why shouldn't you use a build arg to pass registry tokens or private keys?
21. If `docker compose config` succeeds, can you conclude the service runs properly?
22. How does `env_file` configuration differ from `.env` used for Compose interpolation?
23. Why do production deployments prefer registry-published images over rebuilding on target hosts?
24. If `image` and `build` are merged across two Compose files, what must you verify?
25. For multi-platform images, why can the same tag pull different manifests on AMD64 vs ARM64?
26. If a mount over `/app` hides code copied into the image, what should you inspect?
27. Why doesn't `docker compose down` normally delete images or named volumes?
28. What evidence confirms the tested image is the exact image running?
29. Why doesn't a build cache hit prove the image contains your latest source edit?
30. Before switching a service from `build` in development to `image` in production, what steps must be controlled?

**Remember:** In Compose, **`image` selects an existing or pullable artifact**, while **`build` describes how to build an artifact from a Dockerfile and build context**. When specifying **both `image` and `build`**, control **`pull_policy` and execution commands** rather than assuming Compose always rebuilds from source. `docker compose build` **does not replace running containers**; `docker compose restart` **does not apply new images or config**; `docker compose up -d --build` explicitly builds and updates services in development. For safe operations, separate **build-time from runtime**, verify **context, image ID/digest, networks, ports, volumes, and health**, and deploy tested artifacts pinned by digest.
