# Configuring Build or Pull Policies by Use Case

## 1. Why Does Docker Compose Need an Image Acquisition Policy?

In a multi-container Docker Compose application, services can obtain their images in different ways:

- **Build locally:** an API service written by your team, with a Dockerfile and source code in the repository.
- **Pull from a registry:** PostgreSQL, Redis, Nginx, or application images already built and published by a CI pipeline.
- **Use an existing local image:** air-gapped environments, pre-loaded images, or verified images already placed in the Docker Engine's local store.

Without clearly defining this behavior, two users running the exact same `compose.yaml` may run different images: one uses an older cached image while another pulls a newer tag from the registry; a CI pipeline might accidentally rely on an image already sitting on the runner; and editing source code does not guarantee the running image has been rebuilt.

This lesson belongs to the **Image Builds** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to choose properly between **building, pulling, and using local images**, configure `build`, `image`, and `pull_policy`, and pair them with the right CLI commands to stand up reproducible development or integration testing stacks. The examples also illustrate how image policies interact with services, networks, volumes, environment variables, healthchecks, secrets, and troubleshooting.

> **Principle:** An image is a software package; a container is a running instance created from an image. Deciding whether to **build/pull an image** differs from deciding to **create/restart a container**. For the program inside a container to run a new image, Compose usually needs to recreate the corresponding container via `up`.

## 2. Reading Three Fields Correctly: `image`, `build`, and `pull_policy`

Example of three services with three distinct intents:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: local-api:dev
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing

  tooling:
    image: team-tooling:verified
    pull_policy: never
```

| Field | Meaning | Do Not Confuse With |
|---|---|---|
| `image` | Reference to the image to use, or name/tag assigned after building | Not a Dockerfile; does not contain source code itself. |
| `build` | Declares build context, Dockerfile, and build options for the service | Not the act of running a container. |
| `pull_policy` | Rule governing when Compose looks up, pulls, or builds the image | Not the container's `restart` policy. |

In the example:

1. `api` has source in `./api`; `pull_policy: build` requests building the image under that policy and tagging the result `local-api:dev`.
2. `db` uses a pre-built registry image; `pull_policy: missing` only pulls if a matching image is not already in the Engine's image store. Note the exception for the `latest` tag covered below.
3. `tooling` requires `team-tooling:verified` to already exist in the Engine's image store; `pull_policy: never` never fetches from a registry. If the image is absent, operations depending on it will fail.

`build` and `image` are placed **inside each service**. `pull_policy` is also a per-service field, not a top-level setting automatically applied across all services.

### Where Are Images Stored?

The Docker Engine/daemon and builder use the image store they manage. When using a Docker context pointing to a remote Engine, an image on your laptop does not automatically appear in the remote Engine's image store. Therefore:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker image ls
```

should be run in the **right environment/context** before concluding whether an image exists. An image `local-api:dev` present on Engine A does not automatically exist on Engine B.

## 3. How `pull_policy` Works

The Compose Specification supports multiple `pull_policy` values on a service. Specific names and time-based policies depend on your Docker Compose version; check `docker compose version` on your actual machine.

| Policy | Primary Behavior | Suitable Scenarios |
|---|---|---|
| `always` | Always attempts to pull the image from the registry when applied | Regularly checking tags on a registry; do not rely on mutable tags for reproducibility. |
| `missing` or `if_not_present` | Uses the image in the local store if present, otherwise pulls | Dev/CI with versioned dependency images; reduces repeated pulls. |
| `never` | Never pulls; requires the image to exist locally | Air-gapped environments or pre-staged/verified images. |
| `build` | Builds the image from the `build:` configuration; can leverage build cache | Services developed from repository source code. |
| `daily` | Pulls when the previous check is older than roughly one day | Environments refreshing daily, if supported by your Compose version. |
| `weekly` | Pulls when roughly one week has elapsed | Environments limiting pulls to a weekly cadence. |
| `every_<duration>` | Pulls after a specified duration elapses, e.g., `every_12h` | Controlling registry check intervals; requires Compose version support. |

**Special caveat for `latest`:** under the `missing` policy, an image tagged `latest` is an exception: Compose may always try to pull even if a local copy exists. Avoid relying on `latest` when expecting zero registry access. For reproducibility, use explicit version tags or better yet, an **immutable digest**.

