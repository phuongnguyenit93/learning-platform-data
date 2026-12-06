# Selecting a Target in a Multi-Stage Dockerfile

In the **Image Builds** chapter, an important capability of Docker Compose is selecting a **target stage** when building an image from a **multi-stage Dockerfile**. The same source code can have a development image, a stage that runs tests during the build, and a leaner image for running the application. With Compose, the `build.target` field specifies which stage in the Dockerfile to build up to.

Core point: **`build.target` selects the output of the image build process, while `docker compose up` runs containers from the built image**. Choosing the wrong target can leave a container without a startup command, include unnecessary development tools, or unintentionally skip intended test steps. This lesson covers distinguishing stages from targets, configuring targets accurately in Compose, inspecting the selected image, and troubleshooting issues when switching between development and integration testing environments.

## 1. Why Does a Dockerfile Have Multiple Stages?

In a simple Dockerfile, instructions like `FROM`, `RUN`, `COPY`, and `CMD` usually build a single final image. However, the build environment may need compilers, test tools, source code, or dependencies that the runtime image does not need. **Multi-stage builds** split this process into named stages.

~~~dockerfile
FROM python:3.12-slim AS base
# Shared base setup

FROM base AS development
# Development-oriented configuration

FROM base AS test
# Run the test suite during the build

FROM base AS production
# Runtime application configuration
~~~

Each `FROM ... AS <stage-name>` line starts a new stage. Names like `base`, `development`, `test`, and `production` are **stage aliases**, not Compose service names. One stage can inherit from a previous stage via `FROM base` or copy artifacts from another stage via `COPY --from=...`. Docker builds the **specified target** and the stages it depends on; stages outside that dependency chain do not necessarily get built.

Without a specified target, a multi-stage Dockerfile normally uses the **final stage** as its output. Therefore, if the Dockerfile ends with `production`, `docker build .` outputs the production stage; if Compose specifies `build.target: development`, the image built for Compose is the development stage even though it is not at the end of the Dockerfile.

### Distinguishing Terminology

| Term | Meaning | Example |
| --- | --- | --- |
| `stage` | A phase in a Dockerfile starting with `FROM` | `FROM base AS test` |
| `target` | The stage selected as the build output | `--target test` or `build.target: test` |
| `build.context` | Source directory Docker is permitted to access for the build | `./api` |
| `build.dockerfile` | Path to the Dockerfile relative to the context | `Dockerfile` |
| `build.args` | Values for Dockerfile `ARG` instructions; typically adjust build behavior | `PYTHON_VERSION: "3.12"` |
| `image` | Name/tag of the image built or used when running containers | `target-lab-api:production` |
| `service` | Application component definition in Compose | `services.api` |
| `container` | Instance created and run from an image | `target-lab-api-1` |

A **target is not an image tag name**. `build.target: production` selects the `production` stage, while `image: example-api:prod` sets the name/tag of the resulting image. These two values can differ; establish a clear convention so operators can inspect images easily.

## 2. How Does `build.target` Work in Compose?

Typical syntax:

~~~yaml
services:
  api:
    image: example-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
      target: development
~~~

When you run `docker compose build api`, Compose uses `./api` as the build context, reads `Dockerfile` inside that context, and instructs the Docker builder to build up to the `development` stage. If successful, the resulting image is tagged `example-api:dev`. **The `build` command only builds the image; it does not automatically replace running containers.**

To apply the image and run the service, use:

~~~bash
docker compose up -d --build api
~~~

The `--build` flag requests building the image before `up`. `up` then creates, starts, or recreates the affected container if the configuration or image changed. If the application also depends on other services, Compose handles those dependencies according to the model.

### Selecting a Target via Docker CLI vs. Compose CLI

| Method | Syntax | Scope |
| --- | --- | --- |
| Docker CLI | `docker build --target development -t example-api:dev ./api` | Selects a stage for **one direct build command**. |
| Compose YAML | `build: { context: ./api, target: development }` | Declares the stage for a **service** when Compose builds. |
| Compose with variable | `target: ${BUILD_TARGET:-development}` | Interpolates the stage name before building the service. |

Note: the `--target` flag belongs to `docker build`; with `docker compose build`, declare `build.target` in the Compose model rather than assuming the same CLI flag exists.

