# Rebuilding Images and Conditions for Container Recreation

You edit Java source code or web page content, run `docker compose restart`, yet the application still serves the old version. You try `docker compose build`, see "build succeeded," open the app, and still see the previous content. The reason is usually not that Docker "didn't pick up the code," but that **building an image** and **recreating a container** are two steps with distinct purposes.

In Docker Compose, an image is a packaged blueprint for **creating containers**; a running container does not automatically transform into a container from a new image when you build or pull. `docker compose up` is the operation that creates new containers or **reconciles existing containers against the current configuration/image** to decide whether to keep or recreate them. `docker compose restart` only stops and starts an existing container: it **does not pick up a new Dockerfile, new image, or new environment/config** the way recreation does.

This lesson belongs to the **Compose Operations** chapter of the Docker module covering Docker Engine, images, containers, Dockerfiles, BuildKit, Compose, networks, volumes, resource limits, and supply-chain operations/security. It focuses on a concrete question: **When do you need to build an image? When does Compose recreate a container? How do you verify the actual running version without losing data?**

After this lesson, you will be able to distinguish `build`, `pull`, `up`, `start`, `restart`, and `force-recreate`; determine the impact of build cache, Compose config changes, and mounts; practice v1 → v2 updates; troubleshoot cases where the environment changed yet the container did not; and choose a deployment workflow with appropriate healthchecks, graceful shutdown, and rollback.

## 1. Four Objects with Distinct Lifecycles

Before running commands, distinguish these four objects:

| Object | What Is It? | Which Changes Affect It? |
|---|---|---|
| **Source code / build context** | Dockerfile, `COPY`ed files, dependencies, build args | A build can produce a new image if inputs/build steps change |
| **Image** | Layers and metadata serving as a template for creating containers; has an image ID | Build/pull/tag updates the image in the image store; **does not alter existing containers** |
| **Container** | An instance created from an image ID and configuration at creation time; has its own container ID | Recreation creates a **new container ID** with the new image/config |
| **Volume / bind mount** | Storage path outside the container's writable layer | Has its own lifecycle; data can persist across recreation |

~~~mermaid
flowchart TD
    SRC["Source + Dockerfile<br/>build context"] --> BUILD["docker compose build<br/>or up --build"]
    BUILD --> IMG["New Image ID or unchanged<br/>depending on build result"]
    REG["Registry: pull image"] --> IMG
    IMG --> UP["docker compose up<br/>compares image + Compose config"]
    CFG["Resolved Compose model<br/>ports, environment, volumes, command..."] --> UP
    UP --> CHOICE{"Image or config needs updating?"}
    CHOICE -->|"No"| KEEP["Keep existing container<br/>start it if stopped"]
    CHOICE -->|"Yes"| RECREATE["Stop/remove old container<br/>create new instance"]
    RECREATE --> NEW["New Container ID<br/>new writable layer"]
    VOL["Named volume / bind mount"] <--> NEW
    VOL <--> KEEP
~~~

**An image tag is not a container ID.** A tag like `my-app:dev` can be reassigned to a new image ID after a build, while the old container still references the image ID from which it was originally created. Therefore, looking at `docker image ls` alone is insufficient to conclude that the running process is already using the new image.

### 1.1. Two Very Different "Restarts"

- **Restarting the same container**: the container ID stays the same; the writable layer is also the old container's; the process restarts from the image/container configuration saved at creation time.
- **Recreating a container**: the container ID changes; a fresh writable layer is created; Docker starts a new process based on the current image and Compose config. Data **only inside the old writable layer** is not automatically transferred to the new container; data in volumes/bind mounts can be preserved if the same source continues to be used.

**Best way to verify while learning:** record the **container ID, image ID, and volume data**, then compare before and after each operation. Do not rely solely on Docker Desktop showing `Running`.

## 2. Comparison Table of Key Compose Commands

| Command | Builds Image? | Can Recreate Container? | When to Use? |
|---|---|---|---|
| `docker compose build web` | **Yes** for buildable services | **No** | After editing Dockerfile/build context to create a new image |
| `docker compose build --no-cache web` | Yes, skips normal build cache | **No** | Investigating cache / forcing build steps to re-run |
| `docker compose pull web` | No; pulls image from registry | **No** | Syncing images for registry-based services |
| `docker compose up -d web` | May build/pull per config/policy when needed | **Yes**, if image or service config changed | Bringing the service in line with the Compose model |
| `docker compose up -d --build web` | **Requests build before** starting | **Yes**, based on resulting image/config | Building and applying the service in one step |
| `docker compose up -d --no-build web` | Does not build image | Yes, using available image/config | Ensuring no local build is performed |
| `docker compose up -d --force-recreate web` | Does not automatically trigger a new build just because of force | **Yes**, even if image/config unchanged | Intentionally replacing the container to re-run creation |
| `docker compose up -d --no-recreate web` | Depends on build policy; can combine with `--no-build` | **No** for existing containers | Keeping old containers even if config/image drifted |
| `docker compose restart web` | No | **No** | Restarting process/container with existing configuration |
| `docker compose stop web` | No | No | Stopping while preserving containers |
| `docker compose start web` | No | No | Starting already-created containers |
| `docker compose down` | No | **Removes project containers** | Tearing down the stack; recreated on subsequent `up` |

A single command can affect dependent services in the Compose graph. When you want to act on **one specific service**, check the `SERVICE` scope and consider `--no-deps` where appropriate, rather than assuming every command touches only the container you are watching.

### 2.1. Three Crucial Takeaways

**Takeaway A:** `docker compose build` **does not modify a running container**. It is the image-building step; applying it to runtime is a separate step.

**Takeaway B:** `docker compose up -d --build` **does not mean "always creates a new container ID."** If the build hits cache throughout or yields an identical image and service configuration hasn't changed, Compose may keep the old container. To force recreation regardless of changes, use `--force-recreate` after understanding the consequences.

**Takeaway C:** `docker compose restart` **does not pick up modified images or environment variables in `compose.yaml`**. You must reapply configuration via `up`/recreation, not merely restart.

## 3. How Does Compose Know Which Service to Build?

### 3.1. `build`, `image`, and Context

Example:

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: example-web:local
    ports:
      - "127.0.0.1:18086:8080"
~~~

- `build.context: .` defines the **directory sent to BuildKit/Docker builder** according to Compose path rules.
- `dockerfile: Dockerfile` selects the build instruction file within the context.
- `image: example-web:local` names/tags the **resulting image** so it can be clearly inspected and referenced.
- `ports` is a **container** setting, not an image build instruction.
- `docker compose build web` builds the `web` service's image.
- `docker compose up -d --build web` requests building and applying the `web` service.