### 3.1. `pull_policy: always`

```yaml
services:
  gateway:
    image: nginx:1.27-alpine
    pull_policy: always
```

On deployment, Compose attempts to contact the registry to fetch the declared tag. If the registry is unreachable or credentials are wrong, pulling can fail even when a local image exists.

`always` helps pick up newly published builds under the same tag, yet **does not guarantee identical content across runs**. A tag like `1.27-alpine` can still be updated upstream. For strict reproducibility, pin images by digest and follow a deliberate upgrade process.

### 3.2. `pull_policy: missing` / `if_not_present`

```yaml
services:
  cache:
    image: redis:7.4-alpine
    pull_policy: missing
```

If a matching image is present in the Engine's store, Compose reuses it and avoids downloading over the network. If missing, Compose attempts to pull. This is convenient for development, though it **does not automatically detect newer images on the registry** once the tag is cached locally, aside from the special `latest` behavior.

This policy fits when you upgrade dependencies explicitly as a separate step. For exact reproducibility across runners, pin digests or pre-load the exact image.

### 3.3. `pull_policy: never`

```yaml
services:
  helper:
    image: internal-helper:tested
    pull_policy: never
```

If the image is missing from the Engine's local store, Compose **will not fetch it** and container creation will fail. That can be intentional: an offline environment or a system restricted to internally vetted images.

`never` only governs pulling; it **does not verify image signatures or integrity**, nor guarantee the local image matches expectations if a tag was overwritten. Establish separate image staging and verification procedures.

### 3.4. `pull_policy: build`

```yaml
services:
  api:
    build:
      context: ./api
    image: company-api:dev
    pull_policy: build
```

Compose is instructed to build the service image using the `build` definition, tagging the result `company-api:dev`. `pull_policy: build` does not mean every Dockerfile layer rebuilds from scratch: Docker/BuildKit still uses the **build cache** when conditions allow.

To verify every build step without cache, run `docker compose build --no-cache`. To check for newer base images from the registry, pass `docker compose build --pull`. These two flags solve **different** problems.

### 3.5. `daily`, `weekly`, and `every_<duration>`

```yaml
services:
  helper:
    image: alpine:3.21
    pull_policy: every_12h
```

Compose determines whether to pull based on the policy's recorded previous pull timestamp. These values govern **image checks/pulls when a relevant Compose command runs**, not a background scheduler that wakes up and updates running containers every 12 hours.

For running applications to adopt a newer image, you still need a deployment command such as `docker compose up -d` so Compose evaluates container replacement. If your Docker Compose version does not support a time-based value, verify with `docker compose config --quiet` and choose a simpler supported policy.

## 4. When Declaring Both `build` and `image`

This is the easiest place to make wrong assumptions in image builds.

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
```

**Having `build` does not guarantee Compose always builds first; having `image` does not guarantee Compose always pulls.** When both `build` and `image` appear together, Compose checks `pull_policy` to decide. If **`pull_policy` is omitted**, per the Compose Build Specification, Compose may **try pulling the image first**, and build from source only if no matching image is found in the registry or underlying cache.

Thus, the declaration above can surprise you: a developer edits code, yet the next `up` runs an existing image. To state intent clearly, explicitly write one of these two patterns.

**Preferring local source:**

```yaml
services:
  api:
    build:
      context: ./api
    image: local-api:dev
    pull_policy: build
```

**Consuming pipeline-packaged, published images:**

```yaml
services:
  api:
    image: registry.example.com/team/api:1.8.2
    pull_policy: always
