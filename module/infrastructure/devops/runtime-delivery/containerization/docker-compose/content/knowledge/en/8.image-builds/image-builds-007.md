# Using Cache to Speed Up Builds and Recognizing When to Rebuild in Docker Compose

When building applications with Docker Compose, developers repeatedly cycle through **edit source code → build image → run container → test**. If changing one line of code required re-downloading every library, feedback loops would crawl. Conversely, if Docker reuses an old cached result at the wrong moment, the container may still run the previous version of your app.

Docker eliminates most build overhead using the **build cache**. Compose declares `build:` and invokes the builder, while Docker/BuildKit decides which steps can reuse cache. This lesson belongs to the **Image Builds** chapter of the **DEVOPS_DOCKER_COMPOSE** module and focuses on answering three questions:

1. What does Docker cache, and why does instruction order in a Dockerfile affect speed?
2. When source code, dependencies, base images, or config variables change, **do you need to rebuild**?
3. After rebuilding, what must you do so the **running container actually uses the new image**?

Answering these three questions correctly lets you design reproducible development and integration testing stacks, coordinating builds with healthchecks, networks, volumes, environment variables, and secrets without wasted time.

## 1. Distinguishing Image Builds, Build Cache, and Running Containers

A Compose service can use an existing image or build its own:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: example-api:dev
```

In this example:

- `services.api`: Compose **service** definition.
- `build.context`: path to the **build context** (files the builder is permitted to read).
- `build.dockerfile`: instructions for creating the image, resolved relative to the build context here.
- `image`: name/tag assigned to the resulting image; when both `build` and `image` are present, whether Compose pulls or builds also depends on the pull policy and command invoked.
- **Build cache**: intermediate step outputs that the builder can reuse on subsequent builds.
- **Running container**: an instance created from an image at startup; it **does not automatically change** just because a new image was built.

The lifecycle looks like this:

```mermaid
flowchart LR
    S["Source code + Dockerfile + context"] --> B["BuildKit: check cache and build"]
    K[("Build cache")] <--> B
    B --> I["New or reused image"]
    I --> U["docker compose up"]
    U --> C["Running container"]
    C --> H["HTTP / healthcheck / logs"]
```

**Separate the two actions:** `docker compose build api` updates the built image for the service; `docker compose up -d api` creates or updates the container according to current configuration and images. Finishing a build does not mean the process inside an older container has received the new code.

### Three Easily Confused Types of "Cache"

| Type | Stage Used | Example | What to Remember |
|---|---|---|---|
| **Docker/BuildKit build cache** | Image building | Results of `COPY`, `RUN pip install` | Reduces work on subsequent builds |
| **Cache mount in a build step** | When a `RUN` step actually executes | Package download dir `/root/.cache/pip` | Avoids re-downloading packages; does not mean the layer itself was cached |
| **Application runtime data** | When containers run | PostgreSQL named volume, bind-mounted source folder | Not build cache; `--no-cache` never deletes volume data |

There are also images cached in the Docker host's store and package-manager-internal caches; they affect build speed, yet should never be confused with whether a running container has switched versions.

## 2. How Are Dockerfile Steps Cached?

Consider a simple Dockerfile:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY app.py ./
CMD ["python", "app.py"]
```

The builder processes instructions in order. On a rebuild, it looks for an existing result matching the **current instruction and its relevant inputs**. If matched, the step shows `CACHED` or equivalent reuse output in BuildKit logs; if not, the step re-runs and subsequent dependent steps typically must rebuild as well.

```mermaid
flowchart TD
    F["FROM python:3.12-slim"] --> W["WORKDIR /app"]
    W --> R["COPY requirements.txt"]
    R --> P["RUN pip install"]
    P --> A["COPY app.py"]
    A --> C["CMD python app.py"]
    X["Edit app.py"] -.->|"Cache invalidated here"| A
    Y["Edit requirements.txt"] -.->|"Cache invalidated from COPY deps onward"| R
```

### 2.1. Cache Hit: Steps Reused

When the Dockerfile and relevant inputs do not change, the builder reuses stored results for matching steps. Thus, the second build finishes much faster than the first: there is no need to re-run `pip install` just to produce an identical image.