If only `image: registry.example/app:1.0` is declared without `build`, Compose can **pull** the image from the registry per policy. It does not automatically guess a Dockerfile in your directory if the service declares no build context.

If a service declares **both `build` and `image`**, whether it **pulls first or builds**, and uses a local image or registry image, can depend on `pull_policy` and CLI options. Do not assume that having a `build` field always guarantees Docker will build from source regardless of policy. In real workflows, clearly define whether a **service is built locally or only pulls released artifacts**.

### 3.2. Build Context Determines Which Files Can Enter the Image

Suppose the project is:

~~~text
example-project/
├── compose.yaml
├── Dockerfile
├── app/
│   └── server.js
├── public/
│   └── index.html
└── .dockerignore
~~~

A Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY app/ ./app/
COPY public/ ./public/
CMD ["node", "app/server.js"]
~~~

When you edit `public/index.html`, BuildKit evaluates steps whose inputs changed. However, if the Dockerfile **does not COPY** that file, or `.dockerignore` **excludes** it from the build context, editing the host file **will not put the file content into the new image**.

Check:

1. Is `build.context` right?
2. Is `dockerfile`/multi-stage `target` right?
3. Was the file `COPY`/`ADD`ed or otherwise used by the build?
4. Does `.dockerignore` exclude the file/directory?
5. Is a runtime bind mount **hiding the content that was `COPY`ed** into the image?
6. Is Compose targeting the right Docker context/Engine/Compose project?

### 3.3. A Single Dockerfile Can Have Multiple Stages

~~~dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY . .
RUN node --version

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /src/app.js ./app.js
CMD ["node", "app.js"]
~~~

In Compose:

~~~yaml
services:
  api:
    build:
      context: .
      target: runtime
~~~

Editing a file used only in an unselected stage, or one that does not alter the final output, may **not yield a different runtime image**. Do not assume editing any file in the repository automatically changes the image ID.

## 4. BuildKit Cache: "Build Succeeded" Does Not Mean Every Step Re-Ran

### 4.1. Caching Properly Is an Optimization Feature

BuildKit caches each build step's result by inputs, metadata, and cache rules. Example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/index.js"]
~~~

When you edit a file under `src/` **without changing dependency manifests**, the builder can usually reuse the cache for `npm ci` and only re-execute steps affected by the changed source. This is expected and keeps builds fast.

If the file you edited is in an uncopied directory, or a runtime mount shadows `src`, a build might produce no visible difference in the app. Do not jump to concluding the cache is "broken."

### 4.2. `--no-cache` and `--pull` Solve Two Different Problems

~~~bash
docker compose build --no-cache web
~~~

`--no-cache` instructs the builder not to reuse normal build cache for build steps. It **does not guarantee** pulling the latest base image and **does not automatically recreate containers**.

~~~bash
docker compose build --pull web
~~~

`--pull` asks to attempt fetching newer versions of images referenced in the build, such as base images. It **does not mean** bypassing cache for all build steps.

When you truly need a clean build with an updated base:

~~~bash
docker compose build --pull --no-cache web
docker compose up -d web
~~~

Do this only in workflows where compatibility, security, and build time are verified. For production, base images should **pin versions/digests** appropriately for reproducible builds; "always pulling the newest base" can introduce unplanned changes.

### 4.3. No-Cache Can Still Produce Equivalent Output

If source, Dockerfile, arguments, and dependencies have not changed, a `--no-cache` build can still yield an image **with equivalent content**. The image ID may change or stay the same depending on reproducibility and metadata. Therefore:

- `--no-cache` is not a "guaranteed container recreation" flag.
- Use `--force-recreate` if the **goal** is replacing the instance even when image/config haven't changed.
- Measure image ID/content and verify actual behavior rather than counting "CACHED" lines.
- If the artifact didn't change, recreating can cause pointless downtime.

### 4.4. Changing Build Args Can Affect the Image

~~~yaml
services:
  api:
    build:
      context: .
      args:
        APP_VERSION: "${APP_VERSION:-dev}"
~~~

If the Dockerfile **uses** `ARG APP_VERSION` in the output image, changing the variable can change the build result:

~~~dockerfile
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
~~~

However, `ARG` is only a build input; changing a variable unused in the runtime stage may not alter container behavior. Never pass passwords/tokens via `ARG` or `ENV` as they can appear in metadata, logs, or provenance; use BuildKit secret mounts when secrets are needed at build time.

## 5. When Does `docker compose up` Recreate a Container?

Docker documentation states: if a service container already exists and the **service configuration or image has changed** since the container was created, `docker compose up` normally **stops and recreates** the container to apply the changes; mounted volumes can be preserved.

### 5.1. Changes That Typically Trigger Compose Recreation

| Change | Build Needed? | Can `up` Recreate? | Notes |
|---|---|---|---|
| Different Image ID after `docker compose build` | Already built | **Yes** | Old container keeps using old image ID until recreated |
| Service image tag updated to new image ID after `pull` | No local build | **Yes** | Must run `up` to apply new image |
| `command` or `entrypoint` changed in Compose | Not necessarily | **Yes** | Runtime config is fixed at container creation |
| Resolved `environment`/`env_file` yields new values | Not necessarily | **Yes** when runtime model changes | Can depend on shell, project, and actual source |
| `ports`/`volumes`/`networks`/resource limits changed | Not necessarily | **Yes** | Can entail network/mount updates and disruption |
| Edited only a host file via **bind mount** | No | **Not necessarily** | File may appear immediately inside container; app must reload if needed |
| Edited only source, didn't build, existing image unchanged | **Build needed if source is baked in** | **Not necessarily** | Compose does not continuously diff all source files against images |
| Changed only `.env` for a variable **unused** in resolved model | No | Not necessarily | File change alone isn't enough; **effective config values** matter |
| Ran only `docker compose restart` | No | **No** | Still the old container ID/config |
| Flag `--force-recreate` | Not necessarily | **Yes**, even without image/config changes | Intentionally replaces the instance |

The decision is not a simple Dockerfile timestamp comparison. Compose constructs the **merged/interpolated model**, inspects container metadata within the right Compose project, and checks existing images to determine its action. Internal details can vary across versions, but these operational principles are what matter.

### 5.2. Traces to Verify

Run inside the right Compose project:

~~~bash
docker compose ps
docker compose ps -q web
docker compose images
docker compose config
docker compose config --hash
~~~