```

In the second configuration, `build` is absent, so the deploy host does not need the API source code or Dockerfile. This is a clean pattern for separating build/push from deploy/pull in a pipeline.

### Deciding Between Build and Pull

```mermaid
flowchart TD
    A["Service needs an image to run"]
    B{"Is the image built by this repo<br/>in the current environment?"}
    C["Declare build.context<br/>and pull_policy: build"]
    D{"Is the image published<br/>on a trusted registry?"}
    E["Declare image: with tag/digest<br/>and appropriate pull_policy"]
    F{"Does the environment allow<br/>preloaded/offline images only?"}
    G["Declare image:<br/>and pull_policy: never"]
    H["Add a build/push step<br/>or stage the image"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes"| G
    F -->|"No"| H
```

Do not mix build and pull out of habit without understanding precedence. Exact rules can vary by Compose version and CLI flags; verify the resolved configuration with `docker compose config` and test in dev/CI.

## 5. Related CLI Commands and Their Differences

Docker Compose provides dedicated commands for building, pulling, and deploying; they are not interchangeable.

| Command | Primary Effect | When to Use |
|---|---|---|
| `docker compose config --quiet` | Validates and normalizes Compose config without creating containers | Before build/pull/up. |
| `docker compose build api` | Builds the image for service `api` having `build:` | When source/Dockerfile changes. |
| `docker compose build --pull api` | Builds while attempting to fetch newer versions of base images | When refreshing the image in `FROM`. |
| `docker compose build --no-cache api` | Builds without reusing build cache | When verifying a clean build of Dockerfile steps. |
| `docker compose pull db` | Pulls the image for service `db` from registry | When explicitly downloading/refreshing dependencies. |
| `docker compose pull --ignore-buildable` | Skips services that define `build:` during a pull | When pulling only pre-built image services. |
| `docker compose up -d` | Creates/runs the stack per config, policies, and current state | Deploying or synchronizing the application. |
| `docker compose up -d --build` | Requests building images before creating/starting containers | When running modified source code. |
| `docker compose up -d --no-build` | Skips building images before startup | When images were prepared in a prior step. |
| `docker compose images` | Lists images used by containers in the project | Verifying actual images after deployment. |

Key differences:

1. **`docker compose build` does not start containers.** Run `docker compose up -d` afterward so Compose applies the new image to the service.
2. **`docker compose pull` neither builds Dockerfiles nor restarts containers.** Run `up` after pulling to apply any updated image.
3. **`docker compose up --build` does not mean `--no-cache`.** Builds can still reuse BuildKit cache.
4. **`docker compose build --pull` differs from `pull_policy: always`.** The build flag targets **base images inside the Dockerfile**; the service pull policy targets the **service's own image**.
5. **`--no-build` is not a substitute for preparing images.** If a service only has `build` or lacks a local image, skipping the build can cause `up` to fail.

### Preferred Commands for Clear Intent

**Developing from local source:**

```bash
docker compose build api
docker compose up -d api
```

Or more concisely:

```bash
docker compose up -d --build api
```

**Pulling a database image and updating the stack:**

```bash
docker compose pull db
docker compose up -d db
```

**Verifying a clean build with fresh base images:**

```bash
docker compose build --pull --no-cache api
docker compose up -d api
```

Building without cache costs extra time and resources. In CI, enable it only when verification or cache troubleshooting genuinely demands it. Reproducible builds require controlling dependency versions, lockfiles, base images, and external network inputs; `--no-cache` alone is not enough.

## 6. Hands-On Lab: One Self-Built Service and One Registry-Pulled Service

This example builds a small dev stack with:

- `api`: Python standard-library web server whose image is **built from local source**.
- `db`: PostgreSQL **pulled from the registry** if not yet present in Docker Engine.
- A named volume for PostgreSQL data, a database healthcheck, and a secret file for the local password.

The lab focuses on **image policies**. The example API simply serves an HTTP response and **does not query PostgreSQL yet**, allowing build/pull commands to be tested independently; real integration requires a DB driver and retry logic.

### 6.1. Directory Structure

```text
image-policy-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── secrets/
    └── db_password.txt
```

Create these files in a dedicated practice directory; do not create them inside the folder storing Markdown lessons. `secrets/db_password.txt` holds a test-only password and must not be committed to Git.

### 6.2. Creating the API Image with a Dockerfile

Contents of `api/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "app.py"]
```

`ARG` is a **build-time** value, while `ENV` is written into the image for the program to read at runtime. Never place passwords, tokens, or private keys in Dockerfile `ARG`/`ENV`: values can leak via metadata, image history, logs, or configs.

Contents of `api/app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        payload = (
            "Docker Compose image policy lab\n"
            f"APP_VERSION={os.getenv('APP_VERSION', 'unset')}\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

The example Python image copies source into `/app`, runs under a non-root UID/GID, and listens on container port 8000. No external libraries are needed.

### 6.3. Declaring Both Policies in Compose

Contents of `compose.yaml`:

```yaml
name: image-policy-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      args:
        APP_VERSION: "dev-1"
    image: image-policy-api:dev
    pull_policy: build
    ports:
      - "127.0.0.1:18080:8000"

  db:
    image: postgres:17-alpine
    pull_policy: missing
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Quick reference:

| Declaration | Effect |
|---|---|
| `services.api.build.context` | Selects the directory containing the Dockerfile and source for building the API. |
| `services.api.image` | Tags the built image as `image-policy-api:dev`. |
| `services.api.pull_policy: build` | Explicitly opts to build the image from source. |
| `services.db.image` | Selects the public PostgreSQL image from the default registry. |
| `services.db.pull_policy: missing` | Pulls only when the matching image is not yet in the Engine, per policy rules. |
| `services.api.ports` | Publishes the HTTP API on host loopback port 18080. |
| `db_data` | Persists PostgreSQL data across container recreation. |
| `db.healthcheck` | Verifies basic database responsiveness after startup. |
| `db_password` | Supplies the database password as a secret file to the `db` service. |

Create `secrets/db_password.txt` with a single-line dummy password for this lab:

```text
change-this-local-lab-password
```

File-based secrets in Compose are **not an encrypted secrets manager**. Avoid committing the file to Git, set appropriate permissions, and use a secret manager or equivalent solution in production deployments. The PostgreSQL Docker image reads `POSTGRES_PASSWORD_FILE` during initial database creation; modifying this file later **does not automatically change the password of an already-initialized database in the named volume**.

Compose automatically creates a default network for the project. Both API and DB belong to the same project, though the HTTP API example does not need to connect to the DB since the goal is observing image policies.

### 6.4. Running Step by Step and Observing Results

From `image-policy-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
```

Verify before touching images: the active Docker Engine is where built and pulled images are stored. Then:

```bash
docker compose build api
docker compose pull db
docker compose up -d
docker compose ps
docker compose images
```

Meaning:

- `build api` reads `api/Dockerfile` and uses build context `./api` to build `image-policy-api:dev`.
- `pull db` downloads PostgreSQL as declared on the DB service.
- `up -d` starts the services. With `pull_policy: build`, Compose may still re-run the API build step per policy; build cache avoids redoing unchanged layers.
- `images` shows which images the project's containers are currently using.

Test the HTTP API:

```bash
curl http://127.0.0.1:18080/
```

Expected output:

```text
Docker Compose image policy lab
APP_VERSION=dev-1
```

In PowerShell where `curl` is aliased, retrieve the response content with:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').Content
```

Check the database:

```bash
docker compose ps
docker compose logs --tail=50 db
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

### 6.5. Changing Source or Build Args to Observe the Difference

Update in `compose.yaml`:

```yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "dev-2"
    image: image-policy-api:dev
    pull_policy: build
    ports:
      - "127.0.0.1:18080:8000"
```

This is a **partial replacement for the API service only**; keep the `db` service, `volumes`, and `secrets` from the initial configuration. Then:

```bash
docker compose up -d --build api
curl http://127.0.0.1:18080/
```

The API output should change to `APP_VERSION=dev-2`. Compose rebuilds the image as needed and updates the service container upon detecting the image/config change. Editing `app.py` works similarly; for Dockerfile-built images, changing source code does not alter already-running containers automatically.

Running only `docker compose build api` without `up` leaves the existing container running the older image because container lifecycles **do not automatically change** after a build.

### 6.6. Controlled Test of the `never` Policy

After building `image-policy-api:dev` on the target Engine, you can test with a dedicated override file for this lab:

```yaml
services:
  api:
    pull_policy: never
```

Use an override file such as `compose.offline.yaml`, then validate:

```bash
docker compose -f compose.yaml -f compose.offline.yaml config --quiet
```

**Attention:** the base service currently has `build:`. To demonstrate `never` cleanly, create a service **with `image` only and no `build`**, or use a standalone Compose file for the offline test. Do not pair `pull_policy: never` with `build:` assuming every implementation shares the same build behavior.

Standalone example illustrating running strictly from a pre-staged image:

```yaml
services:
  offline-check:
    image: image-policy-api:dev
    pull_policy: never
    ports:
      - "127.0.0.1:18081:8000"
```

If `image-policy-api:dev` does not exist in the target Engine's image store, `up` for this service will not pull and will fail with image not found. Once pre-staged, Compose uses the local copy.

### 6.7. Stopping the Stack and Preserving Data

```bash
docker compose down
```

By default, `down` stops and removes project containers and networks while **keeping the named volume** `db_data` and built/pulled images. Only run the following to wipe test database data once you have verified the right Engine/project and intend to destroy data:

```bash
docker compose down -v
```

Because `-v` removes named volumes and PostgreSQL data, never run it casually in environments holding data you want to keep.

## 7. Policies by Scenario

### 7.1. Development: Prioritize Building from Source

In development, the goal is seeing source changes clearly, debugging easily, and avoiding accidentally running an old registry image:

```yaml
services:
  api:
    build: ./api
    image: my-api:dev
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing
```

Run:

```bash
docker compose up -d --build
```

This works well when the API builds from repo source and the DB dependency comes from a selected tag. If using bind mounts/source watch for fast iteration, live file syncing is **a separate decision**; do not equate updating files inside a container with building an image.

### 7.2. CI Integration Testing: Reproducible Inputs

A pipeline can choose to build the API while using a pinned DB image version:

```yaml
services:
  api:
    build: ./api
    image: local-test-api:ci
    pull_policy: build

  db:
    image: postgres:17-alpine
    pull_policy: missing
```

Practical flow:

```bash
docker compose config --quiet
docker compose build --pull api
docker compose up -d --wait
docker compose ps
```

`up -d --wait` waits for services to become running/healthy where supported by Compose; services lacking a healthcheck may only be checked for running state. It does not guarantee business-logic checks pass. After startup, include a test service or test step. This lesson focuses on images and omits building a full test pipeline.

To make CI more reproducible:

- Pin base images and dependencies via versions/digests or appropriate lockfiles.
- Consider building images in a dedicated step with non-colliding tags across jobs, or referencing digests after publishing.
- Do not rely solely on `latest` to identify exact builds.
- Check the runner's Docker context/Engine; differing image caches across runners can alter behavior.
- When multiple jobs share an Engine, set distinct project names and avoid host port or shared network/volume collisions.

### 7.3. Staging/Production: Deploying Published Images

Normally the pipeline builds/tests once, pushes the verified image to a registry, and then deployment hosts **pull the published image**:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.8.2
    pull_policy: always
```

A straightforward workflow:

```bash
docker compose config --quiet
docker compose pull api
docker compose up -d api
docker compose ps
```

`pull_policy: always` works when you always want to query the registry; still **pin digests** (e.g., `registry.example.com/team/api@sha256:<digest>` using a real digest) when exact image contents must be guaranteed. Version tags can be overwritten unless the registry enforces tag immutability.

If images are distributed internally and runtime hosts must never reach external registries, use `pull_policy: never` paired with a dedicated image/digest verification workflow. Do not simply switch `always` to `never` while skipping image staging on the target Engine.

### 7.4. Offline/Air-Gapped: Images Must Already Exist

In environments without Internet access, transfer/load images through an approved process and configure Compose not to pull:

```yaml
services:
  db:
    image: postgres:17-alpine
    pull_policy: never
```

The target environment must already hold the image in its Docker Engine store. Check with:

```bash
docker image inspect postgres:17-alpine
```

If that reports image not found, stage the image (via internal registry, `docker load`, or an approved administrative mechanism) **before running Compose**. The `never` policy does not transfer images from another host.

### Quick Selection Table

| Environment / Goal | Suggested Policy | Rationale |
|---|---|---|
| API actively developed from source | `build` + `pull_policy: build` | Explicitly builds the current source code. |
| Dependency database in dev | `image` + `pull_policy: missing` | Reuses cached images; upgrades explicitly when needed. |
| Service must refresh from registry on every deploy | `image` + `pull_policy: always` | Queries registry every time; best paired with clear tags/digests. |
| Offline/preloaded environment | `image` + `pull_policy: never` | No registry calls; fails fast if image is not staged. |
| Job checking for new base images | `docker compose build --pull` | Refreshes base images used by the Dockerfile during build. |
| Job needing uncached build | `docker compose build --no-cache` | Bypasses build step cache; does not replace pinning dependencies. |
| Deploying a CI-verified image | `image` pinned by specific digest | Guarantees identical image content across environments. |

## 8. Subtle Details Often Overlooked

### 8.1. Tags vs. Digests

A tag like `my-api:1.8.2` is a **mutable reference that a registry can repoint** to different content. A `sha256:...` digest identifies the exact manifest/image content and is ideal for locking artifacts. For multi-architecture images, a manifest list/index digest resolves to different per-architecture variants, so runtime reproducibility also requires controlling the target platform and runtime environment.

Never place a dummy digest string in real configurations. Obtain the exact digest from the registry or release pipeline, then verify the image on the target Engine.

### 8.2. Build Cache Is Not Image Cache

| Cache Type | Where Used | Consequence |
|---|---|---|
| **Image store** | Engine stores images after pull or build | `pull_policy: missing` reuses existing local images. |
| **Build cache** | Builder/BuildKit stores intermediate build step results | `pull_policy: build` and `docker compose build` still run quickly when Dockerfiles/sources are unchanged. |
| **Container writable layer** | Each container has its own writable filesystem layer | Lost when a container is deleted/recreated unless saved to a volume or bind mount. |
| **Named volume** | Docker Engine manages data beyond container lifecycles | Data survives `up` recreations and normal `down`. |

Adding `--no-cache` only controls build cache usage during a build; it does not delete database volumes. `docker compose down -v` is a completely different operation that risks data loss.

### 8.3. Does Building on a Remote Engine Differ from Local Builds?

Docker Compose CLI reads `compose.yaml` and prepares the build context per configuration; the builder/Engine runs the build depending on your active Docker context and builder. Consequently, the built image may live on a different Engine/builder than the one checked by other commands, especially with remote builders.

Always verify:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose build api
docker image ls
```

To verify whether an image exists where containers will run, execute inspection commands against the **target Engine/context** and check which builder or export mode is active. Do not assume local source means a local image, or that an image built in one context automatically exists in another.

### 8.4. Build Args Are Not Secrets

Bad idea: passing tokens via `build.args` and consuming `ARG TOKEN` in the Dockerfile. Sensitive values can leak into metadata, layers, logs, or caches. With Docker BuildKit, when secrets are required during a build, use BuildKit secret mounts via `build.secrets` and `RUN --mount=type=secret` as supported by your tooling. For container runtime, use `secrets` or an appropriate secret manager; never assume `.env` is a secure password store.

### 8.5. Healthchecks and `depends_on` Do Not Replace Image Policies

`pull_policy` determines the image source; `healthcheck` monitors container health; `depends_on` coordinates startup order. Pulling an image successfully does not mean the database is ready; a healthy service does not prove it runs the latest image. Design each layer properly and implement retry logic in your application.

## 9. Diagnosing Common Scenarios

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| Edited code, yet API still runs old version | Image wasn't rebuilt or container wasn't recreated; registry image took precedence | Check `build`/`pull_policy`, run `docker compose build api` then `docker compose up -d api`; verify running image. |
| `pull_policy: always` fails to reach registry | DNS/proxy/network/login or registry failure | Check network, registry permissions, login state, and Docker context. |
| `pull_policy: never` reports image not found | Image is absent on the target Engine | Run `docker image ls`/`inspect` in the right context; stage the image before running. |
| `pull_policy: build` reports missing Dockerfile | Wrong `build.context` or `dockerfile` path | Run `docker compose config`; verify the Dockerfile and build context paths. |
| `docker compose build` finished, yet app unchanged | Old container is still running | Run `docker compose up -d` and check whether the container was recreated. |
| Build finishes fast despite `pull_policy: build` | BuildKit reused build cache | Normal behavior; only add `--no-cache` when genuinely needed. |
| Base image not updated despite rebuild | Build used local/cached base image | Run `docker compose build --pull` and follow base image/digest review processes. |
| Two machines run the same tag with different software | Tag changed or Engine caches differ | Pin digests, manage releases, and compare image IDs/digests. |
| `pull` succeeded, yet container still uses old image | Pull does not automatically restart services | Run `docker compose up -d <service>` and verify the container's image. |
| Image runs, yet DB reports unhealthy | Runtime/healthcheck/config/volume/secrets error, not a pull error | Check `docker compose ps`, `logs db`, volume permissions, secrets, and DB config. |
| CI build fails authentication for sources | Missing registry/Git permissions or build secrets not supplied | Separate base image/source auth from runtime secrets; never hardcode tokens in Dockerfiles. |
| Image exists locally, missing on remote Engine | Different Docker context/Engine | Run `docker info`, `docker context show`, and check the target Engine's image store. |

### Layered Investigation Flow

```mermaid
flowchart TD
    A["Service runs wrong image or fails"]
    B["Verify active Docker context/Engine"]
    C["docker compose config:<br/>image, build, pull_policy"]
    D{"Has build: from source?"}
    E["Check Dockerfile/context<br/>build cache/base image"]
    F["Check tag/digest, registry,<br/>pull auth, and local image"]
    G["docker compose up -d<br/>to apply desired image"]
    H["docker compose ps/logs/images<br/>check runtime and healthcheck"]
    A --> B --> C --> D
    D -->|Yes| E --> G
    D -->|No| F --> G
    G --> H
```

Never delete volumes, wipe all images, or run `down -v` simply because old code appears. First isolate whether the problem lies in the **image policy**, the **build/pull step**, the **container's active image**, or the **application runtime**.

## 10. Self-Check Exercises

### Question 1 — Both `image` and `build` Present

Configuration:

```yaml
services:
  api:
    image: registry.example.com/team/api:dev
    build: ./api
```

A student assumes that because `build` is present, every `up` definitely rebuilds local source. Is that true? What should be added to express that intent?

**Answer:** Not necessarily. When both `image` and `build` exist, Compose evaluates `pull_policy`; if omitted, it may try pulling the image first and only build if no matching image exists. If local source should be the primary source, declare `pull_policy: build` and explicitly run `docker compose up --build` when needed.

### Question 2 — Image Missing in Offline Environment

Configured with `image: internal-api:tested` and `pull_policy: never`. The target Engine lacks that image. When running `docker compose up -d`, will Compose pull or build?

**Answer:** Under `never`, Compose will not pull; if the image is absent, container creation fails. Either pre-load/transfer the image to the target Engine or choose another appropriate policy. To build, you must configure `build` and an explicit build workflow.

### Question 3 — Why Pull Succeeded Yet Server Didn't Update

You run `docker compose pull api`, observe a new image download, yet the running container's HTTP response does not change. What step is missing?

**Answer:** `pull` does not replace running containers. Run `docker compose up -d api` so Compose applies the new image, then verify with `docker compose ps` and `docker compose images`.

### Question 4 — Choosing Policies for Three Services

A stack consists of an actively developed API, Redis using a pre-built image, and an internal tool that must be preloaded with zero Internet access. Propose `build`/`image`/`pull_policy` for each.

**Suggested answer:**

```yaml
services:
  api:
    build: ./api
    image: app-api:dev
    pull_policy: build

  redis:
    image: redis:7.4-alpine
    pull_policy: missing

  offline-tool:
    image: company-tool:verified
    pull_policy: never
```

Ensure `company-tool:verified` is staged on the Engine. If the entire environment is air-gapped, Redis must also be preloaded with an appropriate policy rather than expecting a pull when missing.

### Question 5 — Cache and Data

An engineer runs `docker compose build --no-cache api`. Does that delete PostgreSQL data in a named volume? Does it automatically update the running API container?

**Answer:** No. `--no-cache` controls the build cache. Named volumes follow a separate data lifecycle, and building an image does not recreate containers. Run `up` to apply the new image.

### Question 6 — CI Uses a New Tag on an Older Runner

Two CI runners both use `my-api:latest` with `pull_policy: missing`. Can you guarantee both runners always run the identical image? What is a better guarantee?

**Answer:** No. `latest` has special pull handling, tags change over time, pull timing differs, and registries can overwrite tag contents. Publish images with immutable digests, keep build inputs fixed, and deploy by digest.

---

## References

- [Docker Docs — Compose Specification: pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Compose Build Specification: Using build and image](https://docs.docker.com/reference/compose-file/build/#using-build-and-image)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/)

**Key takeaway:** `build` describes **how to create an image from source**, `image` identifies **the artifact to run**, and `pull_policy` specifies **how Compose chooses the image source**. For development, build explicitly; for deployment environments, prefer pulling built/tested images with pinned versions/digests; for offline environments, require pre-staged images. Always distinguish build cache from image store, pull/build operations from container recreation, and container lifecycles from named volume data so your Docker Compose stack runs reliably, reproducibly, and transparently.