### 2.2. Cache Miss: Which Steps Must Re-Run?

Practical rules:

- `COPY`/`ADD` inspect source file metadata and contents for changes. Changes to **file contents or relevant metadata** invalidate cache; **changing modification time (`mtime`) alone** does not automatically invalidate a `COPY` cache entry.
- `RUN` relies on the command string, arguments, build environment, and the state from previous steps. Docker **does not ask remote package servers whether updates exist** before reusing a cached `RUN` step.
- Changing an instruction or input near the top of the Dockerfile usually forces **subsequent** steps to rebuild, even if source files near the end did not change.
- Factors such as a new base image, used build arguments, build settings, and target platform also affect cache validity.

For instance, `RUN apt-get update` does not re-run simply because a week passed. A cached build reuses that command's result. To pull package updates, you must intentionally invalidate or control inputs/build policies and manage versions. Cache speed and dependency freshness are **two goals to balance**.

**Do not treat a cache hit as a bug.** It is the expected result when inputs haven't changed. Only investigate stale cache when there is evidence that source files or build requirements actually changed.

## 3. `COPY` Ordering Is the Key to Speed

Both Dockerfiles below can produce a working app, yet their build performance differs dramatically.

### Cache-Busting Order

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN python -m pip install -r requirements.txt
CMD ["python", "app.py"]
```

`COPY . .` copies all context files (after `.dockerignore`) into the image **before** dependency installation. Whenever `app.py` changes, `COPY . .` misses cache and forces `pip install` to re-run, even though `requirements.txt` never changed.

### Cache-Friendly Order

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install -r requirements.txt
COPY app.py ./
CMD ["python", "app.py"]
```

Place **dependency manifests first**, install libraries, and copy frequently changing source code afterward:

1. Editing only `app.py`: `COPY requirements.txt` and `RUN pip install` remain cached.
2. Editing `requirements.txt`: dependency installation is re-evaluated, and later steps re-run.
3. Editing the top of the Dockerfile or the base image: more downstream steps are affected.

The same pattern applies across ecosystems:

| Ecosystem | Dependency Manifest / Lockfiles Copied Early | Subsequent Install Command |
|---|---|---|
| Node.js | `package.json`, `package-lock.json` | `npm ci` |
| Python | `requirements.txt` or tool lockfile | `pip install -r requirements.txt` |
| Java (Gradle/Maven) | Build files and required dependency metadata | Dependency resolution command per project layout |
| Go | `go.mod`, `go.sum` | `go mod download` |

This table illustrates **layer ordering principles**, not a copy-paste template for every framework. Some tools need extra config files or source files to resolve dependencies; adapt to your project's actual build process.

## 4. Build Context and `.dockerignore`: Fewer Files, Lower Risk

In Compose:

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
```

`context: .` sets the build root relative to the project directory in standard Compose setups. All files accessed by the builder via `COPY`/`ADD` must reside in the build context (aside from advanced mount/named-context features).

**`.dockerignore`** excludes files that do not belong in the context. Example:

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
.cache/
dist/
node_modules/
```

Benefits:

- Reduces data transferred/processed by the builder.
- Prevents meaningless churn from logs, virtualenvs, or build folders from invalidating `COPY . .`.
- Reduces the risk of sending files like `.env` containing secrets into the build context or image.

**Limitation:** `.dockerignore` is not a complete security barrier. Never embed real secrets in Dockerfiles, `ARG`, or commands writing secrets into image layers; when builds need private authentication, prefer BuildKit secret/SSH mounts. At the same time, avoid accidentally ignoring files truly needed for the build, such as `requirements.txt` or source code.

Editing a file **outside the context** or ignored by `.dockerignore` does not affect context-based `COPY` steps. If an app receives files via a **runtime bind mount**, host edits can reflect directly without rebuilding the image, which is runtime behavior rather than image packaging.

## 5. Full Hands-On Practice: Measuring Build Cache in Compose

We will build a Python Flask web service to observe changing source code vs. dependencies across different Dockerfile steps. You need a running Docker Engine/Docker Desktop, a modern Docker Compose plugin with BuildKit, free TCP port `8080`, and registry/package index access when caches are cold.

### 5.1. Project Structure