`docker compose config --hash` (on supporting Compose versions) prints the hash of the resolved service configuration. It helps **compare configurations**, though it **does not replace checking image IDs, container IDs, or running data**.

On actual containers, Compose commonly attaches management labels such as:

~~~text
com.docker.compose.project
com.docker.compose.service
com.docker.compose.config-hash
com.docker.compose.image
~~~

These labels are useful during investigation, though deployment logic should not depend on internal metadata formats without version checks. `docker inspect` on the container ID and `docker image inspect` on the image tag directly reconcile what image is running.

### 5.3. Old Containers Are Not "Upgraded in Place"

When an image changes, Docker **does not swap layers underneath an existing container's writable layer and keep the process running as if nothing happened**. On recreation:

1. The old process is stopped according to stop signal/timeout.
2. The old container is removed per Compose workflow.
3. A new container is created from the current image with current config.
4. Networks/mounts/volumes are attached per the new definition.
5. The new process starts; health/readiness takes time to reach serving state.

For APIs, databases, or queue workers, account for **graceful shutdown and startup readiness**—do not treat recreation as side-effect free.

## 6. Flags Controlling Recreation: Use for the Right Purpose

### 6.1. `--force-recreate`: Replace Containers Even Without Changes

~~~bash
docker compose up -d --force-recreate web
~~~

Use when you **intentionally want to re-run container creation lifecycle**, such as testing startup, resetting an unhealthy runtime state, or needing a fresh instance with a controlled reset process.

This flag **does not build images automatically**. If new code hasn't been packaged yet, build beforehand or add `--build`:

~~~bash
docker compose up -d --build --force-recreate web
~~~

**Caution:** The old container's writable layer can be lost, in-memory sessions terminated, and in-flight requests impacted. `--force-recreate` is not "refresh while keeping everything" and is not a substitute for zero-downtime rollouts.

### 6.2. `--no-recreate`: Keep Existing Containers

~~~bash
docker compose up -d --no-recreate web
~~~

If containers already exist, Compose does not recreate them even if image/config changed. This flag is useful when you want to **avoid intentional disruption**, though it can also trick you into thinking a new version is deployed while the container still runs the old image.

To prevent unexpected builds as well:

~~~bash
docker compose up -d --no-build --no-recreate web
~~~

Do not combine `--force-recreate` with `--no-recreate`: the two options conflict and Compose rejects using both simultaneously.

### 6.3. `--no-build` Differs from `--no-recreate`

- **`--no-build`:** do not build images. Containers **can still** be recreated if Compose detects image/config changes.
- **`--no-recreate`:** keep existing containers. Image building is **not automatically blocked** by this flag, so if you strictly want neither build nor recreation, pass both.

These are two orthogonal axes: **whether to build an image** and **whether to create a new container**.

### 6.4. `--no-deps` and Dependency Scope

~~~bash
docker compose up -d --no-deps --build web
~~~

`--no-deps` avoids starting linked dependency services in the Compose graph during the command. It fits when you **already know dependencies are healthy** and only want to handle `web`.

Do not assume `--no-deps` disables all effects on shared networks/volumes or all Compose behavior. If `web` needs a database that is not running, `--no-deps` can cause `web` to fail on startup.

Some Compose versions provide `--always-recreate-deps` to recreate eligible dependencies during `up`; assess the scope beforehand, as databases/queues could suffer unnecessary interruption.

### 6.5. `--renew-anon-volumes` Is a Data Operation, Not a Build Flag

~~~bash
docker compose up -d --renew-anon-volumes web
~~~

`-V`/`--renew-anon-volumes` tells Compose to **create new anonymous volumes** instead of reusing old anonymous volumes on recreation. This can cause data in previous anonymous volumes to **no longer appear** in the new container.

Never use it to solve "image didn't update." Named volumes have their own lifecycle; inspect exactly what source is mounted before touching volume flags.

## 7. Lab A — Creating a Project with Its Own Image, Container, and Named Volume

The labs from here use a Python HTTP server inside an image to observe v1 → v2 content via browser/curl. You only need Docker Engine running Linux containers, the Compose plugin, internet access to pull `python:3.12-alpine` the first time (if not present), and a **new** lab directory.

**Safety conditions:** use a dedicated project directory named `compose-recreate-lab` so it doesn't collide with containers/volumes of other projects; do not run cleanup commands on production machines or uncontrolled remote Docker contexts.

### 7.1. Directory Structure

~~~text
compose-recreate-lab/
├── compose.yaml
├── Dockerfile
├── index.html
└── .env              # Created later in Lab C
~~~

### 7.2. `Dockerfile` — Baking `index.html` into the Image

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /srv/site
COPY index.html ./index.html

EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/srv/site"]
~~~

Initial `index.html`:

~~~html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Compose recreate lab</title>
  <body><h1>Release v1</h1></body>
</html>
~~~

The page has no dependencies or secrets. Editing `index.html` changes the **input to the `COPY` instruction** during build.

### 7.3. `compose.yaml` — One Service and a Named Volume

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-recreate-lab:local
    ports:
      - "127.0.0.1:18086:8080"
    environment:
      DEMO_MODE: "${DEMO_MODE:-lab}"
    volumes:
      - lab_data:/data

volumes:
  lab_data:
~~~

Explanation:

- `build` specifies where to build the image.
- `image` names the lab's resulting image.
- `ports` enables test access at `http://127.0.0.1:18086/` **on the host**, without exposing to all interfaces.
- `environment.DEMO_MODE` is a runtime variable interpolated from shell/`.env` when Compose builds the model.
- `lab_data` is a **named volume** managed by the Compose project; target path inside the container is `/data`. The server doesn't use this file directly; we write to it to prove data survives recreation.

### 7.4. Build v1 and Create the Initial Container

Inside the directory containing those three files:

~~~bash
docker compose config --quiet
docker compose build web
docker compose up -d web
docker compose ps
docker compose images
~~~

Check the content from the host:

~~~bash
curl -fsS http://127.0.0.1:18086/
~~~

The command should display HTML containing `Release v1`. The server may need a brief moment to become ready after `up -d`; if `curl` reports connection refused immediately, inspect `docker compose logs web` and retry once the process is listening. `up -d` only starts the container in the background; it does not guarantee HTTP readiness.

### 7.5. Record Container ID and Image ID

On Bash/WSL/macOS:

~~~bash
CID_V1="$(docker compose ps -q web)"
echo "container-id: $CID_V1"

docker inspect "$CID_V1" --format 'image-id={{.Image}}'
docker image inspect compose-recreate-lab:local --format 'tag-image-id={{.Id}}'
~~~