### Stage Dependency Graph

~~~mermaid
flowchart TD
    B["base: Python + libraries + app.py"]
    B --> D["development: CMD runs API, APP_MODE=development"]
    B --> T["test: COPY tests + RUN unittest"]
    B --> P["production: CMD runs API, non-privileged USER"]
    D --> R1["Build target=development → dev image"]
    T --> R2["Build target=test → image with tests run at build time"]
    P --> R3["Build target=production → runtime image"]
~~~

In this diagram, `production` only inherits from `base`, **not from `test`**. Therefore, building the `production` target **does not automatically run** `RUN unittest` from the `test` stage. This is an important distinction: having a stage named `test` in the Dockerfile does not mean every target gets tested.

To ensure tests run before publishing, a pipeline can build `--target test` and proceed to build `production` only if tests pass. Another approach is designing the stage dependency graph so the final target genuinely depends on the required artifact or verification step. For this lab, two separate builds make observation straightforward.

## 3. Lab: One Dockerfile, Three Targets, and a Two-Container Stack

We will build a small Python HTTP application (service `api`) using Redis (service `redis`) to count visits. **Multi-stage builds** apply only to the `api` image; Redis uses a pre-built image. The stack includes an internal network, a named volume persisting Redis data, and healthchecks supporting integration testing.

Learning goals:

1. Build the `development` target to run the API and verify the environment.
2. Build the `test` target to run unit tests **during the build phase**.
3. Build the `production` target to run the API under a non-privileged user.
4. Switch targets via `.env` and observe the image and container ID change while Redis data remains intact.

You need Docker Engine/Docker Desktop and Docker Compose CLI v2. Verify with `docker compose version`. Create these files in a new directory:

~~~text
target-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py
    └── tests/
        └── test_app.py
~~~

### 3.1. Application and Dependencies

`api/requirements.txt`:

~~~text
redis==5.2.1
~~~

`api/app.py`:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis
from redis.exceptions import RedisError


def format_message(mode):
    return f"Hello from {mode}"