Create the following directory:

```text
build-cache-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── requirements.txt
└── app.py
```

**File `requirements.txt`:**

```text
Flask==3.1.1
```

This is a version-pinned direct dependency for the lab. For stricter production/CI reproducibility, lock transitive dependencies and control package/image sources per project policy.

**File `app.py`:**

```python
import os
from flask import Flask

app = Flask(__name__)

@app.get("/")
def home():
    greeting = os.environ.get("GREETING", "Hello from Compose")
    return f"{greeting} | app v1\n"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
```

The app serves HTTP on port `8080`. `GREETING` is passed **when running the container**, letting us distinguish runtime configuration changes from image rebuilds.

**File `Dockerfile`:**

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt

COPY app.py ./

EXPOSE 8080
CMD ["python", "app.py"]
```

Layer-by-layer breakdown:

| Instruction | Purpose | When Cache Typically Invalidates |
|---|---|---|
| `FROM python:3.12-slim` | Fetch Python base image | Base image/digest used changes |
| `WORKDIR /app` | Set working directory in image | Previous dependent steps change |
| `COPY requirements.txt ./` | Copy dependency manifest into image | File contents or relevant metadata change |
| `RUN --mount=type=cache,... pip install` | Install dependencies while keeping pip download cache outside the layer | Prior steps/inputs change or layer cache is bypassed |
| `COPY app.py ./` | Copy application source into image | `app.py` changes |
| `EXPOSE 8080` | Record expected listening port metadata | Preceding steps/instruction chain changes |
| `CMD ["python", "app.py"]` | Set default container startup command | Preceding steps/instruction chain changes |

`EXPOSE` is image metadata only and **does not publish the port to the host**. Compose handles publishing via `ports`.

Key detail on `RUN --mount=type=cache,target=/root/.cache/pip`: BuildKit persists **pip's package download cache** across re-runs of `pip install`, reducing network downloads. Cache mounts are **not packaged into the final image** and may be garbage-collected by the builder; builds must still work when the cache mount is empty. This differs from the **`RUN` step's layer cache**.

**File `.dockerignore`:**

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
.cache/
```

**File `compose.yaml`:**

```yaml
name: build-cache-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: build-cache-lab-web:dev
    environment:
      GREETING: "Compose build cache"
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
```

Service `web` uses the image Compose builds from the current context, tagged `build-cache-lab-web:dev`. A browser on the Docker host reaches `http://localhost:8080` via `ports`. The healthcheck uses Python's standard library inside the container for internal HTTP probing, requiring no extra `curl` install.

This lab uses **one service** to keep cache observation clear. In a multi-container stack, a source-built API shares a network with PostgreSQL/Redis; database services typically use pre-built images and named volumes for data persistence. Building a new API image **does not delete data in the database's named volume**, though the app still needs proper migrations and startup logic.

### 5.2. Initial Build and Container Startup

In a terminal, change into the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose build web
docker compose up -d web
docker compose ps
```

`docker compose build web` invokes the builder. On the first cold run, Docker pulls the Python base image, downloads Flask and its dependencies, and executes the Dockerfile steps. `docker compose up -d web` creates the container from the built image. Then verify:

```bash
curl http://localhost:8080
docker compose logs --tail=30 web
```

On Windows PowerShell where `curl` is an alias, use `curl.exe http://localhost:8080`. Expected HTTP output:

```text
Compose build cache | app v1
```

If the healthcheck has not turned healthy yet, re-check `docker compose ps` after a few seconds and read logs. Healthchecks do not fix app errors; they are observability signals.

### 5.3. Rebuild Without Changes: Observing Cache Hits

Run the build command again:

```bash
docker compose build web
```

With the same builder, context, and inputs, BuildKit marks steps as `CACHED`—including `COPY requirements.txt` and `RUN pip install`. If cached from an earlier exercise, even the first build may reuse some steps.

**Observations to note:** on the second run, did dependency installation execute again? Do `CACHED` lines appear? Did relative duration drop? Exact terminal output varies by Docker/BuildKit version and prior cache state; do not treat exact second counts as pass/fail criteria.

Rebuilding an identical image **does not force** Compose to recreate the container. Only when the image or configuration changes enough to require replacement does `up` recreate it.