`docker compose ps -q web` returns the container ID; `.Image` in container inspect is the image ID bound to that instance; `docker image inspect <tag>` shows the tag's current image ID.

**Expected result right after creation:** the two image IDs match, and the container ID is recorded. If the image IDs don't match at this point, verify the right Docker context/project, tag, or how the build ran before continuing.

### 7.6. Create Persistent Data to Verify After Recreation

~~~bash
docker compose exec -T web sh -c 'echo "keep-across-recreate" > /data/keep.txt'
docker compose exec -T web cat /data/keep.txt
~~~

The file under `/data` resides on the named volume, not in the web server's writable layer. We will use it as proof that recreation **does not mean deleting all data**.

`docker compose exec -T` disables pseudo-TTY, suitable for both terminals and many scripting environments. On Windows PowerShell, equivalent `docker compose` commands work, though Bash `CID_V1=...` assignment syntax cannot be used verbatim; see PowerShell notes or adapt variable assignment accordingly.

## 8. Lab B — Built v2, Yet the Container Still Runs v1

This is the central experiment of this topic.

### 8.1. Edit the File `COPY`ed into the Image

In `index.html`, change the content:

~~~html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Compose recreate lab</title>
  <body><h1>Release v2</h1></body>
</html>
~~~

**Do not modify the file inside the container via `docker exec`.** We want to edit the **builder's input** and observe how it affects the image and runtime.

### 8.2. Run Only `build`

~~~bash
docker compose build web
docker image inspect compose-recreate-lab:local --format '{{.Id}}'
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
~~~

Expected results:

- The build creates/updates the local image containing `Release v2`.
- `docker image inspect compose-recreate-lab:local` shows a new image ID compared to before if the input actually changed.
- The `web` service container ID **is still `CID_V1`**; `build` does not recreate containers.
- HTTP still returns `Release v1`, because the container is running from the **old image ID**.

Explicit comparison:

~~~bash
docker inspect "$CID_V1" --format 'running-image-id={{.Image}}'
docker image inspect compose-recreate-lab:local --format 'current-tag-image-id={{.Id}}'
~~~

The running image ID and the image ID under the current tag can **differ**. That is not a BuildKit bug; they are two independent lifecycles.

### 8.3. Run Only `restart` on the Old Container — Still v1

~~~bash
docker compose restart web
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
~~~

The container ID stays the same. Once the server comes back up, the output is still `Release v1`. `restart` does not change the image ID attached to the container at creation.

### 8.4. Use `up` to Apply the New Image

~~~bash
docker compose up -d web
docker compose ps -q web
docker compose images
curl -fsS http://127.0.0.1:18086/
~~~

Expected results:

- Compose detects that the image for the `web` service differs from the old container/image.
- The `web` container is recreated, giving a **new container ID**.
- The web page returns **Release v2**.
- `/data/keep.txt` in the named volume still exists.

Verify:

~~~bash
CID_V2="$(docker compose ps -q web)"
echo "before=$CID_V1"
echo "after=$CID_V2"

docker inspect "$CID_V2" --format 'running-image-id={{.Image}}'
docker compose exec -T web cat /data/keep.txt
~~~

If `CID_V1` and `CID_V2` are identical, check whether `index.html` actually changed, whether the build succeeded, whether the command used the right Compose project/context, or whether `--no-recreate` or another setting interfered.

### 8.5. Combined Approach: `up --build`

For subsequent releases, you can combine:

~~~bash
docker compose up -d --build web
~~~

This requests building the service first and then bringing the Compose project to the target state. If the image/config after building **did not change**, Compose may keep the existing container. If you want to force recreation regardless of changes, use `--force-recreate` with full awareness of the impact.

**Note:** `up --build` does not automatically handle zero-downtime, readiness, database migrations, or rollbacks. It is a convenient deployment command for a Compose project, not a complete release orchestration system.

## 9. Lab C — Changing Environment Variables: Restart vs. Recreate

The previous lab changed the **image**. This lab keeps the image unchanged and modifies only the **Compose model**.

### 9.1. Create a `.env` File for Interpolation

In the lab directory, create:

~~~dotenv
DEMO_MODE=blue
~~~

The Compose file already has:

~~~yaml
environment:
  DEMO_MODE: "${DEMO_MODE:-lab}"
~~~

Because Compose uses interpolation, `DEMO_MODE` in `.env` affects the **container environment configuration**. Before testing in Bash, if your shell already exports a variable with the same name, clear it in the **lab session**:

~~~bash
unset DEMO_MODE
docker compose config --quiet
docker compose config --hash
docker compose up -d web
docker compose exec -T web printenv DEMO_MODE
~~~

Expected output is `blue`. The container may be recreated to apply the new value, without needing to rebuild the image.

### 9.2. Edit `.env` from `blue` to `green`

~~~dotenv
DEMO_MODE=green
~~~

Run **only `restart`**:

~~~bash
docker compose restart web
docker compose exec -T web printenv DEMO_MODE
~~~

Expected result is that the container still has `DEMO_MODE=blue`, because `restart` uses the environment fixed at container creation. Editing `.env` does not automatically mutate the environment of an existing running process.

Next run:

~~~bash
docker compose config --hash
docker compose up -d web
docker compose exec -T web printenv DEMO_MODE
~~~

Expected output is `green`. Because the service's **resolved environment value** changed, Compose has reason to recreate and apply the new model.

### 9.3. When Does Editing `.env` Not Cause Recreation?

If `.env` contains `UNUSED_FLAG=xyz` yet **nowhere in the Compose model uses that variable**, changing it may not change the service model; Compose has no reason to recreate merely because the file timestamp changed.

Conversely, a shell environment variable can **override a `.env` variable during interpolation**. If you still see the old value after editing `.env`, run:

~~~bash
docker compose config --environment
docker compose config
~~~

Both commands can display sensitive configuration. In the lab we use illustrative values; do not print them verbatim into production CI logs.

## 10. Lab D — Bind Mounts vs. Content Baked into the Image

A frequent source of confusion is **editing a host file via a bind mount yet repeatedly rebuilding the image**, or conversely **editing `COPY`ed source yet only restarting the container**.

### 10.1. Same File Path, Different Mechanism

If the Dockerfile has:

~~~dockerfile
COPY index.html /srv/site/index.html
~~~

the file is **baked into the image**. Editing `index.html` on the host after building **does not update the `COPY`ed file** in the old container; a new image must be built and a new container applied.

However, if Compose uses:

~~~yaml
services:
  web:
    build: .
    image: compose-recreate-lab:local
    ports:
      - "127.0.0.1:18086:8080"
    volumes:
      - ./index.html:/srv/site/index.html:ro
      - lab_data:/data

volumes:
  lab_data:
~~~

then `/srv/site/index.html` inside the container is a **bind mount from the host**. It **shadows the `index.html` `COPY`ed into the image** at that same target path. When you edit the file on the host, the web server can read the new content **immediately inside the existing container**, without building or recreating.

### 10.2. Controlled Experiment

To test this, use a **Compose file variant inside the lab project** (or edit `compose.yaml` in a controlled way as shown above), run `docker compose config`, then `docker compose up -d web` to apply the **mount config change** initially.

Once the bind mount is active, edit **`index.html` on the host** without changing the Compose file. Then run:

~~~bash
docker compose ps -q web
curl -fsS http://127.0.0.1:18086/
docker compose ps -q web
~~~

If the server reads the file from the filesystem on each request (like Python `http.server` in the lab), you will normally see the new host content and an **unchanged container ID**. Frameworks with in-memory caching may require a reload; that is application behavior, not Compose recreating containers.

Now running `docker compose build web` will not make the newly built image content appear through the mount, because the bind-mounted file still **shadows** the file inside the image. To test the actual image, run a container without that bind mount or remove the bind config properly and recreate to apply.

### 10.3. `docker compose watch` Is a Different Workflow

Some Compose versions support `docker compose watch` or `docker compose up --watch` to **watch source changes**, then sync files or rebuild/recreate according to declared rules.

This is a development workflow **with explicit watch configuration**, not the default behavior of every `docker compose up -d`. Never assume Docker automatically watches every file change in a source directory simply because a project has `build: .`.

### 10.4. Distinguishing Three Types of Files

| Changed File | Primary Mechanism | What Should You Do? |
|---|---|---|
| File `COPY`/`ADD`ed into image | Build context | Build a new image; run `up` to apply when output changes |
| File **bind-mounted** into container | Host filesystem → mount | May be read immediately; app may need reload/restart |
| File inside a **named volume** | Data managed by Docker volume | Not overwritten automatically by image builds; requires separate migration/backup workflow |

**Do not try to "fix stale code" by deleting volumes** if source is actually shadowed by a mount. Inspect the container's `.Mounts` to determine where the file is coming from.

## 11. Pulling Images from a Registry: Tag/Digest Changes and Runtime Recreation

Not every service has a `build` section. In CI/CD, many systems build an image once, push to a registry, and production **only pulls released artifacts**.

### 11.1. Compose Using Versioned Images

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    ports:
      - "127.0.0.1:18090:8080"
~~~

Here there is only `image` and no `build`, so **do not run `docker compose build api` to build source**: Compose has no build context for this service.

A common workflow:

~~~bash
docker compose config --quiet
docker compose pull api
docker compose up -d --no-build api
~~~

`pull` fetches the image by tag/configuration from the registry; **it does not replace running containers**. `up` is the step that updates runtime if the new image differs from the existing container's image.

### 11.2. What Problems Do Mutable Tags Cause?

If production uses the `api:latest` tag and a new image is pushed to the registry under the same tag, inspecting Compose YAML alone **shows no change**. Yet when the image is pulled and Compose detects a different image ID, the container can be recreated.

Conversely, if pulling is skipped when policy/Engine reuses an old local image, the container can **keep running an old version** even though the registry tag changed.

Therefore:

- Use immutable version tags, such as `api:2.4.0`, rather than relying on `latest`.
- When exact artifact identification is required, reference images **by digest** (e.g., `repository@sha256:...`) as appropriate for your workflow.
- Record image digests, commits, and CI builds, and verify the running artifact.
- Avoid having multiple pipelines overwrite production tags concurrently without release controls.
- Distinguish `docker compose pull` from `docker compose up --pull always`: one pulls images separately, the other sets a pull policy during `up`.

### 11.3. `pull_policy` Affects Image Source Selection

When a Compose service specifies `image`, or both `build` and `image`, Compose can apply **`pull_policy`** to decide whether to pull, build, or reuse an existing image according to the capabilities/semantics of the running version.

An illustrative example for environments **running only registry artifacts**:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    pull_policy: always
~~~

`pull_policy: always` causes Compose to attempt pulling each time per current semantics. Do not force this option on a local-build-only service whose image doesn't exist in a registry: when both `build` and `image` exist, choose an appropriate policy and verify behavior via `docker compose config` and actual logs.

In production, pinning digests is generally clearer than letting a mutable tag determine the version at `up` time.

## 12. Project, Service, Dependencies, and Container Identity

### 12.1. A Compose Project Is a Management Scope

Compose normally determines the project name from the directory or parameters/config. The project name affects network names, volume names, and container management labels.

Example:

~~~bash
docker compose -p lab-one ps
docker compose -p lab-two ps
~~~

These two commands inspect **two different projects**, even when using the same `compose.yaml`. If you build in one project/context yet inspect containers in another project, it can look like the build had no effect.

### 12.2. Docker Context Can Point to a Different Engine

~~~bash
docker context show
docker context ls
docker compose ps
~~~

If the CLI points to a remote Docker Engine, local images on a different Engine **do not automatically exist on the remote Engine**. Build/pull/up must happen targeting the right Engine/builder environment and project.

With Buildx, the builder may live elsewhere; `docker buildx build` output may require `--load` or `--push` depending on driver/output so the image becomes available for `docker compose up`. Do not assume a local image exists solely because BuildKit printed "build succeeded" if the output wasn't loaded into the Engine's image store.

### 12.3. Using Multiple Compose Files

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
docker compose -f compose.yaml -f compose.prod.yaml up -d
~~~

Later files can override fields according to Compose merge rules. If you only pass `-f compose.yaml` during build yet production `up` adds a production override file, **the actual build context, image tag, build args, or service config may differ**.

Always use **the exact same `-f` list, project name, profiles, env sources, and Docker context** across build/validate/deploy steps. `docker compose config` is where you inspect the final merged model before applying.

### 12.4. `run` Creates a One-Off Container, Not Proof That the `up` Service Changed

~~~bash
docker compose run --rm web sh -c 'cat /srv/site/index.html'
~~~

`run` creates a container for a one-off task, potentially using the service's current image. It **does not replace the `web` container managed by `up`**. A one-off container showing v2 does not prove the service publishing port 18086 is already running v2.

To verify the actual serving instance, use `docker compose ps -q web`, `docker inspect`, `docker compose exec web ...`, and an HTTP request to the published port.