class Handler(BaseHTTPRequestHandler):
    def respond(self, status_code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
            return

        if self.path != "/":
            self.respond(404, {"error": "not_found"})
            return

        try:
            client = Redis(
                host=os.environ.get("REDIS_HOST", "redis"),
                port=6379,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            visits = client.incr("visits")
        except RedisError:
            self.respond(503, {"error": "redis_unavailable"})
            return

        self.respond(
            200,
            {
                "message": format_message(
                    os.environ.get("APP_MODE", "unknown")
                ),
                "visits": visits,
            },
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API has two endpoints: `/health` returns HTTP server status, while `/` connects to Redis and increments `visits`. The health endpoint demonstrates HTTP process responsiveness, **not a comprehensive check of Redis connectivity**. The app returns HTTP 503 if Redis is unreachable. Real production services require auth, load control, logging, and proper retry strategies.

`api/tests/test_app.py`:

~~~python
import unittest

from app import format_message


class FormatMessageTest(unittest.TestCase):
    def test_development(self):
        self.assertEqual(
            format_message("development"),
            "Hello from development",
        )

    def test_production(self):
        self.assertEqual(
            format_message("production"),
            "Hello from production",
        )


if __name__ == "__main__":
    unittest.main()
~~~

These unit tests do not require a Redis connection. They demonstrate creating a target with a `RUN` test step right inside the image build. A real integration test suite still needs to run API and Redis together and verify `/`.

### 3.2. Multi-Stage Dockerfile

Contents of `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim AS base

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

FROM base AS development
ENV APP_MODE=development
CMD ["python", "app.py"]

FROM base AS test
COPY tests/ ./tests/
RUN python -m unittest discover -s tests -v

FROM base AS production
ENV APP_MODE=production
USER 10001:10001
CMD ["python", "app.py"]
~~~

**Reading the Dockerfile stage by stage:**

- **`base`**: uses Python, sets the working directory, installs the Redis library, and copies application code. Stages using `FROM base` share the results of these steps through the build cache.
- **`development`**: inherits from `base`, sets `APP_MODE=development`, and defines `CMD` to start the server. This is a runnable target.
- **`test`**: inherits from `base`, copies tests, and runs `unittest` when the builder executes `RUN`. If tests fail, building the `test` target fails. This is a **build-time verification target**, not designed to run as a long-lived HTTP service.
- **`production`**: inherits from `base`, sets `APP_MODE=production`, switches to a non-privileged user ID, and defines `CMD` to run the server. This stage **does not** contain the `tests` folder copied into the `test` stage.

All stages currently share the same Python runtime and libraries because this exercise focuses on **selecting a target**. For compiled applications, the build stage typically contains compilers while the runtime stage holds only the binary and minimal libraries; `COPY --from=build` transfers artifacts to the runtime stage. Naming a stage `production` does not automatically make the image smaller or safer; image quality depends on the Dockerfile contents.

**Caching note:** Modifying `app.py` invalidates `COPY app.py` and its dependent steps. Modifying `tests/test_app.py` affects the `test` stage, yet does not invalidate the `production` target because `production` does not depend on `test`. Modern builders like BuildKit evaluate the target's dependency graph and typically skip unneeded stages.

### 3.3. Compose File Selecting the Target

Contents of `compose.yaml`:

~~~yaml
name: target-lab

services:
  api:
    image: target-lab-api:${BUILD_TARGET:-development}
    build:
      context: ./api
      dockerfile: Dockerfile
      target: ${BUILD_TARGET:-development}
    environment:
      REDIS_HOST: redis
    ports:
      - "127.0.0.1:${API_PORT:-8000}:8000"
    depends_on:
      redis:
        condition: service_healthy
    networks:
      - backend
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

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

Initial `.env` contents:

~~~dotenv
BUILD_TARGET=development
API_PORT=8000
~~~

Here `BUILD_TARGET` is interpolated into both **`build.target`** and the **`image` tag**. This makes it easy to observe which image was built and run: `target-lab-api:development`, `target-lab-api:production`, or `target-lab-api:test`. This is a **lab convention**, not a mandatory rule requiring stage names to match image tags.

`build.context: ./api` ensures Docker only sends the required files inside the application directory to the builder rather than the entire lab folder. `dockerfile: Dockerfile` is resolved relative to the build context. If the Dockerfile is placed elsewhere, declare the proper path. `redis` has no `build` section, so Compose pulls/uses its image from the registry/cache; changing the `api` target does not alter `redis`.

The network and volume let the API reach Redis via the service DNS name `redis` without publishing port 6379 to the host. The named volume `redis_data` persists Redis data beyond container lifecycles. `depends_on.condition: service_healthy` waits for Redis to become healthy during API startup; it is not a runtime recovery mechanism if Redis drops connection later.

Logic diagram:

~~~mermaid
flowchart LR
    DF["api/Dockerfile"]
    DF --> B["base"]
    B --> D["development"]
    B --> T["test"]
    B --> P["production"]
    E[".env: BUILD_TARGET"] --> C["Compose: build.target + image tag"]
    C --> D
    C --> T
    C --> P
    D --> API["api container when using dev target"]
    P --> API2["api container when using prod target"]
    API --> R["redis service"]
    API2 --> R
    R --> V[("Named volume redis_data")]
~~~

## 4. Selecting the `development` Target and Verifying the Running Image

From inside the `target-lab` directory, validate the model:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Under `api.build.target` in `docker compose config`, expect `development`. Under `api.image`, expect `target-lab-api:development`. The `config` command **neither builds images nor creates containers**. It catches variable typos, invalid YAML, or incorrect Compose fields.

Build and run:

~~~bash
docker compose build api
docker compose images
docker compose up -d --wait
docker compose ps
~~~

- `docker compose build api` uses the `development` target to create the API image. It does not start the application.
- `docker compose images` displays images used by existing project containers; before `up`, if no containers exist yet, this output might not list the newly built API image. To inspect local images immediately, use `docker image ls target-lab-api`.
- `docker compose up -d --wait` creates/starts API and Redis. If your Compose version lacks `--wait`, use `up -d` and check `ps`/`logs`; `--wait` only waits for running/healthy status per healthchecks and is not a functional test.
- `docker compose ps` shows service statuses; Redis must be healthy to satisfy `depends_on` during API startup.

Open **http://localhost:8000/** in a browser or send an HTTP GET request. With Redis running, the JSON looks like this (`visits` increments on each request):

~~~json
{
  "message": "Hello from development",
  "visits": 1
}
~~~

Checking `http://localhost:8000/health` returns `{"status":"ok"}`. The `message` field proves the app is reading `APP_MODE` configured by the **Dockerfile `development` stage**; because this is not sole proof of image provenance, combine it with image tag checks and container inspection.

Inspect:

~~~bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose logs --tail=50 redis
docker compose exec api python -c "import os; print(os.getenv('APP_MODE'))"
docker image ls target-lab-api
~~~

The `exec` command prints `development` for the dev API. With Compose v2, default names are typically `target-lab-api-1` for the API container and `target-lab_backend` for the network; use `docker compose ps` to confirm since names can vary with project name or run flags.

### Image ID vs. Container ID

An **image** is the build output of a target, with its own ID and layers. A **container** is an instance created from an image, with its own ID. When you switch targets and reapply with `up`, the API container is recreated using the new image; the container ID typically changes, while Redis and its named volume continue running.

You can inspect the specific image and container IDs using:

~~~bash
docker image inspect target-lab-api:development
docker compose ps -q api
~~~

In `docker image inspect`, look at `Id`, `RepoTags`, `Config.Env`, and `Config.Cmd`. To compare with the running container, take the name/ID from `docker compose ps` and run `docker container inspect <container-id>`. An image tag can be reassigned to a new image upon rebuild; it is not immutable like a digest.

## 5. Building the `test` Target: When Do Tests Run?

In the Dockerfile from Section 3, the `test` stage inherits from `base`, copies `tests`, and runs:

~~~dockerfile
RUN python -m unittest discover -s tests -v
~~~

To test the `test` stage directly via Docker CLI, run from `target-lab`:

~~~bash
docker build --target test -t target-lab-api:test ./api
~~~

If all unit tests pass, the build succeeds and creates `target-lab-api:test`. If an assertion fails, `RUN` returns a non-zero exit code and the build fails. The purpose of the `test` stage is to **gate the pipeline when tests fail**, not to provide a long-running HTTP server.

To select the `test` stage through Compose:

1. Change `BUILD_TARGET=test` in `.env`.
2. Run `docker compose config` and verify `api.build.target: test` and tag `target-lab-api:test`.
3. Run `docker compose build api` to execute the test build.
4. After confirming tests PASS, **change `BUILD_TARGET` back to `development` or `production` before running `docker compose up`**.

The `test` stage in this lab declares no server `CMD` because it is intended for build-time verification. Running `up` directly with `BUILD_TARGET=test` results in a container that does not serve HTTP like `development` or `production`, and the API healthcheck will fail as expected.

### Does the `test` Stage Run Automatically When Building `production`?

**Not with this Dockerfile.** `production` uses `FROM base`, not `FROM test`, and does not `COPY --from=test`. Therefore running:

~~~bash
docker build --target production -t target-lab-api:production ./api
~~~

does not guarantee `RUN unittest` executed. Placing the `test` stage above `production` in the file creates no automatic dependency. Builders like BuildKit only need to build stages in the target's dependency graph.

In CI, you can chain them sequentially:

~~~bash
docker build --target test -t target-lab-api:test ./api
docker build --target production -t target-lab-api:production ./api
~~~

The second step executes only if the first succeeds according to pipeline rules. When running manually, check the exit code of the test command before continuing. This covers **unit logic**; integration testing API + Redis still requires running the stack and calling `/`.

### What If You Want `production` to Depend Directly on `test`?

You can structure the Dockerfile differently so `production` inherits from or copies an artifact from a stage that ran tests, using `FROM test AS ...` or `COPY --from=test`. However, you must deliberately avoid carrying test files, toolchains, or build secrets into the final image. Stage dependency design is a Dockerfile architecture choice, not an automatic side effect of `build.target`.

## 6. Switching to the `production` Target with Compose

Update `.env` to:

~~~dotenv
BUILD_TARGET=production
API_PORT=8000
~~~

Inspect the interpolated configuration:

~~~bash
docker compose config
~~~

Verify two fields on `api`:

~~~yaml
image: target-lab-api:production
build:
  context: ./api
  dockerfile: Dockerfile
  target: production
~~~

This snippet shows only the relevant portion; actual `config` output normalizes paths and includes other fields. Now apply the new target:

~~~bash
docker compose up -d --build --wait
docker compose ps
docker compose exec api python -c "import os; print(os.getenv('APP_MODE'))"
docker image ls target-lab-api
~~~

Building the `production` target produces a new image tagged `target-lab-api:production`. Because the `api` image/config changed, `up` recreates the API container. Redis does not rebuild because it uses `image: redis:7-alpine` and does not depend on the API build target. The named volume `redis_data` remains attached to Redis.

The `exec` command now prints `production`. Calling `http://localhost:8000/` returns `Hello from production` and the visit counter continues incrementing, assuming Redis and its existing volume were preserved.

**Attention:** Running `docker compose build api` after changing the target builds the new image, yet **does not replace the running API container**. To switch the container to the newly built image, run `docker compose up -d`. You can combine both with `docker compose up -d --build` to avoid forgetting the update step.

### Using Separate Compose Configs Instead of Repeatedly Editing `.env`

In larger projects, you can keep a shared base config and add dedicated override files for development, testing, and production. For instance, an override file might only need:

~~~yaml
services:
  api:
    build:
      target: production
    image: target-lab-api:production
~~~

When invoked with multiple `-f` files, Compose merges the models in order. Always verify with `docker compose -f compose.yaml -f compose.prod.yaml config`. This is a **configuration organization choice**, not a strict requirement; this lab uses `.env` to keep the example compact and highlight target interpolation.

If using a production override like the one above, avoid letting `BUILD_TARGET` in `.env` conflict with other fields. In practice, maintain a single clear source of truth for the target.

## 7. When Should You Choose Each Target?

| Target | Purpose | Required Image Contents | What Not to Assume |
| --- | --- | --- | --- |
| `development` | Local execution, fast debugging | Required development tools and config | Does not automatically meet production optimization/security standards. |
| `test` | Unit tests, CI build checks | Application code, dependencies, and tests | Building the `test` stage does not make the image a ready-to-run server. |
| `production` | Running the app after passing verification | Runtime and only truly required artifacts | Naming a stage `production` does not automatically make it small, secure, or tested. |

For integration testing environments, you typically run API + Redis using a production-like target, then call HTTP endpoints and verify data. Building only the `test` stage proves unit tests passed at build time; it does not verify networking, volumes, healthchecks, or runtime Redis connectivity.

### A Sound Pipeline Organization

~~~mermaid
flowchart TD
    A["Source code + Dockerfile + Compose YAML"]
    A --> T["Build --target test"]
    T --> Q{"Unit tests pass?"}
    Q -->|No| X["Stop pipeline, inspect build logs"]
    Q -->|Yes| P["Build production target"]
    P --> U["Compose up -d --build"]
    U --> H{"API + Redis healthy?"}
    H -->|No| L["Check ps / logs / healthcheck"]
    H -->|Yes| I["Call API and run integration tests"]
~~~

Depending on the project, a pipeline may add image vulnerability scanning, digest pinning, image signing, database migrations, and secret management. `build.target` only solves **selecting the output stage**, not those additional steps.

## 8. Build Options and Common Confusions

| Property / Command | Effect | Misconception to Avoid |
| --- | --- | --- |
| `build.context` | Selects the source directory for the builder. | Not the Dockerfile name or stage name. |
| `build.dockerfile` | Specifies the Dockerfile to read. | Not the target stage. |
| `build.target` | Selects the output stage in the Dockerfile. | Not the container's runtime `command`. |
| `build.args` | Passes Dockerfile `ARG` values into the build. | Does not change the target unless the Dockerfile uses an arg for that purpose. |
| `image` | Sets the name/tag of the image used by the service. | An image tag does not prove the intended stage was built. |
| `docker compose build api` | Builds the service's image. | Does not start or recreate running containers. |
| `docker compose up -d --build` | Builds and applies changes to running services. | Does not automatically execute an independent `test` stage if the target doesn't depend on it. |
| `docker compose pull` | Pulls images according to policy/scenario. | Does not replace building from local source when a service uses `build`. |
| `docker compose build --no-cache api` | Bypasses build cache to rebuild steps. | Not a way to choose a new stage; target still comes from Compose. |
| `docker compose down` | Removes project-managed containers and networks. | Preserves named volumes and images by default. |

### Is Changing `build.args` Equivalent to Changing `build.target`?

No. Consider:

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim AS base
~~~

and in Compose:

~~~yaml
build:
  context: ./api
  args:
    PYTHON_VERSION: "3.12"
  target: production
~~~

`args.PYTHON_VERSION` changes the build argument the Dockerfile uses to select a base image; `target: production` selects the output stage. Declare `ARG` before `FROM` when referencing that argument in a `FROM` line as shown. Never store passwords or tokens in build args: values can leak in metadata/history, logs, or caches depending on usage.

### What About Build-Time Secrets?

Secrets needed during **build** (such as fetching dependencies from a private registry) differ from secrets provided to containers at **runtime**. With BuildKit, an appropriate pattern is using a secret mount with `RUN --mount=type=secret,...` and declaring the secret source via `build.secrets` in Compose. Runtime secrets are typically declared via `services.<service>.secrets`. Never put tokens in `ARG` or `ENV` just so the builder can access them.

The API + Redis lab above requires no build secrets; do not add fake tokens to the YAML just for illustration.

### Caching and Reproducible Builds

If source code and dependencies do not change, the builder can reuse cached layers, speeding up builds. Run `docker compose build --no-cache api` when verifying a clean build, keeping in mind that re-running may fetch newer dependencies if versions/digests are unpinned. To improve reproducibility between dev machines and CI:

- Pin base images with explicit tags or digests when high precision is required.
- Pin library versions and use lockfiles/dependency controls.
- Use `.dockerignore` to exclude unnecessary files from the build context, especially secret files, bulky test data, and local build artifacts.
- Ensure the selected target name exists in the active Dockerfile.
- Verify build outputs with tests and image/container inspection rather than relying solely on tag names.

## 9. Troubleshooting When Building the Wrong Target

When encountering errors, first compare the **intended target** against the **interpolated Compose target**, then inspect the **built image** and **running container**.

~~~bash
docker compose config
docker compose build api
docker compose ps -a
docker compose logs --tail=100 api
docker image ls target-lab-api
~~~

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| Build fails saying target not found | `build.target` does not match any stage name after `AS` | Check the Dockerfile and `docker compose config`; use the exact stage name. |
| Built the wrong stage | `BUILD_TARGET` from shell/`.env` or an override file differs from expected | Inspect interpolated config; check project name and `-f` file list. |
| Build succeeds, yet API does not run | Selected `test`, a stage lacking a server `CMD` | Use `development` or `production` target for the runtime service. |
| API still prints "development" after switching to production | Only ran `build` without `up`, or container still uses old image | Run `docker compose up -d --build`; check with `exec` / image inspect. |
| Edited Dockerfile with no apparent effect | Build cache or edit lies outside the target's dependency graph | Read build logs; check `COPY` and stage dependencies; use `--no-cache` only with reason. |
| Unit tests did not run when building `production` | `production` does not depend on `test` | Build `test` target separately before `production` or restructure the stage graph. |
| API is healthy, yet `/` returns 503 | API HTTP server is up, Redis is unreachable | Check `docker compose ps`, Redis logs, network, hostname, and app config. |
| Redis lost data after re-running | Ran `down --volumes`, changed project name, or altered mounts | Check `docker volume ls`/`inspect`; never delete volumes holding needed data. |
| Build fails missing `requirements.txt` or `tests/` | Wrong `build.context` or `COPY` path | Check `./api` directory, copied files, and `.dockerignore`. |
| Production image still contains test files | Production stage inherits or copies from a stage containing tests | Review `FROM`/`COPY --from` dependencies and image contents. |

When a container shows the expected image tag yet behaves unexpectedly, run `docker container inspect` to check `Image`, `Config.Env`, and `Config.Cmd`. If Compose is operating on a different project (due to `-p`, `COMPOSE_PROJECT_NAME`, `name`, or working directory), you may be inspecting containers from a different stack. Always verify before removing or recreating.

## 10. Data Lifecycle When Switching Targets

Switching the API image target affects the **API container**, not Redis data deletion. In this lab, the named volume `redis_data` is mounted at `/data` in Redis, with AOF persistence enabled via `--appendonly yes`. When switching `development` → `production` with `up -d --build`, Redis can continue running with the same volume, so the `visits` counter stays intact and keeps incrementing.

To verify, inspect:

~~~bash
docker compose exec redis redis-cli GET visits
docker compose ps -a
docker volume ls --filter "label=com.docker.compose.project=target-lab"
~~~

If the API is running, hit `/` a few more times and read `visits` again. Even if the Redis container is recreated, data is preserved as long as the project name, volume, and mount configuration stay unchanged.

Command comparison:

| Command | Primary Impact | Redis Data in Named Volume |
| --- | --- | --- |
| `docker compose build api` | Builds the API image | Does not touch volume data directly. |
| `docker compose up -d --build` | Builds and applies services | Typically preserves the existing Redis volume. |
| `docker compose stop` | Stops containers | Preserves volumes. |
| `docker compose down` | Removes project containers and networks | **Preserves named volumes by default.** |
| `docker compose down --volumes` | Also removes declared named volumes and associated anonymous volumes | **Deletes unbacked-up data.** |

Do not run `down --volumes` to "fix a target" when data matters. For test environments needing clean state, define explicitly when to reset and re-seed fixtures; for stateful environments, back up volumes and application data as required.

## 11. Practice Exercises and Self-Assessment

**Exercise 1 – Read the Stage Graph.** From the lab Dockerfile, sketch the relationships `base → development`, `base → test`, and `base → production`. When building the `production` target, does `RUN unittest` execute? Why or why not? How would you change the pipeline to guarantee tests run?

**Exercise 2 – Select the Right Target.** Keep `BUILD_TARGET=development`, and run `docker compose config`, `docker compose build api`, and `docker compose up -d --wait`. Record the API image tag, container ID, `APP_MODE`, and JSON from `/`.

**Exercise 3 – Build-Time Testing.** Run `docker build --target test -t target-lab-api:test ./api`. Temporarily alter an assertion in the test file to make it fail, rebuild, and observe the exit code and logs. Revert the assertion. Why does running `up` directly with the `test` target fail to serve as a long-lived HTTP service?

**Exercise 4 – Switch to Production.** Set `BUILD_TARGET=production` in `.env` and run `docker compose up -d --build --wait`. Compare the image tag, container ID, and `APP_MODE` against `development`. Does the Redis counter keep incrementing? Explain the lifecycle difference between the API container and the Redis volume.

**Exercise 5 – Predict Build-Only Behavior.** With the API running `development`, change the target to `production` and run only `docker compose build api`. What happens to the running container? Which command is needed next to apply the new image?

**Exercise 6 – Error Analysis.** A pipeline has a Dockerfile containing a `test` stage, yet builds straight to `production`. The build succeeds, and later integration tests fail on Redis connectivity. Identify two limitations: (a) why the unit tests in `test` may not have run; (b) why passing unit tests does not replace runtime Redis network/service checks.

**Exercise 7 – Configuration Organization.** Compare two ways of selecting a target: (a) `BUILD_TARGET` in `.env`; (b) a dedicated Compose override file. Explain how `docker compose config` prevents deploying the wrong target and why you should not rely solely on an image tag as proof.

**Completion criteria:** You can identify `FROM ... AS ...` stages and their dependency graph; configure `build.context`/`dockerfile`/`target` accurately; distinguish target from image tag, service, and container; switch environments using `up -d --build`; verify via `config`, image/container inspect, and app endpoints; preserve Redis data when recreating the API container; and know when to run the `test` stage separately before `production`.

## Key Takeaways

**`build.target` is how Docker Compose selects a specific stage in a multi-stage Dockerfile to create a service's image.** The target determines which Dockerfile instructions and dependent stages contribute to the image, whereas `image` is only the identifying name/tag for the result. `docker compose build` creates the image without updating running containers; `docker compose up -d --build` both builds and applies the stack. The `test` stage only executes when included in the selected build graph or built explicitly. In multi-container applications, switching the API target does not automatically delete networks/volumes or change Redis data management logic. Verify build results, runtime state, healthchecks, and data persistence together to build reproducible development and integration testing environments.