### 5.4. Edit Only Source Code: Identifying Re-Run Steps

In `app.py`, change the return string to:

```python
return f"{greeting} | app v2\n"
```

Leave `requirements.txt` and `Dockerfile` untouched. Run:

```bash
docker compose build web
docker compose up -d web
curl http://localhost:8080
```

Expected output:

```text
Compose build cache | app v2
```

In the build logs, dependency download/install steps **are cached**; `COPY app.py` saw changed input, re-evaluated, and created a new layer. After `up -d web` applies the new image, the container serves `v2`.

**If you only run `docker compose restart web`** after editing a file copied into the image, you will still see `v1`: restarting reuses the existing container/image without rebuilding source code. Likewise, running `build` without `up` leaves the older container serving older code.

You can combine building and updating the container with:

```bash
docker compose up -d --build web
```

`--build` tells Compose to build the image before starting. It **does not bypass the entire build cache**: valid earlier steps are still reused.

### 5.5. Edit Dependency File: Observing Mid-Stack Cache Invalidation

Add a comment line to `requirements.txt`:

```text
Flask==3.1.1
# Update this file to illustrate dependency-layer invalidation.
```

Rebuild:

```bash
docker compose build web
```

Even though the Flask version did not change, **the contents of `requirements.txt` changed**. `COPY requirements.txt` no longer matches the prior result, forcing the subsequent `RUN pip install` step to execute again. Pip can still leverage the package cache at `/root/.cache/pip` to install faster.

This illustrates two independent cache layers:

- **`RUN` layer cache:** invalidated here because its preceding input layer changed.
- **Pip cache mount:** when `RUN` must re-run, it avoids re-downloading packages over the Internet.

Restore `requirements.txt` to just `Flask==3.1.1` and rebuild. The builder can reuse an older cache branch if still retained and inputs match; the cache does not necessarily keep "only the most recent build."

### 5.6. Change Only a Runtime Variable: Is a Rebuild Needed?

Keep Dockerfile and source code unchanged. Edit `compose.yaml`:

```yaml
environment:
  GREETING: "Hello from environment"
```

Apply the configuration:

```bash
docker compose config --quiet
docker compose up -d web
curl http://localhost:8080
```

Expected output if `app.py` is at `v2`:

```text
Hello from environment | app v2
```

Here `GREETING` is passed by Compose into the **container at runtime**. No image rebuild is needed because the program reads runtime environment variables. Compose recreates the container to apply the `environment` change while leaving the image untouched.

Distinguish:

- `environment:` on a service: **runtime** container configuration.
- `build.args:` on a service: **build arguments** for the Dockerfile; if consumed by the Dockerfile, changing values can affect build output/cache.
- `.env`: value source for Compose `${VARIABLE}` interpolation in configuration; does not automatically inject all variables into containers.
- `secrets`: separate mechanism for sensitive data; never pass passwords into images via `ARG` or `labels`.

**Warning:** `docker compose restart web` does not apply new `environment` variables because it merely restarts the existing container. `docker compose up -d web` lets Compose recreate/update the container per the current configuration.

## 6. Build Commands and When to Use Each

| Command | What Compose / Docker Does | Use Case |
|---|---|---|
| `docker compose build web` | Builds or rebuilds `web`'s image; **reuses valid cache** | After editing Dockerfile, source code, or packaged dependencies |
| `docker compose up -d --build web` | Builds first, then creates/updates the container | Fast loop to edit code and test |
| `docker compose build --no-cache web` | Tells the builder **not to use layer cache** for that build | When suspecting stale cache or verifying clean Dockerfile execution |
| `docker compose build --pull web` | Attempts to fetch newer base images before building | When updating base images in `FROM` from a registry |
| `docker compose build --pull --no-cache web` | Attempts to update base images and forces clean step execution | Verifying a clean build from scratch, accepting higher build cost |
| `docker compose up -d web` | Creates/updates and starts the service per existing image/config; **do not assume it detects all source edits** | After building an image or changing only runtime config |
| `docker compose restart web` | Restarts the existing container; **does not build or apply config changes needing recreation** | Simply restarting the current deployment |
| `docker compose up -d --force-recreate web` | Forces container recreation even if image/config didn't change | Recreating containers, **not for forcing image rebuilds** |
| `docker compose up -d --no-build web` | Skips the build step even under a build policy | When intending to run a pre-built image known to be ready |