### 12.5. Scaling Can Produce More Than One ID

In a multi-replica service, `docker compose ps -q web` can return **multiple container IDs**. The `CID_V1` examples in the lab assume **one replica** and a single fixed host port.

To operate with multiple replicas and rolling deployments, you need a proxy/ingress/service discovery plus capacity and health management. Do not assume "one service = exactly one container" for every Compose project.

## 13. Data and Networks After Recreation: What Stays, What Goes?

### 13.1. Writable Layer, Named Volumes, and Anonymous Volumes

| Data Type | When Restarting the Same Container | When Compose Recreates |
|---|---|---|
| Files only in writable layer, unmounted | Still present in old container | **Not transferred automatically** to new writable layer |
| Files in a named volume reattached by same name | Preserved | Normally preserved if volume isn't removed and mount remains the same |
| Files via bind mount | Reside at host source | Accessed from corresponding host source if path/permissions remain unchanged |
| Anonymous volume | Follows container lifecycle and create/remove policy | Compose may reuse on recreate; `--renew-anon-volumes` requests a new volume |
| Data in tmpfs | May persist while container runs per lifecycle | **Not persistent** when container is replaced |
| Process memory | Lost on process restart | Lost and not automatically restored |

A named volume is not automatically a backup. If the v2 image uses a different schema or the new application runs an incompatible migration, data on the volume can be mutated by the program; reverting to v1 might no longer be able to read v2-modified data.

### 13.2. Compose `up` Preserves Mounted Volumes, Within Defined Limits

Docker docs state that `up` recreation preserves mounted volumes under normal behavior. However:

- **Changing the volume source name** to a new volume causes the new container to see different data.
- **Changing the project name** causes Compose-prefixed named volumes to have a different name.
- **`docker compose down --volumes`** can delete project-scoped named/anonymous volumes per policy; never run carelessly.
- **External volumes** are managed outside the Compose lifecycle, yet still need backups/protection at the storage tier.
- **Anonymous volumes** lack stable user-defined names; using `--renew-anon-volumes` can prevent old data from being attached to the new instance.
- Bind mounts can **shadow files inside the image** after a rebuild, tricking you into thinking the build failed.

### 13.3. `down` Differs from `stop`

~~~bash
docker compose stop
docker compose start
~~~

These two commands act on existing containers without removing the project stack.

~~~bash
docker compose down
docker compose up -d
~~~

`down` removes project-managed containers and networks within command scope; subsequent `up` must create new containers. Named volumes are normally **not deleted** by default `down`, whereas `--volumes` options have a different deletion scope.

**Do not use `down && up` as the default way to swap images in production** when `up` alone detects the change; you can widen the outage window and disrupt unaffected services unnecessarily.

## 14. Recreation and Downtime: Rolling Updates Are Not Automatic

For an API with **a single container** publishing a host port, Compose stopping/recreating normally creates a window with **no healthy serving instance**. `docker compose up -d --build` or `--force-recreate` does not automatically avoid that.

### 14.1. A Safe Rollout Takes Multiple Steps

~~~mermaid
flowchart LR
    CI["Build/test/scan v2 image"] --> PUBLISH["Record v2 tag/digest"]
    PUBLISH --> START["Start v2 instance<br/>without stopping v1"]
    START --> READY{"v2 ready and smoke test passed?"}
    READY -->|"No"| KEEP["Keep v1 serving<br/>investigate, rollback"]
    READY -->|"Yes"| ROUTE["Router/proxy shifts traffic"]
    ROUTE --> DRAIN["v1 stops receiving new requests"]
    DRAIN --> STOP["SIGTERM + stop grace<br/>complete in-flight"]
    STOP --> DONE["v2 serving"]
~~~

Real deployments require **capacity to run v1/v2 side by side**, a readiness-aware load balancer/reverse proxy, session/queue strategy, healthchecks, version pinning, graceful stop, and a rollback plan.

Docker Compose **does not automatically provide full start-first rolling updates/cutover** for a single-replica local service. `depends_on: condition: service_healthy` helps wait for dependencies at startup, but does not turn `up` into a zero-downtime deployment.

### 14.2. Healthchecks Help, Yet Are Not Enough

~~~yaml
services:
  api:
    image: team/api:2.4.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 20s
    stop_grace_period: 30s
~~~

This is a **configuration template**, not a runnable image: the `/app/healthcheck` binary must exist in the image and verify meaningful readiness.

`docker compose up --wait` on supporting versions waits for services to become `running/healthy` before returning, yet **does not guarantee zero downtime** during container replacement. `stop_grace_period` gives the process time to handle `SIGTERM`, yet does not shift traffic to a new instance on its own.

### 14.3. Data Must Remain Compatible on Rollback

A new image may run migrations and alter named volume/database contents. When rolling back:

- Check whether the schema/data remain usable by the old binary.
- Prefer **bidirectional compatibility during rollout** (expand/contract migrations) where appropriate.
- Backup/restore and transaction semantics must be designed beforehand, not after the app fails.
- Record the previous version's tag/digest, Compose config, and env sources so you can redeploy the exact previous artifact.

## 15. Standard Operational Workflow Before Changing an Image

### 15.1. Step 1 — Confirm Scope and Current State

~~~bash
docker context show
docker compose config --quiet
docker compose ps
docker compose images
docker compose logs --tail 30 web
~~~

If production containers serve live traffic, schedule a maintenance window or use an appropriate rolling mechanism. Do not act directly on a shared Engine before knowing which services/volumes will be affected.

### 15.2. Step 2 — Know Whether You Are Building or Pulling

| Configuration | Expected Artifact Source | Corresponding Step |
|---|---|---|
| Has `build`, used for local development | Source in build context | `docker compose build service` |
| Only `image: registry/...:version` | Registry | `docker compose pull service` |
| Both `build` and `image` | Depends on `pull_policy` and CLI | Decide explicitly to build or pull, then inspect image |
| Remote Buildx builder | Registry or configured output/load | Verify image is present on the Engine running the service |

### 15.3. Step 3 — Verify the Artifact

~~~bash
docker compose config --images
docker compose images
docker image inspect compose-recreate-lab:local \
  --format '{{.Id}}'
~~~

`compose-recreate-lab:local` is the **lab** image name. In production, replace with the real image/tag/digest. `docker compose config --images` (on supporting Compose versions) prints image names from the model; it does not prove containers are currently running that image.

### 15.4. Step 4 — Apply in a Controlled Way

For a buildable lab service:

~~~bash
docker compose up -d --build web
~~~