**Practical question: "After editing code, should I just run `up -d`?"** If code is `COPY`ed into the image, the explicit path is **`build` then `up`**, or **`up --build`**. Do not rely on Compose automatically detecting every edit inside source directories. If code is attached via bind mount, file changes appear inside the container right away, though the application still needs a reloader or process restart to pick them up.

### 6.1. `--no-cache` Does Not Mean Deleting All Cache from the Machine

`docker compose build --no-cache web` instructs the builder **not to reuse cached layer outputs** for that single build; it does not delete all stored build cache on the machine, nor does it delete named volumes or runtime data.

If the Dockerfile uses `RUN --mount=type=cache`, the cache mount directory **may still retain files** and speed up package installs even when layer cache is bypassed. That does not defeat `--no-cache`: the `RUN` layer itself still re-executes.

Cache cleanup commands like `docker builder prune` affect builder cache resources beyond a single Compose project; do not treat pruning as a first troubleshooting step or run it recklessly on shared machines/CI runners.

### 6.2. `--pull` and Image Tags

`FROM python:3.12-slim` is a **tag**, whose underlying content can change over time under the same name. A build is not guaranteed to pull the newest base if a copy already sits in cache/store. `docker compose build --pull web` tells the builder to attempt fetching a newer base image, though it will not necessarily rebuild everything if the base digest is unchanged and cache matches.

For exact build reproducibility in integration testing and CI, consider pinning base images by **digest**, locking dependency versions, and controlling inputs. Always pulling the latest upstream picks up updates yet reduces repeatability; establish a deliberate base/dependency update, test, and release cycle.

## 7. Cache Mounts, `cache_from`, and `cache_to` for Larger Projects

With BuildKit, `RUN --mount=type=cache` preserves temporary package-manager files across `RUN` executions:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
```

For Node.js, the same principle caches npm in the appropriate directory of the build container with matching configuration. Cache mounts only optimize speed; dependency installation commands must still produce valid results when the cache is empty, especially on fresh CI runners.

### 7.1. Local Cache vs. Fresh CI Runners

A developer's local builder cache is rarely present on a separate CI runner. As a result, the same Dockerfile can finish rapidly on a laptop yet run slowly on every fresh CI job.

The Compose Build Specification supports configuring cache import/export via `cache_from` and `cache_to` under `build:`. Illustrative example for a CI system **that already has a registry and credentials**:

```yaml
services:
  web:
    build:
      context: .
      cache_from:
        - type=registry,ref=registry.example.com/team/web:buildcache
      cache_to:
        - type=registry,ref=registry.example.com/team/web:buildcache,mode=max
    image: registry.example.com/team/web:dev
```

`registry.example.com` is a **placeholder** address and cannot push until replaced with your organization's registry. Cache import/export behavior depends on the builder/driver, registry support, and authentication; verify your Docker/CI setup before adopting it.

**Do not conflate a cache registry reference with a released image.** Cache accelerates builds, whereas release images must be verified, tagged/pinned by digest, and pulled/run according to environment policy.

### 7.2. Build Secrets Must Not Enter Cached Layers

If you must install dependencies from a private registry:

- Use **BuildKit secret or SSH mounts** at build time; avoid writing tokens into Dockerfiles or directly into `ARG`.
- Never log secrets or write them into the image.
- The contents of a **build secret do not automatically invalidate build cache** when changed; if build output genuinely depends on package versions or access rights, change an appropriate input or explicitly bypass cache for that step.
- Separate secrets used **at build time** from secrets granted to **running containers**. They belong to two different stages.

Illustrative Dockerfile syntax (requires declaring/supplying the corresponding secret during build):

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token \
    sh -c 'test -s /run/secrets/package_token'
```

This command only verifies that the secret was supplied; real builds pass the secret safely to the package manager's auth mechanism. Never `echo` secrets to logs or write them into image layers.

## 8. Deciding Whether to Rebuild: Diagnostic Table

| What Just Changed? | Rebuild Image? | Update Container? | Why? |
|---|---|---|---|
| Edited `app.py`, which Dockerfile `COPY`s into the image | **Yes** | **Yes** | Source lives inside the image; old container still runs the old copy |
| Edited `requirements.txt` used in `RUN pip install` | **Yes** | **Yes** | Inputs to the dependency install step changed |
| Edited Dockerfile `RUN`/`COPY`/`CMD` | **Yes** | Usually **yes** if output image differs | Build recipe or runtime metadata changed |
| Updated desired base image | **Yes**, consider `--pull` or new digest pin | Yes if resulting image differs | Base layer changes can affect downstream layers |
| Edited `environment: GREETING` in Compose | **No** | **Yes** so container receives new env | Runtime configuration |
| Changed `ports:` or `healthcheck:` in Compose | **No** if Dockerfile/source unchanged | **Yes** | Container configuration |
| Edited a file **bind-mounted** at runtime | **No** if not baked into image | Depends on whether app auto-reloads | Container reads from mount rather than copied image files |
| Edited a file outside build context or ignored | Usually **no** | Usually no | File does not participate in the active build |
| Added data to DB named volume | **No** | No for build reasons | Runtime data is separate from images |
| Changed `build.args` value used by Dockerfile | **Yes** | Yes if output image changes | Build-time inputs can affect cache/output |
| Changed build secret contents | Depends on purpose; **does not auto-invalidate cache** | Depends on output | Secret contents are not part of the default cache key |
| Edited only a comment in a file copied by `COPY` | **Can** invalidate cache | Only if image result needs updating | Cache hashes file inputs without understanding "harmless" comments |

Short decision flow:

```mermaid
flowchart TD
    X["Something changed?"] --> Q{"Is the change inside the built image?"}
    Q -->|"Yes: source, deps, Dockerfile"| B["Rebuild via build or up --build"]
    Q -->|"No"| R{"Only container config changed?"}
    R -->|"Yes"| U["docker compose up -d"]
    R -->|"No: bind-mounted file"| L["Check app reload mechanism"]
    B --> U
    U --> V["Verify ps, logs, HTTP/healthcheck"]
    L --> V
```

This diagram covers typical cases. If CI switches builders, caches are pruned, target platforms change, or builds pull external resources, some steps may re-run even without local edits; conversely, valid cache can keep a step from re-running even when newer package versions exist online.

## 9. Common Errors

| Symptom | Common Cause | How to Verify / Fix |
|---|---|---|
| Edited code, yet HTTP still returns `v1` | Only ran `restart`, forgot to rebuild or update container | Run `docker compose up -d --build web`, check `ps`, and test HTTP |
| Builds keep re-installing all packages | `COPY . .` precedes dependency installation while context changes constantly | Copy manifests/lockfiles first, install deps, then copy source |
| `COPY` misses cache even when editing an unrelated file | File is inside `COPY . .` context or broad `COPY` scope | Narrow `COPY` scope, update `.dockerignore` |
| Dockerfile still uses stale dependencies | `RUN` was cached; upstream tags or package feeds changed externally | Pin/update versions deliberately, use `--pull` or `--no-cache` intentionally |
| `--no-cache` used, yet pip didn't re-download everything | Pip cache mount still holds files | Two distinct cache layers; check installed package versions rather than download counts |
| Build succeeded, yet old container still runs | `docker compose build` does not replace running containers | Run `docker compose up -d web` after building |
| Changed `environment`, yet container value unchanged | Only ran `restart` | Run `docker compose up -d` so Compose recreates as needed |
| CI builds always slower than laptop | Fresh runner lacks local build cache | Configure cache import/export compatible with runner/registry |
| Build fails after adding `.dockerignore` | Excluded a file required by `COPY` | Check patterns and actual file paths |
| `apt-get update` does not pick up new packages | Cache does not expire by clock time | Manage base/package inputs and invalidate intentionally |
| Data lost while "clearing cache" | Confused build cache with volumes; ran volume-deleting command | Identify the exact resource; never run `down -v` if preserving database data |
| Suspect old build cache exposed a secret | Secret was put in `ARG`/Dockerfile or prior layer | Stop that pattern, revoke/rotate secret, handle image/cache per security policy |