For a registry artifact:

~~~bash
docker compose pull api
docker compose up -d --no-build api
~~~

In production, add readiness/health checks, dependency review, version tracking, and data verification. Do not pass `--force-recreate`, `-V`, `--remove-orphans`, or `down --volumes` unless their purpose and scope are explicitly confirmed.

### 15.5. Step 5 — Verify the Actual Container

~~~bash
docker compose ps -q web
docker compose logs --tail 50 web
docker compose ps
~~~

Then verify the **container ID**, running image ID, health, version endpoint, application business behavior, and volume data. Seeing "Started" in the terminal does not prove the new version is serving traffic.

### 15.6. Step 6 — Have a Stop/Rollback Plan Ready

If the new version fails:

1. Do not delete old artifacts, logs, or data needed for investigation.
2. Record the image IDs/digests of both the new and old versions.
3. Restore the planned Compose config, env, and image version.
4. Recreate/switch routes in a controlled manner; avoid disrupting unrelated services.
5. Verify database schema, named volumes, and health after rollback.

## 16. Troubleshooting: Built Successfully, Yet "Still Running Old Code"

| Symptom | Common Cause | How to Check |
|---|---|---|
| `docker compose build` succeeds, HTTP still v1 | Running container wasn't recreated | Compare tag's image ID against `docker inspect CONTAINER .Image`; run `up` |
| Still v1 after `restart` | Restart does not change image/config | `docker compose ps -q` kept same ID; use `up` to apply |
| `up --build` finishes, ID unchanged | Build yielded identical image/config, or edited source didn't enter image | Build logs, Dockerfile `COPY`, build context/\.dockerignore |
| Build logs all `CACHED` | Build step inputs didn't change or cache worked properly | Inspect files actually used; `--no-cache` only when needed |
| Edited `.env` yet app has old value | Shell overrides interpolation, unused variable, or used `restart` instead of recreate | `docker compose config --environment`, `config`, `inspect` |
| `docker compose run` shows v2, `web` still v1 | One-off container differs from service container | `docker compose ps -q web`, inspect port/instance |
| Image ID changed after build yet `up` didn't use it | Wrong Compose context/project/image tag, `--no-recreate`, or different pull/build policy | `docker context show`, `config`, `images`, `inspect` |
| Source edited yet image unchanged | File outside build context, excluded by `.dockerignore`, not `COPY`ed | Check proper Dockerfile/build context |
| Image updated yet config file still old | Bind mount or named volume shadows file in image | `docker inspect ... .Mounts`, inspect actual source |
| Still old code after `--force-recreate` | Image used is still old or bind mount shadows content | Build/pull correct artifact, inspect image ID |
| `up` fails with `port is already allocated` | Another container holds host port, scale/blue-green conflict | `docker compose ps`, `docker ps`, bind address |
| File inside container "vanished" after `up` | File lived only in old writable layer, unmounted | Verify volume/bind source, back up before recreate |
| Named volume missing old data | Changed Compose project name/volume source, ran `down -v` or `-V` | `docker volume ls`, `docker inspect .Mounts` |
| New registry image pushed yet container didn't update | Didn't pull or mutable tag/cache policy | `docker compose pull`, image ID/digest, `up` |
| Buildx build succeeded yet `up` doesn't see image | Builder output wasn't loaded/pushed to target Engine | Check Buildx driver, `--load`/`--push`, and Engine |
| `docker compose up` updated unwanted dependencies | Didn't target specific service / didn't check dependency graph | Use service selection, `--no-deps` when appropriate |
| API disrupted after recreation | Single replica, stopped/recreated before new instance was ready | Health/readiness, graceful shutdown, multiple replicas/router |
| New container is unhealthy | App startup, env, dependency, network, or image error | `docker compose logs`, `docker inspect .State.Health` |

### 16.1. An Effective Investigation Order

1. **Are you targeting the right Docker context and project?**
2. **What is the old container's ID, and which image ID does it reference?**
3. **What is in the resolved Compose model?** Check `config` and env sources.
4. **Which image did build/pull actually produce?** Compare tags, IDs, digests, and build logs.
5. **Did Compose run `up`, or only `build`/`restart`?**
6. **Is there a restrictive flag like `--no-recreate` or another pull/build policy?**
7. **Is a bind mount/named volume shadowing new files in the image?**
8. **If recreated, did the container ID change and is the app ready?**
9. **If data was lost, was the source outside the writable layer?**
10. **If production fails, how will you roll back to the old artifact and config?**

Do not run `docker system prune -a --volumes` to "cure every stale image issue." It can delete images, volumes, and caches needed by other services without fixing the underlying misconfiguration.

## 17. CI/CD and Supply-Chain Safety During Build/Recreate

### 17.1. Build Once, Deploy Artifacts with Clear Identity

A reliable production pipeline separates stages:

~~~mermaid
flowchart TD
    SRC["Source commit"] --> TEST["Test + lint + scan"]
    TEST --> BUILD["BuildKit build image"]
    BUILD --> META["Record image tag/digest<br/>SBOM/provenance if available"]
    META --> PUSH["Push to registry"]
    PUSH --> DEPLOY["Compose uses image digest/version"]
    CFG["Controlled Compose config + env"] --> DEPLOY
    DEPLOY --> VERIFY["Up + health/readiness<br/>verify exact instance"]
    VERIFY --> RB["Retain rollback artifact/plan"]
~~~

This prevents production from building off a **different** commit than what was tested, or mutable tags shifting mid-deployment.

### 17.2. Why Avoid Relying on `latest` and Ad-Hoc Rebuilds?

- Mutable tags can point to a new image even when Compose YAML hasn't changed.
- Rebuilding with unpinned base images/dependencies can produce a different artifact than before.
- An old container can keep running a previous image ID while the tag now points to a newer image.
- Without digest/commit mapping, it is hard to verify a rollback uses the right binary.
- `--no-cache` does not replace provenance, scanning, or secret controls.

Use appropriate **version tags and digests**; record the builder, source commit, dependency lockfile, build timestamp, and security scan results.

### 17.3. Build and Runtime Secrets

- Do not put tokens/passwords into Dockerfile `ARG` or `ENV`; use BuildKit secret mounts when needed at build time.
- Do not print full `docker compose config` or `docker inspect .Config.Env` to public CI logs if they may contain secrets.
- Use Compose secrets or a secret manager when supported by the app, and restrict access to the Docker Engine.
- Do not treat `--force-recreate` as a "security control" in place of updating dependencies, scanning images, and rotating secrets.