### Inspection Command Set

```bash
docker compose config
docker compose build web
docker compose images
docker compose ps
docker compose logs --tail=50 web
```

To inspect builder layer reuse, watch `docker compose build web` output for `CACHED` lines and executed steps. If the app misbehaves at runtime, inspect the live container with `ps`, `logs`, and HTTP checks. **Build cache is never the fix for network, healthcheck, or database errors**, even when those issues show up alongside a new image deploy.

## 10. Knowledge Check

**Question 1.** A Dockerfile puts `COPY . .` before `RUN npm ci`. Why can editing a single JavaScript file force `npm ci` to re-run?

**Answer:** `COPY . .` depends on many context files; when code changes, `COPY` misses cache, causing downstream steps including `RUN npm ci` to be re-evaluated. Placing `COPY package.json package-lock.json ./` and `RUN npm ci` before copying source keeps the dependency layer cached longer.

**Question 2.** You edit `app.py` (which is copied via `COPY` into the image), then run `docker compose restart web`. Is the container guaranteed to run the new code?

**Answer:** No. `restart` does not build images; run `docker compose build web` followed by `docker compose up -d web`, or `docker compose up -d --build web`.

**Question 3.** You change `environment.GREETING` in Compose, and the Dockerfile does not read this variable at build time. Do you need to rebuild the image?

**Answer:** No. That is a runtime change; run `docker compose up -d web` to apply the updated container config. Simply restarting the existing container will not pick up the new environment variable.

**Question 4.** Does `docker compose build --no-cache web` delete PostgreSQL data inside a named volume?

**Answer:** No. That flag applies to **layer caching during image builds**, not runtime data volumes. Volume data can be deleted by volume-removal commands such as `docker compose down -v` on the project.

**Question 5.** Why might a `RUN pip install` step re-execute yet download packages very quickly?

**Answer:** The `RUN` layer cache was invalidated, while the BuildKit cache mount at `/root/.cache/pip` retained previously downloaded packages. They are two separate cache mechanisms.

**Question 6.** Only touching the modification time (`mtime`) of `requirements.txt` without changing its content—does that necessarily invalidate the `COPY` cache?

**Answer:** No. Docker does not use `mtime` alone to compute cache checksums for `COPY`. Content changes or other relevant metadata changes invalidate cache.

**Question 7.** Why are `--pull` and `--no-cache` different?

**Answer:** `--pull` explicitly tries to fetch newer base images, whereas `--no-cache` tells the builder not to reuse cached layers. Combine them when testing a fresh build from current base images at higher build time cost.

**Question 8.** The image built cleanly, yet the browser still shows the old page. What should you check in order?

**Answer:** Check whether `docker compose up -d web` was run to update the container; inspect `docker compose ps`, logs, and URL/port; then check bind mounts or browser cache if applicable. Building an image does not alter processes in an already-running container.

## 11. Key Takeaways and Operational Guidance

- **Build cache** speeds up builds by reusing matching Dockerfile steps; cache hits are expected when inputs are unchanged.
- **Order Dockerfile instructions by frequency of change**: dependency files first, frequently edited source code later; use `.dockerignore` to trim context.
- **BuildKit cache mounts** optimize package download caching when a `RUN` step must execute; they are distinct from layer caching.
- **Editing code `COPY`ed into the image → rebuild and update the container.** Editing runtime variables or ports → typically only requires Compose to update the container.
- **`docker compose build` does not deploy new images into old containers**; run `docker compose up -d` after building, or `up -d --build`.
- **Use `--no-cache` with a specific reason**, and `--pull` when checking for base image updates. Never treat `restart` or `--force-recreate` as substitutes for building.
- **Caches, images, and volumes are distinct resources.** Cleaning build cache never requires wiping persistent PostgreSQL data; when building images for multiple services, keep networks, volumes, healthchecks, and secrets cleanly separated by role.

### Official References

- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)

Understanding caching and rebuild triggers cuts development feedback loops while ensuring every test run uses the right source code, the right image, and the right container configuration. That discipline is essential when scaling Compose from a single demo service to reliable, reproducible multi-container stacks.