### 17.4. Verify After Deployment, Not Only After Build

A build can succeed while the new application fails to start due to runtime config, permissions, volume/schema mismatch, or incompatible dependencies. Pipelines should verify:

- Tag and image ID/digest of the container after recreation.
- Health/readiness and actual version endpoints.
- Error rate, request latency, queue/transaction health.
- Volume/database data intact without incompatible migrations.
- Ability to route traffic back to the prior version if rollout fails.

## 18. Pre-Execution Checklist Before Pressing Enter

Before running a Compose command in an environment holding important data:

- [ ] Targeting the right Docker Engine/context and Compose project.
- [ ] Verified exact `compose.yaml`, `-f` files, project name, profiles, and env.
- [ ] Know whether the service uses a **build context** or **registry image**, and which policy applies.
- [ ] Confirmed source/Dockerfile/`.dockerignore` includes the edited files.
- [ ] Determined whether build cache is appropriate or `--no-cache`/`--pull` is genuinely needed.
- [ ] Understand that `build` does not recreate; `restart` does not apply new image/config.
- [ ] Know that `up` compares current image/config and may recreate.
- [ ] Use `--force-recreate` only when accepting writable-layer loss.
- [ ] Do not run `--renew-anon-volumes`, `down --volumes`, or `prune --volumes` without verifying data.
- [ ] Have backups or a named-volume preservation plan for databases and uploads.
- [ ] Healthchecks, graceful stops, network/port mappings, and dependencies have been evaluated.
- [ ] Have adequate capacity and routing if avoiding downtime is required.
- [ ] Recorded previous version's image ID/digest, container ID, and configuration.
- [ ] Have post-change health/version/log/data checks and a rollback procedure.

## 19. Comprehensive Exercise and Self-Assessment

**Scenario:** A Java team runs an API and PostgreSQL via Docker Compose. They edit Java code, run `docker compose build api`, then `docker compose restart api`. The endpoint still returns the old version. A team member plans to run `docker compose down --volumes` to "clear cache," while PostgreSQL stores user data in a named volume. Meanwhile, someone else edits `DB_URL` in `.env` yet only restarts the API container. Identify the mistakes and design a safe deployment workflow.

### 19.1. Step-by-Step Exercises

| Step | Evidence / Task to Perform | Question to Explain |
|---|---|---|
| 1 | Diagram source → build → image → container → volume | Why doesn't a new image replace an existing container's process immediately? |
| 2 | Check `docker compose config` and build context | Was the edited code actually included in the image? |
| 3 | Run Lab A and record container ID, image ID | Distinguish image identity from container identity |
| 4 | Run `build` after editing index v1 → v2 | Why does HTTP still return v1? |
| 5 | Run `restart` and check again | Why are both the ID and code still old? |
| 6 | Run `up -d` to apply the new image | When does the ID change? Does the named volume keep the file? |
| 7 | Change `.env` then only `restart` | Why can the container keep the old value? |
| 8 | View `config --hash` and re-run `up` | When does effective config cause Compose to recreate? |
| 9 | Enable a bind mount at the same path as a `COPY`ed file | Why might rebuilding not change the file seen inside the container? |
| 10 | Compare `--build`, `--force-recreate`, `--no-build`, `--no-recreate` | At which layer does each flag control building or recreation? |
| 11 | Design pulling a versioned/digest image from a registry | Why doesn't `pull` mean the container is updated? |
| 12 | Design PostgreSQL volume protection and rollout | Why is `down --volumes` not a fix for stale cache? |

### 19.2. Quick Self-Check Questions

- **Does `docker compose build` immediately swap the image used by a running container?** No. It builds an image; the old container still references the old image ID.
- **Does `docker compose restart` automatically pick up an image built after container creation?** No; restart reuses the same container.
- **What can `docker compose up -d` do if the image or service config changed?** Stop and recreate the container to apply the new state.
- **Does `up -d --build` always create a new container ID?** No; the build might produce an unchanged image/config.
- **What do you use to recreate even if image/config haven't changed?** `docker compose up -d --force-recreate SERVICE`.
- **Does `--force-recreate` rebuild the image?** No; to build, pass `--build` or run `build` separately.
- **Is `--no-build` the same as `--no-recreate`?** No; one prevents building, the other prevents replacing existing containers.
- **Does editing `.env` and restarting reload container environment variables?** No; the effective model must change and be applied via recreation.
- **Does editing a bind-mounted host file require rebuilding the image?** Not necessarily; the container reads from the host mount. The app may need a reload.
- **Does editing a file `COPY`ed into the image require a build?** Yes, if you want the new content inside the image.
- **Does `--no-cache` force the container to recreate?** No; it is a builder option.
- **Does `docker compose pull` immediately replace the old container?** No; `up` is still needed to apply it.
- **Can using the same tag with a new image ID trigger Compose recreation?** Yes; the tag points to a new image ID, which Compose can detect.
- **Is a named volume guaranteed to be lost on `up` recreate?** No; normally it is preserved if not deleted and still mounted from the same source.
- **Why is `docker compose down --volumes` dangerous?** It can delete project-scoped volume data.
- **What constitutes solid evidence that a service is running v2?** Matching container ID/image ID/digest, version endpoint, health, and verified runtime logs.
- **If zero-downtime deployment is required, is `up --build` alone sufficient?** Not yet; you need parallel instances, routing, readiness, graceful stop, and rollback.

**Conclusion:** **Build or pull creates/updates images; restart only restarts old containers; `docker compose up` compares the image and configuration to decide whether to keep or recreate containers.** Recreation changes the container ID and writable layer, while named volumes and bind mounts have independent lifecycles. To operate safely, verify the right context/project, measure using image IDs and container IDs, distinguish cache from mounts, protect data, and deploy new versions using a workflow with healthchecks, graceful shutdown, and rollback capability.

## Official References

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreation conditions when config/image changes and `--build`, `--force-recreate`, `--no-recreate`, `--no-build`, `-V` flags.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): building/rebuilding services, `--no-cache`, `--pull`, and build args.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restarting without applying new Compose config changes.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pulling images without replacing running containers.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): rendering final configuration, hashes, image lists, and environment interpolation.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): using cache, Dockerfile, `.dockerignore`, and distinguishing `--pull`/`--no-cache`.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): build context, Dockerfile, build args, target, build cache, and related policies.

Capabilities like `config --hash`, `up --wait`, `watch`, and `pull_policy` semantics can depend on your Docker Compose/Engine version. When deploying real systems, always verify against `docker compose version` and the output of the exact commands in the target environment.
